#!/usr/bin/env python3
"""Recreate measured trees from existing local Git objects using a private index."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def recreate(repo):
    spec = json.loads(Path(__file__).with_name("source.json").read_text())
    with tempfile.TemporaryDirectory(prefix="zc-listeners-") as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp)/"index"))

        def git(*cmd, data=None):
            return subprocess.check_output(["git","-C",str(repo),*cmd], input=data, env=env)

        git("read-tree",spec["base"])
        for name,stage in (("control",spec),("candidate",spec["candidate"])):
            for layer in stage["layers"]:
                patch = git("diff","--binary","--no-ext-diff",layer["base"],layer["head"])
                git("apply","--cached","--3way",data=patch)
            tree = git("write-tree").decode("ascii").strip()
            if tree != stage["tree"]:
                raise SystemExit(f"unexpected {name} tree {tree} (expected {stage['tree']})")
            print(name,tree)

        # This is a rejected benchmark variant. Only stage it in the disposable
        # index on top of the exact listener tree. Never change the checkout.
        experiment = spec["teardown_experiment"]
        patch = Path(__file__).with_name("teardown-experiment.patch").read_bytes()
        if hashlib.sha256(patch).hexdigest() != experiment["patch_sha256"]:
            raise SystemExit("unexpected teardown experiment patch")
        git("apply","--cached",data=patch)
        tree = git("write-tree").decode("ascii").strip()
        if tree != experiment["tree"]:
            raise SystemExit(f"unexpected teardown experiment tree {tree}")
        print("teardown_experiment",tree)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path, help="trusted local ZeroClaw repository with all pinned commits")
    recreate(cli.parse_args().repo)
