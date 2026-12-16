#!/usr/bin/env python3
"""Report only comparable phases of the two real daemon builds."""
from collections import Counter
from pathlib import Path
from statistics import median
import argparse
import math

import summarize


def quantile(data):
    values = sorted(data)
    return f"{median(values):.2f} / {values[math.ceil(.95 * len(values)) - 1]:.2f}"


def paired(root):
    old, control = summarize.load(root/"control")
    new, candidate = summarize.load(root/"candidate")
    summarize.require(old["control"] and not new["control"], "reversed inputs")
    for key in ("cpu", "platform", "cases", "rounds", "cycles", "writer", "delivery",
                "batches", "idle_seconds", "settle_seconds", "sources"):
        summarize.require(old[key] == new[key], f"unmatched {key}")
    summarize.require(old["binary_sha256"] != new["binary_sha256"], "same builds")
    for header, rows in ((old, control),(new,candidate)):
        summarize.render(header, rows)
        summarize.require(all(not r["force_kill"] for r in rows), "forced teardown")
    def identity(row):
        return row["round"],row["agents"],row["siblings"],row["initial"]
    a = {identity(r):r for r in control}
    b = {identity(r):r for r in candidate}
    summarize.require(a.keys()==b.keys() and all(a[k]["position"]!=b[k]["position"]
                                               for k in a), "unpaired cases")
    return old, new, [(a[k], b[k]) for k in sorted(a)]


def report(root):
    old,new,pairs = paired(root)
    control = [x for x,_ in pairs]
    candidate = [x for _,x in pairs]
    changes = [c for row in candidate for c in row["changes"]]
    results = ", ".join(f"{v} {k}" for k,v in sorted(Counter(r["outcome"] for r in control).items()))
    m = 1024 ** 2
    byte_difference = new["binary_bytes"] - old["binary_bytes"]
    lines = [
        "# Matched daemon results",
        "",
        f"{len(pairs)} paired starts with the {new['writer']} writer. The control recorded "
        f"{results}. The candidate completed {len(changes)} changes across {len(candidate)} "
        f"processes with {sum(r['agents'] for r in candidate)} held turns. "
        f"There were {sum(r['overlaps'] for r in candidate)} overlapping alias polls.",
        "",
        f"The release executable changed from {old['binary_bytes']:,} to {new['binary_bytes']:,} "
        f"bytes ({byte_difference:+,} bytes, {100*byte_difference/old['binary_bytes']:+.2f}%).",
        "",
        "## Comparable work before the first edit",
        "",
        "Each entry shows control → candidate medians. Ready is time to RPC and all initial polls. "
        "CPU is relative to one core at idle. A prompt batch includes every agent. "
        "Footprint and resident memory can overlap.",
        "",
        "| Agents | Ready ms | Idle CPU % | Idle MiB | Held MiB | Held RSS MiB | Held descriptors | Batch ms | CPU ms per agent |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for n in sorted({r["agents"] for r in candidate}):
        arms = [[r for r in rows if r["agents"]==n] for rows in (control,candidate)]
        def comparison(metric,scale=1):
            return " → ".join(f"{median(metric(r) for r in group)/scale:.3f}" for group in arms)
        lines.append("| " + " | ".join([
            str(n), comparison(lambda r:r["all_ready_ms"]),comparison(lambda r:r["idle"]["core_pct"]),
            comparison(lambda r:r["idle"]["footprint"],m),comparison(lambda r:r["holding"]["footprint"],m),
            comparison(lambda r:r["holding"]["rss"],m),comparison(lambda r:r["holding"]["fds"]),
            comparison(lambda r:median(x["wall_ms"] for x in r["before"])),
            comparison(lambda r:median(x["cpu_ms"] for x in r["before"]),n),
        ])+" |")
    lines.extend(["","## Candidate activation and recovery","",
                  "Median / nearest-rank p95 in milliseconds. Each group pools matching events. "
                  "The first start from zero can construct channel contexts for every enabled agent. "
                  "Warm starts include both later starts from zero and additions alongside siblings.","",
                  "| Phase | Events | Writer | Poll or close | Receipt | Daemon CPU |",
                  "|---|---:|---:|---:|---:|---:|"])
    for stage in ("Cold first", "Warm enable", "Disable"):
        group = []
        for row in candidate:
            for i,c in enumerate(row["changes"]):
                cold = not i and not row["siblings"] and not row["initial"]
                label = "Cold first" if cold else ("Warm enable" if c["enable"] else "Disable")
                if label == stage:
                    group.append(c)
        if not group:
            continue
        lines.append("| " + " | ".join([
            stage, str(len(group)),quantile(c["writer_ms"] for c in group),
            quantile(c["active_ms" if c["enable"] else "stopped_ms"] for c in group),
            quantile(c["receipt_ms"] for c in group),quantile(c["cost"]["cpu_ms"] for c in group),
        ])+" |")
    fd = [r["changes"][-1]["settled"]["fds"]-r["holding"]["fds"] for r in candidate]
    peak = max(r["final"]["peak_footprint"] for r in candidate)
    deliveries = [d["reply_ms"] for c in changes for d in c["deliveries"]]
    lines.extend(["", f"The candidate verified {len(deliveries)} post-edit /model replies. "
                  + (f"Median / p95 reply time was {quantile(deliveries)} ms. " if deliveries else "")
                  +f"The maximum lifetime footprint was {peak/m:.2f} MiB. "
                  f"The final settled descriptor change ranged from {min(fd):+} to {max(fd):+}.",
                  "", "Daemon shutdown time in ms, median / p95. This includes releasing the fixtures. "
                  f"Control {quantile(r['shutdown_ms'] for r in control)}. "
                  f"Candidate {quantile(r['shutdown_ms'] for r in candidate)}. "
                  "The control stops at its first interruption or refusal, so shutdown work differs.",
                  "", "The mock observes closure and status at approximately 10 ms intervals. "
                  "Local service and startup times are descriptive. No public-network or significance claim."])
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("root",type=Path)
    print(report(cmd.parse_args().root),end="")
