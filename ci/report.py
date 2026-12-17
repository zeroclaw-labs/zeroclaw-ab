#!/usr/bin/env python3
"""Publish a small, allowlisted evidence bundle from a matched benchmark run."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

if __package__:
    from . import measure
else:
    import measure

SUITES = ("models", "resources", "listeners", "endurance", "size", "permissions")
RUNNERS = {"macos-15": "Darwin", "ubuntu-24.04": "Linux"}
ARMS = measure.ARMS
LABEL = r"[A-Za-z0-9][A-Za-z0-9_ ()/%.,:+-]{0,99}"
LIMITS = {
    "report.json": 64 * 1024, "manifest.json": 8192, "runs.jsonl": 8 * 1024**2,
    "summary.md": 64 * 1024, "SHA256SUMS": 1024,
}
UTC = "%Y-%m-%dT%H:%M:%SZ"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def loads(data):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result

    return json.loads(data.decode("utf-8"), object_pairs_hook=unique)


def record(obj, fields):
    require(isinstance(obj, dict) and obj.keys() == set(fields), "unexpected record fields")


def matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def integer(value, lo=1, hi=2**63-1):
    return type(value) is int and lo <= value <= hi


def number(value):
    if type(value) is int:
        return -(2**63) <= value < 2**63
    return type(value) is float and math.isfinite(value)


def validate(report, manifest, rows):
    record(report, ("schema", "suite", *ARMS, "harness", "run_id", "attempt", "runner",
                    "measured_at", "metrics"))
    require(integer(report["schema"], 1, 1) and integer(report["run_id"])
            and integer(report["attempt"], 1, 1), "wrong schema, run or attempt")
    require(report["suite"] in SUITES and report["runner"] in RUNNERS, "unknown suite or runner")
    for key in (*ARMS, "harness"):
        require(matches(report[key], "[a-f0-9]{40}"), "expected an immutable revision")
    require(report["baseline"] != report["candidate"], "same revisions")
    stamp = report["measured_at"]
    require(datetime.strptime(stamp, UTC).strftime(UTC) == stamp, "invalid timestamp")
    metrics = report["metrics"]
    require(isinstance(metrics, dict) and 1 <= len(metrics) <= 100, "invalid metrics")
    for label, pair in metrics.items():
        require(matches(label, LABEL), "invalid metric label")
        record(pair, ARMS)
        require(all(x is None or number(x) for x in pair.values())
                and any(x is not None for x in pair.values()), "invalid metric value")

    record(manifest, ("suite", "smoke", "rounds", "system", "machine", "python", "binaries"))
    require(manifest["suite"] == report["suite"] and type(manifest["smoke"]) is bool
            and integer(manifest["rounds"], 1, 100), "invalid measurement settings")
    require(manifest["system"] == RUNNERS[report["runner"]]
            and manifest["machine"] in ("arm64", "x86_64", "aarch64")
            and matches(manifest["python"], r"[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,3}"),
            "invalid measurement platform")
    record(manifest["binaries"], ARMS)
    for binary in manifest["binaries"].values():
        record(binary, ("bytes", "sha256"))
        require(integer(binary["bytes"]) and matches(binary["sha256"], "[a-f0-9]{64}"),
                "invalid binary fingerprint")

    require(0 < len(rows) <= 2048, "invalid number of observations")
    suite = report["suite"]
    expected = {("baseline", "ok"), ("candidate", "ok")}
    if suite == "models":
        expected = {("baseline", "busy"), ("baseline", "accepted"), ("candidate", "accepted")}
    if suite in measure.MAC_SUITES:
        require(manifest["system"] == "Darwin", "resource sampler requires macOS")
        expected = {("baseline", "control_continued"), ("candidate", "live_verified")}
        if suite != "resources":
            expected.update(("baseline", outcome) for outcome in measure.INTERRUPTIONS)
    rounds = 1 if suite == "endurance" or manifest["smoke"] else 3
    require(manifest["rounds"] == rounds, "wrong round count")
    pending = {(rnd, *case, arm, pos) for rnd in range(1, rounds + 1)
               for i, case in enumerate(measure.cases(suite, manifest["smoke"]))
               for pos, arm in enumerate(ARMS if (rnd+i) % 2 else ARMS[::-1])}
    for row in rows:
        record(row, ("arm", "round", "position", "agents", "siblings", "initial", "outcome", "samples"))
        require((row["arm"], row["outcome"]) in expected
                and integer(row["position"], 0, 1) and integer(row["agents"], 0, 64)
                and integer(row["siblings"], 0, 64) and type(row["initial"]) is bool
                and integer(row["round"], 1, manifest["rounds"]), "invalid observation")
        samples = row["samples"]
        require(isinstance(samples, dict) and 1 <= len(samples) <= 100
                and all(matches(k, LABEL) for k in samples), "unknown sample")
        for values in samples.values():
            require(isinstance(values, list) and len(values) <= 1024
                    and all(number(value) for value in values), "invalid samples")
        case = tuple(row[k] for k in ("round", "agents", "siblings", "initial", "arm", "position"))
        require(case in pending, "unexpected observation")
        pending.remove(case)
    require(not pending, "incomplete benchmark matrix")
    require(measure.summarize(rows) == metrics, "metrics do not match raw observations")


def summary(report, manifest):
    run = report["run_id"]
    rows = [f"## ZeroClaw {report['suite']} on {report['runner']}",
            "", f"[Run {run}](https://github.com/zeroclaw-labs/zeroclaw/actions/runs/{run}/attempts/1)"
                f" · {report['measured_at']}",
            "", f"- Baseline `{report['baseline']}`",
            f"- Candidate `{report['candidate']}`", f"- Harness `{report['harness']}`",
            "", f"{manifest['rounds']} round(s) · {manifest['machine']} · Python {manifest['python']}",
            "", "Timings use the median of process medians. A dash means no observation.",
            "", "| Metric | Baseline | Candidate |", "| --- | ---: | ---: |"]
    for label, pair in sorted(report["metrics"].items()):
        a, b = ("—" if pair[k] is None else format(pair[k], ".8g") for k in ARMS)
        rows.append(f"| `{label}` | {a} | {b} |")
    return "\n".join(rows) + "\n"


def bundle(report, manifest, rows):
    validate(report, manifest, rows)

    def encode(obj):
        return (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode()

    files = {"report.json": encode(report), "manifest.json": encode(manifest),
             "runs.jsonl": b"".join(map(encode, rows)),
             "summary.md": summary(report, manifest).encode()}
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(files[name]).hexdigest()}  {name}\n"
                                   for name in sorted(files)).encode()
    require(all(len(data) <= LIMITS[name] for name, data in files.items()), "bundle too large")
    return files


def write_new(folder, files):
    folder.mkdir(exist_ok=False)
    for name, data in files.items():
        with (folder / name).open("xb") as stream:
            stream.write(data)


def package(source, destination, env):
    require(not source.is_symlink() and source.is_dir(), "expected a regular input directory")

    def read(name, limit):
        path = source / name
        require(not path.is_symlink() and path.is_file() and path.stat().st_size <= limit,
                "expected a bounded regular input")
        return path.read_bytes()

    report = dict(schema=1, measured_at=datetime.now(timezone.utc).strftime(UTC),
                  suite=env["BENCH_SUITE"], runner=env["BENCH_RUNNER"],
                  baseline=env["BENCH_BASELINE"], candidate=env["BENCH_CANDIDATE"],
                  harness=env["BENCH_HARNESS"], run_id=int(env["GITHUB_RUN_ID"]),
                  attempt=int(env["GITHUB_RUN_ATTEMPT"]),
                  metrics=loads(read("metrics.json", LIMITS["report.json"])))
    manifest = loads(read("manifest.json", LIMITS["manifest.json"]))
    rows = [loads(line) for line in read("runs.jsonl", LIMITS["runs.jsonl"]).splitlines()]
    files = bundle(report, manifest, rows)
    require(manifest["smoke"] is False, "do not publish a smoke test")
    write_new(destination, files)
    table = files["summary.md"].decode()
    print(table, end="")
    if env.get("GITHUB_STEP_SUMMARY"):
        with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as step:
            step.write(table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        package(args.input, args.output, os.environ)
    except Exception as exc:
        # Do not echo paths, parser input or output from a measured binary.
        sys.exit(f"Evidence packaging failed ({type(exc).__name__}).")
