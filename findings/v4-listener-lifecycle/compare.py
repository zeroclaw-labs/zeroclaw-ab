#!/usr/bin/env python3
"""Compare matched controls with listener changes on the same machine."""
from contextlib import ExitStack
from datetime import datetime, timezone
import argparse
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import tempfile
from types import SimpleNamespace

import probe
import summarize


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("control", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("out", type=Path, help="new output directory")
    p.add_argument("--agents", nargs="+", type=int, default=[1, 16, 64])
    p.add_argument("--siblings", nargs="+", type=int, default=[0, 1, 2])
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--cycles", type=int, default=2)
    p.add_argument("--idle", type=float, default=2.0)
    p.add_argument("--batches", type=int, default=3)
    p.add_argument("--writer", choices=("rpc", "batch", "cli"), default="rpc")
    args = p.parse_args()
    cases = [(a, s, enabled) for a in args.agents for s in args.siblings for enabled in (False, True)]
    if len(set(cases)) != len(cases) or not all(1 <= a <= 64 and 0 <= s <= 63 for a,s,_ in cases):
        p.error("expected distinct cases with 1..64 agents, 0..63 siblings")
    if min(args.rounds,args.cycles,args.batches,args.idle) <= 0:
        p.error("positive rounds, cycles, batches and idle time required")
    if platform.system() != "Darwin":
        p.error("the process sampler requires macOS")
    programs = {"control":args.control.resolve(strict=True),
                "candidate":args.candidate.resolve(strict=True)}
    if probe.digest(programs["control"]) == probe.digest(programs["candidate"]):
        p.error("expected different control and candidate builds")
    args.out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(13258)
    startup = datetime.now(timezone.utc).isoformat(timespec="seconds")
    load = os.getloadavg()
    sources = {name:probe.digest(probe.HERE/name) for name in
               ("probe.py","compare.py","darwin_resources.c","daemon_resources.py")}
    metadata = {}
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        lib = Path(tmp)/"usage.dylib"
        subprocess.run(["clang","-O2","-Wall","-Wextra","-Werror","-dynamiclib",
                        probe.RESOURCE_DIR/"darwin_resources.c","-o",lib],check=True)
        sampler = probe.resources.Sampler(lib)
        outputs = {}
        for arm,binary in programs.items():
            folder = args.out/arm
            folder.mkdir()
            outputs[arm] = stack.enter_context((folder/"runs.jsonl").open("x"))
            metadata[arm] = dict(platform=platform.platform(), python=platform.python_version(),
                cpu=subprocess.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip(),
                binary_sha256=probe.digest(binary), binary_bytes=binary.stat().st_size,
                sources=sources, control=arm=="control", seed=13258, cases=cases[:],
                rounds=args.rounds, cycles=args.cycles, batches=args.batches, writer=args.writer,
                delivery=True, idle_seconds=args.idle, settle_seconds=.25,
                start=startup, load_start=load, cpu_unit_ns=sampler.scale)
        order = list(programs)
        completed = 0
        for rnd in range(1, args.rounds + 1):
            rng.shuffle(cases)
            for agents,siblings,enabled in cases:
                for position,arm in enumerate(order):
                    print(f"round={rnd} agents={agents} siblings={siblings} initial={enabled} {arm}",
                          flush=True)
                    cfg = SimpleNamespace(binary=programs[arm], control=arm=="control",
                        writer=args.writer, idle=args.idle, cycles=args.cycles, settle=.25,
                        batches=args.batches, delivery=True)
                    row = probe.run(cfg,sampler,agents,siblings,enabled)
                    row.update(round=rnd,position=position)
                    print(json.dumps(row,separators=(",",":")),file=outputs[arm],flush=True)
                    print("Observed",row["outcome"],flush=True)
                    if arm=="candidate":
                        probe.require(row["outcome"]=="live_verified","candidate lost continuity")
                    probe.require(not row["force_kill"],"daemon did not exit in the shutdown window")
                    completed += 1
                order.reverse()
    print("Completed",completed,"processes",flush=True)
    for arm,meta in metadata.items():
        folder = args.out/arm
        probe.require(meta["binary_sha256"]==probe.digest(programs[arm]),"binary changed")
        meta.update(end=datetime.now(timezone.utc).isoformat(timespec="seconds"), load_end=os.getloadavg())
        (folder/"run.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n")
        (folder/"SHA256SUMS").write_text("".join(f"{probe.digest(folder/name)}  {name}\n"
                                                 for name in ("run.json","runs.jsonl")))
        (folder/"summary.md").write_text(summarize.render(*summarize.load(folder)))


if __name__ == "__main__":
    main()
