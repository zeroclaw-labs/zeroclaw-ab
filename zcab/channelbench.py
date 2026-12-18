"""Channel benchmark: a channel built into ZeroClaw against a plugin that replaces it.

Every arm is a binary plus one way of connecting it to Telegram: the built-in channel
(`[channels.telegram.<alias>]`) or a channel plugin. Each scenario starts a daemon on a
private config directory, plays the same scripted conversation at it through a stand-in
Bot API (`faketelegram.py`), and answers its model calls from a script
(`scriptedmodel.py`). Nothing leaves loopback and no real model or Telegram account is
involved.

Two questions are answered per scenario:

- parity: does a person in the chat see the same thing, is the model shown the same
  thing, and does the channel make the same Bot API calls, as with the first arm;
- cost: how long until the first sign of life and until the reply, how many requests,
  connections and model calls it took, and what the daemon used meanwhile.

There is no sandbox here. Each binary runs directly, with a config directory and HOME in
a private temporary directory that is removed afterwards. Use it on builds you trust.
"""
import base64
import difflib
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import socket
import statistics
import subprocess
import tempfile
import threading
import time
import tomllib
import urllib.request
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import faketelegram, scriptedmodel
from .channelscenarios import SCENARIOS
from .tracelog import arm_order

DEFAULTS = {
    "run": {"name": None, "rounds": 1, "schema_version": 4, "scenarios": None, "keep_traces": False},
    "network": {"connect_ms": 0, "request_ms": 0},
}
ARM_KEYS = {"binary", "description", "channel", "plugin_manifest", "plugin_wasm", "plugin_config",
            "channel_config", "extra_toml"}
ALIAS = "bench"
DEFAULT_PEERS = ["tess_tester", "1001"]
START_SECS = 90
STOP_SECS = 20
PRECHECK_PREFIX = "Decide whether the assistant should send any visible reply"
# After a turn the host asks the model to summarise it for memory. That call is the host's own
# housekeeping: it is answered so the host does not retry it, counted, and left out of the comparison.
CONSOLIDATION_PREFIX = "You are a memory consolidation engine"


def is_housekeeping(record):
    return record["user"].startswith(PRECHECK_PREFIX) or record["system"].startswith(CONSOLIDATION_PREFIX)


class ChannelBenchError(Exception):
    pass


# --- spec --------------------------------------------------------------------------------

