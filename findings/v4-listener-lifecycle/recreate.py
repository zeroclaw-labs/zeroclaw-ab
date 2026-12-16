#!/usr/bin/env python3
"""Recreate both measured trees from existing local Git objects using a private index."""
import argparse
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


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path, help="trusted local ZeroClaw repository with all pinned commits")
    recreate(cli.parse_args().repo)
