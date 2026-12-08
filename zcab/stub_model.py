"""A scripted OpenAI-compatible chat-completions server for `zcab selftest`.

It exercises the plumbing (sandbox, relay, gateway, config, usage ledger, checks,
report) without a real model: the first request in a turn gets a `shell` tool call
running STUB_COMMAND, and the request that carries its result gets a final answer.
Reported usage is the request size divided by four, so token counts are non-zero.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STUB_COMMAND = "ls -la"


def _completion(message, finish, raw):
    return {
        "id": "stub", "object": "chat.completion", "created": int(time.time()), "model": "stub",
        "choices": [{"index": 0, "finish_reason": finish, "message": message}],
        "usage": {"prompt_tokens": max(1, len(raw) // 4), "completion_tokens": 8,
                  "total_tokens": max(1, len(raw) // 4) + 8},
    }


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"):
            self._send({"object": "list", "data": [{"id": "stub", "object": "model"}]})
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        try:
            req = json.loads(raw)
        except ValueError:
            req = {}
        msgs = req.get("messages") or []
        tools = [t.get("function", {}).get("name") for t in req.get("tools") or []]
        last = msgs[-1].get("role") if msgs else None
        if last == "user" and "shell" in tools:
            msg = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": "shell", "arguments": json.dumps({"command": STUB_COMMAND})}}]}
            return self._send(_completion(msg, "tool_calls", raw))
        self._send(_completion({"role": "assistant", "content": "Stub model: done."}, "stop", raw))


def start():
    """Start the stub on an ephemeral 127.0.0.1 port; return (server, 'host:port')."""
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "127.0.0.1:%d" % srv.server_address[1]
