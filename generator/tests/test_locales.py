import unittest

import copy
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest import mock

import build
import locales
from locales import (SITE_LANGUAGE_LINKS, Locale, load_locale, load_privacy, localized_site,
                     merge_overrides, parse_locale, site_problems, site_strings, ui_problems)

NBSP = "\xa0"  # неразрывный пробел, как в typography.py

RAW = {
    "code": "ru", "html_lang": "ru", "og_locale": "ru_RU", "url_prefix": "",
    "ui": {"cta": {"book": "Записаться"},
           "faq": {"title": "Частые вопросы — {title}"},
           "price": {"from": "от {price}"}},
}
ENGLISH = {**RAW, "code": "en", "html_lang": "en", "og_locale": "en_GB", "url_prefix": "/en"}
MINIMAL_LOCALE_YAML = (
    "code: {code}\nhtml_lang: ru\nog_locale: ru_RU\nurl_prefix: \"\"\nui: {{}}\n")


def make_locale(ui):
    return Locale(code="xx", html_lang="xx", og_locale="xx_XX", url_prefix="", ui=ui)


class ParseLocaleTest(unittest.TestCase):
    def test_flattens_nested_ui_into_dotted_keys(self):
        self.assertEqual(parse_locale(RAW, "ru.yml").ui["cta.book"], "Записаться")

    def test_missing_required_key_is_error(self):
        broken = {key: value for key, value in RAW.items() if key != "og_locale"}
        with self.assertRaisesRegex(ValueError, "og_locale"):
            parse_locale(broken, "ru.yml")

    def test_url_prefix_loses_trailing_slash(self):
        locale = parse_locale({**RAW, "url_prefix": "/en/"}, "en.yml")
        self.assertEqual(locale.url_prefix, "/en")

    def test_url_prefix_must_be_a_string(self):
        for bad in (None, 5):
            with self.assertRaisesRegex(ValueError, "en.yml.*url_prefix"):
                parse_locale({**RAW, "url_prefix": bad}, "en.yml")

    def test_og_image_defaults_to_shared_card(self):
        self.assertEqual(parse_locale(RAW, "ru.yml").og_image, "/assets/img/og-default.jpg")

    def test_og_image_can_be_overridden_by_locale_file(self):
        locale = parse_locale({**RAW, "og_image": "/assets/img/og-default-en.jpg"}, "en.yml")
        self.assertEqual(locale.og_image, "/assets/img/og-default-en.jpg")


class TranslateTest(unittest.TestCase):
    def setUp(self):
        self.locale = parse_locale(RAW, "ru.yml")

    def test_returns_string_by_key(self):
        self.assertEqual(self.locale.t("cta.book"), "Записаться")

    def test_substitutes_params(self):
        self.assertEqual(self.locale.t("faq.title", title="LPG-массаж"),
                         "Частые вопросы — LPG-массаж")

    def test_unknown_key_is_error(self):
        with self.assertRaisesRegex(KeyError, "cta.missing"):
            self.locale.t("cta.missing")


class FormatFromTest(unittest.TestCase):
    def test_wraps_price_in_the_locale_phrase(self):
        self.assertEqual(parse_locale(RAW, "ru.yml").format_from("1 500 000 ₫"),
                         "от 1 500 000 ₫")


class SlugTest(unittest.TestCase):
    def test_slug_defaults_to_page_id(self):
        self.assertEqual(parse_locale(RAW, "ru.yml").slug("lpg-massazh"), "lpg-massazh")

    def test_slug_can_be_overridden(self):
        locale = parse_locale({**RAW, "slugs": {"lpg-massazh": "lpg-massage"}}, "en.yml")
        self.assertEqual(locale.slug("lpg-massazh"), "lpg-massage")


class LocalizedSiteTest(unittest.TestCase):
    def test_locale_overrides_site_values_without_touching_original(self):
        locale = parse_locale({**RAW, "site": {"hours": "By appointment"}}, "en.yml")
        site = {"brand": "Neva Beauty", "hours": "Приём по записи"}
        self.assertEqual(localized_site(site, locale),
                         {"brand": "Neva Beauty", "hours": "By appointment"})
        self.assertEqual(site["hours"], "Приём по записи")


