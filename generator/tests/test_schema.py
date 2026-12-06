import unittest

import json
import re

import build
import schema
from locales import load_locale, localized_site


class WebSiteLanguageTest(unittest.TestCase):
    @staticmethod
    def website_of(languages):
        site, _content, _prices = build.load()
        nodes = schema.business_nodes(site, languages)
        return next(node for node in nodes if node["@type"] == "WebSite")

    def test_website_names_every_language_of_the_site(self):
        self.assertEqual(self.website_of(["ru", "en"])["inLanguage"], ["ru", "en"])

    def test_website_language_is_list_even_for_one_language(self):
        self.assertEqual(self.website_of(["ru"])["inLanguage"], ["ru"])

    def test_render_passes_languages_to_graph(self):
        site, _content, _prices = build.load()
        rendered = schema.render(site, ["ru", "en"])
        graph = json.loads(re.search(r"\{.*\}", rendered, re.S).group(0))["@graph"]
        website = next(node for node in graph if node["@type"] == "WebSite")
        self.assertEqual(website["inLanguage"], ["ru", "en"])


class BeautySalonNodeTest(unittest.TestCase):
    @staticmethod
    def nodes_of(language):
        site, _content, _prices = build.load()
        nodes = schema.business_nodes(localized_site(site, load_locale(language)), ["ru", "en"])
        return {node["@type"]: node for node in nodes}

    def test_address_has_city_but_no_duplicate_region(self):
        for language in ("ru", "en"):
            with self.subTest(language=language):
                address = self.nodes_of(language)["BeautySalon"]["address"]
                self.assertEqual(address["addressLocality"], "Da Nang")
                self.assertNotIn("addressRegion", address)

    def test_salon_has_the_logo_of_its_organization(self):
        for language in ("ru", "en"):
            with self.subTest(language=language):
                nodes = self.nodes_of(language)
                self.assertTrue(nodes["BeautySalon"]["logo"].endswith("/logo-neva-beauty.png"))
                self.assertEqual(nodes["BeautySalon"]["logo"], nodes["Organization"]["logo"])

    def test_description_is_in_the_language_of_the_page(self):
        cyrillic = re.compile("[А-Яа-яЁё]")
        self.assertRegex(self.nodes_of("ru")["BeautySalon"]["description"], cyrillic)
        english = self.nodes_of("en")["BeautySalon"]["description"]
        self.assertTrue(english.startswith("Neva Beauty is a beauty center in Da Nang"))
        self.assertNotRegex(english, cyrillic)

    def test_rendered_graph_is_valid_json_with_the_description(self):
        site, _content, _prices = build.load()
        rendered = schema.render(site, ["ru", "en"])
        graph = json.loads(re.search(r"\{.*\}", rendered, re.S).group(0))["@graph"]
        salon = next(node for node in graph if node["@type"] == "BeautySalon")
        self.assertIn("description", salon)

    def test_salon_same_as_names_its_google_maps_card(self):
        """Карточка в Google Картах — профиль этой точки: она в sameAs салона рядом с соцсетями,
        и hasMap ведёт туда же. В sameAs бренда (Organization) карточки нет."""
        site, _content, _prices = build.load()
        business = site["business"]
        for language in ("ru", "en"):
            with self.subTest(language=language):
                nodes = self.nodes_of(language)
                salon_same_as = nodes["BeautySalon"]["sameAs"]
                self.assertEqual(salon_same_as, business["same_as"] + [business["maps_url"]])
                self.assertEqual(nodes["BeautySalon"]["hasMap"], business["maps_url"])
                self.assertNotIn(business["maps_url"], nodes["Organization"]["sameAs"])


CATALOG_NAME = "Tokio Inkarami — цены"
VND = "VND"


class OfferNodeTest(unittest.TestCase):
    """Позиции прайса в JSON-LD: цена одним числом — price и priceCurrency (как раньше,
    байт в байт), вилка — priceSpecification вместо price."""
    SINGLE = {"name": "Лоб", "desc": "", "price": 150000}
    RANGE = {"name": "Короткие волосы", "desc": "1 час", "price": 1600000, "price_max": 2080000}

    @staticmethod
    def offers_of(items):
        node = schema.offer_catalog_node(CATALOG_NAME, [{"title": "Цены", "items": items}], VND)
        return node["itemListElement"]

    def test_single_price_offer_is_unchanged_byte_for_byte(self):
        offer = self.offers_of([self.SINGLE])[0]
        self.assertEqual(
            json.dumps(offer, ensure_ascii=False),
            '{"@type": "Offer", "price": 150000, "priceCurrency": "VND", '
            '"itemOffered": {"@type": "Service", "name": "Лоб"}}')

    def test_single_price_offer_with_description_is_unchanged_byte_for_byte(self):
        offer = self.offers_of([{**self.SINGLE, "desc": "1 сеанс"}])[0]
        self.assertEqual(
            json.dumps(offer, ensure_ascii=False),
            '{"@type": "Offer", "price": 150000, "priceCurrency": "VND", '
            '"itemOffered": {"@type": "Service", "name": "Лоб", "description": "1 сеанс"}, '
            '"description": "1 сеанс"}')

    def test_range_offer_has_price_specification_instead_of_price(self):
        offer = self.offers_of([self.RANGE])[0]
        self.assertEqual(offer, {
            "@type": "Offer",
            "priceSpecification": {"@type": "PriceSpecification", "minPrice": 1600000,
                                   "maxPrice": 2080000, "priceCurrency": VND},
            "itemOffered": {"@type": "Service", "name": "Короткие волосы", "description": "1 час"},
            "description": "1 час"})
        self.assertNotIn("price", offer)

    def test_aggregate_offer_takes_lowest_lower_and_highest_upper_bound(self):
        node = schema._offers_node({"low": 1600000, "high": 3900000, "count": 3, "currency": VND})
        self.assertEqual(node, {"@type": "AggregateOffer", "priceCurrency": VND,
                                "lowPrice": 1600000, "highPrice": 3900000, "offerCount": 3})

    def test_single_position_with_range_is_offer_with_price_specification(self):
        node = schema._offers_node({"low": 1600000, "high": 2080000, "count": 1, "currency": VND})
        self.assertEqual(node, {"@type": "Offer", "priceSpecification": {
            "@type": "PriceSpecification", "minPrice": 1600000, "maxPrice": 2080000,
            "priceCurrency": VND}})

    def test_single_position_with_one_price_is_plain_offer(self):
        node = schema._offers_node({"low": 150000, "high": 150000, "count": 1, "currency": VND})
        self.assertEqual(node, {"@type": "Offer", "price": 150000, "priceCurrency": VND})
