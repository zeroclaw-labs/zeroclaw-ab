#!/usr/bin/env python3
"""Summarize paired stock, repeat and optimized V4 benchmark rounds as Markdown."""
import argparse
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import median

ARMS = ("stock", "repeat", "optimized")
DRAWS = 5000
SEED = 13258


def read_runs(lines):
    groups = defaultdict(dict)
    batches = None
    for line_no, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            arm, rnd, n, case, samples, iters = (
                row[k] for k in ("arm", "round", "n", "case", "ns", "iters")
            )
            if arm not in ARMS or type(n) is not int or n not in (1, 16, 64):
                raise ValueError("invalid arm or size")
            if type(rnd) is not int or rnd < 1 or type(iters) is not int or iters < 1:
                raise ValueError("round and iters must be positive integers")
            if not isinstance(case, str) or not case.strip() or not case.isprintable() or "|" in case:
                raise ValueError("invalid case name")
            if not isinstance(samples, list) or not samples or any(
                type(t) not in (float, int) or not math.isfinite(t) or t <= 0 for t in samples
            ):
                raise ValueError("expected a nonempty list of positive finite ns/op samples")
            # Adaptive iteration counts are already normalized out of each ns/op value.
            if batches is not None and len(samples) != batches:
                raise ValueError("inconsistent batch counts")
            batches = len(samples)
            group = groups[n, case, arm]
            if rnd in group:
                raise ValueError(f"duplicate round {rnd} for {n}/{case}/{arm}")
            group[rnd] = samples
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"line {line_no}: {exc}") from exc

    rounds = max((max(g) for g in groups.values()), default=0)
    if rounds < 2:
        raise ValueError("at least two complete rounds are required")
    sizes = sorted({n for n, _, _ in groups})
    cases = sorted({c for _, c, _ in groups})
    for n in sizes:
        for case in cases:
            for arm in ARMS:
                if len(groups[n, case, arm]) != rounds:
                    raise ValueError(f"missing rounds for {n}/{case}/{arm}, expected 1 through {rounds}")
    return groups, sizes, cases, rounds, batches


def times(group):
    batches = sorted(x for samples in group.values() for x in samples)
    p95 = batches[math.ceil(.95 * len(batches)) - 1]
    typical = median(median(samples) for samples in group.values())
    return f"{typical:,.2f} / {p95:,.2f}"


def change(base, variant):
    deltas = [100 * (median(variant[r]) / median(base[r]) - 1) for r in sorted(base)]
    if not all(map(math.isfinite, deltas)):
        raise ValueError("nonfinite paired change")
    # Same percentile convention as zcab.report.bootstrap. Resample rounds, never batches.
    rng = random.Random(SEED)
    stats = sorted(median(rng.choice(deltas) for _ in deltas) for _ in range(DRAWS))
    low, high = stats[int(.025 * DRAWS)], stats[int(.975 * DRAWS) - 1]
    return f"{median(deltas):+.2f}% [{low:+.2f}%, {high:+.2f}%]"


def render(lines, comparisons=()):
    groups, sizes, cases, rounds, batches = read_runs(lines)
    md = [
        "# V4 live checks",
        "",
        f"{rounds} paired rounds and {batches} batches per process and case. "
        "Times show the median of process medians / nearest-rank p95 of pooled batch averages "
        "in ns/op. Individual request latency is outside this measurement.",
        "",
        "Changes are the median of per-round percentage changes in process medians. "
        f"Brackets show 95% percentile bootstrap intervals over pairs ({DRAWS:,} draws, seed {SEED}). "
        "Negative values mean faster. Repeat runs the stock code again to estimate noise.",
        "",
        "| n | Case | Stock | Repeat | Optimized | Repeat vs stock (A/A) | Optimized vs stock |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for n in sizes:
        for case in cases:
            stock, repeat, opt = (groups[n, case, arm] for arm in ARMS)
            md.append(f"| {n} | {case} | {times(stock)} | {times(repeat)} | {times(opt)} "
                      f"| {change(stock, repeat)} | {change(stock, opt)} |")
    if comparisons:
        md.extend(["", "## Paired cases within stock", "",
                   "| n | Baseline | Variant | Baseline ns/op | Variant ns/op | Variant vs baseline |",
                   "|---:|---|---|---:|---:|---:|"])
        for pair in comparisons:
            a, _, b = pair.partition(":")
            if a == b or a not in cases or b not in cases:
                raise ValueError(f"expected two different measured cases as baseline:variant, got {pair!r}")
            for n in sizes:
                base, variant = groups[n, a, "stock"], groups[n, b, "stock"]
                md.append(f"| {n} | {a} | {b} | {times(base)} | {times(variant)} "
                          f"| {change(base, variant)} |")
    return "\n".join(md)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--compare-case", action="append", default=[], metavar="BASELINE:VARIANT",
                        help="compare cases within stock, repeatable")
    args = parser.parse_args()
    try:
        with args.runs.open(encoding="utf-8") as source:
            print(render(source, args.compare_case))
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))
