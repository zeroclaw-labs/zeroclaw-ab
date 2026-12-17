#!/bin/sh
# Run from the zeroclaw-ab root after all eight binaries have been built.
# Do not build or time anything else concurrently. The output path must be new.
set -eu
study=findings/v4-v5
out=${1:?Usage: sh findings/v4-v5/run.sh NEW_OUTPUT_DIRECTORY}
umask 077
mkdir "$out"
python3 -B - "$study" <<'PY'
import json
from pathlib import Path
import sys
from zcab.tracelog import version_of

refs = json.loads((Path(sys.argv[1]) / 'revisions.json').read_text())['arms']
for arm, rev in refs.items():
    binary = Path('bin') / arm / 'zeroclaw'
    version = version_of(str(binary.resolve(strict=True)))
    # The V4 patch is applied locally, so a recreation can have a different
    # commit ID. Verify its source tree against revisions.json before running.
    if arm != "v4_live" and rev[:8] not in version:
        raise SystemExit(f"{arm}: expected {rev[:10]}, got {version}")
    print(arm, version)
PY
python3 -B "$study/runtime.py" --bin-dir bin --out "$out/turns.jsonl" --rounds 10 --edits 24
python3 -B "$study/summarize.py" "$out/turns.jsonl" > "$out/runtime.json"
python3 -B "$study/runtime.py" --bin-dir bin --out "$out/timeouts.jsonl" --rounds 6 --edits 24 \
    --arms v4 v5 source_base proto transport source --different-timeouts
python3 -B "$study/profile_matrix.py" --v4 bin/v4/zeroclaw --v5 bin/v5/zeroclaw --samples 21 > "$out/profiles.json"
python3 -B zcab.py tracelog "$study/specs/startup.toml" --out "$out"
python3 -B zcab.py tracelog "$study/specs/load.toml" --out "$out"
python3 -B "$study/runtime.py" --bin-dir bin --out "$out/memory.jsonl" --rounds 4 --edits 500 \
    --arms v4 v4_live v5_live shared --memory
python3 -B "$study/runtime.py" --bin-dir bin --out "$out/timeouts-live.jsonl" --rounds 4 --edits 24 \
    --arms v4_live v5_live --different-timeouts
for mode in writes turns; do
    python3 -B "$study/runtime.py" --bin-dir bin --out "$out/memory-$mode.jsonl" --rounds 4 --edits 500 \
        --arms v4 v4_live --memory "$mode"
done
