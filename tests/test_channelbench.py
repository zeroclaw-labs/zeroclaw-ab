"""The channel benchmark's spec checks, stand-ins, comparison and report. No binary needed."""
import json
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zcab import channelbench, faketelegram, scriptedmodel  # noqa: E402
from zcab.channelscenarios import SCENARIOS, TESS, private, text  # noqa: E402

ARMS = {"builtin": {"binary": "zeroclaw"},
        "plugin": {"binary": "zeroclaw", "channel": "plugin", "plugin_manifest": "p/manifest.toml",
                   "plugin_wasm": "p/telegram.wasm", "plugin_config": {"poll_interval_ms": 500}}}


def call(fake, method, body=None, token=faketelegram.TOKEN, timeout=10):
    """POST one Bot API method to the stand-in; returns (status, decoded answer)."""
    request = urllib.request.Request("%s/bot%s/%s" % (fake.base_url, token, method),
                                     data=json.dumps(body or {}).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, json.loads(answer.read())
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read())


class Spec(unittest.TestCase):
    def test_defaults_fill_in_and_paths_resolve_from_the_spec_folder(self):
        spec = channelbench.validate({"run": {"name": "t"}, "arms": ARMS}, Path("/specs"))
        self.assertEqual(spec["run"]["rounds"], 1)
        self.assertEqual(spec["run"]["scenarios"], list(SCENARIOS))
        self.assertEqual(spec["network"], {"connect_ms": 0, "request_ms": 0})
        self.assertEqual(spec["arms"]["builtin"]["channel"], "builtin")
        self.assertEqual(spec["arms"]["plugin"]["plugin_wasm"], "/specs/p/telegram.wasm")
        self.assertEqual(spec["arms"]["plugin"]["plugin_config"], {"poll_interval_ms": 500})

    def test_mistakes_are_errors(self):
        bad = [
            {"run": {}, "arms": ARMS},
            {"run": {"name": "has space"}, "arms": ARMS},
            {"run": {"name": "t", "round": 2}, "arms": ARMS},
            {"run": {"name": "t", "scenarios": ["no_such_scenario"]}, "arms": ARMS},
            {"run": {"name": "t", "scenarios": []}, "arms": ARMS},
            {"run": {"name": "t"}, "network": {"connect_ms": -1}, "arms": ARMS},
            {"run": {"name": "t"}, "model": {}, "arms": ARMS},
            {"run": {"name": "t"}, "arms": {}},
            {"run": {"name": "t"}, "arms": {"a": {"description": "no binary"}}},
            {"run": {"name": "t"}, "arms": {"a": {"binary": "z", "channel": "webhook"}}},
            {"run": {"name": "t"}, "arms": {"a": {"binary": "z", "channel": "plugin"}}},                  # no plugin files
            {"run": {"name": "t"}, "arms": {"a": {"binary": "z", "plugin_wasm": "x.wasm"}}},             # not a plugin arm
            {"run": {"name": "t"}, "arms": {"a": dict(ARMS["plugin"], channel_config={"x": 1})}},
        ]
        for doc in bad:
            with self.assertRaises(channelbench.ChannelBenchError, msg=doc):
                channelbench.validate(doc, Path("/"))

    def test_arm_names_are_single_directory_names(self):
        for name in ("", ".", "..", "group/arm", "group\\arm"):
            with self.subTest(name=name), self.assertRaises(channelbench.ChannelBenchError):
                channelbench.validate({"run": {"name": "t"}, "arms": {name: ARMS["builtin"]}}, Path("/"))

    def test_plugin_archive_paths_are_checked_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, wasm, mirror = root / "manifest.toml", root / "test.wasm", root / "mirror"
            wasm.write_bytes(b"test")
            valid = dict(name="telegram", version="0.5.0-rc.1+build", wasm_path="bin/test.wasm")
            for change in ({"name": "group/bot"}, {"version": "v/1"}, {"wasm_path": "../test.wasm"},
                           {"wasm_path": "/test.wasm"}, {"wasm_path": "manifest.toml"}, {}):
                values = {**valid, **change}
                manifest.write_text("".join(f"{k} = {json.dumps(v)}\n" for k, v in values.items()))
                if change:
                    with self.subTest(change=change), self.assertRaises(channelbench.ChannelBenchError):
                        channelbench.pack_plugin(manifest, wasm, mirror, "http://127.0.0.1")
                    self.assertFalse(mirror.exists())
                else:
                    channelbench.pack_plugin(manifest, wasm, mirror, "http://127.0.0.1")
                    with zipfile.ZipFile(next((mirror / "archives").glob("*.zip"))) as archive:
                        self.assertEqual(archive.namelist(), ["telegram/manifest.toml", "telegram/bin/test.wasm"])


