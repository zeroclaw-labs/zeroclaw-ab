"""Build the offline ZeroClaw V4/V5 study from validated summary and trace data."""
import argparse
from html import escape
import json
import math
from pathlib import Path
from statistics import median

# Same outcomes required by runtime.held_stream and summarize.group.
LIVE = {"v4_live", "v5_live", "shared"}
PAIRS = [
    ("Matched V4 vs V5", "v4_live", "v5_live",
     "Both builds switch between turns using different implementations. V5 migrates the same V4 input before timing starts."),
    ("Registry integration", "v4", "v5",
     "Compare the V4 baseline with the V5 registry and its migrated configuration. Both refuse a change during a turn."),
    ("Live handoff", "v4", "v4_live",
     "Both builds use V4. Only B has the patch that queues a change during a turn."),
    ("Explicit sharing", "v5_live", "shared",
     "Same V5 live binary. A migrates three profiles and writes defaults. B explicitly shares one connection."),
    ("Contributor series", "source_base", "source",
     "The original series includes transport pooling. Its older base predates upstream PR #12952, which brought pooling to V4."),
    ("Transport", "proto", "transport",
     "Compare the series through PR #12455 with the next layer, PR #12456. Both retain the earlier model layout."),
    ("A/A control", "v4", "v4_repeat",
     "Two runs of the same V4 binary in each round show how much the measurements can vary on this host."),
]
PROFILES = {"v4": "V4", "v5_migrated": "V5 migrated", "v5_shared": "V5 shared"}
MIB = 1024 ** 2


def number(value, signed=False):
    digits = 4 if 0 < abs(value) < 0.01 else 3
    sign = "+" if signed and value > 0 else ""
    return sign + f"{value:,.{digits}f}".replace("-", "−")


def bars(label, unit, a, b, exact=None):
    """Values share a zero baseline within each figure. Label each bar directly."""
    def row(side, x):
        pct = 100 * x / (max(a, b) or 1)
        return (f'<div class="row {side}"><b>{side}</b>'
                f'<i aria-hidden="true"><span style="width:{pct:.5f}%"></span></i>'
                f'<span>{number(x)} {unit}</span></div>')

    delta = exact or f"{number(b - a, True)} {unit}"
    return (f'<figure><figcaption>{label}</figcaption>{row("A", a)}{row("B", b)}'
            f'<div class="diff">B − A <strong>{delta}</strong></div></figure>')


def arm_label(side, key, arm):
    handoff = ("Accepted → new model next turn" if key in LIVE
               else "Busy → old model next turn")
    entries = int(arm["connections"])
    sockets = ", ".join(f"{total:,} total / {mixed:,} across models" for total, mixed in arm["tcp_counts"])
    registry = f"{entries} registry " + ("entry" if entries == 1 else "entries")
    return (f'<div class="{side}"><span class="key">{side}</span> <code>{key}</code>'
            f'<small>Schema {int(arm["schema"])} · {registry}</small>'
            f'<strong>{handoff}</strong><small>TCP sockets · {sockets}</small></div>')


def runtime_table(a, b, delta, left, right):
    metrics = [
        ("Daemon ready", "ready_ms"),
        ("Resident memory at ready", "initial_mib"),
        ("Resident memory after turns", "loaded_mib"),
        ("Steady RPC edit", "edit_ms"),
        ("Research first chunk", "agent_first_ms"),
        ("Support first chunk", "support_first_ms"),
        ("Support first chunk during hold", "held_support_first_ms"),
    ]
    if (left in LIVE) == (right in LIVE):
        result = "acceptance" if left in LIVE else "refusal"
        metrics.append((f"Held CLI edit · {result}", "held_cli_ms"))

    rows = []
    for label, key in metrics:
        unit = "MiB" if key.endswith("_mib") else "ms"
        d = delta[key]
        rows.append(
            f'<tr><th scope="row">{label} ({unit})</th>'
            f'<td>{number(a["median"][key])}</td><td>{number(b["median"][key])}</td>'
            f'<td>{number(d["median"], True)}</td>'
            f'<td>{number(d["low95"], True)} to {number(d["high95"], True)}</td></tr>'
        )
    return f"""
    <h3>Daemon and turn timings</h3>
    <p>Readiness includes launch and two <code>initialize</code> RPCs. Memory is a resident set snapshot.
    A and B show medians across runs, using each run’s median for repeated operations.</p>
    <div class="scroll" role="region" aria-label="Paired measurements" tabindex="0">
    <table aria-label="Daemon and turn measurements"><thead><tr>
    <th>Metric</th><th class="A">A</th><th class="B">B</th><th>Paired B − A</th>
    <th>95% interval</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
    <p class="note">The paired column takes the median after subtracting A from B within each round.
    It can differ from the gap between the two medians. Intervals use a bootstrap over rounds.</p>"""


