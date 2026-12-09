"""Report statistics and config rendering."""
import json
import sys
import tomllib
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zcab import config, report  # noqa: E402

SPEC = {
    "run": {"name": "t"},
    "model": {"provider_ref": "llamacpp.bench", "upstream": "127.0.0.1:8080",
              "provider_toml": '[providers.models.llamacpp.bench]\nuri = "{relay_url}/v1"\nmodel = "m"\napi_key = "{api_key}"\n'},
    "arms": {"a": {"binary": "zeroclaw"},
             "b": {"binary": "zeroclaw", "risk_profile": {"allowed_tools": ["shell"]},
                   "runtime_profile": {"builtin_skills": False}, "extra_toml": "[cost]\ndaily_limit_usd = 1.5"}},
}


class Config(unittest.TestCase):
    def test_render_is_valid_toml_with_overrides(self):
        spec = config.validate({k: dict(v) for k, v in SPEC.items()}, Path("/"))
        doc = tomllib.loads(config.render(spec, spec["arms"]["b"], "http://127.0.0.1:18931", "k"))
        self.assertEqual(doc["providers"]["models"]["llamacpp"]["bench"]["uri"], "http://127.0.0.1:18931/v1")
        self.assertEqual(doc["providers"]["models"]["llamacpp"]["bench"]["api_key"], "k")
        self.assertEqual(doc["risk_profiles"]["bench"]["allowed_tools"], ["shell"])
        self.assertEqual(doc["risk_profiles"]["bench"]["delegation_policy"], {"mode": "forbidden"})
        self.assertIs(doc["runtime_profiles"]["bench"]["builtin_skills"], False)
        self.assertEqual(doc["agents"]["bench"]["model_provider"], "llamacpp.bench")
        self.assertEqual(doc["cost"]["daily_limit_usd"], 1.5)
        self.assertNotIn("proxy", doc)

    def test_schema_version(self):
        spec = config.validate({k: dict(v) for k, v in SPEC.items()}, Path("/"))
        doc = tomllib.loads(config.render(spec, spec["arms"]["a"], "http://x", "k"))
        self.assertEqual(doc["schema_version"], 4)
        self.assertEqual(doc["tools"]["optional"], ["*"])
        old = {k: dict(v) for k, v in SPEC.items()}
        old["run"]["schema_version"] = 3
        spec = config.validate(old, Path("/"))
        doc = tomllib.loads(config.render(spec, spec["arms"]["a"], "http://x", "k"))
        self.assertEqual(doc["schema_version"], 3)
        self.assertNotIn("tools", doc)
        bad = {k: dict(v) for k, v in SPEC.items()}
        bad["run"]["schema_version"] = 5
        with self.assertRaises(config.SpecError):
            config.validate(bad, Path("/"))

    def test_config_snapshot_keeps_only_listed_keys_and_refuses_credentials(self):
        from zcab import run
        with tempfile.TemporaryDirectory() as t:
            cfg, R = Path(t) / "cfg", Path(t) / "R"
            cfg.mkdir(); R.mkdir()
            (cfg / "config.toml").write_text('[providers.models.x.y]\napi_key = "k"\n'
                                             '[runtime_profiles.bench]\nmax_history_messages = 30\n')
            run.snapshot_config(cfg, R, ["runtime_profiles.bench.max_history_messages", "missing.key"])
            got = (R / run.CONFIG_VALUES).read_text()
            self.assertEqual(json.loads(got), {"runtime_profiles.bench.max_history_messages": 30, "missing.key": None})
            self.assertNotIn('"k"', got)
            with self.assertRaises(run.RunError):
                run.snapshot_config(cfg, R, ["providers.models.x.y.api_key"])
            (cfg / "config.toml").unlink()
            (cfg / "config.toml").symlink_to(Path(t) / "elsewhere.toml")
            (Path(t) / "elsewhere.toml").write_text("[runtime_profiles.bench]\nmax_history_messages = 30\n")
            run.snapshot_config(cfg, R, ["runtime_profiles.bench.max_history_messages"])
            self.assertEqual(json.loads((R / run.CONFIG_VALUES).read_text()),
                             {"runtime_profiles.bench.max_history_messages": None}, "must not follow a link")

    def test_redacted_render_has_no_key(self):
        spec = config.validate({k: dict(v) for k, v in SPEC.items()}, Path("/"))
        self.assertNotIn('"k"', config.render(spec, spec["arms"]["a"], "http://x", None))

    def test_unknown_arm_key_is_rejected(self):
        bad = {k: dict(v) for k, v in SPEC.items()}
        bad["arms"] = {"a": {"binary": "z"}, "b": {"binary": "z", "risk_profiel": {}}}
        with self.assertRaises(config.SpecError):
            config.validate(bad, Path("/"))


