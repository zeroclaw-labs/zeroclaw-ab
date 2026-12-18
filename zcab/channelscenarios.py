"""The conversations `zcab channel` plays at each arm.

A scenario is a function of a `Stage` (see `channelbench.py`). It queues updates at the
stand-in Bot API as a person would cause them, decides what the scripted model answers,
and waits for the channel to finish. What the stand-ins recorded is compared afterwards;
a scenario adds `stage.notes[...]` only for things they cannot see, such as the daemon's
health report.

Options a scenario can ask for, which each arm turns into its own config keys:
`mention_only`, `stream` ("partial"), `draft_interval_ms`, `approval_timeout` (seconds),
`download_media`, `media_pipeline`, `supervised` (tools that need approval) and `peers`.
"""
import statistics

from . import faketelegram

TESS = {"id": 1001, "is_bot": False, "first_name": "Tess", "username": "tess_tester", "language_code": "en"}
OTTO = {"id": 2002, "is_bot": False, "first_name": "Otto", "username": "otto_other", "language_code": "en"}
GROUP = {"id": -1005006007, "type": "supergroup", "title": "Bench group"}
FORUM = {"id": -1007008009, "type": "supergroup", "title": "Bench forum", "is_forum": True}
MENTION = "@" + faketelegram.BOT["username"]
def _png(width=96, height=64):
    """A small picture that decodes: a colour gradient, as real PNG bytes."""
    import struct
    import zlib
    rows = b"".join(b"\0" + b"".join(bytes((x * 255 // width, y * 255 // height, 160)) for x in range(width))
                    for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


PNG = _png()
NOTES = b"Meeting notes\n\n- the launch moved to Friday\n- Tess owns the checklist\n"

SCENARIOS = {}


def scenario(name, group, title, **options):
    def register(fn):
        extra = {k: options.pop(k) for k in ("before_start", "wait_for_poll") if k in options}
        SCENARIOS[name] = {"title": title, "group": group, "options": options, "run": fn, **extra}
        return fn
    return register


def private(user):
    return {"id": user["id"], "type": "private", "first_name": user["first_name"], "username": user["username"]}


def text(body, user=TESS, chat=None, **extra):
    return {"message": {"from": user, "chat": chat or private(user), "text": body, **extra}}


def press(stage, data, message_id, user=TESS, chat=None):
    stage.press_count = getattr(stage, "press_count", 0) + 1
    return {"callback_query": {
        "id": "zcab-press-%d" % stage.press_count, "from": user, "chat_instance": "zcab", "data": data,
        "message": {"message_id": message_id, "from": faketelegram.BOT, "chat": chat or private(user),
                    "date": 0, "text": "prompt"}}}


MARKDOWN = """# Formatting check

**bold**, __also bold__, *italic*, `inline code`, ~~struck~~, and a [link](https://example.com/docs?a=1&b=2).

Characters that must be escaped: a < b && c > "d" and it's fine.

```python
def greet(name):
    return f"<hello {name}>"
```

| item | qty | note |
|------|-----|------|
| apples | 3 | fresh |
| pears | 12 | a < b |

- a list item
- another one

## A second header

1. first
2. second with `code` and **bold**

> a quoted line
"""


def long_reply():
    para = ("This is paragraph {n} of a long reply. It exists to push the message past "
            "Telegram's 4096 character limit so the channel has to split it into parts. ")
    out = ["## A long reply\n"]
    for n in range(1, 13):
        out.append(para.format(n=n) * 3 + "\n")
    out.append("```text\n" + "\n".join("code line %03d: value = compute(input_%03d)" % (i, i) for i in range(1, 70)) + "\n```\n")
    out.append("| row | squared | cubed |\n|-----|---------|-------|\n" + "\n".join(
        "| %d | %d | %d |" % (i, i * i, i ** 3) for i in range(1, 60)) + "\n")
    for n in range(13, 20):
        out.append(para.format(n=n) * 3 + "\n")
    out.append("**End of the long reply.**")
    return "\n".join(out)


# --- messages in -------------------------------------------------------------------------

@scenario("text", "Messages in", "a private text message")
def _text(stage):
    stage.turn(text("hello there"), TESS["id"])


@scenario("reply_quote", "Messages in", "a message that replies to an earlier one")
def _reply_quote(stage):
    earlier = {"message_id": 41, "from": OTTO, "chat": private(TESS), "date": 1, "text": "the launch moved to Friday\nsecond line"}
    stage.turn(text("is that still right?", reply_to_message=earlier), TESS["id"])


@scenario("forward", "Messages in", "a forwarded message")
def _forward(stage):
    stage.turn(text("forwarded words", forward_origin={"type": "user", "sender_user": OTTO, "date": 1},
                    forward_from=OTTO, forward_date=1), TESS["id"])


@scenario("photo", "Messages in", "a photo with a caption", download_media=True, media_pipeline=True)
def _photo(stage):
    stage.tg.add_file("photo-small", "photos/file_1.png", PNG[:64])
    stage.tg.add_file("photo-large", "photos/file_2.png", PNG)
    stage.turn({"message": {"from": TESS, "chat": private(TESS), "caption": "what is in this picture", "photo": [
        {"file_id": "photo-small", "file_unique_id": "s", "file_size": 64, "width": 90, "height": 90},
        {"file_id": "photo-large", "file_unique_id": "l", "file_size": len(PNG), "width": 800, "height": 800}]}},
        TESS["id"])


@scenario("document", "Messages in", "a text document with a caption", download_media=True, media_pipeline=True)
def _document(stage):
    stage.tg.add_file("doc-1", "documents/file_3.txt", NOTES)
    stage.turn({"message": {"from": TESS, "chat": private(TESS), "caption": "summarise this", "document": {
        "file_id": "doc-1", "file_unique_id": "d", "file_name": "meeting notes.txt", "mime_type": "text/plain",
        "file_size": len(NOTES)}}}, TESS["id"])


@scenario("album", "Messages in", "an album of two photos with one caption", download_media=True, media_pipeline=True)
def _album(stage):
    before = len(stage.bot_messages(TESS["id"]))
    for n in (0, 1):
        stage.tg.add_file("album-%d" % n, "photos/album_%d.png" % n, _png(96 + 8 * n, 64))
        message = {"from": TESS, "chat": private(TESS), "media_group_id": "group-77", "photo": [
            {"file_id": "album-%d" % n, "file_unique_id": "a%d" % n, "file_size": len(_png(96 + 8 * n, 64)), "width": 800, "height": 800}]}
        if n == 0:
            message["caption"] = "two pictures"
        stage.push({"message": message})
    stage.wait(lambda: len(stage.bot_messages(TESS["id"])) > before, 45, "a reply to the album")
    stage.settle(quiet_ms=2500)


@scenario("voice", "Messages in", "a voice note, with transcription off", download_media=True, media_pipeline=True)
def _voice(stage):
    stage.tg.add_file("voice-1", "voice/file_9.oga", b"OggS" + b"\0" * 400)
    stage.push({"message": {"from": TESS, "chat": private(TESS), "voice": {
        "file_id": "voice-1", "file_unique_id": "v", "duration": 3, "mime_type": "audio/ogg", "file_size": 404}}})
    stage.pause(6)
    stage.settle()


@scenario("sticker", "Messages in", "a sticker, which neither should answer")
def _sticker(stage):
    stage.push({"message": {"from": TESS, "chat": private(TESS), "sticker": {
        "file_id": "st", "file_unique_id": "st", "type": "regular", "width": 512, "height": 512,
        "is_animated": False, "is_video": False, "emoji": "\U0001F600"}}})
    stage.pause(4)
    stage.settle()


@scenario("burst", "Messages in", "three messages sent one right after another")
def _burst(stage):
    for n in (1, 2, 3):
        stage.push(text("burst message %d" % n))
    stage.wait(lambda: len(stage.bot_messages(TESS["id"])) >= 3, 60, "three replies")
    stage.settle()


@scenario("unknown_sender", "Messages in", "a message from someone who is not a peer")
def _unknown_sender(stage):
    stage.push(text("let me in", user=OTTO))
    stage.pause(5)
    stage.settle()


# --- replies out -------------------------------------------------------------------------

@scenario("markdown", "Replies out", "a reply using every kind of Markdown")
def _markdown(stage):
    stage.reply = MARKDOWN
    stage.turn(text("show me formatting"), TESS["id"])


@scenario("long", "Replies out", "a reply of about 12,000 characters")
def _long(stage):
    stage.reply = long_reply()
    stage.turn(text("tell me everything"), TESS["id"], replies=3)
    stage.settle(quiet_ms=2500)


@scenario("html_refused", "Replies out", "Telegram refuses the formatted reply once")
def _html_refused(stage):
    stage.reply = "a reply with **bold** that Telegram will refuse as HTML"
    stage.tg.plan("sendMessage", 1, 400, "Bad Request: can't parse entities: Unsupported start tag \"x\" at byte offset 7")
    stage.turn(text("say something bold"), TESS["id"])


@scenario("blocked", "Replies out", "the person has blocked the bot")
def _blocked(stage):
    stage.tg.blocked_chats.add(str(TESS["id"]))
    mark = stage.push(text("are you there"))
    stage.wait(lambda: any(r["method"] == "sendMessage" and r.get("status") == 403 for r in stage.tg.calls(mark)),
               30, "a refused sendMessage")
    stage.settle(quiet_ms=3000)
    stage.notes["daemon alive"] = stage.daemon.poll() is None


@scenario("flood_wait", "Replies out", "Telegram asks the bot to wait 2 s before sending")
def _flood_wait(stage):
    stage.tg.plan("sendMessage", 1, 429, "Too Many Requests: retry after 2", retry_after=2)
    stage.turn(text("please answer"), TESS["id"])


@scenario("marker_photo", "Replies out", "a reply that names a picture by URL")
def _marker_photo(stage):
    stage.reply = "Here is the chart. [IMAGE:https://example.com/charts/q3.png]"
    stage.turn(text("show the chart"), TESS["id"], replies=2)


@scenario("marker_unfetchable", "Replies out", "a reply that names a file Telegram cannot fetch")
def _marker_unfetchable(stage):
    stage.reply = "The report: [DOCUMENT:https://example.com/unfetchable/report.pdf]"
    stage.turn(text("send the report"), TESS["id"], replies=2)


@scenario("url_only", "Replies out", "a reply that is nothing but a file URL")
def _url_only(stage):
    stage.reply = "https://example.com/files/handbook.pdf"
    stage.turn(text("link please"), TESS["id"])


# --- groups ------------------------------------------------------------------------------

@scenario("group", "Groups", "a message in a group")
def _group(stage):
    stage.turn(text("hello group", chat=GROUP), GROUP["id"])


@scenario("mention_only_ignored", "Groups", "mention_only: a group message not addressed to the bot", mention_only=True)
def _mention_only_ignored(stage):
    stage.push(text("just chatting among ourselves", chat=GROUP))
    stage.pause(5)
    stage.settle()


@scenario("mention_only_mention", "Groups", "mention_only: a group message that mentions the bot", mention_only=True)
def _mention_only_mention(stage):
    body = MENTION + " what time is it"
    stage.turn(text(body, chat=GROUP, entities=[{"type": "mention", "offset": 0, "length": len(MENTION)}]), GROUP["id"])


@scenario("mention_only_reply", "Groups", "mention_only: a reply to one of the bot's messages", mention_only=True)
def _mention_only_reply(stage):
    earlier = {"message_id": 77, "from": faketelegram.BOT, "chat": GROUP, "date": 1, "text": "an earlier answer"}
    stage.turn(text("and a follow-up", chat=GROUP, reply_to_message=earlier), GROUP["id"])


@scenario("topic", "Groups", "a message in a forum topic")
def _topic(stage):
    stage.turn(text("hello topic", chat=FORUM, message_thread_id=77, is_topic_message=True), FORUM["id"])


# --- streaming ---------------------------------------------------------------------------

def _streamed(stage, content, pieces, gap):
    def reply(request, record):
        if record["last_role"] == "tool":
            return {"content": "done"}
        return {"content": content, "pieces": pieces, "piece_gap": gap}
    return reply


@scenario("stream", "Streaming", "a reply streamed over three seconds", stream="partial")
def _stream(stage):
    content = " ".join("Piece %d of a streamed reply, with **bold** text in it." % n for n in range(1, 9))
    stage.reply = _streamed(stage, content, 8, 0.4)
    stage.turn(text("stream it"), TESS["id"])
    stage.wait(lambda: any("Piece 8" in m["text"] and m.get("parse_mode") for m in stage.bot_messages(TESS["id"])),
               30, "the finished streamed reply")
    stage.settle(quiet_ms=2500)


@scenario("stream_long", "Streaming", "a streamed reply too long for one message", stream="partial")
def _stream_long(stage):
    stage.reply = _streamed(stage, long_reply(), 6, 0.4)
    stage.turn(text("stream everything"), TESS["id"])
    stage.wait(lambda: any("End of the long reply" in m["text"] for m in stage.bot_messages(TESS["id"])),
               45, "the end of the long streamed reply")
    stage.settle(quiet_ms=2500)


# --- approvals ---------------------------------------------------------------------------

def _wants_tool(stage):
    """The model asks for 6 x 7 from the calculator once, then reports what came back."""
    def reply(request, record):
        if record["last_role"] == "tool":
            return {"content": "The tool answered: " + record["last"][:300]}
        if "calculator" not in record["tools"]:
            return {"content": "No calculator was offered."}
        return {"tool": "calculator", "arguments": {"function": "multiply", "values": [6, 7]}}
    return reply


def _prompt(stage, chat_id, timeout=45):
    """Wait for a message with buttons; return (message id, {button label: callback data})."""
    def find():
        return [m for m in stage.bot_messages(chat_id) if m.get("buttons")]
    if not stage.wait(lambda: bool(find()), timeout, "the approval prompt"):
        return None, {}
    m = find()[-1]
    return m["id"], {label: data for row in m["buttons"] for label, data in row}


def _data(buttons, word):
    return next((data for label, data in buttons.items() if word in label.lower() or data.endswith(":" + word)), None)


def _approval(stage, word, by=TESS, then=None):
    stage.reply = _wants_tool(stage)
    before = len(stage.bot_messages(TESS["id"]))
    stage.push(text("work out six times seven"))
    message_id, buttons = _prompt(stage, TESS["id"])
    if message_id is None:
        return
    stage.notes["button labels"] = sorted(buttons)
    data = _data(buttons, word)
    if data is None:
        stage.problems.append("no %s button on the prompt" % word)
        return
    stage.push(press(stage, data, message_id, user=by, chat=private(TESS)))
    if then is not None:
        stage.pause(3)
        stage.push(press(stage, data, message_id, user=then, chat=private(TESS)))
    stage.wait(lambda: len(stage.bot_messages(TESS["id"])) >= before + 2, 45, "the reply after the decision")
    stage.settle()


@scenario("approve", "Approvals", "a tool call the person approves", supervised=["calculator"])
def _approve(stage):
    _approval(stage, "approve")


@scenario("deny", "Approvals", "a tool call the person denies", supervised=["calculator"])
def _deny(stage):
    _approval(stage, "deny")


@scenario("approval_timeout", "Approvals", "a tool call nobody answers for 6 s", supervised=["calculator"], approval_timeout=6)
def _approval_timeout(stage):
    stage.reply = _wants_tool(stage)
    before = len(stage.bot_messages(TESS["id"]))
    stage.push(text("work out six times seven"))
    message_id, _ = _prompt(stage, TESS["id"])
    if message_id is None:
        return
    stage.wait(lambda: len(stage.bot_messages(TESS["id"])) >= before + 2, 60, "the reply after the timeout")
    stage.settle()


@scenario("approval_outsider", "Approvals", "someone else presses first, then the person", supervised=["calculator"])
def _approval_outsider(stage):
    _approval(stage, "approve", by=OTTO, then=TESS)


# --- lifecycle and failures --------------------------------------------------------------

@scenario("startup", "Lifecycle and failures", "what the channel does when the daemon starts")
def _startup(stage):
    stage.marks.append(0)
    stage.notes["commands"] = [c.get("command") for c in stage.tg.commands or []]
    stage.notes["health"] = stage.health()


@scenario("new_command", "Lifecycle and failures", "the /new command")
def _new_command(stage):
    stage.turn(text("remember the word pineapple"), TESS["id"])
    stage.turn(text("/new", entities=[{"type": "bot_command", "offset": 0, "length": 4}]), TESS["id"])


@scenario("idle", "Lifecycle and failures", "a minute with nothing to do")
def _idle(stage):
    from .channelbench import process_usage
    stage.marks.append(stage.tg.now_ms())
    cpu_before = process_usage(stage.daemon.pid)[0]
    stage.pause(60)
    cpu_after = process_usage(stage.daemon.pid)[0]
    stage.metrics["idle_polls_per_minute"] = len([r for r in stage.tg.calls(stage.marks[0], polls=True)
                                                   if r["method"] == "getUpdates"])
    stage.metrics["idle_requests_per_minute"] = len(stage.tg.calls(stage.marks[0], polls=True))
    if cpu_before is not None and cpu_after is not None:
        stage.metrics["idle_cpu_ms_per_minute"] = cpu_after - cpu_before
    stage.notes["health"] = stage.health()


@scenario("outage", "Lifecycle and failures", "the Bot API is unreachable for 20 s, then a message")
def _outage(stage):
    stage.marks.append(stage.tg.now_ms())
    stage.tg.stop()
    stage.pause(20)
    stage.notes["health during"] = stage.health()
    stage.tg.start()
    back = stage.tg.now_ms()
    stage.wait(lambda: any(r["method"] == "getUpdates" for r in stage.tg.calls(back, polls=True)), 90,
               "the first getUpdates after the outage")
    polls = [r["t"] for r in stage.tg.calls(back, polls=True) if r["method"] == "getUpdates"]
    if polls:
        stage.metrics["recovery_ms"] = polls[0] - back
    mark = stage.turn(text("are you back"), TESS["id"])
    sent = [r["t"] for r in stage.tg.calls(mark) if r["method"] == "sendMessage" and r.get("status") == 200]
    if sent:
        stage.metrics["reply_ms"] = sent[0] - mark   # from the message, not from the start of the outage
    waited = stage.wait_healthy(120)   # the daemon reads a channel's health about every 30 s
    stage.notes["health recovers"] = waited is not None
    if waited is not None:
        stage.metrics["health_ok_ms"] = stage.tg.now_ms() - back
    stage.notes["daemon alive"] = stage.daemon.poll() is None


def _revoke(stage):
    stage.tg.token_valid = False


@scenario("revoked", "Lifecycle and failures", "Telegram refuses the token for 60 s", before_start=_revoke)
def _revoked(stage):
    stage.marks.append(0)
    stage.pause(60)
    stage.notes["health"] = stage.health()
    stage.notes["daemon alive"] = stage.daemon.poll() is None
    stage.metrics["refused_requests"] = len([r for r in stage.tg.calls(polls=True) if r.get("status") == 401])


def _after_failed_polls(stage, times, status, description, words, timeout):
    """Fail the next polls, wait until the channel has taken every failure, then send a message."""
    stage.marks.append(stage.tg.now_ms())
    stage.tg.plan("getUpdates", times, status, description)
    stage.wait(lambda: stage.tg.planned_left("getUpdates") == 0, timeout, "the channel to take the failed polls")
    # Counted over the whole run: the poll that takes the first failure may have been waiting
    # since before this scenario began.
    stage.metrics["failed_polls"] = len([r for r in stage.tg.calls(polls=True)
                                         if r["method"] == "getUpdates" and r.get("status") == status])
    before = len(stage.bot_messages(TESS["id"]))
    mark = stage.tg.push(text(words))
    stage.wait(lambda: len(stage.bot_messages(TESS["id"])) > before, timeout, "the reply after the failures")
    sent = [r["t"] for r in stage.tg.calls(mark) if r["method"] == "sendMessage" and r.get("status") == 200]
    if sent:
        stage.metrics["after_failures_reply_ms"] = sent[0] - mark
    stage.settle()
    stage.notes["daemon alive"] = stage.daemon.poll() is None


@scenario("conflict", "Lifecycle and failures", "another consumer takes three polls, then a message")
def _conflict(stage):
    _after_failed_polls(stage, 3, 409, "Conflict: terminated by other getUpdates request; "
                                       "make sure that only one bot instance is running", "after the conflict", 180)


@scenario("server_errors", "Lifecycle and failures", "three polls answered 502, then a message")
def _server_errors(stage):
    _after_failed_polls(stage, 3, 502, "Bad Gateway", "after the errors", 120)


# --- load --------------------------------------------------------------------------------

@scenario("latency", "Load", "twelve messages, one at a time")
def _latency(stage):
    times = []
    gaps = (0.35, 1.1, 0.7, 1.9, 0.2, 1.4, 0.9, 0.55, 1.7, 0.05, 1.25, 0.8)
    for n, gap in enumerate(gaps, 1):
        stage.pause(gap)
        before = len(stage.bot_messages(TESS["id"]))
        mark = stage.push(text("ping %d" % n))
        if not stage.wait(lambda: len(stage.bot_messages(TESS["id"])) > before, 45, "reply %d" % n):
            break
        sent = [r["t"] for r in stage.tg.calls(mark) if r["method"] == "sendMessage" and r.get("status") == 200]
        times.append(sent[0] - mark)
        stage.settle(quiet_ms=600)
    if times:
        stage.metrics["turn_reply_median_ms"] = statistics.median(times)
        stage.metrics["turn_reply_worst_ms"] = max(times)
        stage.metrics["reply_ms"] = statistics.median(times)   # the first turn alone says little


@scenario("slow_model", "Load", "two people write while the model takes 3 s per answer", peers=["tess_tester", "1001", "otto_other", "2002"])
def _slow_model(stage):
    def reply(request, record):
        from .channelbench import said
        return {"content": "Echo: " + said(record["user"]), "delay": 3}
    stage.reply = reply
    first = stage.push(text("question from Tess"))
    stage.pause(0.8)
    stage.push(text("question from Otto", user=OTTO))
    stage.wait(lambda: stage.bot_messages(TESS["id"]) and stage.bot_messages(OTTO["id"]), 60, "both replies")
    stage.settle()
    sent = [r["t"] for r in stage.tg.calls(first) if r["method"] == "sendMessage" and r.get("status") == 200]
    if len(sent) >= 2:
        stage.metrics["both_answered_ms"] = sent[1] - first
