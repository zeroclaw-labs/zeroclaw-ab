#!/usr/bin/env python3
"""Toggle a listener during the real V4 held-stream and approval test."""
import argparse
import importlib.util
from pathlib import Path
import tempfile
import threading
from time import monotonic, monotonic_ns, sleep
from types import SimpleNamespace

import probe


def load(path):
    spec = importlib.util.spec_from_file_location("model_switch",path)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    return fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("source", type=Path, help="Trusted combined tree with verify-live-provider-switch.py")
    args = parser.parse_args()
    script = args.source/"scripts/dev/verify-live-provider-switch.py"
    model = load(script)
    binary=args.binary.resolve(strict=True)
    print("Daemon SHA-256",probe.digest(binary))
    print("Fixture SHA-256",probe.digest(script))
    original = model.configuration
    with probe.resources.Server(("127.0.0.1",0),probe.Handler) as api:
        api.events=probe.Polls()
        api.stop=threading.Event()
        api.unexpected=threading.Event()
        api.bots={"/bot1000:synthetic":1000}
        threading.Thread(target=api.serve_forever, args=(.05,), daemon=True).start()

        def configuration(port,same):
            return original(port,same)+f"""
[channels.telegram.bot0]
enabled = false
bot_token = "1000:synthetic"
api_base_url = "http://127.0.0.1:{api.server_port}"
"""

        class Rpc(model.Rpc):
            def begin(self,session,prompt,wait_for):
                req,event=super().begin(session,prompt,wait_for)
                if wait_for == "approval_request":
                    for flag in [True,False]:
                        previous=self.call("config/status")["application"]["published_revision"]
                        since=monotonic_ns()
                        self.call("config/set",prop=probe.PROP,value=flag)
                        deadline=monotonic()+30
                        while True:
                            result=probe.receipt(self.call("config/status")["application"],previous)
                            if result=="applied_live":
                                break
                            probe.require(result=="pending" and monotonic()<deadline, "no acknowledgement")
                            sleep(.025)
                        api.events.wait("bot0","start" if flag else "end",since)
                        probe.require(req not in self.replies,"approval completed without operator")
                    api.events.verify(set(),False,1,1)
                    probe.require(not api.unexpected.is_set(),"unexpected bot request")
                    print("PASS held approval survived first enable and last disable")
                return req,event

        model.configuration=configuration
        model.Rpc=Rpc
        try:
            for shared in (False,True):
                with (tempfile.TemporaryDirectory(dir="/tmp") as tmp,
                      probe.resources.Server(("127.0.0.1",0),model.Provider) as server):
                    api.events=probe.Polls()
                    server.release=threading.Event()
                    server.requests=[]
                    threading.Thread(target=server.serve_forever,args=(.05,),daemon=True).start()
                    try:
                        opts=SimpleNamespace(binary=binary,expect_busy=False,reader=None,same_endpoint=shared)
                        model.run(opts,Path(tmp).resolve(),server)
                    finally:
                        server.shutdown()
        finally:
            api.stop.set()
            api.shutdown()


if __name__=="__main__":
    main()
