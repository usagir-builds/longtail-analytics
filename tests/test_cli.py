import contextlib
from decimal import Decimal
from http.client import RemoteDisconnected
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import run_study
from src import data_source, report
if __package__:
    from .test_study import NOW, sample
else:
    from test_study import NOW, sample


class CliTests(unittest.TestCase):
    def test_display_metric_truncates_below_threshold_values(self):
        self.assertEqual(report.display_metric(Decimal("999.999")), "$999.99")
        self.assertEqual(report.display_metric(Decimal("99.999")), "$99.99")

    def test_capture_and_offline_replay_agree_with_dashboard(self):
        raw = {"data": []}
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            directory = Path(tmp)
            snapshot = directory / "snapshot"
            website = directory / "index.html"
            offline = directory / "report.html"
            stdout = StringIO()
            with patch.object(run_study, "SNAPSHOT", snapshot), patch.dict("os.environ", {}, clear=True):
                with (patch.object(data_source.Client, "get", return_value=raw) as request,
                      patch.object(data_source, "project", side_effect=[sample()] + [
                          data_source.project(raw) for _ in range(1 + len(data_source.DEXES))
                      ]),
                      patch.object(data_source, "utc_now", return_value=NOW),
                      contextlib.redirect_stdout(StringIO())):
                    self.assertEqual(run_study.main(["--snapshot", "--pages", "1", "--out", str(website)]), 0)
                self.assertEqual(request.call_args_list[0].args[0],
                                 data_source.GT_BASE + "/networks/solana/new_pools?page=1")
                manifest = data_source.load_snapshot(snapshot)
                self.assertEqual(manifest["requests"][0]["params"], {"page": 1})
                with (patch.object(data_source.Client, "get", side_effect=AssertionError("network in offline mode")),
                      contextlib.redirect_stdout(stdout)):
                    self.assertEqual(run_study.main(["--out", str(offline)]), 0)
            html = offline.read_text()
            self.assertEqual(html, website.read_text())
        for age in (7, 30):
            self.assertIn(f"Overall | ~{age}d | 50.0% | 1/2 measured passed | 1 missing | 3 in cohort",
                          stdout.getvalue())
        self.assertEqual(html.count('<p class="big">50.0%</p>'), 2)
        self.assertEqual(html.count("1/2 measured passed · 1 missing · 3 in cohort"), 2)
        self.assertIn("https://www.geckoterminal.com/solana/pools/" + "A" * 32, html)
        self.assertIn("Data by <a", html)
        self.assertIn(NOW.isoformat(), html)

    def test_failed_capture_preserves_existing_snapshot(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            snapshot = Path(tmp)
            path = snapshot / "manifest.json"
            path.write_text("previous capture")
            output = snapshot / "report.html"
            with (patch.object(run_study, "SNAPSHOT", snapshot),
                  patch.object(data_source.Client, "get", side_effect=URLError("offline")),
                  contextlib.redirect_stderr(StringIO())):
                self.assertEqual(run_study.main(["--snapshot", "--out", str(output)]), 1)
            self.assertEqual(path.read_text(), "previous capture")
            self.assertFalse(output.exists())

    def test_unavailable_dashboard_has_no_result_cards(self):
        html = report.unavailable()
        self.assertIn("Snapshot unavailable", html)
        self.assertNotIn('<p class="big">', html)


class HttpTests(unittest.TestCase):
    def test_pro_header_retry_after_and_request_pacing(self):
        with patch.dict("os.environ", {"COINGECKO_API_KEY": "mock-value"}):
            client = data_source.Client()
        url = client.base + data_source.NETWORK + "/pools?page=1"
        response = StringIO('{"data": []}')
        throttled = HTTPError(url, 429, "Too Many Requests", {"Retry-After": "12"}, StringIO())
        with (patch.object(client.opener, "open", side_effect=[throttled, response]) as open_request,
              patch.object(data_source.time, "monotonic", return_value=100),
              patch.object(data_source.time, "sleep") as sleep):
            self.assertEqual(client.get(url), {"data": []})
        self.assertEqual(sleep.call_args_list[1].args, (12,))
        request = open_request.call_args.args[0]
        self.assertTrue(request.full_url.startswith(data_source.CG_BASE))
        self.assertEqual(request.get_header("X-cg-pro-api-key"), "mock-value")

    def test_transient_disconnect_retries_with_backoff(self):
        with patch.dict("os.environ", {}, clear=True):
            client = data_source.Client()
        url = client.base + data_source.NETWORK + "/pools?page=1"
        response = StringIO('{"data": []}')
        with (patch.object(client.opener, "open",
                           side_effect=[RemoteDisconnected("connection closed"), response]) as open_request,
              patch.object(data_source.time, "monotonic", return_value=100),
              patch.object(data_source.time, "sleep") as sleep):
            self.assertEqual(client.get(url), {"data": []})
        self.assertEqual(open_request.call_count, 2)
        self.assertEqual([call.args for call in sleep.call_args_list], [(0,), (5,)])
