"""Check the committed, synthetic listener matrices without opening a socket."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]/"findings/v4-listener-lifecycle"
sys.path.insert(0,str(ROOT))
try:
    import idle_report
    import paired_report
    import viewer
    from summarize import load, render
finally:
    sys.path.pop(0)


class SavedResults(unittest.TestCase):
    def test_matched_coverage_and_digests(self):
        digests = None
        for case, expected in [("rpc",54),("cli",6),("batch",6),("many",8)]:
            folder = ROOT/"results"/case
            old,new,pairs = paired_report.paired(folder)
            self.assertEqual(expected,len(pairs))
            self.assertEqual((folder/"summary.md").read_text(),paired_report.report(folder))
            observed = (old["binary_sha256"],new["binary_sha256"])
            if digests is None:
                digests = observed
            self.assertEqual(observed,digests)
            for arm in ("control","candidate"):
                meta,rows = load(folder/arm)
                self.assertEqual(render(meta,rows),(folder/arm/"summary.md").read_text())
                for key,digest in meta["sources"].items():
                    self.assertEqual(hashlib.sha256((ROOT/key).read_bytes()).hexdigest(),digest)
            for before,after in pairs:
                self.assertGreater(before["shutdown_ms"],0)
                self.assertGreater(after["shutdown_ms"],0)
                self.assertEqual(after["outcome"],"live_verified")
                self.assertEqual(after["overlaps"],0)
                self.assertEqual(len(after["changes"]),4)
                self.assertTrue(all(edit["outcomes"][-1]=="applied_live"
                                    for edit in after["changes"]))

    def test_soak_and_recovery(self):
        folder = ROOT/"results"
        meta,rows = load(folder/"soak")
        self.assertEqual((folder/"soak"/"summary.md").read_text(), render(meta,rows))
        self.assertEqual(meta["cycles"],20)
        self.assertEqual({r["initial"] for r in rows},{True,False})
        for row in rows:
            self.assertFalse(row["force_kill"])
            self.assertEqual(40,len(row["changes"]))
        self.assertEqual((folder/"recovery.txt").read_text().count("PASS"),3)
        self.assertIn(meta["binary_sha256"],(folder/"approval.txt").read_text())
        self.assertEqual((folder/"approval.txt").read_text().count("PASS held approval"),2)

    def test_last_stop_pairs_and_source(self):
        folder = ROOT/"results"/"empty"
        old,new,pairs = idle_report.observations(folder)
        self.assertEqual(len(pairs),36)
        self.assertEqual(old["binary_sha256"],load(ROOT/"results"/"rpc"/"candidate")[0]["binary_sha256"])
        self.assertEqual((folder/"summary.md").read_text(),idle_report.report(folder))
        for arm in ("control","candidate"):
            meta,rows = load(folder/arm)
            self.assertEqual(render(meta,rows),(folder/arm/"summary.md").read_text())
            for key,digest in meta["sources"].items():
                self.assertEqual(hashlib.sha256((ROOT/key).read_bytes()).hexdigest(),digest)
        for n in (1,16,64):
            for side in (0,1):
                rows = [p[side] for p in pairs if p[side]["agents"] == n and not p[side]["siblings"]]
                self.assertEqual(3,len(list(idle_report.transitions(rows,"first start"))))
                self.assertEqual(9,len(list(idle_report.transitions(rows,"restart"))))
        spec = json.loads((ROOT/"source.json").read_text())
        self.assertEqual(spec["teardown_experiment"]["patch_sha256"],
                         hashlib.sha256((ROOT/"teardown-experiment.patch").read_bytes()).hexdigest())
        self.assertNotEqual(spec["candidate"]["tree"],spec["teardown_experiment"]["tree"])
        self.assertIn(new["binary_sha256"],(folder/"recovery.txt").read_text())
        self.assertIn(new["binary_sha256"],(folder/"approval.txt").read_text())
        self.assertEqual(3,(folder/"recovery.txt").read_text().count("PASS"))
        self.assertEqual(2,(folder/"approval.txt").read_text().count("PASS held approval"))

    def test_repeated_teardown_and_slack_fixture(self):
        folder = ROOT/"results"/"empty-soak"
        meta,rows = load(folder)
        self.assertEqual(meta["cycles"],10)
        self.assertEqual(1,len(rows))
        self.assertFalse(rows[0]["force_kill"])
        self.assertEqual(meta["binary_sha256"],
                         load(ROOT/"results"/"empty"/"candidate")[0]["binary_sha256"])
        self.assertEqual((folder/"summary.md").read_text(),render(meta,rows))
        self.assertEqual(3,(ROOT/"results"/"slack.txt").read_text().count("slack_polling cycle="))

    def test_display_and_pinned_trees(self):
        spec=json.loads((ROOT/"source.json").read_text())
        self.assertNotEqual(spec["tree"],spec["candidate"]["tree"])
        self.assertEqual((ROOT/"results"/"comparison.html").read_text(),viewer.render(ROOT/"results"))
        self.assertEqual((ROOT/"results"/"overview.svg").read_text(),viewer.overview(ROOT/"results"))


if __name__=="__main__":
    unittest.main()
