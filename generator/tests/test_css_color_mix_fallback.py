"""Запасной цвет перед color-mix: Safari до 16.2 смесь не понимает и оставляет место без цвета.

Объявление с color-mix() и var() внутри такой браузер принимает при разборе и лишь потом
отбрасывает, поэтому запасная строка в том же правиле его не спасает: свойство
остаётся пустым. Смесь поэтому стоит под @supports, а запасной сплошной цвет — в
правиле с тем же селектором выше: старый браузер блок @supports пропускает целиком.
"""
import re
import unittest
from pathlib import Path
from typing import NamedTuple

CSS_SOURCES = Path(__file__).resolve().parents[2] / "vn.neva.beauty" / "assets" / "css"
BUNDLE_NAME = "bundle.min.css"
COLOR_MIX = "color-mix("
SUPPORTS_COLOR_MIX = "@supports (background:color-mix(in srgb,red,blue))"
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


class Declaration(NamedTuple):
    file_name: str
    selector: str
    property_name: str
    uses_color_mix: bool
    guarded_by_supports: bool
    position: int

    @property
    def where(self):
        return f"{self.file_name}: {self.selector} {{{self.property_name}}}"


def split_declarations(body):
    return [part.split(":", 1) for part in body.split(";") if ":" in part]


def closing_brace(text, opening):
    depth = 0
    for index in range(opening, len(text)):
        depth += {"{": 1, "}": -1}.get(text[index], 0)
        if depth == 0:
            return index
    raise ValueError("не закрыта фигурная скобка")


def walk(text, file_name, guards=(), offset=0):
    """Все объявления CSS с условиями @supports, под которыми они стоят."""
    cursor = 0
    opening = text.find("{")
    while opening != -1:
        closing = closing_brace(text, opening)
        # Перед селектором может стоять @import или другая инструкция без блока.
        prelude = text[cursor:opening].split(";")[-1].strip()
        body = text[opening + 1:closing]
        if prelude.startswith("@"):
            yield from walk(body, file_name, guards + (prelude,), offset + opening + 1)
        else:
            for name, value in split_declarations(body):
                yield Declaration(file_name, " ".join(prelude.split()), name.strip(),
                                  COLOR_MIX in value, SUPPORTS_COLOR_MIX in guards,
                                  offset + opening)
        cursor = closing + 1
        opening = text.find("{", cursor)


def read_declarations():
    found = []
    for path in sorted(CSS_SOURCES.glob("*.css")):
        if path.name != BUNDLE_NAME:
            text = COMMENT_RE.sub("", path.read_text(encoding="utf-8"))
            found.extend(walk(text, path.name))
    return found


def has_plain_declaration_before(mixed, declarations):
    return any(
        other.where == mixed.where
        and not other.uses_color_mix
        and not other.guarded_by_supports
        and other.position < mixed.position
        for other in declarations
    )


class ColorMixFallbackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.declarations = read_declarations()
        cls.mixed = [item for item in cls.declarations if item.uses_color_mix]

    def test_sources_contain_color_mix(self):
        self.assertTrue(self.mixed)

    def test_every_color_mix_is_preceded_by_a_plain_declaration_of_the_same_property(self):
        missing = [item.where for item in self.mixed
                   if not has_plain_declaration_before(item, self.declarations)]
        self.assertEqual(missing, [])

    def test_every_color_mix_is_applied_only_where_the_browser_supports_it(self):
        unguarded = [item.where for item in self.mixed if not item.guarded_by_supports]
        self.assertEqual(unguarded, [])