class SpecValidation(unittest.TestCase):
    def spec(self, **model):
        import copy
        s = copy.deepcopy(SPEC)
        s["model"].update(model)
        return s

    def rejects(self, spec, text):
        with self.assertRaises(config.SpecError) as e:
            config.validate(spec, Path("."))
        self.assertIn(text, str(e.exception))

    def test_types_and_values(self):
        self.rejects(self.spec(refresh_writeback="false", auth_dir="a"), "boolean")
        self.rejects(self.spec(upstream_routes="/v1/"), "must be a list")
        self.rejects(self.spec(upstream_routes=["POST /v1/../slots"]), "upstream_routes entry")
        self.rejects(self.spec(upstream_routes=["DELETE /v1/x"]), "upstream_routes entry")
        self.rejects(self.spec(allow_hosts=["api.example.com:443"]), "exactly one")
        self.rejects(self.spec(provider_toml="api_key = 'sk-abcdefghijklmnopqrstuvwx'\n"), "literal secret")
        self.rejects(self.spec(provider_toml='api_key = """\nsk-abcdefghijklmnopqrstuvwx\n"""\n'), "literal secret")
        self.rejects(self.spec(provider_toml='[credential]\nvalue = "sk-abcdefghijklmnopqrstuvwx"\n'), "literal secret")
        s = self.spec(); s["extra"] = {}
        self.rejects(s, "unknown tables")
        s = self.spec(); s["arms"]["b"]["extra_toml"] = "[cost\n"
        self.rejects(s, "not valid TOML")

    def test_default_routes(self):
        s = config.validate(self.spec(), Path("."))
        self.assertEqual(s["model"]["upstream_routes"], config.DEFAULT_ROUTES)


