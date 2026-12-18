#!/usr/bin/env python3
"""A short tour of zcab on your own machine: no model, no API key, a few minutes.

    ./demo/run.py BASELINE CANDIDATE            # two zeroclaw binaries to compare
    ./demo/run.py master=bin/a pr=bin/b         # the same, with your own arm names
    ./demo/run.py BINARY                        # one binary as two arms: a sample of the noise

It runs zcab's own commands and prints each one first, so every step can be repeated by
hand. See demo/README.md for what each step shows and how to read the output.
"""
import argparse
import json
import os
import platform
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAME_AGAIN = "same-again"
# After Ctrl-C, how long a zcab command gets to stop its daemon or take its sandbox down.
# zcab itself gives a daemon 20 seconds to stop.
CLEANUP_SECS = 30

# Small enough to finish in two or three minutes, large enough to fill the default 200-row
# log and keep it full for most of the load. Three rounds, so that each figure is a true
# median and one round disturbed by something else on the machine can't set it.
SIZES = {
    "default": {"rounds": 3, "rows": [0, 20000], "runs": 10, "requests": 1000},
    "quick": {"rounds": 1, "rows": [0, 2000], "runs": 5, "requests": 300},
}


class DemoError(Exception):
    pass


def parse_arms(values):
    """[(name, absolute binary path)] from BINARY or NAME=BINARY arguments; the first is the baseline."""
    arms = []
    for i, value in enumerate(values):
        name, sep, path = value.partition("=")
        # A path may itself hold "=". NAME=PATH only counts when the whole argument is not a
        # file and NAME can be a TOML table name as it stands: ASCII letters, digits, _ and -.
        named = bool(sep) and bool(name) and not os.path.exists(os.path.expanduser(value))
        if named and not (name.isascii() and all(c.isalnum() or c in "_-" for c in name)):
            if os.path.exists(os.path.expanduser(path)):
                raise DemoError("%s can't be an arm name: use ASCII letters, digits, _ and -" % name)
            named = False
        if not named:
            name, path = ("baseline" if i == 0 else "candidate" if i == 1 else "candidate%d" % i), value
        elif name == SAME_AGAIN:
            raise DemoError("the name %s is kept for a binary the demo runs as two arms; choose another" % SAME_AGAIN)
        binary = Path(os.path.expanduser(path)).resolve()
        if not binary.is_file() or not os.access(binary, os.X_OK):
            raise DemoError("%s is not an executable file" % path)
        if name in [n for n, _ in arms]:
            raise DemoError("two arms are called %s; name them with NAME=BINARY" % name)
        arms.append((name, binary))
    if len(arms) == 1:
        arms.append((SAME_AGAIN, arms[0][1]))
    return arms


def spec_text(arms, size):
    """A trace-log spec for these arms.

    json.dumps writes lists and, with ensure_ascii off, strings the way TOML reads them: it
    escapes only quotes, backslashes and control characters, and leaves other text as it is.
    """
    lines = [
        "# Written by demo/run.py. Rerun it with: ./zcab.py tracelog <this file>",
        "[run]", 'name = "demo-trace-log"', "rounds = %d" % size["rounds"], "",
        "[startup]", "rows = %s" % json.dumps(size["rows"]), "runs = %d" % size["runs"], "",
        "[load]", "caps = [200]", "requests = %d" % size["requests"], "rate = 100",
    ]
    for name, binary in arms:
        lines += ["", "[arms.%s]" % name, "binary = %s" % json.dumps(str(binary), ensure_ascii=False)]
        if name == SAME_AGAIN:  # only parse_arms gives an arm this name, for a second run of the first binary
            lines.append('description = "the baseline binary again: any difference is noise"')
    return "\n".join(lines) + "\n"


def step(number, total, title):
    print("\n== %d/%d  %s ==" % (number, total, title), flush=True)


def show(*argv):
    """Run python3 with these arguments from the repository root, printing the command first.

    The line printed is what to type by hand from the repository root, quoted for a shell;
    what runs is the same thing on the interpreter that is running this script, so a
    too-old `python3` on PATH can't get in the way. Returns the exit code.
    """
    argv = [str(a) for a in argv]
    typed = argv if argv[0].startswith("./") else ["python3"] + argv
    print("$ " + shlex.join(typed), flush=True)
    child = subprocess.Popen([sys.executable] + argv, cwd=ROOT)
    try:
        return child.wait()
    except KeyboardInterrupt:
        finish(child)
        raise