class Session(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "results"
        self.spec = channelbench.validate({
            "run": {"name": "t", "rounds": 2, "scenarios": ["text", "markdown"]},
            "arms": {name: {"binary": sys.executable} for name in ("a", "b")},
        }, self.out)

    def test_invalid_override_does_not_create_a_session(self):
        for rounds in (0, -1):
            with self.subTest(rounds=rounds), self.assertRaisesRegex(channelbench.ChannelBenchError, "--rounds"):
                channelbench.run(self.spec, self.out, rounds=rounds)
        self.assertFalse(self.out.exists())

    def test_first_arm_rotates_for_each_scenario_across_rounds(self):
        with patch.object(channelbench, "run_one", return_value={"problems": []}) as run_one, \
                patch.object(channelbench, "write_report"):
            channelbench.run(self.spec, self.out, progress=lambda _: None)
        self.assertEqual([call.args[1:3] for call in run_one.call_args_list],
                         [("a", "text"), ("b", "text"), ("b", "markdown"), ("a", "markdown"),
                          ("b", "text"), ("a", "text"), ("a", "markdown"), ("b", "markdown")])

    def test_invalid_manifest_fails_before_a_session_starts(self):
        manifest = self.out.parent / "manifest.toml"
        manifest.write_text('name = "bot"\nversion = "0.5.0"\nwasm_path = "../test.wasm"\n')
        self.spec["arms"]["b"].update(channel="plugin", plugin_manifest=str(manifest), plugin_wasm=sys.executable)
        with self.assertRaisesRegex(channelbench.ChannelBenchError, "wasm_path"):
            channelbench.run(self.spec, self.out)
        self.assertFalse(self.out.exists())


class Config(unittest.TestCase):
    def test_a_built_in_arm_gets_a_channel_table_and_a_plugin_arm_does_not(self):
        options = {"mention_only": True, "supervised": ["calculator"], "media_pipeline": True}
        settings = channelbench.channel_settings("builtin", options, "http://127.0.0.1:9")
        doc = tomllib.loads(channelbench.render_config(4, 1234, "telegram.bench", options, builtin=settings))
        self.assertEqual(doc["channels"]["telegram"]["bench"], {
            "bot_token": faketelegram.TOKEN, "api_base_url": "http://127.0.0.1:9", "mention_only": True, "enabled": True})
        self.assertEqual(doc["agents"]["bench"]["channels"], ["telegram.bench"])
        self.assertEqual(doc["peer_groups"]["bench"]["channel"], "telegram.bench")
        self.assertEqual(doc["risk_profiles"]["bench"], {"level": "supervised", "always_ask": ["calculator"]})
        self.assertTrue(doc["media_pipeline"]["enabled"])
        self.assertEqual(doc["providers"]["models"]["openai"]["bench"]["uri"], "http://127.0.0.1:1234/v1")
        plain = tomllib.loads(channelbench.render_config(4, 1234, "plugin.bench", {}))
        self.assertNotIn("channels", plain)
        self.assertEqual(plain["risk_profiles"]["bench"], {"level": "full"})

    def test_options_become_each_channels_own_keys(self):
        options = {"stream": "partial", "approval_timeout": 6, "download_media": True}
        plugin = channelbench.channel_settings("plugin", options, "http://x")
        self.assertEqual((plugin["stream_mode"], plugin["approval_timeout_secs"], plugin["download_media"]), ("partial", 6, True))
        # A plugin is told who the peers are, and its own name where it has to recognise it.
        self.assertEqual(plugin["allowed_users"], ["tess_tester", "1001"])
        self.assertNotIn("bot_username", plugin)
        named = channelbench.channel_settings("plugin", {"mention_only": True, "peers": ["a"]}, "http://x")
        self.assertEqual((named["allowed_users"], named["bot_username"]), (["a"], "zcab_bench_bot"))
        builtin = channelbench.channel_settings("builtin", options, "http://x")
        self.assertNotIn("download_media", builtin)   # the built-in channel always fetches files

    def test_the_instance_key_is_the_one_zeroclaw_derives(self):
        self.assertEqual(channelbench.instance_key("telegram", "live"), "zpi1_WyJ0ZWxlZ3JhbSIsImNoYW5uZWwiLCJsaXZlIl0")


class Comparison(unittest.TestCase):
    def test_what_differs_between_runs_for_no_reason_is_taken_out(self):
        self.assertEqual(channelbench.normalize_text("[2026-12-10 14:35:15 -05:00] hello"), "[time] hello")
        self.assertEqual(channelbench.normalize_text("approval:9eb2d972ceacdbd7:approve"), "approval:ID:approve")
        self.assertEqual(channelbench.normalize_text("see [IMAGE:data:image/png;base64,iVBORw0KGgo=] here"),
                         "see [IMAGE:image/png inline] here")
        self.assertEqual(channelbench.normalize_text("see /tmp/zcab-ch-ab12/w/cfg/workspace/telegram_files/a.png now"),
                         "see <run>/a.png now")

    def test_the_recorded_system_prompt_names_no_machine_and_no_temporary_path(self):
        prompt = ("## Workspace\n\nWorking directory: `/tmp/zcab-ch-ab12/w/cfg/agents/bench/workspace`\n\n"
                  "## Runtime\n\nHost: build-07.example | OS: linux | Shell: bash | Model: zcab-scripted\n\nHost: is a word here.")
        self.assertEqual(channelbench.normalize_prompt(prompt),
                         "## Workspace\n\nWorking directory: `<run>/workspace`\n\n"
                         "## Runtime\n\nHost: <host> | OS: linux | Shell: bash | Model: zcab-scripted\n\nHost: is a word here.")
        self.assertEqual(channelbench.normalize_prompt(None), "")

    def test_the_hosts_context_line_is_split_from_the_message(self):
        shown = ("[turn-context] time=14:35:15 date=2026-12-10 weekday=Thursday tz=-05:00 channel=plugin sender=tess. More.\n\n\n\n"
                 "[2026-12-10 14:35:15 -05:00] hello there")
        context, message = channelbench.split_context(shown)
        self.assertTrue(context.startswith("[turn-context]") and "hello" not in context)
        self.assertEqual(channelbench.normalize_text(context), "[turn-context] time=<now> channel=plugin sender=tess. More.")
        self.assertEqual(channelbench.said(shown), "hello there")
        view = channelbench.model_view([
            {"system": "", "user": channelbench.PRECHECK_PREFIX + " ...", "images": 0, "last_role": "user", "last": ""},
            {"system": channelbench.CONSOLIDATION_PREFIX + ". Given ...", "user": "User: hello there", "images": 0,
             "last_role": "user", "last": ""},
            {"system": "the agent's prompt", "user": shown, "images": 1, "last_role": "user", "last": shown}])
        self.assertEqual(view, [{"user": "[time] hello there", "images": 1}])

    def test_calls_are_counted_by_what_they_do(self):
        calls = [
            {"method": "setMessageReaction", "status": 400, "body": {"chat_id": "1", "message_id": 5, "reaction": [{"type": "emoji", "emoji": "x"}]}},
            {"method": "sendChatAction", "status": 200, "body": {"chat_id": "1", "action": "typing"}},
            {"method": "sendChatAction", "status": 200, "body": {"chat_id": "1", "action": "typing"}},
            {"method": "sendMessage", "status": 200, "body": {"chat_id": "1", "text": "hello", "parse_mode": "HTML"}},
            {"method": "setMessageReaction", "status": 200, "body": {"chat_id": "1", "message_id": 5, "reaction": []}},
        ]
        self.assertEqual(channelbench.summarize_calls(calls), {
            "sendChatAction chat_id=1 action=typing -> 200": 1,     # typing repeats with the turn's length
            "sendMessage chat_id=1 parse_mode=HTML text[5] -> 200": 1,
            "setMessageReaction chat_id=1 reaction=acknowledge -> sent": 1,   # any emoji, accepted or not
            "setMessageReaction chat_id=1 reaction=none -> 200": 1})

    def test_compare_names_the_views_that_differ(self):
        a = {"visible": {"1": []}, "model": [], "calls": {"x": 1}, "notes": {}}
        self.assertEqual(channelbench.compare(a, dict(a)), [])
        self.assertEqual(channelbench.compare(a, dict(a, calls={"x": 2}, notes={"health": "ok"})), ["calls", "notes"])


class KeepAlive(unittest.TestCase):
    def test_only_idle_resets_end_the_connection_quietly(self):
        handler = object.__new__(faketelegram._Handler)
        handler.rfile = Mock()
        handler.rfile.readline.side_effect = ConnectionResetError
        handler.first_request = True
        with self.assertRaises(ConnectionResetError):
            handler.handle_one_request()

        handler.first_request = False
        handler.close_connection = False
        handler.raw_requestline = b"GET /previous HTTP/1.1\r\n"
        handler.handle_one_request()
        self.assertTrue(handler.close_connection)

        handler.rfile.readline.side_effect = None
        handler.rfile.readline.return_value = b"GET /next HTTP/1.1\r\n"
        handler.parse_request = Mock(side_effect=ConnectionResetError)
        with self.assertRaises(ConnectionResetError):
            handler.handle_one_request()


class Telegram(unittest.TestCase):
    def setUp(self):
        self.fake = faketelegram.FakeTelegram().start()
        self.addCleanup(self.fake.stop)

    def test_a_wrong_token_and_an_unknown_method_are_refused(self):
        self.assertEqual(call(self.fake, "getMe", token="1:wrong")[0], 401)
        self.assertEqual(call(self.fake, "sendSomething")[0], 404)
        self.fake.token_valid = False
        self.assertEqual(call(self.fake, "getMe")[1]["description"], "Unauthorized")

    def test_text_is_checked_the_way_telegram_checks_it(self):
        ok = {"chat_id": "1001", "text": "<b>bold</b> a &lt; b", "parse_mode": "HTML"}
        self.assertEqual(call(self.fake, "sendMessage", ok)[0], 200)
        for body, why in (
                ({"chat_id": "1001", "text": "  "}, "message text is empty"),
                ({"chat_id": "1001", "text": "<b>open", "parse_mode": "HTML"}, "can't parse entities"),
                ({"chat_id": "1001", "text": "a <table> b", "parse_mode": "HTML"}, "Unsupported start tag"),
                ({"chat_id": "1001", "text": "x" * 4097}, "message is too long"),
                ({"chat_id": "1001:77", "text": "hello"}, "chat not found"),
                ({"text": "hello"}, "chat_id is empty")):
            status, answer = call(self.fake, "sendMessage", body)
            self.assertEqual(status, 400, body)
            self.assertIn(why, answer["description"])
        # Tags do not count toward the limit; what a person reads does, in UTF-16 units.
        self.assertEqual(call(self.fake, "sendMessage", {"chat_id": "1001", "text": "<b>" + "x" * 4096 + "</b>", "parse_mode": "HTML"})[0], 200)
        self.assertEqual(call(self.fake, "sendMessage", {"chat_id": "1001", "text": "\U0001F600" * 2049})[0], 400)

    def test_what_a_person_sees_follows_edits_deletions_and_reactions(self):
        self.fake.push(text("hello"))
        person = self.fake.chats["1001"][0]["id"]
        self.assertEqual(call(self.fake, "setMessageReaction", {"chat_id": "1001", "message_id": person, "reaction": [{"type": "emoji", "emoji": "\U0001F440"}]})[0], 200)
        self.assertEqual(call(self.fake, "setMessageReaction", {"chat_id": "1001", "message_id": person, "reaction": [{"type": "emoji", "emoji": "✅"}]})[1]["description"], "Bad Request: REACTION_INVALID")
        draft = call(self.fake, "sendMessage", {"chat_id": "1001", "text": "..."})[1]["result"]["message_id"]
        gone = call(self.fake, "sendMessage", {"chat_id": "1001", "text": "to delete"})[1]["result"]["message_id"]
        self.assertEqual(call(self.fake, "editMessageText", {"chat_id": "1001", "message_id": draft, "text": "<i>done</i>", "parse_mode": "HTML"})[0], 200)
        again = call(self.fake, "editMessageText", {"chat_id": "1001", "message_id": draft, "text": "<i>done</i>", "parse_mode": "HTML"})
        self.assertIn("message is not modified", again[1]["description"])
        self.assertEqual(call(self.fake, "deleteMessage", {"chat_id": "1001", "message_id": gone})[0], 200)
        self.assertIn("not found", call(self.fake, "deleteMessage", {"chat_id": "1001", "message_id": gone})[1]["description"])
        self.assertEqual(self.fake.visible(), {"1001": [
            {"from": "person", "kind": "text", "text": "hello", "reactions": ["\U0001F440"]},
            {"from": "bot", "kind": "text", "text": "<i>done</i>", "parse_mode": "HTML"}]})

    def test_a_long_poll_waits_for_an_update_and_the_offset_confirms_it(self):
        started = time.monotonic()
        threading.Timer(0.4, lambda: self.fake.push(text("late"))).start()
        status, answer = call(self.fake, "getUpdates", {"offset": 0, "timeout": 5})
        self.assertEqual(status, 200)
        self.assertTrue(0.3 < time.monotonic() - started < 3)
        update = answer["result"][0]
        self.assertEqual(update["message"]["text"], "late")
        # Asked again without confirming, it comes again; confirmed, it does not.
        self.assertEqual(len(call(self.fake, "getUpdates", {"offset": 0, "timeout": 0})[1]["result"]), 1)
        self.assertEqual(call(self.fake, "getUpdates", {"offset": update["update_id"] + 1, "timeout": 0})[1]["result"], [])
        self.assertEqual(call(self.fake, "getUpdates", {"offset": 0, "timeout": 0})[1]["result"], [])

    def test_a_second_consumer_ends_a_waiting_poll_with_409(self):
        first = {}
        waiter = threading.Thread(target=lambda: first.update(answer=call(self.fake, "getUpdates", {"timeout": 20})))
        self.assertFalse(self.fake.poll_waiting())
        waiter.start()
        time.sleep(0.3)
        self.assertTrue(self.fake.poll_waiting())
        self.assertEqual(call(self.fake, "getUpdates", {"timeout": 0})[0], 200)
        waiter.join(5)
        self.assertEqual(first["answer"][0], 409)

    def test_planned_refusals_run_out(self):
        self.fake.plan("sendMessage", 1, 429, "Too Many Requests: retry after 2", retry_after=2)
        status, answer = call(self.fake, "sendMessage", {"chat_id": "1001", "text": "hello"})
        self.assertEqual((status, answer["parameters"]), (429, {"retry_after": 2}))
        self.assertEqual(call(self.fake, "sendMessage", {"chat_id": "1001", "text": "hello"})[0], 200)
        self.fake.blocked_chats.add("1001")
        self.assertEqual(call(self.fake, "sendMessage", {"chat_id": "1001", "text": "hello"})[0], 403)

    def test_files_and_media(self):
        self.fake.add_file("f1", "photos/a b.png", b"PNGDATA")
        path = call(self.fake, "getFile", {"file_id": "f1"})[1]["result"]["file_path"]
        with urllib.request.urlopen("%s/file/bot%s/%s" % (self.fake.base_url, faketelegram.TOKEN, urllib.parse.quote(path))) as got:
            self.assertEqual(got.read(), b"PNGDATA")
        self.assertEqual(call(self.fake, "sendPhoto", {"chat_id": "1001", "photo": "https://example.com/a.png", "caption": "<b>c</b>", "parse_mode": "HTML"})[0], 200)
        self.assertIn("failed to get HTTP URL content", call(self.fake, "sendDocument", {"chat_id": "1001", "document": "https://example.com/unfetchable.pdf"})[1]["description"])
        self.assertEqual(self.fake.visible()["1001"], [{"from": "bot", "kind": "photo", "text": "", "file": "https://example.com/a.png", "caption": "<b>c</b>"}])

    def test_an_outage_refuses_connections_and_ends_a_waiting_poll_without_an_answer(self):
        outcome = {}

        def poll():
            try:
                outcome["status"] = call(self.fake, "getUpdates", {"timeout": 20})[0]
            except OSError as e:
                outcome["error"] = type(e).__name__
        waiter = threading.Thread(target=poll)
        waiter.start()
        time.sleep(0.3)
        self.fake.stop()
        waiter.join(5)
        self.assertNotIn("status", outcome)
        with self.assertRaises(OSError):
            call(self.fake, "getMe", timeout=2)
        self.fake.start()
        self.assertEqual(call(self.fake, "getMe")[0], 200)

    def test_requests_record_connections(self):
        call(self.fake, "getMe")
        call(self.fake, "getMe")
        records = self.fake.calls()
        self.assertEqual([r["new_connection"] for r in records], [True, True])   # urllib opens one each time
        self.assertNotIn(faketelegram.TOKEN, json.dumps(records))


class Model(unittest.TestCase):
    def test_answers_come_from_the_script_and_requests_are_kept(self):
        def script(request, record):
            if record["last_role"] == "tool":
                return {"content": "after the tool"}
            return {"tool": "calculator", "arguments": {scriptedmodel.string_param(request, "calculator"): "6*7"}}
        model = scriptedmodel.ScriptedModel(script).start()
        self.addCleanup(model.stop)
        url = "http://127.0.0.1:%d/v1/chat/completions" % model.port
        tools = [{"type": "function", "function": {"name": "calculator", "parameters": {
            "type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]}}}]

        def post(body):
            request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=10) as answer:
                return answer.read().decode()
        first = json.loads(post({"messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": [
            {"type": "text", "text": "look"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}}]}], "tools": tools}))
        call_ = first["choices"][0]["message"]["tool_calls"][0]["function"]
        self.assertEqual((call_["name"], json.loads(call_["arguments"])), ("calculator", {"expression": "6*7"}))
        streamed = post({"stream": True, "messages": [{"role": "user", "content": "look"}, {"role": "tool", "content": "42"}]})
        self.assertIn('"content": "after the tool"', streamed)
        self.assertTrue(streamed.rstrip().endswith("data: [DONE]"))
        seen = model.seen()
        self.assertEqual([(r["system"], r["user"], r["images"], r["last_role"]) for r in seen],
                         [("sys", "look", 1, "user"), ("", "look", 0, "tool")])


class Report(unittest.TestCase):
    def test_parity_and_cost_tables(self):
        def row(arm, scenario, calls, reply_ms, problems=()):
            return {"round": 1, "scenario": scenario, "arm": arm, "visible": {"1001": [{"from": "bot", "text": "hi"}]},
                    "model": [{"user": "hello", "images": 0}], "calls": calls, "notes": {}, "sequence": list(calls),
                    "system_prompt": "shared line\n" + ("telegram line" if arm == "builtin" else ""),
                    "turn_context": "[turn-context] channel=%s. Rest." % ("telegram" if arm == "builtin" else "plugin"),
                    "acknowledged_with": ["x -> 200"], "problems": list(problems),
                    "metrics": {"reply_ms": reply_ms, "requests": sum(calls.values()), "polls": 3, "model_calls": 2, "connections": 4}}
        meta = {"name": "t", "kind": "channel", "started": "2026-12-10T00:00:00Z", "rounds": 1, "system": "Linux x86_64",
                "load_average": [1.0, 2.0], "network": {"connect_ms": 0, "request_ms": 0},
                "scenarios": {"text": {"title": "a private text message", "group": "Messages in"},
                              "long": {"title": "a long reply", "group": "Replies out"}},
                "arms": {"builtin": {"binary": "zeroclaw", "sha256": "a" * 64, "version": "zeroclaw 0.9.0", "description": "", "channel": "builtin"},
                         "plugin": {"binary": "zeroclaw", "sha256": "a" * 64, "version": "zeroclaw 0.9.0", "description": "", "channel": "plugin",
                                    "plugin": "telegram 0.5.0", "plugin_sha256": "b" * 64}}}
        rows = [row("builtin", "text", {"sendMessage -> 200": 1}, 100), row("plugin", "text", {"sendMessage -> 200": 1}, 300),
                row("builtin", "long", {"sendMessage -> 200": 3}, 120), row("plugin", "long", {"sendMessage -> 200": 4}, 400)]
        text_ = channelbench.render(meta, rows)
        self.assertIn("| `text`: a private text message | same | same | same |", text_)
        self.assertIn("| `long`: a long reply | same | same | **differs** |", text_)
        self.assertIn("`plugin`: 1 of 2 scenarios identical to `builtin` in all three views.", text_)
        self.assertIn("| Reply (median) | 110 ms | 350 ms |", text_)
        self.assertIn("| Requests besides getUpdates (total) | 4 | 5 |", text_)
        self.assertIn("-telegram line", text_)
        self.assertIn("-[turn-context] channel=telegram.", text_)
        self.assertIn('+ "sendMessage -> 200": 4', text_)
        self.assertIn("plugin telegram 0.5.0 (`bbbbbbbbbbbb`)", text_)


class Scenarios(unittest.TestCase):
    def test_every_scenario_is_complete(self):
        self.assertGreater(len(SCENARIOS), 30)
        known = {"mention_only", "stream", "draft_interval_ms", "approval_timeout", "download_media", "media_pipeline",
                 "supervised", "peers"}
        for name, s in SCENARIOS.items():
            self.assertTrue(callable(s["run"]) and s["title"] and s["group"], name)
            self.assertFalse(set(s["options"]) - known, name)

    def test_the_picture_fixture_is_a_real_png(self):
        import struct
        import zlib
        from zcab.channelscenarios import PNG
        self.assertEqual(PNG[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", PNG[16:24])
        length = struct.unpack(">I", PNG[33:37])[0]
        self.assertEqual(PNG[37:41], b"IDAT")
        self.assertEqual(len(zlib.decompress(PNG[41:41 + length])), height * (1 + 3 * width))

    def test_updates_look_like_telegrams(self):
        update = text("hi")
        self.assertEqual(update["message"]["chat"], private(TESS))
        self.assertEqual(update["message"]["from"]["username"], "tess_tester")


if __name__ == "__main__":
    unittest.main()
