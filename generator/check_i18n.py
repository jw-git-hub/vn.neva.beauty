"""Проверка языков сайта во всех собранных страницах. Падает (exit 1) при нарушении.

Английская версия ломается тихо: страница открывается и выглядит правильно, а поисковик
видит лишний hreflang на закрытой странице, ссылка ведёт на несуществующий файл или в
русский раздел, а в разметку попала кириллица. Здесь это ловится по собранным файлам:
  - hreflang и canonical каждой страницы сверены с одной таблицей маршрутов, поэтому
    взаимность пар следует сама: обе страницы пары читают одни и те же адреса;
  - структура страницы (заголовки, вопросы FAQ, строки прайса, типы JSON-LD)
    одинакова на всех языках;
  - ссылки, картинки и манифест неосновных языков указывают на существующие файлы,
    а ссылки на страницы — внутрь своего языка;
  - в неосновных языках нет кириллицы вне элементов с lang другого языка сборки (пустой,
    мусорный и неизвестный lang кириллицу не прячет), в том числе расширенной
    (U+0460–U+04FF), и в служебных файлах под префиксом языка (манифест, json, txt, xml,
    js, css, svg), а не только в страницах;
  - при непустом base_path каждая корневая ссылка начинается с него (иначе на превью по
    подпути она ведёт мимо сайта);
  - llms.txt разбирается на блоки языков (sitewide.language_blocks): блок каждого неосновного
    языка есть и без кириллицы;
  - sitemap содержит canonical каждой собранной страницы без noindex, без повторов и
    без лишнего; ожидаемый список берётся из самих страниц, а не из функции сборки sitemap;
  - у каждой страницы языка есть собранный файл, а под префиксом языка нет страниц,
    которых таблица маршрутов не знает (остались от прежнего адреса).
Запуск: python generator/check_i18n.py"""
import copy
import json
import re
import sys
import urllib.parse
from collections import Counter, namedtuple

from bs4 import BeautifulSoup

import build
import check_contacts
import taxonomy
from language_switch import is_multilingual
from routes import INDEX_FILE, Routes
from sitewide import language_blocks

SITE = check_contacts.SITE
SITEMAP_FILE = "sitemap.xml"
LLMS_FILE = "llms.txt"
X_DEFAULT = "x-default"
NOINDEX_TOKEN = "noindex"
HTML_EXTENSION = ".html"
# Служебные текстовые файлы под префиксом языка: в них тоже не должно быть кириллицы.
LANGUAGE_TEXT_SUFFIXES = (".webmanifest", ".json", ".txt", ".xml", ".js", ".css", ".svg")
# Селекторы строк прайса — те же, что в check_prices.py: позиции панелей и комбо.
PRICE_ROW_SELECTOR = ".pricelist__panel .pricelist__row, .pricelist__panel .combo"
JSON_LD_SELECTOR = 'script[type="application/ld+json"]'
# Всё, что тянется с адреса: ссылки, подключения, картинки, карточка превью.
ADDRESSED_SELECTOR = "a[href], link[href], img[src], meta[property='og:image'][content]"
ADDRESS_ATTRIBUTES = ("href", "src", "content")
# Кириллица буквой или записью \\uXXXX (так |tojson пишет её в скриптах): весь блок
# U+0400–U+04FF, включая расширенную кириллицу U+0460–U+04FF (ѣ, ҙ, ӏ и подобные).
CYRILLIC_PATTERN = r"(?:[\u0400-\u04FF]|\\u04[0-9a-fA-F]{2})"
# Фрагмент вокруг кириллицы: 20 знаков до буквы, сама буква и 39 после — всего до 60.
FRAGMENT_RE = re.compile(r"[^\n]{0,20}" + CYRILLIC_PATTERN + r"[^\n]{0,39}")
FRAGMENT_LENGTH = 60
FRAGMENT_LIMIT = 3
FRAGMENT_SEPARATOR = " | "
SITEMAP_LOC_RE = re.compile(r"<loc>([^<]+)</loc>")

# Всё, что проверкам страницы нужно знать о сайте.
Setup = namedtuple("Setup", "routes base_url base_path")
Signature = namedtuple("Signature", "headings faq_questions price_rows json_ld_types")
# Итог обхода страниц: ошибки, отпечатки {страница: {язык: Signature}}, число прочитанных
# страниц и адреса, которые обязаны быть в sitemap.
PageReport = namedtuple("PageReport", "errors signatures checked indexable_urls")
SIGNATURE_LABELS = {"headings": "уровни заголовков", "faq_questions": "вопросов FAQ",
                    "price_rows": "строк прайса", "json_ld_types": "типы JSON-LD"}


