"""Цены: разбор строк прайса, вилка «от – до», диапазон, цена одной строкой, признак комбо.

Единственный источник цен — data/prices.json. Здесь нет ни одной цифры и почти ни
одного слова на языке сайта: подпись «от …» и название раздела по умолчанию приходят
от вызывающего, из строк языка. Исключение одно: комбо узнаётся по русскому названию
из prices.json (COMBO_RE).
"""
import re
from collections import namedtuple

ADDON_MARK = "+"  # «+350 000 đ» — надбавка к процедуре, а не её самостоятельная цена
CURRENCY_SIGN = "đ"
RANGE_DASH = "–"  # среднее тире: вилка пишется «1 600 000 – 2 080 000 đ»
PRICE_RE = re.compile(r"^\+?\d[\d ]*đ$")  # допустимая запись цены одним числом
AMOUNT_PATTERN = r"\d+(?: \d+)*"
RANGE_RE = re.compile(rf"^({AMOUNT_PATTERN}) {RANGE_DASH} ({AMOUNT_PATTERN}) {CURRENCY_SIGN}$")
ANY_DASH_RE = re.compile(r"[-\u2010-\u2015\u2212]")  # дефис, все тире и минус: так вилку пишут «не так»
COMBO_RE = re.compile(r"^(КОМБО|Комбо)")  # признак считается по русскому названию из прайса


# low — нижняя граница; high — верхняя, у цены одним числом её нет (None).
PriceBounds = namedtuple("PriceBounds", "low high")

SINGLE_PRICE_FORMS = "«1 500 000 đ», «+350 000 đ»"
RANGE_PRICE_FORM = f"«1 600 000 {RANGE_DASH} 2 080 000 {CURRENCY_SIGN}»"


def _amount(text):
    return int(re.sub(r"[^\d]", "", text))


def _range_bounds(price, match):
    low, high = (_amount(group) for group in match.groups())
    if low > high:
        raise ValueError(f"Вилка цены в prices.json: {price!r} — нижняя граница больше верхней.")
    return PriceBounds(low, high)


def _unknown_price(price, text):
    """Ошибка непонятной цены: вилку, записанную не по форме, объясняем отдельно."""
    if ANY_DASH_RE.search(text):
        if text.startswith(ADDON_MARK):
            raise ValueError(f"Непонятная цена в prices.json: {price!r}. "
                             f"Надбавка «{ADDON_MARK}…» вилкой быть не может.")
        raise ValueError(f"Непонятная цена в prices.json: {price!r}. Вилка записывается "
                         f"только так — {RANGE_PRICE_FORM}: среднее тире ({RANGE_DASH}), по одному "
                         f"пробелу с каждой стороны, {CURRENCY_SIGN} один раз в конце.")
    raise ValueError(f"Непонятная цена в prices.json: {price!r}. Допустимые формы — "
                     f"{SINGLE_PRICE_FORMS}, вилка {RANGE_PRICE_FORM} или пустая строка.")


def parse_price(price):
    """Цена строкой из прайса → PriceBounds. «1 500 000 đ» → (1500000, None),
    «1 600 000 – 2 080 000 đ» → (1600000, 2080000). Пустая цена — None (позиция без цены).
    Любая другая форма — ошибка сборки: просто вырезать цифры нельзя, иначе
    «1 000 000 – 2 000 000 đ» молча уедет в разметку как 10000002000000."""
    text = price.strip()
    if not text:
        return None
    match = RANGE_RE.match(text)
    if match:
        return _range_bounds(price, match)
    if not PRICE_RE.match(text):
        _unknown_price(price, text)
    return PriceBounds(_amount(text), None)


def price_value(price):
    """Цена позиции числом: «1 500 000 đ» → 1500000. У вилки это нижняя граница —
    везде, где сайт пишет «от …», позиция стоит столько. Пустая цена — None."""
    bounds = parse_price(price)
    return None if bounds is None else bounds.low


def price_ceiling(price):
    """Наибольшая цена позиции числом: верхняя граница вилки, у цены одним числом — она же.
    Пустая цена — None."""
    bounds = parse_price(price)
    return None if bounds is None else (bounds.high if bounds.high is not None else bounds.low)


def is_price_range(price):
    """Цена записана вилкой «от – до». Пустая цена вилкой не является."""
    bounds = parse_price(price)
    return bounds is not None and bounds.high is not None


def lower_price_text(price):
    """Цена позиции, как её пишет сайт после «от …»: у вилки — нижняя граница
    с валютой («1 600 000 – 2 080 000 đ» → «1 600 000 đ»), иначе та же строка.
    Верхняя граница видна только в строке прайса."""
    text = price.strip()
    if not is_price_range(text):
        return text
    return f"{RANGE_RE.match(text).group(1)} {CURRENCY_SIGN}"


def is_addon(item):
    """Позиция, которую нельзя купить как саму услугу: надбавка к процедуре
    или сопутствующий товар. Часть видна по строке цены («+350 000 đ»), часть —
    нет: «Костюм для LPG — 400 000 đ» выглядит обычной ценой, но услугой не
    является. Такие помечены в прайсе флагом addon вручную."""
    return bool(item.get("addon")) or item["price"].strip().startswith(ADDON_MARK)


