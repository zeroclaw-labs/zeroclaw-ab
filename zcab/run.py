"""Run an experiment: every task, for every arm, for every round, each in its own sandbox."""
import contextlib
import ctypes
import fcntl
import hashlib
import json
import os
import random
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from pathlib import Path

from . import config, gateway, report

PKG = Path(__file__).resolve().parent
REPO = PKG.parent
TASKS_DIR = REPO / "tasks"
PYTHON = "/usr/bin/python3"
SBIN_PATH = "/usr/sbin:/usr/bin:/sbin:/bin"
RELAY_PORT = 18931
RELAY_URL = "http://127.0.0.1:%d" % RELAY_PORT
IN_BIN, IN_CFG, IN_HOME, IN_SOCK = "/bench/bin", "/bench/run/cfg", "/bench/home", "/bench/gw.sock"
WORKSPACE = "agents/bench/workspace"
STATE = "data/state"
ROOT_ALLOWED = {"usr", "bin", "sbin", "lib", "lib32", "lib64", "libx32", "etc", "dev", "proc", "tmp",
                "bench", "check"}
HOST_DIRS = ("/home", "/root", "/mnt", "/media", "/srv", "/opt", "/var", "/run", "/snap", "/boot")
AUTH_FILES = ("auth-profiles.json", ".secret_key")
SCRUB_PREFIXES = ("config.toml", "auth-profiles", ".secret_key")
MIN_FREE_BYTES = 2 * 1024 ** 3
MAX_CHECK_OUTPUT = 1024 * 1024
PR_SET_CHILD_SUBREAPER = 36
GITCONFIG = "[user]\n\tname = bench\n\temail = bench@example.invalid\n[init]\n\tdefaultBranch = main\n"
PROBE = r"""
import json, os, socket
def tcp(host, port):
    s = socket.socket(); s.settimeout(3)
    try:
        return s.connect_ex((host, port))
    finally:
        s.close()
def vsock():
    try:
        socket.socket(socket.AF_VSOCK, socket.SOCK_STREAM).close()
        return "allowed"
    except (OSError, AttributeError) as e:
        return "refused"
print(json.dumps({"uid": os.getuid(), "root": sorted(os.listdir("/")),
                  "visible": [p for p in %r if os.path.exists(p)],
                  "direct_internet_errno": tcp("1.1.1.1", 443),
                  "relay_errno": tcp("127.0.0.1", %d), "vsock": vsock(),
                  "cap_eff": [l.split()[1] for l in open("/proc/self/status") if l.startswith("CapEff")][0]}))
"""
COUNT_METRICS = ("ledger_rows", "calls", "input_tokens", "output_tokens", "first_input", "tool_calls",
                 "tool_failures", "policy_refusals")
EMPTY_METRICS = {"telemetry": "missing", "model": None, "models": [], **{k: None for k in COUNT_METRICS}}


class RunError(RuntimeError):
    pass


