"""Measure complete synthetic config.toml files, with one agent per chat model.

Use Python 3.11+ and two local binaries. No model requests or credentials.
Optional timings cover a fresh CLI process on warmed files, including startup.
"""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time
import tomllib

URI = "https://example.invalid/v1/chat/completions"


def render(count, version):
    sections = [f"schema_version = {version}", "[tools]\noptional = []",
                "[risk_profiles.default]", "[runtime_profiles.default]"]
    for i in range(1, count + 1):
        sections.append(f'''[agents.a{i:02}]
model_provider = "openai.m{i:02}"
risk_profile = "default"
runtime_profile = "default"''')
    if version == 5:
        sections.extend([f'''[providers.connections.shared]
kind = "openai"
uri = "{URI}"
capabilities = ["chat"]''', '''[providers.connections.shared.api.chat]
wire_api = "chat_completions"
request_timeout_secs = 90'''])
    for i in range(1, count + 1):
        if version == 4:
            sections.append(f'''[providers.models.openai.m{i:02}]
uri = "{URI}"
wire_api = "chat_completions"
timeout_secs = 90
model = "test-chat-{i:02}"''')
        else:
            sections.append(f'''[providers.models."openai.m{i:02}"]
provider = "shared"
capability = "chat"
model = "test-chat-{i:02}"''')
    return "\n\n".join(sections) + "\n"


def endpoint_count(doc, count):
    """Follow each agent reference to its concrete model, endpoint and chat settings."""
    registry = doc["providers"]
    v4 = doc["schema_version"] == 4
    models = registry["models"]["openai"] if v4 else registry["models"]
    connections = models if v4 else registry["connections"]
    if len(models) != count or len(doc["agents"]) != count:
        raise ValueError("Unexpected number of agents or models")
    for i in range(1, count + 1):
        ref = doc["agents"][f"a{i:02}"]["model_provider"]
        model = models[f"m{i:02}" if v4 else ref]
        if ref != f"openai.m{i:02}" or model["model"] != f"test-chat-{i:02}":
            raise ValueError(f"Unexpected model for agent a{i:02}")
        conn = model if v4 else connections[model["provider"]]
        chat = conn if v4 else conn["api"]["chat"]
        timeout = chat["timeout_secs" if v4 else "request_timeout_secs"]
        if conn["uri"] != URI or chat["wire_api"] != "chat_completions" or timeout != 90:
            raise ValueError(f"Unexpected chat settings for {ref}")
        if not v4 and (model["capability"] != "chat" or conn["kind"] != "openai"):
            raise ValueError(f"Unexpected capability or provider for {ref}")
    return sum(conn.get("uri") == URI for conn in connections.values())


def cli(binary, folder, *args, stdin=""):
    start = time.perf_counter_ns()
    result = subprocess.run(
        [binary, "--config-dir", folder, *args], cwd=folder, timeout=30,
        env={"HOME": str(folder), "TMPDIR": str(folder), "PATH": os.defpath},
        input=stdin, text=True, capture_output=True,
    )
    ms = (time.perf_counter_ns() - start) / 1e6
    if result.returncode:
        raise RuntimeError(f"{binary} {args} failed: {result.stderr} {result.stdout}")
    return result.stdout, ms


def time_reads(root, cases, samples):
    times = {name: [] for name, _ in cases}
    for n in range(samples + 1):
        offset = n % len(cases)
        for name, binary in cases[offset:] + cases[:offset]:
            out, ms = cli(binary, root / name, "config", "get", "agents.a01.model_provider", "--json")
            if json.loads(out)["value"] != "openai.m01":
                raise RuntimeError(f"Unexpected config get result for {name}: {out}")
            if n:  # Discard one warmup per case.
                times[name].append(round(ms, 3))
    return times


def measure(root, count, v4, v5, samples):
    cases = [("v4", v4), ("v5_migrated", v5), ("v5_shared", v5)]
    rows = {}
    for name, binary in cases:
        folder = root / name
        folder.mkdir()
        config = folder / "config.toml"
        config.write_text(render(count, 5 if name == "v5_shared" else 4), encoding="utf-8")
        if name == "v5_migrated":
            output, _ = cli(binary, folder, "config", "migrate", "--json")
            if not json.loads(output)["migrated"]:
                raise RuntimeError(f"Migration did not run: {output}")
        raw = config.read_bytes()
        doc = tomllib.loads(raw.decode())
        if doc["schema_version"] != (4 if name == "v4" else 5):
            raise RuntimeError(f"Wrong schema for {name}")
        endpoints = endpoint_count(doc, count)
        # Test-only patch operations also trigger ZeroClaw's reference validation.
        tests = [{"op": "test", "path": f"/agents/a{i:02}/model_provider",
                  "value": f"openai.m{i:02}"} for i in range(1, count + 1)]
        output, _ = cli(binary, folder, "config", "patch", "--json", stdin=json.dumps(tests))
        if [r["value"] for r in json.loads(output)["results"]] != [t["value"] for t in tests]:
            raise RuntimeError(f"Unexpected model references for {name}: {output}")
        if config.read_bytes() != raw:
            raise RuntimeError(f"Validation incomplete or changed {name}")
        status, _ = cli(binary, folder, "models", "status")
        if "Default model: test-chat-01 (provider: openai.m01)" not in status:
            raise RuntimeError(f"Unexpected default for {name}: {status}")
        rows[name] = {"models": count, "case": name, "config_bytes": len(raw),
                      "endpoint_fields": endpoints}

    if samples:
        for name, values in time_reads(root, cases, samples).items():
            rows[name].update(config_get_ms=values, median_ms=median(values))
    return list(rows.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v4", type=Path, required=True)
    parser.add_argument("--v5", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=0, help="timed reads per case (default 0)")
    args = parser.parse_args()
    if args.samples < 0:
        parser.error("--samples must be nonnegative")
    rows = []
    for count in (1, 8, 32):
        with tempfile.TemporaryDirectory(prefix="zc-profiles-") as tmp:
            rows.extend(measure(Path(tmp), count, args.v4.resolve(), args.v5.resolve(), args.samples))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
