"""Experiment spec loading and per-run ZeroClaw config rendering."""
import json
import os
import re
import tomllib
from pathlib import Path

# The risk and runtime profile every arm starts from. An arm's [arms.X.risk_profile],
# [arms.X.runtime_profile] and [arms.X.agent] tables override these keys.
DEFAULT_COMMANDS = ["ls", "cat", "grep", "find", "sed", "awk", "head", "tail", "wc", "sort", "uniq", "diff",
                    "git", "python3", "echo", "printf", "pwd", "mkdir", "cp", "mv", "touch", "tee", "xargs",
                    "cut", "tr", "test", "true", "date", "rg", "patch", "zeroclaw"]
DEFAULT_RISK = {
    "level": "full",
    "workspace_only": False,
    "allowed_commands": DEFAULT_COMMANDS,
    "allowed_roots": [],
    "require_approval_for_medium_risk": False,
    "block_high_risk_commands": True,
    "sandbox_enabled": False,
    "delegation_policy": {"mode": "forbidden"},
}
DEFAULT_RUNTIME = {
    "agentic": True,
    "max_tool_iterations": 40,
    "max_actions_per_hour": 1000,
    "shell_timeout_secs": 120,
    "max_tool_result_chars": 40000,
}
DEFAULT_AGENT = {"enabled": True, "risk_profile": "bench", "runtime_profile": "bench",
                 "memory": {"backend": "sqlite"}}

RUN_KEYS = {"name", "rounds", "tasks", "timeout_secs", "seed", "memory_mb", "file_size_mb", "max_processes",
            "schema_version"}
# Config schema versions zcab can write. 4 is current master and v0.9.x; use 3 for older binaries.
SCHEMA_VERSIONS = (3, 4)
MODEL_KEYS = {"provider_ref", "provider_toml", "upstream", "upstream_routes", "allow_hosts", "auth_dir",
              "refresh_writeback", "api_key_env"}
MODEL_TYPES = {"provider_ref": str, "provider_toml": str, "upstream": str, "upstream_routes": list,
               "allow_hosts": list, "auth_dir": str, "refresh_writeback": bool, "api_key_env": str}
TYPE_NAMES = {str: "string", list: "list", bool: "boolean (true or false)"}
TOP_KEYS = {"run", "model", "arms"}
# The OpenAI-compatible endpoints ZeroClaw calls. Other endpoints a local server offers (adapter
# loading, slot control, metrics) stay out of the agent's reach unless a spec lists them.
DEFAULT_ROUTES = ["POST /v1/chat/completions", "GET /v1/models"]
ROUTE = re.compile(r"^(GET|POST) (/[A-Za-z0-9._~-]+)+/?$")
ARM_KEYS = {"binary", "description", "risk_profile", "runtime_profile", "agent", "extra_toml"}
BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")


class SpecError(ValueError):
    pass


# A quoted value of 16+ characters, other than a {placeholder}, for a key that names a credential.
LITERAL_SECRET = re.compile(
    r"(?im)^\s*[\"']?[\w.-]*(api_?key|token|secret|password|credential)[\w.-]*[\"']?\s*=\s*"
    r"(\"\"\"|'''|\"|')(?!\{)[^\"'\n]{16,}")


CREDENTIAL_KEY = re.compile(r"(?i)(api_?key|token|secret|password|credential|authorization)")