def load_spec(path):
    path = Path(path)
    try:
        doc = tomllib.loads(path.read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ChannelBenchError("%s: %s" % (path, e))
    return validate(doc, path.parent)


def validate(doc, base):
    spec = {}
    for section, defaults in DEFAULTS.items():
        given = doc.get(section, {})
        if not isinstance(given, dict):
            raise ChannelBenchError("[%s] must be a table" % section)
        unknown = set(given) - set(defaults)
        if unknown:
            raise ChannelBenchError("[%s]: unknown key(s) %s" % (section, ", ".join(sorted(unknown))))
        spec[section] = {**defaults, **given}
    unknown = set(doc) - set(DEFAULTS) - {"arms"}
    if unknown:
        raise ChannelBenchError("unknown table(s) %s" % ", ".join(sorted(unknown)))

    run = spec["run"]
    if not isinstance(run["name"], str) or not run["name"] or not all(c.isalnum() or c in "_-" for c in run["name"]):
        raise ChannelBenchError("[run] name must be letters, digits, _ and -")
    if type(run["rounds"]) is not int or run["rounds"] <= 0:
        raise ChannelBenchError("[run] rounds must be a positive integer")
    if run["schema_version"] not in (3, 4):
        raise ChannelBenchError("[run] schema_version must be 3 or 4")
    if type(run["keep_traces"]) is not bool:
        raise ChannelBenchError("[run] keep_traces must be true or false")
    if run["scenarios"] is None:
        run["scenarios"] = list(SCENARIOS)
    if not isinstance(run["scenarios"], list) or not run["scenarios"]:
        raise ChannelBenchError("[run] scenarios must be a list of scenario names")
    unknown = [s for s in run["scenarios"] if s not in SCENARIOS]
    if unknown:
        raise ChannelBenchError("[run] scenarios: unknown %s; `zcab channel --list` prints them" % ", ".join(unknown))
    for key in ("connect_ms", "request_ms"):
        value = spec["network"][key]
        if type(value) is not int or value < 0:
            raise ChannelBenchError("[network] %s must be 0 or a positive integer" % key)

    arms = doc.get("arms")
    if not isinstance(arms, dict) or not arms:
        raise ChannelBenchError("at least one [arms.<name>] table is needed; the first is the baseline")
    spec["arms"] = {}
    for name, table in arms.items():
        # Each arm gets a directory directly under the scenario folder.
        if not isinstance(name, str) or name in ("", ".", "..") or any(c in name for c in ("/", "\\", "\0")):
            raise ChannelBenchError("arm names must be single directory names")
        if not isinstance(table, dict) or "binary" not in table:
            raise ChannelBenchError("[arms.%s] needs a binary" % name)
        unknown = set(table) - ARM_KEYS
        if unknown:
            raise ChannelBenchError("[arms.%s]: unknown key(s) %s" % (name, ", ".join(sorted(unknown))))
        kind = table.get("channel", "builtin")
        if kind not in ("builtin", "plugin"):
            raise ChannelBenchError('[arms.%s] channel must be "builtin" or "plugin"' % name)
        arm = {"binary": str(_resolve(base, table["binary"])), "description": table.get("description", ""),
               "channel": kind, "plugin_config": table.get("plugin_config", {}),
               "channel_config": table.get("channel_config", {}), "extra_toml": table.get("extra_toml", "")}
        for key in ("plugin_config", "channel_config"):
            if not isinstance(arm[key], dict):
                raise ChannelBenchError("[arms.%s] %s must be a table" % (name, key))
        if not isinstance(arm["extra_toml"], str):
            raise ChannelBenchError("[arms.%s] extra_toml must be a string" % name)
        if kind == "plugin":
            for key in ("plugin_manifest", "plugin_wasm"):
                if not isinstance(table.get(key), str):
                    raise ChannelBenchError("[arms.%s] is a plugin arm and needs %s" % (name, key))
                arm[key] = str(_resolve(base, table[key]))
            if arm["channel_config"]:
                raise ChannelBenchError("[arms.%s] channel_config is for built-in arms; use plugin_config" % name)
        elif table.get("plugin_manifest") or table.get("plugin_wasm") or arm["plugin_config"]:
            raise ChannelBenchError("[arms.%s] plugin keys need channel = \"plugin\"" % name)
        spec["arms"][name] = arm
    return spec


def _resolve(base, path):
    return (Path(base) / os.path.expanduser(path)).resolve()


# --- pieces that need no binary ----------------------------------------------------------

def instance_key(plugin, alias):
    """The config key ZeroClaw gives one channel instance of a plugin."""
    raw = json.dumps([plugin, "channel", alias], separators=(",", ":")).encode()
    return "zpi1_" + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _plugin_manifest(manifest_bytes):
    manifest = tomllib.loads(manifest_bytes.decode())
    name, version, component = (manifest.get(key) for key in ("name", "version", "wasm_path"))
    # Validate both the local archive filename and the paths stored inside it.
    for value in (name, version):
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*", value):
            raise ChannelBenchError("invalid plugin name or version")
    if (not isinstance(component, str) or component.casefold() == "manifest.toml"
            or any(c in component for c in ("\\", ":", "\0"))
            or any(part in ("", ".", "..") for part in component.split("/"))):
        raise ChannelBenchError("wasm_path must name a file within the plugin directory")
    return manifest


def pack_plugin(manifest_path, wasm_path, mirror, base_url):
    """Zip a built plugin the way the plugin registry does, with a one-entry index beside it."""
    manifest_bytes = Path(manifest_path).read_bytes()
    manifest = _plugin_manifest(manifest_bytes)
    name, version, component = manifest["name"], manifest["version"], manifest["wasm_path"]
    (mirror / "archives").mkdir(parents=True, exist_ok=True)
    archive = mirror / "archives" / ("%s-%s.zip" % (name, version))
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for relative, data in (("manifest.toml", manifest_bytes), (component, Path(wasm_path).read_bytes())):
            info = zipfile.ZipInfo("%s/%s" % (name, relative), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    entry = {k: manifest[k] for k in ("name", "version", "description", "author", "capabilities", "provides",
                                      "sender_match") if k in manifest}
    entry["url"] = "%s/archives/%s" % (base_url.rstrip("/"), archive.name)
    entry["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    (mirror / "registry.json").write_text(json.dumps({"plugins": [entry]}, indent=2) + "\n")
    return name, version


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(v) for v in value) + "]"
    raise ChannelBenchError("cannot write %r into a config" % (value,))


def render_config(schema_version, model_port, channel_ref, options, builtin=None, extra_toml=""):
    """The whole config for one run. `builtin` is the `[channels.telegram.<alias>]` table, or None."""
    risk = {"level": "full"}
    if options.get("supervised"):
        risk = {"level": "supervised", "always_ask": options["supervised"]}
    lines = [
        "schema_version = %d" % schema_version, "",
        "[providers.models.openai.bench]", 'model = "%s"' % scriptedmodel.MODEL,
        'uri = "http://127.0.0.1:%d/v1"' % model_port, 'api_key = "not-a-secret"', "vision = true", "",
        "[agents.bench]", "enabled = true", 'model_provider = "openai.bench"', 'risk_profile = "bench"',
        'runtime_profile = "bench"', "channels = [%s]" % json.dumps(channel_ref), "",
        "[risk_profiles.bench]"] + ["%s = %s" % (k, toml_value(v)) for k, v in risk.items()] + [
        "", "[runtime_profiles.bench]", "",
        "[observability]", 'log_persistence = "full"', "",
        "[peer_groups.bench]", "channel = %s" % json.dumps(channel_ref),
        "external_peers = %s" % toml_value(options.get("peers", DEFAULT_PEERS)), ""]
    if options.get("media_pipeline"):
        lines += ["[media_pipeline]", "enabled = true", ""]
    if builtin is not None:
        lines += ["[channels.telegram.%s]" % ALIAS] + ["%s = %s" % (k, toml_value(v)) for k, v in builtin.items()] + [""]
    return "\n".join(lines) + (extra_toml.strip() + "\n" if extra_toml.strip() else "")


def channel_settings(kind, options, tg_url):
    """Scenario options as the keys each kind of channel reads them from."""
    out = {"bot_token": faketelegram.TOKEN, "api_base_url": tg_url}
    for option, key in (("mention_only", "mention_only"), ("stream", "stream_mode"),
                        ("draft_interval_ms", "draft_update_interval_ms"),
                        ("approval_timeout", "approval_timeout_secs")):
        if option in options:
            out[key] = options[option]
    if kind == "builtin":
        out["enabled"] = True
        return out
    if options.get("download_media"):
        out["download_media"] = True
    # Two things the built-in channel gets from the host and a plugin has to be told: who the
    # agent's peers are (it can only turn away a sender it knows is not one), and, where it
    # must recognise its own name, what that name is.
    out["allowed_users"] = options.get("peers", DEFAULT_PEERS)
    if options.get("mention_only"):
        out["bot_username"] = faketelegram.BOT["username"]
    return out


STAMP = re.compile(r"\[\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?: ?(?:[+-]\d{2}:?\d{2}|Z|UTC))?\]\s*")
APPROVAL_ID = re.compile(r"\b(approval:)[0-9a-fA-F-]{6,}(:)")
CONTEXT_CLOCK = re.compile(r"\btime=\S+ date=\S+ weekday=\S+ tz=\S+")
TURN_CONTEXT = re.compile(r"^\[turn-context\][^\n]*\n*", re.M)
# The host files a remembered message under the channel's name, which it calls `plugin` for any plugin.
# A picture the host inlines for the model. What matters is that it is there and what type it is.
INLINE_IMAGE = re.compile(r"\[IMAGE:data:([a-z]+/[a-z0-9.+-]+);base64,[A-Za-z0-9+/=]+\]?")
MEMORY_KEY = re.compile(r"\b(?:telegram|plugin)(?=_\S*telegram_-?\d+_\d+)")
TMP_PATH = re.compile(r"/(?:private/)?(?:tmp|var/folders)/[^\s\]\)\"']*zcab-ch-[^/\s]*/[^\s\]\)\"']*")
# The host names the machine in the system prompt it builds.
HOST_LINE = re.compile(r"^(Host: )[^|\n]+?( \|)", re.M)


def normalize_text(text):
    """Drop what differs from run to run for no reason of the channel's: time stamps, ids, temp paths."""
    text = STAMP.sub("[time] ", text or "")
    text = CONTEXT_CLOCK.sub("time=<now>", text)
    text = APPROVAL_ID.sub(r"\1ID\2", text)
    text = MEMORY_KEY.sub("<channel>", text)
    text = INLINE_IMAGE.sub(lambda m: "[IMAGE:%s inline]" % m.group(1), text)
    text = TMP_PATH.sub(lambda m: "<run>/" + m.group(0).rsplit("/", 1)[-1], text)
    return text.strip()


def normalize_prompt(text):
    """The system prompt as it is recorded: without the machine's name and the run's temporary paths."""
    text = TMP_PATH.sub(lambda m: "<run>/" + m.group(0).rsplit("/", 1)[-1], text or "")
    return HOST_LINE.sub(r"\1<host>\2", text)


def split_context(text):
    """(the `[turn-context]` line the host puts in front of a message, the message itself)."""
    found = TURN_CONTEXT.search(text or "")
    if not found:
        return "", text or ""
    return found.group(0).strip(), (text[:found.start()] + text[found.end():])


def said(user_text):
    """What the person wrote, without the host's context line and time stamp."""
    body = split_context(user_text)[1]
    parts = STAMP.split(body)
    return parts[-1].strip() if parts else body.strip()


def normalize_visible(visible):
    out = {}
    for chat, rows in visible.items():
        new = []
        for row in rows:
            row = dict(row, text=normalize_text(row.get("text", "")))
            if row.get("buttons"):
                row["buttons"] = [[[label, APPROVAL_ID.sub(r"\1ID\2", data)] for label, data in line]
                                  for line in row["buttons"]]
            if row.get("caption"):
                row["caption"] = normalize_text(row["caption"])
            new.append(row)
        out[chat] = new
    return out


def call_signature(record):
    """One Bot API call as a short line: the method and the parameters that decide what happens."""
    body = record.get("body") or {}
    method = record["method"]
    parts = []
    for key in ("chat_id", "message_thread_id", "parse_mode", "action", "file_id"):
        if body.get(key) not in (None, ""):
            parts.append("%s=%s" % (key, body[key]))
    acknowledges = False
    if "reaction" in body:
        reaction = body["reaction"] if isinstance(body["reaction"], list) else []
        acknowledges = bool(reaction)
        # Which emoji acknowledges a message is a free choice, and the built-in channel picks at random.
        parts.append("reaction=%s" % ("acknowledge" if reaction else "none"))
    if "reply_markup" in body:
        parts.append("buttons")
    if "text" in body and method != "answerCallbackQuery":
        parts.append("text[%d]" % len(body["text"]))
    if method == "answerCallbackQuery":
        parts.append("text=%s" % normalize_text(body.get("text") or ""))
    for kind in faketelegram.SEND_MEDIA.values():
        if kind in body:
            parts.append("%s=%s" % (kind, body[kind] if isinstance(body[kind], str) else "upload"))
    if record.get("encoding") and record["encoding"] != "application/json":
        parts.append("as=%s" % record["encoding"])
    status = "sent" if acknowledges else record.get("status")
    return "%s %s -> %s" % (method, " ".join(parts), status)


def summarize_calls(calls):
    """Calls as counts per signature. Typing repeats with the length of a turn, so it counts once."""
    counts = {}
    for record in calls:
        sig = call_signature(record)
        counts[sig] = counts.get(sig, 0) + 1
    for sig in counts:
        if sig.startswith("sendChatAction "):
            counts[sig] = 1
    return dict(sorted(counts.items()))


def model_view(requests):
    """What the model was shown, one entry per call that was not the reply-intent precheck."""
    out = []
    for r in requests:
        if is_housekeeping(r):
            continue
        entry = {"user": normalize_text(split_context(r["user"])[1]), "images": r["images"]}
        if r["last_role"] == "tool":
            entry["tool_result"] = normalize_text(r["last"])
        out.append(entry)
    return out


def compare(base, other):
    """Which of the three views differ between two runs of a scenario."""
    return [key for key in ("visible", "model", "calls", "notes") if base.get(key) != other.get(key)]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --- running a binary --------------------------------------------------------------------

def _env(home):
    env = {"HOME": str(home), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "TERM": "dumb"}
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
        env[name] = str(Path(home) / ("." + name.split("_")[1].lower()))
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    return env


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def version_of(binary):
    try:
        out = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ChannelBenchError("%s --version: %s" % (binary, e))
    if out.returncode != 0:
        raise ChannelBenchError("%s --version exited %d" % (binary, out.returncode))
    return out.stdout.strip()


def process_usage(pid):
    """(CPU milliseconds used so far, resident memory in MB) of a process, or (None, None)."""
    try:
        if platform.system() == "Linux":
            fields = Path("/proc/%d/stat" % pid).read_text().rsplit(")", 1)[1].split()
            ticks = int(fields[11]) + int(fields[12])
            rss_pages = int(fields[21])
            return round(ticks * 1000 / os.sysconf("SC_CLK_TCK")), round(rss_pages * os.sysconf("SC_PAGE_SIZE") / 1e6, 1)
        out = subprocess.run(["ps", "-o", "time=,rss=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
        clock, rss = out.stdout.split()
        parts = [float(p) for p in clock.replace("-", ":").split(":")]
        secs = 0.0
        for p in parts:
            secs = secs * 60 + p
        return round(secs * 1000), round(int(rss) / 1e3, 1)
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None, None


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Mirror:
    """A loopback plugin registry holding one packed plugin."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Quiet, directory=str(self.directory)))
        self._server.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def stop(self):
        self._server.shutdown()
        self._server.server_close()


class Stage:
    """One scenario run on one arm: the stand-ins, the daemon, and what a scenario may do."""

    def __init__(self, spec, arm_name, scenario, work, run_dir):
        self.spec, self.arm_name, self.arm = spec, arm_name, spec["arms"][arm_name]
        self.scenario = scenario
        self.options = dict(scenario["options"])
        self.work, self.run_dir = Path(work), Path(run_dir)
        self.tg = faketelegram.FakeTelegram(spec["network"]["connect_ms"], spec["network"]["request_ms"])
        self.reply = None          # a scenario sets this: text, or a function of (request, record)
        self.model = scriptedmodel.ScriptedModel(self._script)
        self.model.started = self.tg.started
        self.problems, self.notes, self.metrics, self.marks = [], {}, {}, []
        self.daemon = None
        self.port = None
        self.stop_ms = None
        self.cfg = self.work / "cfg"
        self.channel_ref = ("plugin.%s" if self.arm["channel"] == "plugin" else "telegram.%s") % ALIAS

    # --- the model ---------------------------------------------------------------------------

    def _script(self, request, record):
        if record["user"].startswith(PRECHECK_PREFIX):
            return {"content": "REPLY"}
        if record["system"].startswith(CONSOLIDATION_PREFIX):
            return {"content": json.dumps({"history_entry": "A scripted benchmark turn.", "memory_update": None})}
        if callable(self.reply):
            return self.reply(request, record)
        if record["last_role"] == "tool":
            return {"content": "The tool answered: " + record["last"][:400]}
        if isinstance(self.reply, str):
            return {"content": self.reply}
        return {"content": "Echo: " + said(record["user"])[:800]}

    # --- set-up ------------------------------------------------------------------------------

    def _zc(self, *args, timeout=120):
        out = subprocess.run([self.arm["binary"], "--config-dir", str(self.cfg)] + list(args),
                             env=_env(self.work / "home"), stdin=subprocess.DEVNULL, capture_output=True,
                             text=True, timeout=timeout)
        if out.returncode != 0:
            raise ChannelBenchError("zeroclaw %s exited %d: %s" % (
                " ".join(args[:3]), out.returncode, (out.stderr or out.stdout).strip()[-400:]))
        return out.stdout

    def prepare(self):
        shutil.rmtree(self.work, ignore_errors=True)
        (self.work / "home").mkdir(parents=True)
        self.cfg.mkdir()
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.tg.start()
        self.model.start()
        settings = channel_settings(self.arm["channel"], self.options, self.tg.base_url)
        schema = self.spec["run"]["schema_version"]
        if self.arm["channel"] == "builtin":
            settings.update(self.arm["channel_config"])
            text = render_config(schema, self.model.port, self.channel_ref, self.options, builtin=settings,
                                 extra_toml=self.arm["extra_toml"])
            (self.cfg / "config.toml").write_text(text)
        else:
            settings.update(self.arm["plugin_config"])
            text = render_config(schema, self.model.port, self.channel_ref, self.options,
                                 extra_toml=self.arm["extra_toml"])
            (self.cfg / "config.toml").write_text(text)
            mirror_dir = self.work / "mirror"
            mirror = Mirror(mirror_dir)
            try:
                name, _ = pack_plugin(self.arm["plugin_manifest"], self.arm["plugin_wasm"], mirror_dir, mirror.url)
                self._zc("plugin", "install", name, "--registry", mirror.url + "/registry.json",
                         "--channel-alias", ALIAS, "--egress", "declared")
            finally:
                mirror.stop()
            key = instance_key(name, ALIAS)
            entry = "plugins.entries.%s" % key
            for k, v in settings.items():
                self._zc("config", "set", "--no-interactive", "%s.config.%s" % (entry, k),
                         v if isinstance(v, str) else json.dumps(v))
            self._zc("config", "set", "--no-interactive", entry + ".egress_hosts", '["api.telegram.org","127.0.0.1"]')
            self._zc("config", "set", "--no-interactive", entry + ".egress_allow_private", '["127.0.0.1"]')
            self._zc("config", "set", "--no-interactive", "plugins.enabled", "true")
        shutil.copyfile(self.cfg / "config.toml", self.run_dir / "config.generated.toml")

    def start_daemon(self, wait_for_poll=True):
        self.port = _free_port()
        self.spawned_ms = self.tg.now_ms()
        log = open(self.run_dir / "daemon.log", "ab")
        self.daemon = subprocess.Popen(
            [self.arm["binary"], "--config-dir", str(self.cfg), "--log-level", "info",
             "daemon", "--host", "127.0.0.1", "--port", str(self.port)],
            env=_env(self.work / "home"), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        log.close()
        deadline = time.time() + START_SECS
        while True:
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/health" % self.port, timeout=1).read()
                break
            except OSError:
                if self.daemon.poll() is not None or time.time() > deadline:
                    tail = (self.run_dir / "daemon.log").read_text(errors="replace")[-600:]
                    raise ChannelBenchError("the daemon did not come up (exit %s): %s" % (self.daemon.poll(), tail))
                time.sleep(0.1)
        if wait_for_poll:
            if not self.wait(lambda: any(r["method"] == "getUpdates" for r in self.tg.calls(polls=True)),
                             START_SECS, "the channel's first getUpdates"):
                raise ChannelBenchError("the channel never asked for updates; see %s" % (self.run_dir / "daemon.log"))
            first = next(r["t"] for r in self.tg.calls(polls=True) if r["method"] == "getUpdates")
            self.metrics["startup_ms"] = first - self.spawned_ms
            # Start-up work (commands, identity) is not part of any turn. It can begin a moment
            # after the first poll, so give it that moment before waiting for quiet.
            time.sleep(0.5)
            self.settle(quiet_ms=1000, timeout=15)
            # A channel that long-polls is only listening once a poll is waiting. Give it the
            # chance to get there, so a scenario measures a running channel and not its start.
            # One that polls in short requests never has one waiting, and is not held up long.
            self.wait(self.tg.poll_waiting, 3)

    def stop_daemon(self):
        if self.daemon and self.daemon.poll() is None:
            asked = time.monotonic()
            self.daemon.send_signal(signal.SIGTERM)
            try:
                self.daemon.wait(timeout=STOP_SECS)
                self.stop_ms = round((time.monotonic() - asked) * 1000)
            except subprocess.TimeoutExpired:
                self.daemon.kill()
                self.daemon.wait()
                self.problems.append("the daemon ignored SIGTERM for %d s and was killed" % STOP_SECS)

    def close(self):
        self.stop_daemon()
        self.tg.stop()
        self.model.stop()

    # --- what a scenario does ----------------------------------------------------------------

    def wait(self, test, timeout=30, what=None):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if test():
                return True
            if self.daemon is not None and self.daemon.poll() is not None:
                self.problems.append("the daemon exited (%s) while waiting for %s" % (self.daemon.poll(), what))
                return False
            time.sleep(0.02)
        if what:
            self.problems.append("timed out after %d s waiting for %s" % (timeout, what))
        return False

    def settle(self, quiet_ms=1500, timeout=30):
        """Wait until the channel has made no call but getUpdates for `quiet_ms`."""
        def quiet():
            calls = self.tg.calls()
            return not calls or self.tg.now_ms() - (calls[-1]["t"] + (calls[-1].get("ms") or 0)) >= quiet_ms
        return self.wait(quiet, timeout, "the channel to go quiet")

    def pause(self, seconds):
        time.sleep(seconds)

    def push(self, update):
        mark = self.tg.push(update)
        self.marks.append(mark)
        return mark

    def bot_messages(self, chat_id):
        return [m for m in self.tg.chats.get(str(chat_id), []) if m["from"] == "bot" and not m.get("deleted")]

    def turn(self, update, chat_id, replies=1, timeout=45):
        """Send one update and wait for that many new bot messages in the chat, then for quiet."""
        before = len(self.bot_messages(chat_id))
        mark = self.push(update)
        self.wait(lambda: len(self.bot_messages(chat_id)) >= before + replies, timeout,
                  "%d bot message(s) in chat %s" % (replies, chat_id))
        self.settle()
        return mark

    def health(self):
        """The channel's status as the daemon's /health reports it."""
        try:
            doc = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/health" % self.port, timeout=5).read())
        except (OSError, ValueError):
            return "unreachable"
        found = []

        def walk(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    if isinstance(key, str) and key.endswith(self.channel_ref) and isinstance(value, dict):
                        found.append(value.get("status"))
                    walk(value)
        walk(doc)
        return found[0] if found else "absent"

    def wait_healthy(self, timeout=120):
        """Milliseconds until /health reports the channel `ok`, or None if it never does."""
        started = time.monotonic()
        while time.monotonic() - started < timeout:
            if self.health() == "ok":
                return round((time.monotonic() - started) * 1000)
            time.sleep(1)
        return None

    def trace_lines(self):
        """The daemon's WARN and ERROR records so far, as (severity, message)."""
        path = self.cfg / "data" / "state" / "runtime-trace.jsonl"
        out = []
        try:
            for line in open(path, errors="replace"):
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("severity_text") in ("WARN", "ERROR"):
                    out.append((row["severity_text"], row.get("message") or ""))
        except OSError:
            pass
        return out

    # --- the result --------------------------------------------------------------------------

    def observe(self):
        first = self.marks[0] if self.marks else self.tg.now_ms()
        calls = self.tg.calls(since_ms=first)
        everything = self.tg.calls(since_ms=first, polls=True)
        requests = self.model.seen()
        metrics = dict(self.metrics)
        if self.marks and calls:
            # A scenario that measured one of these itself keeps its own figure.
            metrics.setdefault("seen_ms", calls[0]["t"] - first)
            sends = [r for r in calls if r["status"] == 200 and (
                r["method"] in ("sendMessage", "editMessageText") or r["method"] in faketelegram.SEND_MEDIA)]
            if sends:
                metrics.setdefault("reply_ms", sends[0]["t"] - first)
            metrics.setdefault("done_ms", calls[-1]["t"] + (calls[-1].get("ms") or 0) - first)
        metrics["requests"] = len(calls)
        metrics["polls"] = len(everything) - len(calls)
        metrics["connections"] = sum(1 for r in everything if r["new_connection"])
        metrics["bytes"] = sum(r.get("bytes_in", 0) + r.get("bytes_out", 0) for r in everything)
        metrics["model_calls"] = len(requests)
        return {
            "visible": normalize_visible(self.tg.visible()),
            "model": model_view(requests),
            "calls": summarize_calls(calls),
            "notes": self.notes,
            "sequence": [call_signature(r) for r in calls],
            "system_prompt": normalize_prompt(next((r["system"] for r in requests if not is_housekeeping(r)), "")),
            "turn_context": next((normalize_text(split_context(r["user"])[0]) for r in requests
                                  if not is_housekeeping(r)), ""),
            "acknowledged_with": sorted({"%s -> %s" % ("".join(x.get("emoji", "?") for x in r["body"]["reaction"]), r.get("status"))
                                         for r in calls if r["method"] == "setMessageReaction"
                                         and isinstance(r["body"].get("reaction"), list) and r["body"]["reaction"]}),
            "metrics": metrics,
            "problems": self.problems,
        }

    def save(self):
        with open(self.run_dir / "telegram.jsonl", "w") as f:
            for record in self.tg.calls(polls=True):
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        with open(self.run_dir / "model.jsonl", "w") as f:
            for record in self.model.seen():
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        trace = self.cfg / "data" / "state" / "runtime-trace.jsonl"
        if trace.exists():
            if self.spec["run"]["keep_traces"]:
                shutil.copyfile(trace, self.run_dir / "trace.jsonl")
            with open(self.run_dir / "warnings.jsonl", "w") as f:
                for line in open(trace, errors="replace"):
                    if '"WARN"' in line or '"ERROR"' in line:
                        f.write(line)


def run_one(spec, arm_name, scenario_name, work, run_dir):
    scenario = SCENARIOS[scenario_name]
    stage = Stage(spec, arm_name, scenario, work, run_dir)
    try:
        stage.prepare()
        if scenario.get("before_start"):
            scenario["before_start"](stage)
        stage.start_daemon(wait_for_poll=scenario.get("wait_for_poll", True))
        before = process_usage(stage.daemon.pid)
        scenario["run"](stage)
        after = process_usage(stage.daemon.pid) if stage.daemon.poll() is None else (None, None)
        if before[0] is not None and after[0] is not None:
            stage.metrics["cpu_ms"] = after[0] - before[0]
            stage.metrics["rss_mb"] = after[1]
        result = stage.observe()
    except ChannelBenchError as e:
        result = {"visible": {}, "model": [], "calls": {}, "notes": {}, "sequence": [], "system_prompt": "",
                  "turn_context": "", "acknowledged_with": [], "metrics": {}, "problems": stage.problems + ["run failed: %s" % e]}
    finally:
        stage.close()
        try:
            stage.save()
        except OSError:
            pass
        shutil.rmtree(work, ignore_errors=True)
    if stage.stop_ms is not None:
        result["metrics"]["stop_ms"] = stage.stop_ms
    for problem in stage.problems:
        if problem not in result["problems"]:
            result["problems"].append(problem)
    (Path(run_dir) / "observed.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    return result


# --- a session ---------------------------------------------------------------------------

def run(spec, out_dir, rounds=None, scenarios=None, progress=print):
    if rounds is None:
        rounds = spec["run"]["rounds"]
    if type(rounds) is not int or rounds <= 0:
        raise ChannelBenchError("--rounds must be a positive integer")
    names = scenarios or spec["run"]["scenarios"]
    unknown = [s for s in names if s not in SCENARIOS]
    if unknown:
        raise ChannelBenchError("unknown scenario(s) %s" % ", ".join(unknown))
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    session = Path(out_dir).resolve() / ("%s-%s" % (spec["run"]["name"], stamp))
    arms = {}
    for name, arm in spec["arms"].items():
        if not os.access(arm["binary"], os.X_OK):
            raise ChannelBenchError("arm %s: %s is not an executable file" % (name, arm["binary"]))
        arms[name] = {"binary": os.path.basename(arm["binary"]), "sha256": sha256(arm["binary"]),
                      "version": version_of(arm["binary"]), "description": arm["description"],
                      "channel": arm["channel"]}
        if arm["channel"] == "plugin":
            for key in ("plugin_manifest", "plugin_wasm"):
                if not os.path.isfile(arm[key]):
                    raise ChannelBenchError("arm %s: %s is not a file" % (name, arm[key]))
            manifest = _plugin_manifest(Path(arm["plugin_manifest"]).read_bytes())
            arms[name]["plugin"] = "%s %s" % (manifest["name"], manifest["version"])
            arms[name]["plugin_sha256"] = sha256(arm["plugin_wasm"])
    session.mkdir(mode=0o700, parents=True)
    meta = {"name": spec["run"]["name"], "kind": "channel",
            "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rounds": rounds,
            "system": "%s %s" % (platform.system(), platform.machine()),
            "load_average": [_load_average()], "network": spec["network"],
            "scenarios": {n: {"title": SCENARIOS[n]["title"], "group": SCENARIOS[n]["group"]} for n in names},
            "arms": arms}
    rows = []
    arm_names = list(spec["arms"])
    # A daemon binds a Unix socket under its config directory, and a socket path has to fit
    # in about 100 bytes, so the working directory gets a short path of its own.
    scratch = Path(tempfile.mkdtemp(prefix="zcab-ch-", dir="/tmp" if os.path.isdir("/tmp") else None))
    try:
        for rnd in range(1, rounds + 1):
            for index, scenario in enumerate(names):
                for arm in arm_order(arm_names, rnd, index):
                    run_dir = session / "runs" / str(rnd) / scenario / arm
                    started = time.time()
                    data = run_one(spec, arm, scenario, scratch / "w", run_dir)
                    rows.append({"round": rnd, "scenario": scenario, "arm": arm, **data})
                    progress("round %d %s %s: %.0f s%s" % (
                        rnd, scenario, arm, time.time() - started,
                        "; " + "; ".join(data["problems"]) if data["problems"] else ""))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        meta["load_average"].append(_load_average())
        (session / "session.json").write_text(json.dumps(meta, indent=1) + "\n")
        (session / "results.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    return session, write_report(session)


def _load_average():
    try:
        return round(os.getloadavg()[0], 1)
    except (OSError, AttributeError):
        return None


# --- report ------------------------------------------------------------------------------

VIEWS = (("visible", "What a person sees"), ("model", "What the model is shown"), ("calls", "Bot API calls"),
         ("notes", "Checks"))
METRICS = (
    ("seen_ms", "First sign of life", "ms"), ("reply_ms", "Reply", "ms"), ("done_ms", "Turn finished", "ms"),
    ("requests", "Requests besides getUpdates", ""), ("polls", "getUpdates requests", ""),
    ("connections", "Connections opened", ""), ("model_calls", "Model calls", ""),
    ("cpu_ms", "Daemon CPU", "ms"), ("rss_mb", "Daemon memory", "MB"), ("startup_ms", "Start to first getUpdates", "ms"),
    ("stop_ms", "SIGTERM to exit", "ms"),
)
# What single scenarios measure for themselves.
SCENARIO_METRICS = (
    ("turn_reply_median_ms", "latency", "Reply, median of twelve turns", "ms"),
    ("turn_reply_worst_ms", "latency", "Reply, slowest of twelve turns", "ms"),
    ("both_answered_ms", "slow_model", "Both people answered", "ms"),
    ("recovery_ms", "outage", "API back to first getUpdates", "ms"),
    ("health_ok_ms", "outage", "API back to /health ok", "ms"),
    ("after_failures_reply_ms", "conflict", "Reply to a message sent after the conflict ended", "ms"),
    ("after_failures_reply_ms", "server_errors", "Reply to a message sent after the errors ended", "ms"),
    ("failed_polls", "conflict", "getUpdates answered 409", ""),
    ("refused_requests", "revoked", "Requests Telegram refused in 60 s", ""),
    ("idle_polls_per_minute", "idle", "getUpdates per idle minute", ""),
    ("idle_requests_per_minute", "idle", "All requests per idle minute", ""),
    ("idle_cpu_ms_per_minute", "idle", "Daemon CPU per idle minute", "ms"),
)


def _pretty(value):
    return json.dumps(value, indent=1, ensure_ascii=False, sort_keys=True).splitlines()


def _diff(base, other, base_name, other_name, limit=60):
    lines = [l for l in difflib.unified_diff(_pretty(base), _pretty(other), base_name, other_name, lineterm="", n=1)]
    if len(lines) > limit:
        lines = lines[:limit] + ["... (%d more lines; see observed.json in the run folders)" % (len(lines) - limit)]
    return lines


def _median(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def _fmt(value, unit):
    if value is None:
        return "n/a"
    if unit == "ms":
        return "{:,.0f} ms".format(value)
    if unit == "MB":
        return "%.0f MB" % value
    return "{:,.1f}".format(value).rstrip("0").rstrip(".") if isinstance(value, float) else "{:,}".format(value)


def render(meta, rows):
    names = list(meta["arms"])
    base = names[0]
    out = ["# %s" % meta["name"], ""]
    load = meta.get("load_average") or []
    net = meta.get("network") or {}
    out.append("Channel benchmark, %s, %d round(s), on %s.%s%s" % (
        meta["started"][:10], meta["rounds"], meta["system"],
        " The stand-in Bot API delayed each new connection by %d ms and each request by %d ms."
        % (net.get("connect_ms", 0), net.get("request_ms", 0)) if net.get("connect_ms") or net.get("request_ms") else
        " The stand-in Bot API answered at loopback speed.",
        " The machine's 1-minute load average was %.1f at the start and %.1f at the end." % tuple(load)
        if len(load) == 2 and None not in load else ""))
    out += ["", "| Arm | Channel | Binary | Version | sha256 | Description |", "|---|---|---|---|---|---|"]
    for name in names:
        arm = meta["arms"][name]
        channel = "built-in" if arm["channel"] == "builtin" else "plugin %s (`%s`)" % (
            arm.get("plugin", ""), arm.get("plugin_sha256", "")[:12])
        out.append("| `%s`%s | %s | %s | %s | `%s` | %s |" % (
            name, " (baseline)" if name == base else "", channel, arm["binary"], arm["version"],
            arm["sha256"][:12], arm["description"]))

    by = {}
    for row in rows:
        by.setdefault((row["scenario"], row["arm"]), []).append(row)

    others = names[1:]
    details = []
    out += ["", "## Parity with `%s`" % base, "",
            "Each scenario plays the same conversation at every arm. A view is **same** when it is identical "
            "to the baseline's in every round, after time stamps, approval ids and temporary paths are "
            "taken out. Typing indicators count once however long the turn ran.", ""]
    head = "| Scenario | " + " | ".join("`%s`: %s" % (n, label.lower()) for n in others for _, label in VIEWS[:3]) + " |"
    out += [head, "|---|" + "---|" * (len(others) * 3)]
    tally = {n: [0, 0] for n in others}
    group = None
    for scenario, info in meta["scenarios"].items():
        if info["group"] != group:
            group = info["group"]
            out.append("| **%s** |%s" % (group, " |" * (len(others) * 3)))
        cells = []
        for name in others:
            base_runs, runs = by.get((scenario, base), []), by.get((scenario, name), [])
            if not base_runs or not runs:
                cells += ["not run"] * 3
                continue
            differing = set()
            for b, r in zip(base_runs, runs):
                differing.update(compare(b, r))
            problems = [p for r in base_runs + runs for p in r["problems"]]
            same_all = not differing and not problems
            tally[name][0] += 1
            tally[name][1] += int(same_all)
            for key, _ in VIEWS[:3]:
                cells.append("**differs**" if key in differing else "same")
            if "notes" in differing:
                cells[-1] += " (checks differ)"
            if problems:
                cells[-1] += " (run problems)"
            if differing or problems:
                details.append((scenario, info["title"], name, base_runs[0], runs[0], sorted(differing), problems))
        out.append("| `%s`: %s | %s |" % (scenario, info["title"], " | ".join(cells)))
    out.append("")
    for name in others:
        out.append("`%s`: %d of %d scenarios identical to `%s` in all three views." % (
            name, tally[name][1], tally[name][0], base))

    out += ["", "## Cost", "",
            "Medians over the rounds of each scenario, then summed or taken as a median across scenarios as "
            "the row says. Times are measured at the stand-in Bot API from the moment the update is queued."]
    per_scenario = {}
    for scenario in meta["scenarios"]:
        for name in names:
            runs = by.get((scenario, name), [])
            per_scenario[(scenario, name)] = {key: _median([r["metrics"].get(key) for r in runs]) for key, _, _ in METRICS}
    out += ["", "| Across the scenarios | " + " | ".join("`%s`" % n for n in names) + " |", "|---|" + "---|" * len(names)]
    for key, label, unit in METRICS:
        how = "median" if unit in ("ms", "MB") and key not in ("cpu_ms",) else "total"
        cells = []
        for name in names:
            values = [per_scenario[(s, name)][key] for s in meta["scenarios"]]
            values = [v for v in values if v is not None]
            figure = None if not values else (statistics.median(values) if how == "median" else sum(values))
            cells.append(_fmt(figure, unit))
        out.append("| %s (%s) | %s |" % (label, how, " | ".join(cells)))

    out += ["", "### By scenario", "",
            "| Scenario | " + " | ".join("%s `%s`" % (label, n) for label in ("Reply", "Requests", "getUpdates", "Model calls")
                                           for n in names) + " |",
            "|---|" + "---|" * (len(names) * 4)]
    for scenario in meta["scenarios"]:
        cells = []
        for key, unit in (("reply_ms", "ms"), ("requests", ""), ("polls", ""), ("model_calls", "")):
            for name in names:
                cells.append(_fmt(per_scenario[(scenario, name)][key], unit))
        out.append("| `%s` | %s |" % (scenario, " | ".join(cells)))

    extra = []
    for key, scenario, label, unit in SCENARIO_METRICS:
        if scenario not in meta["scenarios"]:
            continue
        figures = [_median([r["metrics"].get(key) for r in by.get((scenario, n), [])]) for n in names]
        if any(f is not None for f in figures):
            extra.append("| %s (`%s`) | %s |" % (label, scenario, " | ".join(_fmt(f, unit) for f in figures)))
    if extra:
        out += ["", "### Single scenarios", "", "| | " + " | ".join("`%s`" % n for n in names) + " |",
                "|---|" + "---|" * len(names)] + extra

    for key, title, intro in (
            ("system_prompt", "System prompt",
             "The host builds the system prompt, not the channel. Lines only one arm's prompt has:"),
            ("turn_context", "Context line",
             "The host puts a `[turn-context]` line in front of each message it shows the model. It is left out "
             "of the comparison above, as is the channel name in the key the host remembers a message under "
             "(`telegram_...` or `plugin_...`). Where the line differs:")):
        texts = {name: next((r[key] for r in rows if r["arm"] == name and r.get(key)), "") for name in names}
        if not any(texts[n] != texts[base] for n in others):
            continue
        out += ["", "## %s" % title, "", intro]
        for name in others:
            if texts[name] == texts[base]:
                continue
            split = (lambda t: t.splitlines()) if key == "system_prompt" else (lambda t: re.split(r"(?<=\.) ", t))
            lines = [l for l in difflib.unified_diff(split(texts[base]), split(texts[name]), base, name, lineterm="", n=0)
                     if l[:1] in "+-" and l[:3] not in ("+++", "---")]
            out += ["", "```diff"] + [l[:260] for l in lines[:40]] + (
                ["... (%d more lines)" % (len(lines) - 40)] if len(lines) > 40 else []) + ["```"]
    acks = {name: sorted({a for r in rows if r["arm"] == name for a in r.get("acknowledged_with", [])}) for name in names}
    if any(acks.values()):
        out += ["", "## Acknowledgement reaction", "",
                "Which emoji marks a message as received is not compared. What each arm sent, and the status the "
                "stand-in answered (it accepts the emoji the Bot API documents for bots):", ""]
        out += ["- `%s`: %s" % (name, ", ".join(acks[name]) or "none") for name in names]

    if details:
        out += ["", "## Differences", ""]
        for scenario, title, name, b, r, differing, problems in details:
            out += ["### `%s` on `%s`: %s" % (scenario, name, title), ""]
            for p in problems:
                out.append("- Run problem: %s" % p)
            for key, label in VIEWS:
                if key in differing:
                    out += ["", "%s (`-` is `%s`, `+` is `%s`):" % (label, base, name), "", "```diff"]
                    out += [l[:300] for l in _diff(b[key], r[key], base, name)]
                    out += ["```"]
            if "calls" in differing:
                out += ["", "In order, `%s`: %s" % (base, "; ".join("`%s`" % s for s in b["sequence"][:30]) or "none"), "",
                        "In order, `%s`: %s" % (name, "; ".join("`%s`" % s for s in r["sequence"][:30]) or "none")]
            out.append("")
    return "\n".join(out).rstrip() + "\n"


def write_report(session):
    session = Path(session)
    meta = json.loads((session / "session.json").read_text())
    rows = json.loads((session / "results.json").read_text())
    text = render(meta, rows)
    (session / "summary.md").write_text(text)
    return text
