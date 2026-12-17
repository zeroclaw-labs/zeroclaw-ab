"""Offline checks for the profile matrix, without ZeroClaw binaries."""
from pathlib import Path
import sys
import tomllib
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "findings" / "v4-v5"))
import profile_matrix as matrix  # noqa: E402
sys.path.pop(0)


class ProfileMatrix(unittest.TestCase):
    def test_same_agents_and_models_with_one_shared_uri(self):
        for count in (1, 8, 32):
            v4, shared = (tomllib.loads(matrix.render(count, v)) for v in (4, 5))
            self.assertEqual(v4["agents"], shared["agents"])
            self.assertEqual(matrix.endpoint_count(v4, count), count)
            self.assertEqual(matrix.endpoint_count(shared, count), 1)

    def test_repeated_uri_is_counted_per_connection(self):
        doc = tomllib.loads(matrix.render(2, 5))
        providers = doc["providers"]
        providers["connections"]["second"] = providers["connections"]["shared"].copy()
        providers["models"]["openai.m02"]["provider"] = "second"
        self.assertEqual(matrix.endpoint_count(doc, 2), 2)

    def test_wrong_model_and_timeout_are_rejected(self):
        for before, after in [("test-chat-02", "test-chat-01"), ("= 90", "= 60")]:
            for version in (4, 5):
                doc = tomllib.loads(matrix.render(2, version).replace(before, after))
                with self.assertRaises(ValueError):
                    matrix.endpoint_count(doc, 2)

    def test_each_arm_gets_a_warmup_and_rotating_order(self):
        cases = [("a", "v4"), ("b", "v5"), ("c", "v5")]
        readings = [('{"value": "openai.m01"}', ms) for ms in range(1, 10)]
        with patch.object(matrix, "cli", side_effect=readings):
            times = matrix.time_reads(Path("."), cases, 2)
        self.assertEqual(times, {"a": [6, 8], "b": [4, 9], "c": [5, 7]})
