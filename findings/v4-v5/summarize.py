"""Validate complete rounds, report sample distributions and paired round deltas."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys

from runtime import ARMS, LIVE, percentile, require
from zcab.report import bootstrap


PAIRS = [
    ("v4", "v4_repeat"), ("v4", "v4_live"), ("v4", "v5"), ("v5", "v5_live"),
    ("v4_live", "v5_live"), ("v5_live", "shared"), ("v4_live", "shared"),
    ("source_base", "source"), ("proto", "transport"), ("transport", "source"),
]


def samples(row):
    result = {"edit_ms": [s["edit_ms"] for s in row["samples"]]}
    for session in ("agent", "support"):
        for step in ("request", "first", "done"):
            result[f"{session}_{step}_ms"] = [s[session][step] for s in row["samples"]]
    return result


def per_process(row):
    return {
        "ready_ms": row["ready_ms"],
        "initial_mib": row["startup_rss_kib"] / 1024,
        "loaded_mib": row["loaded_rss_kib"] / 1024,
        "held_cli_ms": row["held"]["write_ms"],
        "held_support_first_ms": row["held"]["support"]["first"],
        "finish_after_release_ms": row["held"]["release_to_finish_ms"],
        "next_first_ms": row["held"]["next_turn"]["first"],
        **{k: median(v) for k, v in samples(row).items()},
    }


def paired_delta(a, b):
    deltas = [right - left for left, right in zip(a, b, strict=True)]
    low, high = bootstrap(deltas, median, seed=13258)
    return dict(zip(("median", "low95", "high95"),
                    (round(x, 4) for x in (median(deltas), low, high))))


def group(rows, arms, rounds, edits):
    require(rounds > 0 and rounds % len(arms) == 0 and edits > 0, "Need full rotations and timed edits")
    groups = defaultdict(dict)
    positions = defaultdict(set)
    for row in rows:
        name, rnd = row["arm"], row["round"]
        require(name in arms and 1 <= rnd <= rounds, "Unexpected arm or round")
        require(rnd not in groups[name], "Duplicate run")
        require(len(row["samples"]) == edits, "Unequal edits")
        require(row["held"]["result"] == ("accepted" if name in LIVE else "busy"), "Wrong result")
        require(row["held"]["next_model"] == ("new" if name in LIVE else "old"), "Wrong selection")
        require(row["sockets"] >= row["cross_model"] >= 0 and row["sockets"] > 0, "Bad socket counts")
        require(row["position"] in range(1, len(arms) + 1), "Impossible run position")
        require(row["position"] not in positions[rnd], "Duplicate position")
        positions[rnd].add(row["position"])
        groups[name][rnd] = row
    for name in arms:
        runs = list(groups[name].values())
        require(len(runs) == rounds, f"Missing round for {name}")
        require(len({r["binary"]["sha256"] for r in runs}) == 1, "Binary changed between rounds")
        require(sorted(r["position"] for r in runs) == sorted(list(range(1, len(arms) + 1)) * (rounds // len(arms))),
                "Unbalanced positions")
    for control, repeat in [("v4", "v4_repeat"), ("v5_live", "shared")]:
        if control in groups and repeat in groups:
            require(groups[control][1]["binary"] == groups[repeat][1]["binary"], "Control build mismatch")
    return {name: [groups[name][rnd] for rnd in range(1, rounds + 1)] for name in arms}


def summarize(rows, arms=ARMS, rounds=10, edits=24):
    groups = group(rows, arms, rounds, edits)
    summary = {"rounds": rounds, "edits_per_round": edits, "arms": {}, "deltas": {}}
    metrics = {}
    for name, group_rows in groups.items():
        first = group_rows[0]
        timed = [per_process(row) for row in group_rows]
        metrics[name] = {k: [r[k] for r in timed] for k in timed[0]}
        runs = [samples(r) for r in group_rows]
        all_samples = {k: [v for run in runs for v in run[k]] for k in runs[0]}
        summary["arms"][name] = {
            "binary": first["binary"],
            "schema": first["schema"],
            "connections": first["connection_entries"],
            "tcp_counts": sorted({(r["sockets"], r["cross_model"]) for r in group_rows}),
            "median": {k: round(median(v), 4) for k, v in metrics[name].items()},
            "pooled_ms": {k: {str(q): round(percentile(v, q), 4) for q in (50, 95, 99)}
                          for k, v in all_samples.items()},
        }
    for original, target in PAIRS:
        if original not in groups or target not in groups:
            continue
        left, right = metrics[original], metrics[target]
        deltas = {k: paired_delta(left[k], right[k]) for k in left
                  if k not in ("held_cli_ms", "next_first_ms") or (original in LIVE) == (target in LIVE)}
        sizes = [groups[n][0]["binary"]["size_bytes"] for n in (original, target)]
        deltas["size_bytes"] = sizes[1] - sizes[0]
        summary["deltas"][target + "_minus_" + original] = deltas
    return summary


if __name__ == "__main__":
    data = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
    print(json.dumps(summarize(data), indent=2))
