"""Turn a session's results.jsonl into summary.md and summary.json.

Per arm: passes over every run that took place (errors count as not passed), with a Wilson 95%
interval, and means of model calls, input and output tokens, seconds, tool calls and
command-policy refusals over the runs that completed with complete usage data. Against the
baseline (the first arm): runs only one arm passed, over every (round, task) both arms finished;
paired differences with percentile bootstrap 95% intervals over the pairs both arms measured;
and how many planned pairs were lost to errors, missing data or an interrupted session.
"""
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

METRICS = ("calls", "input_tokens", "output_tokens", "secs", "tool_calls", "policy_refusals")
BOOTSTRAP = 5000


def load(session):
    rows = []
    path = Path(session) / "results.jsonl"
    if path.exists():
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    meta = json.loads((Path(session) / "session.json").read_text())
    return meta, rows


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def bootstrap(pairs, stat, seed=0):
    rng = random.Random(seed)
    n = len(pairs)
    vals = sorted(stat([pairs[rng.randrange(n)] for _ in range(n)]) for _ in range(BOOTSTRAP))
    return vals[int(0.025 * BOOTSTRAP)], vals[int(0.975 * BOOTSTRAP) - 1]


def measured(r):
    return r["status"] != "error" and r.get("telemetry") == "ok"


def models_of(r):
    return r.get("models") or ([r["model"]] if r.get("model") else [])


def arm_stats(rows):
    k = sum(r["status"] == "pass" for r in rows)
    errors = sum(r["status"] == "error" for r in rows)
    out = {"runs": len(rows), "errors": errors, "passed": k, "pass_ci": wilson(k, len(rows)),
           "no_telemetry": sum(r["status"] != "error" and not measured(r) for r in rows),
           "models": dict(Counter(m for r in rows for m in models_of(r)))}
    done = [r for r in rows if measured(r)]
    for m in METRICS:
        out[m] = mean([r.get(m) for r in done])
    out["first_input"] = mean([r.get("first_input") for r in done])
    return out


def paired(base_rows, arm_rows, planned=None):
    """Compare ARM_ROWS with BASE_ROWS by (round, task). PLANNED is every (round, task) the
    session meant to run; by default, the ones either arm recorded."""
    key = lambda r: (r["round"], r["task"])  # noqa: E731
    decided_b = {key(r): r for r in base_rows if r["status"] != "error"}
    decided_a = {key(r): r for r in arm_rows if r["status"] != "error"}
    both = [(decided_b[k], decided_a[k]) for k in sorted(set(decided_b) & set(decided_a))]
    pairs = [(b, a) for b, a in both if measured(b) and measured(a)]
    if planned is None:
        planned = {key(r) for r in base_rows} | {key(r) for r in arm_rows}
    out = {"pairs": len(pairs), "decided": len(both), "lost": len(set(planned)) - len(pairs),
           "only_arm_passed": sum(b["status"] != "pass" and a["status"] == "pass" for b, a in both),
           "only_baseline_passed": sum(b["status"] == "pass" and a["status"] != "pass" for b, a in both)}
    if len(pairs) < 2:
        return out
    for m in ("calls", "input_tokens", "output_tokens", "secs"):
        diff = lambda ps, m=m: sum(a[m] - b[m] for b, a in ps) / len(ps)  # noqa: E731
        out[m] = {"diff": diff(pairs), "ci": bootstrap(pairs, diff)}
    # A relative change is defined only when every baseline run used some input tokens.
    if all(b["input_tokens"] > 0 for b, _ in pairs):
        ratio = lambda ps: sum(a["input_tokens"] for _, a in ps) / sum(b["input_tokens"] for b, _ in ps) - 1  # noqa: E731
        out["input_tokens_change"] = {"value": ratio(pairs), "ci": bootstrap(pairs, ratio)}
    return out


def fmt(x, digits=0):
    if x is None:
        return "–"
    return f"{x:,.{digits}f}"


def ci(c, digits=0, pct=False):
    if pct:
        return f"[{c[0]:+.0%}, {c[1]:+.0%}]"
    return f"[{c[0]:+,.{digits}f}, {c[1]:+,.{digits}f}]"


