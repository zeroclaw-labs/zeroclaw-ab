"""Offline checks for the stateful listener probe, with no daemon or network."""
import importlib.util
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]/"findings/v4-listener-lifecycle"
SPEC = importlib.util.spec_from_file_location("lifecycle", ROOT/"probe.py")
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)
REPORT = importlib.util.spec_from_file_location("listener_report", ROOT/"summarize.py")
summary = importlib.util.module_from_spec(REPORT)
REPORT.loader.exec_module(summary)


def revision(n, epoch="epoch"):
    return {"epoch": epoch, "sequence": n}


def receipt(n, outcome="applied_live"):
    record = {"revision": revision(n), "outcome": outcome,
              "path": probe.FIELD, "target": {"kind": "daemon"}}
    return {"published_revision": revision(n), "records": [record]}


class ListenerTests(unittest.TestCase):
    def test_only_target_is_toggled(self):
        for agents, siblings in [(1, 0), (1, 1), (2, 2), (64, 63)]:
            off, on = [tomllib.loads(probe.fixture(agents, siblings, 3111, state, True))
                       for state in (False, True)]
            self.assertFalse(off["channels"]["telegram"]["bot0"]["enabled"])
            off["channels"]["telegram"]["bot0"]["enabled"] = True
            self.assertEqual(off, on)
            self.assertIn("telegram.bot0", on["agents"]["worker0"]["channels"])
            self.assertEqual(len(on["channels"]["telegram"]), siblings + 1)
            for key, bot in on["channels"]["telegram"].items():
                self.assertEqual(bot["api_base_url"], "http://127.0.0.1:3111")
                self.assertEqual(on["peer_groups"][key]["external_peers"], ["101"])
                self.assertTrue(bot["enabled"])

    def test_receipt_requires_the_exact_revision_and_target(self):
        self.assertEqual(probe.receipt(receipt(5, "pending"), revision(4)), "pending")
        self.assertEqual(probe.receipt(receipt(5), revision(4)), "applied_live")
        for edit in [dict(path=["other"]), dict(target={"kind": "session"}), dict(revision=revision(1))]:
            status = receipt(5)
            status["records"][0].update(edit)
            with self.assertRaises(RuntimeError):
                probe.receipt(status, revision(4))
        with self.assertRaises(probe.Interrupted):
            probe.receipt(receipt(5), revision(4, "old"))

    def test_no_silent_sibling_replacement_or_duplicate_listener(self):
        for event in ("end", "start", "probe"):
            polls = probe.Polls()
            polls.event("bot1", "start", 0)
            polls.verify({"bot1"}, False, 0, 0)
            polls.event("bot1", event, 0)
            if event == "end":
                polls.event("bot1", "start", 0)
            with self.assertRaises(probe.Interrupted):
                polls.verify({"bot1"}, False, 0, 0)

    def test_delivery_requires_next_offset_and_exact_reply(self):
        def make(offset, alias):
            polls = probe.Polls()
            polls.event("bot0", "start", 0)
            polls.event("bot0", "message")
            polls.request = ("bot0", "reply")
            polls.event(alias, "reply")
            polls.event("bot0", "start", offset)
            polls.verify(set(), True, 1, 0)
        make(101, "bot0")
        with self.assertRaises(RuntimeError):
            make(100, "bot0")
        with self.assertRaises(RuntimeError):
            make(101, "bot1")

    def test_prompt_interruption_before_writer_reply(self):
        frame = {"method": "session/update", "params":
                 {"session_id": "local", "type": "turn_complete", "outcome": "cancelled"}}
        rpc = probe.RPC(io.BytesIO(json.dumps(frame).encode()+b"\n"))
        with self.assertRaisesRegex(probe.Interrupted, "prompt_interrupted"):
            rpc.read()

    def test_live_path_runs_two_full_cycles_and_rechecks_all_sessions(self):
        class Sample:
            wall = 0

            def get(self, pid):
                self.wall += 1
                return dict.fromkeys(probe.resources.METRICS, 10) | {"wall": self.wall}

        api = SimpleNamespace(holding=probe.threading.Event(), release=probe.threading.Event(),
                              unexpected=probe.threading.Event(), events=probe.Polls(), requests=0)
        args = SimpleNamespace(batches=1, cycles=2, control=False, idle=.01,
                               settle=.01, delivery=False, writer="rpc")
        daemon = SimpleNamespace(pid=33, poll=lambda: None)
        row = dict(agents=2, siblings=1, initial=False, changes=[])
        api.events.event("bot1", "start", 0)

        class Fixture:
            sequence = 0

            def call(self, method, **params):
                if method == "initialize":
                    return {"server_pid": daemon.pid}
                if method == "session/new":
                    return {"session_id": params["agent_alias"]}
                if method == "status":
                    return {"session_ids": ["worker0", "worker1"]}
                if method == "config/set":
                    self.sequence += 1
                    enabled = params["value"]
                    (home/"config.toml").write_text(probe.fixture(2, 1, 3111, enabled))
                    if enabled:
                        api.events.event("bot0", "probe")
                        api.events.event("bot0", "start", 0)
                    else:
                        api.events.event("bot0", "end")
                    return {}
                raise AssertionError(method)

            def status(self):
                return receipt(self.sequence)

            def prompt(self, sessions):
                self.done, self.pending = set(), set(sessions)
                api.requests += len(sessions)

            def finish(self, sessions):
                if api.holding.is_set():
                    raise AssertionError("turn ended while held")
                self.done, self.pending = set(sessions), set()

        with tempfile.TemporaryDirectory() as tmp, patch.object(probe, "sleep"), \
                patch.object(probe.resources, "resting", return_value={}):
            home = Path(tmp)
            probe.exercise(args, api, daemon, Fixture(), Sample(), row, home, 0, {})
        self.assertEqual(row["outcome"], "live_verified")
        self.assertEqual([c["enable"] for c in row["changes"]], [True, False] * 2)
        self.assertEqual(row["provider_calls"], 8)
        self.assertTrue(all(c["outcomes"] == ["applied_live"] for c in row["changes"]))
        self.assertEqual(set(api.events.live), {"bot1"})
        row.update(idle={"footprint": 1, "rss": 1, "fds": 1, "core_pct": .1}, round=1,
                   all_ready_ms=1, exit_code=None, overlaps=0, disk_enabled=False)
        meta = dict(cases=[[2,1,False]], batches=1, cycles=2, rounds=1, control=False,
                    delivery=False, writer="rpc", binary_sha256="fixture")
        self.assertIn("Live transitions", summary.render(meta, [row]))
        with self.assertRaises(ValueError):
            summary.render(meta, [row, row])
        row["changes"][-1]["outcomes"] = ["pending"]
        with self.assertRaises(ValueError):
            summary.render(meta, [row])

    def test_control_cannot_claim_candidate_success(self):
        meta = dict(cases=[[1,0,False]], batches=1, rounds=1, control=True,
                    delivery=False, writer="cli", binary_sha256="fixture")
        row = dict(agents=1, siblings=0, initial=False, round=1, before=[dict(wall_ms=1)],
                   idle=dict(footprint=1, rss=1, fds=1, core_pct=.1), all_ready_ms=1,
                   outcome="saved_only", disk_enabled=True, poll_events=[])
        self.assertIn("saved_only", summary.render(meta, [row]))
        row["outcome"] = "live_verified"
        with self.assertRaises(ValueError):
            summary.render(meta, [row])

    def test_tampered_raw_files_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ["runs.jsonl", "run.json"]
            for name in names:
                (root/name).write_text("{}")
            checksum = hashlib.sha256(b"{}").hexdigest()
            (root/"SHA256SUMS").write_text("".join(f"{checksum}  {name}\n" for name in names))
            self.assertEqual(summary.load(root), ({},[{}]))
            (root/"runs.jsonl").write_text("[]")
            with self.assertRaises(ValueError):
                summary.load(root)


if __name__ == "__main__":
    unittest.main()
