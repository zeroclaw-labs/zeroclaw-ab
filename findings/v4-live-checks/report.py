from pathlib import Path
from statistics import median
from html import escape
import json, collections
from resource_charts import render
data = collections.defaultdict(list)
for study in ('data','listener-data','race-data'):
    for line in Path(study,"runs.jsonl").read_text().splitlines():
        r=json.loads(line)
        if study == 'race-data':
            for name in ('read_p50_ns','read_p95_ns','read_p99_ns','edit_ns','cycle_ns'):
                x = r[name]
                data[name,r['arm'],r['reads_per_thread']*4].append(median(x) if isinstance(x,list) else x)
        else:
            data[r['case'],r['arm'],r['n']].append(median(r["ns"]))
def fmt(ns):
    return f'{ns:,.1f} ns' if ns<1000 else f'{ns/1000:,.2f} µs'
def bars(label, values, formatter=fmt):
    maximum=max(v for _,v in values) or 1
    text='<div class="block"><b>'+label+'</b>'
    for i,(name,v) in enumerate(values):
        text+=f'<div class="row"><span>{escape(name)}</span><div class="rail"><div class="bar c{i}" style="width:{100*v/maximum:.3f}%"></div></div><strong>{formatter(v)}</strong></div>'
    return text+'</div>'
def sample(key,arm,n):
    return median(data[key,arm,n])
def card(n):
    rows=[('Alias lookup','route_static','route_view','Static','Checked'),
    ('Peer admission','acl_dynamic','acl_view','Resolve each time','Prepared list'),
    ('Tool admission','policy_admit','policy_admit','Candidate','Experiment'),
    ('Tool admission after narrowing','policy_narrow','policy_narrow','Candidate','Experiment'),
    ('Message round trip','message_roundtrip','message_roundtrip','Shared token','Child token'),
    ('Start all listener tasks','listener_setup','listener_setup','Shared token','Child token')]
    return ''.join(bars(f,[(x,sample(a,'stock',n)),(y,sample(b,'stock' if a!=b else 'optimized',n))]) for f,a,b,x,y in rows)
def race(n):
    return ''.join(bars(title,[(s,sample(v,k,n)) for s,k in [('On demand','stock'),('Two locks','view'),('Paired','paired'),('Pinned','pinned')]]) for title,v in [('Read p50','read_p50_ns'),('Read p95','read_p95_ns'),('Read p99','read_p99_ns'),('Edit','edit_ns'),('Whole cycle','cycle_ns')])
def panel(name,choices,func,default):
    labels=''.join(f'<button type="button" aria-pressed="{str(n==default).lower()}" data-count="{n}">{t}</button>' for n,t in choices)
    return '<section><h2>'+name+'</h2>'+labels+''.join(f'<div class="grid" data-size="{n}"'+(' hidden' if n!=default else '')+'>'+func(n)+'</div>' for n,_ in choices)+'</section>'
p='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ZeroClaw V4 performance</title>
<style>body{color:#152d2c;background:#f7f8f3;max-width:1100px;margin:auto;padding:42px 5vw;font:16px/1.55 system-ui,sans-serif}header{font-size:13px;letter-spacing:.1em}h1{font-size:clamp(34px,5vw,64px);letter-spacing:-.053em;line-height:1.05;max-width:800px}p{max-width:800px;color:#475958}button{background:white;border:1px solid #cbd5d2;border-radius:6px;padding:10px 16px;color:inherit;font-weight:bold;cursor:pointer;margin:3px}button[aria-pressed=true]{background:#153436;color:white}section{border-top:1px solid #becac7;margin:2rem 0}h2{letter-spacing:-.035em}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:14px;margin-top:16px}[hidden]{display:none}.block{background:white;padding:18px;border-radius:9px}.row{display:grid;grid-template-columns:120px auto 100px;gap:8px;margin-top:12px;align-items:center;font:14px system-ui}.row strong{text-align:right;font-variant-numeric:tabular-nums}.rail{background:#ebefed}.bar{height:11px}.c0{background:#859598}.c1{background:#157473}.c2{background:#34629b}.c3{background:#bc6626}footer{border-top:1px solid #becac7;padding-top:20px}a{color:#146665}</style>
<header>ZEROCLAW / V4 &nbsp; · &nbsp; RELEASE BENCHMARK &nbsp; · &nbsp; APPLE M2 PRO</header>
<h1>What do live changes cost as agents scale?</h1>
<p>Shorter bars mean a smaller value. The scale resets for each card. No external models or live messaging accounts were used.</p>'''
p+=render(panel,bars)
p+='<p>Below, size sets the number of aliases or allowed commands for the component probe. Candidate refers to the V4 draft. Experiment changes comparisons inside the policy check. The listener simulation compares two ways to cancel the same number of tasks.</p>'
p+=panel("Individual checks and listener tasks",[(1,"1"),(16,"16"),(64,"64")],card,16)
p+='<p>Four readers share 16 aliases. A writer alternates restrictions and unrelated edits. Paired uses the same read lock for publication identity and matching. Pinned keeps an immutable reference and releases the lock before matching. Read percentiles are computed from individual checks. An edit excludes disk writes. A whole cycle includes synchronization.</p>'
p+=panel("Readers during a live edit",[(16,"16 reads per edit"),(1024,"1,024 reads per edit")],race,1024)
p+='''<footer>12 paired rounds for checks and listeners, 30 rounds for concurrent edits. <a href="README.md">Method</a> · <a href="PLAN.md">Plan</a> · <a href="race-data/summary.md">Intervals</a></footer><script>
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{let s=b.closest('section');s.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b));s.querySelectorAll('[data-size]').forEach(x=>x.hidden=x.dataset.size!==b.dataset.count)})
</script></html>'''
Path("comparison.html").write_text(p)
