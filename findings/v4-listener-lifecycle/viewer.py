#!/usr/bin/env python3
"""Render offline timing and resource charts from verified paired inputs."""
from html import escape
from pathlib import Path
from statistics import median
import math
from idle_report import observations, remainder, transitions
from paired_report import paired

ROOT = Path(__file__).resolve().parent


def pct95(xs):
    return sorted(xs)[math.ceil(len(xs)*.95)-1]


def card(title, labels, values, units="ms", digits=1):
    scale = max(values) or 1.
    result = ['<article><b>'+escape(title)+'</b>']
    for i, (label, value) in enumerate(zip(labels, values, strict=True)):
        result.append(f'<div class="row"><span>{escape(label)}</span><div class="track">'
                      f'<div class="bar arm{i}" style="width:{value*100/scale:.3f}%"></div></div>'
                      f'<strong>{value:.{digits}f} {escape(units)}</strong></div>')
    return "".join(result)+"</article>"


def panel(pairs,n):
    filtered = [(a,b) for a,b in pairs if b["agents"]==n]
    old,new = zip(*filtered)
    labels=["V4 control","Candidate"]
    def both(title,metric,unit="ms",digits=1):
        return card(title,labels,[median(metric(r) for r in arm) for arm in (old,new)],unit,digits)
    edits = [edit for row in new for edit in row["changes"]]
    start = [e for e in edits if e["enable"]]
    stop = [e for e in edits if not e["enable"]]
    cold = [r["changes"][0]["active_ms"] for r in new if not r["initial"] and r["siblings"]==0]
    warm = [e["active_ms"] for r in new for i,e in enumerate(r["changes"])
            if e["enable"] and (i or r["initial"] or r["siblings"])]
    def timings(title,vals):
        return card(title,["Median","p95"],[median(vals),pct95(vals)])
    mib=1024**2
    return "".join([
        f'<p>{len(filtered)} pairs with {n} concurrent session(s). '
        f'{len(edits)} listener changes, {len(start)} starts and {len(stop)} stops. '
        'Each candidate run returns to its initial enabled state.</p>',
        '<h3>Before the first edit</h3><div class="grid">',
        both("Ready to serve",lambda r:r["all_ready_ms"]),
        both("Concurrent prompt batch",lambda r:median(x["wall_ms"] for x in r["before"])),
        both("Idle CPU on one core",lambda r:r["idle"]["core_pct"],"%",3),
        both("Idle physical footprint",lambda r:r["idle"]["footprint"]/mib,"MiB"),
        both("Memory with all streams open",lambda r:r["holding"]["footprint"]/mib,"MiB"),
        both("Open descriptors",lambda r:r["holding"]["fds"],"",0),
        '</div><h3>Candidate changes while streaming</h3><div class="grid">',
        timings("First activation from empty",cold),
        timings("Other listener starts",warm),
        timings("Stop to observed connection close",[e["stopped_ms"] for e in stop]),
        timings("Enable to application receipt",[e["receipt_ms"] for e in start]),
        timings("CPU through enable confirmation",[e["cost"]["cpu_ms"] for e in start]),
        timings("CPU through stop confirmation",[e["cost"]["cpu_ms"] for e in stop]),
        '</div>',
        '<h3>Returning to the same listener count</h3><div class="grid">',
        card("Physical footprint",["Held","After cycles"],[
            median(r["holding"]["footprint"] for r in new)/mib,
            median(r["changes"][-1]["settled"]["footprint"] for r in new)/mib],"MiB"),
        card("File descriptors",["Held","After cycles"],[
            median(r["holding"]["fds"] for r in new),
            median(r["changes"][-1]["settled"]["fds"] for r in new)],"",0),
        '</div>'])


def idle_panel(pairs,n):
    runs = [pair for pair in pairs if pair[0]["agents"] == n and not pair[0]["siblings"]]
    arms = list(zip(*runs))
    empty = [[r for r in rows if not r["initial"]] for rows in arms]
    restarts = [list(transitions(rows,"restart")) for rows in arms]
    labels = ["Retain","Teardown"]
    def end(key, scale=1):
        return [median(r["changes"][-1]["settled"][key] for r in rows)/scale for rows in empty]
    return "".join([
        '<h3>Should the last stop release the dispatcher?</h3>',
        '<p>Separate comparison with no siblings. Retain is the V4 listener draft. '
        'Teardown is a rejected experiment. It recreates volatile channel state. '
        'Resources are measured after two cycles from empty. Restart timings include '
        'both initial states. All values are medians.</p><div class="grid">',
        card("Open descriptors after final stop",labels,end("fds"),"",0),
        card("Physical footprint after final stop",labels,end("footprint",2**20),"MiB"),
        card("Next start to live poll",labels,
             [median(c["active_ms"] for c in edits) for edits in restarts]),
        card("CPU through restart confirmation",labels,
             [median(c["cost"]["cpu_ms"] for c in edits) for edits in restarts]),
        '</div>'])


def render(root):
    _,_,pairs=paired(root/"rpc")
    _,_,idle=observations(root/"empty")
    counts=sorted(set(b["agents"] for _,b in pairs))
    changes=sum(len(r["changes"]) for _,r in pairs)
    interrupted=sum(a["outcome"]=="prompt_interrupted" for a,_ in pairs)
    html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZeroClaw V4 listener changes</title>
