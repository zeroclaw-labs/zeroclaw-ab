#!/usr/bin/env python3
"""Run three interleaved arms of the local V4 check benchmark."""
import argparse
import hashlib
import itertools
import json
import os
import platform
import random
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import summarize

HERE = Path(__file__).resolve().parent
SIZES = (1, 16, 64)
ARMS = ("stock", "repeat", "optimized")
PAIRS = ("route_static:route_view", "acl_dynamic:acl_view", "acl_dynamic_deny:acl_view_deny")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_one(binary, n, batches, mode):
    # Child builds an ephemeral agent workspace. No grants or tools are exercised.
    with tempfile.TemporaryDirectory(prefix="zc-perf-") as tmp:
        env = {"HOME": tmp, "PATH": os.defpath}
        output = subprocess.check_output([binary, str(n), str(batches), str(mode)],
                                         cwd=tmp, env=env, text=True, timeout=120)
    rows = [json.loads(line) for line in output.splitlines()]
    if not rows or any(row["n"] != n or len(row["ns"]) != batches for row in rows):
        raise ValueError("unexpected probe output")
    return rows


def schedule(rounds, seed):
    rng = random.Random(seed)
    orders = list(itertools.permutations(ARMS))
    for i in range(rounds):
        if i % len(orders) == 0:
            rng.shuffle(orders)
        sizes = list(SIZES)
        rng.shuffle(sizes)
        for n in sizes:
            # Across a block each label occupies each position twice per size.
            yield i + 1, n, orders[(i + SIZES.index(n)) % len(orders)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bins", type=Path, help="directory from build.py")
    p.add_argument("out", type=Path, help="new directory for this run")
    p.add_argument("--rounds", type=int, default=12)
    p.add_argument("--batches", type=int, default=13)
    p.add_argument("--batch-us", type=int, default=2000)
    p.add_argument("--seed", type=int, default=13258)
    p.add_argument("--listeners", action="store_true", help="compare shared and child cancellation")
    args = p.parse_args()
    if args.rounds < 2 or args.batches < 1 or not 100 <= args.batch_us <= 100_000:
        p.error("require at least two rounds, one batch and 100..100000 microseconds")
    root = args.bins.resolve(strict=True)
    meta = json.loads((root / ("listener-build.json" if args.listeners else "build.json")).read_text())
    programs = {"stock": root/"stock", "optimized": root/"optimized", "repeat": root/"stock"}
    if args.listeners:
        programs = {arm: root/"listeners" for arm in ARMS}
    for arm in meta["programs"]:
        if sha(root/arm) != meta["programs"][arm]["sha256"]:
            raise ValueError(f"unexpected {arm} executable")
    for name, digest in meta["inputs"].items():
        if sha(HERE/name) != digest:
            raise ValueError(f"rebuild for changed input {name}")
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    now = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta.update(start=now(), python=platform.python_version(), load_start=os.getloadavg(),
                seed=args.seed, rounds=args.rounds, batches=args.batches, batch_us=args.batch_us)
    if args.listeners:
        meta.pop("batch_us")
        meta["modes"] = {"stock": "shared", "repeat": "shared", "optimized": "child"}
    for arm in ("stock", "optimized"):
        for n in SIZES:
            mode = meta["modes"][arm] if args.listeners else 500_000
            run_one(programs[arm], n, 2, mode)
    path = out/"runs.jsonl"
    with path.open("x") as stream:
        for rnd, n, order in schedule(args.rounds, args.seed):
            for position, arm in enumerate(order):
                mode = meta["modes"][arm] if args.listeners else args.batch_us * 1000
                rows = run_one(programs[arm], n, args.batches, mode)
                for row in rows:
                    row.update(round=rnd, arm=arm, position=position)
                    print(json.dumps(row, separators=(",", ":")), file=stream)
                stream.flush()
    meta.update(end=now(), load_end=os.getloadavg())
    (out/"run.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    with path.open() as stream:
        report = summarize.render(stream, () if args.listeners else PAIRS)
        if args.listeners:
            report = report.replace("# V4 live checks", "# Tokio listener simulation\n\n"
                                    "Stock and Repeat share one cancellation token. "
                                    "Optimized uses a child token per listener. "
                                    "These labels do not imply a winner.")
        (out/"summary.md").write_text(report + "\n")
    files = ("run.json", "runs.jsonl", "summary.md")
    (out/"SHA256SUMS").write_text("".join(f"{sha(out/f)}  {f}\n" for f in files))


if __name__ == "__main__":
    main()
