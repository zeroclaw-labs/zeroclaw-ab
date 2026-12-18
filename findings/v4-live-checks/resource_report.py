#!/usr/bin/env python3
"""Summarize complete matrices of daemon and isolated allocation samples."""
import hashlib
import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

from daemon_resources import MATRIX

HERE = Path(__file__).resolve().parent
MIB = 1024 ** 2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(directory):
    meta = json.loads((directory / "run.json").read_text())
    return meta, [json.loads(line) for line in (directory / "runs.jsonl").read_text().splitlines()]


def table(header, body):
    def line(parts):
        return "| " + " | ".join(map(str,parts)) + " |"
    return "\n".join([line(header), line(["---:"] * len(header)), *(line(row) for row in body)])


def summarize_heap(meta, samples):
    groups = defaultdict(dict)
    for r in samples:
        key = (r["agents"], r["aliases"], r["round"])
        require(r["mode"] not in groups[key], "duplicate allocation sample")
        groups[key][r["mode"]] = r["stats"]
    grid = (1,16,64)
    require(set(groups) == set(itertools.product(grid,grid,range(1,meta["rounds"]+1))),
            "incomplete allocation matrix")
    result = []
    for n,m in itertools.product(grid,grid):
        values = []
        for i in range(1,meta["rounds"]+1):
            pair = groups[n,m,i]
            require(set(pair) == {"dynamic","paired"}, "missing allocation pair")
            d,p = pair["dynamic"],pair["paired"]
            require(d["policies"]["retained_bytes"] == p["policies"]["retained_bytes"],
                    "unequal policy fixtures")
            values.append((d["total_retained_bytes"],p["total_retained_bytes"],
                           p["total_retained_bytes"] - d["total_retained_bytes"],
                           p["policies"]["retained_bytes"],d["peer_read"]["allocation_calls"],
                           p["peer_read"]["allocation_calls"],d["update"]["peak_extra_bytes"],
                           p["update"]["peak_extra_bytes"]))
        result.append((n,m,*(f"{median(column):,.0f}" for column in zip(*values))))
    return ("# Isolated heap allocation\n\n"
            "Medians of paired runs, in requested Rust heap bytes except for allocation counts. "
            "Both modes use the same binary, installed policy bindings and grants. "
            "Only paired mode builds a table of resolved peers alongside the config. "
            "The delta excludes the fixed cost of fields present in both modes, allocator "
            "metadata and all daemon services. The read columns count calls for one allowed "
            "peer. The update columns show temporary extra bytes during clone and publication.\n\n"
            +table(["Agents","Aliases","Dynamic","Paired","Delta","Policies","Read allocs D",
                    "Read allocs P","Update peak D","Update peak P"],result)+"\n")


def daemon_groups(meta, samples):
    groups = defaultdict(dict)
    for row in samples:
        n,m = row["agents"],row["listeners"]
        require(row["provider_calls"] == 3*n and row["observed_listeners"] == m,
                "traffic mismatch")
        require(row["round"] not in groups[n,m], "duplicate scenario")
        for stage in ("configured","warmed","held","while_switched","final"):
            for name in ("footprint","rss","threads","fds","peak_footprint"):
                value = row[stage][name]
                require(value > 0 and math.isfinite(value), "invalid resource counter")
        require(row["final"]["peak_footprint"] >= row["held"]["footprint"],"invalid peak")
        groups[n,m][row["round"]] = row
    require(set(groups) == set(MATRIX) and all(
        set(g) == set(range(1,meta["rounds"]+1)) for g in groups.values()),
        "incomplete daemon matrix")
    return {k:list(g.values()) for k,g in groups.items()}


def med(group, stage, key=None):
    return median(r[stage][key] if key is not None else r[stage] for r in group)


def summarize_daemon(meta, samples):
    groups = daemon_groups(meta,samples)
    memory, tasks, edits = [],[],[]
    for n,m in MATRIX:
        group = groups[n,m]
        def mb(stage, key="footprint"):
            return f"{med(group,stage,key)/MIB:.2f}"
        def cpu(stage, count=1):
            return f"{med(group,stage,'cpu_ms')/count:.2f}"
        memory.append((n,m,mb("configured"),mb("before_prompts"),mb("warmed"),
                       mb("held"),mb("final","peak_footprint"),mb("warmed","rss"),mb("held","rss")))
        tasks.append((n,m,*(med(group,s,k) for k in ("threads","fds")
                             for s in ("warmed","held")),
                      f"{med(group,'warmed','core_pct'):.3f}%",cpu("next_turns",n),
                      f"{med(group,'disk_bytes')/MIB:.2f}"))
        edits.append((n,m,cpu("file_window"),cpu("switch"),f"{med(group,'switch','wall_ms'):.2f}",
                      cpu("five_edits",5),f"{med(group,'five_edits','wall_ms')/5:.2f}"))
    return ("# V4 draft daemon resources\n\n"
            f"Medians of {meta['rounds']} fresh processes per cell. Memory in MiB. "
            "The first five memory columns use macOS physical footprint. RSS is separate "
            "and can include shared pages. The peak covers startup through the last prompt.\n\n"
            +table(["Agents","Bots","Configured","Sessions open","Warm","Streaming","Peak",
                    "Warm RSS","Streaming RSS"],memory)
            +"\n\n## Process resources\n\n"
            "Warm CPU is a percentage of one core during a short idle interval. "
            "CPU per turn measures the final sequential round. Disk is logical file size "
            "in the temporary home before shutdown. Threads and descriptors are snapshots.\n\n"
            +table(["Agents","Bots","Warm threads","Streaming threads","Warm FDs","Streaming FDs",
                    "Warm CPU","CPU ms/turn","Disk MiB"],tasks)
            +"\n\n## Changes on the original RPC stream\n\n"
            "All times in ms. File CPU covers a fixed two-second window including idle work after "
            "atomic replacement. Model switching took place with every session streaming. "
            "The final two columns amortize five sequential pacing edits and two status calls. "
            "CPU is summed across daemon threads. Wall time includes local RPC.\n\n"
            +table(["Agents","Bots","File CPU","Model CPU","Model wall","Pacing CPU","Pacing wall"],edits)
            +"\n")


def write(directory, summarize):
    (directory/"summary.md").write_text(summarize(*rows(directory)))
    files = ["run.json","runs.jsonl","summary.md"]
    checks = [f"{hashlib.sha256((directory/name).read_bytes()).hexdigest()}  {name}\n"
              for name in files]
    (directory/"SHA256SUMS").write_text("".join(checks))


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    write(root/"heap-data",summarize_heap)
    write(root/"daemon-data",summarize_daemon)
