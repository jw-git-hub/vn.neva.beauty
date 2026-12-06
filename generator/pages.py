"""Сборка страниц по типам. Каждая функция возвращает готовый HTML одной страницы."""
import re
from dataclasses import dataclass

from markupsafe import Markup, escape

import contacts
import pricing
import schema
import taxonomy
from routes import BOOKING, HOME, NOT_FOUND, PRIVACY


@dataclass
class BuildContext:
    """Всё, что нужно для сборки страниц одного языка."""
    site: dict
    content: dict
    prices: dict
    price_translation: object
    locale: object
    routes: object
    env: object
    languages: list  # html_lang всех языков сайта в порядке таблицы маршрутов

    def t(self, key, **params):
        return self.locale.t(key, **params)

    def path(self, page_id):
        return self.routes.path(self.locale, page_id)

    def url(self, page_id):
        return self.routes.url(self.locale, page_id)

    def schema(self, nodes=None):
        """JSON-LD страницы: общий граф бизнеса плюс узлы самой страницы."""
        return schema.render(self.site, self.languages, nodes)


PLACEHOLDER_RE = re.compile(r"\{(whatsapp|telegram|instagram|price|consultation_price"
                            r"|dermatology_consultation_price)\}")


def _consultation_field_price(site, field):
    """Цена консультации из поля consultation.<field> файла site.yml. Запись та же, что у
    строк прайса, и проверяется тем же разбором: опечатка в цене роняет сборку, а не уходит
    на все страницы. Доплата «+…» — не цена консультации: это знак надбавки к процедуре."""
    key = f"site.yml: consultation.{field}"
    price = site["consultation"][field]
    try:
        value = pricing.price_value(price)
    except ValueError:
        raise ValueError(f"{key} — непонятная цена {price!r}, "
                         f"допустимая форма — «500 000 đ»") from None
    if value is None:
        raise ValueError(f"{key} — цена не задана")
    if price.strip().startswith(pricing.ADDON_MARK):
        raise ValueError(f"{key} — {price!r} записана как доплата «+…»")
    return price


def consultation_price(site):
    """Цена консультации косметолога: {consultation_price}."""
    return _consultation_field_price(site, "price")


def dermatology_consultation_price(site):
    """Цена консультации дерматолога: {dermatology_consultation_price}. Только в русском тексте."""
    return _consultation_field_price(site, "dermatology_price")


def content_tokens(price=None, consultation=None, dermatology=None):
    """Плейсхолдеры текстов content.yml, кроме мессенджеров: цена услуги или направления
    из prices.json (pricing.price_hint) и цены консультаций косметолога и дерматолога
    из site.yml.
    Мессенджеры пишутся только как href="{whatsapp}" и раскрываются в
    contacts.fill_contact_links — с текстом страницы и метками. Плейсхолдер мессенджера
    в другом месте остаётся нераскрытым, и fill_tokens роняет сборку."""
    tokens = {"{price}": price, "{consultation_price}": consultation,
              "{dermatology_consultation_price}": dermatology}
    return {token: value for token, value in tokens.items() if value}


def fill_tokens(text, tokens):
    """Подставляет значения плейсхолдеров. Нераскрытый плейсхолдер — ошибка сборки:
    иначе фигурная скобка уезжает в текст страницы и её видит посетитель."""
    for token, value in tokens.items():
        text = text.replace(token, value)
    if PLACEHOLDER_RE.search(text):
        raise ValueError(f"Нераскрытый плейсхолдер в тексте content.yml: {text[:80]!r}")
    return text


def render_faq(ctx, faq, price=None, page=None):
    """Финализирует HTML-ответы FAQ: ссылки на мессенджеры получают текст страницы
    и метки (contacts.fill_contact_links), остальные плейсхолдеры подставляются
    (см. content_tokens), внутренние ссылки href="/<идентификатор>/" переводятся
    в адреса языка страницы. Название страницы для текста обращения берётся из её данных
    page — тем же путём, что и в шаблонах (contacts.page_contact_message)."""
    site_contacts = ctx.site["contacts"]
    message = contacts.page_contact_message(ctx.locale, page)
    tokens = content_tokens(price, consultation_price(ctx.site),
                            dermatology_consultation_price(ctx.site))

    def finish(answer):
        answer = contacts.fill_contact_links(answer, site_contacts, message)
        return ctx.routes.localize_links(ctx.locale, fill_tokens(answer, tokens))

    return [{"q": item["q"], "a": finish(item["a"])} for item in faq]


