#!/usr/bin/env python3
"""Measure a local macOS daemon with synthetic V4 agents and loopback services."""
import argparse
import ctypes
import hashlib
import json
import os
import platform
import random
import socket
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
METRICS = ("footprint", "rss", "peak_footprint", "cpu", "threads", "fds",
           "logical_writes", "interrupt_wakes", "switches")


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


class Sampler:
    def __init__(self, library):
        self.lib = ctypes.CDLL(str(library))
        self.lib.zc_sample.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_uint64)]
        self.lib.zc_sample.restype = ctypes.c_int
        self.lib.zc_timebase.restype = ctypes.c_double
        # Detect the kernel time unit using a CPU clock, never wall time.
        start = time.process_time_ns()
        first = self.raw(os.getpid())["cpu"]
        while time.process_time_ns() - start < 60_000_000:
            pass
        delta = self.raw(os.getpid())["cpu"] - first
        ratio = (time.process_time_ns() - start) / max(1, delta)
        self.scale = min([1., self.lib.zc_timebase()], key=lambda x: abs(x - ratio))
        check(self.scale > 0 and abs(ratio / self.scale - 1) < .10, f"CPU unit calibration {ratio}")

    def raw(self, pid):
        values = (ctypes.c_uint64 * len(METRICS))()
        rc = self.lib.zc_sample(pid, values)
        check(rc == 0, f"proc sample failed at {rc}")
        return dict(zip(METRICS, values))

    def get(self, pid):
        metrics = self.raw(pid)
        metrics["cpu"] = round(metrics["cpu"] * self.scale)
        metrics["wall"] = time.monotonic_ns()
        return metrics


def interval(before, after):
    elapsed = after["wall"] - before["wall"]
    cpu = after["cpu"] - before["cpu"]
    check(elapsed > 0 and cpu >= 0, "invalid monotonic process counters")
    return dict(wall_ms=elapsed / 1e6, cpu_ms=cpu / 1e6, core_pct=100 * cpu / elapsed,
                **{key: after[key] - before[key]
                   for key in ["logical_writes", "interrupt_wakes", "switches"]})


def sizes(sample):
    return {k: sample[k] for k in ("footprint", "rss", "peak_footprint", "fds", "threads")}


def resting(sampler, pid, seconds):
    points = [sampler.get(pid)]
    for _ in range(5):
        time.sleep(seconds / 5)
        points.append(sampler.get(pid))
    return dict(**{k: median(p[k] for p in points[1:]) for k in sizes(points[0])},
                **interval(points[0], points[-1]))


class Server(ThreadingHTTPServer):
    request_queue_size = 256


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj):
        data = json.dumps(obj).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def serve(self):
        srv = self.server
        if self.path == "/v1/models":
            self.reply({"object": "list", "data": []})
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
        if self.path == "/v1/chat/completions" and body.get("stream"):
            with srv.lock:
                srv.requests += 1
                srv.models.append(body["model"])
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b'data: {"choices":[{"index":0,"delta":{"content":"OK"}}]}\n\n')
            self.wfile.flush()
            if srv.holding.is_set() and not srv.release.wait(40):
                srv.unexpected.set()
                return
            self.wfile.write(b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
                             b'data: [DONE]\n\n')
            return
        token, _, method = self.path.partition("?")[0].rpartition("/")
        if token in srv.bots:
            if method == "getMe":
                result = {"id": srv.bots[token], "is_bot": True,
                          "first_name": "Fixture", "username": f"demo{srv.bots[token]}_bot"}
            elif method == "getUpdates":
                if body.get("timeout", 0) > 0:
                    with srv.lock:
                        srv.polls.add(token)
                    srv.stop.wait(20)
                result = []
            elif method in ("setMyCommands", "deleteWebhook", "deleteMyCommands"):
                result = True
            else:
                srv.unexpected.set()
                self.send_error(404)
                return
            self.reply({"ok": True, "result": result})
            return
        srv.unexpected.set()
        self.send_error(404)

    do_GET = do_POST = serve


def make_config(agents, channels, port):
    text = f"""schema_version = 4
[pacing]
step_timeout_secs = 60
[memory]
backend = "sqlite"
embedding_provider = "none"
[runtime_profiles.default]
max_history_messages = 10
[risk_profiles.default]
level = "supervised"
[providers.models.custom.local]
uri = "http://127.0.0.1:{port}/v1"
model = "test-chat"
native_tools = true
[providers.models.custom.second]
uri = "http://127.0.0.1:{port}/v1"
model = "replacement"
native_tools = true
"""
    for i in range(channels):
        text += f"""[channels.telegram.bot{i}]
enabled = true
bot_token = "{1000+i}:synthetic"
api_base_url = "http://127.0.0.1:{port}"
"""
    for i in range(agents):
        owned = [f"telegram.bot{j}" for j in range(i, channels, agents)]
        text += f"""[agents.worker{i}]
model_provider = "custom.local"
runtime_profile = "default"
risk_profile = "default"
channels = {json.dumps(owned)}
"""
    return text


