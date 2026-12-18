"""Offline reproducibility checks for the V4 studies, without timing the host."""
import hashlib
import importlib.util
import itertools
import json
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "findings/v4-live-checks"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LiveChecksData(unittest.TestCase):
    def test_inputs_and_raw_samples(self):
        source = json.loads((ROOT / "source.json").read_text())
        for folder, expected in (("data", 1620), ("listener-data", 324), ("race-data", 300)):
            root = ROOT/folder
            meta = json.loads((root / "run.json").read_text())
            self.assertEqual(meta["tree"], source["tree"])
            for name, digest in meta["inputs"].items():
                self.assertEqual(digest, hashlib.sha256((ROOT/name).read_bytes()).hexdigest())
            files = (root/"SHA256SUMS").read_text().splitlines()
            self.assertEqual(len(files), 3)
            for line in files:
                digest, name = line.split()
                self.assertEqual(digest, hashlib.sha256((root/name).read_bytes()).hexdigest())
            rows = [json.loads(line) for line in (root/"runs.jsonl").read_text().splitlines()]
            self.assertEqual(len(rows), expected)
            if folder == "race-data":
                for row in rows:
                    self.assertEqual(row["readers"], 4)
                    self.assertEqual(len(row["cycle_ns"]), 80)
                    self.assertGreaterEqual(row["read_p99_ns"], row["read_p95_ns"])
                    self.assertGreaterEqual(row["read_p95_ns"], row["read_p50_ns"])

    def test_order_is_balanced_and_reproducible(self):
        with patch.object(sys, "path", [str(ROOT), *sys.path]), patch.dict(sys.modules):
            for module in ("summarize", "run"):
                sys.modules.pop(module, None)
            runner = load("run")
            items = list(runner.schedule(12, 13258))
            self.assertEqual(items, list(runner.schedule(12, 13258)))
            for n in runner.SIZES:
                self.assertEqual(Counter(order for _, count, order in items if count == n),
                                 Counter(list(itertools.permutations(runner.ARMS)) * 2))
            race = load("race")
            orders = [order for _, order in race.orders()]
            self.assertEqual(len(orders), 30)
            for index in range(len(race.ARMS)):
                self.assertEqual(Counter(order[index] for order in orders),
                                 Counter({arm: 6 for arm in race.ARMS}))
            pairs = Counter(pair for order in orders for pair in itertools.pairwise(order))
            self.assertEqual(pairs, Counter({pair: 6 for pair in itertools.permutations(race.ARMS, 2)}))


if __name__ == "__main__":
    unittest.main()