def is_noindex(soup):
    """Страница закрыта от индексации своим meta robots, а не списком в проверке."""
    robots = soup.find("meta", attrs={"name": "robots"})
    return bool(robots) and NOINDEX_TOKEN in robots.get("content", "").lower()


def alternate_pairs(soup):
    """Все (hreflang, href) страницы; повтор остаётся повтором."""
    return [(link["hreflang"], link.get("href", ""))
            for link in soup.select("link[rel~=alternate][hreflang]")]


def expected_alternates(page_id, routes):
    pairs = [(locale.html_lang, routes.url(locale, page_id)) for locale in routes.locales]
    return pairs + [(X_DEFAULT, routes.x_default(page_id))]


def hreflang_errors(soup, page_id, locale, routes, noindex):
    """Индексируемая страница: свой canonical и полный набор hreflang со всеми языками
    и x-default. Закрытая от индексации: ни одного hreflang."""
    found = alternate_pairs(soup)
    if noindex:
        return [f"{page_id} [{locale.code}]: hreflang на странице noindex: {found}"] if found else []
    return canonical_errors(soup, page_id, locale, routes) \
        + alternate_errors(found, page_id, locale, routes)


def canonical_errors(soup, page_id, locale, routes):
    canonical = soup.find("link", rel="canonical")
    actual = canonical.get("href") if canonical else None
    expected = routes.url(locale, page_id)
    if actual == expected:
        return []
    return [f"{page_id} [{locale.code}]: canonical {actual!r}, ожидался {expected!r}"]


def alternate_errors(found, page_id, locale, routes):
    expected = sorted(expected_alternates(page_id, routes))
    if sorted(found) == expected:
        return []
    return [f"{page_id} [{locale.code}]: hreflang {sorted(found)}, ожидались {expected}"]


def json_ld_nodes(soup):
    """Узлы JSON-LD страницы: из @graph, из списка или сам объект."""
    nodes = []
    for script in soup.select(JSON_LD_SELECTOR):
        data = json.loads(script.string or "null")
        nodes += data.get("@graph", [data]) if isinstance(data, dict) else list(data or [])
    return nodes


def count_type(data, type_name):
    """Сколько узлов указанного @type во вложенной структуре."""
    if isinstance(data, dict):
        own = 1 if data.get("@type") == type_name else 0
        return own + sum(count_type(value, type_name) for value in data.values())
    if isinstance(data, list):
        return sum(count_type(item, type_name) for item in data)
    return 0


def node_type_name(node):
    node_type = node.get("@type", "")
    return "+".join(sorted(node_type)) if isinstance(node_type, list) else str(node_type)


def signature(soup):
    """Отпечаток структуры страницы: он обязан совпасть на всех языках."""
    nodes = json_ld_nodes(soup)
    headings = tuple(int(tag.name[1]) for tag in soup.find_all(re.compile(r"^h[1-6]$")))
    return Signature(headings=headings,
                     faq_questions=count_type(nodes, "Question"),
                     price_rows=len(soup.select(PRICE_ROW_SELECTOR)),
                     json_ld_types=tuple(sorted(node_type_name(node) for node in nodes)))


def signature_errors(page_id, signatures, main_code):
    """Отпечаток страницы каждого языка против основного. signatures: {код языка: Signature}."""
    if main_code not in signatures:
        return []
    main = signatures[main_code]
    errors = []
    for code, current in signatures.items():
        for field in Signature._fields:
            if getattr(current, field) != getattr(main, field):
                errors.append(f"{page_id} [{code}]: {SIGNATURE_LABELS[field]} "
                              f"{getattr(current, field)}, у {main_code}: {getattr(main, field)}")
    return errors


def site_path(address, base_url, base_path):
    """Путь внутри сайта (без base_path, запроса и якоря) или None для чужих адресов."""
    address = address.strip()
    if address.startswith(base_url):
        address = address[len(base_url):] or "/"
    if not address.startswith("/") or address.startswith("//"):
        return None
    path = urllib.parse.unquote(urllib.parse.urlsplit(address).path)
    if base_path and (path == base_path or path.startswith(base_path + "/")):
        path = path[len(base_path):] or "/"
    return path


def is_page_path(path):
    """Каталог или .html — страница; файл с другим расширением (css, jpg, xml) — нет."""
    last = path.rstrip("/").rsplit("/", 1)[-1]
    return path.endswith("/") or path.endswith(HTML_EXTENSION) or "." not in last


