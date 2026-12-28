"""Offline tests for tools/weerbron/bouw.py (no eccodes, no network)."""
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "weerbron"))
import bouw  # noqa: E402

RUN = datetime(2026, 12, 28, tzinfo=timezone.utc)
DAG = date(2026, 12, 28)


def reeks(lijst):
    """A synthetic series: 1 mm rain per step, 5 °C, gusts 10 m/s, 5 mm snow water at density 100."""
    out = []
    for eind, run, step, uren in lijst:
        out.append({"end": eind.timestamp(), "hours": uren, "2t": 278.15, "mn2t": 276.15, "10fg": 10.0,
                    "tp": 0.001, "sot1": 274.15, "sot2": 275.15, "sd": 0.005, "rsn": 100.0})
    return out


class Slots(unittest.TestCase):
    def test_contiguous_and_history_uses_short_leads(self):
        lijst = bouw.slots(RUN, DAG - timedelta(days=7), date(2027, 1, 5))
        for (a, *_), (b, _, _, uren) in zip(lijst, lijst[1:]):
            self.assertEqual(b - a, timedelta(hours=uren))
        for eind, run, step, _ in lijst:
            self.assertEqual(run + timedelta(hours=step), eind)
            if eind <= RUN:
                self.assertTrue(run.hour in (0, 12) and 3 <= step <= 12)
            else:
                self.assertEqual(run, RUN)
        self.assertEqual({u for *_, u in lijst}, {3, 6})
        # The last step reaches local midnight of the last day, give or take the one hour of slack.
        self.assertGreaterEqual(lijst[-1][0], bouw.lokaal(date(2027, 1, 6)) - timedelta(hours=1))


class Dagwaarden(unittest.TestCase):
    def test_units_and_days(self):
        lijst = bouw.slots(RUN, DAG - timedelta(days=1), DAG)
        daily, hourly = bouw.dagwaarden(reeks(lijst), [DAG - timedelta(days=1), DAG], DAG - timedelta(days=1))
        self.assertEqual(daily["temperature_2m_mean"], [5.0, 5.0])
        self.assertEqual(daily["temperature_2m_min"], [3.0, 3.0])
        self.assertEqual(daily["wind_gusts_10m_max"], [36.0, 36.0])  # m/s to km/h
        self.assertEqual(daily["precipitation_sum"], [8.0, 8.0])  # eight 3 h steps of 1 mm
        self.assertEqual(hourly["soil_temperature_0_to_7cm"][0], 1.0)
        self.assertEqual(hourly["snow_depth"][0], 0.05)  # 5 mm water at 100 kg/m3
        self.assertEqual(hourly["time"][0], "2026-12-27T10:00")

    def test_gap_stays_a_gap(self):
        r = reeks(bouw.slots(RUN, DAG, DAG))
        r[3]["10fg"] = r[3]["2t"] = None
        daily, _ = bouw.dagwaarden(r, [DAG], DAG)
        self.assertEqual(daily["wind_gusts_10m_max"], [None])
        self.assertEqual(daily["temperature_2m_mean"], [None])
        self.assertEqual(daily["precipitation_sum"], [8.0])

    def test_days_before_the_run_are_null_for_members(self):
        daily, hourly = bouw.dagwaarden(reeks(bouw.slots(RUN, DAG, DAG)), [DAG - timedelta(days=1), DAG], DAG)
        self.assertIsNone(daily["precipitation_sum"][0])
        self.assertIsNone(hourly["snow_depth"][0])
        out = bouw.samenvoegen([(daily, hourly)] * 2)
        self.assertIn("precipitation_sum_member01", out["daily"])
        self.assertIn("snow_depth", out["hourly"])


class Index(unittest.TestCase):
    def test_field_names(self):
        self.assertEqual(bouw.stoot_param({"10fg3", "2t"}), "10fg3")
        self.assertEqual(bouw.veld_van({"param": "10fg3"}, "10fg3"), "10fg")
        self.assertEqual(bouw.veld_van({"param": "mn2t6"}, None), "mn2t")
        self.assertEqual(bouw.veld_van({"param": "sot", "levelist": "2"}, None), "sot2")
        self.assertIsNone(bouw.veld_van({"param": "sot", "levelist": "3"}, None))

    def test_site_places(self):
        self.assertGreaterEqual(len(bouw.plaatsen_uit_site()), 20)


if __name__ == "__main__":
    unittest.main()
