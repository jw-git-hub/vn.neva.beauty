"""IndexNow: Bing и Яндекс узнают о страницах сайта сразу после выкладки, а не при обходе.

Три части.

1. Сборка кладёт в корень сайта файл-ключ `<ключ>.txt` (его содержимое — сам ключ): по нему
   поисковик убеждается, что адреса присылает хозяин сайта.
2. В сборке, до выкладки, режим `changed` сравнивает каждую страницу sitemap.xml (оба языка)
   с той, что сейчас отдаёт живой сайт. Что изменилось, видно только сейчас: после выкладки
   на сайте уже новые страницы. Отпечатки ассетов (`?v=…`) при сравнении вырезаются: правка
   CSS меняет ссылку на бандл во всех страницах, но не их текст. Новая страница (на сайте её
   нет) и страница, которую сайт не отдал, считаются изменёнными: лучше лишний адрес,
   чем пропущенный. Результат — JSON-список адресов одной строкой в stdout.
3. После выкладки отдельная задача деплоя запускает режим `send`: он одним запросом
   отправляет присланный список адресов сервису.

Ключ и адрес сервиса — данные в site.yml, не код. Отказ сервиса не должен ронять выкладку:
сайт уже на месте, а уведомление поисковикам — удобство. Любая ошибка здесь превращается
в предупреждение в журнале прогона. В режиме `changed` stdout — канал данных (его кладут
в `$GITHUB_OUTPUT`), поэтому предупреждения и сбои чтения идут только в stderr.

Запуск:

    python generator/indexnow.py changed vn.neva.beauty         # изменившиеся страницы, JSON
    python generator/indexnow.py changed vn.neva.beauty --all   # все страницы sitemap
    python generator/indexnow.py send '<JSON-список адресов>'    # отправить сервису

Пустой вывод `changed` — сообщать нечего.
"""
import argparse
import http.client
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import yaml

SITE_FILE = Path(__file__).resolve().parent / "data" / "site.yml"
KEY_PATTERN = re.compile(r"[0-9a-f]{32}")
KEY_FILE_EXTENSION = ".txt"
SITEMAP_FILE = "sitemap.xml"
PAGE_FILE = "index.html"
SITEMAP_NAMESPACE = {"sitemap": "http://www.sitemaps.org/schemas/sitemap/0.9"}
ASSET_VERSION_PATTERN = re.compile(r"\?v=[0-9a-f]+")  # формат sitewide.asset_url
JSON_CONTENT_TYPE = "application/json; charset=utf-8"
USER_AGENT = "vn.neva.beauty deploy (IndexNow)"
REQUEST_TIMEOUT_SECONDS = 30
FETCH_TIMEOUT_SECONDS = 15
ACCEPTED_STATUSES = (200, 202)  # 202 — ключ принят, проверка файла у сервиса идёт отдельно
WORKFLOW_WARNING = "::warning::IndexNow: "
NOTHING_TO_SEND = "IndexNow: адресов нет — отправлять нечего"
CHANGED_COMMAND = "changed"
SEND_COMMAND = "send"


def check_key(config):
    """Ключ из site.yml; не 32 знака 0-9a-f — ошибка, которую лучше поймать при сборке."""
    key = str(config.get("key", ""))
    if not KEY_PATTERN.fullmatch(key):
        raise ValueError(f"site.yml indexnow.key: нужны 32 знака 0-9a-f, получено {key!r}")
    return key


def key_file_name(config):
    return check_key(config) + KEY_FILE_EXTENSION


def key_file_content(config):
    return check_key(config)


def stale_key_files(directory, config):
    """Файлы-ключи прежних ключей в каталоге сайта: после смены ключа они лишние."""
    current = key_file_name(config)
    return [path for path in sorted(directory.glob("*" + KEY_FILE_EXTENSION))
            if KEY_PATTERN.fullmatch(path.stem) and path.name != current]


def sitemap_urls(sitemap_xml):
    """Адреса страниц из sitemap.xml в порядке файла."""
    root = ElementTree.fromstring(sitemap_xml)
    return [loc.text.strip() for loc in root.findall("sitemap:url/sitemap:loc", SITEMAP_NAMESPACE)]


def build_payload(site, urls):
    """Тело запроса IndexNow: сайт, ключ, где лежит файл-ключ и список адресов."""
    base_url = site["base_url"]
    return {
        "host": urllib.parse.urlsplit(base_url).netloc,
        "key": key_file_content(site["indexnow"]),
        "keyLocation": f"{base_url}/{key_file_name(site['indexnow'])}",
        "urlList": list(urls),
    }


