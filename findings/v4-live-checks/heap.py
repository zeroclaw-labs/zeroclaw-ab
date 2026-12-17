#!/usr/bin/env python3
"""Measure additional live peer-table allocation with equal registration inputs."""
import argparse
import itertools
import json
import os
import platform
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from run import HERE, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rounds", type=int, default=4)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("use at least one round")
    binary = args.binary.resolve(strict=True)
    args.out.mkdir(parents=True, exist_ok=False)
    metadata = dict(binary_sha256=sha(binary), platform=platform.platform(),
                    compiler=subprocess.check_output(["rustc", "+1.98.0", "-Vv"], text=True).strip(),
                    inputs={s:sha(HERE/s) for s in ("allocations.rs", "pair.patch", "policy.patch")},
                    rounds=args.rounds, start=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with (args.out/"runs.jsonl").open("x") as out:
        for rnd in range(1, args.rounds + 1):
            modes = ["dynamic", "paired"]
            if rnd % 2 == 0:
                modes.reverse()
            for n, aliases in itertools.product((1, 16, 64), repeat=2):
                for mode in modes:
                    with tempfile.TemporaryDirectory(prefix="zc-heap-", dir="/tmp") as home:
                        row = json.loads(subprocess.check_output(
                            [binary, str(n), str(aliases), mode], cwd=home,
                            env={"HOME":home, "PATH":os.defpath}, timeout=45, text=True))
                    if (row["agents"], row["aliases"], row["mode"]) != (n, aliases, mode):
                        raise ValueError("heap fixture mismatch")
                    row["round"] = rnd
                    print(json.dumps(row, separators=(",", ":")), file=out, flush=True)
    metadata["end"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (args.out/"run.json").write_text(json.dumps(metadata, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
