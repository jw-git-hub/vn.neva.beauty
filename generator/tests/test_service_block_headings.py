"""Заголовки блоков страницы услуги свои у каждой страницы. h2 преимуществ и цен — поля
benefits_title и price_title услуги в content.yml (в английском — в накладке перевода),
h2 блока «Что выбирают вместе» собирается шаблоном из названия услуги. Одинаковый h2 на
всех страницах услуг не говорит ни гостю, ни поиску, о какой услуге блок; услуга без
поля роняет тест, а не оставляет на странице пустой заголовок."""
import unittest

from bs4 import BeautifulSoup

import build
import check_headings
from locales import load_locale
from tests.test_build import build_real_pages
from tests.test_service_h1 import services_of

LANGUAGES = ("ru", "en")


def page_path(locale, slug):
    """Файл страницы услуги в сборке языка: [префикс/]слаг языка/index.html."""
    prefix = locale.url_prefix.strip("/")
    path = f"{locale.slugs.get(slug, slug)}/index.html"
    return f"{prefix}/{path}" if prefix else path


class ServiceBlockHeadingsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {code: build_real_pages(code) for code in LANGUAGES}
        cls.slugs = list(build.load()[1]["services"])

    def h2_of(self, code, slug):
        html = self.pages[code][page_path(load_locale(code), slug)]
        return [check_headings.squeeze(heading.get_text())
                for heading in BeautifulSoup(html, "html.parser").select("main h2")]

    def test_benefits_and_price_headings_come_from_service_fields(self):
        for code in LANGUAGES:
            services = services_of(code)
            for slug in self.slugs:
                with self.subTest(code=code, slug=slug):
                    headings = self.h2_of(code, slug)
                    self.assertIn(services[slug]["benefits_title"], headings)
                    self.assertIn(services[slug]["price_title"], headings)

    def test_related_heading_carries_service_title(self):
        for code in LANGUAGES:
            locale, services = load_locale(code), services_of(code)
            for slug in self.slugs:
                with self.subTest(code=code, slug=slug):
                    expected = check_headings.squeeze(
                        locale.t("service.related_title", title=services[slug]["title"]))
                    self.assertIn(expected, self.h2_of(code, slug))
