"""The sandbox's only route out: a Unix-socket gateway run by the runner on the host.

Inside each sandbox, 127.0.0.1:RELAY_PORT relays to this socket. Two modes, one per experiment:

- **upstream** (a local OpenAI-compatible server): each connection carries one HTTP request.
  The gateway reads the request head, allows only the exact `METHOD /path` routes in
  `upstream_routes` (by default `POST /v1/chat/completions` and `GET /v1/models`), streams the
  body through with `Connection: close`, and pipes the response back. Other endpoints the
  server offers (adapter loading, slot control, metrics, ...) are refused.
- **allow_hosts** (a remote API): a `CONNECT host:port` request is tunnelled only if host:port
  is on the list; ZeroClaw's `[proxy]` setting sends its provider traffic this way.

Connections are capped, a request head must arrive within a deadline, idle connections time
out, and `close_all()` ends every open connection between runs and waits for their handlers.
Requests are logged by route and denials by a fixed reason, never with request text.
"""
import json
import os
import re
import socket
import threading
import time

MAX_HEADER = 64 * 1024
MAX_BODY = 32 * 1024 * 1024
HEADER_DEADLINE = 30
IDLE_TIMEOUT = 600
MAX_CONNECTIONS = 32
HOP_BY_HOP = {"connection", "keep-alive", "proxy-connection", "proxy-authorization", "te", "trailer",
              "upgrade"}
TOKEN = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")


