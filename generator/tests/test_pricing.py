import copy
import unittest

import build
import pricing

SECTIONS = [
    {"section": "Цены - Женщины", "items": [
        {"name": "КОМБО 1 (подмышки, голени)", "desc": "", "price": "1 600 000 đ"},
        {"name": "Лоб", "desc": "", "price": "150 000 đ"},
        {"name": "Сыворотка", "desc": "Дополнительно к процедурам", "price": "+350 000 đ"},
        {"name": "Костюм для LPG", "desc": "", "price": "400 000 đ", "addon": True},
        {"name": "Консультация", "desc": "", "price": ""},
    ]},
    {"section": "Цены - Мужчины", "items": [
        {"name": "Лоб", "desc": "", "price": "200 000 đ"},
    ]},
]
SINGLE = [{"items": [{"name": "Карбоновый пилинг", "desc": "", "price": "1 100 000 đ"}]}]
HAIR = [{"section": "Цены", "items": [
    {"name": "Короткие волосы", "desc": "1 час", "price": "1 600 000 – 2 080 000 đ"},
    {"name": "Средние волосы", "desc": "2 часа", "price": "2 300 000 – 2 990 000 đ"},
    {"name": "Длинные волосы", "desc": "2 часа 30 минут", "price": "3 000 000 – 3 900 000 đ"},
]}]
ONE_HAIR_RANGE = [{"items": [{"name": "Волосы", "desc": "", "price": "1 600 000 – 2 080 000 đ"}]}]


def from_ru(price):
    return f"от {price}"


class PriceValueTest(unittest.TestCase):
    def test_plain_price(self):
        self.assertEqual(pricing.price_value("1 500 000 đ"), 1500000)

    def test_addon_price(self):
        self.assertEqual(pricing.price_value("+350 000 đ"), 350000)

    def test_empty_price_is_none(self):
        self.assertIsNone(pricing.price_value("  "))

    def test_hyphen_instead_of_dash_is_error(self):
        with self.assertRaisesRegex(ValueError, "Непонятная цена"):
            pricing.price_value("1 000 000 - 2 000 000 đ")


class PriceRangeParseTest(unittest.TestCase):
    RANGE = "1 600 000 – 2 080 000 đ"

    def test_range_gives_both_bounds(self):
        self.assertEqual(pricing.parse_price(self.RANGE), pricing.PriceBounds(1600000, 2080000))

    def test_single_price_has_no_upper_bound(self):
        self.assertEqual(pricing.parse_price("1 500 000 đ"), pricing.PriceBounds(1500000, None))

    def test_empty_price_is_none(self):
        self.assertIsNone(pricing.parse_price(""))

    def test_price_value_of_range_is_lower_bound(self):
        self.assertEqual(pricing.price_value(self.RANGE), 1600000)

    def test_ceiling_of_range_is_upper_bound(self):
        self.assertEqual(pricing.price_ceiling(self.RANGE), 2080000)

    def test_ceiling_of_single_price_is_the_price(self):
        self.assertEqual(pricing.price_ceiling("1 500 000 đ"), 1500000)

    def test_ceiling_of_empty_price_is_none(self):
        self.assertIsNone(pricing.price_ceiling(""))

    def test_is_range(self):
        self.assertTrue(pricing.is_price_range(self.RANGE))
        self.assertFalse(pricing.is_price_range("1 500 000 đ"))
        self.assertFalse(pricing.is_price_range(""))

    def test_equal_bounds_are_allowed(self):
        self.assertEqual(pricing.parse_price("1 000 000 – 1 000 000 đ"),
                         pricing.PriceBounds(1000000, 1000000))

    def test_lower_bound_text_keeps_the_writing_of_the_number(self):
        self.assertEqual(pricing.lower_price_text(self.RANGE), "1 600 000 đ")
        self.assertEqual(pricing.lower_price_text(" 1 500 000 đ "), "1 500 000 đ")

    def test_every_other_writing_of_a_range_is_an_error(self):
        wrong = ["1 600 000 - 2 080 000 đ",       # дефис вместо тире
                 "1 600 000 — 2 080 000 đ",       # длинное тире
                 "1 600 000–2 080 000 đ",         # без пробелов вокруг тире
                 "1 600 000 –2 080 000 đ",        # пробел только перед тире
                 "1 600 000  –  2 080 000 đ",     # по два пробела
                 "1 600 000 đ – 2 080 000 đ",     # đ дважды
                 "1 600 000 – 2 080 000đ",        # đ без пробела
                 "1 600 000 – 2 080 000",         # нет валюты
                 "1 600 000 – đ",                 # нет верхней границы
                 "– 2 080 000 đ",                 # нет нижней границы
                 "1 600 000 – 2 080 000 – 3 000 000 đ",
                 "1 600 000\u00a0– 2 080 000 đ",   # неразрывный пробел вместо обычного
                 "от 1 600 000 до 2 080 000 đ"]
        for price in wrong:
            with self.subTest(price=price):
                with self.assertRaisesRegex(ValueError, "Непонятная цена"):
                    pricing.price_value(price)

    def test_error_names_the_right_form(self):
        with self.assertRaisesRegex(ValueError, "1 600 000 – 2 080 000 đ"):
            pricing.price_value("1 600 000 - 2 080 000 đ")

    def test_lower_bound_above_upper_is_error(self):
        with self.assertRaisesRegex(ValueError, "нижняя граница больше верхней"):
            pricing.price_value("2 080 000 – 1 600 000 đ")

    def test_addon_cannot_be_a_range(self):
        with self.assertRaisesRegex(ValueError, "вилкой быть не может"):
            pricing.price_value("+350 000 – 500 000 đ")