def startup_table(startup, left, right):
    if right == "shared":
        return """
        <h3>CLI startup</h3>
        <p>The CLI test used the same historical V4 input on every binary.
        It did not test an explicitly shared V5 configuration.</p>"""

    rows = []
    for size in sorted({r["size"] for r in startup if r["kind"] == "startup"}):
        samples = [[r for r in startup if r["kind"] == "startup" and r["arm"] == key
                    and r["size"] == size] for key in (left, right)]
        if not samples[0] or len(samples[0]) != len(samples[1]):
            raise ValueError(f"Incomplete startup data for {left}, {right} at {size} rows")
        a, b = (median(r["median_ms"] for r in group) for group in samples)
        rows.append(f'<tr><th scope="row">{size:,} rows · {len(samples[0])} rounds</th>'
                    f'<td>{number(a)}</td><td>{number(b)}</td><td>{number(b - a, True)}</td></tr>')
    if not rows:
        raise ValueError("Use results.json from the startup trace")
    return f"""
    <h3>CLI startup</h3>
    <p>Each <code>zeroclaw providers</code> invocation starts a fresh process on the same historical V4 input.
    Values are medians of round medians after warming the file cache.</p>
    <div class="scroll" role="region" aria-label="Command timings" tabindex="0">
    <table aria-label="CLI startup"><thead><tr><th>Trace log</th><th class="A">A (ms)</th>
    <th class="B">B (ms)</th><th>B − A (ms)</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"""


def comparison(index, pair, summary, startup):
    title, left, right, context = pair
    a, b = (summary["arms"][name] for name in (left, right))
    delta = summary["deltas"][f"{right}_minus_{left}"]
    size = delta["size_bytes"]
    byte_change = f'{size:+,} bytes'.replace("-", "−") if size else "0 bytes"
    figures = [
        bars("Steady edit · median", "ms", a["median"]["edit_ms"], b["median"]["edit_ms"]),
        bars("Support first chunk · p95", "ms", a["pooled_ms"]["support_first_ms"]["95"],
             b["pooled_ms"]["support_first_ms"]["95"]),
        bars("Loaded RSS · median", "MiB", a["median"]["loaded_mib"], b["median"]["loaded_mib"]),
        bars("Stripped binary", "MiB", a["binary"]["size_bytes"] / MIB,
             b["binary"]["size_bytes"] / MIB, byte_change),
    ]
    return f"""
    <section id="panel{index}" class="panel" aria-labelledby="pair{index}">
    <h2 id="pair{index}">{title}</h2><p>{context}</p>
    <div class="held">{arm_label("A", left, a)}{arm_label("B", right, b)}</div>
    <p class="note">A separate CLI edit ran while the Research reply was held open. The current turn
    finished on the old model. Support answered after the CLI exited and before Research finished.
    The CLI time measures the save or refusal. Adoption was checked separately after the turn.
    Only matching edit outcomes have a timing comparison.
    Socket counts cover steady requests and show each distinct combination seen across runs.</p>
    <div class="figures">{''.join(figures)}</div>
    <p class="note">Each pair of bars starts at zero and uses its own scale. B − A compares the values above
    before rounding. The support p95 pools {summary["rounds"] * summary["edits_per_round"]:,} steady turns per case.</p>
    {runtime_table(a, b, delta, left, right).strip()}
    {startup_table(startup, left, right).strip()}
    </section>"""


