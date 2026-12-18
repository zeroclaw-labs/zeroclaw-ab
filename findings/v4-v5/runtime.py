"""Measure a real local daemon and timed profile changes with a synthetic SSE peer.

Run from the zeroclaw-ab root. Each binary runs directly, outside the Linux
task runner. Use only trusted builds. No external provider or account is needed.
"""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import platform
import random
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from zcab import tracelog  # noqa: E402

SELECT = "agents.research.model_provider"
LIVE = {"v4_live", "v5_live", "shared"}
REGISTRY = {"v5", "v5_live", "shared", "source"}
SCHEMA4 = {"v4", "v4_live", "source_base", "v4_repeat"}
ARMS = ("v4", "v4_live", "v5", "v5_live", "shared", "v4_repeat",
        "source_base", "proto", "transport", "source")
MODEL_IDS = ("old", "new", "support")
# The stream idle limit has a 300-second floor. Distinct sub-300
# ordinary request deadlines alone would not exercise different streams.
TIMEOUTS = (90, 360, 600)
now = time.perf_counter


def require(condition, message):
    if not condition:
        raise ValueError(message)


def elapsed(start):
    return round((now() - start) * 1000, 4)


def reference(name):
    return "openai." + name


def check_layout(name, document):
    """A schema 5 stamp precedes activation in the two intermediate builds."""
    require(document["schema_version"] == (4 if name in SCHEMA4 else 5),
            f"Unexpected schema in {name}")
    section = document["providers"]
    count = len(section.get("connections", {}))
    if name in REGISTRY:
        require(count == (1 if name == "shared" else 3), f"Unexpected connections in {name}")
        models = section["models"]
        for model in MODEL_IDS:
            spec = models[reference(model)]
            require(spec["model"] == model and spec["provider"] in section["connections"],
                    "Incomplete migration")
    else:
        require(count == 0, "Unexpected connection registry")
        for model in MODEL_IDS:
            require(section["models"]["openai"][model]["model"] == model, "Changed V4 profile")
    return count


def render(uri, shared=False, different_timeouts=False):
    require(not (shared and different_timeouts), "Use distinct profiles to vary connection timeouts")
    text = f"""schema_version = {5 if shared else 4}
[tools]
optional = []
[observability]
log_persistence = "none"
[reliability]
provider_retries = 0
[risk_profiles.default]
level = "supervised"
[runtime_profiles.default]
[agents.research]
model_provider = "openai.old"
risk_profile = "default"
runtime_profile = "default"
[agents.support]
model_provider = "openai.support"
risk_profile = "default"
runtime_profile = "default"
"""
    if shared:
        text += f"""
[providers.connections.shared]
kind = "openai"
uri = "{uri}"
capabilities = ["chat"]
[providers.connections.shared.auth]
mode = "api_key"
api_key = "synthetic-placeholder"
[providers.connections.shared.api.chat]
wire_api = "responses"
request_timeout_secs = 90
"""
    for i, model in enumerate(MODEL_IDS):
        if shared:
            text += f'\n[providers.models."{reference(model)}"]\nprovider = "shared"\ncapability = "chat"\n'
        else:
            text += f"""
[providers.models.openai.{model}]
uri = "{uri}"
api_key = "synthetic-placeholder"
wire_api = "responses"
timeout_secs = {TIMEOUTS[i] if different_timeouts else 90}
"""
        text += f'model = "{model}"\n'
    return text


class Endpoint(BaseHTTPRequestHandler):
    """All models share a single HTTP origin. Count distinct serving TCP connections."""
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def handle_one_request(self):
        # A profile change can retire an idle pooled connection before the
        # daemon exits. Distinguish waiting for a new request from serving one.
        self.raw_requestline = b""
        try:
            super().handle_one_request()
        except ConnectionResetError:
            if self.raw_requestline and not self.server.stopping.is_set():
                raise
            self.close_connection = True

    def setup(self):
        super().setup()
        with self.server.lock:
            self.server.connections += 1
            self.number = self.server.connections

    def do_GET(self):
        data = b'{"object":"list","data":[]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def chunk(self, data):
        data = b"data: " + data + b"\n\n"
        self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        model = body["model"]
        if (self.path != "/v1/responses" or model not in MODEL_IDS
                or not body.get("stream") or self.headers.get("Authorization") != "Bearer synthetic-placeholder"):
            print("Unexpected synthetic request", self.path, model, "stream", body.get("stream"),
                  "matches fixture auth", self.headers.get("Authorization") == "Bearer synthetic-placeholder",
                  file=sys.stderr)
            self.send_error(400)
            return
        self.server.requests.append((model, now(), self.number))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        text = model + " reply"
        self.chunk(json.dumps({"type": "response.output_text.delta", "delta": text}).encode())
        if model == "old" and not self.server.release.wait(30):
            return
        self.chunk(json.dumps({"type": "response.completed",
                               "response": {"output": [], "output_text": text}}).encode())
        self.wfile.write(b"0\r\n\r\n")


