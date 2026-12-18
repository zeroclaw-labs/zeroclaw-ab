#!/usr/bin/env python3
"""Measure one Telegram alias enabling and disabling during in-flight RPC turns.

Run on macOS with Python 3.11+, clang and a trusted local daemon built with
agent-runtime, gateway and channel-telegram. All endpoints are on loopback.
The baseline mode records the control's response to an edit, including global
cancellation. Only candidate mode requires successful live activation.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import select
import socket
import subprocess
import sys
import tempfile
import threading
from time import monotonic, monotonic_ns, sleep
import tomllib

HERE = Path(__file__).resolve().parent
RESOURCE_DIR = HERE
sys.path.insert(0, str(RESOURCE_DIR))
try:
    import daemon_resources as resources
finally:
    sys.path.pop(0)

TARGET = "bot0"
FIELD = ["channels", "telegram", TARGET, "enabled"]
PROP = ".".join(FIELD)
TIMEOUT = 30


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class Interrupted(RuntimeError):
    """An observable loss of continuity, with a fixed credential-free code."""


class StreamRelease(threading.Event):
    """Give concurrent turns time to cover repeated transitions on a busy host."""

    def wait(self, timeout=None):
        # The base single-edit fixture passes a 40-second budget. Teardown
        # always sets the event, even after a failed measurement.
        return super().wait(max(timeout or 0, 180))


def continuity(condition, message):
    if not condition:
        raise Interrupted(message)


def fixture(agents, siblings, port, enabled, delivery=False):
    # The target is explicitly assigned to worker0 throughout the run.
    text = resources.make_config(agents, siblings + 1, port)
    if delivery:
        for i in range(siblings + 1):
            text += (f'[peer_groups.bot{i}]\nchannel = "telegram.bot{i}"\n'
                     'external_peers = ["101"]\n')
    on = f"[channels.telegram.{TARGET}]\nenabled = true"
    require(text.count(on) == 1, "fixture needs one target")
    return text if enabled else text.replace(on, on.replace("true", "false"))


class Polls:
    """Record each startup probe, open socket and peer closure by alias."""

    def __init__(self):
        self.condition = threading.Condition()
        self.history = []
        self.live = {}
        self.overlaps = 0
        self.request = None
        self.expected = {}
        self.invalid = False
        self.update = 100

    def event(self, alias, kind, offset=None):
        with self.condition:
            now = monotonic_ns()
            if kind == "probe" and alias in self.live:
                self.overlaps += 1
            if kind == "start":
                if alias in self.expected and self.expected.pop(alias) != offset:
                    self.invalid = True
                if alias in self.live:
                    self.overlaps += 1
                self.live[alias] = now
            if kind in ("end", "message"):
                self.live.pop(alias, None)
            if kind == "message":
                self.expected[alias] = self.update + 1
            if kind == "reply" and self.request != (alias, "reply"):
                self.invalid = True
            self.history.append((now, alias, kind))
            self.condition.notify_all()

    def wait(self, alias, kind, since):
        with self.condition:
            def observed():
                return next((t for t, a, k in self.history
                             if a == alias and k == kind and t >= since), None)
            self.condition.wait_for(observed, TIMEOUT)
            require(observed() is not None, f"missing poll {kind} for {alias}")
            return observed()

    def deliver(self, alias):
        with self.condition:
            require(alias in self.live and self.request is None, "message needs a live poll")
            self.request = (alias, "message")
            self.update += 1
            now = monotonic_ns()
        sent = self.wait(alias, "message", now)
        response = self.wait(alias, "reply", sent)
        self.wait(alias, "start", sent)
        with self.condition:
            self.request = None
            require(not self.invalid and alias not in self.expected, "reply or offset mismatch")
        return {"alias": alias, "reply_ms": (response - sent) / 1e6}

    def verify(self, aliases, enabled, starts, ends):
        with self.condition:
            active = aliases | ({TARGET} if enabled else set())
            counts = Counter((a, k) for _, a, k in self.history)
            require(not self.invalid, "invalid destination or update offset")
            require(all(counts[a, "message"] == counts[a, "reply"] for a in aliases | {TARGET}),
                    "missing or duplicate Telegram reply")
            continuity(self.overlaps == 0, "overlapping_polls")
            continuity(all(counts[a, "start"] == 1 + counts[a, "message"] and counts[a, "end"] == 0
                           for a in aliases), "sibling_restarted")
            continuity(set(self.live) == active, "wrong_active_poll_set")
            continuity(counts[TARGET, "start"] == starts + counts[TARGET, "message"]
                       and counts[TARGET, "end"] == ends,
                       "target_restarted")


class Handler(resources.Fixture):
    def handle_api(self):
        token, _, method = self.path.partition("?")[0].rpartition("/")
        srv = self.server
        if method == "getMe" and token in srv.bots:
            srv.events.event(f"bot{srv.bots[token] - 1000}", "identity")
            return self.serve()
        if (method not in ("getUpdates", "sendMessage", "sendChatAction", "setMessageReaction")
                or token not in srv.bots):
            return self.serve()
        alias = f"bot{srv.bots[token] - 1000}"
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if method in ("sendChatAction", "setMessageReaction"):
            return self.reply({"ok": True, "result": True})
        if method == "sendMessage":
            if str(request["chat_id"]) != "101" or "test-chat" not in request["text"]:
                srv.unexpected.set()
            srv.events.event(alias, "reply")
            return self.reply({"ok": True, "result": {"message_id": 99}})
        if request["timeout"] == 0:
            srv.events.event(alias, "probe")
            return self.reply({"ok": True, "result": []})
        # Only an explicit delivery releases a held poll. For stop timing,
        # require EOF/reset observed by the mock service.
        srv.events.event(alias, "start", request["offset"])
        while not srv.stop.is_set():
            try:
                if not select.select([self.connection], [], [], .01)[0]:
                    with srv.events.condition:
                        if srv.events.request != (alias, "message"):
                            continue
                        srv.events.request = (alias, "reply")
                        update = srv.events.update
                        srv.events.event(alias, "message")
                    message = {"message_id": update, "text": "/model",
                               "chat": {"id": 101, "type": "private"},
                               "from": {"id": 101, "first_name": "Fixture", "is_bot": False}}
                    self.reply({"ok": True, "result": [{"update_id": update, "message": message}]})
                    return
                if self.connection.recv(1, socket.MSG_PEEK):
                    srv.unexpected.set()
                    return
            except ConnectionResetError:
                pass
            srv.events.event(alias, "end")
            return

    do_GET = do_POST = handle_api


class RPC:
    def __init__(self, stream):
        self.stream = stream
        self.seq = 0
        self.pending = {}
        self.seen = set()
        self.done = set()

    def send(self, method, **params):
        self.seq += 1
        wire = dict(jsonrpc="2.0", method=method, params=params, id=self.seq)
        try:
            self.stream.write(json.dumps(wire).encode() + b"\n")
            self.stream.flush()
        except (BrokenPipeError, ConnectionResetError):
            raise Interrupted("rpc_disconnected") from None
        return self.seq

    def read(self):
        try:
            data = self.stream.readline()
        except ConnectionResetError:
            raise Interrupted("rpc_disconnected") from None
        continuity(data, "rpc_disconnected")
        frame = json.loads(data)
        if "id" in frame:
            ident = frame["id"]
            if ident not in self.pending:
                return frame
            continuity("error" not in frame, "prompt_rejected")
            del self.pending[ident]
        if frame.get("method") == "session/update":
            event = frame["params"]
            if event["type"] == "agent_message_chunk":
                self.seen.add(event["session_id"])
            if event["type"] == "turn_complete":
                continuity(event["outcome"] == "completed", "prompt_interrupted")
                require(event["session_id"] not in self.done, "duplicate prompt completion")
                self.done.add(event["session_id"])
        return None

    def call(self, method, **params):
        expected = self.send(method, **params)
        while (frame := self.read()) is None:
            pass
        require(frame["id"] == expected, "unexpected RPC response")
        if method in ("config/set", "config/set-many") and "error" in frame:
            raise Interrupted("edit_refused")
        require("error" not in frame, f"RPC failure in {method}")
        return frame["result"]

    def prompt(self, sessions):
        self.seen.clear()
        self.done.clear()
        for sid in sessions:
            ident = self.send("session/prompt", session_id=sid, prompt="hello")
            self.pending[ident] = sid
        while self.seen != set(sessions):
            require(self.read() is None, "unexpected prompt response")

    def finish(self, sessions):
        while self.pending or self.done != set(sessions):
            require(self.read() is None, "unexpected prompt response")

    def status(self):
        return self.call("config/status")["application"]


def receipt(status, previous):
    current = status["published_revision"]
    continuity(current["epoch"] == previous["epoch"], "epoch_changed")
    require(current["sequence"] == previous["sequence"] + 1, "unexpected revision")
    records = [r for r in status["records"]
               if r["path"] == FIELD and r["target"]["kind"] == "daemon"]
    continuity(len(records) == 1, "missing_receipt")
    item = records[0]
    require(item["revision"] == current, "stale receipt")
    return item["outcome"]


def disk_enabled(home):
    saved = tomllib.loads((home / "config.toml").read_text())
    require(saved["schema_version"] == 4, "schema changed")
    return saved["channels"]["telegram"][TARGET].get("enabled", False)


def exercise(args, api, daemon, rpc, sampler, row, home, launched, env):
    siblings = {f"bot{i}" for i in range(1, row["siblings"] + 1)}
    enabled = row["initial"]
    starts, ends = int(enabled), 0
    polls = api.events

    def sample():
        return sampler.get(daemon.pid)

    def check_sessions():
        status = rpc.call("status")
        continuity(set(status["session_ids"]) == set(sessions), "session_replaced")
        require(daemon.poll() is None and not api.unexpected.is_set(), "fixture failed")

    def deliveries():
        if not args.delivery:
            return []
        # All aliases through the three-bot case, plus a fixed two siblings in larger runs.
        names = sorted(siblings)[:2] + ([TARGET] if enabled else [])
        return [polls.deliver(alias) for alias in names]

    require(rpc.call("initialize")["server_pid"] == daemon.pid, "unexpected PID")
    row["rpc_ready_ms"] = (monotonic_ns() - launched) / 1e6
    for alias in siblings | ({TARGET} if enabled else set()):
        polls.wait(alias, "start", launched)
    polls.verify(siblings, enabled, starts, ends)
    row["all_ready_ms"] = (monotonic_ns() - launched) / 1e6
    row["startup"] = resources.sizes(sample())
    row["idle"] = resources.resting(sampler, daemon.pid, args.idle)
    row["initial_delivery"] = deliveries()
    polls.verify(siblings, enabled, starts, ends)
    sessions = [rpc.call("session/new", agent_alias=f"worker{i}", keep_siblings=True)["session_id"]
                for i in range(row["agents"])]
    require(len(set(sessions)) == len(sessions), "duplicate session")

    def batches():
        times = []
        for _ in range(args.batches):
            before = sample()
            rpc.prompt(sessions)
            rpc.finish(sessions)
            times.append(resources.interval(before, sample()))
        check_sessions()
        return times

    # Warm each model session before recording the steady-state control.
    rpc.prompt(sessions)
    rpc.finish(sessions)
    row["before"] = batches()
    api.holding.set()
    entering = sample()
    rpc.prompt(sessions)
    check_sessions()
    require(api.requests == (2 + args.batches) * len(sessions)
            and not rpc.done and len(rpc.pending) == len(sessions),
            "failed to hold each turn")
    held = sample()
    row["holding"] = resources.sizes(held)
    row["enter_hold"] = resources.interval(entering, held)
    revision = rpc.status()["published_revision"]
    for _ in range(2 * args.cycles):
        before = sample()
        change = {"enable": not enabled}
        row["changes"].append(change)
        started = monotonic_ns()
        change["start_ns"] = started
        if args.writer == "cli":
            result = subprocess.run([args.binary, "config", "set", PROP, str(not enabled).lower(),
                                     "--no-interactive", "--json"], env=env, cwd=home, timeout=TIMEOUT,
                                    stdin=subprocess.DEVNULL, capture_output=True)
            continuity(result.returncode == 0, "edit_refused")
        elif args.writer == "batch":
            rpc.call("config/set-many", sets=[{"prop": PROP, "value": not enabled}])
        else:
            rpc.call("config/set", prop=PROP, value=not enabled)
        change["writer_ms"] = (monotonic_ns() - started) / 1e6
        statuses = []
        until = monotonic() + TIMEOUT
        while True:
            status = rpc.status()
            if args.writer == "cli" and status["published_revision"] == revision:
                require(disk_enabled(home) != enabled, "CLI reported success without saving")
                time_limit = monotonic() + 2.0
                while status["published_revision"] == revision and monotonic() < time_limit:
                    sleep(.1)
                    status = rpc.status()
                continuity(status["published_revision"] != revision, "saved_only")
            outcome = receipt(status, revision)
            if not statuses or statuses[-1] != outcome:
                statuses.append(outcome)
                change["outcomes"] = statuses
            if outcome == "applied_live":
                break
            continuity(outcome == "pending", "edit_" + outcome)
            require(monotonic() < until, "receipt stayed pending")
            sleep(.01)
        change["receipt_ms"] = (monotonic_ns() - started) / 1e6
        revision = status["published_revision"]
        enabled = not enabled
        require(disk_enabled(home) == enabled, "disk state mismatch")
        if enabled:
            starts += 1
            active = polls.wait(TARGET, "start", started)
            with polls.condition:
                probes = [(t,kind) for t,alias,kind in polls.history if alias == TARGET
                          and started <= t <= active and kind in ("probe","identity")]
            # The first getUpdates can itself be a held poll. Record an earlier
            # getMe or zero-time probe separately, without counting it as live.
            if probes:
                change["preflight_ms"] = (probes[0][0] - started) / 1e6
                change["preflight_method"] = probes[0][1]
            change["active_ms"] = (active - started) / 1e6
        else:
            ends += 1
            closed = polls.wait(TARGET, "end", started)
            change["stopped_ms"] = (closed - started) / 1e6
        after = sample()
        change.update(cost=resources.interval(before, after), state=resources.sizes(after))
        sleep(args.settle)
        change["settled"] = resources.sizes(sample())
        change["deliveries"] = deliveries()
        check_sessions()
        polls.verify(siblings, enabled, starts, ends)
        continuity(not rpc.done and len(rpc.pending) == len(sessions), "stream_ended_early")
    api.holding.clear()
    finishing = sample()
    api.release.set()
    rpc.finish(sessions)
    row["finish_hold"] = resources.interval(finishing, sample())
    row["after"] = batches()
    polls.verify(siblings, enabled, starts, ends)
    require(api.requests == (2 + 2 * args.batches) * len(sessions),
            "duplicate or missing provider request")
    row["provider_calls"] = api.requests
    row["final"] = resources.sizes(sample())
    row["outcome"] = "control_continued" if args.control else "live_verified"


def run(args, sampler, agents, siblings, enabled, handler=Handler, scenario=exercise):
    row = dict(agents=agents, siblings=siblings, initial=enabled, changes=[])
    with (tempfile.TemporaryDirectory(dir="/tmp") as tmp,
          resources.Server(("127.0.0.1", 0), handler) as server,
          socket.socket(socket.AF_UNIX) as sock):
        home = Path(tmp)
        path = home / "config.toml"
        path.write_text(fixture(agents, siblings, server.server_port, enabled, args.delivery))
        path.chmod(0o600)
        server.bots = {f"/bot{1000+i}:synthetic": 1000+i for i in range(siblings + 1)}
        server.events = Polls()
        server.requests, server.models = 0, []
        server.holding, server.release = threading.Event(), StreamRelease()
        server.stop, server.unexpected = threading.Event(), threading.Event()
        server.lock = threading.Lock()
        threading.Thread(target=server.serve_forever, args=(.05,), daemon=True).start()
        endpoint = str(home / "rpc.sock")
        env = {"HOME": tmp, "PATH": os.defpath, "ZEROCLAW_DATA_DIR": tmp,
               "ZEROCLAW_CONFIG_DIR": tmp, "ZEROCLAW_SOCKET": endpoint}
        cmd = [args.binary, "daemon", "--host", "127.0.0.1", "--port", "0"]
        launched = monotonic_ns()
        with subprocess.Popen(cmd, env=env, cwd=home, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as daemon:
            try:
                sock.settimeout(TIMEOUT)
                until = monotonic() + TIMEOUT
                while True:
                    try:
                        sock.connect(endpoint)
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        require(daemon.poll() is None and monotonic() < until, "RPC startup failed")
                        sleep(.01)
                row["socket_ms"] = (monotonic_ns() - launched) / 1e6
                with sock.makefile("rwb") as stream:
                    try:
                        scenario(args, server, daemon, RPC(stream), sampler, row, home, launched, env)
                    except Interrupted as exc:
                        if not row["changes"]:
                            raise
                        row["outcome"] = str(exc)
                        row["interruption_ms"] = (monotonic_ns() - row["changes"][-1]["start_ns"]) / 1e6
                        sleep(args.settle)
                        row["provider_calls"] = server.requests
                        if daemon.poll() is None:
                            row["final"] = resources.sizes(sampler.get(daemon.pid))
                    require(not server.unexpected.is_set(), "unexpected fixture request")
                    row["disk_enabled"] = disk_enabled(home)
                    row["exit_code"] = daemon.poll()
                    with server.events.condition:
                        row["overlaps"] = server.events.overlaps
                        row["poll_events"] = [
                            dict(since_launch_ms=(at - launched) / 1e6, alias=alias, event=event)
                            for at, alias, event in server.events.history
                        ]
                    for edit in row["changes"]:
                        edit["since_launch_ms"] = (edit.pop("start_ns") - launched) / 1e6
                    return row
            finally:
                stopping = monotonic_ns()
                row["force_kill"] = False
                if daemon.poll() is None:
                    daemon.terminate()
                server.stop.set()
                server.release.set()
                try:
                    daemon.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    row["force_kill"] = True
                    daemon.kill()
                    daemon.wait()
                row["shutdown_ms"] = (monotonic_ns() - stopping) / 1e6
                row["shutdown_code"] = daemon.returncode
                server.shutdown()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("out", type=Path, help="new output folder")
    p.add_argument("--control", action="store_true", help="observe the baseline response to the first edit")
    p.add_argument("--delivery", action="store_true", help="send /model from a synthetic allowed peer")
    p.add_argument("--writer", choices=["rpc", "batch", "cli"], default="rpc")
    p.add_argument("--agents", nargs="+", type=int, default=[1])
    p.add_argument("--siblings", nargs="+", type=int, default=[0, 1])
    p.add_argument("--initial", choices=["off", "on", "both"], default="off")
    p.add_argument("--cycles", type=int, default=2)
    p.add_argument("--batches", type=int, default=3, help="timed RPC prompt batches per side")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--idle", type=float, default=2.0)
    p.add_argument("--settle", type=float, default=.2, help="minimum quiet period following each edit")
    args = p.parse_args()
    if platform.system() != "Darwin":
        p.error("the process counters require macOS")
    if (min(args.rounds, args.cycles, args.batches) < 1 or args.idle <= 0 or args.settle <= 0 or
            max(args.agents) > 64 or min(args.agents) < 1 or max(args.siblings) > 63 or min(args.siblings) < 0):
        p.error("expected 1..64 agents, 0..63 siblings and positive round counts / intervals")
    if len(set(args.agents)) != len(args.agents) or len(set(args.siblings)) != len(args.siblings):
        p.error("duplicate case")
    args.binary = args.binary.resolve(strict=True)
    initial = [False, True] if args.initial == "both" else [args.initial == "on"]
    cases = [(n, s, i) for n in args.agents for s in args.siblings for i in initial]
    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(platform=platform.platform(), python=platform.python_version(),
                cpu=subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip(),
                binary_sha256=digest(args.binary), binary_bytes=args.binary.stat().st_size,
                sources={path.name: digest(path) for path in
                         [Path(__file__), RESOURCE_DIR/"daemon_resources.py", RESOURCE_DIR/"darwin_resources.c"]},
                control=args.control, seed=13258, cases=cases[:], rounds=args.rounds, cycles=args.cycles,
                batches=args.batches, writer=args.writer, delivery=args.delivery,
                idle_seconds=args.idle, settle_seconds=args.settle,
                start=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "usage.dylib"
        subprocess.run(["clang", "-O2", "-Wall", "-Wextra", "-Werror", "-dynamiclib",
                        RESOURCE_DIR/"darwin_resources.c", "-o", lib], check=True)
        sampler = resources.Sampler(lib)
        meta["cpu_unit_ns"] = sampler.scale
        meta["load_start"] = os.getloadavg()
        rng = random.Random(meta["seed"])
        with (args.out/"runs.jsonl").open("x") as out:
            for rnd in range(1, args.rounds + 1):
                rng.shuffle(cases)
                for agents, siblings, enabled in cases:
                    print(f"Round {rnd} agents={agents} siblings={siblings} enabled={enabled}", flush=True)
                    row = run(args, sampler, agents, siblings, enabled)
                    row["round"] = rnd
                    print(json.dumps(row, separators=(",", ":")), file=out, flush=True)
                    print(f"Observed {row['outcome']}", flush=True)
                    if args.control:
                        require(row["outcome"] in ("prompt_interrupted", "prompt_rejected",
                                "edit_refused", "edit_queued_for_reload", "edit_rejected",
                                "epoch_changed", "rpc_disconnected", "session_replaced",
                                "control_continued", "sibling_restarted", "missing_receipt", "saved_only"),
                                "unexpected control outcome")
                    else:
                        require(row["outcome"] == "live_verified", "candidate lost continuity")
    require(digest(args.binary) == meta["binary_sha256"], "binary changed during run")
    meta.update(end=datetime.now(timezone.utc).isoformat(timespec="seconds"), load_end=os.getloadavg())
    (args.out/"run.json").write_text(json.dumps(meta, indent=2, sort_keys=True)+"\n")
    files = ["run.json", "runs.jsonl"]
    (args.out/"SHA256SUMS").write_text("".join(f"{digest(args.out/f)}  {f}\n" for f in files))


if __name__ == "__main__":
    main()
