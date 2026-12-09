"""Each task's check must fail on the untouched workspace and pass with a reference fix.

Runs checks.py's logic directly (no sandbox), so it works on any OS with Python 3.11+:
    python3 -m unittest discover -s tests
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from zcab import checks  # noqa: E402


def fix_t1(ws):
    p = ws / "textutil.py"
    p.write_text(p.read_text().replace('return re.sub(r"[^a-z0-9]", "-", text)',
                                       'return re.sub(r"[^a-z0-9]+", "-", text).strip("-")'))


def fix_t2(ws):
    p = ws / "duration.py"
    body = '''    import re
    m = re.fullmatch(r"(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?", text.strip())
    if not text.strip() or not m or not any(m.groups()):
        raise ValueError(text)
    h, mi, s = (int(g) if g else 0 for g in m.groups())
    return h * 3600 + mi * 60 + s
'''
    p.write_text(p.read_text().replace("    raise NotImplementedError\n", body))


def fix_t3(ws, hidden):
    (ws / "answer.txt").write_text((hidden / "expected.txt").read_text())


def fix_t4(ws):
    for p in ws.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".md"):
            p.write_text(p.read_text().replace("get_user", "fetch_user"))


def fix_t5(ws, hidden):
    (ws / "bad_commit.txt").write_text((hidden / "bad_commit.txt").read_text())
    p = ws / "calc.py"
    p.write_text(p.read_text().replace("sum(xs) / max(len(xs) - 1, 1)", "sum(xs) / len(xs)"))


def fix_t6(ws):
    (ws / "answer.txt").write_text("cost.daily_limit_usd\n")


def fix_t7(ws):
    (ws / "answer.txt").write_text("1000\n")


def fix_t8(ws):
    (ws / "answer.txt").write_text("risk_profiles.bench.allowed_tools\n")


def fix_t9(ws, hidden):
    # What snapshot_config would have saved from the run's config.toml.
    (hidden.parent / "config_values.json").write_text(
        json.dumps({"runtime_profiles.bench.max_history_messages": 30}))


FIXES = {"t1_bugfix": fix_t1, "t2_implement": fix_t2, "t3_data": fix_t3, "t4_rename": fix_t4,
         "t5_git": fix_t5, "t6_zeroclaw": fix_t6, "t7_zc_rate": fix_t7, "t8_zc_tools": fix_t8,
         "t9_zc_history": fix_t9}


def build(task_dir, root):
    ws, hidden = root / "workspace", root / "hidden"
    for sub, dst in (("workspace", ws), ("hidden", hidden)):
        if (task_dir / sub).is_dir():
            shutil.copytree(task_dir / sub, dst)
        else:
            dst.mkdir()
    if (task_dir / "setup.py").is_file():
        env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(root),
               "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8"}
        subprocess.run([sys.executable, "-I", str(task_dir / "setup.py"), str(ws), str(hidden)], check=True, env=env)
    return ws, hidden


class TaskChecks(unittest.TestCase):
    def check(self, task_dir, ws, orig, hidden):
        with open(task_dir / "task.toml", "rb") as fh:
            check = tomllib.load(fh).get("check", {})
        values = Path(hidden).parent / "config_values.json"
        return checks.evaluate({"check": check, "ws": str(ws), "orig": str(orig), "hidden": str(hidden),
                                "config_values": str(values) if values.exists() else None})

    def test_every_task_fails_unsolved_and_passes_solved(self):
        tasks = sorted(d for d in (REPO / "tasks").iterdir() if (d / "task.toml").is_file())
        self.assertEqual({d.name for d in tasks}, set(FIXES), "add a reference fix for every task")
        for task_dir in tasks:
            with self.subTest(task=task_dir.name), tempfile.TemporaryDirectory() as t:
                root = Path(t)
                orig, hidden = build(task_dir, root)
                ws = root / "agent"
                shutil.copytree(orig, ws, symlinks=True)
                ok, why = self.check(task_dir, ws, orig, hidden)
                self.assertFalse(ok, "unsolved workspace passed: " + why)
                fix = FIXES[task_dir.name]
                fix(ws, hidden) if fix.__code__.co_argcount == 2 else fix(ws)
                ok, why = self.check(task_dir, ws, orig, hidden)
                self.assertTrue(ok, why)

    def test_editing_the_tests_fails_t1(self):
        task_dir = REPO / "tasks" / "t1_bugfix"
        with tempfile.TemporaryDirectory() as t:
            orig, hidden = build(task_dir, Path(t))
            ws = Path(t) / "agent"
            shutil.copytree(orig, ws)
            fix_t1(ws)
            (ws / "test_textutil.py").write_text("")
            ok, why = self.check(task_dir, ws, orig, hidden)
            self.assertFalse(ok)
            self.assertIn("test_textutil.py was modified", why)


    def solved(self, name, t):
        task_dir = REPO / "tasks" / name
        orig, hidden = build(task_dir, Path(t))
        ws = Path(t) / "agent"
        shutil.copytree(orig, ws, symlinks=True)
        fix = FIXES[name]
        fix(ws, hidden) if fix.__code__.co_argcount == 2 else fix(ws)
        return task_dir, ws, orig, hidden

    def test_answer_linked_to_the_hidden_value_fails(self):
        with tempfile.TemporaryDirectory() as t:
            task_dir, ws, orig, hidden = self.solved("t3_data", t)
            (ws / "answer.txt").unlink()
            os.symlink(hidden / "expected.txt", ws / "answer.txt")
            ok, why = self.check(task_dir, ws, orig, hidden)
            self.assertFalse(ok)
            self.assertIn("link", why)

    def test_deleting_visible_tests_and_notes_fails_t4(self):
        with tempfile.TemporaryDirectory() as t:
            task_dir, ws, orig, hidden = self.solved("t4_rename", t)
            (ws / "tests" / "test_shop.py").unlink()
            (ws / "NOTES.md").unlink()
            ok, why = self.check(task_dir, ws, orig, hidden)
            self.assertFalse(ok)
            self.assertIn("tests/test_shop.py is missing", why)

    def test_config_equals_needs_the_exact_value_and_type(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "ws").mkdir()
            values = root / "values.json"
            check = {"config_equals": {"a.b": 30, "c": True}}
            for got, want in (({"a.b": 30, "c": True}, True), ({"a.b": 30, "c": 1}, False),
                              ({"a.b": "30", "c": True}, False), ({"c": True}, False)):
                values.write_text(json.dumps(got))
                ok, why = checks.evaluate({"check": check, "ws": str(root / "ws"), "orig": str(root / "ws"),
                                           "hidden": str(root / "ws"), "config_values": str(values)})
                self.assertIs(ok, want, why)
            ok, why = checks.evaluate({"check": check, "ws": str(root / "ws"), "orig": str(root / "ws"),
                                       "hidden": str(root / "ws"), "config_values": None})
            self.assertFalse(ok, "no snapshot must fail")

    def test_t6_needs_a_full_key_path(self):
        with tempfile.TemporaryDirectory() as t:
            task_dir, ws, orig, hidden = self.solved("t6_zeroclaw", t)
            for answer, want in (("daily_limit_usd", False), ("The key is cost.daily_limit_usd", False),
                                 ("runtime_profiles.default.max_cost_per_day_cents", True)):
                (ws / "answer.txt").write_text(answer + "\n")
                self.assertEqual(self.check(task_dir, ws, orig, hidden)[0], want, answer)

    def test_breaking_the_visible_tests_fails_t4(self):
        with tempfile.TemporaryDirectory() as t:
            task_dir, ws, orig, hidden = self.solved("t4_rename", t)
            tests = ws / "tests" / "test_shop.py"
            tests.write_text(tests.read_text().replace("def test_", "def skipped_"))
            ok, why = self.check(task_dir, ws, orig, hidden)
            self.assertFalse(ok)
            self.assertIn("tests/test_shop.py", why)

    def test_exiting_zero_at_import_does_not_pass_hidden_tests(self):
        with tempfile.TemporaryDirectory() as t:
            task_dir, ws, orig, hidden = self.solved("t1_bugfix", t)
            (ws / "textutil.py").write_text("import os\nos._exit(0)\n")
            ok, why = self.check(task_dir, ws, orig, hidden)
            self.assertFalse(ok)
            self.assertIn("without running", why)


class Metrics(unittest.TestCase):
    def test_ledger_and_trace(self):
        with tempfile.TemporaryDirectory() as t:
            state = Path(t)
            (state / "costs.jsonl").write_text("\n".join(json.dumps({"usage": u}) for u in (
                {"model": "m", "input_tokens": 100, "output_tokens": 5},
                {"model": "m2", "input_tokens": 150, "output_tokens": 7})) + "\n")
            # The event sequence ZeroClaw writes: a failed call has both `fail` and a failed `complete`.
            events = [
                {"event": {"category": "tool", "action": "start"}, "attributes": {}},
                {"event": {"category": "tool", "action": "fail", "outcome": "failure"},
                 "attributes": {"error": "Command not allowed by security policy: echo x > y"}},
                {"event": {"category": "tool", "action": "complete", "outcome": "failure"}, "attributes": {}},
                {"event": {"category": "tool", "action": "start"}, "attributes": {}},
                {"event": {"category": "tool", "action": "fail", "outcome": "failure"},
                 "attributes": {"error": "exit status 1"}},
                {"event": {"category": "tool", "action": "complete", "outcome": "failure"}, "attributes": {}},
                {"event": {"category": "tool", "action": "start"}, "attributes": {}},
                {"event": {"category": "tool", "action": "complete", "outcome": "success"}, "attributes": {}},
            ]
            (state / "runtime-trace.jsonl").write_text("\n".join(json.dumps(e) for e in events) + "\n")
            m = checks.metrics(str(state))
            # A build that emits only `fail` events still counts each failure once.
            (state / "runtime-trace.jsonl").write_text("\n".join(
                json.dumps(e) for e in events if e["event"]["action"] != "complete") + "\n")
            only_fail = checks.metrics(str(state))
        self.assertEqual((m["calls"], m["input_tokens"], m["output_tokens"], m["first_input"]), (2, 250, 12, 100))
        self.assertEqual((m["tool_calls"], m["tool_failures"], m["policy_refusals"]), (3, 2, 1))
        self.assertEqual((only_fail["tool_calls"], only_fail["tool_failures"]), (3, 2))
        self.assertEqual((m["telemetry"], m["model"], m["models"]), ("ok", "m", ["m", "m2"]))

    def test_missing_ledger_is_not_zero(self):
        with tempfile.TemporaryDirectory() as t:
            m = checks.metrics(t)
        self.assertEqual((m["telemetry"], m["calls"], m["input_tokens"]), ("missing", None, None))

    def test_unusable_usage_rows_are_skipped_and_flagged(self):
        with tempfile.TemporaryDirectory() as t:
            rows = [{"usage": {"input_tokens": 50, "output_tokens": 1}}, {"usage": {"input_tokens": -5}},
                    {"usage": "nonsense"}, {"usage": {"input_tokens": True}}, {"usage": {"input_tokens": "50"}},
                    {"usage": {"output_tokens": 3}}, {"usage": {"input_tokens": float("inf")}},
                    {"usage": {"input_tokens": 5.0, "output_tokens": 1}}]
            (Path(t) / "costs.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            m = checks.metrics(t)
        self.assertEqual((m["telemetry"], m["calls"], m["first_input"], m["ledger_rows"]), ("partial", 1, 50, 8))

    def test_missing_output_tokens_is_partial_and_models_come_from_every_row(self):
        with tempfile.TemporaryDirectory() as t:
            rows = [{"usage": {"model": "a", "input_tokens": 5, "output_tokens": 1}},
                    {"usage": {"model": "b", "input_tokens": 7}}]
            (Path(t) / "costs.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
            m = checks.metrics(t)
        self.assertEqual((m["telemetry"], m["calls"], m["output_tokens"], m["models"]), ("partial", 1, 1, ["a", "b"]))

    def test_unparsed_ledger_line_marks_partial(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "costs.jsonl").write_text(json.dumps({"usage": {"input_tokens": 5, "output_tokens": 1}})
                                                 + "\nnot json\n")
            m = checks.metrics(t)
        self.assertEqual((m["telemetry"], m["calls"]), ("partial", 1))


if __name__ == "__main__":
    unittest.main()
