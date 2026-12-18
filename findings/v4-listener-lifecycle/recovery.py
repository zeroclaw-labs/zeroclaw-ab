#!/usr/bin/env python3
"""Exercise refused credentials, retries and a failed first poll on loopback."""
import argparse
from pathlib import Path
from time import monotonic, monotonic_ns, sleep
from types import SimpleNamespace
import probe


class BrokenBot(probe.Handler):
    def serve_test(self):
        if self.path == "/bot1000:synthetic/getMe" and getattr(self.server, "wrong", False):
            self.server.refusals += 1
            self.reply({"ok": True, "result": {"id": 9000, "is_bot": True}})
            return
        if self.path == "/bot1000:synthetic/getUpdates" and getattr(self.server, "fail_polls", False):
            self.server.failed_polls += 1
            self.rfile.read(int(self.headers["Content-Length"]))
            self.reply({"ok": False, "error_code": 401})
            return
        super().handle_api()

    do_GET = do_POST = serve_test


def exercise(args, api, daemon, rpc, sampler, row, home, launched, env):
    probe.require(rpc.call("initialize")["server_pid"] == daemon.pid, "PID")
    sessions = [rpc.call("session/new", agent_alias="worker0", keep_siblings=True)["session_id"]]
    api.holding.set()
    rpc.prompt(sessions)
    api.wrong = True
    api.refusals = 0
    initial = rpc.status()
    original = (home/"config.toml").read_bytes()
    try:
        rpc.call("config/set", prop=probe.PROP, value=True)
    except probe.Interrupted as error:
        probe.require(str(error) == "edit_refused", "wrong refusal")
    else:
        raise RuntimeError("accepted a mismatched identity")
    probe.require(api.refusals == 1 and rpc.status() == initial, "refusal published")
    probe.require((home/"config.toml").read_bytes() == original, "refusal wrote the file")
    print("PASS wrong identity refused before disk and publication", flush=True)
    api.wrong = False

    def toggle(value, outcome):
        before = rpc.status()["published_revision"]
        rpc.call("config/set", prop=probe.PROP, value=value)
        until = monotonic()+45
        while monotonic() < until:
            actual = probe.receipt(rpc.status(), before)
            if actual == outcome:
                probe.require(probe.disk_enabled(home) == value, "unexpected saved setting")
                return
            probe.require(actual == "pending", actual)
            sleep(.08)
        raise RuntimeError("unsettled receipt")

    api.fail_polls = True
    api.failed_polls = 0
    toggle(True, "rejected")
    probe.require(api.failed_polls > 0 and not api.events.live, "unverified listener survived")
    toggle(False, "applied_live")
    print("PASS first activation timed out, rejected, then disabled", flush=True)
    api.fail_polls = False
    since = monotonic_ns()
    toggle(True, "applied_live")
    api.events.wait("bot0", "start", since)
    records = rpc.status()["records"]
    rpc.call("config/set", prop=probe.PROP, value=True)
    rpc.call("config/set-many", sets=[{"prop":probe.PROP, "value":True}])
    probe.require(records == rpc.status()["records"], "retry replaced prior receipt")
    api.events.verify(set(), True, 1, 0)
    api.events.deliver("bot0")
    since = monotonic_ns()
    toggle(False, "applied_live")
    api.events.wait("bot0","end",since)
    api.events.verify(set(), False, 1, 1)
    api.holding.clear()
    api.release.set()
    rpc.finish(sessions)
    probe.require(rpc.call("status")["session_ids"] == sessions and api.requests == 1,
                  "original session lost or duplicated")
    print("PASS recovered delivery, idempotent single and batch writes, one original turn",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = SimpleNamespace(binary=parser.parse_args().binary.resolve(strict=True), delivery=True)
    print("Daemon SHA-256",probe.digest(args.binary))
    result = probe.run(args,None,1,0,False,BrokenBot,exercise)
    probe.require(result["exit_code"] is None and not result["force_kill"],"shutdown failed")
