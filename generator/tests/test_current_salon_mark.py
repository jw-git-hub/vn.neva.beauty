"""«Текущая страница» для программ чтения с экрана: у ссылки на свой салон — только на главной.

Ссылка своего салона в шапке (список под названием) и в подвале ведёт на главную.
На любой другой странице отметка aria-current="page" объявляла бы текущей страницей
главную, а не ту, где посетитель сейчас. Класс текущего салона и подпись «вы здесь»
остаются на всех страницах.
"""
import unittest

from bs4 import BeautifulSoup

from locales import load_locale
from tests.test_build import build_real_pages

LANGUAGES = ("ru", "en")
HOME_FILES = {"index.html", "en/index.html"}
OWN_SALON_LINKS = "a.loc__item.is-active, a.site-footer__place.is-current"
HERE_MARK = "a.site-footer__place.is-current .site-footer__place-here"
# Одна ссылка в меню шапки и одна в подвале.
LINKS_PER_PAGE = 2


def marked_links(soup):
    return [link for link in soup.select(OWN_SALON_LINKS) if link.get("aria-current") == "page"]


class CurrentSalonMarkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {path: BeautifulSoup(html, "html.parser")
                     for code in LANGUAGES
                     for path, html in build_real_pages(code).items()}

    def test_site_has_home_service_and_not_found_pages(self):
        self.assertLessEqual(HOME_FILES | {"404.html", "lpg-massazh/index.html"},
                             set(self.pages))

    def test_every_page_shows_its_own_salon_in_header_and_footer(self):
        missing = [name for name, soup in self.pages.items()
                   if len(soup.select(OWN_SALON_LINKS)) != LINKS_PER_PAGE]
        self.assertEqual(missing, [])

    def test_every_page_keeps_the_you_are_here_label(self):
        for code in LANGUAGES:
            expected = load_locale(code).t("locations.here")
            for name in build_real_pages(code):
                with self.subTest(page=name):
                    labels = [mark.get_text() for mark in self.pages[name].select(HERE_MARK)]
                    self.assertEqual(labels, [expected])

    def test_aria_current_on_own_salon_only_on_home_pages(self):
        marked = {name for name, soup in self.pages.items() if marked_links(soup)}
        self.assertEqual(marked, HOME_FILES)

    def test_home_pages_mark_both_header_and_footer_links(self):
        counts = {name: len(marked_links(self.pages[name])) for name in HOME_FILES}
        self.assertEqual(counts, dict.fromkeys(HOME_FILES, LINKS_PER_PAGE))
