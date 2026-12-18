"""Offline checks for the public paired measurement entry point."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT), *sys.path]), patch.dict(sys.modules):
    for name in ("probe", "runtime", "daemon_resources"):
        sys.modules.pop(name, None)
    from ci import measure


class Measurements(unittest.TestCase):
    def test_only_idle_keepalive_reset_is_expected_during_measurement(self):
        rt = measure.runtime
        endpoint = object.__new__(rt.Endpoint)
        endpoint.server = Mock()
        endpoint.server.stopping.is_set.return_value = False
        endpoint.raw_requestline = b"previous request"
        with patch.object(rt.BaseHTTPRequestHandler, "handle_one_request",
                          side_effect=ConnectionResetError()):
            endpoint.handle_one_request()
            self.assertTrue(endpoint.close_connection)

        def interrupted():
            endpoint.raw_requestline = b"POST /v1/responses HTTP/1.1"
            raise ConnectionResetError()

        with patch.object(rt.BaseHTTPRequestHandler, "handle_one_request", side_effect=interrupted):
            with self.assertRaises(ConnectionResetError):
                endpoint.handle_one_request()

    def test_full_matrix(self):
        self.assertEqual(len(measure.cases("listeners", False)), 18)
        self.assertEqual(measure.cases("endurance", False), [(16, 1, False), (16, 1, True)])
        self.assertEqual(measure.cases("permissions", False),
                         [(1, 0, False), (16, 0, False), (64, 0, False)])
        groups = [(n, s + int(on)) for n, s, on in measure.cases("resources", False)]
        self.assertEqual(groups, [(1, 0), (16, 0), (64, 0), (1, 1), (16, 16), (64, 64)])

    def test_baseline_must_refuse_busy_or_confirm_the_whole_switch(self):
        rt = measure.runtime
        for code, error in ((0, ""), (1, "rpc -32002"), (1, "unexpected error")):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                expected = "old" if code else "new"
                (home / "config.toml").write_text(f'[agents.research]\nmodel_provider="openai.{expected}"')
                server, rpc, sibling = Mock(), Mock(), Mock()
                server.requests = []

                def first_chunk(_):
                    server.requests.append(("old",))
                    return "old reply"

                def turn(_, __, api, model):
                    api.requests.append((model,))
                    return {"done": 1.0}

                rpc.first_chunk.side_effect = first_chunk
                rpc.receipt.return_value = (1, 2)
                result = Mock(returncode=code, stderr=error)
                with patch.object(rt.subprocess, "run", return_value=result), \
                        patch.object(rt.time, "sleep"), patch.object(rt, "turn", side_effect=turn):
                    args = (rpc, sibling, "research", "support", server, "zc", home, {}, None)
                    if error == "unexpected error":
                        with self.assertRaisesRegex(ValueError, "Expected SESSION_BUSY"):
                            rt.held_stream(*args)
                    else:
                        data = rt.held_stream(*args)
                        self.assertEqual(data["next_model"], expected)
                        self.assertEqual(rpc.receipt.call_count, 0 if code else 3)
                        if not code:
                            rpc.receipt.assert_called_with("research", "applied_live")

    def test_interrupted_controls_are_never_timed_as_success(self):
        data = dict(force_kill=False, outcome="prompt_interrupted", changes=[{}],
                    interruption_ms=12, holding={})
        with patch.object(measure.probe, "run", return_value=data):
            args = ("listeners", (1, 0, False), True, None)
            _, samples = measure.channel_samples("zc", True, *args)
            self.assertEqual(samples["Interruption (ms)"], [12])
            self.assertEqual(samples["Confirmation (ms)"], [])
            with self.assertRaises(ValueError):
                measure.channel_samples("zc", False, *args)
            data["force_kill"] = True
            with self.assertRaises(ValueError):
                measure.channel_samples("zc", True, *args)

    def test_candidate_and_reference_model_outcomes_are_distinct(self):
        data = dict(held=dict(result="busy", write_ms=3000, support={"done": 12},
                              next_turn={"done": 21}), loaded_rss_kib=1024,
                    samples=[dict(edit_ms=25, agent={"first": 8})] * 2)
        with patch.object(measure.runtime, "measure", return_value=data):
            _, samples = measure.model_samples("zc", True, True)
            self.assertEqual(samples["Held stream save (ms)"], [])
            self.assertEqual(samples["Busy refusal (ms)"], [3000])
            with self.assertRaises(ValueError):
                measure.model_samples("zc", False, True)

    def test_wrong_or_duplicate_permission_samples(self):
        row = dict(case="policy_admit", n=1, ns=[0.5, 1.0])
        for rows in ([row], [row, row], [dict(row, n=2)]):
            raw = "\n".join(map(json.dumps, rows))
            with patch.object(measure.subprocess, "check_output", return_value=raw):
                with self.assertRaises(ValueError):
                    measure.policy_samples("zc", 1, True)

    def test_metrics_use_medians_and_no_nonfinite_or_untrusted_values(self):
        def run(samples):
            return {"arm": "baseline", "samples": {"test": samples}}

        rows = [run([1, 2, 3]), run([10]), run([])]
        self.assertEqual(measure.summarize(rows)["test"], {"baseline": 6, "candidate": None})
        for value in (True, float("nan"), float("inf"), "untrusted"):
            self.assertRaises(ValueError, measure.summarize, [run([value])])

    def test_adoption_rate_counts_refusals_outside_timing_samples(self):
        key = "Held stream save (ms)"
        rows = [
            dict(arm="baseline", outcome="busy", samples={"Busy refusal (ms)": [3000]}),
            dict(arm="baseline", outcome="accepted", samples={key: [24]}),
            dict(arm="candidate", outcome="accepted", samples={key: [26]}),
            dict(arm="candidate", outcome="accepted", samples={key: [30]}),
        ]
        values = measure.summarize(rows)
        self.assertEqual(values[key], {"baseline": 24, "candidate": 28})
        self.assertEqual(values["Live adoption (% of processes)"], {"baseline": 50, "candidate": 100})

    def test_cli_pairs_fresh_artifacts_and_no_input_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "results"
            argv = ["measure.py", "--suite", "size", "--out", str(out)]
            for arm in measure.ARMS:
                (root / arm).write_text(arm)
                argv.extend(["--" + arm, str(root / arm)])
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()), \
                    patch.object(measure, "startup", return_value=("ok", {"Startup (ms)": [1.0]})):
                measure.main()
                with self.assertRaises(FileExistsError):
                    measure.main()
            self.assertEqual(sorted(p.name for p in out.iterdir()),
                             ["manifest.json", "metrics.json", "runs.jsonl", "summary.md"])
            for path in out.iterdir():
                self.assertNotIn(tmp, path.read_text())
            rows = list(map(json.loads, (out / "runs.jsonl").read_text().splitlines()))
            self.assertEqual([r["arm"] for r in rows], ["baseline", "candidate", "candidate",
                                                         "baseline", "baseline", "candidate"])
            self.assertEqual(measure.summarize(rows), json.loads((out / "metrics.json").read_text()))


if __name__ == "__main__":
    unittest.main()