class AddonTest(unittest.TestCase):
    def test_plus_sign_marks_addon(self):
        self.assertTrue(pricing.is_addon(SECTIONS[0]["items"][2]))

    def test_flag_marks_addon(self):
        self.assertTrue(pricing.is_addon(SECTIONS[0]["items"][3]))

    def test_regular_position_is_not_addon(self):
        self.assertFalse(pricing.is_addon(SECTIONS[0]["items"][1]))


class AggregateTest(unittest.TestCase):
    def test_range_skips_addons_and_empty_prices(self):
        self.assertEqual(pricing.price_aggregate(SECTIONS, "VND"),
                         {"low": 150000, "high": 1600000, "count": 3, "currency": "VND"})

    def test_no_prices_is_none(self):
        self.assertIsNone(pricing.price_aggregate([], "VND"))

    def test_range_positions_give_lowest_lower_and_highest_upper_bound(self):
        self.assertEqual(pricing.price_aggregate(HAIR, "VND"),
                         {"low": 1600000, "high": 3900000, "count": 3, "currency": "VND"})


class SummaryTest(unittest.TestCase):
    def test_several_prices_give_minimum_marked_as_range(self):
        self.assertEqual(pricing.price_summary(SECTIONS), ("150 000 đ", True))

    def test_single_price_is_not_a_range(self):
        self.assertEqual(pricing.price_summary(SINGLE), ("1 100 000 đ", False))

    def test_addons_and_empty_prices_are_not_counted(self):
        sections = [{"items": [{"name": "A", "price": "500 000 đ"},
                               {"name": "Добавка", "price": "+350 000 đ"},
                               {"name": "Без цены", "price": ""}]}]
        self.assertEqual(pricing.price_summary(sections), ("500 000 đ", False))

    def test_no_prices_is_none(self):
        self.assertIsNone(pricing.price_summary([]))

    def test_range_positions_give_lower_bound_of_the_cheapest(self):
        self.assertEqual(pricing.price_summary(HAIR), ("1 600 000 đ", True))

    def test_single_range_position_is_still_marked_as_range(self):
        self.assertEqual(pricing.price_summary(ONE_HAIR_RANGE), ("1 600 000 đ", True))


