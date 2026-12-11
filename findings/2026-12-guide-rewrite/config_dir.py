#!/usr/bin/env python3
"""Did each ZeroClaw-task run reach its own installation's configuration?

Usage: python3 findings/2026-12-guide-rewrite/config_dir.py results/guide2-sol-* ...

zcab runs the agent with `--config-dir /bench/run/cfg`, but ZeroClaw's shell tool doesn't pass
ZEROCLAW_CONFIG_DIR on, so a bare `zeroclaw config get` in the agent's shell reads
/bench/home/.zeroclaw instead, a different installation that the first such call creates. A run
"found its own config" if any shell command passed `--config-dir /bench/run/cfg`, set
ZEROCLAW_CONFIG_DIR, or named /bench/run/cfg/config.toml. Reads each run's runtime trace and
writes Markdown to stdout.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

OWN = re.compile(r"--config-dir[ =]+/bench/run/cfg|ZEROCLAW_CONFIG_DIR=|/bench/run/cfg/config\.toml")
BARE_CLI = re.compile(r"zeroclaw\b[^|;&]*\bconfig\s+(get|list|set|patch)")
UNKNOWN = re.compile(r"Unknown property '(agents|runtime_profiles|risk_profiles)")


def run_facts(trace):
    found = bare = False
    unknown = 0
    for line in trace.read_text(errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        ev, attrs = row.get("event") or {}, row.get("attributes") or {}
        if ev.get("category") != "tool":
            continue
        if ev.get("action") == "start" and attrs.get("tool") == "shell":
            cmd = str(attrs.get("arguments", ""))
            if OWN.search(cmd):
                found = True
            elif BARE_CLI.search(cmd):
                bare = True
        elif ev.get("action") in ("complete", "fail"):
            unknown += len(UNKNOWN.findall(str(attrs.get("output", "")) + str(attrs.get("error", ""))))
    return found, bare, unknown


def main(sessions):
    print("| Session | Arm | Runs | Found own config (passed) | Never found it (passed) "
          "| Ran `zeroclaw config` on the other installation | `Unknown property` errors for agents/profiles |")
    print("|---|---|---|---|---|---|---|")
    for s in map(Path, sessions):
        meta = json.loads((s / "session.json").read_text())
        rows = [json.loads(l) for l in (s / "results.jsonl").read_text().splitlines() if l.strip()]
        tab = {arm: Counter() for arm in meta["arms"]}
        for r in rows:
            if r.get("category") != "zeroclaw" or r["status"] == "error":
                continue
            trace = s / "runs" / str(r["round"]) / r["task"] / r["arm"] / "cfg/data/state/runtime-trace.jsonl"
            if not trace.is_file():
                continue
            found, bare, unknown = run_facts(trace)
            c = tab[r["arm"]]
            passed = r["status"] == "pass"
            c["runs"] += 1
            c["found"] += found
            c["found_passed"] += found and passed
            c["lost"] += not found
            c["lost_passed"] += (not found) and passed
            c["bare"] += bare
            c["unknown"] += unknown
        for arm, c in tab.items():
            print("| %s | %s | %d | %d (%d) | %d (%d) | %d | %d |" % (
                meta["name"], arm, c["runs"], c["found"], c["found_passed"], c["lost"], c["lost_passed"],
                c["bare"], c["unknown"]))


if __name__ == "__main__":
    main(sys.argv[1:])