class MergeOverridesTest(unittest.TestCase):
    def test_nested_dict_is_merged_by_key(self):
        base = {"business": {"currency": "VND", "city": "Нячанг"}, "brand": "Neva"}
        merged = merge_overrides(base, {"business": {"city": "Nha Trang"}})
        self.assertEqual(merged, {"business": {"currency": "VND", "city": "Nha Trang"},
                                  "brand": "Neva"})

    def test_list_of_dicts_is_merged_item_by_item(self):
        base = {"locations": [{"name": "Один", "url": "/a"}, {"name": "Два", "url": "/b"}]}
        merged = merge_overrides(base, {"locations": [{"name": "One"}, {"name": "Two"}]})
        self.assertEqual(merged["locations"], [{"name": "One", "url": "/a"},
                                               {"name": "Two", "url": "/b"}])

    def test_list_of_dicts_with_other_length_is_error(self):
        base = {"locations": [{"name": "Один"}, {"name": "Два"}]}
        with self.assertRaisesRegex(ValueError, "locations"):
            merge_overrides(base, {"locations": [{"name": "One"}]})

    def test_plain_list_is_replaced_whole(self):
        merged = merge_overrides({"tags": ["а", "б"]}, {"tags": ["x"]})
        self.assertEqual(merged["tags"], ["x"])

    def test_unknown_key_is_error_with_path(self):
        base = {"business": {"city": "Нячанг"}}
        with self.assertRaisesRegex(ValueError, "business.sity"):
            merge_overrides(base, {"business": {"sity": "Nha Trang"}})

    def test_unknown_key_inside_list_item_names_the_index(self):
        base = {"locations": [{"name": "Один"}]}
        with self.assertRaisesRegex(ValueError, r"locations\[0\].nmae"):
            merge_overrides(base, {"locations": [{"nmae": "One"}]})

    def test_other_type_over_dict_or_list_is_error_with_path(self):
        base = {"business": {"city": "Нячанг"}, "tags": ["а"]}
        for key, bad in (("business", None), ("business", "строка"), ("business", ["x"]),
                         ("tags", None), ("tags", {"a": 1})):
            with self.assertRaisesRegex(ValueError, f"site.{key}: "):
                merge_overrides(base, {key: bad}, "site")

    def test_scalar_may_be_replaced_by_another_scalar(self):
        self.assertEqual(merge_overrides({"hours": "Приём"}, {"hours": "Open"}), {"hours": "Open"})

    def test_base_is_not_mutated(self):
        base = {"business": {"city": "Нячанг"}, "locations": [{"name": "Один"}]}
        snapshot = copy.deepcopy(base)
        merge_overrides(base, {"business": {"city": "Nha Trang"},
                               "locations": [{"name": "One"}]})
        self.assertEqual(base, snapshot)


class LocalizedSiteErrorsTest(unittest.TestCase):
    def test_errors_name_the_locale_file(self):
        site = {"business": {"city": "Нячанг"}}
        for patch in ({"business": None}, {"business": {"sity": "x"}}):
            locale = parse_locale({**RAW, "code": "en", "site": patch}, "en.yml")
            with self.assertRaisesRegex(ValueError, r"locales/en\.yml site\.business"):
                localized_site(site, locale)


class RussianLocaleFileTest(unittest.TestCase):
    def test_real_file_loads(self):
        locale = load_locale("ru")
        self.assertEqual(locale.t("cta.book"), "Записаться")
        self.assertEqual(locale.url_prefix, "")


