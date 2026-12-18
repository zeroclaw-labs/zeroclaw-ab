"""Offline checks of the saved resource traces and benchmark boundaries."""
import hashlib
import json
import sys
import tomllib
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "findings/v4-live-checks"
# The listener fixture has its own daemon_resources.py with a different API.
with patch.object(sys, "path", [str(ROOT), *sys.path]), patch.dict(sys.modules):
    for module in ("daemon_resources", "resource_report"):
        sys.modules.pop(module, None)
    import daemon_resources as daemon
    import resource_report as report


class ResourceStudy(unittest.TestCase):
    def test_fixture_distinguishes_agent_and_listener_count(self):
        for n, channels in daemon.MATRIX:
            cfg = tomllib.loads(daemon.make_config(n, channels, 1234))
            self.assertEqual(len(cfg["agents"]), n)
            bots = cfg.get("channels", {}).get("telegram", {})
            self.assertEqual(len(bots), channels)
            self.assertEqual(len({c["bot_token"] for c in bots.values()}), channels)
            self.assertTrue(all(c["api_base_url"] == "http://127.0.0.1:1234" for c in bots.values()))
            self.assertCountEqual([name for a in cfg["agents"].values() for name in a["channels"]],
                                  ["telegram." + alias for alias in bots])
            self.assertEqual(len(cfg["providers"]["models"]["custom"]), 2)
            self.assertTrue(all(model["uri"].startswith("http://127.0.0.1:")
                                for model in cfg["providers"]["models"]["custom"].values()))

    def test_source_data(self):
        for folder,render in [("heap-data",report.summarize_heap),
                              ("daemon-data",report.summarize_daemon)]:
            root = ROOT / folder
            checks = (root / "SHA256SUMS").read_text().splitlines()
            self.assertEqual(len(checks),3)
            for item in checks:
                digest, name = item.split()
                self.assertEqual(digest,hashlib.sha256((root / name).read_bytes()).hexdigest())
            meta, records = report.rows(root)
            self.assertEqual((root / "summary.md").read_text(), render(meta, records))
            with self.assertRaises(ValueError):
                render(meta, records[:-1])
            with self.assertRaises(ValueError):
                render(meta, records+[records[0]])

    def test_daemon_matrix_has_real_traffic(self):
        meta, data = report.rows(ROOT/"daemon-data")
        self.assertEqual(meta["rounds"],3)
        self.assertEqual(len(data),3*len(daemon.MATRIX))
        report.daemon_groups(meta,data)
        for row in data:
            self.assertGreaterEqual(row["file_window"]["wall_ms"], 1999)
            for step in ("first_turns", "next_turns", "switch", "five_edits"):
                self.assertGreater(row[step]["cpu_ms"],0)
        data[0]["provider_calls"] -= 1
        with self.assertRaises(ValueError):
            report.daemon_groups(meta,data)

    def test_heap_compares_matching_policy_owners(self):
        meta, data = report.rows(ROOT/"heap-data")
        self.assertEqual(len(data), 72)
        self.assertEqual(meta["rounds"], 4)
        for name, digest in meta["inputs"].items():
            self.assertEqual(digest, hashlib.sha256((ROOT/name).read_bytes()).hexdigest())
        for row in data:
            self.assertEqual(row["stats"]["policy_read"]["retained_bytes"], 0)
            self.assertEqual(row["stats"]["peer_read"]["retained_bytes"], 0)
        data[0]["stats"]["policies"]["retained_bytes"] += 1
        with self.assertRaises(ValueError):
            report.summarize_heap(meta,data)

    def test_intervals(self):
        start = dict(wall=500, cpu=100, switches=10, interrupt_wakes=4, logical_writes=1)
        end = dict(wall=10_000_500, cpu=2_500_100, switches=14, interrupt_wakes=6, logical_writes=21)
        actual = daemon.interval(start, end)
        self.assertEqual((actual["core_pct"],actual["cpu_ms"],actual["wall_ms"]), (25,2.5,10))
        self.assertEqual(actual["logical_writes"],20)
        with self.assertRaises(RuntimeError):
            daemon.interval(end,start)


if __name__ == "__main__":
    unittest.main()