def measure(sampler, daemon, rpc, server, agents, channels, seconds, home):
    seq = 0

    def call(method, **params):
        nonlocal seq
        seq += 1
        rpc.write(json.dumps(dict(jsonrpc="2.0", id=seq, method=method, params=params)).encode()+b"\n")
        rpc.flush()
        done = False
        while True:
            frame = json.loads(rpc.readline())
            if frame.get("id") == seq:
                check("error" not in frame, (method, str(frame.get("error", {}))[:220]))
                check(method != "session/prompt" or done, "missing completed turn")
                return frame["result"]
            event = frame.get("params", {})
            if event.get("type") == "turn_complete" and event.get("session_id") == params.get("session_id"):
                done = event.get("outcome") == "completed"

    def sample():
        return sampler.get(daemon.pid)

    def verify():
        check(daemon.poll() is None and not server.unexpected.is_set(), "fixture failure")
        ids = call("status")["session_ids"]
        check(sorted(ids) == sorted(sessions) and len(ids) == agents,
              f"wanted {agents} independent sessions, found {len(ids)}")

    check(call("initialize")["server_pid"] == daemon.pid, "wrong daemon")
    until = time.monotonic() + 45
    while len(server.polls) != channels:
        check(time.monotonic() < until and daemon.poll() is None,
              f"expected {channels} listeners, saw {len(server.polls)}")
        time.sleep(.025)
    time.sleep(.25)
    row = dict(agents=agents, listeners=channels, configured=resting(sampler, daemon.pid, seconds))
    start = sample()
    sessions = [call("session/new", agent_alias=f"worker{i}", keep_siblings=True)["session_id"]
                for i in range(agents)]
    row["open_sessions"] = interval(start, sample())
    verify()
    row["before_prompts"] = sizes(sample())

    def prompt_all(marker):
        before = sample()
        for session in sessions:
            call("session/prompt", session_id=session, prompt=marker)
        after = sample()
        verify()
        return interval(before, after)

    row["first_turns"] = prompt_all("hello")
    check(server.requests == agents, f"provider request count {server.requests}")
    time.sleep(.20)
    row["warmed"] = resting(sampler, daemon.pid, seconds)
    # An atomic disk edit exercises the built-in daemon observer. Include
    # normal idle work in the fixed window, with no polling RPCs inside it.
    stamp = call("config/status")["application"]["published_revision"]
    disk = home / "config.toml"
    old = disk.read_bytes()
    check(old.count(b"step_timeout_secs = 60") == 1, "pacing field missing")
    change = home / "config-next.toml"
    change.write_bytes(old.replace(b"step_timeout_secs = 60", b"step_timeout_secs = 59"))
    change.chmod(0o600)
    start = sample()
    change.replace(disk)
    time.sleep(2.0)
    row["file_window"] = interval(start, sample())
    changed = call("config/status")["application"]["published_revision"]
    check(changed["epoch"] == stamp["epoch"] and changed["sequence"] == stamp["sequence"] + 1
          and int(call("config/get", prop="pacing.step_timeout_secs")["value"]) == 59,
          "file edit not observed once in two seconds")
    verify()
    # Submit a prompt per session. Hold each provider stream after one chunk.
    pending, arrived, finished = set(), set(), set()
    start = sample()
    server.holding.set()
    for sid in sessions:
        seq += 1
        pending.add(seq)
        params = dict(session_id=sid, prompt="hold")
        rpc.write(json.dumps(dict(jsonrpc="2.0", id=seq, method="session/prompt",
                                  params=params)).encode() + b"\n")
    rpc.flush()
    while len(arrived) < agents:
        frame = json.loads(rpc.readline())
        check("id" not in frame, ("prompt ended before hold", len(arrived), frame.get("error")))
        event = frame.get("params", {})
        if event.get("type") == "agent_message_chunk":
            arrived.add(event["session_id"])
    check(arrived == set(sessions), "missing held session")
    held = sample()
    row["held"] = sizes(held)
    row["enter_hold"] = interval(start, held)
    call("config/set", prop="agents.worker0.model_provider", value="custom.second")
    after = sample()
    row["switch"] = interval(held, after)
    row["while_switched"] = sizes(after)
    server.holding.clear()
    server.release.set()
    while pending or len(finished) < agents:
        frame = json.loads(rpc.readline())
        if "id" in frame:
            check(frame["id"] in pending and "error" not in frame, "unexpected prompt result")
            pending.remove(frame["id"])
        event = frame.get("params", {})
        if event.get("type") == "turn_complete":
            sid = event["session_id"]
            check(event["outcome"] == "completed" and sid in sessions and sid not in finished,
                  "failed or duplicate completed turn")
            finished.add(sid)
    row["finish_hold"] = interval(after, sample())
    check(server.models == ["test-chat"] * (2 * agents), "in-flight model changed")
    verify()
    # One daemon-side write shared by all the configured agents.
    start = sample()
    previous = call("config/status")["application"]["published_revision"]
    for value in (61, 62, 63, 64, 65):
        call("config/set", prop="pacing.step_timeout_secs", value=value)
    current = call("config/status")["application"]["published_revision"]
    row["five_edits"] = interval(start, sample())
    check(current["epoch"] == previous["epoch"] and current["sequence"] == previous["sequence"] + 5,
          "five edits did not publish consecutively")
    check(int(call("config/get", prop="pacing.step_timeout_secs")["value"]) == 65, "readback failed")
    row["next_turns"] = prompt_all("continue")
    check(server.requests == 3 * agents, "provider count after changes")
    check(server.models[2*agents:] == ["replacement"] + ["test-chat"] * (agents-1),
          "next turns did not honor the isolated model edit")
    row["final"] = sizes(sample())
    row["disk_bytes"] = sum(p.stat().st_size for p in home.rglob("*") if p.is_file())
    row["observed_listeners"] = len(server.polls)
    row["provider_calls"] = server.requests
    return row