def profile_table(profiles):
    counts = sorted({row["models"] for row in profiles})
    readings = {len(row.get("config_get_ms", [])) for row in profiles}
    if not counts or len(readings) != 1:
        raise ValueError("Expected a consistent set of profile measurements")
    n = readings.pop()
    timing = (f'The last column includes fresh CLI startup for <code>config get</code> on warm files '
              f'and shows the median of {n} reads.' if n else "")
    groups = []
    for count in counts:
        data = {r["case"]: r for r in profiles if r["models"] == count}
        base = data["v4"]["config_bytes"]
        rows = []
        for i, (key, label) in enumerate(PROFILES.items()):
            row = data[key]
            length = row["config_bytes"]
            diff = f"{length - base:+,}".replace("-", "−") if i else "—"
            cells = f'<th scope="rowgroup" rowspan="3">{count:,}</th>' if not i else ""
            read = f'<td>{number(row["median_ms"])}</td>' if n else ""
            rows.append(f'<tr>{cells}<th scope="row">{label}</th><td>{row["endpoint_fields"]:,}</td>'
                        f'<td>{length:,}</td><td>{diff}</td>{read}</tr>')
        groups.append(f"<tbody>{''.join(rows)}</tbody>")
    return f"""
    <section class="profiles">
    <h2>How the configuration grows</h2>
    <p>This separate test uses one agent per model with identical chat settings.
    It counts endpoint URI fields and measures the entire <code>config.toml</code>.
    Migration writes extra defaults, so file size reflects more than connection sharing. {timing}</p>
    <div class="scroll" role="region" aria-label="Profile measurements" tabindex="0">
    <table aria-label="Configuration per model count"><thead><tr><th>Models</th><th>Layout</th>
    <th>URI fields</th><th>Bytes</th><th>Δ bytes vs V4</th>{'<th>Read (ms)</th>' if n else ''}
    </tr></thead>{''.join(groups)}</table></div></section>"""