class HintTest(unittest.TestCase):
    def test_several_prices_give_from_minimum(self):
        self.assertEqual(pricing.price_hint(SECTIONS, from_ru), "от 150 000 đ")

    def test_single_price_is_shown_exactly(self):
        self.assertEqual(pricing.price_hint(SINGLE, from_ru), "1 100 000 đ")

    def test_no_prices_is_none(self):
        self.assertIsNone(pricing.price_hint([], from_ru))

    def test_range_positions_give_from_lower_bound(self):
        self.assertEqual(pricing.price_hint(HAIR, from_ru), "от 1 600 000 đ")

    def test_single_range_position_gives_from_lower_bound(self):
        self.assertEqual(pricing.price_hint(ONE_HAIR_RANGE, from_ru), "от 1 600 000 đ")

    def test_upper_bound_never_leaves_the_price_list(self):
        for sections in (HAIR, ONE_HAIR_RANGE):
            self.assertNotIn("2 080 000", pricing.price_hint(sections, from_ru))

    def test_from_label_comes_from_caller(self):
        self.assertEqual(pricing.price_hint(SECTIONS, lambda price: f"from {price}"),
                         "from 150 000 đ")


class PopularPriceTest(unittest.TestCase):
    def test_same_name_in_two_sections_gives_from_minimum(self):
        self.assertEqual(pricing.popular_price({"epil": SECTIONS}, "epil", "Лоб", from_ru),
                         "от 150 000 đ")

    def test_unique_name_gives_exact_price(self):
        name = "КОМБО 1 (подмышки, голени)"
        self.assertEqual(pricing.popular_price({"epil": SECTIONS}, "epil", name, from_ru),
                         "1 600 000 đ")

    def test_range_position_gives_from_lower_bound(self):
        self.assertEqual(pricing.popular_price({"hair": HAIR}, "hair", "Средние волосы", from_ru),
                         "от 2 300 000 đ")

    def test_same_name_with_different_ranges_gives_from_lowest_lower_bound(self):
        sections = [{"items": [{"name": "Лоб", "price": "300 000 – 400 000 đ"}]},
                    {"items": [{"name": "Лоб", "price": "200 000 – 900 000 đ"}]}]
        self.assertEqual(pricing.popular_price({"epil": sections}, "epil", "Лоб", from_ru),
                         "от 200 000 đ")

    def test_missing_position_is_error(self):
        with self.assertRaisesRegex(ValueError, "нет позиции"):
            pricing.popular_price({"epil": SECTIONS}, "epil", "Нос", from_ru)


class OfferSectionsTest(unittest.TestCase):
    def test_keeps_only_payable_positions(self):
        self.assertEqual(pricing.offer_sections(SECTIONS, "Цены"), [
            {"title": "Цены - Женщины", "items": [
                {"name": "КОМБО 1 (подмышки, голени)", "desc": "", "price": 1600000},
                {"name": "Лоб", "desc": "", "price": 150000}]},
            {"title": "Цены - Мужчины", "items": [
                {"name": "Лоб", "desc": "", "price": 200000}]},
        ])

    def test_default_title_for_unnamed_section(self):
        self.assertEqual(pricing.offer_sections(SINGLE, "Цены")[0]["title"], "Цены")

    def test_range_position_carries_both_bounds(self):
        self.assertEqual(pricing.offer_sections(HAIR, "Цены"), [
            {"title": "Цены", "items": [
                {"name": "Короткие волосы", "desc": "1 час", "price": 1600000, "price_max": 2080000},
                {"name": "Средние волосы", "desc": "2 часа", "price": 2300000, "price_max": 2990000},
                {"name": "Длинные волосы", "desc": "2 часа 30 минут", "price": 3000000,
                 "price_max": 3900000}]}])

    def test_single_price_position_has_no_upper_bound_key(self):
        for section in pricing.offer_sections(SECTIONS, "Цены"):
            for item in section["items"]:
                self.assertNotIn("price_max", item)


