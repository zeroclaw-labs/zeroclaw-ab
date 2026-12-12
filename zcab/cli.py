"""Command line: zcab run | report | tasks | probe | selftest | tracelog | channel."""
import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

import json

from . import channelbench, config, report, run, stub_model, tracelog


def cmd_run(args):
    spec = config.load_spec(args.spec)
    r = run.Runner(spec, args.out, tasks=args.tasks, arms=args.arms, rounds=args.rounds)
    print(r.run())
    print("results: %s" % r.session, file=sys.stderr)


def cmd_report(args):
    session = Path(args.session)
    try:
        kind = json.loads((session / "session.json").read_text()).get("kind")
    except (OSError, ValueError) as e:
        raise run.RunError("%s: %s" % (session / "session.json", e))
    if kind == "tracelog":
        print(tracelog.write_report(session))
    elif kind == "channel":
        print(channelbench.write_report(session))
    else:
        print(report.write(session))


def cmd_tracelog(args):
    spec = tracelog.load_spec(args.spec)
    session, text = tracelog.run(spec, args.out, rounds=args.rounds,
                                 progress=lambda line: print(line, file=sys.stderr))
    print(text)
    print("results: %s" % session, file=sys.stderr)


def cmd_channel(args):
    if args.list:
        group = None
        for name, s in channelbench.SCENARIOS.items():
            if s["group"] != group:
                group = s["group"]
                print("%s%s" % ("" if name == next(iter(channelbench.SCENARIOS)) else "\n", group))
            print("  %-22s %s" % (name, s["title"]))
        return
    if not args.spec:
        raise channelbench.ChannelBenchError("a spec file is needed (or --list)")
    spec = channelbench.load_spec(args.spec)
    session, text = channelbench.run(spec, args.out, rounds=args.rounds, scenarios=args.scenarios,
                                     progress=lambda line: print(line, file=sys.stderr))
    print(text)
    print("results: %s" % session, file=sys.stderr)


def cmd_tasks(args):
    for name, t in run.list_tasks().items():
        print("%s (%s)\n  %s\n" % (name, t["category"], t["prompt"]))


def cmd_probe(args):
    with tempfile.TemporaryDirectory(prefix="zcab-probe-") as d:
        session = Path(d)
        (session / ".root").mkdir()
        from . import gateway
        # Port 9 (discard) on loopback: the probe only checks that the relay connects.
        gw = gateway.Gateway(session / "gw.sock", session / "gateway.log", upstream="127.0.0.1:9").start()
        try:
            result = run.probe(session)
        except run.RunError:
            log = session / "probe.log"
            if log.exists():
                print(log.read_text()[-4000:], file=sys.stderr, end="")
            raise
        finally:
            gw.stop()
    for k, v in result.items():
        print("%s: %s" % (k, v))
    sys.exit(1 if result["problems"] else 0)


