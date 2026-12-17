"""Offline dashboard tests using the same artifact format as the importer."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from ci import dashboard, report

if __package__:
    from .test_ci_report import fixture
else:
    from test_ci_report import fixture


class Dashboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.results = Path(tmp.name) / "results"
        self.results.mkdir()

    def add(self, job=42, suite="models", smoke=False):
        metadata, manifest, rows = fixture(suite, smoke)
        metadata["run_id"] = job
        folder = self.results / f"{job}-1"
        report.write_new(folder, report.bundle(metadata, manifest, rows))
        return folder

    def test_offline_page_matches_verified_studies(self):
        page = dashboard.render()
        self.assertEqual(page, (dashboard.ROOT / "docs/index.html").read_text())
        local = page.split('<section id="local">', 1)[1]
        for fragment in ("Apple M2 Pro", "216 edits", "1,458 agent turns", "50.8", "262.6", "71.70"):
            self.assertIn(fragment, local)

    def test_local_study_requires_exact_checksum(self):
        path = self.results / "runs.jsonl"
        path.write_bytes(b'{"n":1}\n')
        digest = sha256(path.read_bytes()).hexdigest()
        (path.parent / "SHA256SUMS").write_text(digest + "  runs.jsonl\n")
        self.assertEqual(dashboard.observations(path), [{"n": 1}])
        path.write_bytes(b'{"n":2}\n')
        with self.assertRaisesRegex(ValueError, "checksum"):
            dashboard.observations(path)

    def test_unrelated_sessions_are_private(self):
        (self.results / "task-20261217").mkdir()
        self.assertEqual(dashboard.history(self.results), [])
        self.assertIn("No hosted runs archived", dashboard.hosted([]))
        self.assertNotIn("<script>", dashboard.hosted([]))

    def test_order_filters_and_run_links(self):
        self.add(job=10, suite="permissions")
        self.add(job=15)
        runs = dashboard.history(self.results)
        self.assertEqual([r["run_id"] for r in runs], [15, 10])
        page = dashboard.hosted(runs)
        self.assertIn('data-suite="models" data-runner="macos-15"', page)
        self.assertIn("<option>permissions</option>", page)
        self.assertIn("actions/runs/15/attempts/1", page)
        self.assertIn("tree/main/results/10-1", page)
        self.assertIn("zeroclaw-ab/commit/" + "c" * 40, page)
        self.assertIn("zeroclaw/commit/" + "a" * 40, page)
        self.assertIn("<td>2</td><td>3</td>", page)

    def test_tampered_or_unapproved_evidence_refused(self):
        self.add(10).rename(self.results / "11-1")
        with self.assertRaisesRegex(ValueError, "wrong results folder"):
            dashboard.history(self.results)
        (self.results / "11-1").rename(self.results / "10-1")
        (self.results / "10-1/SHA256SUMS").write_text("stale")
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            dashboard.history(self.results)

    def test_smoke_inputs_and_symlinks_refused(self):
        folder = self.add(smoke=True)
        with self.assertRaisesRegex(ValueError, "provisional"):
            dashboard.history(self.results)
        link = folder / "runs.jsonl"
        link.unlink()
        link.symlink_to("report.json")
        with self.assertRaisesRegex(ValueError, "unsafe"):
            dashboard.history(self.results)

    def test_invalid_values_never_reach_rendering(self):
        path = self.add() / "report.json"
        metadata = json.loads(path.read_text())
        for mutation in (dict(harness="javascript:alert(1)"),
                         dict(metrics={'</td><script>': dict(baseline=1, candidate=2)}),
                         dict(metrics={"Time": dict(baseline=1, candidate=float("inf"))}),
                         dict(metrics={"Time": dict(baseline=float("nan"), candidate=2)})):
            with self.subTest(mutation=mutation):
                path.write_text(json.dumps({**metadata, **mutation}))
                with self.assertRaises(ValueError):
                    dashboard.history(self.results)
        self.assertIn("&lt;script&gt;", dashboard.table(("Metric",), [("<script>",)]))


if __name__ == "__main__":
    unittest.main()