def render(meta, rows):
    arms = list(meta["arms"])
    by_arm = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    stats = {a: arm_stats(by_arm[a]) for a in arms}
    planned = {(rnd, t) for rnd in range(1, meta["rounds"] + 1) for t in meta["tasks"]}
    comps = {a: paired(by_arm[arms[0]], by_arm[a], planned) for a in arms[1:]}
    categories = sorted({r["category"] for r in rows})
    observed = set().union(*[set(stats[a]["models"]) for a in arms]) if arms else set()

    md = [f"# zcab results: {meta['name']}", ""]
    md += [f"- Started {meta['started']}, finished {meta.get('finished', '(incomplete)')}"
           + (" (interrupted)" if meta.get("interrupted") else ""),
           f"- Runs: {len(rows)} of {meta.get('planned_runs', '?')} planned; rounds: {meta['rounds']}; "
           f"tasks: {', '.join(meta['tasks'])}; seed {meta['seed']}",
           f"- Configured model: `{meta['model']}`; observed in the ledger: "
           + (", ".join(f"`{m}`" for m in sorted(observed)) or "none"),
           f"- Sandbox probe: {meta['probe_verdict']}", ""]
    if len(observed) > 1:
        md += ["**Warning:** the ledger shows more than one model across arms; compare with care.", ""]
    md += ["| Arm | Binary (sha256) | Description |", "|---|---|---|"]
    for a in arms:
        info = meta["arms"][a]
        md.append(f"| {a}{' (baseline)' if a == arms[0] else ''} | `{info['sha256'][:12]}` | {info.get('description', '')} |")
    md += ["", "## Per arm, all tasks", "",
           "| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens "
           "| Seconds | Tool calls | Policy refusals |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in arms:
        s = stats[a]
        band = f"{s['pass_ci'][0]:.0%}–{s['pass_ci'][1]:.0%}" if s["pass_ci"] else "–"
        md.append(f"| {a} | {s['passed']}/{s['runs']} | {band} | {s['errors']} "
                  f"| {fmt(s['calls'], 1)} | {fmt(s['first_input'])} | {fmt(s['input_tokens'])} | {fmt(s['output_tokens'])} "
                  f"| {fmt(s['secs'])} | {fmt(s['tool_calls'], 1)} | {fmt(s['policy_refusals'], 1)} |")
    md += ["",
           "Passed counts every run, and an error counts as not passed. An error is a run where the agent exited "
           "non-zero before completing a model call, or the checker itself failed; check `agent.log` and "
           "`check.log` for those runs. Means are per run, over runs that completed with complete usage data. "
           "First request input is the first call's input: tool definitions, system prompt and the task prompt.", ""]
    if any(s["no_telemetry"] for s in stats.values()):
        md += ["**Note:** some runs had a missing or incomplete usage ledger; they are left out of the means: "
               + ", ".join(f"{a} {s['no_telemetry']}" for a, s in stats.items() if s["no_telemetry"]), ""]
    if len(categories) > 1:
        for cat in categories:
            md += [f"### Category: {cat}", "", "| Arm | Passed | Calls | Input tokens | Seconds |", "|---|---|---|---|---|"]
            for a in arms:
                s = arm_stats([r for r in by_arm[a] if r["category"] == cat])
                md.append(f"| {a} | {s['passed']}/{s['runs']} | {fmt(s['calls'], 1)} | {fmt(s['input_tokens'])} | {fmt(s['secs'])} |")
            md.append("")
    md += ["## Against the baseline", "",
           f"Paired by (round, task). \"Only arm passed\" and \"only baseline passed\" count every pair both arms "
           f"finished without an error. Differences are arm minus `{arms[0]}`, over pairs both arms measured, with "
           f"bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The "
           f"intervals describe this task suite on this model; they don't predict other tasks.", "",
           "| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |",
           "|---|---|---|---|---|---|---|---|"]
    for a in arms[1:]:
        c = comps[a]
        head = f"| {a} | {c['pairs']} ({c['lost']}) "
        if c["pairs"] < 2:
            md.append(head + f"| – | – | – | – | {c['only_arm_passed']} | {c['only_baseline_passed']} |")
            continue
        change = c.get("input_tokens_change")
        tok = f"{fmt(c['input_tokens']['diff'])} {ci(c['input_tokens']['ci'])}"
        if change:
            tok += f" ({change['value']:+.0%}, {ci(change['ci'], pct=True)})"
        md.append(head + f"| {tok} | {fmt(c['calls']['diff'], 1)} {ci(c['calls']['ci'], 1)} "
                  f"| {fmt(c['output_tokens']['diff'])} {ci(c['output_tokens']['ci'])} "
                  f"| {fmt(c['secs']['diff'])} {ci(c['secs']['ci'])} | {c['only_arm_passed']} | {c['only_baseline_passed']} |")
    md += ["", "## Per task", "", "| Task | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for task in meta["tasks"]:
        cells = []
        for a in arms:
            rs = [r for r in by_arm[a] if r["task"] == task]
            k = sum(r["status"] == "pass" for r in rs)
            tokens = mean([r.get("input_tokens") for r in rs if measured(r)])
            cells.append(f"{k}/{len(rs)}, {fmt(tokens)} tok" if rs else "–")
        md.append(f"| {task} | " + " | ".join(cells) + " |")
    md += ["", "## Runs", "", "| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["round"], r["task"], arms.index(r["arm"]) if r["arm"] in arms else 0)):
        md.append(f"| {r['round']} | {r['task']} | {r['arm']} | {r.get('position', '')} | {r['status']} "
                  f"| {fmt(r.get('calls'))} | {fmt(r.get('input_tokens'))} | {r['secs']} "
                  f"| {r['reason'][:100].replace('|', '/')} |")
    return "\n".join(md) + "\n", {"arms": stats, "against_baseline": comps}


def write(session):
    meta, rows = load(session)
    md, data = render(meta, rows)
    (Path(session) / "summary.md").write_text(md)
    (Path(session) / "summary.json").write_text(json.dumps(data, indent=1, allow_nan=False, default=list))
    return md
