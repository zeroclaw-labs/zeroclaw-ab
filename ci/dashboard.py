#!/usr/bin/env python3
"""Generate the static benchmark dashboard from checked-in evidence, offline."""
from hashlib import sha256
from html import escape
from pathlib import Path
from statistics import median

if __package__:
    from . import report
else:
    import report

ROOT = Path(__file__).resolve().parents[1]
ZC = "https://github.com/zeroclaw-labs/zeroclaw"
AB = ZC + "-ab"
FINDINGS = AB + "/tree/main/findings"
require = report.require


def history(root):
    """Only render canonical public bundles from the archive importer."""
    require(not root.is_symlink(), "unsafe results root")
    runs = []
    for folder in sorted(root.glob("*")):
        # Local zcab task sessions share this directory and are never published.
        if not report.matches(folder.name, r"[0-9]+-[0-9]+"):
            continue
        require(not folder.is_symlink() and folder.is_dir(), "unsafe results folder")
        files = {}
        for name, limit in report.LIMITS.items():
            path = folder / name
            require(not path.is_symlink() and path.is_file() and path.stat().st_size <= limit,
                    "missing or unsafe evidence file")
            files[name] = path.read_bytes()
        run = report.loads(files["report.json"])
        manifest = report.loads(files["manifest.json"])
        rows = [report.loads(line) for line in files["runs.jsonl"].splitlines()]
        require(files == report.bundle(run, manifest, rows) and not manifest["smoke"],
                "inconsistent or provisional evidence")
        require(folder.name == f"{run['run_id']}-{run['attempt']}", "wrong results folder")
        runs.append(run)
    return sorted(runs, key=lambda x: (x["measured_at"], x["run_id"]), reverse=True)


def observations(path):
    """Read one local study. Never use manifest values as filesystem paths."""
    matches = [line.split()[0] for line in (path.parent / "SHA256SUMS").read_text().splitlines()
               if line.endswith("  " + path.name)]
    payload = path.read_bytes()
    require(matches == [sha256(payload).hexdigest()], f"checksum mismatch for {path.name}")
    return [report.loads(line) for line in payload.splitlines()]


def table(headings, rows):
    heads = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    body = "".join(f'<tr><th scope="row">{escape(str(label))}</th>'
                   + "".join(f"<td>{escape(str(value))}</td>" for value in values)
                   + "</tr>" for label, *values in rows)
    return f"<table><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table>"


def model_table(root):
    rows = observations(root / "v4-v5/data/turns.jsonl")
    results = []
    for name, arm in (("V4 control", "v4"), ("V4 live", "v4_live"),
                      ("V5 registry", "v5"), ("V5 live", "v5_live")):
        group = [r for r in rows if r["arm"] == arm]
        held = [r["held"] for r in group]
        accepted = sum(e["result"] == "accepted" and e["next_model"] == "new" for e in held)
        elapsed = median(e["write_ms"] for e in held)
        size = group[0]["binary"]["size_bytes"] / 2**20
        results.append((name, f"{accepted}/{len(group)}", f"{elapsed:,.1f}", f"{size:.3f}"))
    return table(("Build", "Switched", "CLI ms", "MiB"), results)


def resource_table(root):
    rows = observations(root / "v4-live-checks/daemon-data/runs.jsonl")
    results = []
    for agents in (1, 16, 64):
        group = [r for r in rows if r["agents"] == agents and r["listeners"] == 1]
        footprint = median(r["held"]["footprint"] for r in group) / 2**20
        cpu = median(r["warmed"]["core_pct"] for r in group)
        fds = median(r["held"]["fds"] for r in group)
        results.append((agents, f"{footprint:.1f}", f"{cpu:.3f}%", fds))
    return table(("Agents", "MiB", "Idle CPU", "Open FDs"), results)


def policy_table(root):
    rows = observations(root / "v4-live-checks/data/runs.jsonl")
    results = []
    for size in (1, 16, 64):
        cases = [r for r in rows if r["case"] == "policy_admit" and r["n"] == size]
        costs = [median(median(r["ns"]) for r in cases if r["arm"] == arm) / 1000
                 for arm in ("stock", "optimized")]
        results.append((size, *(f"{cost:.2f}" for cost in costs)))
    return table(("List size", "Stock µs", "Prototype µs"), results)


