"""Paired benchmark report on synthetic measurements, without invoking Rust."""
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "findings/v4-live-checks/summarize.py"
summary = runpy.run_path(str(SCRIPT))


def fixture():
    for rnd, (stock, optimized) in enumerate([(2, 4), (4, 3), (10, 20)], start=1):
        for arm, t in [("stock", stock), ("repeat", stock * 1.02), ("optimized", optimized)]:
            yield dict(arm=arm, round=rnd, n=1, case="resolve", ns=[t, t, 2 * t],
                       iters=rnd * 10, unrecognized="metadata")


def report(rows, comparisons=()):
    return summary["render"](map(json.dumps, rows), comparisons)


class LiveChecksSummary(unittest.TestCase):
    def test_pairs_by_round_and_resamples_processes(self):
        rows = list(fixture())
        md = report(rows)
        self.assertEqual(md, report(rows[::2] + rows[1::2]))
        # Both arms have a median of 4. The paired differences are +100, -25 and +100%.
        self.assertIn("4.00 / 20.00 | 4.08 / 20.40 | 4.00 / 40.00", md)
        self.assertIn("+2.00% [+2.00%, +2.00%]", md)
        self.assertIn("+100.00% [-25.00%, +100.00%]", md)
        self.assertIn("p95 of pooled batch averages", md)
        self.assertEqual(summary["times"]({1: list(range(1, 21))}), "10.50 / 19.00")

    def test_cli_comparisons_use_stock_only(self):
        rows = list(fixture())
        rows += [dict(row, case="snapshot", ns=[v * (2 if row["arm"] == "stock" else .1)
                                                for v in row["ns"]]) for row in rows]
        rows += [dict(row, n=64) for row in rows]
        with tempfile.TemporaryDirectory() as directory:
            runs = Path(directory) / "runs.jsonl"
            runs.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            result = subprocess.check_output(
                [sys.executable, "-B", str(SCRIPT), str(runs),
                 "--compare-case", "resolve:snapshot", "--compare-case", "snapshot:resolve"],
                text=True,
            )
        self.assertIn("| 1 | resolve | snapshot | 4.00 / 20.00 | 8.00 / 40.00 | +100.00%", result)
        self.assertIn("| 64 | snapshot | resolve | 8.00 / 40.00 | 4.00 / 20.00 | -50.00%", result)

    def test_rejects_bad_measurements(self):
        rows = list(fixture())
        for edit in [dict(ns=x) for x in (None, [], [0], [-1], [True], ["1"], [float("inf")],
                                          [float("nan")], [1, 2])] + [
            dict(round=True), dict(round=0), dict(n=2), dict(iters=0), dict(iters=1.5),
            dict(case=""), dict(arm="extra")
        ]:
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "line"):
                report([dict(rows[0], **edit), *rows[1:]])
        for line in ("{", "{}", "[]", ""):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "line 1"):
                summary["read_runs"]([line])

    def test_rejects_incomplete_or_duplicate_data(self):
        rows = list(fixture())
        for bad in [[], rows[:3], rows[:-1], rows[3:], rows + rows[:1],
                    [row for row in rows if row["arm"] != "repeat"],
                    rows + [dict(row, n=16) for row in rows[:-1]]]:
            with self.assertRaises(ValueError):
                report(bad)
        for pair in ("resolve", "resolve:resolve", "missing:resolve"):
            with self.assertRaises(ValueError):
                report(rows, [pair])


if __name__ == "__main__":
    unittest.main()
