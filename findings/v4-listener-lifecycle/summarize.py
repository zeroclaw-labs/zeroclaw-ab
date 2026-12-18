#!/usr/bin/env python3
"""Verify one completed matrix and print a Markdown report to stdout."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def load(folder):
    rows = (folder/"runs.jsonl").read_bytes()
    metadata = (folder/"run.json").read_bytes()
    expected = {name:hashlib.sha256(data).hexdigest() for name,data in
                [("run.json",metadata), ("runs.jsonl",rows)]}
    checksums = dict(line.split()[::-1] for line in (folder/"SHA256SUMS").read_text().splitlines())
    require(checksums == expected, "input checksum mismatch")
    return json.loads(metadata), [json.loads(line) for line in rows.splitlines()]


def render(meta, rows):
    groups = defaultdict(list)
    for r in rows:
        n = r["agents"]
        key = n, r["siblings"], r["initial"]
        groups[key].append(r)
        require(len(r["before"]) == meta["batches"], "missing steady-state timings")
        if meta["control"]:
            require(r["outcome"] != "live_verified", "control claims live adoption")
            continue
        require(r["outcome"] == "live_verified" and r["exit_code"] is None and not r["overlaps"],
                "incomplete live observation")
        require(r["provider_calls"] == n * (2 + meta["batches"] * 2), "wrong provider count")
        require(len(r["after"]) == meta["batches"], "missing follow-up timings")
        require(r["disk_enabled"] == r["initial"], "final state differs")
        require([c["enable"] for c in r["changes"]] ==
                [not r["initial"], r["initial"]] * meta["cycles"], "edit sequence differs")
        for c in r["changes"]:
            require(c["outcomes"] in (["applied_live"], ["pending", "applied_live"]),
                    "missing application receipt")
            require(c["active_ms" if c["enable"] else "stopped_ms"] >= 0, "invalid observation time")
            count = min(2,r["siblings"]) + int(c["enable"]) if meta["delivery"] else 0
            require(len(c["deliveries"]) == count, "missing model query")
    require(set(groups) == {tuple(case) for case in meta["cases"]}, "unexpected case matrix")
    for group in groups.values():
        require(sorted(row["round"] for row in group) == list(range(1, meta["rounds"]+1)),
                "missing or duplicate process")

    def cell(values, scale=1):
        return f"{median(values)/scale:.2f}"

    def time_cell(values):
        ordered = sorted(values)
        return f"{median(ordered):.2f} / {ordered[math.ceil(.95*len(ordered))-1]:.2f}"

    def table(cols, data):
        def line(cells):
            return "| " + " | ".join(map(str,cells)) + " |"
        return "\n".join([line(cols),line(["---"]*len(cols)),*map(line,data)])

    metrics, transitions, memory, control = [], [], [], []
    mib = 2**20
    for (agents,siblings,enabled),group in sorted(groups.items()):
        tags = [agents, siblings, "on" if enabled else "off"]
        metrics.append(tags + [
            cell([r["all_ready_ms"] for r in group]),
            cell([r["idle"]["core_pct"] for r in group]),
            cell([r["idle"]["footprint"] for r in group],mib),
            cell([r["idle"]["rss"] for r in group],mib),
            cell([r["idle"]["fds"] for r in group]),
            time_cell([x["wall_ms"] for r in group for x in r["before"]]),
            time_cell([x["wall_ms"] for r in group for x in r["after"]])
            if not meta["control"] else "—",
        ])
        if meta["control"]:
            results = Counter(r["outcome"] for r in group)
            observed = [r["interruption_ms"] for r in group if "interruption_ms" in r]
            control.append(tags + [
                ", ".join(f"{v} × {k}" for k,v in sorted(results.items())),
                cell(observed) if observed else "—",
                sum(r["initial"] != r["disk_enabled"] for r in group),
                sum(any(e["event"] == "end" and e["alias"] != "bot0" for e in r["poll_events"])
                    for r in group),
            ])
            continue
        for action in (True,False):
            events = [c for r in group for c in r["changes"] if c["enable"] == action]
            wire = "active_ms" if action else "stopped_ms"
            replies = [x["reply_ms"] for c in events for x in c["deliveries"]]
            transitions.append(tags + ["enable" if action else "disable", len(events),
                time_cell([c["writer_ms"] for c in events]),
                time_cell([c["receipt_ms"] for c in events]),
                time_cell([c[wire] for c in events]),
                cell([c["cost"]["cpu_ms"] for c in events]),
                time_cell(replies) if replies else "—"])
        memory.append(tags + [
            cell([row["holding"]["footprint"] for row in group],mib),
            cell([row["changes"][-1]["settled"]["footprint"] for row in group],mib),
            cell([row["changes"][-1]["settled"]["fds"] - row["holding"]["fds"] for row in group]),
            cell([row["final"]["peak_footprint"] for row in group],mib)])
    first = ["Agents","Siblings","Initial"]
    text = ["# Telegram listener lifecycle", "",
            f"{meta['writer']} writer, {meta['rounds']} round(s) per case. "
            f"Binary SHA-256 `{meta['binary_sha256']}`. All fixtures are local.",
            "", "## Startup and steady-state RPC", "",
            "Medians. Ready includes initial RPC and positive-timeout polls. "
            "Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. "
            "Idle CPU is relative to one core. Footprint and RSS overlap.", "",
            table(first+["Ready ms","Idle CPU %","Idle MiB","Idle RSS MiB","Idle FDs",
                         "Before ms","After ms"],metrics)]
    if meta["control"]:
        text += ["", "## Control outcomes", "",
                 "These are observations at the first interruption or refusal. A save does not establish "
                 "activation. Detection includes the two-second wait in the CLI saved-only case. "
                 "The final columns count processes.", "",
                 table(first+["Observed","Detection ms","Saved","Sibling poll closed"],control)]
    else:
        text += ["","## Live transitions","","Each pair is median / nearest-rank p95 in ms. "
                 "Wire is time to a held positive-timeout poll on enable or observed TCP closure on disable. "
                 "CPU is median daemon CPU time through confirmation, excluding CLI and mock processes. "
                 "Reply measures a local /model command from update release to the matching sendMessage.", "",
                 table(first+["Action","Count","Writer","Receipt","Wire","CPU ms","Reply"],transitions),
                 "","## Resources across complete cycles","",
                 "Compare the original held state and the settled state after returning to the "
                 "same number of active bots. The lifetime peak also includes startup and follow-up turns.", "",
                 table(first+["Held MiB","After cycles MiB","FD change","Peak MiB"],memory)]
    return "\n".join(text)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(render(*load(parser.parse_args().folder)),end="")