def file_exists(site_dir, path):
    target = site_dir / path.lstrip("/")
    return (target / INDEX_FILE).is_file() if target.is_dir() else target.is_file()


def is_language_switch(tag, locale, locales):
    """Ссылка с hreflang другого языка сборки (переключатель) уходит из языка намеренно;
    пустой, чужой для сборки и свой hreflang — не переход."""
    return tag.name == "a" \
        and primary_language(tag.get("hreflang")) in foreign_languages(locale, locales)


def link_problem(tag, path, locale, locales, site_dir):
    if not file_exists(site_dir, path):
        return f"нет файла {path}"
    prefix = locale.url_prefix + "/"
    if tag.name == "a" and is_page_path(path) and not is_language_switch(tag, locale, locales) \
            and not (path + "/").startswith(prefix):
        return f"ссылка {path} ведёт за пределы {prefix}"
    return None


def base_path_problem(address, base_path):
    """Корневая ссылка («/en/…») без префикса base_path: на превью по подпути она ведёт
    мимо сайта, хотя файл с таким путём в сборке есть и проверка файла её пропустила бы.
    Полные адреса и относительные ссылки не трогаются."""
    address = address.strip()
    is_root_link = address.startswith("/") and not address.startswith("//")
    if not base_path or not is_root_link:
        return None
    if address == base_path or address.startswith((base_path + "/", base_path + "?", base_path + "#")):
        return None
    return f"ссылка без префикса {base_path}"


def link_errors(soup, page_name, locale, locales, site_dir, base_url, base_path=""):
    """Ссылки, подключения и картинки страницы. Любой язык: корневая ссылка начинается
    с base_path. Неосновной язык: файл существует, страница лежит под префиксом языка;
    основной язык этой частью не охватывается."""
    is_main = locale.code == locales[0].code
    errors = []
    for tag in soup.select(ADDRESSED_SELECTOR):
        address = next(tag[name] for name in ADDRESS_ATTRIBUTES if tag.has_attr(name))
        problem = base_path_problem(address, base_path)
        path = None if is_main or problem else site_path(address, base_url, base_path)
        problem = problem or (link_problem(tag, path, locale, locales, site_dir) if path is not None else None)
        if problem:
            errors.append(f"{page_name}: <{tag.name}> {address!r}: {problem}")
    return errors


def primary_language(lang):
    """Основной подтег языка: «en-GB» и «EN» дают «en»."""
    return (lang or "").split("-")[0].lower()


def foreign_languages(locale, locales):
    """Основные подтеги других языков сборки: чужой язык для страницы языка locale.
    Пустой, мусорный или неизвестный lang в их число не входит."""
    own = primary_language(locale.html_lang)
    return {primary_language(other.html_lang) for other in locales} - {own}


def without_foreign_language(soup, foreign):
    """Копия страницы без элементов, чей lang — другой язык сборки (переключатель языка);
    en-GB и EN на английской странице остаются — сравнивается только основной подтег.
    Исходный soup не меняется."""
    copied = copy.copy(soup)
    for element in copied.find_all(lang=True):
        if not element.decomposed and primary_language(element.get("lang")) in foreign:
            element.decompose()
    return copied


def fragment_errors(text, name):
    """Одна строка о кириллице в тексте: число мест и до трёх коротких фрагментов."""
    fragments = [match.group().strip() for match in FRAGMENT_RE.finditer(text)]
    if not fragments:
        return []
    shown = FRAGMENT_SEPARATOR.join(fragments[:FRAGMENT_LIMIT])
    return [f"{name}: кириллица ({len(fragments)} мест): {shown}"]


def cyrillic_errors(soup, page_name, foreign):
    """Кириллица в разметке неосновного языка: текст, атрибуты, скрипты, JSON-LD.
    Элементы с lang другого языка сборки (foreign) не читаются."""
    return fragment_errors(str(without_foreign_language(soup, foreign)), page_name)


def language_file_errors(site_dir, locales):
    """Кириллица в служебных текстовых файлах под префиксом неосновного языка
    (манифест языка и подобные): не HTML, поэтому страничная проверка их не видит."""
    errors = []
    for locale in locales[1:]:
        root = site_dir / locale.url_prefix.lstrip("/")
        for found in sorted(root.rglob("*")):
            if found.is_file() and found.suffix in LANGUAGE_TEXT_SUFFIXES:
                shown = str(found.relative_to(site_dir.parent))
                errors += fragment_errors(found.read_text(encoding="utf-8"), shown)
    return errors


