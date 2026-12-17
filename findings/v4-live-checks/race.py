#!/usr/bin/env python3
"""Time four readers racing a publisher at two read/edit ratios."""
import argparse
import random
import json
import os
import subprocess
from datetime import datetime, timezone
from statistics import median

from pathlib import Path
from run import HERE, sha
from summarize import change

ARMS = ("stock", "repeat", "view", "paired", "pinned")


def orders():
    # Three blocks of all rotations and their reversals. Each arm occupies
    # each position six times, and every directed adjacent pair occurs equally.
    rng = random.Random(13258)
    result = []
    for _ in range(3):
        arms = list(ARMS)
        rng.shuffle(arms)
        block = []
        for offset in range(5):
            row = tuple(arms[(offset + i) % 5] for i in (0, 1, 4, 2, 3))
            block.extend([row, row[::-1]])
        rng.shuffle(block)
        result.extend(block)
    return enumerate(result, 1)


def report(rows):
    lines = ["# Four concurrent readers, 16 aliases",
             "", "Times in µs. Read percentiles are medians of per-process percentiles of "
             "individual reads. Edit and cycle times are medians of process medians. "
             "Intervals resample 30 paired rounds. Every prepared view rebuilds every "
             "list on every write. Paired holds one read lock while matching. Pinned "
             "releases it before matching the same list.", "",
             "| Reads per edit | Metric | Resolve | Repeat | Two locks | Paired | Pinned | Repeat change | Two locks change | Paired change | Pinned change |",
             "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for calls in (4, 256):
        for key in ("read_p50_ns", "read_p95_ns", "read_p99_ns", "edit_ns", "cycle_ns"):
            def group(arm):
                result = {row["round"]: (row[key] if isinstance(row[key], list) else [row[key]])
                          for row in rows if row["reads_per_thread"] == calls and row["arm"] == arm}
                if set(result) != set(range(1, 31)):
                    raise ValueError("incomplete run")
                return result
            before, repeat, view, paired, pinned = map(group, ARMS)
            times = " | ".join(f"{median(map(median, d.values())) / 1000:.3f}"
                               for d in (before, repeat, view, paired, pinned))
            lines.append(f"| {calls * 4} | {key.removesuffix('_ns')} | {times} | "
                         f"{change(before, repeat)} | {change(before, view)} | "
                         f"{change(before, paired)} | {change(before, pinned)} |")
    return "\n".join(lines)+"\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bins", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    root = args.bins.resolve(strict=True)
    binary = root/"contention"
    data = json.loads((root/"race-build.json").read_text())
    if sha(binary) != data["programs"]["contention"]["sha256"] or any(
            sha(HERE/name) != digest for name, digest in data["inputs"].items()):
        p.error("inputs changed, rebuild")
    args.out.mkdir(parents=True, exist_ok=False)
    data.update(seed=13258, load_start=os.getloadavg(), rounds=30,
                start=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    rows = []
    with (args.out/"runs.jsonl").open("x") as out:
        for rnd, order in orders():
            for calls in ((4, 256) if rnd % 2 else (256, 4)):
                for i, arm in enumerate(order):
                    mode = "dynamic" if arm in ("stock", "repeat") else arm
                    row = json.loads(subprocess.check_output(
                        [binary, "16", str(calls), mode], timeout=60, text=True))
                    if (row["reads_per_thread"] != calls or row["n"] != 16 or row["readers"] != 4
                            or len(row["edit_ns"]) != 80 or len(row["cycle_ns"]) != 80):
                        raise ValueError("unexpected contention fixture")
                    row.update(round=rnd, position=i, arm=arm, mode=mode)
                    rows.append(row)
                    print(json.dumps(row, separators=(",", ":")), file=out, flush=True)
    data.update(load_end=os.getloadavg(), end=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    (args.out/"run.json").write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
    (args.out/"summary.md").write_text(report(rows))
    files = ["runs.jsonl", "run.json", "summary.md"]
    (args.out/"SHA256SUMS").write_text("".join(f"{sha(args.out/f)}  {f}\n" for f in files))


if __name__ == "__main__":
    main()
