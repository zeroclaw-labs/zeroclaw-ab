#!/usr/bin/env python3
"""Time, model calls and tool calls per arm, from the published per-run results.

Usage: python3 findings/2026-12-builtin-guide/metrics.py [results/*.jsonl]
Reads results/{sol,qwen,opus}.jsonl beside this file by default. For each model and task category
it prints the median per run for each arm, and each arm against `inline` over (round, task) pairs
both arms measured: the change in the total and the mean change per task, with the same
percentile bootstrap 95% intervals as zcab's reports. Writes Markdown to stdout.
"""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from zcab.report import bootstrap, measured  # noqa: E402

HERE = Path(__file__).resolve().parent
MODELS = (("sol", "gpt-6.2-sol"), ("qwen", "Qwen3.8-27B"), ("opus", "claude-opus-5-5"))
ARMS = ("inline", "none", "on_demand")
METRICS = (("secs", "Seconds"), ("calls", "Model calls"), ("tool_calls", "Tool calls"))
CATEGORIES = (("zeroclaw", "ZeroClaw tasks"), ("coding", "Coding tasks"), (None, "All tasks"))


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def in_category(r, cat):
    return cat is None or (r.get("category") == "zeroclaw") == (cat == "zeroclaw")


def pairs(rows, arm, cat):
    by = {(r["round"], r["task"], r["arm"]): r for r in rows if in_category(r, cat)}
    out = []
    for (rnd, task, a), r in sorted(by.items()):
        b = by.get((rnd, task, "inline"))
        if a == arm and b and measured(r) and measured(b):
            out.append((b, r))
    return out


def total_change(ps, m):
    return sum(a[m] for _, a in ps) / sum(b[m] for b, _ in ps) - 1


def mean_diff(ps, m):
    return sum(a[m] - b[m] for b, a in ps) / len(ps)


def median(rows, arm, cat, m):
    xs = [r[m] for r in rows if r["arm"] == arm and in_category(r, cat) and measured(r)]
    return statistics.median(xs) if xs else None


def num(x):
    return "–" if x is None else f"{x:,.0f}" if float(x).is_integer() else f"{x:,.1f}"


def main(paths):
    sets = [(label, load(p)) for p, label in paths]
    out = []
    for cat, title in CATEGORIES:
        out.append(f"## {title}\n")
        out.append("Median per run (`inline` / `none` / `on_demand`):\n")
        out.append("| Model | " + " | ".join(t for _, t in METRICS) + " |")
        out.append("|---|" + "---|" * len(METRICS))
        for label, rows in sets:
            out.append(f"| {label} | " + " | ".join(
                " / ".join(num(median(rows, a, cat, m)) for a in ARMS) for m, _ in METRICS) + " |")
        out.append("\nAgainst `inline`, change in the total (95% interval); mean change per task in brackets:\n")
        out.append("| Model | Arm | Pairs | " + " | ".join(t for _, t in METRICS) + " |")
        out.append("|---|---|---|" + "---|" * len(METRICS))
        for label, rows in sets:
            for arm in ARMS[1:]:
                ps = pairs(rows, arm, cat)
                cells = []
                for m, _ in METRICS:
                    if len(ps) < 2 or not all(b[m] > 0 for b, _ in ps):
                        cells.append("–")
                        continue
                    lo, hi = bootstrap(ps, lambda q, m=m: total_change(q, m))
                    d = mean_diff(ps, m)
                    cells.append(f"{total_change(ps, m):+.0%} ({lo:+.0%} to {hi:+.0%}) [{d:+,.1f}]")
                out.append(f"| {label} | {arm} | {len(ps)} | " + " | ".join(cells) + " |")
        out.append("")
    print("\n".join(out))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args:
        paths = [(p, Path(p).stem) for p in args]
    else:
        paths = [(HERE / "results" / f"{key}.jsonl", label) for key, label in MODELS]
    main(paths)