def literal_secret(text):
    """True if TOML TEXT gives a credential-named key a literal value of 16+ characters."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return bool(LITERAL_SECRET.search(text))

    def walk(node, secret=False):
        # SECRET: some key on the path to NODE names a credential.
        if isinstance(node, dict):
            return any(walk(v, secret or bool(CREDENTIAL_KEY.search(k))) for k, v in node.items())
        if isinstance(node, list):
            return any(walk(v, secret) for v in node)
        return secret and isinstance(node, str) and len(node.strip()) >= 16 and "{api_key}" not in node
    return walk(doc)


def load_spec(path):
    path = Path(path).resolve()
    with open(path, "rb") as fh:
        spec = tomllib.load(fh)
    spec.setdefault("run", {}).setdefault("name", path.stem)
    return validate(spec, path.parent)


def validate(spec, base):
    """Check SPEC's tables, resolve paths against BASE and fill defaults."""
    extra = set(spec) - TOP_KEYS
    if extra:
        raise SpecError("unknown tables: %s (expected [run], [model] and [arms.*])" % ", ".join(sorted(extra)))
    run = spec.setdefault("run", {})
    model = spec.get("model")
    arms = spec.get("arms")
    for table, allowed, name in ((run, RUN_KEYS, "run"), (model or {}, MODEL_KEYS, "model")):
        if not isinstance(table, dict):
            raise SpecError("[%s] must be a table" % name)
        extra = set(table) - allowed
        if extra:
            raise SpecError("unknown keys in [%s]: %s" % (name, ", ".join(sorted(extra))))
    if not model or "provider_ref" not in model or "provider_toml" not in model:
        raise SpecError("[model] needs provider_ref and provider_toml")
    for key, want in MODEL_TYPES.items():
        if key in model and not isinstance(model[key], want):
            raise SpecError("[model] %s must be a %s" % (key, TYPE_NAMES[want]))
    for key in ("upstream_routes", "allow_hosts"):
        if not all(isinstance(x, str) for x in model.get(key, [])):
            raise SpecError("[model] %s must be a list of strings" % key)
    if "upstream_routes" in model and not model.get("upstream"):
        raise SpecError("[model] upstream_routes applies only with upstream")
    for route in model.get("upstream_routes", []):
        if not ROUTE.match(route) or "/../" in route + "/" or "/./" in route + "/":
            raise SpecError('[model] upstream_routes entry %r: use "METHOD /exact/path" with GET or POST' % route)
    if bool(model.get("upstream")) == bool(model.get("allow_hosts")):
        raise SpecError("[model] needs exactly one of upstream (a local server) and allow_hosts (a remote API)")
    for hp in ([model["upstream"]] if model.get("upstream") else []) + list(model.get("allow_hosts", [])):
        host, _, port = str(hp).rpartition(":")
        if not host or not port.isdigit() or not 0 < int(port) < 65536:
            raise SpecError("[model] expected host:port, got %r" % hp)
    for where, text in [("[model] provider_toml", model["provider_toml"])] + [
            ("[arms.%s] extra_toml" % n, a.get("extra_toml", "")) for n, a in (arms or {}).items()]:
        if literal_secret(text):
            raise SpecError("%s holds what looks like a literal secret; pass keys with api_key_env "
                            "({api_key}) or logins with auth_dir, so they stay out of saved configs" % where)
    name = run.get("name", "experiment")
    if not BARE_KEY.match(name):
        raise SpecError("[run] name %r: use letters, digits, _ or -" % name)
    for key in ("rounds", "timeout_secs", "memory_mb", "file_size_mb", "max_processes"):
        if key in run and (not isinstance(run[key], int) or isinstance(run[key], bool) or run[key] < 1):
            raise SpecError("[run] %s must be a positive integer" % key)
    if run.get("schema_version", 4) not in SCHEMA_VERSIONS:
        raise SpecError("[run] schema_version must be one of %s" % (SCHEMA_VERSIONS,))
    if not arms or len(arms) < 2:
        raise SpecError("define at least two [arms.<name>] tables; the first is the baseline")
    for name, arm in arms.items():
        if not BARE_KEY.match(name):
            raise SpecError("arm name %r: use letters, digits, _ or -" % name)
        extra = set(arm) - ARM_KEYS
        if extra:
            raise SpecError("unknown keys in [arms.%s]: %s" % (name, ", ".join(sorted(extra))))
        if "binary" not in arm:
            raise SpecError("[arms.%s] needs binary" % name)
        arm["binary"] = str((base / os.path.expanduser(arm["binary"])).resolve())
    if model.get("auth_dir"):
        model["auth_dir"] = str((base / os.path.expanduser(model["auth_dir"])).resolve())
    if model.get("refresh_writeback") and not model.get("auth_dir"):
        raise SpecError("[model] refresh_writeback needs auth_dir")
    if model.get("upstream"):
        model.setdefault("upstream_routes", list(DEFAULT_ROUTES))
    for name, arm in arms.items():
        for key in ("risk_profile", "runtime_profile", "agent"):
            if not isinstance(arm.get(key, {}), dict):
                raise SpecError("[arms.%s] %s must be a table" % (name, key))
        if not isinstance(arm.get("extra_toml", ""), str):
            raise SpecError("[arms.%s] extra_toml must be a string" % name)
        try:
            tomllib.loads(render(spec, arm, "http://127.0.0.1:1", "placeholder"))
        except tomllib.TOMLDecodeError as e:
            raise SpecError("[arms.%s] the generated config.toml is not valid TOML: %s" % (name, e))
    run.setdefault("name", "experiment")
    run.setdefault("rounds", 1)
    run.setdefault("timeout_secs", 1200)
    run.setdefault("seed", 1)
    return spec


def toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)  # JSON string escapes are valid TOML basic-string escapes
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join("%s = %s" % (toml_key(k), toml_value(x)) for k, x in v.items()) + " }"
    raise SpecError("cannot write %r as TOML" % (v,))


def toml_key(k):
    return k if BARE_KEY.match(k) else json.dumps(k)


def table(name, values):
    return ["[%s]" % name] + ["%s = %s" % (toml_key(k), toml_value(v)) for k, v in values.items()] + [""]


def render(spec, arm, relay_url, api_key=None):
    """Return config.toml text for one run of ARM. API_KEY None writes a placeholder."""
    model = spec["model"]
    provider = model["provider_toml"].replace("{relay_url}", relay_url)
    provider = provider.replace("{api_key}", api_key if api_key is not None else "REDACTED")
    version = spec.get("run", {}).get("schema_version", 4)
    lines = ["schema_version = %d" % version, ""]
    if version >= 4:
        # What `zeroclaw config migrate` adds when it upgrades a V3 config: every optional tool
        # stays available, as it was in V3. Writing V4 directly lets `zeroclaw config set` work.
        lines += table("tools", {"optional": ["*"]})
    lines += [provider.strip(), ""]
    if model.get("allow_hosts"):
        lines += table("proxy", {"enabled": True, "https_proxy": relay_url, "http_proxy": relay_url})
    lines += table("risk_profiles.bench", {**DEFAULT_RISK, **arm.get("risk_profile", {})})
    lines += table("runtime_profiles.bench", {**DEFAULT_RUNTIME, **arm.get("runtime_profile", {})})
    agent = {**DEFAULT_AGENT, "model_provider": model["provider_ref"], **arm.get("agent", {})}
    lines += table("agents.bench", agent)
    if arm.get("extra_toml"):
        lines += [arm["extra_toml"].strip(), ""]
    return "\n".join(lines)


def api_key(spec):
    env = spec["model"].get("api_key_env")
    if not env:
        return None
    value = os.environ.get(env)
    if not value:
        raise SpecError("[model] api_key_env names %s, which is not set" % env)
    return value
