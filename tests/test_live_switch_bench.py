"""Verify the comparisons without invoking the ZeroClaw daemon."""
import io
import json
from pathlib import Path
import sys
import tomllib
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "findings/v4-v5"
# Each study ships a standalone summarize.py. Scope these imports to the study.
with patch.object(sys, "path", [str(ROOT), *sys.path]), patch.dict(sys.modules):
    for module in ("runtime", "summarize", "visual"):
        sys.modules.pop(module, None)
    import runtime
    import summarize
    import visual


class Comparisons(unittest.TestCase):
    def test_separate_layouts_identical_selections(self):
        legacy, shared = (tomllib.loads(runtime.render("http://127.0.0.1:1/v1", mode))
                          for mode in (False, True))
        self.assertEqual(legacy["agents"], shared["agents"])
        self.assertEqual(runtime.check_layout("v4", legacy), 0)
        self.assertEqual(runtime.check_layout("shared", shared), 1)
        self.assertRaises(ValueError, runtime.check_layout, "v5", shared)
        self.assertRaises(ValueError, runtime.check_layout, "v5_live", legacy)
        legacy["schema_version"] = 5
        self.assertEqual(runtime.check_layout("transport", legacy), 0)

    def test_order_is_balanced(self):
        names = runtime.ARMS
        order = list(runtime.plan(names, len(names), 100))
        self.assertTrue(all(set(column) == set(names) for column in zip(*order)))
        self.assertTrue(all(set(row) == set(names) for row in order))

    def test_post_connections(self):
        series = [("old", 1, 1), ("old", 2, 2), ("new", 3, 1), ("support", 4, 1)]
        self.assertEqual(runtime.tcp_usage(series), {
            "sockets": 2, "cross_model": 1, "by_model": {"old": 2, "new": 1, "support": 1}})

    def test_vary_timeout_only(self):
        uri = "http://127.0.0.1:1/v1"
        profiles = tomllib.loads(runtime.render(uri, different_timeouts=True))["providers"]["models"]["openai"]
        self.assertEqual([p["timeout_secs"] for p in profiles.values()], [90, 360, 600])
        self.assertEqual({p["uri"] for p in profiles.values()}, {uri})
        self.assertRaises(ValueError, runtime.render, uri, shared=True, different_timeouts=True)

    def test_status_reply_does_not_replace_held_prompt_id(self):
        event = {"method": "session/update",
                 "params": {"session_id": "R", "type": "agent_message_chunk", "text": "old"}}
        done = {"method": "session/update", "params": {
            "session_id": "R", "type": "turn_complete", "outcome": "completed", "content": "old reply"}}
        frames = [event, {"id": 2, "result": {}}, done, {"id": 1, "result": {}}]

        class Streams(io.BytesIO):
            def write(self, data):
                return len(data)

        rpc = runtime.Client(Streams(b"".join(json.dumps(m).encode() + b"\n" for m in frames)))
        self.assertEqual(rpc.first_chunk("R"), "old")
        rpc.call("config/status")
        rpc.finish("R", "old")

    def test_incomplete_runs_and_unexpected_outcomes_rejected(self):
        row = dict(arm="v4", round=1, position=1, sockets=1, cross_model=1,
                   binary={"sha256": "abc"}, samples=[{}], held={"result": "busy", "next_model": "old"})
        self.assertRaises(ValueError, summarize.group, [row], ("v4",), 2, 1)
        self.assertRaises(ValueError, summarize.group, [row, row], ("v4",), 2, 1)
        self.assertRaises(ValueError, summarize.group, [{**row, "arm": "v4_live"}], ("v4_live",), 1, 1)

    def test_paired_statistics(self):
        self.assertEqual(runtime.percentile(range(1, 101), 95), 95)
        self.assertEqual(summarize.paired_delta([1, 4, 2], [2, 5, 3]),
                         {"median": 1, "low95": 1, "high95": 1})

    def test_memory_checkpoints_alternate_models(self):
        rpc, sibling = Mock(), Mock()
        server = Mock(requests=[])

        def observe(_client, _session, endpoint, model):
            endpoint.requests.append(model)

        with patch.object(runtime, "turn", side_effect=observe), patch.object(runtime, "rss", return_value=42):
            rows = runtime.memory_series(rpc, sibling, server, (1, 2), 100, 50)
        self.assertEqual(rows, [[0, 42], [25, 42], [50, 42]])
        self.assertEqual(rpc.call.call_count, 50)
        self.assertEqual(server.requests, ["old", "support", "new", "support", "old", "support"])

    def test_memory_controls_include_identical_warmup(self):
        for mode, writes, pairs in [("turns", 0, 3), ("writes", 50, 1)]:
            with self.subTest(mode=mode):
                rpc, sibling = Mock(), Mock()
                server = Mock(requests=[])

                def observe(_client, _session, endpoint, model):
                    endpoint.requests.append(model)

                with patch.object(runtime, "turn", side_effect=observe), patch.object(runtime, "rss", return_value=42):
                    rows = runtime.memory_series(rpc, sibling, server, (1, 2), 100, 50, mode)
                self.assertEqual(rows, [[0, 42], [25, 42], [50, 42]])
                self.assertEqual(rpc.call.call_count, writes)
                self.assertEqual(server.requests, ["old", "support"] * pairs)

    def test_offline_report_reproduces_from_the_recorded_results(self):
        study = Path(visual.__file__).parent
        data = study / "data"
        memory = [json.loads(line) for line in (data / "memory.jsonl").read_text().splitlines()]
        report = visual.render(json.loads((data / "runtime.json").read_text()),
                               json.loads((data / "profiles.json").read_text()),
                               json.loads((data / "startup/results.json").read_text()), memory)
        self.assertEqual(report, (study / "comparison.html").read_text())
        self.assertEqual(report.count('<polyline '), 4)
        self.assertRaises(ValueError, visual.memory_table, memory[:-1])
