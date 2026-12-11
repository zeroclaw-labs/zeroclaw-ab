"""A scripted OpenAI-compatible chat server for `zcab channel`.

A scenario hands it a function that takes the request and returns what the "model" says:
`{"content": text}`, or `{"tool": name, "arguments": {...}}` for one tool call. Optional
keys: `delay` (seconds before answering) and `pieces` with `piece_gap` (stream the text
in that many parts, that far apart). Streaming and non-streaming requests get the same
answer in their own shape.

Every request is kept: when it arrived, the system prompt, the conversation, and how
many image parts the last message carried. That is the record of what the channel and
the host showed the model.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "zcab-scripted"
USAGE = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}


def text_of(message):
    content = message.get("content")
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text")
    return content or ""


def images_in(message):
    content = message.get("content")
    if not isinstance(content, list):
        return 0
    return sum(1 for part in content if isinstance(part, dict) and part.get("type") in ("image_url", "image"))


def last_user(messages):
    return next((m for m in reversed(messages) if m.get("role") == "user"), {})


def string_param(request, tool):
    """The first string parameter of a tool the request offers, to put an argument in."""
    for entry in request.get("tools") or []:
        fn = entry.get("function") or {}
        if fn.get("name") == tool:
            params = fn.get("parameters") or {}
            props = params.get("properties") or {}
            for key in list(params.get("required") or []) + list(props):
                if (props.get(key) or {}).get("type") == "string":
                    return key
    return None


class ScriptedModel:
    def __init__(self, script):
        self.script = script
        self.started = time.monotonic()
        self.requests = []
        self.lock = threading.Lock()
        self._server = None
        self.port = None

    def start(self):
        owner = self

        class Handler(_Handler):
            model = owner

        class Server(ThreadingHTTPServer):
            daemon_threads = True

        self._server = Server(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def now_ms(self):
        return round((time.monotonic() - self.started) * 1000)

    def seen(self):
        with self.lock:
            return list(self.requests)


class _Handler(BaseHTTPRequestHandler):
    model = None
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._json({"object": "list", "data": [{"id": MODEL, "object": "model"}]})

    def do_POST(self):
        owner = self.model
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            request = json.loads(raw or b"{}")
        except ValueError:
            request = {}
        messages = request.get("messages") or []
        user = last_user(messages)
        record = {
            "t": owner.now_ms(), "stream": bool(request.get("stream")),
            "system": "\n".join(text_of(m) for m in messages if m.get("role") == "system"),
            "roles": [m.get("role") for m in messages],
            "user": text_of(user), "images": images_in(user),
            "last_role": messages[-1].get("role") if messages else None,
            "last": text_of(messages[-1]) if messages else "",
            "tools": sorted((t.get("function") or {}).get("name") or "" for t in request.get("tools") or []),
        }
        try:
            answer = dict(owner.script(request, record))
        except Exception as e:   # a scenario bug must show up in the run, not hang it
            answer = {"content": "scripted model error: %r" % (e,)}
        record["answer"] = {k: (v[:300] if isinstance(v, str) else v) for k, v in answer.items()}
        with owner.lock:
            owner.requests.append(record)
        if answer.get("delay"):
            time.sleep(answer["delay"])
        if "tool" in answer:
            call = {"id": "call_zcab_1", "type": "function",
                    "function": {"name": answer["tool"], "arguments": json.dumps(answer.get("arguments") or {})}}
            message, finish = {"role": "assistant", "content": None, "tool_calls": [call]}, "tool_calls"
        else:
            message, finish = {"role": "assistant", "content": answer.get("content", "")}, "stop"
        if not request.get("stream"):
            gap = answer.get("piece_gap", 0) * max(answer.get("pieces", 1) - 1, 0)
            if gap:
                time.sleep(gap)
            return self._json({"id": "zcab", "object": "chat.completion", "created": int(time.time()), "model": MODEL,
                               "choices": [{"index": 0, "message": message, "finish_reason": finish}], "usage": USAGE})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def emit(delta, reason=None, usage=False):
            chunk = {"id": "zcab", "object": "chat.completion.chunk", "model": MODEL,
                     "choices": [] if usage else [{"index": 0, "delta": delta, "finish_reason": reason}]}
            if usage:
                chunk["usage"] = USAGE
            self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
            self.wfile.flush()

        try:
            if "tool" in answer:
                emit({"role": "assistant", "tool_calls": [dict(call, index=0)]})
            else:
                content = answer.get("content", "")
                pieces = max(1, answer.get("pieces", 1))
                size = max(1, -(-len(content) // pieces))
                emit({"role": "assistant", "content": ""})
                for n, i in enumerate(range(0, len(content), size)):
                    if n and answer.get("piece_gap"):
                        time.sleep(answer["piece_gap"])
                    emit({"content": content[i:i + size]})
            emit({}, reason=finish)
            emit({}, usage=True)
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except OSError:
            pass