class CompareRowsTest(unittest.TestCase):
    SERVICES = {"epil": {"title": "Лазерная эпиляция"}}
    ROWS = [{"slug": "epil", "task": "Нежелательные волосы"}]

    def test_row_gets_title_and_price(self):
        rows = pricing.compare_rows(self.ROWS, self.SERVICES, {"epil": SECTIONS}, from_ru)
        self.assertEqual(rows, [{"title": "Лазерная эпиляция", "task": "Нежелательные волосы",
                                 "price": "от 150 000 đ"}])

    def test_unknown_service_is_error(self):
        with self.assertRaisesRegex(ValueError, "нет услуги"):
            pricing.compare_rows([{"slug": "net", "task": ""}], self.SERVICES, {}, from_ru)

    def test_service_without_price_is_error(self):
        with self.assertRaisesRegex(ValueError, "нет цены"):
            pricing.compare_rows(self.ROWS, self.SERVICES, {}, from_ru)


class ComboTest(unittest.TestCase):
    def test_combo_is_detected_by_name(self):
        self.assertTrue(pricing.is_combo({"name": "КОМБО 1 (подмышки)"}))
        self.assertTrue(pricing.is_combo({"name": "Комбо лицо"}))
        self.assertFalse(pricing.is_combo({"name": "Лоб"}))

    def test_price_view_marks_combos_without_touching_source(self):
        source = copy.deepcopy(SECTIONS)
        view = pricing.price_view(SECTIONS)
        self.assertTrue(view[0]["items"][0]["is_combo"])
        self.assertFalse(view[0]["items"][1]["is_combo"])
        self.assertEqual(view[0]["section"], "Цены - Женщины")
        self.assertEqual(SECTIONS, source)

    def test_price_view_marks_ranges(self):
        items = pricing.price_view(HAIR + SINGLE)
        self.assertTrue(all(item["is_range"] for item in items[0]["items"]))
        self.assertFalse(items[1]["items"][0]["is_range"])



PRICE_TOKEN = "{price}"
WOMEN, SINGLE_SECTION, ONE_SESSION = "Цены - Женщины", "Цены", "1 сеанс"


def cheapest_positions(prices, service_ids, names=None):
    """Позиции с самой низкой ценой среди услуг: {(услуга, раздел, название, описание)}.
    Отбор тот же, что у сборки: доплаты и позиции без цены не в счёт, а names (price_names
    направления) оставляет только позиции с этими названиями."""
    payable = [((slug, sec.get("section"), item["name"], item.get("desc", "")), value)
               for slug in service_ids for sec in prices.get(slug, []) for item in sec["items"]
               if not pricing.is_addon(item) and (names is None or item["name"] in names)
               and (value := pricing.price_value(item["price"])) is not None]
    low = min(value for _, value in payable)
    return {position for position, value in payable if value == low}


def pages_with_price_in_faq(content):
    """Услуги и направления, в ответах FAQ которых стоит {price}:
    {страница: (её услуги, price_names направления или None)}."""
    pages = {slug: ([slug], None) for slug, svc in content["services"].items()
             if any(PRICE_TOKEN in item["a"] for item in svc.get("faq", []))}
    pages.update({cat["slug"]: (cat["services"], cat.get("price_names"))
                  for cat in content["categories"]
                  if any(PRICE_TOKEN in item["a"] for item in cat.get("faq", []))})
    return pages


