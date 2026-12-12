import json, re, urllib.parse, yaml
from pathlib import Path
from markupsafe import Markup
from jinja2 import Environment, FileSystemLoader, select_autoescape
import contacts, images, indexnow, language_redirect, language_switch, long_words, page_changes, pages, sitewide, taxonomy, translation, typography
from locales import load_locale, load_privacy, localized_site
from routes import NOT_FOUND, Routes

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "vn.neva.beauty"
ICONS = OUT / "assets" / "icons"

# Фон бренда (токен --bg из assets/css/tokens.css). Один источник для meta theme-color
# и для манифеста: браузер красит им адресную строку и заставку, и оба должны совпадать
# с реальным фоном страницы, иначе при запуске видна цветная вспышка.
THEME_COLOR = "#FBF4F0"

def icon(name, cls="icon"):
    svg = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    # Strip license comment, collapse multiline <svg ...> tag, replace class attribute
    svg = re.sub(r'<!--.*?-->\s*', '', svg, flags=re.DOTALL)
    svg = re.sub(r'<svg\s+', '<svg ', svg, count=1)
    svg = re.sub(r'<svg ([^>]*?)class="[^"]*"', f'<svg class="{cls}"', svg, count=1)
    return Markup(svg)

def load():
    site = yaml.safe_load((ROOT/"data/site.yml").read_text(encoding="utf-8"))
    content = yaml.safe_load((ROOT/"data/content.yml").read_text(encoding="utf-8"))
    prices = json.loads((ROOT/"data/prices.json").read_text(encoding="utf-8"))
    return site, content, prices

def load_locales(site):
    """Языки сайта в порядке site.yml; первый — основной. Список обязателен: молчаливое
    значение по умолчанию спрятало бы опечатку и расходилось бы с check_prices.py."""
    codes = site.get("locales")
    if not codes:
        raise ValueError("В site.yml не задан список языков locales (первый — основной)")
    return [load_locale(code) for code in codes]

def load_x_default_locale(site):
    """Язык для hreflang="x-default". Обязателен по той же причине, что и locales."""
    code = site.get("x_default_locale")
    if not code:
        raise ValueError("В site.yml не задан x_default_locale (язык для hreflang x-default)")
    return code

