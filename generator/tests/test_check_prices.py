import unittest

from bs4 import BeautifulSoup

import check_prices

PAGE = """<div class="pricelist__panel">
  <div class="pricelist__row"><span class="pricelist__price">150 000 đ</span></div>
  <li class="combo"><div class="combo__price">1 600 000 đ</div></li>
  <div class="pricelist__row"><span class="pricelist__price">200 000 đ</span></div>
</div>"""


class PositionTest(unittest.TestCase):
    def test_sequence_follows_document_order(self):
        self.assertEqual(check_prices.price_sequence(BeautifulSoup(PAGE, "html.parser")),
                         ["150 000 đ", "1 600 000 đ", "200 000 đ"])

    def test_equal_sequences_pass(self):
        self.assertEqual(check_prices.position_mismatches(["1 đ", "2 đ"], ["1 đ", "2 đ"]), [])

    def test_swapped_prices_are_named(self):
        self.assertEqual(check_prices.position_mismatches(["1 đ", "2 đ"], ["2 đ", "1 đ"]),
                         [(0, "1 đ", "2 đ"), (1, "2 đ", "1 đ")])

    def test_missing_row_is_named(self):
        self.assertEqual(check_prices.position_mismatches(["1 đ", "2 đ"], ["1 đ"]),
                         [(1, "2 đ", None)])


RANGE = "1 600 000 – 2 080 000 đ"
CURRENCY = check_prices.CURRENCY


class FromView:
    @staticmethod
    def format_from(price):
        return f"от {price}"


class PriceRangeTest(unittest.TestCase):
    """Сверка понимает вилку «от – до»: считает нижнюю границу ценой позиции там, где
    сайт пишет «от …», и сверяет обе границы в разметке."""

    def test_number_of_range_is_lower_bound(self):
        self.assertEqual(check_prices.price_number(RANGE), 1600000)
        self.assertEqual(check_prices.price_ceiling(RANGE), 2080000)

    def test_number_of_single_price_is_the_price(self):
        self.assertEqual(check_prices.price_number("1 500 000 đ"), 1500000)
        self.assertEqual(check_prices.price_ceiling("1 500 000 đ"), 1500000)

    def test_wrong_writing_and_inverted_bounds_are_errors(self):
        for price in ("1 600 000 - 2 080 000 đ", "2 080 000 – 1 600 000 đ", "+1 – 2 đ"):
            with self.subTest(price=price):
                with self.assertRaises(ValueError):
                    check_prices.price_number(price)

    def test_hint_of_range_is_from_lower_bound(self):
        sections = [{"items": [{"name": "A", "price": RANGE},
                               {"name": "B", "price": "2 300 000 – 2 990 000 đ"}]}]
        self.assertEqual(check_prices.price_hint(sections, FromView), "от 1 600 000 đ")

    def test_hint_of_single_range_position_is_still_from_lower_bound(self):
        sections = [{"items": [{"name": "A", "price": RANGE}]}]
        self.assertEqual(check_prices.price_hint(sections, FromView), "от 1 600 000 đ")

    def test_range_offer_is_expected_as_price_specification(self):
        self.assertEqual(check_prices.expected_offer_price(RANGE),
                         ((1600000, 2080000, CURRENCY), None))
        self.assertEqual(check_prices.expected_offer_price("150 000 đ"), (150000, CURRENCY))

    def test_rendered_offer_of_range_matches_expected(self):
        offer = {"@type": "Offer", "priceSpecification": {
            "@type": "PriceSpecification", "minPrice": 1600000, "maxPrice": 2080000,
            "priceCurrency": CURRENCY}}
        self.assertEqual(check_prices.rendered_offer_price(offer),
                         check_prices.expected_offer_price(RANGE))

    def test_single_price_in_place_of_range_is_a_mismatch(self):
        offer = {"@type": "Offer", "price": 1600000, "priceCurrency": CURRENCY}
        self.assertNotEqual(check_prices.rendered_offer_price(offer),
                            check_prices.expected_offer_price(RANGE))

    def test_price_next_to_specification_is_a_mismatch(self):
        offer = {"@type": "Offer", "price": 1600000, "priceSpecification": {
            "@type": "PriceSpecification", "minPrice": 1600000, "maxPrice": 2080000,
            "priceCurrency": CURRENCY}}
        self.assertNotEqual(check_prices.rendered_offer_price(offer),
                            check_prices.expected_offer_price(RANGE))
