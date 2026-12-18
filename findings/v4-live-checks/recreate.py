#!/usr/bin/env python3
"""Reassemble the measured candidate from local commits using a private index."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

SPEC = Path(__file__).with_name("source.json")


def recreate(repo):
    spec = json.loads(SPEC.read_text())
    with tempfile.TemporaryDirectory(prefix="zc-index-") as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))

        def git(*args, data=None):
            return subprocess.check_output(["git", "-C", str(repo), *args], env=env, input=data)

        git("read-tree", spec["base"])
        for layer in spec["layers"]:
            patch = git("diff", "--no-ext-diff", "--binary", layer["base"], layer["head"])
            git("apply", "--cached", "--3way", data=patch)
        tree = git("write-tree").decode("ascii").strip()
        if tree != spec["tree"]:
            raise SystemExit(f"Unexpected tree {tree}, expected {spec['tree']}")
        return tree


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path, help="ZeroClaw repository containing the pinned commits")
    print(recreate(cli.parse_args().repo))
