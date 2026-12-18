#!/usr/bin/env python3
"""Import one reviewed ZeroClaw benchmark run. Never execute files from an artifact."""
import argparse
import hashlib
import io
from pathlib import Path
import stat
import subprocess
import sys
import zipfile

if __package__:
    from . import report
else:
    import report

REPO = "zeroclaw-labs/zeroclaw"
WORKFLOW = ".github/workflows/benchmark.yml"
RESULTS = Path(__file__).resolve().parents[1] / "results"
ZIP_LIMIT = sum(report.LIMITS.values()) + 65536
require = report.require


def fetch(endpoint, limit=1024**2):
    # Fixed host and repository. The only caller-supplied path components
    # are validated integer IDs. Never follow an API URL from the archive.
    cmd = ["gh", "api", "--hostname", "github.com", f"repos/{REPO}/{endpoint}"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as process:
        data = process.stdout.read(limit + 1)
        if len(data) > limit:
            process.kill()
            raise ValueError("oversize GitHub response")
        require(process.wait() == 0, "GitHub request failed")
    return data


def verified_files(data, run):
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(len(archive.infolist()) == len(report.LIMITS), "wrong artifact member count")
        for info in archive.infolist():
            name = info.filename
            require(name == info.orig_filename and name in report.LIMITS and name not in files,
                    "unexpected or duplicate ZIP entry")
            require(stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                    and not info.is_dir() and not info.flag_bits & 1
                    and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and 0 < info.file_size <= report.LIMITS[name], "unsafe ZIP entry")
            files[name] = archive.read(info)
    metadata = report.loads(files["report.json"])
    manifest = report.loads(files["manifest.json"])
    rows = [report.loads(line) for line in files["runs.jsonl"].splitlines()]
    # Reconstruct every file, including Markdown, from bounded JSON. This
    # rejects unexpected text, stale checksums and inconsistent aggregates.
    expected = report.bundle(metadata, manifest, rows)
    require(not manifest["smoke"] and files == expected, "invalid public evidence")
    title = f"Benchmark {metadata['suite']} {metadata['baseline']} {metadata['candidate']}"
    require(metadata["run_id"] == run["id"] and run["display_title"] == title,
            "report does not match run inputs")
    return expected


def archive(run_id, root=RESULTS):
    require(report.integer(run_id), "expected a positive run ID")
    dest = root / f"{run_id}-1"
    require(not root.is_symlink() and not dest.is_symlink() and not dest.exists(),
            "unsafe or existing destination")
    path = f"actions/runs/{run_id}"
    run = report.loads(fetch(path))
    require(run["id"] == run_id and run["event"] == "workflow_dispatch"
            and report.matches(run["head_sha"], "[a-f0-9]{40}")
            and run["head_branch"] == "master" and run["path"] == WORKFLOW
            and run["status"] == "completed" and run["conclusion"] == "success"
            and report.integer(run["run_attempt"], 1, 1)
            and report.integer(run["repository"]["id"]) and run["repository"]["full_name"] == REPO
            and run["head_repository"]["full_name"] == REPO,
            "expected a successful first-attempt benchmark dispatch on upstream master")

    name = f"benchmark-{run_id}-1"
    listing = report.loads(fetch(f"{path}/artifacts?name={name}"))
    require(listing["total_count"] == len(listing["artifacts"]) == 1, "expected one artifact")
    item = listing["artifacts"][0]
    origin = item["workflow_run"]
    require(item["name"] == name and item["expired"] is False and report.integer(item["id"])
            and origin["id"] == run_id and origin["head_sha"] == run["head_sha"]
            and origin["repository_id"] == run["repository"]["id"], "unexpected artifact origin")
    size = item["size_in_bytes"]
    require(report.integer(size, 1, ZIP_LIMIT), "oversize artifact")
    data = fetch(f"actions/artifacts/{item['id']}/zip", size)
    require(len(data) == size and item["digest"] == "sha256:" + hashlib.sha256(data).hexdigest(),
            "artifact digest or size mismatch")
    files = verified_files(data, run)
    root.mkdir(exist_ok=True)
    report.write_new(dest, files)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", type=int)
    args = parser.parse_args()
    try:
        directory = archive(args.run_id)
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        sys.exit(f"Import refused ({type(exc).__name__}). Check the GitHub run and artifact.")
    print(f"Review results/{directory.name}, then run python3 -B ci/dashboard.py.")