def listener_table(root):
    rows = observations(root / "v4-listener-lifecycle/results/rpc/candidate/runs.jsonl")
    changes = [change for row in rows for change in row["changes"]]
    require(all(row["outcome"] == "live_verified" and not row["force_kill"]
                and not row["overlaps"] for row in rows), "unverified listener observation")
    first, later, stop = [], [], []
    for row in rows:
        for i, change in enumerate(row["changes"]):
            if not change["enable"]:
                stop.append(change["stopped_ms"])
            elif i == 0 and not row["initial"] and not row["siblings"]:
                first.append(change["active_ms"])
            else:
                later.append(change["active_ms"])
    timings = table(("Transition", "Edits", "Median ms"), [
        (label, len(values), f"{median(values):.1f}")
        for label, values in (("First bot", first), ("Other starts", later), ("Stop", stop))])
    return (f'<p>{len(changes)} edits with {sum(r["agents"] for r in rows):,} agent turns held open. '
            'The fixture timed the first live poll or observed socket closure.</p>' + timings)


def local_studies(root):
    return f"""
<section id="local">
<p class="eyebrow">Local studies · December 2026</p>
<h2>Live configuration on Apple M2 Pro</h2>
<p class="intro">Release builds on macOS with simulated providers and bots. Compare values within
each study. These medians describe one machine and exclude public network latency.</p>
<div class="grid">
<article><h3>Switching a model mid-turn</h3>
<p>CLI time ends at save or refusal. Both live builds used the new model on the next turn.
The controls returned busy. MiB measures executable size.</p>
{model_table(root)}
<a href="{FINDINGS}/v4-v5">Model trials and build details ↗</a></article>
<article><h3>Starting and stopping a bot</h3>
{listener_table(root)}
<a href="{FINDINGS}/v4-listener-lifecycle/results/rpc">Listener timelines and trials ↗</a></article>
<article><h3>Scaling with one bot</h3>
<p>Physical memory and file descriptors during streaming, plus idle CPU as a share of one core.
Each row covers three fresh processes.</p>
{resource_table(root)}
<a href="{FINDINGS}/v4-live-checks/daemon-data">Full resource matrix ↗</a></article>
<article><h3>Checking tool permissions</h3>
<p>Isolated admission costs per operation, measured as the median of process medians.
The prototype is experimental. Both paths check policy.</p>
{policy_table(root)}
<a href="{FINDINGS}/v4-live-checks/data">Permission probes and uncertainty ↗</a></article>
</div>
</section>"""


def run_details(run):
    job, attempt = run["run_id"], run["attempt"]
    suite, runner = escape(run["suite"]), escape(run["runner"])
    rows = []
    for label, pair in sorted(run["metrics"].items()):
        a, b = pair["baseline"], pair["candidate"]
        values = ["—" if v is None else format(v, ".8g") for v in (a, b)]
        rows.append((label, *values))
    refs = []
    for name in ("baseline", "candidate", "harness"):
        repo = AB if name == "harness" else ZC
        revision = run[name]
        refs.append(f'{name.title()} <a href="{repo}/commit/{revision}"><code>{revision[:10]}</code></a>')
    return f"""<details data-suite="{suite}" data-runner="{runner}" id="run-{job}-{attempt}">
<summary>{suite.title()} · {runner} · #{job} <time>{escape(run["measured_at"])}</time></summary>
<p>{" · ".join(refs)}</p>
{table(("Metric", "Baseline", "Candidate"), rows)}
<p><a href="{AB}/tree/main/results/{job}-{attempt}">Raw measurements ↗</a> ·
<a href="{ZC}/actions/runs/{job}/attempts/{attempt}">Actions log ↗</a></p>
</details>"""


def hosted(runs):
    if not runs:
        return f"""<p class="empty">No hosted runs archived yet.
<a href="{ZC}/actions/workflows/benchmark.yml">View the benchmark workflow ↗</a></p>"""

    def selector(key):
        options = "".join(f"<option>{escape(v)}</option>" for v in sorted({r[key] for r in runs}))
        return f'<label>{key.title()} <select id="{key}"><option value="">All</option>{options}</select></label>'

    return f"""<p class="intro">Compare the two builds within a single run. Each value is a median of
process medians. A dash means no measurement. GitHub may require sign-in to view logs.</p>
<div id="filters" hidden>{selector("suite")}{selector("runner")}
<output id="count" aria-live="polite"></output></div>
{"".join(run_details(run) for run in runs)}
<script>
const filters = document.getElementById('filters');
const entries = Array.from(document.querySelectorAll('details[data-suite]'));
function update() {{
  for (const row of entries) {{
    row.hidden = Array.from(filters.querySelectorAll('select')).some(
      select => select.value && row.dataset[select.id] !== select.value);
  }}
  const count = entries.filter(row => !row.hidden).length;
  document.getElementById('count').textContent = count ? count + ' of ' + entries.length + ' runs' : 'No matching runs';
}}
filters.hidden = false;
filters.addEventListener('change', update);
update();
</script>"""