STYLE = """
:root{--ink:#132e3b;--muted:#425e6a;--rule:#ccd9dc;--paper:#f4f7f7;--a:#245aa1;--b:#00705c}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.52 system-ui,sans-serif;
     font-variant-numeric:tabular-nums}
main{width:min(100% - 2rem,68rem);margin:auto;padding:1.4rem 0 3rem}
header{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;
       border-bottom:1px solid var(--rule);padding-bottom:1rem;font-weight:650;font-size:.88rem}
header span{display:flex;align-items:center;gap:.6rem}
header span:before{content:"";width:1.5rem;height:.33rem;background:var(--a);
                   box-shadow:.35rem .5rem var(--b);margin:-.5rem .3rem 0 0}
a{color:var(--a);text-underline-offset:.19em}
h1,h2,h3{letter-spacing:-.025em;line-height:1.17;margin:0}
h1{font-size:clamp(2rem,5vw,3.35rem);margin-top:1.5rem}
h2{font-size:1.6rem}
h3{font-size:1.21rem;margin-top:1.7rem}
p{color:var(--muted);margin:.4rem 0 .85rem;max-width:91ch}
code{font:600 .95em ui-monospace,monospace}
fieldset{padding:0;min-width:0;border:none;margin:1.55rem 0 0}
legend{padding:0;font-size:.89rem;font-weight:680;margin-bottom:.48rem}
input{position:absolute;clip-path:inset(50%);height:1px;width:1px}
label{display:inline-block;cursor:pointer;font-size:.89rem;font-weight:550;border:1px solid var(--rule);
      border-radius:1.7rem;background:white;padding:.45rem .82rem;margin:0 .15rem .45rem 0}
label:hover{border-color:var(--ink)}
input:checked + label{background:var(--ink);border-color:var(--ink);color:white}
:focus-visible,input:focus-visible + label{outline:3px solid #946700;outline-offset:2px}
section{background:white;border:1px solid var(--rule);border-radius:1rem;
        padding:clamp(1rem,3vw,2rem);margin:.8rem 0 1.3rem}
.panel{display:none}
.A{--color:var(--a);color:var(--a)}
.B{--color:var(--b);color:var(--b)}
.held,.figures{display:grid;gap:.8rem}
.held{grid-template-columns:repeat(2,1fr);margin:1.2rem 0 .75rem}
.held>div{border-left:3px solid var(--color);padding-left:.85rem}
.held strong{display:block;color:var(--ink);font-size:.95rem}
.key{font-weight:750;display:inline-block;margin-right:.4rem}
small{color:var(--muted);display:block;margin:.16rem 0 .28rem}
.figures{grid-template-columns:repeat(4,1fr);margin:1.25rem 0 .8rem}
figure{background:var(--paper);margin:0;padding:1rem;border-radius:.6rem}
figcaption{font-size:.89rem;font-weight:650;line-height:1.3;margin-bottom:.7rem}
.row{display:grid;align-items:center;grid-template-columns:1ch 1fr 11ch;gap:.52rem;
     margin:.3rem 0;font-size:.85rem}
.row>span{text-align:right;white-space:nowrap}
i{display:block;background:#e0e9e9}
i span{display:block;height:.6rem;background:var(--color)}
.diff{border-top:1px solid var(--rule);margin-top:.73rem;padding-top:.57rem;font-size:.85rem;
      display:flex;justify-content:space-between;gap:.3rem;flex-wrap:wrap}
.note,footer{font-size:.88rem;color:var(--muted)}
.note:last-child{margin-bottom:0}
.scroll{overflow:auto}
.history{display:block;width:100%;min-width:37rem;margin:1rem 0}
table{width:100%;border-collapse:collapse;font-size:.91rem}
th,td{font-weight:450;text-align:right;padding:.62rem .7rem;white-space:nowrap}
thead th{font-weight:650;background:var(--paper)}
th:first-child,th[scope=row]{text-align:left}
.profiles th:nth-child(2){text-align:left}
tbody tr{border-bottom:1px solid #e3ebec}
tbody tr:hover{background:#f6f9fb}
tbody + tbody{border-top:2px solid var(--rule)}
tbody th[scope=rowgroup]{background:var(--paper);font-size:1.05rem;font-weight:700}
footer{overflow-wrap:anywhere}
@media(max-width:64rem){.figures{grid-template-columns:repeat(2,1fr)}}
@media(max-width:38rem){
  main{width:min(100% - 1.4rem,68rem)}
  .figures,.held{grid-template-columns:1fr}
  label{font-size:.85rem;padding:.42rem .65rem}
  td,th{padding:.5rem;font-size:.86rem}
  .scroll{border-right:1px solid var(--rule)}
}
@media print{
  body{background:white;font-size:10pt}
  main{width:100%;padding:0}
  label,input,legend{display:none}
  section{padding:0;border:none}
  .figures{grid-template-columns:repeat(2,1fr)}
  h2,h3,thead{break-after:avoid}
  .held,.figures,tr,.profiles{break-inside:avoid}
  .scroll{overflow:visible}
  td,th{padding:.3rem;font-size:9pt}
  figure{print-color-adjust:exact;-webkit-print-color-adjust:exact}
}
"""


def memory_plot(series):
    """Use a common RSS axis. Label each curve directly at its final reading."""
    colors = {"v4": "#536676", "v4_live": "#245aa1", "v5_live": "#00705c", "shared": "#994025"}
    chart = ['<svg class="history" viewBox="0 0 890 355" role="img" '
             'aria-label="Median daemon memory sampled every 25 edits. Selected values follow in the table.">']
    values = [mib for readings in series.values() for mib in readings.values()]
    step = max(1, math.ceil((max(values) - min(values)) / 7))
    low = math.floor(min(values) / step) * step
    high = max(low + step, math.ceil(max(values) / step) * step)

    def y(mib):
        return 20 + (high - mib) * 280 / (high - low)

    for value in range(low, high + 1, step):
        chart.append(f'<path d="M76 {y(value)}h650" stroke="#ccd9dc"/>'
                     f'<text x="67" y="{y(value)+5}" fill="#425e6a" text-anchor="end">{value} MiB</text>')
    for n in range(0, 501, 125):
        chart.append(f'<text x="{76 + 1.3*n}" y="323" fill="#425e6a" text-anchor="middle">{n}</text>')
    chart.append('<text x="401" y="349" text-anchor="middle" fill="#425e6a">Edits saved</text>')
    last_label = 0
    for i, name in enumerate(sorted(series, key=lambda k: -series[k][500])):
        color = colors[name]
        points = " ".join(f"{76 + n*1.3:.1f},{y(mib):.2f}" for n, mib in series[name].items())
        end = y(series[name][500])
        last_label = min(300 - (len(series) - i - 1) * 20, max(end, last_label + 20))
        chart.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>'
                     f'<path d="M726 {end:.2f}L750 {last_label:.2f}" stroke="{color}"/>'
                     f'<text x="755" y="{last_label+5:.2f}" fill="{color}">{name}</text>')
    return "".join(chart) + "</svg>"