class LoadPrivacyTest(unittest.TestCase):
    def test_real_russian_text_is_loaded(self):
        self.assertIn("<h1>", load_privacy("ru"))

    def test_missing_file_is_error_with_its_path(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(FileNotFoundError, r"xx[/\\]privacy\.html"):
                load_privacy("xx", Path(directory))



class UiProblemsTest(unittest.TestCase):
    def setUp(self):
        self.main = load_locale("ru")

    def with_ui(self, ui):
        return replace(self.main, code="en", url_prefix="/en", ui=ui)

    def test_full_copy_has_no_problems(self):
        self.assertEqual(ui_problems(self.main, self.with_ui(dict(self.main.ui))), [])

    def test_missing_key_is_named(self):
        ui = dict(self.main.ui); del ui["nav.home"]
        self.assertEqual(ui_problems(self.main, self.with_ui(ui)), ["ui nav.home: нет перевода"])

    def test_extra_key_is_error(self):
        ui = dict(self.main.ui, **{"nav.extra": "Extra"})
        self.assertEqual(ui_problems(self.main, self.with_ui(ui)),
                         ["ui nav.extra: лишний ключ — в основном языке его нет"])

    def test_lost_param_is_error(self):
        ui = dict(self.main.ui, **{"price.from": "from"})
        self.assertEqual(ui_problems(self.main, self.with_ui(ui)),
                         ["ui price.from: потерян параметр {price}"])

    def test_extra_param_is_error(self):
        key = next(key for key, text in self.main.ui.items()
                   if "{" not in text and key not in locales.UI_EXTRA_PARAMS)
        ui = dict(self.main.ui, **{key: "Text {title}"})
        self.assertEqual(ui_problems(self.main, self.with_ui(ui)), [
            f"ui {key}: лишний параметр {{title}} — в русской строке его нет; "
            f"намеренный — в UI_EXTRA_PARAMS"])

    def test_extra_param_listed_for_the_key_is_allowed(self):
        ui = dict(self.main.ui, **{"nav.home": "Home {brand}"})
        with mock.patch.object(locales, "UI_EXTRA_PARAMS", {"nav.home": ("brand",)}):
            self.assertEqual(ui_problems(self.main, self.with_ui(ui)), [])

    def test_other_extra_param_of_a_listed_key_is_error(self):
        """Разрешён только записанный параметр и только для своего ключа."""
        cases = [({"nav.home": ("brand",)}, "Home {city}"),
                 ({"nav.open_menu": ("brand",)}, "Home {brand}")]
        for extra_params, text in cases:
            with self.subTest(extra_params=extra_params, text=text):
                ui = dict(self.main.ui, **{"nav.home": text})
                with mock.patch.object(locales, "UI_EXTRA_PARAMS", extra_params):
                    problems = ui_problems(self.main, self.with_ui(ui))
                self.assertEqual(len(problems), 1)
                self.assertTrue(problems[0].startswith("ui nav.home: лишний параметр {"))

    def test_extra_params_keys_exist_in_main_language(self):
        self.assertLessEqual(set(locales.UI_EXTRA_PARAMS), set(self.main.ui))

    def test_extra_params_are_not_in_the_main_string(self):
        """Параметр, уже стоящий в русской строке, в списке лишний."""
        redundant = {key: names for key, names in locales.UI_EXTRA_PARAMS.items()
                     if set(names) & locales._params(self.main.ui[key])}
        self.assertEqual(redundant, {})


class TemplateParamTest(unittest.TestCase):
    def test_unpassed_param_is_error_not_text(self):
        """«Often Paired with {title}» без title не должно выйти на страницу фигурными скобками."""
        locale = replace(load_locale("ru"), ui={"service.related_title": "Often Paired with {title}"})
        with self.assertRaises(KeyError):
            locale.t("service.related_title")


class SiteStringsTest(unittest.TestCase):
    def test_paths_skip_country_code(self):
        import build
        strings = site_strings(build.load()[0])
        self.assertEqual(sorted(strings), ["business.description", "hours", "location",
                                           "locations[0].city", "locations[0].country",
                                           "locations[1].city", "locations[1].country",
                                           "tagline"])


def parse_with(**changes):
    return parse_locale({**ENGLISH, **changes}, "en.yml")


class TranslateErrorsTest(unittest.TestCase):
    def test_missing_param_names_the_file_and_the_key(self):
        with self.assertRaisesRegex(KeyError, r"locales/xx\.yml ui price\.from.*price"):
            make_locale({"price.from": "от {price}"}).t("price.from")

    def test_positional_field_names_the_file_and_the_key(self):
        for text in ("Home {}", "Home {0}"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(IndexError,
                                            r"locales/xx\.yml ui nav\.home: позиционная"):
                    make_locale({"nav.home": text}).t("nav.home")

    def test_malformed_field_names_the_file_and_the_key(self):
        for text in ("от {price:d}", "от {price!x}", "от {price"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(
                        ValueError, r"locales/xx\.yml ui price\.from: строка не подставляется"):
                    make_locale({"price.from": text}).t("price.from", price="400 000 ₫")


class LocaleContractTest(unittest.TestCase):
    def test_content_must_be_a_mapping(self):
        for content in (None, ["code: en"], "code: en"):
            with self.subTest(content=content):
                with self.assertRaisesRegex(
                        ValueError, "^en.yml: содержимое файла должно быть словарём"):
                    parse_locale(content, "en.yml")

    def test_empty_file_names_the_file(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "en.yml").write_text("", encoding="utf-8")
            with self.assertRaisesRegex(
                    ValueError, "^en.yml: содержимое файла должно быть словарём"):
                load_locale("en", Path(directory))

    def test_code_mismatch_is_error(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "xx.yml").write_text(
                MINIMAL_LOCALE_YAML.format(code="ru"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "ожидался 'xx'"):
                load_locale("xx", Path(directory))

    def test_ui_must_be_a_mapping(self):
        for ui in (None, [], "Home", ["nav"]):
            with self.subTest(ui=ui):
                with self.assertRaisesRegex(ValueError, "^en.yml: ui должен быть словарём"):
                    parse_with(ui=ui)

    def test_site_and_slugs_must_be_mapping_or_empty(self):
        for name in ("site", "slugs"):
            for value in (["tagline"], "Salon", 5):
                with self.subTest(name=name, value=value):
                    with self.assertRaisesRegex(ValueError,
                                                f"^en.yml: {name} должен быть словарём"):
                        parse_with(**{name: value})

    def test_site_and_slugs_may_be_empty(self):
        for name in ("site", "slugs"):
            for value in (None, [], ""):
                with self.subTest(name=name, value=value):
                    self.assertEqual(getattr(parse_with(**{name: value}), name), {})

    def test_slugs_are_strings_to_strings(self):
        for slugs in ({"massazh": 5}, {"massazh": None}, {5: "massage"}):
            with self.subTest(slugs=slugs):
                with self.assertRaisesRegex(ValueError, "^en.yml: slugs.*строка"):
                    parse_with(slugs=slugs)

    def test_url_prefix_must_be_empty_or_slash_and_lowercase_word(self):
        for prefix in ("en", "/En", "/en/us", "/1en", "/-en", "/en_us", "/en us", 5):
            with self.subTest(prefix=prefix):
                with self.assertRaisesRegex(ValueError, "^en.yml: url_prefix"):
                    parse_with(url_prefix=prefix)

    def test_url_prefix_is_normalised(self):
        for prefix, expected in (("", ""), ("/", ""), ("/en", "/en"), ("/en/", "/en"),
                                 ("/en-gb", "/en-gb"), ("/e2", "/e2")):
            with self.subTest(prefix=prefix):
                self.assertEqual(parse_with(url_prefix=prefix).url_prefix, expected)


class SiteProblemsTest(unittest.TestCase):
    def setUp(self):
        self.site = build.load()[0]

    def test_every_missing_string_is_named(self):
        problems = site_problems(self.site, parse_with(site={"tagline": "Salon"}))
        self.assertNotIn("site tagline: нет перевода", problems)
        self.assertIn("site hours: нет перевода", problems)
        self.assertIn("site business.description: нет перевода", problems)

    def test_empty_translation_of_an_empty_master_string_is_fine(self):
        locale = parse_with(site={"hours": ""})
        self.assertNotIn("site hours: нет перевода", site_problems({"hours": ""}, locale))

    def test_empty_translation_of_a_filled_master_string_is_still_missing(self):
        locale = parse_with(site={"hours": ""})
        self.assertIn("site hours: нет перевода", site_problems(self.site, locale))

    def untranslatable(self, site):
        """Проблемы блока site файла языка, кроме отсутствующих переводов."""
        problems = site_problems(self.site, parse_with(site=site))
        return [problem for problem in problems if "нет перевода" not in problem]

    def test_empty_site_root_is_not_a_problem(self):
        self.assertEqual(self.untranslatable({}), [])

    def test_untranslatable_field_is_one_problem(self):
        for path, site in (
                ("business.currency", {"business": {"currency": "USD"}}),
                ("business.telephone", {"business": {"telephone": "+1 555"}}),
                ("locations[0].current", {"locations": [{"current": False}, {"city": "Da Nang"}]}),
                ("business.same_as", {"business": {"same_as": []}}),
                ("contacts", {"contacts": {}})):
            with self.subTest(path=path):
                self.assertEqual(self.untranslatable(site), [
                    f"site {path}: поле не переводится — значение берётся из site.yml"])

    def test_salon_site_link_is_not_allowed_until_the_second_language_site_exists(self):
        site = {"locations": [{"city": "Koh Samui", "url": "https://th.neva.beauty/en/"}]}
        self.assertEqual(self.untranslatable(site), [
            "site locations[0].url: поле не переводится — значение берётся из site.yml"])

    def test_translatable_strings_are_allowed(self):
        site = {"tagline": "Salon", "locations": [{"city": "Samui"}, {"country": "Vietnam"}],
                "business": {"description": "A beauty center"}}
        self.assertEqual(self.untranslatable(site), [])

    def test_language_links_are_empty_today(self):
        self.assertEqual(SITE_LANGUAGE_LINKS, ())

    def test_real_english_file_has_nothing_untranslatable(self):
        self.assertEqual(site_problems(self.site, load_locale("en")), [])


class UiProblemsStrictTest(unittest.TestCase):
    def setUp(self):
        self.main = load_locale("ru")

    def problems_of(self, **changes):
        return ui_problems(self.main, replace(self.main, code="en", ui={**self.main.ui, **changes}))

    def test_empty_translation_of_non_empty_string(self):
        for empty in ("", "   ", NBSP):
            with self.subTest(empty=empty):
                self.assertEqual(self.problems_of(**{"nav.home": empty}),
                                 ["ui nav.home: пустой перевод"])

    def test_empty_translation_of_empty_string_is_fine(self):
        main = replace(self.main, ui={**self.main.ui, "nav.home": ""})
        self.assertEqual(ui_problems(main, replace(main, code="en")), [])

    def test_unbalanced_brace_is_a_problem_not_an_exception(self):
        for text in ("from {price", "from price}", "from {price} {", "{{ {price"):
            with self.subTest(text=text):
                self.assertEqual(self.problems_of(**{"price.from": text}), [
                    "ui price.from: непарная фигурная скобка — "
                    "буквальные { и } пишутся удвоенными"])

    def test_positional_field_is_one_problem(self):
        for field in ("", "0", "0.title", "[0]"):
            with self.subTest(field=field):
                self.assertEqual(self.problems_of(**{"nav.home": f"Home {{{field}}}"}), [
                    f"ui nav.home: позиционная подстановка {{{field}}} — "
                    f"допустимы только именованные, как в русской строке"])

    def test_doubled_braces_are_not_params(self):
        self.assertEqual(self.problems_of(**{"nav.home": "Home {{brand}}"}), [])

    def test_conversion_or_format_spec_is_one_problem(self):
        for field in ("price!r", "price:d", "price!s:>10", "price:{width}"):
            with self.subTest(field=field):
                self.assertEqual(self.problems_of(**{"price.from": f"from {{{field}}}"}), [
                    f"ui price.from: подстановка {{{field}}} с преобразованием или "
                    f"форматом — допустимы только простые именованные, как в русской строке"])

    def test_real_english_file_has_no_problems(self):
        """Живой en.yml держит {title} в трёх строках, где русская его не содержит."""
        self.assertEqual(ui_problems(self.main, load_locale("en")), [])


if __name__ == "__main__":
    unittest.main()
