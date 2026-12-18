"""Trace-log benchmark: what ZeroClaw's runtime trace log costs each binary.

Two measurements, and neither needs a model:

- start-up: how long a one-shot command takes with no trace log, and with a synthetic
  log of N current-format rows already on disk;
- load: one daemon logging under local `GET /health` requests, watched from outside:
  rows that reached the file, events the writer dropped, how often the file was
  replaced, rows that went missing, temp files left behind, bytes written to disk.

Each binary runs directly, on a config directory and a HOME in a private temporary
directory that is removed afterwards. There is no sandbox here: the benchmark starts no
agent and reaches no model, but it does execute the binaries, so use it on builds you
trust.
"""
import ctypes
import hashlib
import json
import os
import platform
import shutil
import signal
import socket
import statistics
import subprocess
import tempfile
import threading
import time
import tomllib
import urllib.request
from pathlib import Path

DEFAULTS = {
    "run": {"name": None, "rounds": 3, "schema_version": 4},
    "startup": {"rows": [0, 200, 20000], "runs": 20, "command": ["providers"]},
    "load": {"caps": [200, 2000], "requests": 3000, "rate": 100, "log_level": "trace", "poll_ms": 10,
             "stop_after": 3},
}
ARM_KEYS = {"binary", "description"}
DROP_WARNING = "writer queue full"
LOST_KEY = "events_lost"
WRITE_FAILED_WARNING = "worker write failed"
STOP_SECS = 20


class TraceLogError(Exception):
    pass


# --- spec --------------------------------------------------------------------------------

