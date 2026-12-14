"""Повторы заголовков в check_headings.py: один и тот же h2 или h3 содержания на
нескольких страницах одного языка или дважды на одной — ошибка, перевод на другом
языке — нет. h3 карточек-ссылок («Что выбирают вместе…», разделы на главной) —
навигация, в счёт не идут."""
import unittest

from bs4 import BeautifulSoup

import check_headings

SHARED_TITLE = "Безопасность и комфорт"
LPG_PAGE = "vn.neva.beauty/lpg-massazh/index.html"
ENDOSPHERE_PAGE = "vn.neva.beauty/endosfera-terapiya/index.html"


def soup_of(main_html):
    """Страница с <main> из main_html и h3 в подвале, который в счёт не идёт."""
    html = (f'<html lang="ru"><body><main>{main_html}</main>'
            "<footer><h3>Контакты</h3></footer></body></html>")
    return BeautifulSoup(html, "html.parser")


class RepeatedHeadingsTest(unittest.TestCase):
    def test_same_h3_on_two_pages_of_one_language_is_one_error(self):
        found = [(LPG_PAGE, "ru", [SHARED_TITLE]), (ENDOSPHERE_PAGE, "ru", [SHARED_TITLE])]
        self.assertEqual(
            [f"один и тот же h3 на 2 страницах [ru] ({LPG_PAGE}, {ENDOSPHERE_PAGE}): "
             f"«{SHARED_TITLE}»"],
            check_headings.repeated_headings("h3", found))

    def test_translation_on_another_language_is_not_a_repeat(self):
        found = [("a", "ru", [SHARED_TITLE]), ("b", "en", [SHARED_TITLE])]
        self.assertEqual([], check_headings.repeated_headings("h3", found))

    def test_same_h3_twice_on_one_page_is_an_error(self):
        found = [("a", "ru", [SHARED_TITLE, SHARED_TITLE])]
        self.assertEqual([f"a: h3 «{SHARED_TITLE}» повторяется на одной странице [ru]"],
                         check_headings.repeated_headings("h3", found))

    def test_many_pages_show_the_first_three(self):
        found = [(f"p{number}", "ru", [SHARED_TITLE]) for number in range(1, 6)]
        self.assertEqual([f"один и тот же h3 на 5 страницах [ru] (p1, p2, p3…): «{SHARED_TITLE}»"],
                         check_headings.repeated_headings("h3", found))

    def test_tag_is_taken_from_the_argument(self):
        found = [("a", "ru", ["Цены"]), ("b", "ru", ["Цены"])]
        errors = check_headings.repeated_headings("h2", found)
        self.assertEqual(1, len(errors))
        self.assertTrue(errors[0].startswith("один и тот же h2 на 2 страницах [ru]"))

    def test_different_texts_are_not_a_repeat(self):
        found = [("a", "ru", ["Цены"]), ("b", "ru", [SHARED_TITLE])]
        self.assertEqual([], check_headings.repeated_headings("h3", found))


class ContentH3Test(unittest.TestCase):
    def test_link_card_and_footer_titles_are_left_out(self):
        soup = soup_of(
            '<div class="svc-benefit"><h3>Кому подходит LPG-массаж?</h3></div>'
            '<a class="related-card card" href="/endosfera-terapiya/">'
            '<div class="related-card__body"><h3>Эндосфера-терапия</h3></div></a>')
        self.assertEqual(["Кому подходит LPG-массаж?"], check_headings.content_h3(soup))

    def test_whitespace_is_squeezed(self):
        soup = soup_of('<div class="benefit"><h3>Кому\u00a0подходит\n  LPG?</h3></div>')
        self.assertEqual(["Кому подходит LPG?"], check_headings.content_h3(soup))


if __name__ == "__main__":
    unittest.main()
