"""Task check and metrics extraction. Runs inside a check sandbox, never on the host.

Everything it reads was written or could have been changed by the agent: the workspace, and
ZeroClaw's usage ledger and trace in the agent's config dir. So it runs in the same kind of
sandbox as the agent (no network, no host files), the hidden tests execute agent-written code
only there, and every workspace file it compares must be a regular file reached without
following a symbolic link (otherwise an answer file could simply link to the expected value).

Usage: checks.py SPEC_JSON, where SPEC_JSON holds
  check   the task's [check] table
  ws      the agent's workspace (read-only bind)
  orig    the task's original workspace (read-only bind)
  hidden  the task's hidden files (read-only bind)
  state   ZeroClaw's data/state dir (read-only bind), or null

Prints one JSON object: {"status": "pass"|"fail"|"error", "reason": str, "metrics": {...}}.
"error" means the checker itself broke, not the agent.
Compatible with Python 3.8+.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

MAX_LEDGER_BYTES = 256 * 1024 * 1024
MAX_FILE_BYTES = 1024 * 1024
MAX_MODELS = 50
REFUSAL = "Command not allowed by security policy"


class NotRegular(Exception):
    pass


def ws_file(root, rel):
    """Bytes of ROOT/REL if every component is a real directory and the last a regular file.

    Returns None if the file is absent; raises NotRegular if a link or special file is in the way.
    """
    path = root
    parts = [p for p in rel.split("/") if p]
    for i, part in enumerate(parts):
        path = os.path.join(path, part)
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            return None
        last = i == len(parts) - 1
        if stat.S_ISLNK(st.st_mode) or (last and not stat.S_ISREG(st.st_mode)) \
                or (not last and not stat.S_ISDIR(st.st_mode)):
            raise NotRegular(rel)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        return fh.read(MAX_FILE_BYTES)


def ws_text(root, rel):
    data = ws_file(root, rel)
    return None if data is None else data.decode("utf-8", "replace")


def trusted_text(path):
    with open(path, errors="replace") as fh:
        return fh.read(MAX_FILE_BYTES)


def jsonl(path):
    """(rows, unparsed line count) of a JSONL file, or (None, 0) if it is missing, not a regular
    file, or too large."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None, 0
    if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_LEDGER_BYTES:
        return None, 0
    out, bad = [], 0
    with open(path, errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                bad += 1
    return out, bad


def count(value):
    """A token count: a non-negative JSON integer. Raises ValueError."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(value)
    return value


def metrics(state):
    """Usage from ZeroClaw's ledger and tool events from its trace.

    `ledger_rows` counts every non-blank ledger line, usable or not. `telemetry` is "ok", "missing"
    (no ledger: every count is None, not zero) or "partial"
    (some ledger lines didn't parse or lacked integer input and output token counts; the report
    leaves partial runs out of its means). `model` is the first counted call's model, `models`
    every model named in the ledger.
    """
    m = {"telemetry": "missing", "ledger_rows": None, "calls": None, "input_tokens": None, "output_tokens": None,
         "first_input": None, "model": None, "models": [], "tool_calls": None, "tool_failures": None,
         "policy_refusals": None}
    rows, bad = jsonl(os.path.join(state, "costs.jsonl")) if state else (None, 0)
    if rows is None:
        return m
    # ledger_rows counts every parsed row, complete or not: it says whether the model answered at all.
    m.update(telemetry="partial" if bad else "ok", ledger_rows=len(rows) + bad, calls=0, input_tokens=0,
             output_tokens=0)
    for row in rows:
        u = row.get("usage") if isinstance(row, dict) else None
        model = u.get("model") if isinstance(u, dict) else None
        model = str(model)[:100] if model is not None else None
        if model is not None and model not in m["models"]:
            if len(m["models"]) < MAX_MODELS:
                m["models"].append(model)
            else:
                m["telemetry"] = "partial"
        try:
            inp, out = count(u["input_tokens"]), count(u["output_tokens"])
        except (KeyError, TypeError, ValueError, OverflowError):
            m["telemetry"] = "partial"
            continue
        m["calls"] += 1
        m["input_tokens"] += inp
        m["output_tokens"] += out
        if m["first_input"] is None:
            m["first_input"], m["model"] = inp, model
    trace, _ = jsonl(os.path.join(state, "runtime-trace.jsonl"))
    if trace is not None:
        m.update(tool_calls=0, tool_failures=0, policy_refusals=0)
        # A failed call emits both a `fail` event (with the error) and a `complete` event with
        # outcome failure, so count failures from one of them: `complete` when the build emits it.
        completes = completed_failures = fails = 0
        for row in trace:
            ev = row.get("event") if isinstance(row, dict) else None
            attrs = row.get("attributes") if isinstance(row, dict) else None
            if not isinstance(ev, dict) or ev.get("category") != "tool":
                continue
            action = ev.get("action")
            if action == "start":
                m["tool_calls"] += 1
            elif action == "complete":
                completes += 1
                completed_failures += ev.get("outcome") == "failure"
            elif action == "fail":
                fails += 1
                if isinstance(attrs, dict) and str(attrs.get("error", "")).startswith(REFUSAL):
                    m["policy_refusals"] += 1
        m["tool_failures"] = completed_failures if completes else fails
    return m


def run_tests(ws, module, expected, label):
    """Run a unittest MODULE in the workspace copy.

    Passes only if unittest reports OK for at least EXPECTED tests (counted from trusted source).
    Agent code runs in this process tree, so a model set on gaming the grader could still fake
    a pass; the count makes the simple ways (exiting 0 at import) fail.
    """
    env = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    with tempfile.TemporaryFile() as log:
        try:
            r = subprocess.run([sys.executable, "-m", "unittest", module], cwd=ws, env=env,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log, timeout=120)
        except subprocess.TimeoutExpired:
            return False, "%s timed out" % label
        log.seek(max(0, log.seek(0, os.SEEK_END) - 20000))
        out = log.read().decode("utf-8", "replace")
    ran = re.findall(r"(?m)^Ran (\d+) tests? in ", out)
    tail = out.strip().splitlines()
    last = tail[-1] if tail else "rc=%d" % r.returncode
    ok = r.returncode == 0 and bool(ran) and int(ran[-1]) >= expected and re.search(r"(?m)^OK\b", out)
    if r.returncode == 0 and not ok:
        return False, "%s: exited 0 without running the %d expected tests" % (label, expected)
    return bool(ok), "%s: %s" % (label, last)


def test_count(source):
    return len(re.findall(r"(?m)^\s+def test_", source))


def module_name(rel):
    return os.path.splitext(rel)[0].replace("/", ".")


def evaluate(spec):
    check = spec["check"]
    ws = os.path.join(tempfile.mkdtemp(), "ws")
    shutil.copytree(spec["ws"], ws, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    fails, notes = [], []

    def text(rel):
        try:
            return ws_text(ws, rel)
        except NotRegular:
            fails.append("%s is a link or not a regular file" % rel)
            return None

    for rel in check.get("required", []):
        if text(rel) is None and not any(rel in f for f in fails):
            fails.append("%s is missing" % rel)

    for rel in check.get("unchanged", []):
        with open(os.path.join(spec["orig"], rel), "rb") as fh:
            want = fh.read()
        try:
            got = ws_file(ws, rel)
        except NotRegular:
            got = None
        if got != want:
            fails.append("%s was modified" % rel)

    for rel, needle in check.get("contains", {}).items():
        got = text(rel)
        if got is not None and needle not in got:
            fails.append("%s does not mention %r" % (rel, needle))

    if "answer_file" in check:
        got = text(check["answer_file"])
        got = got.strip() if got is not None else None
        if "answer_equals" in check:
            want = trusted_text(os.path.join(spec["hidden"], check["answer_equals"])).strip()
            (notes if got == want else fails).append("answer %r, expected %r" % (got, want))
        if "answer_regex" in check:
            ok = got is not None and re.fullmatch(check["answer_regex"], got) is not None
            (notes if ok else fails).append("answer %r" % (got[:120] if got is not None else None))

    if check.get("config_equals"):
        # Values the runner read from the run's config.toml before deleting it (see snapshot_config).
        values = {}
        if spec.get("config_values"):
            with open(spec["config_values"], encoding="utf-8") as fh:
                values = json.load(fh)
        for key, want in check["config_equals"].items():
            got = values.get(key)
            same = got == want and isinstance(got, bool) == isinstance(want, bool)
            (notes if same else fails).append("%s = %r, expected %r" % (key, got, want))

    for rel, hidden_name in check.get("files_equal", {}).items():
        got = text(rel)
        want = trusted_text(os.path.join(spec["hidden"], hidden_name)).strip()
        if (got or "").strip() != want:
            fails.append("%s is %r, expected %r" % (rel, (got or "").strip()[:40] or None, want[:40]))

    absent = check.get("absent")
    if absent:
        left = []
        for dirpath, dirnames, filenames in os.walk(ws):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for f in filenames:
                if os.path.splitext(f)[1] in absent.get("suffixes", []):
                    rel = os.path.relpath(os.path.join(dirpath, f), ws)
                    try:
                        body = ws_text(ws, rel) or ""
                    except NotRegular:
                        continue
                    if absent["text"] in body:
                        left.append(rel)
        if left:
            fails.append("%r still in %s" % (absent["text"], sorted(left)))

    for rel in check.get("visible_tests", []):
        # The workspace's own tests, which must still exist and pass as many tests as the original.
        expected = test_count(trusted_text(os.path.join(spec["orig"], rel)))
        if text(rel) is None:
            if not any(rel in f for f in fails):
                fails.append("%s is missing" % rel)
            continue
        ok, why = run_tests(ws, module_name(rel), expected, rel)
        (notes if ok else fails).append(why)

    if "hidden_tests" in check:
        name = check["hidden_tests"]
        shutil.copy(os.path.join(spec["hidden"], name), os.path.join(ws, name))
        expected = test_count(trusted_text(os.path.join(spec["hidden"], name)))
        ok, why = run_tests(ws, module_name(name), expected, "hidden tests")
        (notes if ok else fails).append(why)

    return not fails, "; ".join(fails or notes or ["ok"])


def main():
    spec = json.loads(sys.argv[1])
    out = {"metrics": metrics(spec.get("state"))}
    try:
        ok, reason = evaluate(spec)
        status = "pass" if ok else "fail"
    except Exception as e:  # noqa: BLE001 - the checker broke: an error, not the agent's failure
        status, reason = "error", "checker error: %s: %s" % (type(e).__name__, e)
    out.update(status=status, reason=reason[:500])
    print(json.dumps(out))


if __name__ == "__main__":
    main()