@contextmanager
def provider():
    with ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as srv:
        srv.requests = []
        srv.connections = 0
        srv.lock = threading.Lock()
        srv.stopping = threading.Event()
        srv.release = threading.Event()
        srv.release.set()
        thread = threading.Thread(target=srv.serve_forever, args=(0.04,), daemon=True)
        thread.start()
        try:
            yield srv
        finally:
            srv.release.set()
            srv.shutdown()
            thread.join(timeout=2)


class Client:
    def __init__(self, stream):
        self.stream = stream
        self.serial = 0

    def send(self, method, **params):
        self.serial += 1
        self.stream.write(json.dumps(dict(jsonrpc="2.0", id=self.serial,
                                          method=method, params=params)).encode() + b"\n")
        self.stream.flush()

    def frame(self):
        line = self.stream.readline()
        require(line, "RPC connection closed unexpectedly")
        msg = json.loads(line)
        if "error" in msg:
            raise ValueError(f"RPC error: {msg['error']}")
        return msg

    def reply(self):
        while True:
            msg = self.frame()
            if msg.get("id") == self.serial:
                return msg["result"]

    def call(self, method, **params):
        self.send(method, **params)
        return self.reply()

    def new(self, alias):
        return self.call("session/new", agent_alias=alias, keep_siblings=True)["session_id"]

    def first_chunk(self, session):
        self.send("session/prompt", session_id=session, prompt=f"Test turn {self.serial}.")
        # A status read while this stream is held uses its own request ID.
        self.prompt_id = self.serial
        while True:
            msg = self.frame()
            require(msg.get("id") != self.serial, "No streamed reply")
            event = msg.get("params", {})
            if event.get("session_id") == session and event.get("type") == "agent_message_chunk":
                return event["text"]

    def finish(self, session, model):
        seen = 0
        while True:
            msg = self.frame()
            if msg.get("id") == self.prompt_id:
                require(seen == 1, "Expected one complete turn")
                return
            event = msg.get("params", {})
            if event.get("session_id") == session and event.get("type") == "turn_complete":
                require(event["outcome"] == "completed" and model + " reply" in event["content"],
                        f"Unexpected terminal reply for {model}")
                seen += 1

    def receipt(self, session, state):
        app = self.call("config/status")["application"]
        hits = [r for r in app["records"]
                if r["path"] == SELECT.split(".") and r["target"].get("id") == session]
        require(len(hits) == 1 and hits[0]["outcome"] == state, f"Expected one {state} receipt")
        require(hits[0]["revision"] == app["published_revision"], "Stale receipt")
        return hits[0]["revision"], hits[0]["target"]["generation"]


@contextmanager
def client(path, process):
    deadline = now() + 20
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(15)
        while True:
            try:
                conn.connect(str(path))
                break
            except (ConnectionRefusedError, FileNotFoundError):
                require(now() < deadline and process.poll() is None, "Daemon did not start")
                time.sleep(0.002)
        with conn.makefile("rwb") as stream:
            rpc = Client(stream)
            require(rpc.call("initialize")["server_pid"] == process.pid, "Wrong daemon")
            yield rpc


def turn(rpc, session, server, model):
    before = len(server.requests)
    start = now()
    content = rpc.first_chunk(session)
    first = elapsed(start)
    require(content and (model + " reply").startswith(content), "Unexpected first chunk")
    rpc.finish(session, model)
    duration = elapsed(start)
    require(len(server.requests) == before + 1, "Expected exactly one upstream call")
    name, received, _ = server.requests[-1]
    require(name == model, f"Wrong model {name}, expected {model}")
    return dict(request=round((received - start) * 1000, 4), first=first, done=duration)


def rss(pid):
    return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(pid)]))


