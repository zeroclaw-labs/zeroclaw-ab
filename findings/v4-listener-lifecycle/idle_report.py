#!/usr/bin/env python3
"""Measure the cost of retaining or rebuilding the final listener's dispatcher."""
import argparse
from pathlib import Path
from statistics import median

from paired_report import paired, quantile
from summarize import require


def observations(root):
    old, new, pairs = paired(root)
    for left, right in pairs:
        require(left["outcome"] == "control_continued", "retained run interrupted")
        require(right["outcome"] == "live_verified", "teardown interrupted")
        for r in (left, right):
            require(r["exit_code"] is None and not r["overlaps"], "lost continuity")
            require(r["provider_calls"] == r["agents"] * (2 + old["batches"] * 2),
                    "unexpected provider count")
            require(len(r["after"]) == old["batches"] and r["disk_enabled"] == r["initial"],
                    "incomplete cycle")
            require([c["enable"] for c in r["changes"]] ==
                    [not r["initial"], r["initial"]] * old["cycles"], "wrong edits")
            for edit in r["changes"]:
                require(edit["outcomes"] in (["pending", "applied_live"], ["applied_live"]),
                        "missing receipt")
                require(len(edit["deliveries"]) == min(2,r["siblings"]) + int(edit["enable"]),
                        "missing reply")
    return old, new, pairs


def remainder(row, key):
    return row["changes"][-1]["settled"][key] - row["holding"][key]


def transitions(rows, phase):
    for r in rows:
        for i, change in enumerate(r["changes"]):
            if not change["enable"]:
                kind = "stop"
            elif i == 0 and not r["initial"] and not r["siblings"]:
                kind = "first start"
            else:
                kind = "restart" if not r["siblings"] else "add beside sibling"
            if kind == phase:
                yield change


def report(root):
    old, new, pairs = observations(root)
    counts = sorted({r["agents"] for r, _ in pairs})
    arms = ("Retain", "Teardown")
    lines = [
        "# What happens when the last bot stops?",
        "",
        "Retain is the listener draft. Teardown is a rejected experiment that drops the whole "
        "channel dispatcher and rebuilds it on the next start. Both arms include the same CLI changes.",
        "",
        f"{len(pairs)} matched process pairs, {sum(len(r['changes']) for r,_ in pairs)} edits "
        f"and {sum(r['agents'] for r,_ in pairs)} held RPC turns per arm. "
        f"Release executables were {old['binary_bytes']:,} and {new['binary_bytes']:,} bytes. "
        "Neither arm lost a held turn or overlapped polls. These probes do not test in-memory "
        "channel history or continuity of channel policy counters.",
        "",
        "## Starting and ending with zero listeners",
        "",
        f"Each value is the median of {new['rounds']} per-process differences after "
        f"{new['cycles']} complete on/off cycles. We compare the last settled snapshot "
        "with the same process holding the original RPC streams before first activation. "
        "RSS and physical footprint overlap. CPU is summed across the measured edits in each run.",
        "",
        "| Agents | Build | Δ open FDs | Δ footprint MiB | Δ RSS MiB | Δ threads | Edit CPU ms |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for n in counts:
        for side, arm in enumerate(arms):
            group = [p[side] for p in pairs if p[side]["agents"] == n
                     and not p[side]["initial"] and not p[side]["siblings"]]
            def delta(key):
                return median(remainder(r,key) for r in group)
            cpu = median(sum(c["cost"]["cpu_ms"] for c in r["changes"]) for r in group)
            lines.append(f"| {n} | {arm} | {delta('fds'):+g} | {delta('footprint')/2**20:+.2f} "
                         f"| {delta('rss')/2**20:+.2f} | {delta('threads'):+g} | {cpu:.2f} |")
    lines.extend([
        "",
        "## Timings under load",
        "",
        "Median / nearest-rank p95 in milliseconds. The first start is the first edit of an "
        "empty daemon. A restart follows an observed stop, including runs that began with the "
        "bot enabled. Wire time ends at the first long poll or observed connection close. "
        "Receipt time includes confirmation. The sibling group keeps a second listener active. "
        "With three first starts per size the p95 is the maximum.",
        "",
        "| Agents | Siblings | Edit | Build | Count | Wire | Receipt | CPU |",
        "|---:|---:|---|---|---:|---:|---:|---:|",
    ])
    for n in counts:
        for siblings in (0, 1):
            group = [p for p in pairs if p[0]["agents"] == n and p[0]["siblings"] == siblings]
            for phase in ("first start","restart","add beside sibling","stop"):
                for side, arm in enumerate(arms):
                    edits = list(transitions([p[side] for p in group],phase))
                    if not edits:
                        continue
                    key = "stopped_ms" if phase == "stop" else "active_ms"
                    wire = quantile([e[key] for e in edits])
                    receipt = quantile([e["receipt_ms"] for e in edits])
                    cpu = quantile([e["cost"]["cpu_ms"] for e in edits])
                    lines.append(f"| {n} | {siblings} | {phase} | {arm} | {len(edits)} | "
                                 f"{wire} | {receipt} | {cpu} |")
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(report(parser.parse_args().folder), end="")
