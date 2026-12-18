#!/usr/bin/env python3
"""Summarise the built-in guide sessions: pass rates, tokens, and what the agents ran.

Usage: python3 findings/2026-12-builtin-guide/analyze.py results/guide-qwen-* results/guide-sol-* ...
Reads each session's results.jsonl and, per run, the saved runtime trace. The arms come from the
session's session.json in spec order; the first is the baseline. Tool failures are
recounted with the current checks.py (the sessions ran with a version that counted each failed
call twice). Writes JSON to stdout and Markdown to stderr.
"""
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from zcab import checks  # noqa: E402

# The 12-09 sessions' arms; main() replaces this with each session's own arms.
ARMS = ("inline", "none", "on_demand")


# A refused command that tried to write a file: a redirect (not 2> or >&), tee, an inline
# Python program, a heredoc, sed -i or dd.
WRITE = re.compile(r"(?<![0-9&])>(?![&>]?&)|\btee\b|python3?\s+(-c|-\s)|<<|\bsed\s+-i|\bdd\b")
REFUSAL_PREFIX = "Command not allowed by security policy"


PATTERNS = {
    "config_schema": r"zeroclaw\b[^|;&]*\bconfig\s+schema",
    "config_list": r"zeroclaw\b[^|;&]*\bconfig\s+list",
    "config_get": r"zeroclaw\b[^|;&]*\bconfig\s+get",
    "config_set": r"zeroclaw\b[^|;&]*\bconfig\s+(set|patch)",
    "help": r"zeroclaw\b[^|;&]*--help",
    "reads_config_file": r"\b(cat|head|tail|grep|rg|sed -n|awk)\b[^|;&]*config\.toml",
    "edits_config_file": r"\b(sed -i|perl -pi|python3?)\b[^|;&]*config\.toml",
}


def first_source(tool, args):
    """Classify a tool call as a way of finding out about the configuration, or "none"."""
    if tool == "read_skill":
        return "read_skill"
    if re.search(r"config\s+schema", args):
        return "schema"
    if re.search(r"config\s+(list|get)", args):
        return "config list/get"
    if "config.toml" in args and re.search(r"\b(cat|grep|sed|head|awk|rg)\b", args):
        return "config.toml"
    return "none"


