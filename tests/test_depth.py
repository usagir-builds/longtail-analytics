from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run_study
from src import cohorts, data_source, report
from tests.test_study import NOW, pool


def manifest():
    requests = []
    # The later endpoint also sees B, with a different reserve on its first page.
    for endpoint, page, pools in [
        ("pools", 1, [pool("A", 7)]),
        ("pools", 4, [pool("B", 7, reserve="0"), pool("C", 7), pool("D", None)]),
        ("dexes/raydium/pools", 1, [pool("B", 7)]),
    ]:
        requests.append({"params": {"page": page}, "url": f"/{endpoint}?page={page}",
                         "status": 200, "captured_at_utc": NOW.isoformat(),
                         "response": data_source.project({"data": pools})})
    return {"source": "fixture", "started_at_utc": NOW.isoformat(),
            "fetched_at_utc": NOW.isoformat(), "pages_per_endpoint": 4, "requests": requests}


class DepthTests(unittest.TestCase):
    def test_filter_before_deduplication(self):
        data = manifest()
        for limit, expected in [(3, cohorts.Counts(2, 0, 0)), (None, cohorts.Counts(2, 1, 0))]:
            members, _, _ = cohorts.study(data, max_page=limit)
            self.assertEqual(cohorts.counts(members[7]), expected)

    def test_request_page(self):
        url = "/pools?sort=volume&page=4"
        self.assertEqual(cohorts.request_page({"params": {"page": 2}, "url": url}), 2)
        self.assertEqual(cohorts.request_page({"url": url}), 4)
        self.assertEqual(cohorts.request_page({"url": "/pools"}), 1)

    def test_comparison_uses_recorded_depth(self):
        data = manifest()
        data["pages_per_endpoint"] = 10
        samples = cohorts.depth_comparison(data)
        self.assertEqual(list(samples), [3, 4])
        self.assertEqual([(len(m[7]), unique, undated) for m, unique, undated in samples.values()],
                         [(2, 2, 0), (3, 4, 1)])

    def test_report_section(self):
        data = manifest()
        for depth in (1, 3, 4):
            data["requests"][1]["params"]["page"] = depth
            html = report.render(data, *cohorts.study(data))
            self.assertEqual("Sampling depth" in html, depth > 3)
        self.assertIn("moved from 100.0% to 66.7% (2 → 3 measured)", html)

    def test_cli_replay(self):
        stdout = StringIO()
        with (TemporaryDirectory(dir=Path.cwd()) as tmp,
              patch.object(data_source, "load_snapshot", return_value=manifest()),
              patch.object(data_source, "capture", side_effect=AssertionError("offline")),
              redirect_stdout(stdout)):
            self.assertEqual(run_study.main(["--depth-compare", "--out", str(Path(tmp) / "out.html")]), 0)
        block = stdout.getvalue().split("Sampling depth\n")[1]
        self.assertIn("3 pages per endpoint | 2 unique pools\nOverall | ~7d | 100.0% | 2/2", block)
        self.assertIn("4 pages per endpoint | 4 unique pools\nOverall | ~7d | 66.7% | 2/3", block)