def _category_cards(ctx):
    """Карточки направлений главной: разделы с подписью «от …». Цена — та же, что в ответе
    «Сколько стоит» раздела (_category_price_hint), так что цифры не расходятся."""
    return [{**cat, "price_hint": _category_price_hint(ctx, cat)}
            for cat in ctx.content["categories"]]


def build_home(ctx):
    home = ctx.content["home"]
    home["faq"] = render_faq(ctx, home.get("faq", []))
    for item in home.get("popular", []):
        item["price"] = pricing.popular_price(ctx.prices, item["slug"], item["name"],
                                              ctx.locale.format_from)
        item["name_text"] = ctx.price_translation.text(item["slug"], "names", item["name"])
    schema_json = (ctx.schema([schema.faq_node(home["faq"])])
                   if home["faq"] else ctx.schema())
    page = {"id": HOME, "url": ctx.path(HOME),
            "seo_title": home.get("seo_title", ctx.t("home.seo_title_default")),
            "seo_desc": home.get("seo_desc", ""), "schema_json": schema_json,
            "hero_image": "/assets/img/hero.webp",  # LCP-элемент → preload в base.html.j2
            "hero_stem": "hero", "hero_slot": "home_hero"}
    return ctx.env.get_template("home.html.j2").render(
        site=ctx.site, page=page, home=home, categories=_category_cards(ctx))


def _service_crumbs(ctx, service_id, svc, cat):
    crumbs = [{"name": ctx.t("nav.home"), "url": ctx.url(HOME)}]
    if cat["is_page"]:
        crumbs.append({"name": cat["title"], "url": ctx.url(cat["page_id"])})
    crumbs.append({"name": svc["title"], "url": ctx.url(service_id)})
    return crumbs


def _service_node(ctx, service_id, svc, cat, sections):
    """Узел Service с ценами: диапазон и каталог позиций из прайса."""
    currency = ctx.site["business"].get("currency")
    offers = pricing.offer_sections(sections, ctx.t("service.price_section_default"))
    catalog_name = ctx.t("service.catalog_name", title=svc["title"])
    catalog = schema.offer_catalog_node(catalog_name, offers, currency) if offers else None
    return schema.service_node(
        svc["title"], svc["intro"],
        {"@id": ctx.site["base_url"] + "/" + schema.BUSINESS_ID},
        ctx.site["business"]["address"]["locality"],
        pricing.price_aggregate(sections, currency), catalog,
        url=ctx.url(service_id),
        image=f"{ctx.site['base_url']}/assets/img/{svc['hero_image']}.webp",
        service_type=cat["title"])


def _prepare_service_texts(ctx, svc, hint, page):
    """Подставляет цену и контакты в тексты услуги, собирает сравнительную таблицу."""
    if svc.get("price_lead"):
        svc["price_lead"] = fill_tokens(svc["price_lead"], content_tokens(hint))
    if svc.get("compare"):
        svc["compare"]["rows"] = pricing.compare_rows(
            svc["compare"]["rows"], ctx.content["services"], ctx.prices, ctx.locale.format_from)
    if svc.get("faq"):
        svc["faq"] = render_faq(ctx, svc["faq"], hint, page)


def service_price_line(ctx, sections):
    """Строка под заголовком услуги: низшая цена из прайса и слова о записи. Цифру даёт
    pricing.price_summary — тот же выбор, что у «от …» в ответе «Сколько стоит». Одна цена
    на всю услугу — строка без «от». Нет цен — None, и строки на странице нет."""
    summary = pricing.price_summary(sections)
    if summary is None:
        return None
    price, is_range = summary
    return ctx.t("service.price_line_from" if is_range else "service.price_line_exact",
                 price=price)