STYLE = """
:root{color-scheme:light;--ink:#132f35;--accent:#00675e;--muted:#435e62;--line:#d5e1df}
*{box-sizing:border-box}
body{margin:0;font:16px/1.55 system-ui,sans-serif;color:var(--ink);background:#f4f7f6}
main,nav,.hero,footer{width:min(1100px,92vw);margin:auto}
header{background:var(--ink);color:#fff}
nav,footer,#filters:not([hidden]){display:flex;flex-wrap:wrap;align-items:center;gap:1.2rem}
nav{padding:1.2rem 0;border-bottom:1px solid #426067}
.brand{font-weight:800;letter-spacing:.09em;margin-right:auto}
.brand span{color:#ffa58d}
a{color:var(--accent);text-underline-offset:.2em;text-decoration-thickness:.08em}
a:hover{text-decoration-thickness:.15em}
nav a,.hero a{color:#aee8d6}
.hero{padding:2.2rem 0 2.6rem}
h1,h2,h3,p{margin:0}
h1,h2,h3{line-height:1.15;letter-spacing:-.035em}
h1{font-size:clamp(2.2rem,5vw,4rem)}
h2{font-size:clamp(1.5rem,3vw,2rem)}
h3{font-size:1.4rem}
.hero p{color:#d3e2e3;max-width:65ch;margin-top:.85rem}
section{margin:2.4rem 0}
.eyebrow{color:var(--accent);font-size:.78rem;font-weight:750;letter-spacing:.09em;text-transform:uppercase;margin-bottom:.45rem}
.intro,article p,details p{color:var(--muted);max-width:74ch;margin-top:.75rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,425px),1fr));gap:1rem;margin-top:1.2rem}
article,details,.empty{background:white;border:1px solid var(--line);border-radius:12px;padding:1.35rem}
article{display:flex;flex-direction:column}
article a{margin-top:auto;align-self:start;font-weight:600}
.empty{margin-top:1rem;border-left:4px solid var(--accent)}
table{width:100%;border-collapse:collapse;font-size:.92rem;margin:1.3rem 0;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid var(--line);text-align:right;padding:.52rem .26rem;overflow-wrap:anywhere}
th:first-child{text-align:left}
thead{color:var(--muted);background:#eef6f2}
td:last-child{color:var(--accent);font-weight:650}
details{margin:.6rem 0;overflow-wrap:anywhere}
summary{cursor:pointer;font-weight:650}
time{font-size:.85rem;color:var(--muted);font-weight:400;margin-left:.7rem}
#filters{margin:1rem 0}
select{font:inherit;padding:.25em .6em;background:white;border:1px solid var(--muted);border-radius:6px}
footer{border-top:1px solid var(--line);padding:1.6rem 0 2.6rem}
@media(max-width:550px){
  article,details,.empty{padding:1rem .72rem}
  nav{gap:.75rem;font-size:.9rem}
  table{font-size:.81rem}
  td,th{padding:.55rem .15rem}
  time{display:block;margin:0}
  details table{table-layout:fixed}
  details th:first-child{width:42%}
}
"""


def render(root=ROOT):
    runs = history(root / "results")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZeroClaw benchmarks</title><style>{STYLE}</style></head>
<body><header><nav><div class="brand"><span>◈</span> ZEROCLAW</div>
<a href="#hosted">Hosted runs</a><a href="#local">Local studies</a></nav>
<div class="hero"><h1>ZeroClaw benchmarks</h1>
<p>What happens to latency, memory and running agents when a configuration changes?
Follow <a href="{ZC}/issues/13258">the V4 review</a> and explore the measurements.</p></div>
</header><main>
<section id="hosted"><p class="eyebrow">GitHub Actions · {len(runs)} archived</p>
<h2>Hosted run history</h2>
{hosted(runs)}
</section>
{local_studies(root / "findings")}
</main><footer><a href="{AB}">Benchmark repository ↗</a>
<a href="{FINDINGS}">All studies ↗</a><a href="{ZC}">ZeroClaw source ↗</a></footer>
</body></html>
"""


if __name__ == "__main__":
    target = ROOT / "docs" / "index.html"
    content = render()
    target.parent.mkdir(exist_ok=True)
    target.write_text(content, encoding="utf-8")