def held_stream(rpc, sibling, research, support, server, binary, home, env, live):
    """Same independent CLI write in both arms. A refusal is never a fast success."""
    server.release.clear()
    before = len(server.requests)
    require(rpc.first_chunk(research).startswith("old"), "Wrong streaming model")
    start = now()
    edit = subprocess.run([binary, "config", "set", SELECT, reference("new"), "--no-interactive", "--json"],
                          cwd=home, env=env, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=12)
    saved = elapsed(start)
    # CI can compare against a control that already supports live edits.
    # Still require the exact refusal or the full pending -> applied protocol.
    if live is None:
        live = edit.returncode == 0
    if live:
        require(edit.returncode == 0, "Live edit refused: " + edit.stderr[-300:])
        pending = rpc.receipt(research, "pending")
    else:
        require(edit.returncode != 0 and "-32002" in edit.stderr, "Expected SESSION_BUSY")
    expected = "new" if live else "old"
    doc = tomllib.loads((home / "config.toml").read_text())
    require(doc["agents"]["research"]["model_provider"] == reference(expected), "Wrong on-disk value")
    other = turn(sibling, support, server, "support")
    time.sleep(max(0, start + 3.2 - now()))
    require([t[0] for t in server.requests[before:]] == ["old", "support"], "Premature switch")
    if live:
        require(rpc.receipt(research, "pending") == pending, "No longer pending while streaming")
    release_time = now()
    server.release.set()
    rpc.finish(research, "old")
    drained = elapsed(release_time)
    if live:
        require(rpc.receipt(research, "applied_live") == pending, "Wrong revision after switch")
    following = turn(rpc, research, server, expected)
    return dict(write_ms=saved, result="accepted" if live else "busy", next_model=expected,
                support=other, release_to_finish_ms=drained, next_turn=following)


def tcp_usage(calls):
    """Connections serving the measured POSTs, including those opened in warmup."""
    served = {}
    for model, _, connection in calls:
        served.setdefault(connection, set()).add(model)
    return {"sockets": len(served), "cross_model": sum(len(m) > 1 for m in served.values()),
            "by_model": {name: sum(name in m for m in served.values()) for name in MODEL_IDS}}

def rpc_sample(rpc, sibling, server, sessions, edits):
    """Warm twice, then alternate defaults. Each write waits for one successful RPC reply."""
    agent, support = sessions
    rows = []
    for i in range(edits + 2):
        target = ("new", "old")[i % 2]
        if i == 2:
            first_request = len(server.requests)
        start = now()
        rpc.call("config/set", prop=SELECT, value=reference(target))
        ms = elapsed(start)
        own = turn(rpc, agent, server, target)
        other = turn(sibling, support, server, "support")
        if i >= 2:
            rows.append({"edit_ms": ms, "agent": own, "support": other})
    calls = server.requests[first_request:]
    require(len(calls) == 2 * edits, "Extra model requests")
    return rows, tcp_usage(calls)


def memory_series(rpc, sibling, server, sessions, pid, edits, workload="mixed"):
    """Run both agents once before separating repeated writes from growing chat history."""
    agent, support = sessions
    readings = []
    for n in range(edits + 1):
        model = "new" if n % 2 and workload != "turns" else "old"
        if n and workload != "turns":
            rpc.call("config/set", prop=SELECT, value=reference(model))
        if n % 25 == 0:
            if n == 0 or workload != "writes":
                turn(rpc, agent, server, model)
                turn(sibling, support, server, "support")
            readings.append([n, rss(pid)])
    pairs = 1 if workload == "writes" else len(readings)
    require(len(server.requests) == 2 * pairs, "Unexpected model traffic")
    return readings


