#!/usr/bin/env python3
"""Each guide arm against no guide on the four ZeroClaw tasks, over whole runs.

Usage: python3 findings/2026-12-guide-rewrite/vs_none.py results/guidefix-sol-* ...

Pairs runs by task and round, then reports the geometric-mean ratio of input tokens and of
time against the `none` arm, with a 95% bootstrap interval. Writes Markdown to stdout.
"""
import json, math, random, statistics as st, sys
from collections import defaultdict
from pathlib import Path
def gm(v): return math.exp(sum(map(math.log, v))/len(v))
def boot(v, n=4000):
    random.seed(1); s=sorted(gm([random.choice(v) for _ in v]) for _ in range(n)); return s[int(.025*n)], s[int(.975*n)]
for s in map(Path, sys.argv[1:]):
    rows=[json.loads(l) for l in (s/"results.jsonl").read_text().splitlines() if l.strip()]
    rows=[r for r in rows if r["category"]=="zeroclaw"]
    by=defaultdict(dict)
    for r in rows: by[(r["task"], r["round"])][r["arm"]]=r
    arms=sorted({r["arm"] for r in rows})
    print(f"\n### {s.name}  ({len(rows)} ZeroClaw-task runs)")
    print("| Arm | Passed | Median input tokens | Median secs | Median calls | Failed runs with a refused write |")
    print("|---|---|---|---|---|---|")
    for a in ["none"]+[x for x in arms if x!="none"]:
        ra=[r for r in rows if r["arm"]==a]
        fails=[r for r in ra if r["status"]!="pass"]
        print(f"| {a} | {sum(r['status']=='pass' for r in ra)}/{len(ra)} | {st.median(r['input_tokens'] for r in ra):,.0f} | "
              f"{st.median(r['secs'] for r in ra):.0f} | {st.median(r['calls'] for r in ra):.0f} | {sum(r['policy_refusals']>0 for r in fails)}/{len(fails)} |")
    for a in [x for x in arms if x!="none"]:
        for key in ("input_tokens","secs"):
            v=[p[a][key]/p["none"][key] for p in by.values() if a in p and "none" in p and p[a][key] and p["none"][key]]
            if v:
                lo,hi=boot(v); print(f"  {a} vs none, {key}: {100*(gm(v)-1):+.0f}% (95% CI {100*(lo-1):+.0f}% to {100*(hi-1):+.0f}%), n={len(v)} pairs")
        per=defaultdict(list)
        for (t,_),p in by.items():
            if a in p and "none" in p: per[t].append(p[a]["input_tokens"]/p["none"]["input_tokens"])
        print("   per task tokens:", ", ".join(f"{t.split('_',1)[1]} {100*(gm(v)-1):+.0f}%" for t,v in sorted(per.items())))
