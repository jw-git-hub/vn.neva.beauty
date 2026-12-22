import http.client
import json
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

import yaml

import build
import indexnow
import sitewide

NETWORK_FORBIDDEN = "тест IndexNow пытался выйти в сеть"
KEY = "0123456789abcdef0123456789abcdef"
SITE = {"base_url": "https://example.test",
        "indexnow": {"key": KEY, "endpoint": "https://indexnow.example/indexnow"}}
SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://example.test/</loc><lastmod>2026-10-26</lastmod></url>
  <url><loc>https://example.test/en/</loc><lastmod>2026-10-26</lastmod></url>
</urlset>
"""
BASE_URL = "https://example.test"
PAGE_PATHS = ["/", "/zapis/", "/en/", "/en/booking/"]
STALE_SUFFIX = " (устарело)"
URLS_JSON = json.dumps(["https://example.test/", "https://example.test/en/"])


def refuse_network(*_args, **_kwargs):
    raise AssertionError(NETWORK_FORBIDDEN)


def setUpModule():
    """Любой настоящий запрос из тестов этого файла падает: подмена одного mock не откроет сеть.
    Паузы между повторами чтения подменены тоже: тесты не ждут настоящих секунд."""
    global _network_guard, _pause_guard
    _network_guard = mock.patch("indexnow.urllib.request.urlopen", side_effect=refuse_network)
    _network_guard.start()
    _pause_guard = mock.patch("time.sleep")
    _pause_guard.start()


def tearDownModule():
    _network_guard.stop()
    _pause_guard.stop()


class NetworkGuardTest(unittest.TestCase):
    def test_real_request_is_refused_in_tests(self):
        with self.assertRaisesRegex(AssertionError, NETWORK_FORBIDDEN):
            indexnow.post_json(SITE["indexnow"]["endpoint"], {})

    def test_real_page_read_is_refused_in_tests(self):
        """read_live не глотает чужие исключения: страж сети должен долетать до теста."""
        with self.assertRaisesRegex(AssertionError, NETWORK_FORBIDDEN):
            indexnow.read_live("https://example.test/")


class KeyTest(unittest.TestCase):
    def test_key_file_is_named_after_key_and_contains_it(self):
        self.assertEqual(indexnow.key_file_name(SITE["indexnow"]), f"{KEY}.txt")
        self.assertEqual(indexnow.key_file_content(SITE["indexnow"]), KEY)

    def test_malformed_keys_are_rejected(self):
        for key in ("", "abc", KEY.upper(), KEY + "0", "g" * 32, None):
            with self.subTest(key=key), self.assertRaises(ValueError):
                indexnow.check_key({"key": key})

    def test_real_site_key_is_valid(self):
        site = build.load()[0]
        self.assertEqual(indexnow.check_key(site["indexnow"]), site["indexnow"]["key"])


class StaleKeyFilesTest(unittest.TestCase):
    def test_only_files_of_other_keys_are_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (f"{KEY}.txt", "f" * 32 + ".txt", "robots.txt", "llms.txt", "f" * 32 + ".html"):
                (root / name).write_text("x", encoding="utf-8")
            stale = [path.name for path in indexnow.stale_key_files(root, SITE["indexnow"])]
        self.assertEqual(stale, ["f" * 32 + ".txt"])


class KeyFileInBuildTest(unittest.TestCase):
    def write_sitewide_into(self, directory):
        site = build.load()[0]
        written = {}
        with mock.patch("build.OUT", directory), \
                mock.patch("build.write", side_effect=lambda path, text: written.update({path: text})), \
                mock.patch("build.sitewide.previous_lastmods", return_value={}), \
                mock.patch("build.sitewide.build_sitemap", return_value=""), \
                mock.patch("build.sitewide.build_llms_file", return_value=""), \
                mock.patch("build.sitewide.build_manifest", return_value=""), \
                mock.patch("build.localized_site", side_effect=lambda site, locale: site):
            build.write_sitewide(site, {}, {}, [mock.Mock(url_prefix="")], None, {}, [], "")
        return site["indexnow"]["key"], written

    def test_site_build_writes_key_file_with_the_key(self):
        with tempfile.TemporaryDirectory() as directory:
            key, written = self.write_sitewide_into(Path(directory))
            self.assertEqual(written[Path(directory) / f"{key}.txt"], key)

    def test_site_build_removes_key_files_of_old_keys_only_in_its_own_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old_key_file = root / ("f" * 32 + ".txt")
            robots = root / "robots.txt"
            for path in (old_key_file, robots):
                path.write_text("x", encoding="utf-8")
            self.write_sitewide_into(root)
            self.assertFalse(old_key_file.exists())
            self.assertTrue(robots.exists())


class SitemapUrlsTest(unittest.TestCase):
    def test_urls_come_in_file_order(self):
        self.assertEqual(indexnow.sitemap_urls(SITEMAP),
                         ["https://example.test/", "https://example.test/en/"])

    def test_alternate_links_are_not_pages(self):
        xml = SITEMAP.replace("</url>", '<xhtml:link href="https://example.test/x/"/></url>', 1) \
                     .replace("<urlset ", '<urlset xmlns:xhtml="http://www.w3.org/1999/xhtml" ', 1)
        self.assertEqual(len(indexnow.sitemap_urls(xml)), 2)


class PayloadTest(unittest.TestCase):
    def test_payload_names_host_key_and_location_of_key_file(self):
        payload = indexnow.build_payload(SITE, ["https://example.test/"])
        self.assertEqual(payload, {"host": "example.test", "key": KEY,
                                   "keyLocation": f"https://example.test/{KEY}.txt",
                                   "urlList": ["https://example.test/"]})

    def test_payload_is_json_serialisable(self):
        json.dumps(indexnow.build_payload(SITE, indexnow.sitemap_urls(SITEMAP)))


class SubmitTest(unittest.TestCase):
    def test_submit_sends_one_request_to_endpoint_from_data(self):
        send = mock.Mock(return_value=200)
        status = indexnow.submit(SITE, indexnow.sitemap_urls(SITEMAP), send)
        self.assertEqual(status, 200)
        send.assert_called_once()
        endpoint, payload = send.call_args.args
        self.assertEqual(endpoint, "https://indexnow.example/indexnow")
        self.assertEqual(payload["urlList"], ["https://example.test/", "https://example.test/en/"])


class BuiltPagePathTest(unittest.TestCase):
    """Адрес страницы → её файл в собранной папке: по нему сравнение берёт «новую» версию."""

    def test_url_maps_to_index_file_of_its_folder(self):
        site_dir = Path("site")
        expected = {
            "https://example.test/": site_dir / "index.html",
            "https://example.test/zapis/": site_dir / "zapis" / "index.html",
            "https://example.test/en/": site_dir / "en" / "index.html",
            "https://example.test/en/booking/": site_dir / "en" / "booking" / "index.html",
        }
        for url, path in expected.items():
            with self.subTest(url=url):
                self.assertEqual(indexnow.built_page_path(site_dir, url), path)

    def test_bare_path_maps_the_same_way(self):
        self.assertEqual(indexnow.built_page_path(Path("site"), "/zapis/"),
                         Path("site") / "zapis" / "index.html")


class ReadLiveTest(unittest.TestCase):
    URL = "https://example.test/zapis/"
    BODY = "<p>Стрижка</p>"

    def opened_response(self, body):
        """Ответ, годный и для `with urlopen(...)`, и для вызова без `with`."""
        opened = mock.MagicMock()
        opened.__enter__.return_value = opened
        opened.read.return_value = body
        return opened

    def read(self, **patch_arguments):
        stdout, stderr = StringIO(), StringIO()
        with mock.patch("indexnow.urllib.request.urlopen", **patch_arguments) as urlopen, \
                redirect_stdout(stdout), redirect_stderr(stderr):
            result = indexnow.read_live(self.URL)
        return result, urlopen, stdout.getvalue(), stderr.getvalue()

    def test_returns_page_text(self):
        opened = self.opened_response(self.BODY.encode("utf-8"))
        result, _urlopen, _stdout, _stderr = self.read(return_value=opened)
        self.assertEqual(result, self.BODY)

    def test_request_names_the_address_the_agent_and_the_timeout(self):
        opened = self.opened_response(self.BODY.encode("utf-8"))
        _result, urlopen, _stdout, _stderr = self.read(return_value=opened)
        urlopen.assert_called_once()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, self.URL)
        self.assertEqual(request.get_header("User-agent"), indexnow.USER_AGENT)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], indexnow.FETCH_TIMEOUT_SECONDS)

    def http_error(self, code):
        return urllib.error.HTTPError(self.URL, code, "ответ", hdrs=None, fp=None)

    def page_response(self):
        return self.opened_response(self.BODY.encode("utf-8"))

    def failures(self):
        return [
            urllib.error.URLError("нет сети"),
            self.http_error(503),
            TimeoutError("timed out"),
            ConnectionResetError("reset"),
            http.client.RemoteDisconnected("обрыв"),
            http.client.IncompleteRead(b""),
        ]

    def test_missing_page_is_reported_at_once(self):
        """404 и 410: на сайте страницы нет — повторять незачем."""
        for code in (404, 410):
            with self.subTest(code=code), self.assertRaises(indexnow.PageMissing):
                with mock.patch("indexnow.urllib.request.urlopen",
                                side_effect=[self.http_error(code)]):
                    indexnow.read_live(self.URL)

    def test_failure_is_retried_and_the_page_is_read(self):
        for error in self.failures():
            with self.subTest(error=repr(error)):
                with mock.patch("time.sleep") as pause:
                    result, urlopen, _stdout, _stderr = self.read(
                        side_effect=[error, self.page_response()])
                self.assertEqual(result, self.BODY)
                self.assertEqual(urlopen.call_count, 2)
                pause.assert_called_once_with(indexnow.RETRY_PAUSE_SECONDS)

    def test_failure_on_every_attempt_is_unreachable(self):
        for error in self.failures():
            with self.subTest(error=repr(error)):
                with mock.patch("indexnow.urllib.request.urlopen", side_effect=error) as urlopen, \
                        mock.patch("time.sleep") as pause, \
                        self.assertRaises(indexnow.SiteUnreachable):
                    indexnow.read_live(self.URL)
                self.assertEqual(urlopen.call_count, indexnow.FETCH_ATTEMPTS)
                self.assertEqual(pause.call_count, indexnow.FETCH_ATTEMPTS - 1)

    def test_undecodable_body_is_unreachable(self):
        with mock.patch("indexnow.urllib.request.urlopen",
                        return_value=self.opened_response(b"\xff\xfe")), \
                self.assertRaises(indexnow.SiteUnreachable):
            indexnow.read_live(self.URL)

    def test_unreachable_reason_names_the_http_status(self):
        with mock.patch("indexnow.urllib.request.urlopen", side_effect=self.http_error(503)), \
                self.assertRaisesRegex(indexnow.SiteUnreachable, "503"):
            indexnow.read_live(self.URL)


def raising(error):
    def read(_url):
        raise error
    return read


class ChangedUrlsTest(unittest.TestCase):
    def check(self, built, live):
        return indexnow.changed_urls(["u"], lambda url: built, lambda url: live)

    def test_same_page_is_not_sent(self):
        self.assertEqual(self.check("<p>Стрижка</p>", "<p>Стрижка</p>"), [])

    def test_changed_text_is_sent(self):
        self.assertEqual(self.check("<p>Стрижка и укладка</p>", "<p>Стрижка</p>"), ["u"])

    def check_failed_read(self, urls, read_live):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            changed = indexnow.changed_urls(urls, lambda url: "<p>Стрижка</p>", read_live)
        return changed, stdout.getvalue(), stderr.getvalue()

    def test_page_missing_on_site_is_sent_without_a_warning(self):
        changed, stdout, stderr = self.check_failed_read(["u"], raising(indexnow.PageMissing()))
        self.assertEqual((changed, stdout, stderr), (["u"], "", ""))

    def test_site_not_answering_is_sent_with_a_warning_in_stderr(self):
        """Не ответил — лучше лишний адрес, чем пропущенный; причина — в сводку прогона."""
        changed, stdout, stderr = self.check_failed_read(
            ["u"], raising(indexnow.SiteUnreachable("HTTP 503")))
        self.assertEqual((changed, stdout), (["u"], ""))
        self.assertEqual(stderr, "::warning::IndexNow: u: HTTP 503\n")

    def test_one_failed_address_does_not_stop_the_rest(self):
        def read(url):
            if url == "a":
                raise indexnow.SiteUnreachable("обрыв")
            return "<p>Стрижка</p>"
        changed, _stdout, _stderr = self.check_failed_read(["a", "b"], read)
        self.assertEqual(changed, ["a"])

    def test_asset_version_alone_is_not_a_change(self):
        built = '<link href="/assets/css/bundle.min.css?v=1a2b3c4d">'
        live = '<link href="/assets/css/bundle.min.css?v=9f8e7d6c">'
        self.assertEqual(self.check(built, live), [])

    def test_text_change_next_to_another_asset_version_is_sent(self):
        built = '<link href="/a.css?v=1a2b3c4d"><p>Стрижка и укладка</p>'
        live = '<link href="/a.css?v=9f8e7d6c"><p>Стрижка</p>'
        self.assertEqual(self.check(built, live), ["u"])

    def test_order_of_urls_is_kept(self):
        built = {"a": "новое", "b": "то же", "c": "новое"}
        live = {"a": "старое", "b": "то же", "c": "старое"}
        changed = indexnow.changed_urls(["a", "b", "c"], built.get, live.get)
        self.assertEqual(changed, ["a", "c"])

    def test_built_and_live_pages_are_read_for_every_url(self):
        built_calls, live_calls = [], []
        indexnow.changed_urls(
            ["a", "b", "c"],
            lambda url: built_calls.append(url) or "то же",
            lambda url: live_calls.append(url) or "то же")
        self.assertEqual(built_calls, ["a", "b", "c"])
        self.assertEqual(live_calls, ["a", "b", "c"])


class AssetFingerprintFormatTest(unittest.TestCase):
    """Сравнение привязано к настоящему формату `?v=` из sitewide.asset_url, а не к выдуманному."""

    def test_real_asset_url_fingerprint_is_not_a_page_change(self):
        asset = "/assets/css/bundle.min.css"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets" / "css").mkdir(parents=True)
            (root / "assets" / "css" / "bundle.min.css").write_text("a{color:red}", encoding="utf-8")
            first = sitewide.asset_url(root, "", asset)
            (root / "assets" / "css" / "bundle.min.css").write_text("a{color:blue}", encoding="utf-8")
            second = sitewide.asset_url(root, "", asset)
        self.assertNotEqual(first, second)
        built, live = f'<link href="{first}">', f'<link href="{second}">'
        self.assertEqual(indexnow.changed_urls(["u"], lambda url: built, lambda url: live), [])


def write_site(directory, pages, listed=None):
    """Сайт во временной папке: sitemap.xml с адресами `listed` (по умолчанию все страницы)
    и index.html каждой страницы из словаря {путь: html}."""
    root = Path(directory)
    entries = "".join(f"<url><loc>{BASE_URL}{path}</loc></url>" for path in (listed or pages))
    (root / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>',
        encoding="utf-8")
    for path, html in pages.items():
        page_file = root / path.strip("/") / "index.html"
        page_file.parent.mkdir(parents=True, exist_ok=True)
        page_file.write_text(html, encoding="utf-8")


def built_pages():
    return {path: f"<p>Страница {path}</p>" for path in PAGE_PATHS}


def live_fetch(pages, changed=(), missing=()):
    """Живой сайт без сети: те же страницы, у `changed` другой текст, страниц `missing` нет."""
    live = {BASE_URL + path: html for path, html in pages.items()}
    for path in changed:
        live[BASE_URL + path] = pages[path] + STALE_SUFFIX
    for path in missing:
        del live[BASE_URL + path]

    def fetch(url):
        if url not in live:
            raise indexnow.PageMissing(url)
        return live[url]
    return fetch


class TemporarySiteTestCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.site_dir = Path(directory.name)
        self.pages = built_pages()
        write_site(self.site_dir, self.pages)

    def urls(self, *paths):
        return [BASE_URL + path for path in paths]


class ChangedPagesJsonTest(TemporarySiteTestCase):
    def test_only_changed_pages_of_both_languages_are_listed(self):
        fetch = live_fetch(self.pages, changed=["/zapis/", "/en/booking/"])
        output = indexnow.changed_pages_json(self.site_dir, False, fetch)
        self.assertEqual(json.loads(output), self.urls("/zapis/", "/en/booking/"))

    def test_output_is_a_single_line(self):
        """Строка уходит в $GITHUB_OUTPUT: перевод строки оборвал бы значение."""
        fetch = live_fetch(self.pages, changed=PAGE_PATHS)
        output = indexnow.changed_pages_json(self.site_dir, False, fetch)
        self.assertNotIn("\n", output)

    def test_nothing_changed_is_empty_string(self):
        output = indexnow.changed_pages_json(self.site_dir, False, live_fetch(self.pages))
        self.assertEqual(output, "")

    def test_notify_all_lists_every_page_in_sitemap_order_without_reading_live_site(self):
        fetch = mock.Mock()
        output = indexnow.changed_pages_json(self.site_dir, True, fetch)
        self.assertEqual(json.loads(output), self.urls(*PAGE_PATHS))
        fetch.assert_not_called()

    def test_page_missing_on_live_site_is_listed(self):
        fetch = live_fetch(self.pages, missing=["/en/booking/"])
        output = indexnow.changed_pages_json(self.site_dir, False, fetch)
        self.assertEqual(json.loads(output), self.urls("/en/booking/"))


class PrintChangedPagesTest(TemporarySiteTestCase):
    def run_print(self, site_dir, notify_all=False, fetch=None):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = indexnow.print_changed_pages(site_dir, notify_all, fetch)
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_warns_and_prints_nothing(self, site_dir):
        code, stdout, stderr = self.run_print(site_dir, fetch=live_fetch(self.pages))
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertIn("::warning::IndexNow:", stderr)

    def test_changed_pages_are_printed_as_json_list(self):
        fetch = live_fetch(self.pages, changed=["/zapis/", "/en/"])
        code, stdout, stderr = self.run_print(self.site_dir, fetch=fetch)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.strip()), self.urls("/zapis/", "/en/"))
        self.assertNotIn("::warning::", stderr)

    def test_nothing_changed_prints_nothing(self):
        code, stdout, _stderr = self.run_print(self.site_dir, fetch=live_fetch(self.pages))
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")

    def test_missing_sitemap_is_a_warning_in_stderr(self):
        with tempfile.TemporaryDirectory() as empty_directory:
            self.assert_warns_and_prints_nothing(Path(empty_directory))

    def test_broken_sitemap_is_a_warning_in_stderr(self):
        (self.site_dir / "sitemap.xml").write_text("не xml", encoding="utf-8")
        self.assert_warns_and_prints_nothing(self.site_dir)

    def test_sitemap_page_without_built_file_is_a_warning_in_stderr(self):
        (self.site_dir / "zapis" / "index.html").unlink()
        self.assert_warns_and_prints_nothing(self.site_dir)


class ReportSubmissionTest(unittest.TestCase):
    def report(self, send, urls_json=URLS_JSON):
        output = StringIO()
        with redirect_stdout(output):
            code = indexnow.report_submission(SITE, urls_json, send)
        return code, output.getvalue()

    def test_success_is_reported_without_warning(self):
        code, output = self.report(mock.Mock(return_value=202))
        self.assertEqual(code, 0)
        self.assertNotIn("::warning::", output)
        self.assertIn("адресов 2", output)

    def test_service_refusal_is_a_warning_and_does_not_fail(self):
        for status in (400, 403, 422, 429, 500):
            with self.subTest(status=status):
                code, output = self.report(mock.Mock(return_value=status))
                self.assertEqual(code, 0)
                self.assertIn(f"::warning::IndexNow: сервис ответил {status}", output)

    def test_network_error_is_a_warning_and_does_not_fail(self):
        code, output = self.report(mock.Mock(side_effect=OSError("нет сети")))
        self.assertEqual(code, 0)
        self.assertIn("::warning::IndexNow: не отправлено: нет сети", output)

    def test_broken_url_list_is_a_warning_and_does_not_fail(self):
        for urls_json in ("не json", '{"url": "https://example.test/"}', "[1, 2]",
                          '"https://example.test/"'):
            with self.subTest(urls_json=urls_json):
                send = mock.Mock()
                code, output = self.report(send, urls_json)
                self.assertEqual(code, 0)
                self.assertIn("::warning::", output)
                send.assert_not_called()

    def test_empty_url_list_sends_nothing_and_is_not_a_warning(self):
        send = mock.Mock()
        code, output = self.report(send, "[]")
        self.assertEqual(code, 0)
        send.assert_not_called()
        self.assertNotIn("::warning::", output)
        self.assertIn(indexnow.NOTHING_TO_SEND, output)


class MainTest(TemporarySiteTestCase):
    def run_main(self, arguments):
        stdout = StringIO()
        with redirect_stdout(stdout):
            code = indexnow.main(arguments)
        return code, stdout.getvalue()

    def test_send_posts_given_urls_to_endpoint_and_key_from_site_yml(self):
        site = build.load()[0]
        urls = self.urls("/zapis/", "/en/")
        with mock.patch("indexnow.post_json", return_value=200) as post:
            code, _stdout = self.run_main(["send", json.dumps(urls)])
        self.assertEqual(code, 0)
        post.assert_called_once()
        endpoint, payload = post.call_args.args
        self.assertEqual(endpoint, site["indexnow"]["endpoint"])
        self.assertEqual(payload["key"], site["indexnow"]["key"])
        self.assertEqual(payload["urlList"], urls)

    def test_changed_prints_json_of_changed_pages(self):
        fetch = live_fetch(self.pages, changed=["/zapis/"])
        with mock.patch("indexnow.read_live", side_effect=fetch):
            code, stdout = self.run_main(["changed", str(self.site_dir)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout), self.urls("/zapis/"))

    def test_changed_with_all_prints_every_page_and_skips_live_site(self):
        with mock.patch("indexnow.read_live") as read_live:
            code, stdout = self.run_main(["changed", str(self.site_dir), "--all"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout), self.urls(*PAGE_PATHS))
        read_live.assert_not_called()

    def test_missing_or_unknown_command_is_a_usage_error(self):
        for arguments in ([], ["publish"]):
            with self.subTest(arguments=arguments), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    indexnow.main(arguments)
                self.assertEqual(raised.exception.code, 2)


class LiveSiteFailureTest(TemporarySiteTestCase):
    """Режим changed целиком: подменена только сеть, живой сайт совпадает со сборкой."""

    def run_changed(self, first_failure=None):
        """Первый запрос каждого адреса падает с `first_failure`, следующие отдают страницу."""
        attempted = set()

        def open_url(request, timeout):
            url = request.full_url
            if first_failure and url not in attempted:
                attempted.add(url)
                raise first_failure
            response = mock.MagicMock()
            response.__enter__.return_value = response
            response.read.return_value = self.pages[url[len(BASE_URL):]].encode("utf-8")
            return response

        stdout, stderr = StringIO(), StringIO()
        with mock.patch("indexnow.urllib.request.urlopen", side_effect=open_url), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            code = indexnow.main(["changed", str(self.site_dir)])
        return code, stdout.getvalue()

    def test_brief_server_error_does_not_make_unchanged_pages_new(self):
        error = urllib.error.HTTPError(BASE_URL, 503, "Unavailable", hdrs=None, fp=None)
        self.assertEqual(self.run_changed(error), (0, ""))

    def test_brief_timeout_does_not_make_unchanged_pages_new(self):
        self.assertEqual(self.run_changed(TimeoutError("timed out")), (0, ""))

    def test_dropped_connection_neither_crashes_nor_marks_pages(self):
        self.assertEqual(self.run_changed(http.client.RemoteDisconnected("обрыв")), (0, ""))


class DeployWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = build.ROOT.parent / ".github" / "workflows" / "deploy.yml"
        cls.workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        cls.jobs = cls.workflow["jobs"]

    def build_steps(self):
        return self.jobs["build"]["steps"]

    def index_of_step(self, matches):
        for index, step in enumerate(self.build_steps()):
            if matches(step):
                return index
        self.fail("в задаче build нет нужного шага")

    def indexnow_step(self):
        return self.build_steps()[self.index_of_step(lambda step: step.get("id") == "indexnow")]

    def test_manual_run_has_boolean_flag_to_send_all_pages(self):
        triggers = self.workflow.get("on", self.workflow.get(True))
        inputs = (triggers.get("workflow_dispatch") or {}).get("inputs", {})
        self.assertIn("indexnow_all", inputs)
        self.assertEqual(inputs["indexnow_all"]["type"], "boolean")
        self.assertIs(inputs["indexnow_all"]["default"], False)

    def test_changed_pages_step_sits_between_generate_site_and_upload(self):
        generate = self.index_of_step(lambda step: step.get("name") == "Generate site")
        indexnow = self.index_of_step(lambda step: step.get("id") == "indexnow")
        upload = self.index_of_step(
            lambda step: step.get("uses", "").startswith("actions/upload-pages-artifact"))
        self.assertLess(generate, indexnow)
        self.assertLess(indexnow, upload)

    def test_changed_pages_step_cannot_fail_the_build_and_writes_urls_output(self):
        step = self.indexnow_step()
        self.assertIs(step["continue-on-error"], True)
        self.assertIn("python generator/indexnow.py changed vn.neva.beauty", step["run"])
        self.assertIn("inputs.indexnow_all && '--all'", step["run"])
        self.assertIn("urls=", step["run"])
        self.assertIn('"$GITHUB_OUTPUT"', step["run"])

    def test_build_exposes_changed_urls_as_job_output(self):
        self.assertEqual(self.jobs["build"]["outputs"]["indexnow_urls"],
                         "${{ steps.indexnow.outputs.urls }}")

    def test_notification_runs_after_build_and_deploy_only_when_urls_exist(self):
        job = self.jobs["indexnow"]
        self.assertEqual(set(job["needs"]), {"build", "deploy"})
        self.assertIs(job["continue-on-error"], True)
        self.assertEqual(job["if"], "needs.build.outputs.indexnow_urls != ''")

    def test_notification_job_needs_only_read_access_for_checkout(self):
        self.assertEqual(self.jobs["indexnow"]["permissions"], {"contents": "read"})

    def test_deploy_job_has_no_indexnow_steps(self):
        names = [step.get("name") or step.get("uses") for step in self.jobs["deploy"]["steps"]]
        self.assertEqual(names, ["Deploy to GitHub Pages"])

    def test_notification_sends_urls_from_build(self):
        steps = self.jobs["indexnow"]["steps"]
        self.assertEqual(steps[0]["uses"], "actions/checkout@v4")
        last = steps[-1]
        self.assertEqual(last["env"]["INDEXNOW_URLS"], "${{ needs.build.outputs.indexnow_urls }}")
        self.assertIn('python generator/indexnow.py send "$INDEXNOW_URLS"', last["run"])


if __name__ == "__main__":
    unittest.main()
