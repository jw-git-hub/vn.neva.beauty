import unittest

import check_header_fit as fit


def item(left, right, visible=True):
    return {"left": left, "right": right, "visible": visible}


def measured(**changes):
    """Шапка на 1200 px: логотип, меню, пилюля и кнопка с зазорами по 24 px."""
    base = {
        "hasHeader": True,
        "items": {
            fit.LOGO: item(24, 200),
            fit.NAV: item(224, 800),
            fit.LANG_PILL: item(824, 864),
            fit.CTA: item(888, 1000),
        },
        "burgerVisible": False,
        "spareItemMissing": False,
        "freeSpace": 51.5,
        "contentLeft": 24,
        "contentRight": 1176,
        "minGap": 24,
        "logoSqueeze": 0,
        "navHeight": 36,
        "tallestNavItemHeight": 36,
        "navItemCount": 7,
        "documentOverflow": 0,
    }
    base.update(changes)
    return base


def burger_page(**changes):
    hidden = {name: item(0, 0, visible=name == fit.LOGO) for name in fit.ITEM_ORDER}
    return measured(**{"items": hidden, "burgerVisible": True, **changes})


def with_item(name, **changes):
    items = dict(measured()["items"])
    items[name] = {**items[name], **changes}
    return items


class DesktopFindingsTest(unittest.TestCase):
    def test_fitting_header_has_no_findings(self):
        self.assertEqual([], fit.desktop_findings(measured()))

    def test_gap_below_style_minimum_is_a_finding(self):
        items = with_item(fit.NAV, right=810)
        findings = fit.desktop_findings(measured(items=items))
        self.assertEqual(1, len(findings))
        self.assertIn("меню — переключатель языка", findings[0])

    def test_gap_within_tolerance_passes(self):
        items = with_item(fit.NAV, right=800.4)
        self.assertEqual([], fit.desktop_findings(measured(items=items)))

    def test_button_past_container_is_a_finding(self):
        items = with_item(fit.CTA, left=1000, right=1230)
        findings = fit.desktop_findings(measured(items=items))
        self.assertTrue(any("вылезает за контейнер" in finding for finding in findings))

    def test_menu_in_two_rows_is_a_finding(self):
        findings = fit.desktop_findings(measured(navHeight=72))
        self.assertEqual(["меню не в один ряд (высота 72 px)"], findings)

    def test_page_wider_than_window_is_a_finding(self):
        findings = fit.desktop_findings(measured(documentOverflow=12))
        self.assertEqual(["страница шире окна на 12 px"], findings)

    def test_squeezed_logo_mark_is_a_finding(self):
        findings = fit.desktop_findings(measured(logoSqueeze=34.4))
        self.assertEqual(["знак логотипа сжат на 34.4 px"], findings)

    def test_rounding_squeeze_of_logo_passes(self):
        self.assertEqual([], fit.desktop_findings(measured(logoSqueeze=0.5)))

    def test_menu_without_plain_item_cannot_check_spare_room(self):
        findings = fit.desktop_findings(measured(spareItemMissing=True))
        self.assertEqual(1, len(findings))
        self.assertIn("нет пункта без выпадающего списка", findings[0])

    def test_edge_tolerance_is_half_a_pixel(self):
        self.assertEqual([], fit.desktop_findings(measured(items=with_item(fit.CTA, right=1176.4))))
        findings = fit.desktop_findings(measured(items=with_item(fit.CTA, right=1176.7)))
        self.assertTrue(any("вылезает за контейнер" in finding for finding in findings))

    def test_hidden_menu_is_named_and_gaps_are_not_judged(self):
        items = with_item(fit.NAV, visible=False)
        findings = fit.desktop_findings(measured(items=items, burgerVisible=True))
        self.assertEqual(["не видно: меню", "бургер виден вместе с меню"], findings)


class MeasureArgumentsTest(unittest.TestCase):
    def test_hard_spare_item_is_plain_and_reference_item_has_dropdown(self):
        self.assertFalse(fit.MEASURE_SPARE_ITEM["withDropdown"])
        self.assertTrue(fit.MEASURE_REFERENCE_ITEM["withDropdown"])
        self.assertEqual(fit.EXTRA_ITEMS, fit.MEASURE_SPARE_ITEM["extraItems"])
        self.assertEqual(0, fit.MEASURE_NO_SPARE_ITEM["extraItems"])


class FormatReferenceTest(unittest.TestCase):
    def test_smallest_free_space_per_language_is_printed(self):
        line = fit.format_reference({"ru": [0.0, -0.55, 3.2], "en": [71.25, 80]})
        self.assertIn("en 71.2, ru -0.6 px", line)
        self.assertIn("справка", line)


class BurgerFindingsTest(unittest.TestCase):
    def test_burger_without_desktop_header_has_no_findings(self):
        self.assertEqual([], fit.burger_findings(burger_page()))

    def test_missing_burger_is_a_finding(self):
        findings = fit.burger_findings(burger_page(burgerVisible=False))
        self.assertEqual(["бургер не виден"], findings)

    def test_desktop_items_in_header_are_named(self):
        items = with_item(fit.NAV)
        findings = fit.burger_findings(measured(items=items, burgerVisible=True))
        self.assertEqual(1, len(findings))
        self.assertIn("меню, переключатель языка, кнопка записи", findings[0])


class HeaderErrorsTest(unittest.TestCase):
    def test_error_names_page_width_and_state(self):
        errors = fit.header_errors("/en/", 1200, fit.STATE_SPARE_ITEM, measured(navHeight=72))
        self.assertEqual(["/en/ 1200 px [шапка + пункт]: меню не в один ряд (высота 72 px)"], errors)

    def test_page_without_header_is_an_error(self):
        errors = fit.header_errors("/x/", 1199, fit.STATE_BURGER, {"hasHeader": False})
        self.assertEqual(1, len(errors))
        self.assertIn("нет шапки", errors[0])

    def test_burger_state_uses_burger_rules(self):
        self.assertEqual([], fit.header_errors("/", 1199, fit.STATE_BURGER, burger_page()))

    def test_boundary_widths_are_adjacent(self):
        self.assertEqual(fit.HEADER_DESKTOP_WIDTH - 1, fit.BURGER_WIDTH)


if __name__ == "__main__":
    unittest.main()
