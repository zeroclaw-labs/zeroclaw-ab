#!/usr/bin/env python3
"""Build matched, isolated Rust probes using a trusted local ZeroClaw Git tree."""
import argparse
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

from run import HERE, sha

PROBE = "zc_live_checks"
DEST = Path("crates/zeroclaw-config/src/bin") / PROBE
INPUTS = ("main.rs", "acl.rs", "policy.patch")
BUILD = ["cargo", "+1.98.0", "build", "--profile", "release", "--locked",
         "-j", "6", "-p", "zeroclaw-config", "--bin", PROBE]
LISTENER_BUILD = BUILD[:-3] + ["zeroclaw-api", "--bin", "zc_listeners"]
RACE_BUILD = BUILD[:-1] + ["zc_contention"]


def output(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def manifest(directory, tree):
    cpu = platform.machine()
    if platform.system() == "Darwin":
        cpu = output("sysctl", "-n", "machdep.cpu.brand_string")
    record = {
        "tree": tree, "cpu": cpu, "platform": platform.platform(),
        "rustc": output("rustc", "+1.98.0", "-Vv"), "command": BUILD,
        "incremental": False, "cargo_lock_sha256": sha(directory/"source"/"Cargo.lock"),
        "programs": {name: {"bytes": (directory/name).stat().st_size,
                            "sha256": sha(directory/name)} for name in ("stock", "optimized")},
        "inputs": {name: sha(HERE/name) for name in INPUTS},
    }
    (directory/"build.json").write_text(json.dumps(record, indent=2) + "\n")


def listener_manifest(directory):
    record = json.loads((directory/"build.json").read_text())
    record.update(command=LISTENER_BUILD, inputs={"listeners.rs": sha(HERE/"listeners.rs")},
                  programs={"listeners": {"bytes": (directory/"listeners").stat().st_size,
                                          "sha256": sha(directory/"listeners")}})
    (directory/"listener-build.json").write_text(json.dumps(record, indent=2) + "\n")


def race_manifest(directory):
    record = json.loads((directory/"build.json").read_text())
    record.update(command=RACE_BUILD, inputs={name: sha(HERE/name)
                  for name in ("contention.rs", "policy.patch", "pair.patch")},
                  programs={"contention": {"bytes": (directory/"contention").stat().st_size,
                                           "sha256": sha(directory/"contention")}})
    (directory/"race-build.json").write_text(json.dumps(record, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("out", type=Path, help="new disposable build directory")
    parser.add_argument("--tree", default="HEAD", help="commit or tree with the V4 native policy API")
    args = parser.parse_args()
    root = args.out.resolve()
    source = root/"source"
    tree = output("git", "-C", args.repo, "rev-parse", "--verify", "--end-of-options",
                  args.tree+"^{tree}")
    root.mkdir(parents=True, exist_ok=False)
    source.mkdir()
    # Use a Git archive of the selected source, excluding working-copy data.
    with subprocess.Popen(["git", "-C", args.repo, "archive", "--format=tar", tree],
                          stdout=subprocess.PIPE) as proc:
        subprocess.run(["tar", "-xf", "-", "-C", source], stdin=proc.stdout, check=True)
        if proc.wait():
            raise SystemExit("archive failed")
    (source/DEST).mkdir(parents=True, exist_ok=False)
    for f in ("main.rs", "acl.rs"):
        shutil.copyfile(HERE/f, source/DEST/f)
    env = dict(os.environ, CARGO_INCREMENTAL="0")
    for key in ("CARGO_TARGET_DIR", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
        env.pop(key, None)
    for name in ("stock", "optimized"):
        if name == "optimized":
            subprocess.run(["git", "apply", "--no-index", HERE/"policy.patch"],
                           cwd=source, check=True)
        subprocess.run(BUILD, env=env, cwd=source, check=True)
        shutil.copy2(source/"target"/"release"/PROBE, root/name)
    manifest(root, tree)
    listener = source/"crates/zeroclaw-api/src/bin/zc_listeners.rs"
    listener.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE/"listeners.rs", listener)
    subprocess.run(LISTENER_BUILD, env=env, cwd=source, check=True)
    shutil.copy2(source/"target"/"release"/"zc_listeners", root/"listeners")
    listener_manifest(root)
    subprocess.run(["git", "apply", "--no-index", HERE/"pair.patch"], cwd=source, check=True)
    shutil.copyfile(HERE/"contention.rs", source/DEST.parent/"zc_contention.rs")
    subprocess.run(RACE_BUILD, cwd=source, env=env, check=True)
    shutil.copy2(source/"target"/"release"/"zc_contention", root/"contention")
    race_manifest(root)
    shutil.copyfile(HERE/"allocations.rs", source/DEST.parent/"zc_allocations.rs")
    subprocess.run(BUILD[:-1] + ["zc_allocations"], cwd=source, env=env, check=True)
    shutil.copy2(source/"target"/"release"/"zc_allocations", root/"allocations")


if __name__ == "__main__":
    main()
