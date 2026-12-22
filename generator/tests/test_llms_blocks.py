"""llms.txt проверяется по блокам языков: в одном файле лежат тексты всех языков, и у
каждого блока свои слова цены и свой алфавит."""
import unittest
from unittest import mock

import build
import check_i18n
import check_prices
import sitewide
import taxonomy
from routes import Routes

PRICE_RU = " Цена: от 150 000 đ."
PRICE_EN = " Price: from 150 000 đ."


def built_llms():
    """(site, языки, текст llms.txt) из настоящих данных сайта без записи файлов."""
    site, content, prices = build.load()
    locales = build.load_locales(site)
    routes = Routes(locales, taxonomy.page_ids(content), site["base_url"],
                    build.load_x_default_locale(site))
    with mock.patch("build.write", return_value=False):
        contents = {locale.code: build.build_locale(
            site, content, prices, locale, routes, "", locales[0])[1] for locale in locales}
    return site, locales, sitewide.build_llms_file(site, contents, prices, locales, routes)


class LanguageBlocksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site, cls.locales, cls.text = built_llms()

    def blocks(self, text):
        return sitewide.language_blocks(text, self.site, self.locales)

    def test_file_splits_into_blocks_of_both_languages(self):
        blocks = self.blocks(self.text)
        self.assertEqual(list(blocks), ["ru", "en"])
        self.assertTrue(blocks["ru"].startswith("# Neva Beauty\n"))
        self.assertTrue(blocks["en"].startswith("# Neva Beauty — English\n"))
        self.assertEqual(blocks["ru"] + blocks["en"], self.text)

    def test_missing_heading_gives_no_block(self):
        russian_only = self.text[:self.text.index("# Neva Beauty — English")]
        self.assertEqual(list(self.blocks(russian_only)), ["ru"])


class LlmsCyrillicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site, cls.locales, cls.text = built_llms()

    def errors(self, text):
        return check_i18n.llms_errors(text, self.site, self.locales)

    def test_built_file_passes(self):
        self.assertEqual(self.errors(self.text), [])

    def test_russian_in_the_english_block_is_reported(self):
        errors = self.errors(self.text + "\nЦена\n")
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("llms.txt [en]: кириллица"))
        self.assertIn("Цена", errors[0])

    def test_missing_english_block_is_reported(self):
        russian_only = self.text[:self.text.index("# Neva Beauty — English")]
        self.assertEqual(self.errors(russian_only), ["llms.txt: нет блока языка en"])

    def test_one_language_site_is_not_checked(self):
        self.assertEqual(check_i18n.llms_errors("Цена", self.site, self.locales[:1]), [])


class LlmsPricesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _site, _locales, cls.text = built_llms()
        cls.russian = check_prices.LocaleView("ru", "ru")
        cls.english = check_prices.LocaleView("en", "ru")

    def problems(self, view, text):
        return check_prices.llms_problems(view, text)

    def corrupted(self, old, new):
        self.assertIn(old, self.text)
        return self.text.replace(old, new, 1)

    def test_built_file_passes_for_both_languages(self):
        self.assertEqual(self.problems(self.russian, self.text), [])
        self.assertEqual(self.problems(self.english, self.text), [])

    def test_russian_wording_in_the_english_block_is_reported(self):
        text = self.corrupted(PRICE_EN, " Price: от 150 000 đ.")
        self.assertEqual(self.problems(self.russian, text), [])
        problems = self.problems(self.english, text)
        self.assertEqual(len(problems), 1)
        self.assertIn("laser-hair-removal", problems[0])

    def test_wrong_service_price_in_one_block_is_reported(self):
        text = self.corrupted(PRICE_RU, " Цена: от 700 000 đ.")
        self.assertEqual(len(self.problems(self.russian, text)), 1)
        self.assertEqual(self.problems(self.english, text), [])

    def test_amount_outside_the_price_list_is_reported(self):
        problems = self.problems(self.english, self.text + "\nGift card: 123 456 đ\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("123 456", problems[0])

    def test_amount_grouped_with_commas_is_reported(self):
        problems = self.problems(self.english, self.text + "\nFrom 150,000 VND\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("150,000", problems[0])

    def test_missing_block_is_reported(self):
        russian_only = self.text[:self.text.index("# Neva Beauty — English")]
        self.assertEqual(self.problems(self.english, russian_only),
                         ["LLMS MISMATCH [en]: нет блока языка"])


if __name__ == "__main__":
    unittest.main()
