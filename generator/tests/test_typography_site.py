"""Диапазоны «3–5» на собранном сайте: в видимом тексте — в обёртке span.nw.

Читается опубликованный (закоммиченный) сайт vn.neva.beauty/ — тест его не меняет.
Обёртка — разметка, а не невидимый символ, поэтому проверяется и то, чего она не
должна трогать: атрибуты, <head> и JSON-LD.
"""
import re
import unittest

from bs4 import BeautifulSoup

import build
import long_words

PAGES = sorted(path for path in build.OUT.rglob("*.html") if "assets" not in path.parts)
INVISIBLE = ("\u2060", "\u200b", "\u200c", "\u200d", "\ufeff", "\u00ad")
NON_TEXT_PARENTS = {"script", "style", "title", "head", "noscript", "template"}
# Короткое тире между числами, у каждого может стоять знак валюты.
NUMBER_RANGE = re.compile(r"[฿$€£₽¥]?\d[\d.,:]*–[฿$€£₽¥]?\d[\d.,:]*")
# Слово с мягкими переносами: их ставит long_words.py, а не типограф.
HYPHENATED_WORD = re.compile(rf"[^\W\d_]+(?:{long_words.SOFT_HYPHEN}[^\W\d_]+)+")


def without_long_word_breaks(text):
    """Текст без переносов long_words.py; прочие мягкие переносы остаются на виду."""
    def joined(match):
        word = match.group().replace(long_words.SOFT_HYPHEN, "")
        return word if len(word) >= long_words.MIN_WORD_LETTERS else match.group()
    return HYPHENATED_WORD.sub(joined, text)


def visible_body_strings(soup):
    return [text for text in soup.body.find_all(string=True)
            if not any(parent.name in NON_TEXT_PARENTS for parent in text.parents)]


def inside_nowrap(text):
    return any("nw" in (parent.get("class") or []) for parent in text.parents)


class PublishedRangesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {path.relative_to(build.OUT).as_posix():
                     BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
                     for path in PAGES}

    def test_published_ranges_exist(self):
        self.assertTrue(any(soup.select("span.nw") for soup in self.pages.values()))

    def test_every_visible_range_sits_in_a_nowrap_wrapper(self):
        for name, soup in self.pages.items():
            with self.subTest(page=name):
                loose = [text.strip()[:80] for text in visible_body_strings(soup)
                         if NUMBER_RANGE.search(text) and not inside_nowrap(text)]
                self.assertEqual(loose, [])

    def test_wrapper_holds_only_the_range_and_no_invisible_character(self):
        for name, soup in self.pages.items():
            with self.subTest(page=name):
                for wrapper in soup.select("span.nw"):
                    self.assertRegex(wrapper.get_text(), f"^(?:{NUMBER_RANGE.pattern})$")
                text = without_long_word_breaks(str(soup))
                self.assertEqual([mark for mark in INVISIBLE if mark in text], [])

    def test_wrapper_is_not_in_head_attributes_or_json_ld(self):
        for name, soup in self.pages.items():
            with self.subTest(page=name):
                head = str(soup.head)
                self.assertNotIn('class="nw"', head)
                self.assertNotIn("<span", head)
                for tag in soup.find_all(True):
                    for value in tag.attrs.values():
                        self.assertNotIn("<span", str(value))
                for script in soup.find_all("script"):
                    self.assertNotIn("<span", script.string or "")


if __name__ == "__main__":
    unittest.main()