def run(binary, sampler, agents, channels, seconds):
    with (tempfile.TemporaryDirectory(dir="/tmp") as tmp,
          Server(("127.0.0.1", 0), Fixture) as server,
          socket.socket(socket.AF_UNIX) as sock):
        home = Path(tmp)
        config = home / "config.toml"
        config.write_text(make_config(agents, channels, server.server_port))
        config.chmod(0o600)
        server.bots = {f"/bot{1000+i}:synthetic": 1000+i for i in range(channels)}
        server.requests = 0
        server.models = []
        server.holding = threading.Event()
        server.release = threading.Event()
        server.unexpected = threading.Event()
        server.stop = threading.Event()
        server.polls = set()
        server.lock = threading.Lock()
        threading.Thread(target=server.serve_forever, args=(.05,), daemon=True).start()
        endpoint = str(home/"rpc.sock")
        env = {"HOME":tmp, "PATH":os.defpath, "ZEROCLAW_DATA_DIR":tmp,
               "ZEROCLAW_CONFIG_DIR":tmp, "ZEROCLAW_SOCKET":endpoint}
        started = time.monotonic()
        cmd = [binary, "daemon", "--host", "127.0.0.1", "--port", "0"]
        with subprocess.Popen(cmd, cwd=home, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL) as daemon:
            try:
                sock.settimeout(45)
                while True:
                    try:
                        sock.connect(endpoint)
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        check(daemon.poll() is None and time.monotonic()-started < 45, "startup failed")
                        time.sleep(.01)
                ready = (time.monotonic()-started)*1000
                with sock.makefile("rwb") as rpc:
                    result = measure(sampler, daemon, rpc, server, agents, channels, seconds, home)
                    result["socket_ready_ms"] = ready
                    return result
            finally:
                if daemon.poll() is None:
                    daemon.terminate()
                server.stop.set()
                server.release.set()
                try:
                    daemon.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    daemon.kill()
                    daemon.wait()
                server.shutdown()


MATRIX = [(1, 0), (16, 0), (64, 0), (1, 1), (16, 1), (64, 1),
          (1, 16), (1, 64), (16, 16), (64, 64)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--seconds", type=float, default=2.0)
    parser.add_argument("--pilot", nargs=2, metavar=("AGENTS","LISTENERS"), type=int)
    args = parser.parse_args()
    check(platform.system() == "Darwin", "this process sampler requires macOS")
    check(args.rounds >= 1 and args.seconds > 0, "positive rounds and duration required")
    binary = args.binary.resolve(strict=True)
    cases = [tuple(args.pilot)] if args.pilot else list(MATRIX)
    check(all(1 <= n <= 64 and 0 <= m <= 64 for n,m in cases), "fixture size out of range")
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "usage.dylib"
        subprocess.run(["clang","-O2","-Wall","-Wextra","-Werror","-dynamiclib",
                        HERE/"darwin_resources.c","-o",lib],check=True)
        sampler = Sampler(lib)
        meta = dict(platform=platform.platform(), python=platform.python_version(),
                    cpu=subprocess.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip(),
                    daemon_binary_bytes=binary.stat().st_size, fixture_seed=13258,
                    rounds=args.rounds, seconds=args.seconds, cpu_unit_ns=sampler.scale,
                    start=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    load_start=os.getloadavg())
        with binary.open("rb") as f:
            meta["binary_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
        rng = random.Random(meta["fixture_seed"])
        with (args.out/"runs.jsonl").open("x") as records:
            for rnd in range(1, args.rounds + 1):
                rng.shuffle(cases)
                for n,m in cases:
                    print(f"Round {rnd} agents={n} listeners={m}",flush=True)
                    row = run(binary, sampler, n, m, args.seconds)
                    row["round"] = rnd
                    print(json.dumps(row, separators=(",", ":")), file=records, flush=True)
        meta.update(end=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    load_end=os.getloadavg())
        with binary.open("rb") as f:
            check(meta["binary_sha256"] == hashlib.file_digest(f, "sha256").hexdigest(),
                  "daemon changed mid-run")
        (args.out/"run.json").write_text(json.dumps(meta, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
