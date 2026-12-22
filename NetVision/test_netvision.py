"""Offline regression tests. Run with python -m unittest -v test_netvision."""
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import dashboard_plus as dashboard
import monitor_v3 as monitor
import netvision_report as report
import telegram_alerts as alerts


def checks(status):
    return {name: {"status": status, "latency": "14 ms" if status == "ONLINE" else "-"}
            for name in report.PUBLIC}


class NetVisionTests(unittest.TestCase):
    def test_traffic_units(self):
        old = SimpleNamespace(bytes_recv=0, bytes_sent=0)
        new = SimpleNamespace(bytes_recv=5000000, bytes_sent=1000000)
        total = [0, 0]
        self.assertEqual(monitor.traffic(old, new, 5, total), [8, 1.6])
        self.assertEqual(total, [5000000, 1000000])

    def test_dns_is_separate(self):
        counts = [0, 0]
        for status in ["DNS ERROR", "ONLINE", "NO REPLY"]:
            loss = monitor.record(counts, status)
        self.assertEqual(loss, "50.0%")

    def test_reachability(self):
        data = checks("NO REPLY")
        self.assertFalse(report.reached(data))
        data["Google DNS"]["status"] = "ONLINE"
        self.assertTrue(report.reached(data))
        self.assertIsNone(report.reached({}))

    def test_observation_gap(self):
        rows = [(t, {}, checks("NO REPLY")) for t in (100, 105, 150, 155)]
        self.assertEqual(report.incidents(rows), [])
        rows.extend([(160, {}, checks("NO REPLY")), (165, {}, checks("ONLINE"))])
        self.assertEqual(report.incidents(rows), [(150, "Public targets", 3, 165)])

    def test_alert_debounce(self):
        state = {}
        messages = [alerts.evaluate(state, i * 5, {}, checks(status))
                    for i, status in enumerate(["NO REPLY"] * 4 + ["ONLINE"] * 3)]
        self.assertEqual(list(map(len, messages)), [0, 0, 1, 0, 0, 1, 0])

    def test_storage_and_pdf(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "test.db"
            with patch.object(monitor, "DB", db), patch.object(dashboard, "DB", db), \
                 patch.object(report, "DB", db), patch.object(report, "OUT", Path(folder)):
                with closing(monitor.open_database()) as conn:
                    monitor.save(conn, 1, {}, {})
                    monitor.save(conn, 1000000, {}, checks("ONLINE"))
                self.assertEqual(len(dashboard.samples()), 1)
                report.make(999000, 1000001, "sample.pdf")
                self.assertTrue((Path(folder) / "sample.pdf").read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
