"""Regression tests for the deployment version/cache guards."""
import ftplib
from email.message import Message
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import check_handbal_live_assets as guard
import publish_handbal_live as publish


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.put("index.html", '<script src="shared.js?v=2"></script>')
        self.put("ranking/standings.html",
                 '<script src="../shared.js?v=2"></script><link rel="stylesheet" href="rank.css?v=1">')
        self.put("shared.js", "new js")
        self.put("ranking/rank.css", "same css")
        self.remote = {
            "index.html": b'<script src="shared.js?v=1"></script>',
            "ranking/standings.html": b'<script src="../shared.js?v=1"></script><link rel="stylesheet" href="rank.css?v=1">',
            "shared.js": b"old js",
            "ranking/rank.css": b"same css",
        }
        self.client = Mock()

        def retrieve(command, callback):
            path = command.removeprefix("RETR ")
            if path not in self.remote:
                raise ftplib.error_perm("550 No such file")
            callback(self.remote[path])

        self.client.retrbinary.side_effect = retrieve

    def put(self, path, data):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(data, encoding="utf-8")

    def check(self, *files):
        guard.validate_versions(self.client, [str(self.root / f) for f in files],
                                guard.local_pages(self.root), self.root)

    def test_shared_php_helpers_publish_before_dependents(self):
        names = ["view.php", "score.html", "club-ticker-data.php", "ranking/api.php", "ranking/clubee.php",
                 "competition-data.php", "competition-menu.php", "clubee.php", "server-cache.php", "ticker.js"]
        ordered = [p.removeprefix(publish.PREFIX) for p in publish.publication_order([publish.PREFIX + n for n in names])]
        self.assertEqual(ordered[:6], ["server-cache.php", "clubee.php", "competition-menu.php", "competition-data.php",
                                      "club-ticker-data.php", "ranking/clubee.php"])
        self.assertEqual(ordered[-1], "score.html")

    def test_all_shared_refs_must_change(self):
        self.check("index.html", "ranking/standings.html", "shared.js")
        self.put("ranking/standings.html", '<script src="../shared.js?v=1"></script>')
        with self.assertRaisesRegex(ValueError, "versie v=1 is al in gebruik"):
            self.check("index.html", "ranking/standings.html", "shared.js")

    def test_changed_css_same_version_rejected(self):
        self.remote["shared.js"] = b"new js"
        self.put("ranking/rank.css", "new css")
        with self.assertRaisesRegex(ValueError, "rank.css is gewijzigd"):
            self.check("ranking/standings.html", "ranking/rank.css")

    def test_manual_requires_all_referencing_html(self):
        with self.assertRaisesRegex(ValueError, "ranking/standings.html.*aangepaste HTML"):
            self.check("index.html", "shared.js")

    def test_manual_rejects_html_without_changed_asset(self):
        with self.assertRaisesRegex(ValueError, "shared.js.*gewijzigde assetbestand"):
            self.check("index.html")

    def test_retry_unchanged_asset_does_not_require_version_bump(self):
        self.remote["shared.js"] = b"new js"
        self.check("shared.js")

    def test_missing_duplicate_version_and_missing_file(self):
        for url in ["shared.js", "shared.js?v=", "shared.js?v=1&v=2"]:
            with self.subTest(url=url):
                self.put("index.html", f'<script src="{url}"></script>')
                with self.assertRaisesRegex(ValueError, "versieparameter"):
                    guard.local_pages(self.root)
        self.put("index.html", '<script src="missing.js?v=2"></script>')
        with self.assertRaisesRegex(ValueError, "asset ontbreekt"):
            guard.local_pages(self.root)

    def test_local_ref_resolution(self):
        refs = guard.assets("ranking/standings.html", b"""
            <SCRIPT SRC="../shared.js?v=2&amp;x=3"></SCRIPT>
            <link rel="stylesheet" href="rank.css?v=1"/>
            <script src="https://othersite.example/lib.js"></script>
        """)
        self.assertEqual([(r.path, r.url, r.version) for r in refs],
                         [("shared.js", "shared.js?v=2&x=3", "2"),
                          ("ranking/rank.css", "ranking/rank.css?v=1", "1")])

    def test_live_targets_cover_pages_alias_shared_and_css(self):
        targets = guard.public_targets(guard.local_pages(self.root), self.root,
                                      paths=[str(self.root / "shared.js")])
        self.assertEqual(set(targets), {"", "index.html", "ranking/standings.html",
                                       "shared.js?v=2", "ranking/rank.css?v=1", "shared.js"})
        self.assertEqual(targets["shared.js?v=2"], b"new js")

    def test_cache_header_required(self):
        for safe in ["no-cache", "no-store", "max-age=0, must-revalidate"]:
            self.assertTrue(guard.cache_is_safe(safe))
        for unsafe in ["", "public, max-age=3600", "max-age=0", "no-cache, immutable"]:
            self.assertFalse(guard.cache_is_safe(unsafe))

    def test_live_exact_content_and_headers_no_bypass(self):
        url = guard.BASES[0] + "shared.js?v=2"

        def response(body, cache, final=url):
            result = Mock()
            result.__enter__ = Mock(return_value=result)
            result.__exit__ = Mock(return_value=False)
            result.status = 200
            result.geturl.return_value = final
            result.read.side_effect = BytesIO(body).read
            result.headers = Message()
            if cache:
                result.headers["Cache-Control"] = cache
            return result

        for body, cache, final, error in [
            (b"new js", "no-cache", url, None),
            (b"old js", "no-cache", url, "wijkt af"),
            (b"new js", "", url, "Cache-Control"),
            (b"new js", "public, max-age=3600", url, "Cache-Control"),
            (b"new js", "no-cache", url.replace("?v=2", ""), "omleiding"),
        ]:
            with self.subTest(error=error, cache=cache), patch.object(
                    guard.urllib.request, "urlopen", return_value=response(body, cache, final)) as fetch:
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        guard.verify_url(url, b"new js")
                else:
                    self.assertEqual(guard.verify_url(url, b"new js"), cache)
                    request = fetch.call_args.args[0]
                    self.assertEqual(request.full_url, url)
                    self.assertIsNone(request.get_header("Cache-control"))

    def test_live_retries_and_checks_both_domains(self):
        pages = guard.local_pages(self.root)
        calls = []
        def check(url, body, require_cache):
            calls.append(url)
            if url == guard.BASES[1] + "shared.js?v=2":
                raise ValueError("verouderd")
            return "no-cache"
        with patch.object(guard, "verify_url", side_effect=check), patch.object(guard.time, "sleep"):
            with self.assertRaisesRegex(ValueError, "verouderd"):
                guard.verify_live(pages, self.root)
        self.assertIn(guard.BASES[0] + "shared.js?v=2", calls)
        self.assertEqual(calls.count(guard.BASES[1] + "shared.js?v=2"), 3)