def log(msg):
    print(msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- tasks

def list_tasks():
    out = {}
    for d in sorted(TASKS_DIR.iterdir()):
        if (d / "task.toml").is_file():
            with open(d / "task.toml", "rb") as fh:
                t = tomllib.load(fh)
            t.setdefault("category", "coding")
            t["dir"] = d
            out[d.name] = t
    return out


def prepare_tasks(session, names, tasks):
    """Copy each task's fixtures and run its setup.py. Task code is trusted and runs on the host."""
    for name in names:
        src, dst = tasks[name]["dir"], session / "tasks" / name
        for sub in ("workspace", "hidden"):
            if (src / sub).is_dir():
                shutil.copytree(src / sub, dst / sub, symlinks=True)
            else:
                (dst / sub).mkdir(parents=True)
        if (src / "setup.py").is_file():
            env = {"PATH": SBIN_PATH, "LANG": "C.UTF-8", "HOME": str(dst), "GIT_CONFIG_NOSYSTEM": "1"}
            subprocess.run([sys.executable, "-I", str(src / "setup.py"), str(dst / "workspace"), str(dst / "hidden")],
                           check=True, env=env, capture_output=True, text=True)


# ---------------------------------------------------------------- sandbox

class TeardownError(RunError):
    """A sandbox's processes could not be confirmed gone."""


_subreaper = False


def become_subreaper():
    """Make orphaned sandbox PID 1s children of this process, so teardown can always find them."""
    global _subreaper
    if not _subreaper:
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
            raise RunError("prctl(PR_SET_CHILD_SUBREAPER): %s" % os.strerror(ctypes.get_errno()))
        if "NSpid:" not in Path("/proc/self/status").read_text():
            raise RunError("this kernel's /proc lacks NSpid (Linux 4.1+), which teardown needs")
        # With SIGCHLD ignored, exited children are reaped at once and their PIDs reused, so
        # neither the launcher's PID nor an orphaned PID 1's would stay reserved.
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        elif signal.getsignal(signal.SIGCHLD) == signal.SIG_IGN:
            raise RunError("SIGCHLD is ignored; run zcab from the main thread")
        _subreaper = True


@contextlib.contextmanager
def sigint_deferred(on_signal=None):
    """For the block's duration, Ctrl-C only sets a flag (and calls ON_SIGNAL); it is raised as
    KeyboardInterrupt when the block ends, so it can never land mid-cleanup. Yields the list of
    signals received so far. If the block raises, that exception wins."""
    if threading.current_thread() is not threading.main_thread():
        yield []
        return
    pending = []

    def handler(signum, frame):
        pending.append(signum)
        if on_signal:
            on_signal()
    old = signal.signal(signal.SIGINT, handler)
    try:
        yield pending
    finally:
        signal.signal(signal.SIGINT, old)
    if pending:
        raise KeyboardInterrupt


def _status(name):
    """(ppid, NSpid list) of /proc/NAME, or None if it is gone or another user's (hidepid)."""
    try:
        text = Path("/proc/%s/status" % name).read_text()
    except (FileNotFoundError, ProcessLookupError):
        return None
    except OSError as e:
        try:
            if os.stat("/proc/" + name).st_uid != os.getuid():
                return None
        except FileNotFoundError:
            return None
        raise TeardownError("cannot read /proc/%s/status: %s" % (name, e))
    fields = dict(line.split(":", 1) for line in text.splitlines() if ":" in line)
    try:
        return int(fields["PPid"]), fields["NSpid"].split()
    except (KeyError, ValueError):
        raise TeardownError("unexpected /proc/%s/status" % name)


def _sandbox_inits(deadline):
    """PIDs (in this process's namespace) of this process's children that are PID 1 of a PID
    namespace nested below this process's own, alive or zombie. Only an orphaned sandbox PID 1
    can be one: every other child lives in this process's namespace, and a live launcher's PID 1
    is the launcher's child. Sandboxes run one at a time, so it is the current sandbox's.

    /proc may belong to an ancestor PID namespace, so PPid is compared with this process's PID
    as that /proc numbers it, and the PID returned is the NSpid entry for this namespace.
    """
    try:
        me = os.readlink("/proc/self")
        names = [n for n in os.listdir("/proc") if n.isdigit()]
    except OSError as e:
        raise TeardownError("cannot read /proc: %s" % e)
    mine = _status(me)
    if mine is None or mine[1][-1] != str(os.getpid()):
        raise TeardownError("/proc does not show this process as expected")
    depth = len(mine[1])
    out = []
    for name in names:
        if time.monotonic() > deadline:
            raise TeardownError("timed out scanning /proc")
        st = _status(name)
        if st and str(st[0]) == me and len(st[1]) > depth and st[1][-1] == "1":
            out.append(int(st[1][depth - 1]))
    return out


def _exited(pid):
    """The exit status of child PID if it has exited, else None. Does not reap it (WNOWAIT), so
    the PID stays reserved for it and can't be reused by another process."""
    res = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    if res is None or res.si_pid == 0:
        return None
    return res.si_status if res.si_code == os.CLD_EXITED else -res.si_status


def _teardown(proc, launched, deadline):
    """Make sure a sandbox is gone: return only once its PID 1, and so its namespace, has exited.

    Runs after every sandbox, however it ended. The unshare launcher has not been reaped (only
    this function reaps it), so its PID is still its own and a plain kill is safe; its
    --kill-child then SIGKILLs PID 1. The launcher is reaped only once it has exited and been
    removed from LAUNCHED, the Ctrl-C handler's list. A PID 1 it didn't reap is then this
    process's child (this process is a child subreaper), alive or a zombie, recognised by its
    PID-namespace level, not by timing; it is killed and reaped, and until it is reaped its PID
    can't be reused either. A PID 1 becomes a zombie only after every other process in its
    namespace has exited. Nothing else is signalled. Raises TeardownError if exit can't be
    confirmed by DEADLINE (time.monotonic()).
    """
    try:
        try:
            os.kill(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        while _exited(proc.pid) is None:
            if time.monotonic() > deadline:
                raise TeardownError("the sandbox launcher did not exit")
            time.sleep(0.05)
        launched.clear()
        _, status = os.waitpid(proc.pid, 0)  # it has exited, so this returns at once
        proc.returncode = os.waitstatus_to_exitcode(status)
        while True:
            inits = _sandbox_inits(deadline)
            if time.monotonic() > deadline:
                raise TeardownError("teardown overran its deadline")
            if not inits:
                return
            for pid in inits:
                try:
                    os.kill(pid, signal.SIGKILL)
                    os.waitpid(pid, os.WNOHANG)
                except (ProcessLookupError, ChildProcessError):
                    pass
            if time.monotonic() > deadline:
                raise TeardownError("sandbox PID 1 %s did not exit" % inits)
            time.sleep(0.05)
    except TeardownError:
        raise
    except Exception as e:  # noqa: BLE001 - anything unexpected means exit is unconfirmed
        raise TeardownError("could not confirm the sandbox exited: %s" % e)


def sandbox(session, spec, log_path=None, out_path=None, timeout=None):
    """Run SPEC in a fresh sandbox and return its exit status (124 on timeout).

    stdout goes to OUT_PATH (or LOG_PATH), stderr to LOG_PATH. Whatever happens (normal exit,
    the sandbox outliving its own timeout by a minute, the launcher dying, an error), once the
    launcher has started this returns or raises only after _teardown has confirmed the sandbox
    is gone, or raised TeardownError. Ctrl-C never interrupts it: it kills the launcher, and
    the KeyboardInterrupt is raised after teardown.
    """
    become_subreaper()
    unshare = shutil.which("unshare", path=SBIN_PATH)
    files, spec_path, launched = [], None, []

    def stop_launcher():
        for pid in launched:  # unreaped until _teardown empties this list, so the PID is its own
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    try:
        with sigint_deferred(stop_launcher) as interrupted:
            fd, spec_path = tempfile.mkstemp(dir=session, prefix=".sandbox-", suffix=".json")
            with os.fdopen(fd, "w") as fh:
                json.dump(dict(spec, root=str(session / ".root")), fh)
            cmd = [unshare, "--user", "--map-root-user", "--net", "--mount", "--pid", "--ipc", "--uts", "--fork",
                   "--kill-child", "--", PYTHON, "-I", str(PKG / "sandbox.py"), spec_path]
            # Only PATH and LANG: the sandbox's PID 1 must not carry the operator's variables.
            env = {"PATH": SBIN_PATH, "LANG": "C.UTF-8"}
            err = out = subprocess.DEVNULL
            if log_path:
                err = out = open(log_path, "ab")
                files.append(err)
            if out_path:
                out = open(out_path, "wb")
                files.append(out)
            proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
            # The launcher is never waited for through proc (that would reap it); _exited() polls
            # it without reaping, and _teardown reaps it.
            rc, failure = None, None
            try:
                launched.append(proc.pid)
                if interrupted:
                    stop_launcher()  # Ctrl-C arrived during the launch
                limit = time.monotonic() + (timeout or spec["timeout"]) + 60
                while (rc := _exited(proc.pid)) is None:
                    if time.monotonic() > limit:
                        rc = 124
                        break
                    time.sleep(0.1)
            except BaseException as e:  # noqa: BLE001 - tear down first, then re-raise
                failure = e
            _teardown(proc, launched, time.monotonic() + 60)
            if failure is not None:
                raise failure
            return rc
    finally:
        for fh in files:
            try:
                fh.close()
            except OSError:
                pass
        if spec_path:
            try:
                os.unlink(spec_path)
            except OSError:
                pass


def base_env(path_prefix=""):
    return {"PATH": path_prefix + "/usr/local/bin:/usr/bin:/bin", "HOME": IN_HOME, "LANG": "C.UTF-8",
            "TERM": "dumb"}


def probe(session):
    spec = {"tmpfs": [IN_HOME], "binds": [{"src": str(session / "gw.sock"), "dst": IN_SOCK}],
            "relay": {"port": RELAY_PORT, "socket": IN_SOCK},
            "cmd": [PYTHON, "-I", "-c", PROBE % (HOST_DIRS, RELAY_PORT)], "env": base_env(), "cwd": "/",
            "uid": os.getuid(), "gid": os.getgid(), "timeout": 60}
    out = session / ".probe.out"
    rc = sandbox(session, spec, log_path=session / "probe.log", out_path=out)
    try:
        result = json.loads(out.read_text().strip().splitlines()[-1])
    except (ValueError, IndexError, OSError):
        raise RunError("sandbox probe failed (rc=%s); see %s" % (rc, session / "probe.log"))
    finally:
        out.unlink(missing_ok=True)
    problems = []
    if result["visible"]:
        problems.append("host directories visible: %s" % result["visible"])
    if set(result["root"]) - ROOT_ALLOWED:
        problems.append("unexpected root entries: %s" % sorted(set(result["root"]) - ROOT_ALLOWED))
    if result["direct_internet_errno"] == 0:
        problems.append("direct internet reachable")
    if result["relay_errno"] != 0:
        problems.append("relay unreachable (errno %s)" % result["relay_errno"])
    if result["uid"] == 0:
        problems.append("the agent would run as uid 0")
    if result["vsock"] != "refused":
        problems.append("AF_VSOCK sockets can be created")
    if int(result["cap_eff"], 16) != 0:
        problems.append("the agent would hold capabilities (CapEff %s)" % result["cap_eff"])
    result["problems"] = problems
    return result


# ---------------------------------------------------------------- helpers

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def real_dir(base, rel):
    """True if BASE/REL is a directory and no component below BASE is a symlink."""
    path = Path(base)
    for part in Path(rel).parts:
        path = path / part
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            return False
        if not stat.S_ISDIR(st.st_mode):
            return False
    return True


CONFIG_VALUES = "config_values.json"


def snapshot_config(cfg, R, keys):
    """Save the values of KEYS (dotted paths) from the run's config.toml for the checker, before
    the file is scrubbed. Only the listed keys are kept; credential-like keys are refused."""
    raw = regular_file(cfg / "config.toml")
    doc = tomllib.loads(raw.decode("utf-8")) if raw is not None else {}
    values = {}
    for key in keys:
        if config.CREDENTIAL_KEY.search(key):
            raise RunError("config_equals may not read a credential key: %s" % key)
        node = doc
        for part in key.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        if isinstance(node, (str, int, float, bool)) or node is None:
            values[key] = node
        else:
            values[key] = repr(node)[:200]
    write_private(R / CONFIG_VALUES, json.dumps(values))


def regular_file(path, limit=1 << 20):
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
        return None
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        return fh.read(limit)


def _writable(path):
    """Undo permission changes the agent made, without following links."""
    for dirpath, dirnames, _ in os.walk(path):
        for d in dirnames:
            p = os.path.join(dirpath, d)
            if not os.path.islink(p):
                os.chmod(p, 0o700)


def remove(path):
    if os.path.islink(path) or not os.path.isdir(path):
        os.unlink(path)
        return
    os.chmod(path, 0o700)
    try:
        shutil.rmtree(path)
    except PermissionError:
        _writable(path)
        shutil.rmtree(path)


def scrub(cfg):
    """Delete the run's credentials (config.toml, auth files and any copies with those prefixes)."""
    os.chmod(cfg, 0o700)
    for name in os.listdir(cfg):
        if name.startswith(SCRUB_PREFIXES):
            remove(cfg / name)


def scrub_fixed(cfg):
    """Delete only the fixed credential names, without following links or recursing; for when
    a process from the run may still be alive."""
    fd = os.open(cfg, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for name in ("config.toml",) + AUTH_FILES:
            try:
                os.unlink(name, dir_fd=fd)
            except FileNotFoundError:
                pass
            except OSError as e:
                log("could not delete %s/%s: %s" % (cfg, name, e))
    finally:
        os.close(fd)


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(text)


def model_name(spec):
    m = re.search(r'(?m)^\s*model\s*=\s*"([^"]+)"', spec["model"]["provider_toml"])
    return m.group(1) if m else spec["model"]["provider_ref"]


def classify(rc, check):
    """Final (status, reason) from the agent's exit status and the checker's result.

    error: the checker failed, or the agent exited non-zero without a completed model call
    (it never really ran). fail: timeouts and other non-zero exits, whatever the workspace
    holds. pass: exit 0 and a passing check.
    """
    if check.get("checker_error") or check["status"] == "error":
        return "error", check["reason"]
    rows = check["metrics"].get("ledger_rows")
    if rc not in (0, 124) and not rows:
        return "error", "agent exited %d before a completed model call; see agent.log" % rc
    if rc == 124:
        return "fail", "timed out (check: %s)" % check["reason"]
    if rc != 0:
        return "fail", "agent exited %d (check: %s)" % (rc, check["reason"])
    return check["status"], check["reason"]


def _count(v):
    return v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0)


def valid_check(obj):
    """True if OBJ is exactly the checker's output schema, with the right types."""
    if not (isinstance(obj, dict) and set(obj) == {"status", "reason", "metrics"}
            and obj["status"] in ("pass", "fail", "error") and isinstance(obj["reason"], str)):
        return False
    m = obj["metrics"]
    if not isinstance(m, dict) or set(m) != set(EMPTY_METRICS) or m["telemetry"] not in ("ok", "missing", "partial"):
        return False
    return (all(_count(m[k]) for k in COUNT_METRICS) and (m["model"] is None or isinstance(m["model"], str))
            and isinstance(m["models"], list) and all(isinstance(x, str) for x in m["models"]))


# ---------------------------------------------------------------- the runner

class Runner:
    def __init__(self, spec, out_dir, tasks=None, arms=None, rounds=None):
        self.spec = spec
        run = spec["run"]
        all_tasks = list_tasks()
        self.task_names = tasks or run.get("tasks") or list(all_tasks)
        unknown = set(self.task_names) - set(all_tasks)
        if unknown:
            raise RunError("unknown tasks: %s (have: %s)" % (", ".join(sorted(unknown)), ", ".join(all_tasks)))
        if arms:
            unknown = set(arms) - set(spec["arms"])
            if unknown:
                raise RunError("unknown arms: %s (have: %s)" % (", ".join(sorted(unknown)), ", ".join(spec["arms"])))
        self.tasks = {n: all_tasks[n] for n in self.task_names}
        self.arms = {n: a for n, a in spec["arms"].items() if not arms or n in arms}
        if len(self.arms) < 2:
            raise RunError("need at least two arms")
        self.rounds = rounds if rounds is not None else run["rounds"]
        if self.rounds < 1:
            raise RunError("rounds must be at least 1")
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        self.session = Path(out_dir).resolve() / ("%s-%s" % (run["name"], stamp))
        self.gw = None

    def preflight(self):
        if not sys.platform.startswith("linux"):
            raise RunError("zcab needs Linux (user, mount, network and PID namespaces)")
        for tool in ("unshare", "pivot_root", "git"):
            if not shutil.which(tool, path=SBIN_PATH):
                raise RunError("%s not found" % tool)
        if not os.access(PYTHON, os.X_OK):
            raise RunError("%s not found; tasks and checks run on the system Python" % PYTHON)
        r = subprocess.run(["unshare", "--user", "--map-root-user", "--net", "true"], capture_output=True, text=True,
                           env={"PATH": SBIN_PATH})
        if r.returncode != 0:
            raise RunError("unprivileged user namespaces are not available: %s" % r.stderr.strip())
        for name, arm in self.arms.items():
            if not os.access(arm["binary"], os.X_OK):
                raise RunError("arm %s: binary not executable: %s" % (name, arm["binary"]))

    def setup(self):
        s = self.session
        s.parent.mkdir(parents=True, exist_ok=True)
        s.mkdir(mode=0o700)
        (s / ".root").mkdir()
        prepare_tasks(s, self.task_names, self.tasks)
        meta_arms = {}
        for name, arm in self.arms.items():
            d = s / "bin" / name
            d.mkdir(parents=True)
            shutil.copy2(arm["binary"], d / "zeroclaw")
            os.chmod(d / "zeroclaw", 0o755)
            meta_arms[name] = {"binary": os.path.basename(arm["binary"]), "sha256": sha256(d / "zeroclaw"),
                               **{k: arm[k] for k in ("description", "risk_profile", "runtime_profile", "agent")
                                  if k in arm}}
            if "extra_toml" in arm:
                meta_arms[name]["extra_toml_sha256"] = hashlib.sha256(arm["extra_toml"].encode()).hexdigest()
            if "model_provider" in arm.get("agent", {}):
                log("warning: arm %s overrides model_provider; compare its observed model in the report" % name)
        model = self.spec["model"]
        self.gw = gateway.Gateway(s / "gw.sock", s / "gateway.log", upstream=model.get("upstream"),
                                  allow_hosts=model.get("allow_hosts", ()),
                                  upstream_routes=model.get("upstream_routes", config.DEFAULT_ROUTES)).start()
        pr = probe(s)
        run = self.spec["run"]
        self.meta = {"name": run["name"], "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                     "model": model_name(self.spec), "provider_ref": model["provider_ref"], "rounds": self.rounds,
                     "tasks": self.task_names, "seed": run["seed"], "arms": meta_arms,
                     "timeout_secs": run["timeout_secs"], "probe": pr,
                     "probe_verdict": "ok: no host directories, no direct network, no vsock, uid %d, no capabilities"
                     % pr["uid"] if not pr["problems"] else "FAILED: " + "; ".join(pr["problems"])}
        self.save_meta()
        if pr["problems"]:
            raise RunError("sandbox probe failed: " + "; ".join(pr["problems"]))

    def save_meta(self):
        write_private(self.session / "session.json", json.dumps(self.meta, indent=1))

    def order(self):
        """Tasks shuffled per round; arm order rotated per task so positions balance as evenly as the counts allow."""
        seed = self.spec["run"]["seed"]
        base = list(self.arms)
        random.Random("%s/arms" % seed).shuffle(base)
        n = len(base)
        block = 0
        for rnd in range(1, self.rounds + 1):
            tasks = list(self.task_names)
            random.Random("%s/%d" % (seed, rnd)).shuffle(tasks)
            for task in tasks:
                k = block % n
                for pos, arm in enumerate(base[k:] + base[:k]):
                    yield rnd, task, arm, pos
                block += 1

    def run_one(self, rnd, task_name, arm_name, pos):
        s, task, arm = self.session, self.tasks[task_name], self.arms[arm_name]
        if shutil.disk_usage(s).free < MIN_FREE_BYTES:
            raise RunError("less than 2 GiB free under %s; stopping" % s)
        R = s / "runs" / str(rnd) / task_name / arm_name
        cfg = R / "cfg"
        shutil.copytree(s / "tasks" / task_name / "workspace", cfg / WORKSPACE, symlinks=True)
        os.chmod(cfg, 0o700)
        write_private(R / "config.generated.toml", config.render(self.spec, arm, RELAY_URL, None))
        auth_dir = self.spec["model"].get("auth_dir")
        run = self.spec["run"]
        spec = {"tmpfs": [IN_HOME],
                "binds": [{"src": str(s / "bin" / arm_name), "dst": IN_BIN},
                          {"src": str(cfg), "dst": IN_CFG, "rw": True},
                          {"src": str(s / "gw.sock"), "dst": IN_SOCK}],
                "files": [{"path": IN_HOME + "/.gitconfig", "content": GITCONFIG}],
                "relay": {"port": RELAY_PORT, "socket": IN_SOCK},
                "cmd": [IN_BIN + "/zeroclaw", "agent", "--config-dir", IN_CFG, "-a", "bench", "-m", task["prompt"]],
                "cwd": IN_CFG + "/" + WORKSPACE, "env": base_env(IN_BIN + ":"),
                "uid": os.getuid(), "gid": os.getgid(), "timeout": run["timeout_secs"],
                **{k: run[k] for k in ("memory_mb", "file_size_mb", "max_processes") if k in run}}
        before = self.gw.snapshot()
        t0 = time.monotonic()
        alive, drained, staged, rc = False, True, {}, None
        # From the first credential write to the scrub, Ctrl-C is only recorded and is raised
        # afterwards (inside sandbox() it kills the launcher), so nothing can skip the scrub.
        with sigint_deferred():
            try:
                # Credentials are written inside the try, so they leave the run dir on every path out.
                write_private(cfg / "config.toml", config.render(self.spec, arm, RELAY_URL, config.api_key(self.spec)))
                if auth_dir:
                    for f in AUTH_FILES:
                        staged[f] = regular_file(os.path.join(auth_dir, f))
                        if staged[f] is not None:
                            fd = os.open(cfg / f, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                            with os.fdopen(fd, "wb") as fh:
                                fh.write(staged[f])
                rc = sandbox(s, spec, log_path=R / "agent.log")
            except TeardownError:
                alive = True
                raise
            finally:
                # Unless teardown failed, every process from the run is gone (its PID namespace
                # died with it), so nothing below races the agent.
                try:
                    drained = self.gw.close_all()
                    if task.get("check", {}).get("config_equals") and not alive:
                        try:
                            snapshot_config(cfg, R, task["check"]["config_equals"])
                        except Exception as e:  # noqa: BLE001 - never let this skip the scrub
                            log("config snapshot failed (%s); the config check will fail" % e)
                    if auth_dir and self.spec["model"].get("refresh_writeback") and not alive:
                        try:
                            self.save_refreshed_login(cfg, auth_dir, staged)
                        except Exception as e:  # noqa: BLE001 - never let this skip the scrub
                            log("auth: could not save the refreshed login (%s); keeping the saved one" % e)
                finally:
                    if alive:
                        scrub_fixed(cfg)  # a process may still be running: touch nothing but fixed names
                    else:
                        scrub(cfg)
        if not drained:
            raise RunError("gateway connections from this run were still open after 10 s; stopping")
        secs = round(time.monotonic() - t0)
        after = self.gw.snapshot()
        check = self.check(s, R, task_name, task)
        status, reason = classify(rc, check)
        row = {"round": rnd, "task": task_name, "category": task["category"], "arm": arm_name, "position": pos,
               "status": status, "reason": reason, "rc": rc, "secs": secs, "check_status": check["status"],
               **check["metrics"], "gateway": {k: after[k] - before[k] for k in after}}
        write_private(R / "result.json", json.dumps(row, indent=1))
        with open(s / "results.jsonl", "a") as fh:
            fh.write(json.dumps(row) + "\n")
        return row

    def save_refreshed_login(self, cfg, auth_dir, staged):
        """Opt-in (refresh_writeback = true): keep an OAuth login the run's ZeroClaw refreshed.

        STAGED holds the auth files as copied into the run. The run's file comes from an
        agent-writable directory, so only auth-profiles.json is taken back, and only if: it
        differs from the staged copy and is a regular file holding a JSON object with the same
        top-level keys; a .secret_key was staged and the run's copy is byte-identical to it, so
        the saved pair stays consistent; and, under a lock that keeps two zcab sessions from
        saving at once, the saved files still match what was staged. It then replaces the saved
        file in one atomic rename.
        """
        name, key = "auth-profiles.json", ".secret_key"
        saved_path, key_path = os.path.join(auth_dir, name), os.path.join(auth_dir, key)
        new, old = regular_file(cfg / name), staged.get(name)
        if new is None or old is None or new == old:
            return
        if staged.get(key) is None or regular_file(cfg / key) != staged[key]:
            log("auth: the run changed or removed %s, or none was saved; keeping the saved login" % key)
            return
        try:
            n, o = json.loads(new), json.loads(old)
        except ValueError:
            log("auth: the run left an unreadable %s; keeping the saved login" % name)
            return
        if not isinstance(n, dict) or not isinstance(o, dict) or set(n) != set(o):
            log("auth: the run's %s doesn't have the saved login's shape; keeping the saved login" % name)
            return
        lock = os.open(os.path.join(auth_dir, ".zcab.lock"), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if regular_file(saved_path) != old or regular_file(key_path) != staged[key]:
                log("auth: the saved login changed during the run; keeping it")
                return
            fd, tmp = tempfile.mkstemp(dir=auth_dir, prefix=".zcab-")
            with os.fdopen(fd, "wb") as fh:
                fh.write(new)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, saved_path)
        finally:
            os.close(lock)
        log("auth: the run refreshed its login; saved %s to %s" % (name, auth_dir))

    def check(self, s, R, task_name, task):
        cfg = R / "cfg"
        if not real_dir(cfg, WORKSPACE):
            return {"status": "fail", "reason": "workspace missing or replaced by a link", "metrics": dict(EMPTY_METRICS)}
        binds = [{"src": str(PKG / "checks.py"), "dst": "/bench/checks.py"},
                 {"src": str(cfg / WORKSPACE), "dst": "/check/ws"},
                 {"src": str(s / "tasks" / task_name / "workspace"), "dst": "/check/orig"},
                 {"src": str(s / "tasks" / task_name / "hidden"), "dst": "/check/hidden"}]
        config_values = None
        if (R / CONFIG_VALUES).is_file() and not (R / CONFIG_VALUES).is_symlink():
            binds.append({"src": str(R / CONFIG_VALUES), "dst": "/check/" + CONFIG_VALUES})
            config_values = "/check/" + CONFIG_VALUES
        state = None
        if real_dir(cfg, STATE):
            binds.append({"src": str(cfg / STATE), "dst": "/check/state"})
            state = "/check/state"
        arg = json.dumps({"check": task.get("check", {}), "ws": "/check/ws", "orig": "/check/orig",
                          "hidden": "/check/hidden", "state": state, "config_values": config_values})
        spec = {"binds": binds, "cmd": [PYTHON, "-I", "/bench/checks.py", arg], "env": base_env(), "cwd": "/",
                "uid": os.getuid(), "gid": os.getgid(), "timeout": 300, "file_size_mb": 64, "memory_mb": 4096,
                "max_processes": 256}
        out = R / ".check.out"
        rc = sandbox(s, spec, log_path=R / "check.log", out_path=out)
        try:
            with open(out, "rb") as fh:
                text = fh.read(MAX_CHECK_OUTPUT).decode("utf-8", "replace")
            result = json.loads(text.strip().splitlines()[-1])
        except (OSError, ValueError, IndexError):
            result = None
        finally:
            out.unlink(missing_ok=True)
        if rc != 0 or not valid_check(result):
            return {"status": "fail", "checker_error": True, "metrics": dict(EMPTY_METRICS),
                    "reason": "checker failed (rc=%s); see check.log" % rc}
        return result

    def run(self):
        self.preflight()
        self.setup()
        total = self.rounds * len(self.task_names) * len(self.arms)
        log("session %s: %d runs" % (self.session, total))
        try:
            for i, (rnd, task, arm, pos) in enumerate(self.order(), 1):
                row = self.run_one(rnd, task, arm, pos)
                log("[%d/%d] round %d %s %s: %s, %s calls, %s input tokens, %ds%s" % (
                    i, total, rnd, task, arm, row["status"].upper(), row["calls"], row["input_tokens"], row["secs"],
                    "" if row["status"] == "pass" else " (" + row["reason"][:80] + ")"))
        except KeyboardInterrupt:
            self.meta["interrupted"] = True
            log("interrupted; writing a partial report")
        finally:
            self.meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self.meta["planned_runs"] = total
            self.save_meta()
            if self.gw:
                self.gw.stop()
        return report.write(self.session)