<style>
body{color:#163239;background:#f8f9f4;font:16px/1.55 system-ui,sans-serif;max-width:1024px;margin:auto;padding:42px 5vw}
h1{font-size:clamp(32px,5vw,60px);line-height:1.08;letter-spacing:-.045em;max-width:830px}h3{font-size:22px;letter-spacing:-.02em}
header{font-size:12px;letter-spacing:.13em}p{max-width:800px;color:#43565b}a{color:#065f60}
button{color:#163239;background:white;border:1px solid #dce3d9;padding:.7em 1em;border-radius:7px;margin:4px;font-weight:600;cursor:pointer}
button[aria-pressed=true]{background:#133e43;color:white}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,390px),1fr));gap:14px}
article{background:white;padding:18px;border:1px solid #e8ebe5;border-radius:10px}.row{display:grid;grid-template-columns:90px auto 93px;gap:8px;align-items:center;font-size:14px;margin-top:12px}.row strong{font-variant-numeric:tabular-nums;text-align:right}
.track{background:#eff1ef}.bar{height:12px}.arm0{background:#728892}.arm1{background:#0a8366}
footer{border-top:1px solid #cedbd8;margin-top:30px;padding:22px 0;font-size:14px} [hidden]{display:none}
</style><header>ZEROCLAW / V4 · MATCHED RELEASE BUILDS · APPLE M2 PRO</header>
<h1>Can one bot stop without interrupting another agent?</h1>"""
    html+=f"""<p>Across the main RPC matrix, the control interrupted prompts in {interrupted} of {len(pairs)} processes.
The candidate completed {changes} listener changes. The tests held provider streams open and verified actual polls, closure, replies and the original sessions.</p>
<p>Choose the number of active agents. Results combine zero, one and two sibling bots, both initial states and three rounds. Each card has its own scale.</p>"""
    for n in counts:
        html+=f'<button type="button" data-count="{n}" aria-pressed="{str(n==counts[0]).lower()}">{n} agent{"s" if n>1 else ""}</button>'
    for n in counts:
        html+=(f'<section data-size="{n}"'+(' hidden' if n!=counts[0] else '')+'>'
               +panel(pairs,n)+idle_panel(idle,n)+'</section>')
    return html+"""<footer>Local Telegram and provider fixtures only. A first activation can create channel contexts for all agents.
Status and socket closure are observed at about 10 ms resolution. Small groups can have p95 equal to the maximum.
<a href="rpc/summary.md">RPC</a> · <a href="many/summary.md">More bots</a> · <a href="cli/summary.md">CLI</a> · <a href="batch/summary.md">Batch</a> · <a href="soak/summary.md">20 cycles</a> · <a href="empty/summary.md">Last stop</a></footer>
<script>
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{
 document.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
 document.querySelectorAll('section').forEach(x=>x.hidden=x.dataset.size!==b.dataset.count);
});
</script></html>"""


def overview(root):
    """A standalone GitHub preview of the two separate studies."""
    _, _, main = paired(root/"rpc")
    _, _, idle = observations(root/"empty")
    rows = [b for _, b in main]
    first = [r["changes"][0]["active_ms"] for r in rows if not r["initial"] and not r["siblings"]]
    later = [c["active_ms"] for r in rows for i,c in enumerate(r["changes"])
             if c["enable"] and (i or r["siblings"] or r["initial"])]
    stop = [c["stopped_ms"] for r in rows for c in r["changes"] if not c["enable"]]
    ink,green,brown = "#163239","#087568","#984927"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 550" role="img">',
           '<title>ZeroClaw V4 listener timing and resource medians</title>',
           '<rect width="980" height="550" rx="16" fill="#f8f9f4"/>',
           '<g font-family="system-ui, sans-serif" font-size="18">']
    def label(x,y,text,size=18,color=ink,weight=500):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}">{escape(str(text))}</text>')
    label(38,40,"ZEROCLAW   /   V4    ·    RELEASE BUILDS    ·    LOCAL TELEGRAM FIXTURE",15,green,700)
    label(38,84,"Listener changes during active agent turns",32,ink,700)
    label(38,116,f"{len(main)} matched pairs   /   Median time from edit to observed poll or close",17)
    for index, (name,values) in enumerate(zip(
            ("First activation","Other starts","Stop"),(first,later,stop),strict=True)):
        y = 158 + index*36
        t = median(values)
        out.append(f'<rect x="238" y="{y-15}" width="{t*1.25:.2f}" height="16" rx="4" fill="{green}"/>')
        label(38,y,name)
        label(814,y,f"{t:.1f} ms",19,ink,700)
    out.append('<path d="M38 260H940" stroke="#c7d2cf"/>')
    label(38,300,"After the last bot stops",26,ink,700)
    label(38,330,f"{len(idle)} separate pairs    /    Retain dispatcher  →  Rebuild it on the next start",17)
    for col, title in zip((38,190,444,690),("Agents","Next poll, ms","Extra open FDs","Extra footprint, MiB"),strict=True):
        label(col,371,title,17,ink,700)
    for i,n in enumerate(sorted({a["agents"] for a,_ in idle})):
        y = 406+i*38
        label(38,y,n,20,ink,700)
        group = [p for p in idle if p[0]["agents"] == n and not p[0]["siblings"]]
        for j,arm in enumerate(zip(*group)):
            empty = [r for r in arm if not r["initial"]]
            vals = (median(c["active_ms"] for c in transitions(arm,"restart")),
                    median(remainder(r,"fds") for r in empty),
                    median(remainder(r,"footprint") for r in empty)/2**20)
            for x,v in zip((190,444,690),vals,strict=True):
                if not j:
                    label(x+78,y,"→")
                label(x+111*j,y,f"{v:.{2 if x==690 else 0}f}",20,brown if j else green,700)
    label(38,527,"Apple M2 Pro   ·   Memory and descriptor changes after two on/off cycles from zero listeners",16)
    return "\n".join(out+["</g></svg>"])+"\n"


if __name__=="__main__":
    data=ROOT/"results"
    (data/"comparison.html").write_text(render(data))
    (data/"overview.svg").write_text(overview(data))
