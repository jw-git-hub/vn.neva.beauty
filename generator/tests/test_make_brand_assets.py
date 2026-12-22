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


class CardDirectionsTest(unittest.TestCase):
    """Направление на английской карточке не рвётся посреди названия («Face Lift &» /
    «Rejuvenation»): каждое в своём блоке без переноса; русская карточка переносится
    как раньше."""

    @classmethod
    def setUpClass(cls):
        site, content, prices = build.load()
        main_locale, english = build.load_locales(site)[:2]
        data = translation.prepare(site, content, prices, english, main_locale)
        cls.categories = data.content["categories"]
        html = make_brand_assets.card_html(localized_site(site, english), cls.categories,
                                           english.html_lang)
        cls.card = BeautifulSoup(html, "html.parser")

    def test_each_direction_is_in_its_own_span(self):
        spans = self.card.select(".card__services > .card__service")
        self.assertEqual([category["title"] for category in self.categories],
                         [span.get_text() for span in spans])

    def test_directions_are_still_separated_by_dots(self):
        self.assertEqual(" · ".join(category["title"] for category in self.categories),
                         self.card.select_one(".card__services").get_text())

    def test_only_english_directions_are_unbreakable(self):
        self.assertIn(".card__services:lang(en) .card__service{white-space:nowrap}",
                      self.card.style.get_text())
