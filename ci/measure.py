#!/usr/bin/env python3
"""Run paired, local-only benchmarks on two trusted V4 builds (Python 3.11+)."""
import argparse
from collections import defaultdict
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
import tempfile
from types import SimpleNamespace

FINDINGS = Path(__file__).resolve().parents[1] / "findings"
# The two studies are standalone scripts with their own import roots.
original_path = sys.path.copy()
try:
    sys.path[:0] = [str(FINDINGS / name) for name in ("v4-v5", "v4-listener-lifecycle")]
    import probe
    import runtime
finally:
    sys.path[:] = original_path

ARMS = ("baseline", "candidate")
MAC_SUITES = ("resources", "listeners", "endurance")
POLICY = {"policy_admit": "Admission", "policy_narrow": "Narrowing",
          "delegate": "Delegation", "delegate_drift": "Refused delegation"}
INTERRUPTIONS = {"prompt_interrupted", "prompt_rejected", "edit_refused",
                 "edit_queued_for_reload", "edit_rejected", "epoch_changed",
                 "rpc_disconnected", "session_replaced", "sibling_restarted",
                 "missing_receipt", "saved_only"}


def cases(suite, smoke):
    """Each case defines a pair (agents, sibling bots, target initially enabled)."""
    sizes = (1,) if smoke else (1, 16, 64)
    if suite == "resources":
        return [(n, 0, False) for n in sizes] + [(n, n - 1, True) for n in sizes]
    if suite == "permissions":
        return [(n, 0, False) for n in sizes]
    if suite == "listeners" and not smoke:
        return [(n, s, on) for n in sizes for s in (0, 1, 2) for on in (False, True)]
    if suite == "endurance" and not smoke:
        return [(16, 1, on) for on in (False, True)]
    return [(2 if suite == "models" else 1, 0, False)]


def model_samples(binary, control, smoke):
    edits = 2 if smoke else 24
    row = runtime.measure(binary, "v4" if control else "v4_live", edits, detect_live=control)
    held = row["held"]
    outcome = held["result"]
    live = outcome == "accepted"
    if not (live or control and outcome == "busy") or len(row["samples"]) != edits:
        raise ValueError("invalid model switch outcome")
    return outcome, {
        "RPC edit (ms)": [s["edit_ms"] for s in row["samples"]],
        "Next first chunk (ms)": [s["agent"]["first"] for s in row["samples"]],
        "Held stream save (ms)": [held["write_ms"]] if live else [],
        "Busy refusal (ms)": [] if live else [held["write_ms"]],
        "Support turn during hold (ms)": [held["support"]["done"]],
        "First turn after release (ms)": [held["next_turn"]["done"]],
        "Loaded RSS (MiB)": [row["loaded_rss_kib"] / 1024],
    }