def llms_errors(text, site, locales):
    """llms.txt: блок каждого неосновного языка есть и без кириллицы. Файл не страница,
    а блоки его языков — свои тексты, поэтому читается блок, а не весь файл."""
    if not is_multilingual(len(locales)):
        return []
    blocks = language_blocks(text, site, locales)
    errors = []
    for locale in locales[1:]:
        if locale.code in blocks:
            errors += fragment_errors(blocks[locale.code], f"{LLMS_FILE} [{locale.code}]")
        else:
            errors.append(f"{LLMS_FILE}: нет блока языка {locale.code}")
    return errors


def sitemap_errors(sitemap_text, expected_urls):
    """<loc> sitemap равны ожидаемым адресам без повторов."""
    found = Counter(SITEMAP_LOC_RE.findall(sitemap_text))
    errors = [f"sitemap: нет адреса {url}" for url in expected_urls if url not in found]
    errors += [f"sitemap: лишний адрес {url}" for url in found if url not in expected_urls]
    errors += [f"sitemap: адрес {url} повторён {count} раз"
               for url, count in found.items() if count > 1]
    return errors


def indexable_urls_of(soup):
    """canonical страницы, если она открыта для индексации; иначе пусто. Список — чтобы
    складывать результаты страниц."""
    canonical = soup.find("link", rel="canonical")
    if is_noindex(soup) or not canonical or not canonical.get("href"):
        return []
    return [canonical["href"]]


def page_errors(soup, name, page_id, locale, setup):
    """Проверки одной страницы, не требующие сравнения с другими языками."""
    errors = hreflang_errors(soup, page_id, locale, setup.routes, is_noindex(soup))
    locales = setup.routes.locales
    errors += link_errors(soup, name, locale, locales, SITE, setup.base_url, setup.base_path)
    if locale.code != locales[0].code:
        errors += cyrillic_errors(soup, name, foreign_languages(locale, locales))
    return errors


def stale_page_errors(site_dir, locales, expected_files):
    """Страницы под префиксом неосновного языка, которых нет среди ожидаемых файлов:
    после смены адреса старый файл остался бы в сборке. expected_files: {код языка: файлы}."""
    errors = []
    for locale in locales[1:]:
        for found in sorted((site_dir / locale.url_prefix.lstrip("/")).rglob("*" + HTML_EXTENSION)):
            if found not in expected_files.get(locale.code, set()):
                errors.append(f"лишняя страница: {found.relative_to(site_dir.parent)}")
    return errors


def check_pages(site, content, setup):
    """Обход всех ожидаемых страниц: PageReport. Нет файла пары — ошибка, а не сбой."""
    errors, signatures, urls, expected_files, checked = [], {}, [], {}, 0
    for locale, page_id, path in check_contacts.locale_pages(site, content, setup.routes.locales):
        expected_files.setdefault(locale.code, set()).add(path)
        shown = str(path.relative_to(SITE.parent))
        if not path.is_file():
            errors.append(f"нет пары: {shown}")
            continue
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        errors += page_errors(soup, shown, page_id, locale, setup)
        signatures.setdefault(page_id, {})[locale.code] = signature(soup)
        urls += indexable_urls_of(soup)
        checked += 1
    errors += stale_page_errors(SITE, setup.routes.locales, expected_files)
    errors += language_file_errors(SITE, setup.routes.locales)
    return PageReport(errors, signatures, checked, urls)


def make_setup(site, content):
    base_path = site.get("base_path", "").rstrip("/")
    locales = build.load_locales(site)
    routes = Routes(locales, taxonomy.page_ids(content), site["base_url"],
                    build.load_x_default_locale(site), base_path)
    return Setup(routes, site["base_url"], base_path)


def main():
    site, content, _ = build.load()
    setup = make_setup(site, content)
    report = check_pages(site, content, setup)
    errors = list(report.errors)
    main_code = setup.routes.locales[0].code
    for page_id, by_locale in report.signatures.items():
        errors += signature_errors(page_id, by_locale, main_code)
    errors += llms_errors((SITE / LLMS_FILE).read_text(encoding="utf-8"), site,
                          setup.routes.locales)
    errors += sitemap_errors((SITE / SITEMAP_FILE).read_text(encoding="utf-8"),
                             report.indexable_urls)
    print(f"страниц проверено: {report.checked}")
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    print("I18N OK — пары языков, hreflang, ссылки и алфавит в порядке")


if __name__ == "__main__":
    main()
