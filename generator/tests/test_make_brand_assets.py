import unittest
from types import SimpleNamespace
from unittest import mock

from bs4 import BeautifulSoup

import build
import make_brand_assets
import translation
from locales import localized_site


class MainDispatchTest(unittest.TestCase):
    def run_main(self, card):
        with mock.patch("make_brand_assets.parse_args", return_value=SimpleNamespace(card=card)), \
                mock.patch("make_brand_assets.build_card_of_language") as one_card, \
                mock.patch("make_brand_assets.build_all_assets") as everything:
            make_brand_assets.main()
        return one_card, everything

    def test_card_option_builds_only_card_of_that_language(self):
        one_card, everything = self.run_main("en")
        one_card.assert_called_once_with("en")
        everything.assert_not_called()

    def test_no_option_builds_all_assets(self):
        one_card, everything = self.run_main(None)
        everything.assert_called_once_with()
        one_card.assert_not_called()

    def test_unknown_language_is_named_in_the_error(self):
        with self.assertRaisesRegex(SystemExit, "'xx'"):
            make_brand_assets.build_card_of_language("xx")


def render_card(locale_index):
    """Карточка языка тем же путём данных, что и `--card`: названия разделов и разметка."""
    site, content, prices = build.load()
    locales = build.load_locales(site)
    locale = locales[locale_index]
    data = translation.prepare(site, content, prices, locale, locales[0])
    categories = data.content["categories"]
    html = make_brand_assets.card_html(localized_site(site, locale), categories,
                                       locale.html_lang)
    return categories, BeautifulSoup(html, "html.parser")


class CardDirectionsTest(unittest.TestCase):
    """Направление на карточке превью не рвётся посреди названия («Лазерные» /
    «процедуры», «Face Lift &» / «Rejuvenation»): на всех языках каждое в своём блоке
    без переноса."""

    @classmethod
    def setUpClass(cls):
        cls.russian_categories, cls.russian_card = render_card(0)
        cls.categories, cls.card = render_card(1)

    def assert_each_direction_in_own_span(self, categories, card):
        spans = card.select(".card__services > .card__service")
        self.assertEqual([category["title"] for category in categories],
                         [span.get_text() for span in spans])

    def assert_separated_by_dots(self, categories, card):
        self.assertEqual(" · ".join(category["title"] for category in categories),
                         card.select_one(".card__services").get_text())

    def test_each_direction_is_in_its_own_span(self):
        self.assert_each_direction_in_own_span(self.categories, self.card)

    def test_directions_are_still_separated_by_dots(self):
        self.assert_separated_by_dots(self.categories, self.card)

    def test_russian_card_names_current_sections(self):
        titles = [category["title"] for category in self.russian_categories]
        self.assertEqual(5, len(titles))
        self.assertEqual(("Коррекция фигуры", "Волосы"), (titles[0], titles[-1]))
        self.assert_each_direction_in_own_span(self.russian_categories, self.russian_card)
        self.assert_separated_by_dots(self.russian_categories, self.russian_card)

    def test_directions_are_unbreakable_in_every_language(self):
        style = self.card.style.get_text()
        self.assertIn(".card__service{white-space:nowrap}", style)
        self.assertNotIn(":lang(", style)