def cmd_selftest(args):
    """Run two arms on one task against the stub model and check the plumbing end to end."""
    srv, addr = stub_model.start()
    spec = {
        "run": {"name": "selftest", "rounds": 1, "tasks": ["t3_data"], "timeout_secs": 300},
        "model": {"provider_ref": "openai.stub", "upstream": addr,
                  "provider_toml": '[providers.models.openai.stub]\nmodel = "stub"\nuri = "{relay_url}/v1"\n'
                                   'api_key = "stub"\ncontext_window = 400000\n'},
        "arms": {"full": {"binary": args.binary, "description": "default tools"},
                 "shell_only": {"binary": args.binary, "description": "allowed_tools = [\"shell\"]",
                                "risk_profile": {"allowed_tools": ["shell"]}}},
    }
    spec = config.validate(spec, Path.cwd())
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="zcab-selftest-"))
    r = run.Runner(spec, out)
    started = time.time()
    md = r.run()
    srv.shutdown()
    _, rows = report.load(r.session)
    problems = []
    if len(rows) != 2:
        problems.append("expected 2 runs, got %d" % len(rows))
    for row in rows:
        where = "%s/%s" % (row["task"], row["arm"])
        if row["status"] == "error" or row["rc"] != 0:
            problems.append("%s: agent failed (rc=%s); see agent.log" % (where, row["rc"]))
        if row["calls"] != 2:
            problems.append("%s: expected 2 model calls (tool call, then answer), ledger has %d" % (where, row["calls"]))
        if row["gateway"].get("requests", 0) < 2:
            problems.append("%s: expected 2 model requests through the gateway, got %s" % (where, row["gateway"]))
        if row["status"] != "fail" or "answer None" not in row["reason"]:
            problems.append("%s: the check should fail with no answer, got %s: %s" % (where, row["status"], row["reason"]))
        cfg = r.session / "runs" / str(row["round"]) / row["task"] / row["arm"] / "cfg"
        if (cfg / "config.toml").exists():
            problems.append("%s: config.toml was not scrubbed after the run" % where)
        if row.get("telemetry") != "ok" or not row.get("tool_calls"):
            problems.append("%s: expected usage and one tool call, got telemetry=%s tool_calls=%s"
                            % (where, row.get("telemetry"), row.get("tool_calls")))
    if r.session.stat().st_mode & 0o077:
        problems.append("session directory is readable by other users")
    if args.verbose:
        print(md)
    print("session: %s (%.0fs)" % (r.session, time.time() - started))
    if problems:
        print("SELFTEST FAILED")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("SELFTEST PASSED: sandbox probe, gateway, config, ledger, checks and report all worked")
    if not args.out and not args.keep:
        shutil.rmtree(out)


def main(argv=None):
    p = argparse.ArgumentParser(prog="zcab", description="A/B test ZeroClaw agent changes on fixed tasks.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run", help="run an experiment spec")
    s.add_argument("spec")
    s.add_argument("--out", default="results", help="directory for session folders (default: results)")
    s.add_argument("--rounds", type=int, help="override [run] rounds")
    s.add_argument("--tasks", type=lambda v: v.split(","), help="comma-separated task subset")
    s.add_argument("--arms", type=lambda v: v.split(","), help="comma-separated arm subset (at least two)")
    s.set_defaults(fn=cmd_run)
    s = sub.add_parser("report", help="re-render summary.md for a session")
    s.add_argument("session")
    s.set_defaults(fn=cmd_report)
    s = sub.add_parser("tasks", help="list the tasks and their prompts")
    s.set_defaults(fn=cmd_tasks)
    s = sub.add_parser("probe", help="check what a sandboxed process can see")
    s.set_defaults(fn=cmd_probe)
    s = sub.add_parser("tracelog", help="measure what the runtime trace log costs each binary (no model)")
    s.add_argument("spec")
    s.add_argument("--out", default="results", help="directory for session folders (default: results)")
    s.add_argument("--rounds", type=int, help="override [run] rounds")
    s.set_defaults(fn=cmd_tracelog)
    s = sub.add_parser("channel", help="compare a built-in channel with a plugin against a scripted Bot API (no model)")
    s.add_argument("spec", nargs="?")
    s.add_argument("--out", default="results", help="directory for session folders (default: results)")
    s.add_argument("--rounds", type=int, help="override [run] rounds")
    s.add_argument("--scenarios", type=lambda v: v.split(","), help="comma-separated scenario subset")
    s.add_argument("--list", action="store_true", help="list the scenarios and exit")
    s.set_defaults(fn=cmd_channel)
    s = sub.add_parser("selftest", help="end-to-end check with a scripted stub model")
    s.add_argument("--binary", required=True, help="path to a zeroclaw binary")
    s.add_argument("--out", help="keep the session here")
    s.add_argument("--keep", action="store_true", help="keep the temporary session")
    s.add_argument("-v", "--verbose", action="store_true", help="print the report")
    s.set_defaults(fn=cmd_selftest)
    args = p.parse_args(argv)
    try:
        args.fn(args)
    except (config.SpecError, run.RunError, tracelog.TraceLogError, channelbench.ChannelBenchError) as e:
        print("zcab: %s" % e, file=sys.stderr)
        sys.exit(2)