def load_spec(path):
    path = Path(path)
    try:
        doc = tomllib.loads(path.read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise TraceLogError("%s: %s" % (path, e))
    return validate(doc, path.parent)


def validate(doc, base):
    spec = {}
    for section, defaults in DEFAULTS.items():
        given = doc.get(section, {})
        if not isinstance(given, dict):
            raise TraceLogError("[%s] must be a table" % section)
        unknown = set(given) - set(defaults)
        if unknown:
            raise TraceLogError("[%s]: unknown key(s) %s" % (section, ", ".join(sorted(unknown))))
        spec[section] = {**defaults, **given}
    unknown = set(doc) - set(DEFAULTS) - {"arms"}
    if unknown:
        raise TraceLogError("unknown table(s) %s" % ", ".join(sorted(unknown)))

    name = spec["run"]["name"]
    if not isinstance(name, str) or not name or not all(c.isalnum() or c in "_-" for c in name):
        raise TraceLogError("[run] name must be letters, digits, _ and -")
    for section, key in (("run", "rounds"), ("startup", "runs"), ("load", "requests"), ("load", "poll_ms")):
        _positive(spec[section][key], "[%s] %s" % (section, key))
    if spec["run"]["schema_version"] not in (3, 4):
        raise TraceLogError("[run] schema_version must be 3 or 4")
    for section, key, least in (("startup", "rows", 0), ("load", "caps", 1)):
        values = spec[section][key]
        if not isinstance(values, list) or any(type(v) is not int or v < least for v in values):
            raise TraceLogError("[%s] %s must be a list of integers, each %d or more" % (section, key, least))
    rate = spec["load"]["rate"]
    if type(rate) not in (int, float) or rate < 0:
        raise TraceLogError("[load] rate must be 0 (unthrottled) or a positive number")
    stop_after = spec["load"]["stop_after"]
    if type(stop_after) not in (int, float) or stop_after < 0:
        raise TraceLogError("[load] stop_after must be 0 or a positive number of seconds")
    command = spec["startup"]["command"]
    if not isinstance(command, list) or not command or not all(isinstance(c, str) for c in command):
        raise TraceLogError("[startup] command must be a list of strings")
    if not isinstance(spec["load"]["log_level"], str):
        raise TraceLogError("[load] log_level must be a string")

    arms = doc.get("arms")
    if not isinstance(arms, dict) or not arms:
        raise TraceLogError("at least one [arms.<name>] table is needed; the first is the baseline")
    spec["arms"] = {}
    for arm, table in arms.items():
        if not isinstance(table, dict) or "binary" not in table:
            raise TraceLogError("[arms.%s] needs a binary" % arm)
        unknown = set(table) - ARM_KEYS
        if unknown:
            raise TraceLogError("[arms.%s]: unknown key(s) %s" % (arm, ", ".join(sorted(unknown))))
        binary = (Path(base) / os.path.expanduser(table["binary"])).resolve()
        spec["arms"][arm] = {"binary": str(binary), "description": table.get("description", "")}
    return spec


def _positive(value, what):
    if type(value) is not int or value <= 0:
        raise TraceLogError("%s must be a positive integer" % what)


# --- pieces that need no binary ----------------------------------------------------------

def synthetic_row(i):
    """One trace row in the current schema, about 700 bytes, with nothing to migrate."""
    return {
        "@timestamp": "2026-01-01T00:00:00.000Z",
        "attributes": {"_file": "crates/example/src/lib.rs", "_line": 42, "detail": "x" * 240},
        "event": {"action": "example.step", "category": "example"},
        "id": "00000000-0000-4000-8000-%012d" % i,
        "message": "synthetic row for a start-up timing run",
        "schema_version": 2,
        "service": {"name": "zeroclaw", "version": "0.0.0"},
        "severity_number": 9,
        "severity_text": "INFO",
        "zeroclaw": {"runtime_profile": "default", "risk_profile": "default"},
    }


def render_config(schema_version, cap=None):
    lines = ["schema_version = %d" % schema_version, "", "[observability]", 'log_persistence = "rolling"']
    if cap is not None:
        lines.append("log_persistence_max_entries = %d" % cap)
    return "\n".join(lines) + "\n"


def parse_ids(data):
    """What a snapshot of the trace file holds: the ids of its complete rows, how many lines
    were not rows, and, for each row in which the writer reports events it could not write,
    the number it reports."""
    lines = data.split(b"\n")[:-1]  # the last piece is empty, or a row still being written
    ids, bad, lost = [], 0, {}
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            ids.append(row["id"])
        except (ValueError, KeyError, TypeError):
            bad += 1
            continue
        if LOST_KEY.encode() in line:
            attributes = row.get("attributes")
            count = attributes.get(LOST_KEY) if isinstance(attributes, dict) else None
            if type(count) is int:
                lost[row["id"]] = count
    return ids, bad, lost


class Watch:
    """Follows snapshots of the trace file and keeps what they show about it.

    Rows are numbered in the order they are first seen. A snapshot whose rows skip a number
    has lost a row from between two rows that are still there, which a rolling trim must
    never do: it may only drop rows from the front.

    A snapshot counts as one replacement when the file's inode number differs from the
    snapshot before, or its first row differs from the last first row seen. The inode
    number alone is not enough: ext4 gives a freed number to the next file created, so a
    writer that replaces the file by renaming a temporary file over it moves between two
    numbers, and after two replacements the number is back where it was. A trim also drops
    rows from the front, which shows either way. Several replacements between two
    snapshots still count as one, and a writer that rewrote the file in place would be
    counted too.
    """

    def __init__(self, cap):
        self.cap = cap
        self.order = {}
        self.replacements = 0
        self.samples = 0
        self.max_rows = 0
        self.min_rows_once_full = None
        self.snapshots_missing_rows = 0
        self.most_rows_missing = 0
        self.snapshots_out_of_order = 0
        self.invalid_lines = 0
        self.lost = {}
        self._full = False
        self._inode = None  # the inode number of the snapshot before
        self._head = None   # the last first row seen in the file with that inode number

    def observe(self, inode, ids, bad, lost=None):
        first = ids[0] if ids else None
        if self._inode is not None and inode != self._inode:
            self.replacements += 1
            self._head = first  # the new file's first row, if it has one yet
        elif first is not None:
            if self._head is not None and first != self._head:
                self.replacements += 1
            self._head = first
        self._inode = inode
        self.samples += 1
        self.invalid_lines = max(self.invalid_lines, bad)
        self.lost.update(lost or {})
        for row in ids:
            if row not in self.order:
                self.order[row] = len(self.order)
        seen = [self.order[row] for row in ids]
        if seen != sorted(seen):
            self.snapshots_out_of_order += 1
        if seen:
            missing = (max(seen) - min(seen) + 1) - len(set(seen))
            if missing > 0:
                self.snapshots_missing_rows += 1
                self.most_rows_missing = max(self.most_rows_missing, missing)
        self.max_rows = max(self.max_rows, len(ids))
        if len(ids) >= self.cap:
            self._full = True
        if self._full:
            lowest = self.min_rows_once_full
            self.min_rows_once_full = len(ids) if lowest is None else min(lowest, len(ids))

    def result(self):
        return {
            "rows_written": len(self.order),
            "file_replacements_seen": self.replacements,
            "max_rows": self.max_rows,
            "min_rows_once_full": self.min_rows_once_full,
            "snapshots": self.samples,
            "snapshots_missing_rows": self.snapshots_missing_rows,
            "most_rows_missing": self.most_rows_missing,
            "snapshots_out_of_order": self.snapshots_out_of_order,
            "invalid_lines": self.invalid_lines,
            "events_lost_reported": sum(self.lost.values()),
        }


def count_warnings(text):
    lines = text.splitlines()
    return {"events_dropped": sum(DROP_WARNING in line for line in lines),
            "writes_failed": sum(WRITE_FAILED_WARNING in line for line in lines)}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --- running a binary --------------------------------------------------------------------

class _RusageV2(ctypes.Structure):
    _fields_ = [("ri_uuid", ctypes.c_uint8 * 16)] + [(name, ctypes.c_uint64) for name in (
        "ri_user_time", "ri_system_time", "ri_pkg_idle_wkups", "ri_interrupt_wkups", "ri_pageins",
        "ri_wired_size", "ri_resident_size", "ri_phys_footprint", "ri_proc_start_abstime",
        "ri_proc_exit_abstime", "ri_child_user_time", "ri_child_system_time",
        "ri_child_pkg_idle_wkups", "ri_child_interrupt_wkups", "ri_child_pageins",
        "ri_child_elapsed_abstime", "ri_diskio_bytesread", "ri_diskio_byteswritten")]


def disk_bytes_written(pid):
    """Bytes the process has written to storage so far, or None where that can't be read."""
    try:
        if platform.system() == "Linux":
            for line in Path("/proc/%d/io" % pid).read_text().splitlines():
                if line.startswith("write_bytes:"):
                    return int(line.split()[1])
        elif platform.system() == "Darwin":
            info = _RusageV2()
            if ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(pid, 2, ctypes.byref(info)) == 0:
                return info.ri_diskio_byteswritten
    except (OSError, ValueError, AttributeError):
        pass
    return None


def _env(home):
    env = {"HOME": str(home), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8"}
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    return env


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _trace_path(cfg):
    return Path(cfg) / "data" / "state" / "runtime-trace.jsonl"


def _new_cfg(work, schema_version, cap=None):
    shutil.rmtree(work, ignore_errors=True)
    cfg = work / "cfg"
    (work / "home").mkdir(parents=True)
    _trace_path(cfg).parent.mkdir(parents=True)
    (cfg / "config.toml").write_text(render_config(schema_version, cap))
    return cfg


def version_of(binary):
    try:
        out = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise TraceLogError("%s --version: %s" % (binary, e))
    if out.returncode != 0:
        raise TraceLogError("%s --version exited %d" % (binary, out.returncode))
    return out.stdout.strip()


def measure_startup(binary, work, spec, rows):
    """Median and fastest wall time, in ms, of the one-shot command with `rows` rows in the log."""
    cfg = _new_cfg(work, spec["run"]["schema_version"], cap=max(rows, 1))
    argv = [binary, "--config-dir", str(cfg)] + spec["startup"]["command"]
    env = _env(work / "home")

    def once():
        started = time.perf_counter()
        rc = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL).returncode
        if rc != 0:
            raise TraceLogError("%s exited %d" % (" ".join(argv[3:]), rc))
        return (time.perf_counter() - started) * 1000

    once()  # lets the binary set the directory up before any log exists
    log = _trace_path(cfg)
    if rows:
        with open(log, "w") as f:
            for i in range(rows):
                f.write(json.dumps(synthetic_row(i), separators=(",", ":")) + "\n")
    once()  # warms the file cache
    times = [once() for _ in range(spec["startup"]["runs"])]
    left = sum(1 for line in open(log, "rb") if line.strip()) if log.exists() else 0
    shutil.rmtree(work, ignore_errors=True)
    return {"median_ms": statistics.median(times), "min_ms": min(times), "rows_after": left}


def measure_load(binary, work, spec, cap):
    """One daemon under local /health requests; see the module docstring for what is recorded."""
    load = spec["load"]
    cfg = _new_cfg(work, spec["run"]["schema_version"], cap=cap)
    log = _trace_path(cfg)
    port = _free_port()
    url = "http://127.0.0.1:%d/health" % port
    err_path = work / "daemon.err"
    watch = Watch(cap)
    reading = threading.Lock()  # the follower and this thread both take snapshots
    stop = threading.Event()
    follower = None
    at_signal = None

    def snapshot():
        with reading:
            try:
                with open(log, "rb") as f:
                    inode = os.fstat(f.fileno()).st_ino
                    ids, bad, lost = parse_ids(f.read())
            except FileNotFoundError:
                return
            watch.observe(inode, ids, bad, lost)

    with open(err_path, "wb") as err:
        daemon = subprocess.Popen(
            [binary, "--config-dir", str(cfg), "--log-level", load["log_level"], "-v",
             "daemon", "-p", str(port), "--host", "127.0.0.1"],
            env=_env(work / "home"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err)
    try:
        deadline = time.time() + 60
        while True:
            try:
                urllib.request.urlopen(url, timeout=1).read()
                break
            except OSError:
                if daemon.poll() is not None or time.time() > deadline:
                    tail = err_path.read_text(errors="replace")[-600:]
                    raise TraceLogError("the daemon did not come up (exit %s): %s" % (daemon.poll(), tail))
                time.sleep(0.2)

        def follow():
            while not stop.is_set():
                snapshot()
                time.sleep(load["poll_ms"] / 1000)

        follower = threading.Thread(target=follow, daemon=True)
        follower.start()
        before = disk_bytes_written(daemon.pid)
        started = time.time()
        failed = 0
        for i in range(load["requests"]):
            try:
                urllib.request.urlopen(url, timeout=10).read()
            except OSError:
                failed += 1
            if load["rate"]:
                wait = started + (i + 1) / load["rate"] - time.time()
                if wait > 0:
                    time.sleep(wait)
        secs = time.time() - started
        time.sleep(load["stop_after"])
        after = disk_bytes_written(daemon.pid)
        snapshot()
        at_signal = len(watch.order)
    finally:
        if daemon.poll() is None:
            daemon.send_signal(signal.SIGTERM)
            try:
                daemon.wait(timeout=STOP_SECS)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait()
        # The follower keeps reading while the daemon stops: under a rolling cap, rows it
        # writes then can be trimmed away again before a single reading at the end.
        stop.set()
        if follower is not None:
            follower.join()

    snapshot()
    result = watch.result()
    result["rows_written_after_stop"] = len(watch.order) - at_signal
    result.update(count_warnings(err_path.read_text(errors="replace")))
    result["requests_failed"] = failed
    result["load_secs"] = round(secs, 2)
    result["temp_files_left"] = sum(".tmp." in name for name in os.listdir(log.parent))
    result["disk_bytes_written"] = None if before is None or after is None else after - before
    shutil.rmtree(work, ignore_errors=True)
    return result


# --- a session ---------------------------------------------------------------------------

def arm_order(names, rnd, index):
    """The order the arms run in for measurement number `index` (from 0) of round `rnd` (from 1).

    The first arm moves on by one from round to round and from one measurement to the
    next, so over as many rounds as there are arms each arm goes first once in every
    measurement. Slow drift on the machine, and anything that favours whichever arm runs
    first, is then spread across the arms.
    """
    start = (rnd - 1 + index) % len(names)
    return names[start:] + names[:start]


def run(spec, out_dir, rounds=None, progress=print):
    if rounds is None:
        rounds = spec["run"]["rounds"]
    _positive(rounds, "--rounds")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    session = Path(out_dir).resolve() / ("%s-%s" % (spec["run"]["name"], stamp))
    session.parent.mkdir(parents=True, exist_ok=True)
    session.mkdir(mode=0o700)
    arms = {}
    for name, arm in spec["arms"].items():
        if not os.access(arm["binary"], os.X_OK):
            raise TraceLogError("arm %s: %s is not an executable file" % (name, arm["binary"]))
        arms[name] = {"binary": os.path.basename(arm["binary"]), "sha256": sha256(arm["binary"]),
                      "version": version_of(arm["binary"]), "description": arm["description"]}
    meta = {"name": spec["run"]["name"], "kind": "tracelog",
            "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rounds": rounds,
            "system": "%s %s" % (platform.system(), platform.machine()),
            "load_average": [_load_average()],
            "startup": spec["startup"], "load": spec["load"], "arms": arms}
    rows = []
    names = list(spec["arms"])
    # The daemon binds a Unix socket under its config directory, and a socket path has to
    # fit in about 100 bytes, so the working directory gets a short path of its own.
    scratch = Path(tempfile.mkdtemp(prefix="zcab-tl-", dir="/tmp" if os.path.isdir("/tmp") else None))
    try:
        for rnd in range(1, rounds + 1):
            plan = [("startup", n) for n in spec["startup"]["rows"]] + [("load", c) for c in spec["load"]["caps"]]
            for index, (kind, size) in enumerate(plan):
                for name in arm_order(names, rnd, index):
                    binary = spec["arms"][name]["binary"]
                    work = scratch / "w"
                    if kind == "startup":
                        data = measure_startup(binary, work, spec, size)
                    else:
                        data = measure_load(binary, work, spec, size)
                    rows.append({"round": rnd, "kind": kind, "size": size, "arm": name, **data})
                    progress("round %d %s %d %s: %s" % (rnd, kind, size, name, _brief(kind, data)))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    meta["load_average"].append(_load_average())
    (session / "session.json").write_text(json.dumps(meta, indent=1) + "\n")
    (session / "results.json").write_text(json.dumps(rows, indent=1) + "\n")
    return session, write_report(session)


def _load_average():
    """The machine's 1-minute load average: timings from a busy machine deserve less trust."""
    try:
        return round(os.getloadavg()[0], 1)
    except (OSError, AttributeError):
        return None


def _brief(kind, data):
    if kind == "startup":
        return "median %.1f ms" % data["median_ms"]
    return "%d rows, %d dropped, %d replacements" % (
        data["rows_written"], data["events_dropped"], data["file_replacements_seen"])


# --- report ------------------------------------------------------------------------------

def _median(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    return statistics.median(values) if values else None


def _num(value, fmt="%d"):
    return "n/a" if value is None else (fmt % value if fmt != "%d" else "{:,}".format(round(value)))


def _stop_note(load):
    seconds = load.get("stop_after", 3)
    return "at once" if not seconds else "after %g s" % seconds


def _load_note(load):
    if not load or len(load) != 2 or None in load:
        return ""
    return " The machine's 1-minute load average was %.1f at the start and %.1f at the end." % tuple(load)


def render(meta, rows):
    names = list(meta["arms"])
    base = names[0]
    out = ["# %s" % meta["name"], "",
           "Trace-log benchmark, %s, %d round(s), on %s. Figures are medians over the rounds."
           % (meta["started"][:10], meta["rounds"], meta["system"])
           + _load_note(meta.get("load_average")), "",
           "| Arm | Binary | Version | sha256 | Description |", "|---|---|---|---|---|"]
    for name in names:
        arm = meta["arms"][name]
        out.append("| `%s`%s | %s | %s | `%s` | %s |" % (
            name, " (baseline)" if name == base else "", arm["binary"], arm["version"],
            arm["sha256"][:12], arm["description"]))

    if meta["startup"]["rows"]:
        out += ["", "## Start-up", "",
                "Wall time of `zeroclaw %s` with this many current-format rows already in the trace log: "
                "the median of %d runs, then the fastest single run. On a busy machine the fastest run "
                "is the steadier figure." % (" ".join(meta["startup"]["command"]), meta["startup"]["runs"])]
        for title, key, pick in (("Median", "median_ms", statistics.median), ("Fastest run", "min_ms", min)):
            out += ["", "| %s, rows in the log | " % title + " | ".join("`%s`" % n for n in names) + " |",
                    "|---|" + "---|" * len(names)]
            for size in meta["startup"]["rows"]:
                figures = {}
                for name in names:
                    values = [r[key] for r in rows if r["kind"] == "startup" and r["size"] == size and r["arm"] == name]
                    figures[name] = pick(values) if values else None
                cells = []
                for name in names:
                    cell = _num(figures[name], "%.1f ms")
                    if name != base and figures[name] is not None and figures[base]:
                        cell += " (%+.1f ms)" % (figures[name] - figures[base])
                    cells.append(cell)
                out.append("| %s | %s |" % ("{:,}".format(size), " | ".join(cells)))

    load = meta["load"]
    pace = "%s a second" % load["rate"] if load["rate"] else "back to back"
    for cap in load["caps"]:
        out += ["", "## Load, `log_persistence_max_entries = %d`" % cap, "",
                "One daemon at `--log-level %s`, %s `GET /health` requests sent %s, then SIGTERM %s."
                % (load["log_level"], "{:,}".format(load["requests"]), pace, _stop_note(load)), "",
                "| | " + " | ".join("`%s`" % n for n in names) + " |", "|---|" + "---|" * len(names)]
        per_arm = {n: [r for r in rows if r["kind"] == "load" and r["size"] == cap and r["arm"] == n] for n in names}
        lines = [
            ("Seconds to send the requests", "load_secs", "%.1f s"),
            ("Rows that reached the file", "rows_written", "%d"),
            ("Of those, written after the stop signal", "rows_written_after_stop", "%d"),
            ("Events dropped (`%s`)" % DROP_WARNING, "events_dropped", "%d"),
            ("Events the log reports as lost", "events_lost_reported", "%d"),
            ("Times the file was replaced (seen)", "file_replacements_seen", "%d"),
            ("Most rows in the file", "max_rows", "%d"),
            ("Fewest rows once full", "min_rows_once_full", "%d"),
            ("Temp files left after stopping", "temp_files_left", "%d"),
        ]
        for label, key, fmt in lines:
            out.append("| %s | %s |" % (label, " | ".join(_num(_median(per_arm[n], key), fmt) for n in names)))
        cells, per_row = [], []
        for n in names:
            written = _median(per_arm[n], "disk_bytes_written")
            reached = _median(per_arm[n], "rows_written")
            cells.append("n/a" if written is None else "{:,.0f} MB".format(written / 1e6))
            per_row.append("n/a" if written is None or not reached else "%.1f KB" % (written / reached / 1e3))
        out.append("| Daemon disk writes | %s |" % " | ".join(cells))
        out.append("| Daemon disk writes per row | %s |" % " | ".join(per_row))
        worst = {key: max((r[key] for n in names for r in per_arm[n]), default=0)
                 for key in ("snapshots_missing_rows", "snapshots_out_of_order", "invalid_lines", "writes_failed", "requests_failed")}
        out += ["", "Across every run at this cap: snapshots with a row missing from between two surviving rows %d, "
                "snapshots out of order %d, invalid lines %d, failed writes %d, failed requests %d."
                % (worst["snapshots_missing_rows"], worst["snapshots_out_of_order"], worst["invalid_lines"],
                   worst["writes_failed"], worst["requests_failed"])]
    return "\n".join(out) + "\n"


def write_report(session):
    session = Path(session)
    meta = json.loads((session / "session.json").read_text())
    rows = json.loads((session / "results.json").read_text())
    text = render(meta, rows)
    (session / "summary.md").write_text(text)
    return text
