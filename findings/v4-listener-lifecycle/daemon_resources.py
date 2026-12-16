#!/usr/bin/env python3
"""Process counters and loopback fixture for the V4 listener study."""
import ctypes
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from statistics import median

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
