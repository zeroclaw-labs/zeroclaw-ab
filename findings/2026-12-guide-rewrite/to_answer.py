#!/usr/bin/env python3
"""How long did each ZeroClaw-task run take to find the right answer?

Usage: python3 findings/2026-12-guide-rewrite/to_answer.py results/guidefix-sol-* ...

Counts model calls and input tokens until the first shell command that tries to write the right
answer: for t6-t8, a command naming answer.txt that matches the task's answer regex; for t9, a
command that writes max_history_messages = 30. Tokens come from the run's costs.jsonl, one row
per model call, in the same order as the trace's provider sends. This leaves out the calls
spent getting a write past the shell policy, which refuses `>` and `tee`. Each guide arm is
compared with `none`, paired by task and round. Writes Markdown to stdout.
"""
import json, math, random, re, statistics as st, sys
from collections import defaultdict
from pathlib import Path
ANS = {"t6_zeroclaw": r"cost\.daily_limit_usd|runtime_profiles\.[A-Za-z0-9_-]+\.max_cost_per_day_cents",
       "t7_zc_rate": r"1,?000", "t8_zc_tools": r"risk_profiles\.bench\.allowed_tools"}
def hit(task, cmd):
    if task == "t9_zc_history":
        return "max_history_messages" in cmd and re.search(r"\b30\b", cmd) and re.search(r"config (set|patch)|sed -i|write|>>?|tomllib|tee|awk|perl", cmd)
    return "answer.txt" in cmd and re.search(ANS[task], cmd)
def gm(v): return math.exp(sum(map(math.log, v))/len(v))
def boot(v, n=4000):
    random.seed(1); s = sorted(gm([random.choice(v) for _ in v]) for _ in range(n)); return s[int(.025*n)], s[int(.975*n)]
for s in map(Path, sys.argv[1:]):
    rows = [json.loads(l) for l in (s/"results.jsonl").read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r["category"] == "zeroclaw"]
    res = defaultdict(dict)
    for r in rows:
        d = s/"runs"/str(r["round"])/r["task"]/r["arm"]/"cfg/data/state"
        costs = [json.loads(l)["usage"]["input_tokens"] for l in (d/"costs.jsonl").read_text().splitlines() if l.strip()]
        sends = 0; k = None
        for line in (d/"runtime-trace.jsonl").read_text(errors="replace").splitlines():
            try: e = json.loads(line)
            except ValueError: continue
            ev, a = e.get("event") or {}, e.get("attributes") or {}
            if ev.get("category") == "provider" and ev.get("action") == "send": sends += 1
            elif ev.get("category") == "tool" and ev.get("action") == "start" and a.get("tool") == "shell":
                c = a.get("arguments"); c = c if isinstance(c, str) else json.dumps(c)
                if hit(r["task"], c): k = sends; break
        res[(r["task"], r["round"])][r["arm"]] = (k, sum(costs[:k]) if k else None)
    arms = sorted({r["arm"] for r in rows})
    print(f"\n### {s.name}: until the first attempt to write the right answer")
    print("| Arm | Runs that got there | Median model calls | Median input tokens |"); print("|---|---|---|---|")
    for a in ["none"] + [x for x in arms if x != "none"]:
        v = [p[a] for p in res.values() if a in p and p[a][0]]
        print(f"| {a} | {len(v)}/{sum(a in p for p in res.values())} | {st.median(x[0] for x in v):.0f} | {st.median(x[1] for x in v):,.0f} |")
    for a in [x for x in arms if x != "none"]:
        v = [p[a][1]/p["none"][1] for p in res.values() if a in p and p[a][0] and p["none"][0]]
        lo, hi = boot(v)
        per = defaultdict(list)
        for (t, _), p in res.items():
            if a in p and p[a][0] and p["none"][0]: per[t].append(p[a][1]/p["none"][1])
        print(f"  {a} vs none, tokens to the answer: {100*(gm(v)-1):+.0f}% (95% CI {100*(lo-1):+.0f}% to {100*(hi-1):+.0f}%), n={len(v)}; per task: "
              + ", ".join(f"{t.split('_',1)[1]} {100*(gm(x)-1):+.0f}%" for t, x in sorted(per.items())))