def finish(child):
    """Let an interrupted zcab command stop its daemon, take its sandbox down and remove its files.

    Ctrl-C in a terminal reaches the command as well as this script, and subprocess.run would
    kill it a quarter of a second later. A signal sent to this script alone has not reached
    the command, so it is passed on if the command is still running after CLEANUP_SECS.
    """
    passed_on = False
    deadline = time.monotonic() + CLEANUP_SECS
    while True:
        try:
            child.wait(timeout=max(deadline - time.monotonic(), 0))
            return
        except KeyboardInterrupt:  # Ctrl-C again: the command has had that one too
            continue
        except subprocess.TimeoutExpired:
            if passed_on:
                child.kill()
                child.wait()
                return
            child.send_signal(signal.SIGINT)
            passed_on = True
            deadline = time.monotonic() + CLEANUP_SECS


def sessions(out):
    """The demo's trace-log session folders under `out`, which may not exist yet."""
    folder = out if out.is_absolute() else ROOT / out
    return set(folder.glob("demo-trace-log-*"))


def main(argv=None):
    p = argparse.ArgumentParser(description="A short tour of zcab: unit tests, a live trace-log A/B, "
                                            "and on Linux the sandbox probe and self-test.")
    p.add_argument("binaries", nargs="+", metavar="BINARY",
                   help="a zeroclaw binary, or NAME=BINARY; the first is the baseline")
    p.add_argument("--quick", action="store_true", help="a smaller run, under half a minute: for trying the demo itself")
    p.add_argument("--out", help="directory for the trace-log session folder (default: results/ in this repository)")
    args = p.parse_intermixed_args(argv)
    if sys.version_info < (3, 11):
        sys.exit("demo: zcab needs Python 3.11 or later; this is %s" % platform.python_version())
    try:
        arms = parse_arms(args.binaries)
    except DemoError as e:
        sys.exit("demo: %s" % e)

    # zcab runs from the repository root, so a folder given here is pinned to where it was typed.
    out = Path(os.path.expanduser(args.out)).resolve() if args.out else Path("results")

    linux = platform.system() == "Linux"
    total = 4 if linux else 2
    failed = []
    started = time.time()
    zcab = "./zcab.py"
    print("Each command below runs from %s." % ROOT)
    on_path = shutil.which("python3")
    if not on_path or os.path.realpath(on_path) != os.path.realpath(sys.executable):
        print("They run on %s, not the python3 on PATH: to repeat one by hand, start it with that." % sys.executable)

    step(1, total, "Unit tests: every task check, the statistics and the report (Linux or macOS)")
    if show("-m", "unittest", "discover", "-s", "tests"):
        failed.append("unit tests")

    size = SIZES["quick" if args.quick else "default"]
    step(2, total, "Trace-log A/B, live: %s. No agent and no model." % " against ".join(n for n, _ in arms))
    # One file, rewritten by every demo: run one demo at a time in a checkout.
    spec = ROOT / "experiments" / "demo-trace-log.toml"
    spec.parent.mkdir(exist_ok=True)
    spec.write_text(spec_text(arms, size))
    print("The spec is %s:\n" % spec.relative_to(ROOT))
    print("".join("    %s\n" % line for line in spec.read_text().splitlines()))
    earlier = sessions(out)
    if show(zcab, "tracelog", spec.relative_to(ROOT), "--out", out):
        failed.append("trace-log A/B")
    new = sorted(sessions(out) - earlier)

    if linux:
        step(3, total, "Sandbox probe: what can an agent see and reach from inside a run?")
        probe_failed = show(zcab, "probe")
        if probe_failed:
            failed.append("sandbox probe")
        step(4, total, "Agent A/B through the sandbox, with a scripted stand-in for the model")
        if probe_failed:
            print("Skipped: the self-test starts with the same probe, which has just failed.")
        else:
            print("Two arms on one binary: the default tools against shell only. The stand-in model makes one\n"
                  "shell call and stops, so every run fails its check. What this step shows is the path a\n"
                  "real run takes: sandbox, gateway, generated config, usage ledger, check and report.\n")
            if show(zcab, "selftest", "--binary", arms[-1][1], "-v"):
                failed.append("agent self-test")
    else:
        print("\nSkipped on %s: the sandbox probe and the agent self-test need Linux (unprivileged user\n"
              "namespaces). findings/2026-12-builtin-guide/ has real agent A/B reports on three models."
              % platform.system())

    print("\n== Done in %d s ==" % (time.time() - started))
    if failed:
        sys.exit("demo: failed: %s" % ", ".join(failed))
    if new:
        # Relative to the repository root only when that is where the demo was started.
        report = new[-1] / "summary.md"
        if Path.cwd() == ROOT and not out.is_absolute():
            report = report.relative_to(ROOT)
        print("The trace-log report is %s." % report)
    if linux:
        print("The self-test's report is the one printed above; its session folder was temporary.")
    print("Next, for an agent A/B: copy examples/two-binaries.toml to experiments/, point it at your\n"
          "binaries and a model, and run ./zcab.py run on it.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\ndemo: stopped", file=sys.stderr)
        sys.exit(130)