def memory_table(rows):
    if not rows:
        return ""
    body = []
    checkpoints = (0, 25, 125, 250, 375, 500)
    series = {}
    expected = list(range(0, 501, 25))
    for name in ("v4", "v4_live", "v5_live", "shared"):
        runs = [r for r in rows if r["arm"] == name]
        samples = [dict(r["rss_kib"]) for r in runs]
        if sorted(r["round"] for r in runs) != [1, 2, 3, 4] or any(list(s) != expected for s in samples):
            raise ValueError("Expected four complete 500-edit runs per arm")
        series[name] = {k: median(s[k] for s in samples) / 1024 for k in expected}
        values = "".join(f"<td>{series[name][k]:.2f}</td>" for k in checkpoints)
        body.append(f'<tr><th scope="row">{name}</th>{values}</tr>')
    columns = "".join(f"<th>{k:,}</th>" for k in checkpoints)
    return f"""<section><h2>After 500 edits</h2>
    <p>Median daemon RSS in MiB over four runs. Each column is the number of changes saved.
    Research and Support each took one turn at the start and every 25 edits. The turn history
    and allocator are also part of the process, so this cannot establish a leak.</p>
    <div class="scroll" role="region" aria-label="Resident memory history" tabindex="0">
    {memory_plot(series)}
    <table><thead><tr><th>Edits</th>{columns}</tr></thead><tbody>{''.join(body)}</tbody></table>
    </div></section>"""


def render(summary, profiles, startup, memory=None):
    choices = []
    rules = []
    panels = []
    for i, pair in enumerate(PAIRS):
        choices.append(f'<input type="radio" name="pair" id="opt{i}" aria-controls="panel{i}"'
                       f'{" checked" if not i else ""}><label for="opt{i}">{escape(pair[0])}</label>')
        rules.append(f'#opt{i}:checked ~ #panel{i}{{display:block}}')
        panels.append(comparison(i, pair, summary, startup))
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ZeroClaw · Switching an agent’s model · V4 and V5</title>
<style>{STYLE}{''.join(rules)}</style>
</head>
<body><main>
<header><span>ZeroClaw / Local benchmark</span><a href="README.md">Methods, caveats and sources</a></header>
<h1>Switching an agent’s model</h1>
<p><strong>V4 can save a new default while Research is streaming.</strong> The current turn
finishes on the old model. The next uses the new one. Baseline V4 refuses the same edit.
V5 provides optional sharing across model profiles.</p>
<p>Each main case ran {summary["rounds"]:,} times. Each run used two warmup edits, then
{summary["edits_per_round"]:,} timed writes. After each write, Research took one turn
and Support took another. A local server simulated OpenAI Responses over loopback.</p>
<fieldset><legend>Choose a comparison</legend>
{''.join(choices)}
{''.join(panels)}
</fieldset>
{memory_table(memory)}
{profile_table(profiles)}
<footer>Apple M2 Pro · macOS arm64 · Release · Fat LTO · Stripped binaries ·
<code>--no-default-features --features agent-runtime,gateway</code><br>
These measurements cover local runtime behavior. Cloud inference and throughput were outside the study.</footer>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path, help="summary JSON from summarize.py")
    parser.add_argument("profiles", type=Path, help="list from profile_matrix.py")
    parser.add_argument("startup", type=Path, help="results.json from the startup trace")
    parser.add_argument("output", type=Path, help="destination HTML alongside README.md")
    parser.add_argument("--memory", type=Path, help="Optional memory.jsonl for the 500-edit comparison")
    args = parser.parse_args()
    inputs = [json.loads(path.read_text(encoding="utf-8")) for path in
              (args.runtime, args.profiles, args.startup)]
    rows = [json.loads(line) for line in args.memory.read_text().splitlines()] if args.memory else None
    args.output.write_text(render(*inputs, memory=rows), encoding="utf-8")


if __name__ == "__main__":
    main()