class Gateway(unittest.TestCase):
    def test_routes_and_framing(self):
        import http.server, socket, threading
        from zcab import gateway

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"got " + body)

            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as t:
            gw = gateway.Gateway(Path(t) / "gw.sock", Path(t) / "gw.log", upstream="127.0.0.1:%d" % srv.server_port,
                                 upstream_routes=["POST /v1/chat/completions"]).start()

            def req(raw):
                s = socket.socket(socket.AF_UNIX)
                s.settimeout(10)
                s.connect(str(Path(t) / "gw.sock"))
                s.sendall(raw)
                out = b""
                while True:
                    c = s.recv(4096)
                    if not c:
                        break
                    out += c
                s.close()
                return out

            try:
                ok = req(b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\n\r\nhello")
                self.assertTrue(ok.startswith(b"HTTP/1.0 200"), ok[:40])
                self.assertTrue(ok.endswith(b"got hello"))
                for raw, status in [
                        (b"POST /v1/models HTTP/1.1\r\nContent-Length: 0\r\n\r\n", b"403"),
                        (b"POST /v1/chat/completions?x=1 HTTP/1.1\r\nContent-Length: 0\r\n\r\n", b"403"),
                        (b"POST /v1/chat/completions HTTP/1.1\r\nContent-Length: 1\r\nContent-Length: 5\r\n\r\nhello", b"400"),
                        (b"POST /v1/chat/completions HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n", b"411"),
                        (b"POST /v1/chat/completions HTTP/1.1\r\nX: a\r\n folded\r\n\r\n", b"400"),
                        (b"POST /v1/chat/completions HTTP/1.1\r\nX: a\nContent-Length: 0\r\n\r\n", b"400"),
                        (b"POST /v1/chat/completions HTTP/1.1\r\nX: a\x00b\r\n\r\n", b"400"),
                        (b"CONNECT example.com:443 HTTP/1.1\r\n\r\n", b"403")]:
                    self.assertIn(status, req(raw).split(b"\r\n")[0], raw)
                self.assertTrue(gw.close_all())
                self.assertEqual(gw.snapshot()["requests"], 1)
            finally:
                gw.stop()
                srv.shutdown()
                srv.server_close()


class RefreshWriteback(unittest.TestCase):
    def setup(self, t, saved=b'{"profiles": {"a": 1}}', key=b"k"):
        auth, cfg = Path(t) / "auth", Path(t) / "cfg"
        auth.mkdir()
        cfg.mkdir()
        (auth / "auth-profiles.json").write_bytes(saved)
        (auth / ".secret_key").write_bytes(key)
        staged = {"auth-profiles.json": saved, ".secret_key": key}
        (cfg / ".secret_key").write_bytes(key)
        return auth, cfg, staged

    def save(self, cfg, auth, staged):
        from zcab.run import Runner
        Runner.save_refreshed_login(None, cfg, str(auth), staged)

    def test_refreshed_login_is_saved(self):
        with tempfile.TemporaryDirectory() as t:
            auth, cfg, staged = self.setup(t)
            (cfg / "auth-profiles.json").write_bytes(b'{"profiles": {"a": 2}}')
            self.save(cfg, auth, staged)
            self.assertEqual((auth / "auth-profiles.json").read_bytes(), b'{"profiles": {"a": 2}}')

    def test_unchanged_run_copy_never_overwrites_a_newer_login(self):
        with tempfile.TemporaryDirectory() as t:
            auth, cfg, staged = self.setup(t)
            (cfg / "auth-profiles.json").write_bytes(staged["auth-profiles.json"])
            (auth / "auth-profiles.json").write_bytes(b'{"profiles": {"a": 3}}')  # another session saved
            self.save(cfg, auth, staged)
            self.assertEqual((auth / "auth-profiles.json").read_bytes(), b'{"profiles": {"a": 3}}')

    def test_refused_when_key_changed_shape_differs_or_saved_moved_on(self):
        with tempfile.TemporaryDirectory() as t:
            auth, cfg, staged = self.setup(t)
            (cfg / "auth-profiles.json").write_bytes(b'{"profiles": {"a": 2}}')
            (cfg / ".secret_key").write_bytes(b"other")
            self.save(cfg, auth, staged)
            self.assertEqual((auth / "auth-profiles.json").read_bytes(), staged["auth-profiles.json"])
            (cfg / ".secret_key").write_bytes(b"k")
            (cfg / "auth-profiles.json").write_bytes(b'{"other": 1}')
            self.save(cfg, auth, staged)
            self.assertEqual((auth / "auth-profiles.json").read_bytes(), staged["auth-profiles.json"])
            (cfg / "auth-profiles.json").write_bytes(b'{"profiles": {"a": 2}}')
            (auth / "auth-profiles.json").write_bytes(b'{"profiles": {"a": 9}}')
            self.save(cfg, auth, staged)
            self.assertEqual((auth / "auth-profiles.json").read_bytes(), b'{"profiles": {"a": 9}}')


class CheckerSchema(unittest.TestCase):
    def test_exact_schema(self):
        from zcab.run import EMPTY_METRICS, valid_check
        good = {"status": "pass", "reason": "r", "metrics": dict(EMPTY_METRICS)}
        self.assertTrue(valid_check(good))
        self.assertFalse(valid_check(dict(good, extra=1)))
        self.assertFalse(valid_check(dict(good, metrics=dict(EMPTY_METRICS, status="pass"))))
        self.assertFalse(valid_check(dict(good, metrics=dict(EMPTY_METRICS, calls="3"))))
        self.assertFalse(valid_check(dict(good, metrics=dict(EMPTY_METRICS, calls=-1))))
        self.assertTrue(valid_check(dict(good, status="error")))


class Classify(unittest.TestCase):
    def check(self, status="pass", rows=3, calls=3, **extra):
        return {"status": status, "reason": "r", "metrics": {"ledger_rows": rows, "calls": calls}, **extra}

    def test_rules(self):
        from zcab.run import classify
        self.assertEqual(classify(0, self.check())[0], "pass")
        self.assertEqual(classify(124, self.check())[0], "fail")          # a timeout never passes
        self.assertEqual(classify(1, self.check())[0], "fail")            # nor does a non-zero exit
        self.assertEqual(classify(1, self.check(rows=0, calls=0))[0], "error")       # never really ran
        self.assertEqual(classify(1, self.check(rows=None, calls=None))[0], "error")
        self.assertEqual(classify(1, self.check(rows=2, calls=0))[0], "fail")        # ran; counts incomplete
        self.assertEqual(classify(0, self.check(checker_error=True))[0], "error")
        self.assertEqual(classify(0, self.check(status="error"))[0], "error")


class Stats(unittest.TestCase):
    def test_wilson_bounds(self):
        lo, hi = report.wilson(10, 10)
        self.assertAlmostEqual(hi, 1.0)
        self.assertTrue(0.68 < lo < 0.73)
        self.assertIsNone(report.wilson(0, 0))

    def test_paired_difference_and_discordant_counts(self):
        def row(r, task, arm, status, tokens):
            return {"round": r, "task": task, "arm": arm, "status": status, "input_tokens": tokens,
                    "calls": 1, "output_tokens": 1, "secs": 1, "telemetry": "ok"}
        base = [row(1, "x", "a", "pass", 100), row(1, "y", "a", "pass", 200), row(2, "x", "a", "fail", 100)]
        arm = [row(1, "x", "b", "pass", 50), row(1, "y", "b", "fail", 100), row(2, "x", "b", "pass", 50),
               row(2, "y", "b", "error", 0)]
        c = report.paired(base, arm)
        self.assertEqual(c["pairs"], 3)
        self.assertEqual((c["only_arm_passed"], c["only_baseline_passed"]), (1, 1))
        self.assertAlmostEqual(c["input_tokens"]["diff"], -200 / 3)
        self.assertAlmostEqual(c["input_tokens_change"]["value"], -0.5)
        self.assertEqual(c["lost"], 1)

    def test_relative_change_is_omitted_when_a_baseline_used_no_tokens(self):
        def row(r, arm, tokens):
            return {"round": r, "task": "x", "arm": arm, "status": "pass", "input_tokens": tokens,
                    "calls": 1, "output_tokens": 1, "secs": 1, "telemetry": "ok"}
        c = report.paired([row(1, "a", 0), row(2, "a", 100)], [row(1, "b", 50), row(2, "b", 50)])
        self.assertNotIn("input_tokens_change", c)

    def test_summary_json_has_no_nan(self):
        import json
        meta = {"name": "n", "started": "s", "model": "m", "rounds": 1, "tasks": ["x"], "seed": 1,
                "probe_verdict": "ok", "arms": {"a": {"sha256": "0" * 64}, "b": {"sha256": "1" * 64}}}
        rows = [{"round": 1, "task": "x", "category": "coding", "arm": a, "status": "error", "reason": "r",
                 "secs": 1, "telemetry": "missing", "calls": None, "input_tokens": None} for a in ("a", "b")]
        md, data = report.render(meta, rows)
        json.dumps(data, allow_nan=False, default=list)
        self.assertIn("| a | 0/1 |", md)


if __name__ == "__main__":
    unittest.main()
