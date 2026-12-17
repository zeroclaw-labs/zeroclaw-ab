"""Offline tests for benchmark evidence and public log boundaries."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from ci import report


def fixture(suite="models", smoke=False):
    rounds = 1 if suite == "endurance" or smoke else 3
    manifest = dict(suite=suite, smoke=smoke, rounds=rounds, system="Darwin",
                    machine="arm64", python="3.12.1", binaries={
                        arm: dict(bytes=100, sha256=x * 64) for x, arm in zip("de", report.ARMS)})
    outcomes = {
        "models": ("busy", "accepted"),
        "resources": ("control_continued", "live_verified"),
        "listeners": ("prompt_interrupted", "live_verified"),
        "endurance": ("control_continued", "live_verified"),
    }.get(suite, ("ok", "ok"))
    rows = []
    for rnd in range(1, rounds + 1):
        for i, case in enumerate(report.measure.cases(suite, smoke)):
            for j, arm in enumerate(report.ARMS):
                rows.append(dict(arm=arm, round=rnd, position=j if (rnd+i) % 2 else 1-j,
                                 agents=case[0], siblings=case[1], initial=case[2],
                                 outcome=outcomes[j], samples={"Edit (ms)": [1, 2 + j, 4]}))
    metadata = dict(schema=1, run_id=42, attempt=1, measured_at="2026-01-01T00:00:00Z",
                    suite=suite, runner="macos-15", harness="c"*40, baseline="a"*40,
                    candidate="b"*40, metrics=report.measure.summarize(rows))
    return metadata, manifest, rows


class Packaging(unittest.TestCase):
    def test_all_suites_have_reproducible_bundles(self):
        for suite in report.SUITES:
            with self.subTest(suite=suite):
                fields = fixture(suite)
                output = report.bundle(*fields)
                self.assertEqual(output, report.bundle(*fields))
                self.assertEqual(set(output), set(report.LIMITS))

    def test_writes_only_allowlisted_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "bundle"
            meta, manifest, rows = fixture()
            env = {f"BENCH_{k.upper()}": meta[k]
                   for k in ("baseline", "candidate", "harness", "runner", "suite")}
            env.update(GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="1", GITHUB_STEP_SUMMARY=root/"step")
            (root / "metrics.json").write_text(json.dumps(meta["metrics"]))
            (root / "manifest.json").write_text(json.dumps(manifest))
            (root / "runs.jsonl").write_text("\n".join(map(json.dumps, rows)))
            (root / "summary.md").write_text("::warning::untrusted")
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                report.package(root, output, env)
            self.assertEqual(set(report.LIMITS), {p.name for p in output.iterdir()})
            self.assertEqual(captured.getvalue(), (root/"step").read_text())
            self.assertNotIn("untrusted", captured.getvalue())
            self.assertIn("2 | 3", captured.getvalue())
            with self.assertRaises(FileExistsError):
                report.package(root, output, env)
            (root / "runs.jsonl").unlink()
            (root / "runs.jsonl").symlink_to(root/"metrics.json")
            with self.assertRaises(ValueError):
                report.package(root, root/"other", env)

    def test_rejects_invalid_or_unpaired_measurements(self):
        for change in (
            lambda m, f, r: m.update(baseline="main"),
            lambda m, f, r: m.update(run_id=True),
            lambda m, f, r: m.update(attempt=2),
            lambda m, f, r: f.update(machine="/tmp/user"),
            lambda m, f, r: m["metrics"].update({"::warning::now": dict(baseline=1, candidate=2)}),
            lambda m, f, r: m["metrics"]["Edit (ms)"].update(candidate=float("inf")),
            lambda m, f, r: r[0].update(extra="raw log"),
            lambda m, f, r: r[1].update(outcome="busy"),
            lambda m, f, r: r[0].update(samples={"Edit (ms)": [float("nan")]}),
            lambda m, f, r: r[1].update(position=r[0]["position"]),
            lambda m, f, r: r.pop(),
            lambda m, f, r: m["metrics"]["Edit (ms)"].update(candidate=999),
        ):
            with self.subTest(change=change):
                fields = fixture()
                change(*fields)
                with self.assertRaises(ValueError):
                    report.bundle(*fields)

    def test_duplicate_input(self):
        with self.assertRaises(ValueError):
            report.loads(b'{"x":1,"x":2}')