def build_service(ctx, service_id):
    svc = ctx.content["services"][service_id]
    cat = taxonomy.category_of(ctx.content, service_id)
    sections = ctx.prices.get(service_id, [])
    # Комбо узнаётся по русскому названию, поэтому перевод — после price_view.
    view = ctx.price_translation.translate_sections(service_id, pricing.price_view(sections))
    nodes = [schema.breadcrumb_node(_service_crumbs(ctx, service_id, svc, cat)),
             _service_node(ctx, service_id, svc, cat, view)]
    page = {"id": service_id, "url": ctx.path(service_id),
            contacts.PAGE_TITLE_KEY: svc["title"]}
    hint = pricing.price_hint(sections, ctx.locale.format_from)
    _prepare_service_texts(ctx, svc, hint, page)
    if svc.get("faq"):
        nodes.append(schema.faq_node(svc["faq"]))
    # Заголовок выдачи может содержать {price} — ту же цену «от …», что в строке под h1.
    # С 06.12.2026 цен в заголовках нет (решение владельца: возврат к заголовкам до 25.11);
    # подстановка оставлена, чтобы {price} в заголовке не ушёл на сайт как есть.
    page.update({"seo_title": fill_tokens(svc["seo_title"], content_tokens(hint)),
                 "seo_desc": svc["seo_desc"],
                 "schema_json": ctx.schema(nodes),
                 "hero_image": f"/assets/img/{svc['hero_image']}.webp",  # LCP → preload
                 "hero_stem": svc["hero_image"], "hero_slot": "service_hero"})
    return ctx.env.get_template("service.html.j2").render(
        site=ctx.site, page=page, svc=svc, slug=service_id, category=cat,
        sections=view, services=ctx.content["services"],
        price_line=service_price_line(ctx, sections))


def _category_price_hint(ctx, cat):
    """Цена направления одной строкой: «от» самой низкой цены среди его услуг.
    price_names направления сужает отбор до позиций с этими названиями: самая дешёвая
    позиция услуг может не относиться к теме направления (эндосфера лица в коррекции фигуры)."""
    sections = [sec for service_id in cat["services"] for sec in ctx.prices.get(service_id, [])]
    if cat.get("price_names"):
        sections = pricing.named_positions(sections, cat["price_names"])
    return pricing.price_hint(sections, ctx.locale.format_from)


def build_category(ctx, cat):
    crumbs = [{"name": ctx.t("nav.home"), "url": ctx.url(HOME)},
              {"name": cat["title"], "url": ctx.url(cat["page_id"])}]
    service_urls = [ctx.url(service_id) for service_id in cat["services"]]
    nodes = [schema.breadcrumb_node(crumbs), schema.item_list_node(cat["title"], service_urls)]
    page = {"id": cat["page_id"], "url": cat["url"], contacts.PAGE_TITLE_KEY: cat["title"]}
    if cat.get("faq"):
        cat["faq"] = render_faq(ctx, cat["faq"], _category_price_hint(ctx, cat), page)
        nodes.append(schema.faq_node(cat["faq"]))
    page.update({"seo_title": cat["seo_title"], "seo_desc": cat["seo_desc"],
                 "schema_json": ctx.schema(nodes)})
    return ctx.env.get_template("category.html.j2").render(
        site=ctx.site, page=page, cat=cat, services=ctx.content["services"],
        categories=ctx.content["categories"])


def _booking_cards(ctx):
    """Карточки «Услуги и цены» страницы записи: раздел, услуга и цена одной строкой —
    та же, что в сравнительной таблице и llms.txt (pricing.price_hint): одна цена
    на услугу — она сама, несколько — «от» самой низкой. Порядок — как в меню."""
    services = ctx.content["services"]
    return [{"id": service_id, "category": cat["title"], "title": services[service_id]["title"],
             "price": pricing.price_hint(ctx.prices.get(service_id, []), ctx.locale.format_from)}
            for cat in ctx.content["categories"] for service_id in cat["services"]]


def _booking_crumbs(ctx):
    return [{"name": ctx.t("nav.home"), "url": ctx.url(HOME)},
            {"name": ctx.t("nav.booking"), "url": ctx.url(BOOKING)}]


def _prepare_booking_texts(ctx, booking, page):
    """Цены консультаций в абзац блока «Консультация», ссылки и цены — в ответы FAQ."""
    consultation = booking["consultation"]
    consultation["text"] = fill_tokens(consultation["text"], content_tokens(
        consultation=consultation_price(ctx.site),
        dermatology=dermatology_consultation_price(ctx.site)))
    booking["faq"] = render_faq(ctx, booking["faq"], page=page)