def price_aggregate(sections, currency):
    """Диапазон цен услуги (min/max/кол-во) для AggregateOffer — из строк прайса.
    Доплаты в диапазон не входят: иначе lowPrice занижает «услуги от» до надбавки,
    которую нельзя купить отдельно. Позиция с вилкой даёт диапазону обе границы:
    нижнюю — в lowPrice, верхнюю — в highPrice. Возвращает None, если цен нет."""
    prices = [item["price"] for sec in sections for item in sec["items"]
              if not is_addon(item) and price_value(item["price"]) is not None]
    if not prices:
        return None
    return {"low": min(map(price_value, prices)), "high": max(map(price_ceiling, prices)),
            "count": len(prices), "currency": currency}


def price_summary(sections):
    """Низшая цена услуги и признак «цен несколько»: (цена строкой, True), одна цена
    на всю услугу — (цена, False), нет цен — None. Доплаты не в счёт: надбавку нельзя
    заплатить вместо услуги. Цена позиции с вилкой — её нижняя граница, и сама вилка —
    «цен несколько»: «от» верно и для единственной позиции с вилкой. Единственное место,
    где выбирается минимум: подпись «от …» в ответе FAQ, строка под заголовком услуги
    и карточки направлений берут цифру отсюда."""
    values = [item["price"].strip() for sec in sections for item in sec["items"]
              if not is_addon(item) and price_value(item["price"]) is not None]
    if not values:
        return None
    is_several = len(set(values)) > 1 or any(map(is_price_range, values))
    return lower_price_text(min(values, key=price_value)), is_several


def price_hint(sections, format_from):
    """Цена услуги одной строкой — для мест вне прайса: сравнительной таблицы,
    подводки к ценам, llms.txt. Одна цена на всю услугу — показываем её, несколько
    разных — «от <минимальной>», как на карточках «Популярное». Нет цен — None."""
    summary = price_summary(sections)
    if summary is None:
        return None
    price, is_range = summary
    return format_from(price) if is_range else price


def named_positions(sections, names):
    """Разделы прайса только с позициями из списка названий. Названия, которого нет
    в прайсе, — ошибка сборки: опечатка иначе молча вернула бы цену всех позиций."""
    missing = set(names) - {item["name"] for sec in sections for item in sec["items"]}
    if missing:
        raise ValueError(f"В прайсе нет позиций {sorted(missing)}")
    return [{**sec, "items": [item for item in sec["items"] if item["name"] in names]}
            for sec in sections]


def compare_rows(rows, services, prices, format_from):
    """Строки сравнительной таблицы: название услуги берётся из content.yml,
    цена — из prices.json. Второго источника цен не появляется, поэтому таблица
    не расходится с прайсом. Неизвестный слаг или услуга без цены — ошибка сборки:
    пустая строка в таблице хуже упавшей сборки."""
    result = []
    for row in rows:
        slug = row["slug"]
        if slug not in services:
            raise ValueError(f"Сравнительная таблица: в content.yml нет услуги {slug!r}")
        hint = price_hint(prices.get(slug, []), format_from)
        if hint is None:
            raise ValueError(f"Сравнительная таблица: у услуги {slug!r} нет цены в прайсе")
        result.append({"title": services[slug]["title"], "task": row["task"], "price": hint})
    return result


def popular_price(prices, slug, name, format_from):
    """Цена для карточки «Популярное» на главной. Одноимённые позиции есть в разных
    разделах прайса с разной ценой (эпиляция у женщин и мужчин) — тогда показываем
    «от <минимальной>»: молча взять первую значит показать мужчине женскую цену.
    Позиции нет в прайсе — ошибка сборки, иначе карточка уедет в прод без цены."""
    matches = [item["price"] for sec in prices.get(slug, []) for item in sec["items"]
               if item["name"] == name]
    if not matches:
        raise ValueError(f"«Популярное»: в прайсе {slug} нет позиции {name!r}")
    if len(set(matches)) == 1 and not is_price_range(matches[0]):
        return matches[0]
    return format_from(lower_price_text(min(matches, key=price_value)))


def offer_sections(sections, default_title):
    """Разделы прайса для JSON-LD: цена числом, название и описание — дословно.
    Позиции без цифр в цене пропускаем (нечего утверждать о цене). У позиции с вилкой
    price — нижняя граница, а верхняя лежит в price_max; у позиции с одним числом
    ключа price_max нет вовсе.

    Доплаты и сопутствующие товары в каталог не идут. Раньше шли, и надбавка
    «+350 000 đ» уезжала в разметку как Offer с price 350000: знак «+» теряется,
    остаётся полноценная цена услуги, которой нет. Описание («Дополнительно
    к процедурам») этого не лечит — цену читает машина, а не человек. Заодно
    каталог сходится с AggregateOffer: offerCount считается по тому же отбору."""
    result = []
    for sec in sections:
        items = [_offer_item(item) for item in sec["items"]
                 if not is_addon(item) and price_value(item["price"]) is not None]
        if items:
            result.append({"title": sec.get("section") or default_title, "items": items})
    return result


def _offer_item(item):
    offer = {"name": item["name"], "desc": item.get("desc", ""),
             "price": price_value(item["price"])}
    if is_price_range(item["price"]):
        offer["price_max"] = price_ceiling(item["price"])
    return offer


def is_combo(item):
    """Комбо-набор: в прайсе выводится карточкой, а не строкой таблицы."""
    return COMBO_RE.match(item["name"]) is not None


def price_view(sections):
    """Разделы прайса для шаблона: те же позиции с признаками комбо и вилки. Признаки
    считаются здесь, а не регуляркой в шаблоне: шаблон не должен знать ни язык названий,
    ни запись цены."""
    return [{**sec, "items": [{**item, "is_combo": is_combo(item),
                               "is_range": is_price_range(item["price"])}
                              for item in sec["items"]]}
            for sec in sections]
