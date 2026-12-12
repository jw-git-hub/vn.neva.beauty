import copy
import unittest

import overlay

MASTER = {
    "home": {"seo_title": "Главная", "hero_title_lines": ["Красота", "в Дананге"],
             "faq": [{"q": "Вопрос?", "a": "Ответ."}],
             "popular": [{"slug": "lpg-massazh", "label": "LPG", "name": "LPG Массаж - Тело"}]},
    "services": {"lpg-massazh": {"title": "LPG-массаж", "hero_image": "lpg-massazh",
                                 "related": ["smas-lifting"]}},
}
FULL = {
    "home": {"seo_title": "Home", "hero_title_lines": ["Beauty in Da Nang"],
             "faq": [{"q": "Question?", "a": "Answer."}], "popular": [{"label": "LPG"}]},
    "services": {"lpg-massazh": {"title": "LPG Massage"}},
}


class MergeTranslationTest(unittest.TestCase):
    def test_full_translation_merges(self):
        merged, problems = overlay.merge_translation(MASTER, FULL)
        self.assertEqual(problems, [])
        self.assertEqual(merged["home"]["faq"][0]["q"], "Question?")
        self.assertEqual(merged["home"]["popular"][0]["name"], "LPG Массаж - Тело")
        self.assertEqual(merged["services"]["lpg-massazh"]["related"], ["smas-lifting"])

    def test_hero_lines_may_split_differently(self):
        merged, _ = overlay.merge_translation(MASTER, FULL)
        self.assertEqual(merged["home"]["hero_title_lines"], ["Beauty in Da Nang"])

    def test_master_is_not_mutated(self):
        snapshot = copy.deepcopy(MASTER)
        overlay.merge_translation(MASTER, FULL)
        self.assertEqual(MASTER, snapshot)

    def test_missing_field_is_named(self):
        partial = copy.deepcopy(FULL); del partial["home"]["faq"][0]["a"]
        self.assertEqual(overlay.merge_translation(MASTER, partial)[1],
                         ["home.faq[0].a: нет перевода"])

    def test_missing_subtree_names_every_field(self):
        partial = copy.deepcopy(FULL); del partial["services"]
        self.assertEqual(overlay.merge_translation(MASTER, partial)[1],
                         ["services.lpg-massazh.title: нет перевода"])

    def test_empty_overlay_lists_everything(self):
        problems = overlay.merge_translation(MASTER, {})[1]
        self.assertEqual(len(problems), len(overlay.source_strings(MASTER)))

    def test_extra_key_is_error(self):
        extra = copy.deepcopy(FULL); extra["home"]["subtitle"] = "Extra"
        self.assertIn("home.subtitle: лишний ключ — в мастере его нет",
                      overlay.merge_translation(MASTER, extra)[1])

    def test_untranslatable_field_is_error(self):
        wrong = copy.deepcopy(FULL); wrong["home"]["popular"][0]["name"] = "LPG Body"
        self.assertIn("home.popular[0].name: поле не переводится, в переводе его быть не должно",
                      overlay.merge_translation(MASTER, wrong)[1])

    def test_list_of_other_length_is_error(self):
        short = copy.deepcopy(FULL); short["home"]["faq"] = []
        self.assertIn("home.faq: в мастере 1 элементов, в переводе 0",
                      overlay.merge_translation(MASTER, short)[1])

    def test_list_of_other_length_gives_one_problem_not_one_per_item(self):
        """Элементы списка другой длины не разбираются по полям: хватает одной строки о длине."""
        short = copy.deepcopy(FULL); short["home"]["faq"] = []
        self.assertEqual(overlay.merge_translation(MASTER, short)[1],
                         ["home.faq: в мастере 1 элементов, в переводе 0"])

    def test_list_of_other_length_keeps_master_items(self):
        short = copy.deepcopy(FULL); short["home"]["faq"] = []
        merged, _ = overlay.merge_translation(MASTER, short)
        self.assertEqual(merged["home"]["faq"], MASTER["home"]["faq"])

    def test_empty_string_is_error(self):
        empty = copy.deepcopy(FULL); empty["home"]["seo_title"] = ""
        self.assertEqual(overlay.merge_translation(MASTER, empty)[1],
                         ["home.seo_title: перевод должен быть непустой строкой"])