class CheapestPositionNamedInFaqTest(unittest.TestCase):
    """Ответ «Сколько стоит…» начинается с цены и называет словами позицию прайса, к которой
    она относится: «стоит от 700 000 đ (лицо, 1 сеанс)». Цифру подставляет сборка из
    prices.json, а название позиции написано в content.yml и в накладке en. Тест падает,
    если самой дешёвой стала другая позиция: тогда поправьте скобки в обоих языках и NAMED."""
    NAMED = {
        "lazernaya-epilyaciya": {("lazernaya-epilyaciya", WOMEN, "Лоб", ""),
                                 ("lazernaya-epilyaciya", WOMEN, "Верхняя губа", "")},
        "lpg-massazh": {("lpg-massazh", SINGLE_SECTION, "LPG Массаж - Лицо", ONE_SESSION)},
        "endosfera-terapiya": {("endosfera-terapiya", SINGLE_SECTION, "Эндосфера-терапия - Лицо",
                                ONE_SESSION)},
        "ultrazvukovaya-kavitaciya": {("ultrazvukovaya-kavitaciya", SINGLE_SECTION, "УЗ-кавитация",
                                       ONE_SESSION)},
        "esteticheskaya-kosmetologiya-i-uhod": {("esteticheskaya-kosmetologiya-i-uhod",
                                                 SINGLE_SECTION, "Маска HydroPeptid", "")},
        "smas-lifting": {("smas-lifting", SINGLE_SECTION, "Глаза", "")},
        "udalenie-tatuirovok-lazerom": {("udalenie-tatuirovok-lazerom", SINGLE_SECTION,
                                         "3 × 5 см", "")},
        "udalenye-permanentnogo-makiyazha": {("udalenye-permanentnogo-makiyazha", SINGLE_SECTION,
                                              "Брови", "")},
        "karbonovyy-lazernyy-piling": {("karbonovyy-lazernyy-piling", SINGLE_SECTION,
                                        "Карбоновый лазерный пилинг", "")},
        "morpheus-8-rf-lifting": {("morpheus-8-rf-lifting", SINGLE_SECTION, "Кисти", "")},
        "fotoomolozhenie-m22": {("fotoomolozhenie-m22", SINGLE_SECTION, "Кисти рук", "")},
        "tokio-inkarami": {("tokio-inkarami", SINGLE_SECTION, "Короткие волосы", "1 час")},
        "korrekciya-figury": {("ultrazvukovaya-kavitaciya", SINGLE_SECTION, "УЗ-кавитация",
                               ONE_SESSION)},
        "lifting-i-omolozhenie": {("morpheus-8-rf-lifting", SINGLE_SECTION, "Глаза", "")},
        "lazernye-procedury": {("lazernaya-epilyaciya", WOMEN, "Лоб", ""),
                               ("lazernaya-epilyaciya", WOMEN, "Верхняя губа", "")},
    }

    @classmethod
    def setUpClass(cls):
        _, content, cls.prices = build.load()
        cls.pages = pages_with_price_in_faq(content)

    def test_every_page_with_price_in_faq_is_listed(self):
        self.assertEqual(set(self.pages), set(self.NAMED))

    def test_named_position_is_still_the_cheapest(self):
        for page, (services, names) in self.pages.items():
            with self.subTest(page=page):
                self.assertEqual(cheapest_positions(self.prices, services, names),
                                 self.NAMED.get(page))

class NamedPositionsTest(unittest.TestCase):
    def test_keeps_only_named_positions_in_every_section(self):
        self.assertEqual(pricing.named_positions(SECTIONS, ["Лоб"]), [
            {"section": "Цены - Женщины", "items": [SECTIONS[0]["items"][1]]},
            {"section": "Цены - Мужчины", "items": [SECTIONS[1]["items"][0]]},
        ])

    def test_hint_of_named_positions_skips_cheaper_others(self):
        named = pricing.named_positions(SECTIONS, ["КОМБО 1 (подмышки, голени)"])
        self.assertEqual(pricing.price_hint(named, from_ru), "1 600 000 đ")

    def test_unknown_name_is_error(self):
        with self.assertRaisesRegex(ValueError, "нет позиций"):
            pricing.named_positions(SECTIONS, ["Лоб", "Нос"])


if __name__ == "__main__":
    unittest.main()
