"""Дата lastmod в sitemap обновляется, только если страница изменилась по существу.

Новый отпечаток бандла `?v=` после правки CSS — не изменение: иначе правка одного CSS
передатировала бы весь сайт, и поисковик со временем перестаёт доверять полю.
Тесты пишут только во временную папку: собранный сайт vn.neva.beauty/ они не трогают."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build
import sitewide
import taxonomy
from routes import Routes

BUNDLE = "/assets/css/bundle.min.css"
OLD_VERSION, NEW_VERSION = "1a2b3c4d", "9f8e7d6c"
SITE_FOLDER = "vn.neva.beauty"
PAGE_FOLDER = "lpg-massazh"
PAGE_FILE = "index.html"
OLD_TEXT = "Стрижка"
NEW_TEXT = "Стрижка и укладка"
OLD_CSS = "a{color:red}"
NEW_CSS = "a{color:blue}"


def page(text, version=OLD_VERSION):
    """Страница: ссылка на бандл с отпечатком и текст."""
    return f'<link rel="stylesheet" href="{BUNDLE}?v={version}"><p>{text}</p>'


def rebuild_with_bundle(out, css):
    """Кладёт бандл с этим CSS и собирает оба языка. Возвращает (изменились ли страницы,
    ссылка на бандл с отпечатком этого CSS)."""
    bundle_file = out / BUNDLE.lstrip("/")
    bundle_file.parent.mkdir(parents=True, exist_ok=True)
    bundle_file.write_text(css, encoding="utf-8")
    return build_both_languages(), sitewide.asset_url(out, "", BUNDLE)


def build_both_languages():
    """Настоящие данные сайта, оба языка: {путь страницы: изменилась ли}."""
    site, content, prices = build.load()
    locales = build.load_locales(site)
    routes = Routes(locales, taxonomy.page_ids(content), site["base_url"],
                    build.load_x_default_locale(site))
    changed = {}
    for locale in locales:
        language_changed, _content = build.build_locale(
            site, content, prices, locale, routes, "", locales[0])
        changed.update(language_changed)
    return changed


class WritePageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name) / SITE_FOLDER
        self.out.mkdir()
        self.path = self.out / PAGE_FOLDER / PAGE_FILE
        # write печатает путь от OUT.parent; вывод не должен сыпаться в журнал тестов.
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch("build.OUT", self.out))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.addCleanup(stack.close)

    def write_previous(self, html):
        """Прежний файл страницы — как после прошлой сборки."""
        self.path.parent.mkdir(parents=True)
        self.path.write_text(html, encoding="utf-8")

    def test_new_page_is_changed(self):
        self.assertTrue(build.write_page(self.path, page(OLD_TEXT)))
        self.assertEqual(self.path.read_text(encoding="utf-8"), page(OLD_TEXT))

    def test_rebuilt_same_page_is_not_changed(self):
        self.write_previous(page(OLD_TEXT))
        self.assertFalse(build.write_page(self.path, page(OLD_TEXT)))

    def test_new_asset_version_alone_is_not_a_change(self):
        self.write_previous(page(OLD_TEXT))
        self.assertFalse(build.write_page(self.path, page(OLD_TEXT, NEW_VERSION)))

    def test_new_asset_version_still_reaches_the_file(self):
        """Иначе вернувшийся посетитель возьмёт из кэша старый CSS."""
        self.write_previous(page(OLD_TEXT))
        build.write_page(self.path, page(OLD_TEXT, NEW_VERSION))
        self.assertIn("?v=" + NEW_VERSION, self.path.read_text(encoding="utf-8"))

    def test_text_change_next_to_new_asset_version_is_a_change(self):
        self.write_previous(page(OLD_TEXT))
        self.assertTrue(build.write_page(self.path, page(NEW_TEXT, NEW_VERSION)))


class CssOnlyRebuildTest(unittest.TestCase):
    """Настоящая сборка обоих языков дважды, между сборками меняется только CSS.

    В страницах от CSS зависит лишь отпечаток бандла, и сравнение его не видит. Тест
    поймает и будущий атрибут вроде integrity, который тоже зависел бы от CSS."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / SITE_FOLDER
            with mock.patch("build.OUT", out), contextlib.redirect_stdout(io.StringIO()):
                cls.first, cls.old_link = rebuild_with_bundle(out, OLD_CSS)
                cls.second, cls.new_link = rebuild_with_bundle(out, NEW_CSS)
            cls.home = (out / PAGE_FILE).read_text(encoding="utf-8")

    def test_first_build_into_empty_folder_reports_every_page_new(self):
        self.assertTrue(self.first)
        self.assertTrue(all(self.first.values()))

    def test_pages_carry_the_new_bundle_fingerprint(self):
        """Тест не пустой: CSS действительно сменил отпечаток в страницах."""
        self.assertNotEqual(self.old_link, self.new_link)
        self.assertIn(self.new_link, self.home)

    def test_css_only_change_leaves_every_page_unchanged(self):
        self.assertEqual(self.second.keys(), self.first.keys())
        self.assertEqual([path for path, changed in self.second.items() if changed], [])
