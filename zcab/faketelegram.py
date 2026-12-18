"""A scripted stand-in for the Telegram Bot API, for `zcab channel`.

It listens on loopback, answers the methods a Telegram channel calls, and keeps two
records: every request it received, and what each chat would show a person afterwards
(messages after their edits and deletions, buttons, reactions on the person's messages).

It is strict where Telegram is strict, so a channel that only works against a lenient
fake fails here too: unknown methods, a wrong token, empty or over-long text, HTML that
Telegram would refuse, an edit that changes nothing, a reaction outside the allowed set,
a message id that does not exist.

`getUpdates` honours `timeout`, so a long poll waits here as it does at Telegram, and a
second `getUpdates` that arrives while one is waiting ends the first with a 409.

A scenario can make it misbehave on purpose: refuse the token, refuse a chat, answer
429, 409 or 500 a number of times, delay each new connection or each request, or stop
listening altogether.
"""
import html.parser
import json
import re
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "110201543:ZCAB-channel-benchmark-not-a-real-token"
BOT = {"id": 110201543, "is_bot": True, "first_name": "Bench", "username": "zcab_bench_bot"}
MAX_TEXT_UNITS = 4096
MAX_CAPTION_UNITS = 1024
# Tags Telegram's HTML parse mode accepts.
HTML_TAGS = {"b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "span", "tg-spoiler", "a",
             "tg-emoji", "code", "pre", "blockquote"}
# The reactions a bot may set without paying for them (Bot API `ReactionTypeEmoji`).
REACTIONS = set(
    "👍 👎 ❤ 🔥 🥰 👏 😁 🤔 🤯 😱 🤬 😢 🎉 🤩 🤮 💩 🙏 👌 🕊 🤡 🥱 🥴 😍 🐳 ❤‍🔥 🌚 🌭 💯 🤣 ⚡ 🍌 🏆 💔 🤨 😐 🍓 🍾 💋 🖕 😈 "
    "😴 😭 🤓 👻 👨‍💻 👀 🎃 🙈 😇 😨 🤝 ✍ 🤗 🫡 🎅 🎄 ☃ 💅 🤪 🗿 🆒 💘 🙉 🦄 😘 💊 🙊 😎 👾 🤷‍♂ 🤷 🤷‍♀ 😡".split())
SEND_MEDIA = {"sendPhoto": "photo", "sendDocument": "document", "sendVideo": "video",
              "sendAudio": "audio", "sendVoice": "voice"}
_PATH = re.compile(r"^/(file/)?bot([^/]+)/(.*)$")


def utf16_units(text):
    return len(text.encode("utf-16-le")) // 2