class WorkflowTests(unittest.TestCase):
    def run_main(self, paths, preflight_error=None):
        sequence = []
        client = Mock()
        context = Mock()
        context.__enter__ = Mock(return_value=client)
        context.__exit__ = Mock(return_value=False)

        def preflight(*args):
            sequence.append("version")
            if preflight_error:
                raise ValueError(preflight_error)

        def upload(*args):
            sequence.append("upload")
            self.assertEqual(args[1], sorted(paths, key=lambda p: (p.endswith(".html"), p)))

        def verify(*args, **kwargs):
            sequence.append("live")
            return 34

        with tempfile.TemporaryDirectory() as temp:
            event = Path(temp) / "event.json"
            event.write_text("{}")
            with patch.dict(publish.os.environ, {
                    "GITHUB_EVENT_PATH": str(event), "GITHUB_EVENT_NAME": "workflow_dispatch",
                    "GITHUB_STEP_SUMMARY": ""}), patch.object(publish, "git", return_value="main"), \
                    patch.object(publish, "files_to_publish", return_value=paths), \
                    patch.object(publish, "validate"), patch.object(publish, "connect", return_value=context), \
                    patch.object(publish.assets, "local_pages", return_value={}), \
                    patch.object(publish.assets, "validate_versions", side_effect=preflight), \
                    patch.object(publish, "upload", side_effect=upload), \
                    patch.object(publish.assets, "verify_live", side_effect=verify):
                if preflight_error:
                    with self.assertRaisesRegex(ValueError, preflight_error):
                        publish.main()
                else:
                    publish.main()
        return sequence

    def test_workflow_preflight_upload_live_order(self):
        self.assertEqual(self.run_main(["index.html", "index.js"]), ["version", "upload", "live"])

    def test_workflow_rejects_bad_version_before_upload(self):
        self.assertEqual(self.run_main(["index.js"], "oude versie"), ["version"])

    def test_workflow_checks_live_even_without_changed_files(self):
        self.assertEqual(self.run_main([]), ["live"])


if __name__ == "__main__":
    unittest.main()
