from datetime import datetime, timedelta, timezone
import unittest

from src import cohorts, data_source

NOW = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)


def pool(letter, age, dex="raydium", reserve="1000", volume="100"):
    return {
        "attributes": {
            "address": letter * 32,
            "name": "Free text from the API",
            "pool_created_at": (NOW - timedelta(days=age)).isoformat() if age is not None else None,
            "reserve_in_usd": reserve,
            "volume_usd": {"h24": volume},
        },
        "relationships": {"dex": {"data": {"id": dex}}},
    }


def sample():
    return data_source.project({"data": [
        pool("A", 6, "raydium-clmm"),
        pool("B", 7, reserve="999.999"),
        pool("C", 7, "orca", volume=None),
        pool("D", 8),
        pool("E", 29, "meteora-dlmm-pro"),
        pool("F", 30, "pump-fun", volume="0"),
        pool("G", 31),
        pool("H", None),
        pool("A", 7, reserve="0"),
        pool("J", 30, "orca", reserve="-1"),
    ]})


class CohortTests(unittest.TestCase):
    def test_windows_denominators_dex_rollup_and_deduplication(self):
        records = sample()
        request = {"status": 200, "response": records, "captured_at_utc": NOW.isoformat()}
        members, unique, undated = cohorts.study({"requests": [request, request, {"status": 404}]})
        self.assertEqual((unique, undated), (9, 1))
        self.assertEqual([member.address[0] for member in members[7]], ["A", "B", "C"])
        self.assertEqual([member.address[0] for member in members[30]], ["E", "F", "J"])
        rows = dict(cohorts.table_rows(members))
        for age in (7, 30):
            self.assertEqual(rows["Overall"][age], cohorts.Counts(1, 1, 1))
            self.assertEqual(rows["Overall"][age].share, "50.0%")
        self.assertEqual(rows["Raydium"][7].share, "50.0%")
        self.assertEqual(rows["Orca"][7].share, "N/A")
        self.assertEqual(rows["Pump.fun"][30].share, "0.0%")
        self.assertEqual(rows["Meteora"][30].share, "100.0%")
        for age in cohorts.AGES:
            self.assertEqual(rows["PumpSwap"][age], cohorts.Counts(0, 0, 0))
            self.assertEqual(rows["PumpSwap"][age].share, "N/A")
        self.assertNotIn("Other DEX", rows)
        self.assertNotIn("Unknown DEX", rows)

    def test_per_response_clock_controls_membership(self):
        payload = data_source.project({"data": [pool("A", 8)]})
        request = {"status": 200, "response": payload,
                   "captured_at_utc": (NOW - timedelta(seconds=1)).isoformat()}
        members, _, _ = cohorts.study({"requests": [request]})
        self.assertEqual(len(members[7]), 1)

    def test_projection_discards_free_text_and_preserves_decimal_precision(self):
        row = pool("A", 7, "Untrusted label", reserve="999.99999999999999999999")
        result = data_source.project({"data": [row]})["pools"][0]
        self.assertNotIn("Free text", str(result))
        self.assertNotIn("Untrusted label", str(result))
        self.assertIsNone(result["dex_id"])
        self.assertTrue(result["dex_present"])
        self.assertLess(cohorts.metric(result["reserve_in_usd"]), cohorts.MIN_RESERVE)