class Gateway:
    def __init__(self, sock_path, log_path, upstream=None, allow_hosts=(),
                 upstream_routes=("POST /v1/chat/completions", "GET /v1/models")):
        if bool(upstream) == bool(allow_hosts):
            raise ValueError("configure exactly one of upstream and allow_hosts")
        if isinstance(upstream_routes, str) or isinstance(allow_hosts, str):
            raise TypeError("upstream_routes and allow_hosts must be lists")
        self.sock_path = str(sock_path)
        self.log_path = str(log_path)
        self.upstream = _hostport(upstream) if upstream else None
        self.allow = {h.lower() for h in allow_hosts}
        self.routes = frozenset(upstream_routes)
        self.active = 0
        self.lock = threading.Lock()
        self.counts = {"requests": 0, "tunnels": 0, "denied": 0}
        self.open = set()
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self.srv = None

    def start(self):
        if os.path.lexists(self.sock_path):
            os.unlink(self.sock_path)
        self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.srv.bind(self.sock_path)
        os.chmod(self.sock_path, 0o600)
        self.srv.listen(64)
        threading.Thread(target=self._serve, daemon=True).start()
        return self

    def stop(self):
        if self.srv:
            self.srv.close()
        self.close_all()
        if os.path.lexists(self.sock_path):
            os.unlink(self.sock_path)

    def close_all(self, wait=10):
        """End every open connection, e.g. between runs, and wait for their handlers to finish."""
        deadline = time.monotonic() + wait
        while True:
            with self.lock:
                socks, active = list(self.open), self.active
            for s in socks:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            if not active or time.monotonic() > deadline:
                return active == 0
            time.sleep(0.05)

    def snapshot(self):
        with self.lock:
            return dict(self.counts)

    def _serve(self):
        while True:
            try:
                conn, _ = self.srv.accept()
            except OSError:
                return
            if not self.slots.acquire(blocking=False):
                self._log("denied", "too many open connections")
                conn.close()
                continue
            with self.lock:
                self.active += 1
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _log(self, kind, detail):
        with self.lock:
            self.counts[kind] += 1
            with open(self.log_path, "a") as fh:
                fh.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                     "kind": kind, "detail": detail}) + "\n")

    def _track(self, *socks):
        with self.lock:
            self.open.update(socks)

    def _untrack(self, *socks):
        with self.lock:
            self.open.difference_update(socks)
        for s in socks:
            s.close()

    def _deny(self, conn, reason, status=b"403 Forbidden"):
        self._log("denied", reason)
        try:
            conn.sendall(b"HTTP/1.1 " + status + b"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        except OSError:
            pass

    def _handle(self, conn):
        up = None
        self._track(conn)
        try:
            head, rest = _read_head(conn, time.monotonic() + HEADER_DEADLINE)
            if head == b"":
                return  # connected and closed without a request (e.g. a reachability probe)
            if head is None:
                return self._deny(conn, "incomplete or oversized request head", b"400 Bad Request")
            text = head.decode("latin-1")
            lines = text.split("\r\n")
            if any(c in line for line in lines for c in "\r\n\0"):
                return self._deny(conn, "bare CR, LF or NUL in the request head", b"400 Bad Request")
            parts = lines[0].split(" ")
            if len(parts) != 3:
                return self._deny(conn, "malformed request line", b"400 Bad Request")
            method, target, version = parts
            if method == "CONNECT":
                if not self.allow:
                    return self._deny(conn, "CONNECT is not enabled in upstream mode")
                if target.lower() not in self.allow:
                    return self._deny(conn, "CONNECT target not on allow_hosts")
                up = socket.create_connection(_hostport(target.lower()), timeout=HEADER_DEADLINE)
                self._track(up)
                self._log("tunnels", target.lower())
                conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                if rest:
                    up.sendall(rest)
                _bridge(conn, up)
                return
            if not self.upstream:
                return self._deny(conn, "only CONNECT is allowed in allow_hosts mode")
            route = "%s %s" % (method, target)
            if route not in self.routes or version not in ("HTTP/1.0", "HTTP/1.1"):
                return self._deny(conn, "route not allowed for the upstream")
            headers, length = [], None
            for line in lines[1:]:
                name, sep, value = line.partition(":")
                if not sep or not TOKEN.match(name):  # also rejects obsolete line folding
                    return self._deny(conn, "malformed header", b"400 Bad Request")
                key = name.lower()
                if key == "transfer-encoding":
                    return self._deny(conn, "chunked request bodies are not supported", b"411 Length Required")
                if key == "content-length":
                    value = value.strip()
                    if length is not None or not value.isdigit():
                        return self._deny(conn, "missing, repeated or malformed content-length", b"400 Bad Request")
                    if int(value) > MAX_BODY:
                        return self._deny(conn, "oversized request body", b"413 Payload Too Large")
                    length = int(value)
                if key in HOP_BY_HOP:
                    continue
                headers.append(line)
            length = length or 0
            if len(rest) > length:
                return self._deny(conn, "data after the request body", b"400 Bad Request")
            up = socket.create_connection(self.upstream, timeout=HEADER_DEADLINE)
            self._track(up)
            self._log("requests", route)
            request = "%s %s %s\r\n%s\r\nConnection: close\r\n\r\n" % (method, target, version, "\r\n".join(headers))
            up.sendall(request.encode("latin-1") + rest)
            conn.settimeout(IDLE_TIMEOUT)
            up.settimeout(IDLE_TIMEOUT)
            left = length - len(rest)
            while left > 0:
                chunk = conn.recv(min(65536, left))
                if not chunk:
                    return
                up.sendall(chunk)
                left -= len(chunk)
            _copy(up, conn)
        except OSError:
            pass
        finally:
            self._untrack(*[s for s in (conn, up) if s is not None])
            self.slots.release()
            with self.lock:
                self.active -= 1


def _read_head(conn, deadline):
    """The request head and any bytes after it; (b"", b"") if the peer sent nothing, None on error."""
    buf = b""
    while b"\r\n\r\n" not in buf:
        left = deadline - time.monotonic()
        if len(buf) > MAX_HEADER or left <= 0:
            return None, b""
        conn.settimeout(left)
        chunk = conn.recv(4096)
        if not chunk:
            return (b"" if not buf else None), b""
        buf += chunk
    head, rest = buf.split(b"\r\n\r\n", 1)
    return head, rest


def _copy(src, dst):
    while True:
        data = src.recv(65536)
        if not data:
            return
        dst.sendall(data)


def _bridge(a, b):
    a.settimeout(IDLE_TIMEOUT)
    b.settimeout(IDLE_TIMEOUT)
    t = threading.Thread(target=_half, args=(b, a), daemon=True)
    t.start()
    _half(a, b)
    t.join(IDLE_TIMEOUT)


def _half(src, dst):
    try:
        _copy(src, dst)
    except OSError:
        pass
    try:
        dst.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def _hostport(s):
    host, _, port = s.rpartition(":")
    if not host or not port.isdigit():
        raise ValueError("expected host:port, got %r" % s)
    return host.strip("[]"), int(port)
