# Public ZeroClaw benchmarks

The [ZeroClaw workflow](https://github.com/zeroclaw-labs/zeroclaw/actions/workflows/benchmark.yml)
runs one suite on two reviewed commits. A designated Core operator requests a new run on
`master`. A second designated operator reviews the two revisions in the protected
`core-benchmarks` environment. Re-runs are disabled. Use a fresh request to repeat a measurement.
No public provider account, paid API or bot token is needed.

## What the numbers mean

Both releases use the same toolchain and run in alternating order on one hosted machine.
The first arm of a pair alternates across cases and rounds. Each timing or resource value
summarizes process medians. A blank observation means that outcome did not occur.
Check the adoption rate before comparing timings. For example, a busy refusal never counts
as a fast successful edit. Compare matched arms within a run. Hosted CPU load, machine
type and OS can make absolute numbers from different runs misleading.

| Suite | Exercise | Runner |
| --- | --- | --- |
| `models` | Three pairs of V4 daemons, 24 timed edits each, held stream, sibling reply and next-turn model | macOS or Linux |
| `size` | Executable size and startup to a responsive RPC daemon | macOS or Linux |
| `resources` | CPU, memory and open descriptors with 1, 16 and 64 agents, idle and with streams open | macOS |
| `listeners` | Toggle a Telegram listener beside zero, one or two siblings with 1, 16 and 64 agents | macOS |
| `endurance` | Twenty on/off cycles with 16 agents, one sibling and both initial states | macOS |
| `permissions` | Native policy admission and narrowing, delegation and refused delegation | macOS or Linux |

The model candidate must support switching V4 profiles live. Both model arms must
read the V4 fixture. For listener and endurance work, the candidate must support the
listener owner and transition receipt.

The permissions suite requires `NativeToolPolicy` on both revisions. The
[dedicated probe](permissions.rs) checks a target that was already installed.
It supports both delegation signatures and passes `None` for the optional
argument used only when admitting a new target. Both revisions use the same
probe. The historical study keeps its original source and checksums.

Hosted runs use the harness revision pinned in ZeroClaw's workflow. To use this
probe there, the workflow must pin a revision that includes it and stage
`ci/permissions.rs` as described below.

## Reproduce locally

Use Python 3.11 or newer. Review both revisions before building or running them.
Build each daemon in its own checkout with Rust 1.98.0 and the same flags.

```sh
CARGO_INCREMENTAL=0 cargo +1.98.0 build --locked --release -j 3 -p zeroclaw --bin zeroclaw \
  --no-default-features --features agent-runtime,gateway,channel-filesystem,channel-telegram,channel-slack
```

For `permissions`, use two disposable source trees. In each tree copy the same
`ci/permissions.rs` from this repository to
`crates/zeroclaw-config/src/bin/zc_live_checks/main.rs`, then build
`cargo +1.98.0 build --locked --release -p zeroclaw-config --bin zc_live_checks`.
Use those executables as the two inputs.

From this repository's root, set `BASELINE` and `CANDIDATE` to the two executable
paths. Use a new directory for every run. For large listener sets allow at least
4096 file descriptors in the measuring shell.

```sh
python3 -B ci/measure.py --suite models --baseline "$BASELINE" --candidate "$CANDIDATE" --out results/local-models
python3 -B -m unittest discover -s tests
```

Add `--smoke` for a short functional check. Smoke runs cannot be archived as hosted
measurements. The CLI produces `manifest.json`, `metrics.json`, `runs.jsonl` and
`summary.md`. The CI packager validates observations and recomputes the table before
writing the job summary and a five-file artifact with checksums.

## Retain a hosted run

GitHub logs and downloads require sign-in and have limited retention. Import the evidence
before expiry. The measuring job has no publication credentials. The maintainer importing
the results uses a trusted checkout of this repository and a signed-in GitHub CLI with read
access to ZeroClaw Actions. Use the numeric workflow run ID, not a job or pull request ID.

```sh
git switch -c "results/benchmark-$RUN_ID"
python3 -B ci/archive.py "$RUN_ID"
python3 -B ci/dashboard.py
python3 -B -m unittest discover -s tests -p 'test_ci_*.py'
```

The importer checks the upstream repository, workflow, branch, event, successful first
attempt, run inputs, artifact digest and bounded ZIP entries. It reconstructs the Markdown
and checksums from the JSON. Inspect the commits, logs and five files before submitting
a results PR. Local task folders under `results/` can contain private traces. Stage only
the verified files and the dashboard.

```sh
for file in report.json manifest.json runs.jsonl summary.md SHA256SUMS; do
  git add -f -- "results/$RUN_ID-1/$file"
done
git add -- docs/index.html
git diff --cached --stat
```

After review and merge into `main`, Pages verifies the committed output and publishes
only the static dashboard. Historical run links lead back to Actions and the raw files
stay in Git. The bundled [V4/V5 comparison](../findings/v4-v5/README.md),
[resource study](../findings/v4-live-checks/RESOURCES.md) and
[listener study](../findings/v4-listener-lifecycle/README.md) are local measurements
with their own recorded sources. They are separate from hosted results.
