"""Exercise import with in-memory artifacts. No GitHub credentials required."""
import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ci import archive, report

if __package__:
    from .test_ci_report import fixture
else:
    from test_ci_report import fixture


class Import(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"results"
        self.run = dict(id=42, repository=dict(id=5, full_name=archive.REPO),
                        head_repository=dict(full_name=archive.REPO),
                        head_branch="master", head_sha="f"*40, event="workflow_dispatch",
                        conclusion="success", status="completed", path=archive.WORKFLOW,
                        run_attempt=1, display_title="Benchmark models " + "a"*40 + " " + "b"*40)
        self.item = dict(id=93, expired=False, name="benchmark-42-1",
                         workflow_run=dict(id=42, head_sha="f"*40, repository_id=5))
        self.files = report.bundle(*fixture())
        self.pack(self.files)
        mocked = patch.object(archive, "fetch", side_effect=self.fetch)
        self.mock = mocked.start()
        self.addCleanup(mocked.stop)

    def pack(self, files):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as bundle:
            for name, data in files.items():
                bundle.writestr(name, data)
        self.data = stream.getvalue()
        self.item.update(digest="sha256:" + hashlib.sha256(self.data).hexdigest(),
                         size_in_bytes=len(self.data))

    def fetch(self, endpoint, limit=None):
        if endpoint == "actions/runs/42":
            return json.dumps(self.run).encode()
        if endpoint == "actions/runs/42/artifacts?name=benchmark-42-1":
            return json.dumps(dict(total_count=1, artifacts=[self.item])).encode()
        self.assertEqual(endpoint, "actions/artifacts/93/zip")
        self.assertEqual(limit, len(self.data))
        return self.data

    def test_import_once(self):
        dest = archive.archive(42, self.root)
        self.assertEqual(dest, self.root/"42-1")
        self.assertEqual({p.name: p.read_bytes() for p in dest.iterdir()}, self.files)
        with self.assertRaises(ValueError):
            archive.archive(42, self.root)
        self.assertEqual(self.mock.call_count, 3)

    def test_wrong_origin_ref_event_attempt_or_job(self):
        for key, value in dict(head_branch="topic", run_attempt=2, event="push", id=43,
                               conclusion="failure", path="other.yml", status="in_progress",
                               repository={"id": 5, "full_name": "example/other"},
                               head_repository={"full_name": "example/fork"},
                               display_title="changed inputs").items():
            with self.subTest(key=key), patch.dict(self.run, {key: value}):
                with self.assertRaises(ValueError):
                    archive.archive(42, self.root)
                self.assertFalse(self.root.exists())

    def test_wrong_artifact(self):
        for key, value in dict(name="unknown", expired=True, size_in_bytes=10**12,
                               digest="sha256:" + "1"*64, id="../1").items():
            with self.subTest(key=key), patch.dict(self.item, {key: value}):
                with self.assertRaises(ValueError):
                    archive.archive(42, self.root)
        with patch.dict(self.item["workflow_run"], {"head_sha": "9"*40}):
            with self.assertRaises(ValueError):
                archive.archive(42, self.root)

    def test_unsafe_member_smoke_and_mismatched_checksums(self):
        symlink = zipfile.ZipInfo("summary.md")
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        for name, data in [("../summary.md", b"x"), (symlink, b"dest"),
                           ("summary.md", b"x"*65537), ("summary.md", b"tampered"),
                           ("SHA256SUMS", b"wrong")]:
            with self.subTest(name=name):
                files = self.files.copy()
                files.pop(name if name == "SHA256SUMS" else "summary.md")
                files[name] = data
                self.pack(files)
                with self.assertRaises(ValueError):
                    archive.archive(42, self.root)
        self.pack(report.bundle(*fixture(smoke=True)))
        with self.assertRaises(ValueError):
            archive.archive(42, self.root)
        self.assertFalse(self.root.exists())

    def test_symlinked_results_directory(self):
        self.root.symlink_to(self.root.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            archive.archive(42, self.root)
        self.mock.assert_not_called()