def startup(binary):
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp, runtime.provider() as api:
        home = Path(tmp)
        sock = home / "rpc.sock"
        env = dict(HOME=tmp, PATH=os.defpath, ZEROCLAW_CONFIG_DIR=tmp,
                   ZEROCLAW_DATA_DIR=tmp, ZEROCLAW_SOCKET=str(sock))
        (home / "config.toml").write_text(runtime.render(f"http://127.0.0.1:{api.server_port}/v1"))
        start = runtime.now()
        with subprocess.Popen([binary, "daemon", "--host", "127.0.0.1", "--port", "0"],
                              env=env, cwd=tmp, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as daemon:
            try:
                with runtime.client(sock, daemon):
                    ready = runtime.elapsed(start)
            finally:
                daemon.terminate()
                try:
                    daemon.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    daemon.kill()
                    raise
    return "ok", {"Release executable (bytes)": [binary.stat().st_size],
                  "Launch to RPC initialization (ms)": [ready]}


def policy_samples(binary, n, smoke):
    # Same probe compiled inside each revision's config crate. No optimization patches.
    batches = 2 if smoke else 13
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        result = subprocess.check_output(
            [binary, str(n), str(batches), "2000000"], text=True, timeout=120, cwd=tmp,
            env={"HOME": tmp, "PATH": os.defpath}, stderr=subprocess.DEVNULL)
    samples = {}
    for row in map(json.loads, result.splitlines()):
        if row["case"] in POLICY:
            key = f"{POLICY[row['case']]} size {n} (ns)"
            if key in samples or row["n"] != n or len(row["ns"]) != batches:
                raise ValueError("unexpected permission sample")
            samples[key] = row["ns"]
    if len(samples) != len(POLICY):
        raise ValueError("missing permission sample")
    return "ok", samples


@contextmanager
def sampler(suite):
    if suite not in MAC_SUITES:
        yield None
        return
    if platform.system() != "Darwin":
        raise ValueError("resource counters require a macOS host")
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "usage.dylib"
        subprocess.run(["clang", "-O2", "-Wall", "-Wextra", "-Werror", "-dynamiclib",
                        probe.RESOURCE_DIR / "darwin_resources.c", "-o", lib], check=True)
        yield probe.resources.Sampler(lib)


def channel_samples(binary, control, suite, case, smoke, counters):
    # With zero edits the listener fixture still establishes, loads, holds and
    # releases every session. Neither daemon needs the optional V4 file watcher.
    resources = suite == "resources"
    cycles = 0 if resources else 1 if smoke else 20 if suite == "endurance" else 2
    args = SimpleNamespace(binary=binary, control=control, writer="rpc", cycles=cycles,
                           idle=.25 if smoke else 2, settle=.25, delivery=not resources,
                           batches=1 if smoke else 3)
    row = probe.run(args, counters, *case)
    n, siblings, on = case
    outcome = row["outcome"]
    continued = outcome == ("control_continued" if control else "live_verified")
    if row["force_kill"] or not continued and (resources or not control or outcome not in INTERRUPTIONS):
        raise ValueError("daemon failed continuity checks")
    if continued and (row["overlaps"] or row["disk_enabled"] != on or
                      row["provider_calls"] != n * (2 + 2 * args.batches) or
                      len(row["changes"]) != 2 * cycles):
        raise ValueError("incomplete or overlapping listener cycle")
    held = row["holding"]
    if resources:
        bots = siblings + int(on)
        prefix = f"{n} agent{'s' if n != 1 else ''} / {bots} bot{'s' if bots != 1 else ''}"
        return outcome, {
            f"{prefix} idle CPU (% of one core)": [row["idle"]["core_pct"]],
            f"{prefix} idle footprint (MiB)": [row["idle"]["footprint"] / 2**20],
            f"{prefix} held footprint (MiB)": [held["footprint"] / 2**20],
            f"{prefix} held RSS (MiB)": [held["rss"] / 2**20],
            f"{prefix} held descriptors (count)": [held["fds"]],
            f"{prefix} batch CPU (ms)": [b["cpu_ms"] for b in row["before"]],
        }
    edits = row["changes"] if continued else []
    end = edits[-1]["settled"] if edits else None
    return outcome, {
        "Enable to live poll (ms)": [c["active_ms"] for c in edits if c["enable"]],
        "Disable to observed close (ms)": [c["stopped_ms"] for c in edits if not c["enable"]],
        "Confirmation (ms)": [c["receipt_ms"] for c in edits],
        "Edit CPU (ms)": [c["cost"]["cpu_ms"] for c in edits],
        "Final footprint change (MiB)": [(end["footprint"] - held["footprint"]) / 2**20] if end else [],
        "Final descriptor change (count)": [end["fds"] - held["fds"]] if end else [],
        "Interruption (ms)": [] if continued else [row["interruption_ms"]],
    }


def measure(suite, arm, binary, case, smoke, counters):
    control = arm == "baseline"
    if suite == "models":
        return model_samples(binary, control, smoke)
    if suite == "permissions":
        return policy_samples(binary, case[0], smoke)
    if suite == "size":
        return startup(binary)
    return channel_samples(binary, control, suite, case, smoke, counters)


def summarize(rows):
    groups = defaultdict(lambda: {arm: [] for arm in ARMS})
    for row in rows:
        for label, values in row["samples"].items():
            if not isinstance(values, list) or any(
                    type(v) not in (int, float) or not math.isfinite(v) for v in values):
                raise ValueError("invalid measurement")
            if values:
                groups[label][row["arm"]].append(median(values))
    # Keep failed/inapplicable timings separate from successful observations.
    metrics = {label: {arm: median(v) if v else None for arm, v in pair.items()}
               for label, pair in groups.items()}
    if groups.keys() & {"Held stream save (ms)", "Confirmation (ms)"}:
        successful = {"accepted", "control_continued", "live_verified"}
        rates = {}
        for arm in ARMS:
            observed = [r["outcome"] in successful for r in rows if r["arm"] == arm]
            rates[arm] = 100 * sum(observed) / len(observed)
        metrics["Live adoption (% of processes)"] = rates
    return metrics


def report(suite, rows, metrics):
    pairs = len(rows) // 2
    lines = [f"# ZeroClaw {suite} comparison", "",
             f"{pairs} matched process pair{'s' if pairs != 1 else ''}. "
             "Timing and resource values are medians of process medians. "
             "A dash means no observation of that outcome.", "",
             "| Measurement | Baseline | Candidate |", "|---|---:|---:|"]
    for label, pair in metrics.items():
        cells = ["—" if pair[a] is None else f"{pair[a]:,.4f}".rstrip("0").rstrip(".") for a in ARMS]
        lines.append(f"| {label} | {cells[0]} | {cells[1]} |")
    return "\n".join(lines) + "\n"


def fingerprint(binaries):
    return {k: {"bytes": p.stat().st_size, "sha256": probe.digest(p)}
            for k, p in binaries.items()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--suite", required=True, choices=("models", "size", "permissions", *MAC_SUITES))
    cli.add_argument("--baseline", type=Path, required=True)
    cli.add_argument("--candidate", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--smoke", action="store_true", help="short local check only")
    args = cli.parse_args()
    binaries = {arm: getattr(args, arm).resolve(strict=True) for arm in ARMS}
    if binaries["baseline"].samefile(binaries["candidate"]):
        cli.error("supply a separate executable for each build")
    suite = args.suite
    rounds = 1 if args.smoke or suite == "endurance" else 3
    manifest = dict(suite=suite, smoke=args.smoke, rounds=rounds, binaries=fingerprint(binaries),
                    system=platform.system(), machine=platform.machine(), python=platform.python_version())
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    with sampler(suite) as counters:
        for rnd in range(1, rounds + 1):
            for index, case in enumerate(cases(suite, args.smoke)):
                agents, siblings, initial = case
                order = ARMS if (rnd + index) % 2 else ARMS[::-1]
                for pos, arm in enumerate(order):
                    print(f"{suite} round={rnd} arm={arm} agents={agents} "
                          f"siblings={siblings} initial={initial}", flush=True)
                    outcome, samples = measure(suite, arm, binaries[arm], case, args.smoke, counters)
                    samples = {key: values for key, values in samples.items() if values}
                    rows.append(dict(arm=arm, round=rnd, position=pos, agents=agents, siblings=siblings,
                                     initial=initial, outcome=outcome, samples=samples))
    if manifest["binaries"] != fingerprint(binaries):
        raise ValueError("input binary changed during run")
    metrics = summarize(rows)
    for name, data in (("metrics", metrics), ("manifest", manifest)):
        (args.out / f"{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    with (args.out / "runs.jsonl").open("x") as stream:
        for row in rows:
            print(json.dumps(row, allow_nan=False, separators=(",", ":")), file=stream)
    summary = report(suite, rows, metrics)
    (args.out / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Never copy daemon error text, source paths or command lines into CI logs.
        sys.exit(f"Benchmark failed ({type(error).__name__}). Check the suite and input builds.")