class _HtmlCheck(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.text, self.problem = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag not in HTML_TAGS:
            self.problem = self.problem or 'Unsupported start tag "%s"' % tag
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.problem = self.problem or 'Unexpected end tag "%s"' % tag
        else:
            self.stack.pop()

    def handle_data(self, data):
        self.text.append(data)


def check_html(text):
    """(what a person would read, None) or (None, why Telegram would refuse it)."""
    parser = _HtmlCheck()
    parser.feed(text)
    parser.close()
    if parser.problem is None and parser.stack:
        parser.problem = 'Can\'t find end tag corresponding to start tag "%s"' % parser.stack[-1]
    if parser.problem:
        return None, "Bad Request: can't parse entities: " + parser.problem
    return "".join(parser.text), None


class Drop(Exception):
    """Close the connection without an answer, as an unreachable API does."""


class Refuse(Exception):
    def __init__(self, status, description, **parameters):
        super().__init__(description)
        self.status, self.description, self.parameters = status, description, parameters


class FakeTelegram:
    def __init__(self, connect_ms=0, request_ms=0):
        self.connect_ms, self.request_ms = connect_ms, request_ms
        self.lock = threading.Condition()
        self.started = time.monotonic()
        self.requests = []          # every request, in arrival order
        self.connections = 0
        self.updates = []           # every update ever queued
        self.confirmed = 0          # the highest offset a getUpdates has sent
        self.next_update_id = 1
        self.next_message_id = 100
        self.chats = {}             # chat id -> messages in order
        self.files = {}             # file_id -> (file_path, bytes)
        self.commands = None
        self.token_valid = True
        self.blocked_chats = set()
        self.planned = []           # [method, times left, Refuse]
        self.poll_serial = 0        # bumped by each getUpdates, so a waiting one can tell it was replaced
        self.port = None
        self.down = False
        self._server = None

    # --- lifecycle -----------------------------------------------------------------------

    def start(self):
        fake = self

        class Handler(_Handler):
            owner = fake

        class Server(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        self.down = False
        self._server = Server(("127.0.0.1", self.port or 0), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def stop(self):
        """Stop listening: new connections are refused, as when the API cannot be reached."""
        self.down = True
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        with self.lock:
            self.lock.notify_all()   # lets a waiting long poll go

    @property
    def base_url(self):
        return "http://127.0.0.1:%d" % self.port

    def now_ms(self):
        return round((time.monotonic() - self.started) * 1000)

    # --- what a scenario does to it ---------------------------------------------------------

    def plan(self, method, times, status, description, **parameters):
        """Answer the next `times` calls of `method` with this refusal.

        A `getUpdates` that is already waiting counts as the next call: it is answered at once,
        as a long poll is when the API fails under it.
        """
        with self.lock:
            self.planned.append([method, times, Refuse(status, description, **parameters)])
            self.lock.notify_all()

    def poll_waiting(self):
        """Whether a `getUpdates` is waiting here now: the channel is listening."""
        with self.lock:
            return any(r["method"] == "getUpdates" and "status" not in r for r in self.requests)

    def planned_left(self, method):
        with self.lock:
            return sum(entry[1] for entry in self.planned if entry[0] == method)

    def _take_planned(self, method):
        """The refusal planned for this call, if one is left. Call with the lock held."""
        for entry in self.planned:
            if entry[0] == method and entry[1] > 0:
                entry[1] -= 1
                return entry[2]
        return None

    def add_file(self, file_id, file_path, data):
        self.files[file_id] = (file_path, data)

    def push(self, update):
        """Queue one update, as if a person had just acted. Returns its arrival time in ms."""
        with self.lock:
            update = dict(update, update_id=self.next_update_id)
            self.next_update_id += 1
            message = update.get("message")
            if message:
                message.setdefault("message_id", self._new_message_id())
                message.setdefault("date", int(time.time()))
                self._chat(message["chat"]["id"]).append({
                    "id": message["message_id"], "from": "person", "kind": _kind_of(message),
                    "text": message.get("text") or message.get("caption") or "",
                    "thread": message.get("message_thread_id"), "reactions": []})
            self.updates.append(update)
            self.lock.notify_all()
            return self.now_ms()

    def _new_message_id(self):
        self.next_message_id += 1
        return self.next_message_id

    def _chat(self, chat_id):
        return self.chats.setdefault(str(chat_id), [])

    # --- what it saw --------------------------------------------------------------------------

    def calls(self, since_ms=0, polls=False):
        with self.lock:
            return [r for r in self.requests if r["t"] >= since_ms and (polls or r["method"] != "getUpdates")]

    def visible(self):
        """Each chat as a person would see it now: the messages still there, in order."""
        with self.lock:
            out = {}
            for chat_id, messages in self.chats.items():
                rows = []
                for m in messages:
                    if m.get("deleted"):
                        continue
                    row = {"from": m["from"], "kind": m["kind"], "text": m["text"]}
                    for key in ("parse_mode", "buttons", "thread", "reactions", "file", "caption"):
                        if m.get(key):
                            row[key] = m[key]
                    rows.append(row)
                out[chat_id] = rows
            return out

    # --- the Bot API ------------------------------------------------------------------------

    def handle(self, method, body, record):
        with self.lock:
            refusal = self._take_planned(method)
        if refusal:
            raise refusal
        fn = getattr(self, "_m_" + method, None)
        if fn is None:
            if method in SEND_MEDIA:
                return self._send_media(method, body, record)
            raise Refuse(404, "Not Found: method not found")
        return fn(body, record)

    def _m_getMe(self, body, record):
        return BOT

    def _m_getUpdates(self, body, record):
        offset = int(body.get("offset") or 0)
        timeout = min(float(body.get("timeout") or 0), 50)
        limit = max(1, min(int(body.get("limit") or 100), 100))
        deadline = time.monotonic() + timeout
        with self.lock:
            self.poll_serial += 1
            mine = self.poll_serial
            self.lock.notify_all()   # a poll that was waiting has been replaced
            if offset > self.confirmed:
                self.confirmed = offset
            while True:
                ready = [u for u in self.updates if u["update_id"] >= self.confirmed][:limit]
                left = deadline - time.monotonic()
                if ready or left <= 0:
                    record["delivered"] = len(ready)
                    return ready
                if self.down:
                    raise Drop()
                refusal = self._take_planned("getUpdates")
                if refusal:
                    raise refusal
                if self.poll_serial != mine:
                    raise Refuse(409, "Conflict: terminated by other getUpdates request; "
                                      "make sure that only one bot instance is running")
                self.lock.wait(left)

    def _m_setMyCommands(self, body, record):
        commands = body.get("commands")
        if not isinstance(commands, list):
            raise Refuse(400, "Bad Request: can't parse commands json object")
        for c in commands:
            if not re.fullmatch(r"[a-z0-9_]{1,32}", str(c.get("command", ""))):
                raise Refuse(400, "Bad Request: BOT_COMMAND_INVALID")
            if not 1 <= len(str(c.get("description", ""))) <= 256:
                raise Refuse(400, "Bad Request: BOT_COMMAND_DESCRIPTION_INVALID")
        self.commands = commands
        return True

    def _text_of(self, body, key="text", limit=MAX_TEXT_UNITS, empty_ok=False):
        text = body.get(key)
        if not isinstance(text, str) or (not text.strip() and not empty_ok):
            raise Refuse(400, "Bad Request: message text is empty")
        shown = text
        mode = body.get("parse_mode")
        if mode == "HTML":
            shown, problem = check_html(text)
            if problem:
                raise Refuse(400, problem)
            if not shown.strip() and not empty_ok:
                raise Refuse(400, "Bad Request: message text is empty")
        elif mode not in (None, "", "Markdown", "MarkdownV2"):
            raise Refuse(400, "Bad Request: unsupported parse_mode")
        if utf16_units(shown) > limit:
            raise Refuse(400, "Bad Request: message is too long" if key == "text"
                         else "Bad Request: message caption is too long")
        return text, mode or None

    def _target(self, body):
        chat_id = body.get("chat_id")
        if chat_id in (None, ""):
            raise Refuse(400, "Bad Request: chat_id is empty")
        chat_id = str(chat_id)
        if not re.fullmatch(r"-?\d+", chat_id):
            raise Refuse(400, "Bad Request: chat not found")
        if chat_id in self.blocked_chats:
            raise Refuse(403, "Forbidden: bot was blocked by the user")
        return chat_id

    def _buttons(self, body):
        markup = body.get("reply_markup")
        if isinstance(markup, str):
            try:
                markup = json.loads(markup)
            except ValueError:
                raise Refuse(400, "Bad Request: can't parse reply keyboard markup JSON object")
        if not markup:
            return None
        rows = markup.get("inline_keyboard")
        if rows is None:
            return None
        out = []
        for row in rows:
            for b in row:
                data = b.get("callback_data", "")
                if not b.get("text") or len(data.encode()) > 64:
                    raise Refuse(400, "Bad Request: BUTTON_DATA_INVALID")
            out.append([[b["text"], b.get("callback_data", "")] for b in row])
        return out

    def _thread(self, body):
        thread = body.get("message_thread_id")
        return None if thread in (None, "") else int(thread)

    def _sent(self, chat_id, entry):
        with self.lock:
            entry = dict(entry, id=self._new_message_id())
            self._chat(chat_id).append(entry)
        return {"message_id": entry["id"], "from": BOT, "date": int(time.time()),
                "chat": {"id": int(chat_id), "type": "private" if int(chat_id) > 0 else "supergroup"},
                "text": entry.get("text", "")}

    def _m_sendMessage(self, body, record):
        chat_id = self._target(body)
        text, mode = self._text_of(body)
        reply = self._sent(chat_id, {"from": "bot", "kind": "text", "text": text, "parse_mode": mode,
                                     "buttons": self._buttons(body), "thread": self._thread(body)})
        record["message_id"] = reply["message_id"]
        return reply

    def _find(self, body):
        chat_id = self._target(body)
        try:
            message_id = int(body.get("message_id"))
        except (TypeError, ValueError):
            raise Refuse(400, "Bad Request: message identifier is not specified")
        for m in self._chat(chat_id):
            if m["id"] == message_id and not m.get("deleted"):
                return chat_id, m
        raise Refuse(400, "Bad Request: message to edit not found")

    def _m_editMessageText(self, body, record):
        chat_id, m = self._find(body)
        if m["from"] != "bot":
            raise Refuse(400, "Bad Request: message can't be edited")
        text, mode = self._text_of(body)
        buttons = self._buttons(body) if "reply_markup" in body else m.get("buttons")
        with self.lock:
            if (text, mode, buttons or None) == (m["text"], m.get("parse_mode"), m.get("buttons") or None):
                raise Refuse(400, "Bad Request: message is not modified: specified new message content and "
                                  "reply markup are exactly the same as a current content and reply markup "
                                  "of the message")
            m.update(text=text, parse_mode=mode, buttons=buttons or None)
            m["edits"] = m.get("edits", 0) + 1
        return {"message_id": m["id"], "chat": {"id": int(chat_id)}, "text": text}

    def _m_editMessageReplyMarkup(self, body, record):
        chat_id, m = self._find(body)
        with self.lock:
            m["buttons"] = self._buttons(body)
        return {"message_id": m["id"], "chat": {"id": int(chat_id)}}

    def _m_deleteMessage(self, body, record):
        try:
            _, m = self._find(body)
        except Refuse as e:
            if "not found" in e.description:
                raise Refuse(400, "Bad Request: message to delete not found")
            raise
        with self.lock:
            m["deleted"] = True
        return True

    def _m_sendChatAction(self, body, record):
        self._target(body)
        if body.get("action") not in ("typing", "upload_photo", "record_video", "upload_video", "record_voice",
                                      "upload_voice", "upload_document", "choose_sticker", "find_location",
                                      "record_video_note", "upload_video_note"):
            raise Refuse(400, "Bad Request: wrong parameter action in request")
        return True

    def _m_setMessageReaction(self, body, record):
        chat_id = self._target(body)
        reaction = body.get("reaction") or []
        if isinstance(reaction, str):
            reaction = json.loads(reaction)
        emoji = [r.get("emoji") for r in reaction]
        if any(r.get("type") != "emoji" or r.get("emoji") not in REACTIONS for r in reaction) or len(emoji) > 1:
            raise Refuse(400, "Bad Request: REACTION_INVALID")
        with self.lock:
            for m in self._chat(chat_id):
                if str(m["id"]) == str(body.get("message_id")) and not m.get("deleted"):
                    m["reactions"] = emoji
                    return True
        raise Refuse(400, "Bad Request: message to react not found")

    def _m_answerCallbackQuery(self, body, record):
        if not body.get("callback_query_id"):
            raise Refuse(400, "Bad Request: query is too old and response timeout expired or query ID is invalid")
        with self.lock:
            self.chats.setdefault("toasts", []).append(
                {"id": 0, "from": "bot", "kind": "toast", "text": body.get("text") or ""})
        return True

    def _m_getFile(self, body, record):
        file_id = body.get("file_id")
        if file_id not in self.files:
            raise Refuse(400, "Bad Request: wrong file_id or the file is temporarily unavailable")
        path, data = self.files[file_id]
        return {"file_id": file_id, "file_unique_id": "u" + str(file_id), "file_size": len(data), "file_path": path}

    def _send_media(self, method, body, record):
        chat_id = self._target(body)
        kind = SEND_MEDIA[method]
        source = body.get(kind)
        if not source:
            raise Refuse(400, "Bad Request: there is no %s in the request" % kind)
        if isinstance(source, str):
            if not re.match(r"https?://", source) and source not in self.files:
                raise Refuse(400, "Bad Request: wrong remote file identifier specified")
            if "unfetchable" in source:
                raise Refuse(400, "Bad Request: failed to get HTTP URL content")
            shown = source
        else:
            shown = "upload:%s (%d bytes)" % (source.get("filename"), source.get("bytes", 0))
        caption = None
        if body.get("caption"):
            caption, _ = self._text_of(body, "caption", MAX_CAPTION_UNITS)
        reply = self._sent(chat_id, {"from": "bot", "kind": kind, "text": "", "file": shown, "caption": caption,
                                     "thread": self._thread(body)})
        record["message_id"] = reply["message_id"]
        return reply


def _kind_of(message):
    for kind in ("photo", "document", "voice", "audio", "video", "sticker"):
        if kind in message:
            return kind
    return "text"


def _multipart(raw, ctype):
    """Fields of a multipart body; a file part becomes {"filename", "bytes"}."""
    m = re.search(r'boundary="?([^";]+)"?', ctype)
    if not m:
        return {}
    out = {}
    for part in raw.split(b"--" + m.group(1).encode()):
        head, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        name = re.search(rb'name="([^"]*)"', head)
        if not name:
            continue
        data = data[:-2] if data.endswith(b"\r\n") else data
        filename = re.search(rb'filename="([^"]*)"', head)
        if filename:
            out[name.group(1).decode()] = {"filename": filename.group(1).decode(), "bytes": len(data)}
        else:
            out[name.group(1).decode()] = data.decode(errors="replace")
    return out


class _Handler(BaseHTTPRequestHandler):
    owner = None
    protocol_version = "HTTP/1.1"   # keep-alive, so a client that reuses connections can

    def setup(self):
        super().setup()
        fake = self.owner
        with fake.lock:
            fake.connections += 1
            self.connection_number = fake.connections
        self.first_request = True
        if fake.connect_ms:
            time.sleep(fake.connect_ms / 1000)   # what a TLS handshake to the real API costs

    def log_message(self, *args):
        pass

    def handle_one_request(self):
        # The daemon may reset an idle keep-alive socket when it stops.
        # Only treat this as EOF while waiting for the next request line.
        self.raw_requestline = None
        try:
            super().handle_one_request()
        except ConnectionResetError:
            if self.first_request or self.raw_requestline is not None:
                raise
            self.close_connection = True

    def _read_body(self):
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            raw = b""
            while True:
                size = int(self.rfile.readline().split(b";")[0].strip() or b"0", 16)
                if size == 0:
                    while self.rfile.readline() not in (b"\r\n", b"\n", b""):
                        pass
                    return raw
                raw += self.rfile.read(size)
                self.rfile.readline()
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _handle(self):
        fake = self.owner
        raw = self._read_body()
        if fake.down:
            self.close_connection = True
            return
        parsed = urllib.parse.urlsplit(self.path)
        match = _PATH.match(parsed.path)
        is_file = bool(match and match.group(1))
        token = match.group(2) if match else ""
        method = match.group(3) if match else parsed.path
        ctype = self.headers.get("Content-Type") or ""
        body = {k: v[-1] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        if ctype.startswith("application/json"):
            try:
                given = json.loads(raw) if raw else {}
            except ValueError:
                given = None
            if isinstance(given, dict):
                body.update(given)
        elif ctype.startswith("multipart/form-data"):
            body.update(_multipart(raw, ctype))
        elif ctype.startswith("application/x-www-form-urlencoded"):
            body.update({k: v[-1] for k, v in urllib.parse.parse_qs(raw.decode(errors="replace")).items()})
        record = {"t": fake.now_ms(), "http": self.command, "method": ("file:" + method) if is_file else method,
                  "body": body, "encoding": ctype.split(";")[0] or None, "bytes_in": len(raw),
                  "connection": self.connection_number, "new_connection": self.first_request}
        self.first_request = False
        with fake.lock:
            fake.requests.append(record)
        if fake.request_ms:
            time.sleep(fake.request_ms / 1000)
        payload, status, out_type = None, 200, "application/json"
        try:
            if not match:
                raise Refuse(404, "Not Found")
            if token != TOKEN or not fake.token_valid:
                raise Refuse(401, "Unauthorized")
            if is_file:
                wanted = urllib.parse.unquote(method)
                data = next((d for path, d in fake.files.values() if path == wanted), None)
                if data is None:
                    raise Refuse(404, "Not Found")
                payload, out_type = data, "application/octet-stream"
            else:
                payload = json.dumps({"ok": True, "result": fake.handle(method, body, record)}).encode()
        except Drop:
            record["status"] = None
            self.close_connection = True
            return
        except Refuse as e:
            status = e.status
            answer = {"ok": False, "error_code": e.status, "description": e.description}
            if e.parameters:
                answer["parameters"] = e.parameters
            payload = json.dumps(answer).encode()
        record["status"] = status
        record["ms"] = fake.now_ms() - record["t"]
        record["bytes_out"] = len(payload)
        try:
            self.send_response(status)
            self.send_header("Content-Type", out_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except OSError:
            record["status"] = None   # the client had gone

    do_GET = _handle
    do_POST = _handle
