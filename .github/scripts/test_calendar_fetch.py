"""Network failure handling and the calendar collection pipeline, without mail."""
import datetime as dt
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch
import urllib.error

spec = importlib.util.spec_from_file_location(
    "calendar_fetch", Path(__file__).with_name("check_match_calendar.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class FetchTests(unittest.TestCase):
    def test_permanent_http_error_is_not_retried(self):
        error = urllib.error.HTTPError("https://example.test", 404, "Missing", {}, None)
        with patch.object(check.urllib.request, "urlopen", side_effect=error) as request, \
                patch.object(check.time, "sleep") as sleep:
            with self.assertRaises(urllib.error.HTTPError):
                check.fetch("https://example.test")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    def test_transient_http_error_recovers_and_keeps_api_headers(self):
        for code in (408, 429, 500, 502, 503, 504):
            error = urllib.error.HTTPError("https://example.test", code, "Temporary", {}, None)
            with self.subTest(code=code), \
                    patch.object(check.urllib.request, "urlopen", side_effect=[error, io.BytesIO(b'{}')]) as request, \
                    patch.object(check.time, "sleep") as sleep:
                self.assertEqual(check.fetch("https://example.test", api=True), "{}")
                self.assertEqual(request.call_count, 2)
                sleep.assert_called_once_with(1)
                headers = dict(request.call_args.args[0].header_items())
                self.assertEqual(headers["X-website"], "handballbelgium")

    def test_network_failure_stops_after_three_attempts(self):
        for error in (TimeoutError("late"), urllib.error.URLError("offline")):
            with self.subTest(error=error), \
                    patch.object(check.urllib.request, "urlopen", side_effect=error) as request, \
                    patch.object(check.time, "sleep") as sleep:
                with self.assertRaises(type(error)):
                    check.fetch("https://example.test")
                self.assertEqual(request.call_count, 3)
                self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2])

    def test_interrupted_response_read_is_retried(self):
        interrupted = MagicMock()
        interrupted.__enter__.return_value.read.side_effect = check.http.client.IncompleteRead(b'partial', 100)
        with patch.object(check.urllib.request, "urlopen", side_effect=[interrupted, io.BytesIO(b'complete')]) as request, \
                patch.object(check.time, "sleep") as sleep:
            self.assertEqual(check.fetch("https://example.test"), "complete")
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_oversized_response_is_never_used_or_retried(self):
        with patch.object(check, "MAX_RESPONSE_BYTES", 8), \
                patch.object(check.urllib.request, "urlopen", return_value=io.BytesIO(b'x' * 9)) as request, \
                patch.object(check.time, "sleep") as sleep:
            with self.assertRaisesRegex(ValueError, "te groot"):
                check.fetch("https://example.test")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    def test_invalid_encoding_is_not_retried(self):
        with patch.object(check.urllib.request, "urlopen", return_value=io.BytesIO(b'\xff')) as request, \
                patch.object(check.time, "sleep") as sleep:
            with self.assertRaises(UnicodeDecodeError):
                check.fetch("https://example.test")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()


FAKE_EXPORT = "https://static.twizzit.com/v2/activity/export/ical?c=FAKE-CALENDAR-CREDENTIAL&o=fake-org&f=fake"
FAKE_TOKEN = "FAKE-CALENDAR-CREDENTIAL"


class ExportConfigurationTests(unittest.TestCase):
    def test_export_link_is_read_from_environment(self):
        for suffix in ("?c=fake", "?c=changed&f=other"):
            url = "https://static.twizzit.com/v2/activity/export/ical" + suffix
            with self.subTest(suffix=suffix), patch.dict(os.environ, {"TWIZZIT_CALENDAR_URL": url}, clear=True):
                self.assertEqual(check.twizzit_export_url(), url)

    def test_missing_or_invalid_secret_stops_before_network_or_email(self):
        invalid = ("", " ", "http://static.twizzit.com/v2/activity/export/ical?c=" + FAKE_TOKEN,
                   "https://static.twizzit.com.example.test/v2/activity/export/ical?c=" + FAKE_TOKEN,
                   "https://static.twizzit.com@evil.example/v2/activity/export/ical?c=" + FAKE_TOKEN,
                   "https://static.twizzit.com/other?c=" + FAKE_TOKEN,
                   "https://static.twizzit.com/v2/activity/export/ical",
                   FAKE_EXPORT + "#fragment", FAKE_EXPORT + "\nextra")
        for value in (None, *invalid):
            environ = {} if value is None else {"TWIZZIT_CALENDAR_URL": value}
            with self.subTest(is_missing=value is None), tempfile.TemporaryDirectory() as output, \
                    patch.dict(os.environ, environ, clear=True), \
                    patch.object(check, "arguments", return_value=check.arguments(["--send-email", "--output", output])), \
                    patch.object(check, "fetch") as fetch, patch.object(check, "send_report") as mail, \
                    patch("sys.stderr", new_callable=io.StringIO) as errors:
                self.assertEqual(check.main(), 2)
                self.assertIn("TWIZZIT_CALENDAR_URL", errors.getvalue())
                self.assertNotIn(FAKE_TOKEN, errors.getvalue())
                self.assertEqual(list(Path(output).iterdir()), [])
                fetch.assert_not_called()
                mail.assert_not_called()

    def test_twizzit_errors_are_useful_without_revealing_url(self):
        for error, expected in (
                (urllib.error.HTTPError(FAKE_EXPORT, 403, FAKE_EXPORT, {}, None), "HTTP 403"),
                (urllib.error.URLError(FAKE_EXPORT), "netwerkfout"),
                (ValueError(FAKE_EXPORT), "bronantwoord"),
                (RuntimeError(FAKE_EXPORT), "mislukt")):
            result = check.twizzit_error_message(error)
            self.assertIn(expected, result)
            self.assertNotIn(FAKE_TOKEN, result)


class CollectionTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"TWIZZIT_CALENDAR_URL": FAKE_EXPORT})
        env.start()
        self.addCleanup(env.stop)

    def fixture(self):
        return dict(id="123", title="Schoten - Apolloon", date="1999-01-01",
                    time="12:45", team="D1", opponent="schoten", home=False, location="Zaal")

    def test_details_start_before_last_competition_and_duplicates_are_requested_once(self):
        started = threading.Event()
        original = self.fixture()
        upcoming = dict(original, date=dt.datetime.now(check.TZ).date().isoformat())

        def fetch(url):
            if url == "slow" and not started.wait(3):
                raise TimeoutError("Detail requests did not overlap competition downloads")
            return url

        def hydrate(game):
            started.set()
            return upcoming

        with tempfile.TemporaryDirectory() as output, \
                patch.object(check, "arguments", return_value=check.arguments(["--output", output])), \
                patch.object(check, "fetch", side_effect=fetch), \
                patch.object(check, "competitions", return_value={"fast": "A", "slow": "B"}), \
                patch.object(check, "fixtures", return_value=[original]), \
                patch.object(check, "hydrate", side_effect=hydrate) as details, \
                patch.object(check, "parse_ical", return_value=[dict(upcoming, id="twizzit")]), \
                patch.object(check, "send_report") as mail:
            self.assertEqual(check.main(), 0)
            report = Path(output, "rapport.txt").read_text(encoding="utf-8")
            self.assertIn("Clubee: 1 wedstrijden", report)
            self.assertIn("Geen verschillen gevonden", report)
            self.assertNotIn(FAKE_TOKEN, report)
            self.assertNotIn(FAKE_TOKEN, Path(output, "rapport.html").read_text(encoding="utf-8"))
            self.assertIn("Versie wedstrijdcontrole: " + check.VERSION, report)
            self.assertIn("Versie wedstrijdcontrole: " + check.VERSION,
                          Path(output, "rapport.html").read_text(encoding="utf-8"))
            self.assertIn('class="calendar-report"', Path(output, "rapport.html").read_text(encoding="utf-8"))
        details.assert_called_once_with(original)
        mail.assert_not_called()

    def test_incomplete_email_report_contains_version(self):
        with tempfile.TemporaryDirectory() as output, \
                patch.object(check, "arguments", return_value=check.arguments(["--send-email", "--output", output])), \
                patch.object(check, "fetch", side_effect=ConnectionError("offline")), \
                patch.object(check, "send_report") as mail:
            self.assertEqual(check.main(), 1)
            report = Path(output, "rapport.txt").read_text(encoding="utf-8")
            self.assertIn("ONVOLLEDIGE CONTROLE", report)
            self.assertIn("Versie wedstrijdcontrole: " + check.VERSION, report)
            self.assertIn("Versie wedstrijdcontrole: " + check.VERSION,
                          Path(output, "rapport.html").read_text(encoding="utf-8"))
            mail.assert_called_once()
            text, recipient, markup = mail.call_args.args
            self.assertEqual((text, recipient), (report, check.arguments([]).recipient))
            self.assertIn("ONVOLLEDIGE CONTROLE", markup)

    def test_twizzit_secret_is_not_leaked_in_failed_report_or_mail(self):
        def fetch(url):
            if url == FAKE_EXPORT:
                raise urllib.error.HTTPError(url, 403, "Failed " + FAKE_TOKEN, {}, None)
            raise ConnectionError("Clubee offline")

        with tempfile.TemporaryDirectory() as output, \
                patch.object(check, "arguments", return_value=check.arguments(["--send-email", "--output", output])), \
                patch.object(check, "fetch", side_effect=fetch) as source, \
                patch.object(check, "send_report") as mail, \
                patch("sys.stdout", new_callable=io.StringIO) as logs:
            self.assertEqual(check.main(), 1)
            source.assert_any_call(FAKE_EXPORT)
            for name in ("rapport.txt", "rapport.html"):
                report = Path(output, name).read_text(encoding="utf-8")
                self.assertIn("HTTP 403", report)
                self.assertNotIn(FAKE_TOKEN, report)
            mail.assert_called_once()
            self.assertNotIn(FAKE_TOKEN, str(mail.call_args))
            self.assertNotIn(FAKE_TOKEN, logs.getvalue())

    def test_source_failures_still_produce_an_incomplete_report_without_mail(self):
        with tempfile.TemporaryDirectory() as output, \
                patch.object(check, "arguments", return_value=check.arguments(["--output", output])), \
                patch.object(check, "fetch", side_effect=ConnectionError("offline")), \
                patch.object(check, "send_report") as mail:
            self.assertEqual(check.main(), 1)
            report = Path(output, "rapport.txt").read_text(encoding="utf-8")
            self.assertIn("ONVOLLEDIGE CONTROLE", report)
            self.assertNotIn("Geen verschillen gevonden", report)
            self.assertTrue(Path(output, "rapport.html").exists())
        mail.assert_not_called()


if __name__ == "__main__":
    unittest.main()