class EmptyMasterLeafTest(unittest.TestCase):
    """Пустой лист мастера: ключ необязателен, а текст в переводе — проблема."""

    def problems(self, master, translation):
        return overlay.merge_translation(master, translation)[1]

    def test_empty_master_string_allows_empty_translation(self):
        master = {"page": {"intro": "", "h1": "Косметика"}}
        self.assertEqual(self.problems(master, {"page": {"intro": "", "h1": "Cosmetics"}}), [])

    def test_empty_master_leaf_does_not_need_the_key(self):
        for empty in ("", []):
            with self.subTest(empty=empty):
                master = {"page": {"hero_title_lines": empty, "h1": "Косметика"}}
                merged, problems = overlay.merge_translation(master, {"page": {"h1": "Cosmetics"}})
                self.assertEqual(problems, [])
                self.assertEqual(merged["page"]["hero_title_lines"], empty)

    def test_text_in_place_of_an_empty_master_leaf_is_error(self):
        for empty, text in (("", "Cancel a day ahead"), ([], ["Beauty"])):
            with self.subTest(empty=empty):
                master = {"page": {"hero_title_lines": empty, "h1": "Косметика"}}
                wrong = {"page": {"hero_title_lines": text, "h1": "Cosmetics"}}
                self.assertEqual(self.problems(master, wrong), [
                    "page.hero_title_lines: в мастере пусто — перевод тоже пустой"])

    def test_null_in_place_of_an_empty_master_leaf_is_fine(self):
        """Ключ без значения в YAML (`intro:`) — тоже пустой лист, не текст."""
        for empty in ("", []):
            with self.subTest(empty=empty):
                master = {"page": {"intro": empty, "h1": "Косметика"}}
                merged, problems = overlay.merge_translation(
                    master, {"page": {"intro": None, "h1": "Cosmetics"}})
                self.assertEqual(problems, [])
                self.assertEqual(merged["page"]["intro"], empty)


class OverlayRootTest(unittest.TestCase):
    def test_root_that_is_not_a_dictionary_names_the_file(self):
        problems = overlay.merge_translation(MASTER, ["not", "a", "dictionary"],
                                             "en/content.yml")[1]
        self.assertEqual(problems[0], "en/content.yml: в переводе должен быть словарь")
        self.assertFalse([problem for problem in problems if problem.startswith(":")])

    def test_root_without_a_file_name_is_called_overlay(self):
        problems = overlay.merge_translation(MASTER, "text")[1]
        self.assertEqual(problems[0], "накладка: в переводе должен быть словарь")

    def test_empty_overlay_root_is_not_a_root_problem(self):
        self.assertNotIn("накладка: в переводе должен быть словарь",
                         overlay.merge_translation(MASTER, None)[1])


class ListLengthTest(unittest.TestCase):
    MASTER = {"page": {"text": ["Раз", "Два"], "hero_title_lines": ["Красота", "в Дананге"]}}

    def problems(self, text, lines=("Beauty",)):
        translation = {"page": {"text": text, "hero_title_lines": list(lines)}}
        return overlay.merge_translation(self.MASTER, translation)[1]

    def test_list_of_other_length_is_a_problem_with_the_path(self):
        for text in (["One"], ["One", "Two", "Three"]):
            with self.subTest(text=text):
                self.assertEqual(self.problems(text), [
                    f"page.text: в мастере 2 элементов, в переводе {len(text)}"])

    def test_list_of_the_same_length_passes(self):
        self.assertEqual(self.problems(["One", "Two"]), [])

    def test_hero_lines_may_change_length(self):
        self.assertEqual(self.problems(["One", "Two"], lines=["A", "B", "C"]), [])

    def test_only_hero_lines_may_change_length(self):
        self.assertEqual(overlay.FREE_LENGTH_FIELDS, ("hero_title_lines",))

    def test_list_with_an_empty_string_is_still_a_problem(self):
        self.assertEqual(self.problems(["One", ""]), [
            "page.text: перевод должен быть непустым списком строк"])


class SourceStringsTest(unittest.TestCase):
    def test_paths_and_texts(self):
        strings = overlay.source_strings(MASTER)
        self.assertEqual(strings["home.faq[0].q"], "Вопрос?")
        self.assertEqual(strings["home.hero_title_lines"], "Красота\nв Дананге")
        self.assertEqual(strings["services.lpg-massazh.title"], "LPG-массаж")
        self.assertNotIn("home.popular[0].name", strings)

    def test_real_master_has_450_fields(self):
        """06.12.2026: 414 → 416 — вернулись поля h1 эпиляции и тату; +33 — услуга Tokio Inkarami, +1 — её price_lead."""
        import build
        self.assertEqual(len(overlay.source_strings(build.load()[1])), 450)