def build_booking(ctx):
    """Страница записи. Название страницы для текста обращения не задано: сюда приходят
    из карточки Google Карт и профиля Instagram, не выбрав услугу, — текст общий."""
    booking = ctx.content["booking"]
    page = {"id": BOOKING, "url": ctx.path(BOOKING)}
    _prepare_booking_texts(ctx, booking, page)
    nodes = [schema.breadcrumb_node(_booking_crumbs(ctx)),
             schema.contact_page_node(ctx.site["base_url"], ctx.url(BOOKING),
                                      booking["title"], booking["seo_desc"]),
             schema.faq_node(booking["faq"])]
    page.update({"seo_title": booking["seo_title"], "seo_desc": booking["seo_desc"],
                 "schema_json": ctx.schema(nodes)})
    return ctx.env.get_template("booking.html.j2").render(
        site=ctx.site, page=page, booking=booking, cards=_booking_cards(ctx))


# Контакты оператора в тексте политики (data/locales/<код>/privacy.html). Плейсхолдер —
# имя поля contacts из site.yml в фигурных скобках; {telegram_handle} и {instagram_handle} —
# имя аккаунта из адреса канала. Ссылки остаются голыми адресами, без текста обращения
# и меток Метрики: это контакты для вопросов о данных, а не кнопки записи
# (check_contacts.LEGAL_TEXT_CLASS).
PRIVACY_CONTACT_FIELDS = ("whatsapp_url", "whatsapp_phone", "telegram_url", "instagram_url",
                          "privacy_email")
PRIVACY_HANDLE_FIELDS = {"telegram_handle": "telegram_url", "instagram_handle": "instagram_url"}
PRIVACY_PLACEHOLDER_RE = re.compile(r"\{[a-z_]+\}")


def privacy_tokens(site_contacts):
    """Плейсхолдеры политики: {плейсхолдер: значение} из contacts файла site.yml."""
    tokens = {f"{{{field}}}": site_contacts[field] for field in PRIVACY_CONTACT_FIELDS}
    tokens.update({f"{{{handle}}}": contacts.account_handle(site_contacts[url_field])
                   for handle, url_field in PRIVACY_HANDLE_FIELDS.items()})
    return tokens


def fill_privacy(privacy_body, site_contacts):
    """Текст политики с контактами оператора из site.yml. Нераскрытый плейсхолдер — ошибка
    сборки: иначе фигурная скобка уезжает в текст политики и её видит посетитель."""
    text = str(privacy_body)
    for token, value in privacy_tokens(site_contacts).items():
        text = text.replace(token, str(escape(value)))
    leftover = PRIVACY_PLACEHOLDER_RE.search(text)
    if leftover:
        raise ValueError(f"Нераскрытый плейсхолдер в тексте политики: {leftover.group(0)}")
    return Markup(text)


def _noindex_page(ctx, page_id, title_key):
    """Служебная страница: закрыта от индексации, разметка — только общий граф бизнеса."""
    return {"id": page_id, "url": ctx.path(page_id), "seo_title": ctx.t(title_key),
            "seo_desc": "", "schema_json": ctx.schema(), "noindex": True}


def build_privacy(ctx, privacy_body):
    page = _noindex_page(ctx, PRIVACY, "privacy.seo_title")
    return ctx.env.get_template("privacy.html.j2").render(
        site=ctx.site, page=page,
        privacy_body=fill_privacy(privacy_body, ctx.site["contacts"]))


def build_not_found(ctx):
    page = _noindex_page(ctx, NOT_FOUND, "not_found.seo_title")
    return ctx.env.get_template("404.html.j2").render(site=ctx.site, page=page)


def build_all(ctx, privacy_body):
    """Все страницы языка: пары (идентификатор, HTML) в порядке сборки."""
    yield HOME, build_home(ctx)
    for service_id in ctx.content["services"]:
        yield service_id, build_service(ctx, service_id)
    for cat in ctx.content["categories"]:
        if cat["is_page"]:
            yield cat["page_id"], build_category(ctx, cat)
    yield BOOKING, build_booking(ctx)
    yield PRIVACY, build_privacy(ctx, privacy_body)
    yield NOT_FOUND, build_not_found(ctx)