def trace_facts(state):
    """What the agent ran, from the trace: zeroclaw commands by kind, read_skill calls, and the
    total size of tool output it received."""
    facts = {k: 0 for k in PATTERNS}
    facts.update(zeroclaw_cmds=0, read_skill=0, tool_output_chars=0, first_source="none", refused_writes=0)
    path = state / "runtime-trace.jsonl"
    if not path.is_file():
        return None
    for line in path.read_text(errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        ev, attrs = row.get("event") or {}, row.get("attributes") or {}
        if ev.get("category") != "tool":
            continue
        if ev.get("action") == "complete":
            facts["tool_output_chars"] += len(str(attrs.get("output", "")))
            continue
        if ev.get("action") == "fail":
            err = str(attrs.get("error", ""))
            if err.startswith(REFUSAL_PREFIX) and WRITE.search(err[len(REFUSAL_PREFIX):]):
                facts["refused_writes"] += 1
            continue
        if ev.get("action") != "start":
            continue
        tool, args = attrs.get("tool"), str(attrs.get("arguments", ""))
        if facts["first_source"] == "none":
            facts["first_source"] = first_source(tool, args)
        if tool == "read_skill":
            facts["read_skill"] += 1
        if tool == "shell":
            facts["zeroclaw_cmds"] += "zeroclaw" in args
            for k, pat in PATTERNS.items():
                facts[k] += bool(re.search(pat, args))
    return facts


def answer_in_reply(session, r):
    """For a failed run that wrote no answer file, whether the agent's final reply (agent.log)
    contains a correct answer: a match for the task's answer_regex, or the expected value. A run
    that wrote a wrong answer counts as False. None when the task has no single answer to look
    for (hidden tests, config checks)."""
    import tomllib
    if not re.search(r"answer (None|'')|is None,", r.get("reason", "")):
        return False
    task = tomllib.loads((REPO / "tasks" / r["task"] / "task.toml").read_text())
    check = task.get("check", {})
    hidden = session / "tasks" / r["task"] / "hidden"
    reply_path = session / "runs" / str(r["round"]) / r["task"] / r["arm"] / "agent.log"
    reply = reply_path.read_text(errors="replace") if reply_path.is_file() else ""
    if check.get("answer_regex"):
        return bool(re.search(check["answer_regex"], reply))
    if check.get("answer_equals"):
        return (hidden / check["answer_equals"]).read_text().strip() in reply
    if check.get("files_equal"):
        wants = [(hidden / name).read_text().strip() for name in check["files_equal"].values()]
        return all(w in reply for w in wants)
    return None


def session_rows(session):
    session = Path(session)
    meta = json.loads((session / "session.json").read_text())
    rows = []
    for line in (session / "results.jsonl").read_text().splitlines():
        r = json.loads(line)
        state = session / "runs" / str(r["round"]) / r["task"] / r["arm"] / "cfg" / "data" / "state"
        if state.is_dir():
            m = checks.metrics(str(state))
            r["tool_failures"] = m["tool_failures"]
            r["policy_refusals"] = m["policy_refusals"]
            r["trace"] = trace_facts(state)
        if r["status"] == "fail":
            r["answer_in_reply"] = answer_in_reply(session, r)
        rows.append(r)
    return meta, rows


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def summarise(rows):
    out = {}
    for arm in ARMS:
        a = [r for r in rows if r["arm"] == arm]
        if not a:
            continue
        cats = {}
        for cat in ("zeroclaw", None):
            sub = [r for r in a if (r.get("category") == "zeroclaw") == (cat == "zeroclaw")]
            ok = [r for r in sub if r["status"] != "error"]
            measured = [r for r in ok if r.get("telemetry") == "ok"]
            cats["zeroclaw" if cat else "coding"] = {
                "runs": len(sub), "errors": len(sub) - len(ok),
                "passed": sum(r["status"] == "pass" for r in ok), "finished": len(ok),
                "median_input_tokens": med([r["input_tokens"] for r in measured]),
                "mean_input_tokens": round(statistics.mean([r["input_tokens"] for r in measured])) if measured else None,
                "median_calls": med([r["calls"] for r in measured]),
                "median_secs": med([r["secs"] for r in ok]),
                "first_input": med([r["first_input"] for r in measured]),
                "policy_refusals": sum(r.get("policy_refusals") or 0 for r in ok),
                "tool_failures": sum(r.get("tool_failures") or 0 for r in ok),
                "runs_using_zeroclaw_cli": sum(1 for r in ok if (r.get("trace") or {}).get("zeroclaw_cmds")),
                "read_skill_calls": sum((r.get("trace") or {}).get("read_skill", 0) for r in ok),
                "runs_reading_the_skill": sum(1 for r in ok if (r.get("trace") or {}).get("read_skill")),
                "median_tool_output_chars": med([(r.get("trace") or {}).get("tool_output_chars") for r in ok]),
                "runs_using": {k: sum(1 for r in ok if (r.get("trace") or {}).get(k)) for k in PATTERNS},
                "failed": sum(r["status"] == "fail" for r in ok),
                "failed_with_refused_write": sum(1 for r in ok if r["status"] == "fail"
                                                 and (r.get("trace") or {}).get("refused_writes")),
                "failed_no_answer_file_but_answer_in_reply": sum(1 for r in ok if r["status"] == "fail" and r.get("answer_in_reply")),
                "first_source": {src: {"runs": sum(1 for r in ok if (r.get("trace") or {}).get("first_source") == src),
                                       "passed": sum(1 for r in ok if (r.get("trace") or {}).get("first_source") == src
                                                     and r["status"] == "pass")}
                                 for src in ("config.toml", "config list/get", "schema", "read_skill", "none")},
            }
        out[arm] = cats
    per_task = defaultdict(dict)
    for arm in ARMS:
        for task in sorted({r["task"] for r in rows}):
            sub = [r for r in rows if r["arm"] == arm and r["task"] == task and r["status"] != "error"]
            if sub:
                per_task[task][arm] = "%d/%d" % (sum(r["status"] == "pass" for r in sub), len(sub))
    return out, dict(per_task)


def paired(rows):
    """Per category: arm minus the baseline (the first arm) over (round, task) pairs where neither run errored.
    Token figures use pairs where both runs have full telemetry. `total_change` is the change in
    the summed input tokens, as a share of the baseline's sum."""
    by = {(r["round"], r["task"], r["arm"]): r for r in rows}
    out = {}
    for arm in ARMS[1:]:
        for cat in ("zeroclaw", "coding"):
            d_tok, base_tok, d_rel, d_secs = [], [], [], []
            for (rnd, task, a), r in by.items():
                if a != arm or (r.get("category") == "zeroclaw") != (cat == "zeroclaw"):
                    continue
                base = by.get((rnd, task, ARMS[0]))
                if not base or "error" in (r["status"], base["status"]):
                    continue
                d_secs.append(r["secs"] - base["secs"])
                if r.get("telemetry") == "ok" and base.get("telemetry") == "ok":
                    d_tok.append(r["input_tokens"] - base["input_tokens"])
                    base_tok.append(base["input_tokens"])
                    d_rel.append(d_tok[-1] / base["input_tokens"])
            out["%s/%s" % (arm, cat)] = {
                "pairs": len(d_tok),
                "total_change": round(sum(d_tok) / sum(base_tok), 3) if d_tok else None,
                "median_tokens": round(statistics.median(d_tok)) if d_tok else None,
                "median_share": round(statistics.median(d_rel), 3) if d_rel else None,
                "mean_secs": round(statistics.mean(d_secs)) if d_secs else None,
            }
    return out


def main(sessions):
    global ARMS
    result = {}
    md = []
    for s in sessions:
        meta, rows = session_rows(s)
        ARMS = tuple(meta.get("arms") or ARMS)
        name = meta.get("spec", {}).get("run", {}).get("name") or Path(s).name
        arms, per_task = summarise(rows)
        models = sorted({m for r in rows for m in (r.get("models") or [])})
        pairs = paired(rows)
        result[name] = {"session": str(s), "runs": len(rows), "models": models, "arms": arms, "per_task": per_task,
                        "paired": pairs}
        md.append("## %s (%d runs; models %s)\n" % (name, len(rows), ", ".join(models) or "?"))
        md.append("| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for arm, cats in arms.items():
            for cat, c in cats.items():
                md.append("| %s | %s | %d/%d | %d | %s | %s | %s | %s | %d | %d | %d |" % (
                    arm, cat, c["passed"], c["finished"], c["errors"], c["median_input_tokens"], c["median_calls"],
                    c["median_secs"], c["first_input"], c["policy_refusals"], c["runs_using_zeroclaw_cli"],
                    c["read_skill_calls"]))
        md.append("\n| Arm | Category | Runs reading the guide | Median tool output chars | " + " | ".join(PATTERNS) + " |")
        md.append("|---|---|---|---|" + "---|" * len(PATTERNS))
        for arm, cats in arms.items():
            for cat, c in cats.items():
                md.append("| %s | %s | %d | %s | %s |" % (arm, cat, c["runs_reading_the_skill"], c["median_tool_output_chars"],
                                                    " | ".join(str(c["runs_using"][k]) for k in PATTERNS)))
        md.append("\n| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |")
        md.append("|---|---|---|---|---|")
        for arm, cats in arms.items():
            for cat, c in cats.items():
                md.append("| %s | %s | %d | %d | %d |" % (arm, cat, c["failed"], c["failed_with_refused_write"],
                                                     c["failed_no_answer_file_but_answer_in_reply"]))
        md.append("\n| Arm | First config source (ZeroClaw tasks): runs, passed |\n|---|---|")
        for arm, cats in arms.items():
            fs = cats["zeroclaw"]["first_source"]
            md.append("| %s | %s |" % (arm, ", ".join("%s %d (%d)" % (k, v["runs"], v["passed"]) for k, v in fs.items() if v["runs"])))
        md.append("\n| Arm/category vs " + ARMS[0] + " | Pairs | Total input change | Median pair change | Median share | Mean s change |")
        md.append("|---|---|---|---|---|---|")
        for k, p in pairs.items():
            md.append("| %s | %s | %s | %s | %s | %s |" % (k, p["pairs"], p["total_change"], p["median_tokens"],
                                                    p["median_share"], p["mean_secs"]))
        md.append("\n| Task | " + " | ".join(ARMS) + " |\n|---|" + "---|" * len(ARMS))
        for task, arms_ in per_task.items():
            md.append("| %s | %s |" % (task, " | ".join(arms_.get(a, "-") for a in ARMS)))
        md.append("")
    json.dump(result, sys.stdout, indent=1)
    print("\n".join(md), file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