def post_json(endpoint, payload):
    """Отправляет JSON и возвращает код ответа; код ошибки сервиса — тоже ответ, а не исключение."""
    request = urllib.request.Request(
        endpoint, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": JSON_CONTENT_TYPE}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def submit(site, urls, send=None):
    """Отправляет адреса сервису из site.yml. `send(endpoint, payload)` → код ответа;
    без `send` — настоящий запрос (post_json)."""
    return (send or post_json)(site["indexnow"]["endpoint"], build_payload(site, urls))


def warn(message, file=None):
    """Предупреждение для журнала прогона; по умолчанию в stdout, в режиме changed — в stderr."""
    print(WORKFLOW_WARNING + message, file=file or sys.stdout)


def built_page_path(site_dir, url):
    """Собранный файл страницы: https://x/zapis/ → site_dir/zapis/index.html."""
    return site_dir / urllib.parse.urlsplit(url).path.lstrip("/") / PAGE_FILE


def read_live(url):
    """Страница с живого сайта; None, если её нет (новая) или сайт не ответил.
    Сбой пишется в stderr: stdout режима changed — канал данных."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            return response.read().decode("utf-8")
    except (OSError, http.client.HTTPException, UnicodeDecodeError) as error:
        print(f"{url}: {error}", file=sys.stderr)
        return None


def is_changed(built_html, live_html):
    """Страница изменилась, если живой не получен или тексты различаются без `?v=` ассетов:
    правка одного CSS текст страниц не меняет, и сообщать о ней поисковику незачем."""
    if live_html is None:
        return True
    return ASSET_VERSION_PATTERN.sub("", built_html) != ASSET_VERSION_PATTERN.sub("", live_html)


def changed_urls(urls, read_built, read_live):
    """Адреса изменившихся страниц в порядке `urls`."""
    return [url for url in urls if is_changed(read_built(url), read_live(url))]


def changed_pages_json(site_dir, notify_all, fetch=None):
    """JSON-список адресов одной строкой или "", если сообщать нечего. С `notify_all` —
    все адреса sitemap, живой сайт не читается. `fetch(url)` — чтение живой страницы."""
    sitemap_xml = (site_dir / SITEMAP_FILE).read_text(encoding="utf-8")
    urls = sitemap_urls(sitemap_xml)
    if not notify_all:
        urls = changed_urls(
            urls,
            lambda url: built_page_path(site_dir, url).read_text(encoding="utf-8"),
            fetch or read_live)
    return json.dumps(urls) if urls else ""


def print_changed_pages(site_dir, notify_all, fetch=None):
    """Печатает в stdout изменившиеся адреса. Всегда возвращает 0: выкладку это не роняет."""
    try:
        output = changed_pages_json(site_dir, notify_all, fetch)
    except Exception as error:  # нет sitemap, битая карта, нет собранной страницы
        warn(f"изменённые страницы не определены: {error}", file=sys.stderr)
        return 0
    if output:
        print(output)
    return 0


def parse_urls(urls_json):
    """Список адресов из JSON; не список строк — ValueError."""
    urls = json.loads(urls_json)
    if not isinstance(urls, list) or not all(isinstance(url, str) for url in urls):
        raise ValueError(f"ожидался JSON-список адресов, получено {urls_json!r}")
    return urls


def report_submission(site, urls_json, send=None):
    """Отправка + строка итога в журнал. Всегда возвращает 0: выкладку это не роняет."""
    try:
        urls = parse_urls(urls_json)
        if not urls:
            print(NOTHING_TO_SEND)
            return 0
        status = submit(site, urls, send)
    except Exception as error:  # сеть, разбор списка, ключ: любая беда — только предупреждение
        warn(f"не отправлено: {error}")
        return 0
    if status in ACCEPTED_STATUSES:
        print(f"IndexNow: отправлено адресов {len(urls)}, ответ {status}")
    else:
        warn(f"сервис ответил {status}, адресов {len(urls)}")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="IndexNow: изменившиеся страницы и отправка адресов")
    commands = parser.add_subparsers(dest="command", required=True)
    changed = commands.add_parser(CHANGED_COMMAND, help="напечатать JSON изменившихся адресов")
    changed.add_argument("site_dir", help="папка собранного сайта")
    changed.add_argument("--all", action="store_true", dest="notify_all",
                         help="все адреса sitemap, живой сайт не читать")
    send = commands.add_parser(SEND_COMMAND, help="отправить сервису список адресов")
    send.add_argument("urls_json", help="JSON-список адресов")
    return parser


def main(arguments):
    options = build_parser().parse_args(arguments)
    if options.command == CHANGED_COMMAND:
        return print_changed_pages(Path(options.site_dir), options.notify_all)
    site = yaml.safe_load(SITE_FILE.read_text(encoding="utf-8"))
    return report_submission(site, options.urls_json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