def write(path: Path, html: str):
    """Пишет файл сайта и печатает его путь от корня репозитория."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    print("→", path.relative_to(OUT.parent))

def write_page(path: Path, html: str) -> bool:
    """Пишет страницу и возвращает True, если она изменилась по существу (нужно для lastmod
    в sitemap). Новый отпечаток бандла `?v=` не в счёт (page_changes): правка одного CSS
    не передатирует сайт, а ссылка с новым отпечатком всё равно попадает в файл."""
    previous_html = path.read_text(encoding="utf-8") if path.exists() else None
    write(path, html)
    return page_changes.is_changed(html, previous_html)

def make_env(locale, routes, base_path, site):
    """Окружение Jinja одного языка: строки интерфейса и адреса берутся из языка."""
    e = Environment(loader=FileSystemLoader(ROOT/"templates"),
                    autoescape=select_autoescape(["html","j2"]))
    e.globals.update(
        icon=icon, theme_color=THEME_COLOR, base_path=base_path, locale=locale,
        t=locale.t, href=lambda page_id: routes.href(locale, page_id),
        language_links=lambda page: language_switch.language_links(routes, locale, page["id"]),
        language_redirect_config=lambda page: language_redirect.config(site, routes, locale, page["id"]),
        language_storage_key=language_redirect.STORAGE_KEY,
        language_source_key=language_redirect.SOURCE_KEY,
        language_source_target_key=language_redirect.SOURCE_TARGET_KEY,
        language_source_ttl_ms=language_redirect.SOURCE_TTL_MS,
        # Корневая 404 переадресует неизвестные адреса чужого языка на его 404.
        not_found_redirects=lambda page: (
            routes.not_found_redirects(locale) if page["id"] == NOT_FOUND else []),
        # Ссылка связи: адрес с текстом страницы и метки канала и места (contacts.py).
        contact=lambda channel, place, page: contacts.link_attrs(
            site["contacts"], channel, place,
            contacts.page_contact_message(locale, page)),
        alternates=routes.alternates, x_default=routes.x_default,
        # og:locale других языков для og:locale:alternate — в порядке таблицы маршрутов.
        alternate_og_locales=[other.og_locale for other in routes.locales
                              if other.code != locale.code],
        # Адаптивные картинки: ширины, sizes и пропорции берутся из images.py — оттуда же
        # make_images.py режет производные, поэтому разметка и файлы не разъезжаются.
        srcset=lambda stem, slot: images.srcset(stem, slot, base_path),
        img_sizes=images.sizes, img_width=images.width, img_height=images.height,
        card_image=images.related_stem,
        asset=lambda path: sitewide.asset_url(OUT, base_path, path),
    )
    # Мягкие переносы в словах от 20 букв названий прайса — по решению владельца (long_words.py).
    e.filters["long_word_breaks"] = lambda text: long_words.soft_hyphenate(text, locale.code)
    return e

def build_locale(site, content, prices, locale, routes, base_path, main_locale):
    """Собирает все страницы одного языка. Возвращает ({путь: изменилась ли страница
    по существу — write_page}, контент языка). Контент языка — копия мастера или мастер
    с накладкой перевода (translation.prepare): сборка подставляет в тексты цены и ссылки,
    и следующий язык должен получить исходник, а не раскрытые плейсхолдеры."""
    language = translation.prepare(site, content, prices, locale, main_locale)
    site = localized_site(site, locale)
    content = language.content
    taxonomy.enrich_categories(content, routes, locale)
    taxonomy.fill_related(content)
    site["nav"] = taxonomy.build_nav(content, routes, locale)
    ctx = pages.BuildContext(site, content, prices, language.prices, locale, routes,
                             make_env(locale, routes, base_path, site),
                             [item.html_lang for item in routes.locales])
    changed = {}
    for page_id, html in pages.build_all(ctx, load_privacy(locale.code)):
        html = typography.bind_short_words(html, locale.html_lang)
        changed[routes.path(locale, page_id)] = write_page(OUT / routes.out_file(locale, page_id), html)
    return changed, content

def write_sitewide(site, contents, prices, locales, routes, changed, urls, base_path):
    """Файлы уровня сайта: sitemap, llms.txt (раздел на каждый язык), файл-ключ IndexNow, манифест каждого языка."""
    sitemap_path = OUT/"sitemap.xml"
    known_lastmods = sitewide.previous_lastmods(sitemap_path)  # читаем до перезаписи
    write(sitemap_path, sitewide.build_sitemap(site["base_url"], urls, changed, known_lastmods))
    write(OUT/"llms.txt", sitewide.build_llms_file(site, contents, prices, locales, routes))
    write(OUT/indexnow.key_file_name(site["indexnow"]), indexnow.key_file_content(site["indexnow"]))
    for stale_key_file in indexnow.stale_key_files(OUT, site["indexnow"]):
        stale_key_file.unlink()
    for locale in locales:
        manifest = sitewide.build_manifest(localized_site(site, locale), base_path,
                                           THEME_COLOR, locale.url_prefix)
        write(OUT/locale.url_prefix.lstrip("/")/"site.webmanifest", manifest)
    # CNAME — боевой домен для GitHub Pages. Кладём в артефакт, иначе workflow-деплой
    # каждый раз сбрасывает кастомный домен в настройках Pages. Хост берём из base_url.
    write(OUT/"CNAME", urllib.parse.urlsplit(site["base_url"]).netloc + "\n")

def main():
    site, content, prices = load()
    # Префикс пути для ссылок на ассеты/страницы: пусто на боевом домене (сайт в корне),
    # "/vn.neva.beauty" для превью на GitHub Pages по подпути проекта. SEO-URL не трогает.
    base_path = site.get("base_path", "").rstrip("/")
    locales = load_locales(site)
    routes = Routes(locales, taxonomy.page_ids(content), site["base_url"],
                    load_x_default_locale(site), base_path)
    sitewide.build_css_bundle(OUT)  # до страниц: отпечаток бандла стоит в каждой
    changed, urls, contents = {}, [], {}
    for locale in locales:
        locale_changed, contents[locale.code] = build_locale(
            site, content, prices, locale, routes, base_path, locales[0])
        changed.update(locale_changed)
        urls += sitewide.sitemap_paths(contents[locale.code], routes, locale)
    write_sitewide(site, contents, prices, locales, routes, changed, urls, base_path)

if __name__ == "__main__":
    main()