def measure(binary, name, edits, different_timeouts=False, memory=False, *, detect_live=False):
    """One private installation, one server, two concurrent RPC connections."""
    with tempfile.TemporaryDirectory(prefix="v45-", dir="/tmp") as d, provider() as server:
        home = Path(d)
        sock = home / "rpc.sock"
        cfg = home / "config.toml"
        env = {"HOME": d, "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8",
               "ZEROCLAW_CONFIG_DIR": d, "ZEROCLAW_DATA_DIR": d, "ZEROCLAW_SOCKET": str(sock)}
        cfg.write_text(render(f"http://127.0.0.1:{server.server_port}/v1", name == "shared",
                              different_timeouts))
        # Migrate before the clock starts. Exclude one-time backups from the steady state.
        init = subprocess.run([binary, "config", "migrate"], env=env, cwd=d, timeout=30,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True)
        require(init.returncode == 0, init.stderr[-400:])
        document = tomllib.loads(cfg.read_text())
        data = {"arm": name, "schema": document["schema_version"], "config_bytes": cfg.stat().st_size,
                "connection_entries": check_layout(name, document)}
        settings = document["providers"]
        timeouts = []
        for model in MODEL_IDS:
            if name in REGISTRY:
                key = settings["models"][reference(model)]["provider"]
                timeout = settings["connections"][key]["api"]["chat"]["request_timeout_secs"]
            else:
                timeout = settings["models"]["openai"][model]["timeout_secs"]
            timeouts.append(timeout)
        require(timeouts == (list(TIMEOUTS) if different_timeouts else [90] * 3),
                "Timeout policies changed during migration")
        data["timeouts"] = timeouts
        with (home / "daemon.err").open("w") as err:
            origin = now()
            daemon = subprocess.Popen([binary, "daemon", "--host", "127.0.0.1", "--port", "0"],
                                      cwd=d, env=env, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL, stderr=err)
        try:
            with client(sock, daemon) as rpc, client(sock, daemon) as sibling:
                data["ready_ms"] = elapsed(origin)
                listener = sock.stat()
                data["startup_rss_kib"] = rss(daemon.pid)
                sessions = rpc.new("research"), sibling.new("support")
                if memory:
                    if memory != "mixed":
                        data["memory_control"] = memory
                    data["rss_kib"] = memory_series(rpc, sibling, server, sessions, daemon.pid, edits, memory)
                else:
                    data["samples"], usage = rpc_sample(rpc, sibling, server, sessions, edits)
                    data.update(usage)
                    data["loaded_rss_kib"] = rss(daemon.pid)
                    live = None if detect_live else name in LIVE
                    data["held"] = held_stream(rpc, sibling, *sessions, server, binary, home, env, live)
                require(os.path.samestat(listener, sock.stat()), "Listener changed")
                require(set(rpc.call("status")["session_ids"]) == set(sessions), "Session changed")
        except Exception as e:
            raise RuntimeError(f"{name}: {e}\n{(home / 'daemon.err').read_text()[-600:]}") from e
        finally:
            server.release.set()
            server.stopping.set()
            daemon.terminate()
            try:
                daemon.wait(timeout=10)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait()
    return data


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p / 100) - 1]


def plan(arms, rounds, seed):
    """Each group of len(arms) rounds has one run per arm at every position."""
    names = list(arms)
    rng = random.Random(seed)
    for rnd in range(rounds):
        shift = rnd % len(names)
        if shift == 0:
            rng.shuffle(names)
        yield names[shift:] + names[:shift]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=ARMS)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--edits", type=int, default=24)
    parser.add_argument("--different-timeouts", action="store_true",
                        help="set three distinct profile deadlines while keeping the HTTP origin fixed")
    parser.add_argument("--memory", nargs="?", const="mixed", choices=("mixed", "writes", "turns"),
                        help="sample RSS every 25 steps, optionally omitting further turns or all writes")
    parser.add_argument("--seed", type=int, default=13258)
    args = parser.parse_args()
    if args.memory and args.edits % 25:
        parser.error("--memory requires a multiple of 25 edits")
    if args.rounds < 1 or args.edits < 2 or args.edits % 2 or len(set(args.arms)) != len(args.arms):
        parser.error("Need positive rounds, an even positive edit count and unique arms")
    build = {"v4_repeat": "v4", "shared": "v5_live"}
    paths = {arm: (args.bin_dir / build.get(arm, arm) / "zeroclaw").resolve(strict=True)
             for arm in args.arms}
    meta = {arm: {"version": tracelog.version_of(str(path)), "size_bytes": path.stat().st_size,
                  "sha256": tracelog.sha256(path)} for arm, path in paths.items()}
    print(json.dumps(meta, indent=2), flush=True)
    with args.out.open("x") as target:
        for rnd, order in enumerate(plan(args.arms, args.rounds, args.seed), 1):
            for pos, name in enumerate(order, 1):
                started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                load = os.getloadavg()[0]
                data = measure(paths[name], name, args.edits, args.different_timeouts, args.memory)
                data.update(round=rnd, position=pos, seed=args.seed, binary=meta[name],
                            host=platform.system() + " " + platform.machine(),
                            started=started, load_1m=round(load, 3))
                print(json.dumps(data), file=target, flush=True)
                if args.memory:
                    print(rnd, name, "RSS KiB", data["rss_kib"][::5], flush=True)
                    continue
                print(rnd, name, data["held"]["result"], data["held"]["write_ms"],
                      "ms; sockets", data["sockets"], "RSS", data["loaded_rss_kib"],
                      "KiB; edit p50", statistics.median(r["edit_ms"] for r in data["samples"]),
                      flush=True)
    for name, path in paths.items():
        require(tracelog.sha256(path) == meta[name]["sha256"], f"{name} binary changed")


if __name__ == "__main__":
    main()
