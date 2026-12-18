# Live Telegram listener changes during RPC turns

The [V4 listener drafts](https://github.com/zeroclaw-labs/zeroclaw/issues/13258) completed 376 listener changes across 76 candidate processes holding 1,774 agent turns. The fixture verified 644 post-edit replies and observed no overlapping long polls. In the matched controls all 68 RPC and batch cases interrupted a prompt. Six CLI controls only saved the file.

[Interactive comparison](results/comparison.html) · [RPC timing](results/rpc/summary.md) · [CLI](results/cli/summary.md) · [Batch](results/batch/summary.md) · [64 bots](results/many/summary.md) · [20 cycles](results/soak/summary.md)

![Median RPC timings and the last-listener resource study](results/overview.svg)

| Main RPC study | Median | p95 |
| --- | ---: | ---: |
| First bot from an empty installation | 419.76 ms | 615.03 ms |
| Subsequent start | 168.78 ms | 194.18 ms |
| Stop to observed poll closure | 39.83 ms | 54.52 ms |
| Reply after a change | 11.34 ms | 17.32 ms |

The release binary grew by 49,984 bytes (0.17%). With 64 active agents, median physical footprint before editing was 275.42 MiB on the control and 275.46 MiB on the candidate. Pre-edit batch medians were 92.15 and 93.60 ms respectively. Each arm includes both initial states and three listener counts. These are descriptive results on one Apple M2 Pro.

The candidate at [#13435](https://github.com/zeroclaw-labs/zeroclaw/pull/13435) keeps initialized contexts after removing its final bot. In the 64-agent, initially empty case the measured footprint was about 66 MiB higher after two cycles, with up to 257 more open descriptors than before first activation. This motivated a separate resource-reclamation comparison. With a sibling still active, the 20-cycle runs returned to the original descriptor counts and ended about 5 MiB above the initial footprint. These results do not establish long-term leak freedom.

[Recovery](results/recovery.txt) covers an incorrect bot identity and failed first poll. The [approval probe](results/approval.txt) toggles the first and last listener while an agent is streaming and another is waiting for a tool. Both the same-endpoint and separate-endpoint model switches completed. The Telegram measurements do not predict Slack network times.

## Decision on the last listener

Keep the dispatcher in [#13435](https://github.com/zeroclaw-labs/zeroclaw/pull/13435). The [second study](results/empty/summary.md) compared retaining it with a full teardown in 36 more matched pairs. Both builds completed 144 edits per arm across 972 held RPC turns each. The table shows medians for the retained draft and the teardown experiment in that order. Resource changes use the same held streams before activation and after two complete cycles from zero. The restart rows include both initial states.

| Agents | Restart to live poll, ms | Extra open descriptors | Extra physical footprint, MiB | CPU for four edits, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 168 → 178 | 6 → 3 | 3.20 → 3.48 | 378 → 386 |
| 16 | 178 → 215 | 66 → 33 | 12.27 → 15.86 | 431 → 491 |
| 64 | 185 → 352 | 257 → 126 | 66.17 → 69.22 | 654 → 888 |

Teardown freed some descriptors. It cost more CPU, delayed the next activation and showed no physical footprint savings at the sampled interval. This is a short-run observation. With only three processes per initially empty group it does not predict long-term memory use.

Code review also found that rebuilding the channel runtime would replace volatile histories, model selections and policy counters. A saved but unready first bot could block a different bot on the next start. The experiment checks recovery **after** a corrective disable. The next resource optimization should isolate disposable handles, retain agent state and test independent recovery. These are review findings separate from the RPC continuity measurements.

The [extra 10-cycle run](results/empty-soak/summary.md), [recovery](results/empty/recovery.txt) and [held approval](results/empty/approval.txt) are for the rejected variant only. Download the directory and open [comparison.html](results/comparison.html) locally for the interactive view. Run `python3 -B findings/v4-listener-lifecycle/viewer.py` to regenerate both views.

The raw process record also measures daemon shutdown after releasing mock resources.
The harness marks a forced kill separately. An intentional exit happens after all
continuity assertions. The public-network behavior of Telegram and Slack is outside
the experiment.

Can an operator enable or disable one preconfigured Telegram alias while another listener keeps polling and each session finishes its current turn? This is a release-daemon benchmark for [ZeroClaw #13258](https://github.com/zeroclaw-labs/zeroclaw/issues/13258). The sampler reads the daemon process counters through the macOS SDK.

## Run matched binaries

The main inputs are the original V4 draft set and that same source with the listener
layers and the supervised CLI change. The third tree is a rejected teardown experiment
for isolated synthetic tests only. None is a release tag. Use the revisions in
[source.json](source.json). The script requires a trusted local ZeroClaw clone with
the pinned commits. It writes Git objects through a disposable index and leaves
your working files alone.

```sh
P=findings/v4-listener-lifecycle
python3 -B "$P/recreate.py" "$ZEROCLAW_REPO"
```

For each printed tree, use `git archive` to extract it in a separate clean directory.
Run the same command in each directory with Rust 1.98.0 and the workspace release profile.

```sh
env CARGO_INCREMENTAL=0 cargo +1.98.0 build --locked --release -j 5 -p zeroclaw --bin zeroclaw --no-default-features --features agent-runtime,gateway,channel-filesystem,channel-telegram,channel-slack
```

Set `CONTROL` and `CANDIDATE` to those two binaries and `OUT` to a fresh output
directory. The paired driver alternates the binary run first for each combination
and shuffles the order of the cases using a recorded seed. Each process starts
with a separate temporary home. It measures process shutdown after releasing
the fixtures and refuses a forced kill.

```sh
python3 -B "$P/compare.py" "$CONTROL" "$CANDIDATE" "$OUT/rpc"
python3 -B "$P/paired_report.py" "$OUT/rpc"
for writer in cli batch; do
  python3 -B "$P/compare.py" "$CONTROL" "$CANDIDATE" "$OUT/$writer" \
    --writer "$writer" --agents 2 --siblings 2 --idle 1
done
python3 -B "$P/compare.py" "$CONTROL" "$CANDIDATE" "$OUT/many" \
  --agents 1 64 --siblings 15 63 --rounds 1
python3 -B "$P/probe.py" "$CANDIDATE" "$OUT/soak" --agents 16 --siblings 1 \
  --initial both --cycles 20 --rounds 1 --settle .25 --delivery
python3 -B "$P/recovery.py" "$CANDIDATE"
python3 -B "$P/approval.py" "$CANDIDATE" "$ZEROCLAW_CANDIDATE_SOURCE"
```

The second comparison uses the listener candidate as its control. Set `TEARDOWN`
to a release build of the experimental tree. Keep the experiment isolated from
real agents. The patch is included solely to reproduce the costs of destroying
the channel dispatcher. The cleanup did not go into a ZeroClaw implementation PR.

```sh
python3 -B "$P/compare.py" "$CANDIDATE" "$TEARDOWN" "$OUT/empty" \
  --agents 1 16 64 --siblings 0 1 --rounds 3 --cycles 2 --batches 2 --idle 1 --writer rpc
python3 -B "$P/idle_report.py" "$OUT/empty"
python3 -B "$P/probe.py" "$TEARDOWN" "$OUT/empty-soak" --agents 16 --siblings 0 \
  --initial off --cycles 10 --batches 1 --idle 1 --settle .25 --rounds 1 --delivery
python3 -B "$P/recovery.py" "$TEARDOWN"
python3 -B "$P/approval.py" "$TEARDOWN" "$ZEROCLAW_TEARDOWN_SOURCE"
```

The [Slack smoke test](results/slack.txt) ran separately with the Rust test profile
at the pinned listener head. Median first inbound delivery was 3.13 seconds including
the adapter's polling interval. It checks three local receive and stop cycles.
It does not measure an external Slack workspace or the release daemon.

The recovery check deliberately holds an unready first listener through its
30-second timeout. It verifies wrong identity refusal, corrective disable,
successful reactivation, repeated values, exact poll identity and the original
agent session. The approval check imports the trusted V4 provider-switch fixture
from the extracted candidate tree. It keeps a synthetic file write waiting for
approval and another agent streaming across first enable and last disable.

## Individual runs

Use macOS, clang with the macOS SDK, Python 3.11+, and trusted ZeroClaw binaries with the same features and build profile. Include `agent-runtime,gateway,channel-telegram`. The control and candidate must have the same version of unrelated runtime work. Provide an empty output parent in `OUT` and paths to the binaries in `CONTROL` and `CANDIDATE`. Run from the benchmark repository root.

```sh
P=findings/v4-listener-lifecycle
python3 -B "$P/probe.py" "$CONTROL" "$OUT/control" --control \
  --agents 1 16 64 --siblings 0 1 2 --initial both --rounds 3 \
  --cycles 2 --batches 3 --idle 2 --settle .25 --delivery --writer rpc
python3 -B "$P/probe.py" "$CANDIDATE" "$OUT/candidate" \
  --agents 1 16 64 --siblings 0 1 2 --initial both --rounds 3 \
  --cycles 2 --batches 3 --idle 2 --settle .25 --delivery --writer rpc
python3 -B "$P/summarize.py" "$OUT/control" > "$OUT/control/summary.md"
python3 -B "$P/summarize.py" "$OUT/candidate" > "$OUT/candidate/summary.md"
python3 -B -m unittest discover -s tests -p test_listener_lifecycle.py
```

For a short smoke check, use `--agents 2 --siblings 0 1 2 --initial off --rounds 1 --idle .2 --delivery`. For each additional writer use a fresh output folder and replace `--writer rpc` with `--writer batch` or `--writer cli`. The batch path sends a single change through `config/set-many`. The CLI path uses a Boolean positional value with `config set --no-interactive --json`. Comparing these separately keeps process launch time out of the RPC measurement.

The harness creates a fresh home, V4 config, local SQLite state and Unix socket for every run. Both the model and Bot API endpoints are synthetic numeric loopback services. No real credential or external service is needed. Run the paired arms in alternating order on an idle machine. Avoid simultaneous compilations or other benchmarks.

## What the probe verifies

- The target is `channels.telegram.bot0.enabled`. Every alias already has a synthetic token, API endpoint and explicit agent binding. A count of two siblings means three bots while the target is enabled. The zero-sibling case tests crossing between no active listeners and one active listener. Each cycle returns to its initial state.
- The daemon must use the original Unix connection and RPC sessions. The provider holds a streaming reply for every agent until all transitions complete. Each held turn must then finish exactly once. A further batch verifies session usability and the total provider request count.
- The test requires one published revision per edit, the expected value in the V4 file and an `applied_live` daemon receipt on the exact path and revision. A pending receipt may precede it. A successful write alone cannot pass.
- The mock records identity requests, startup probes, live polls and peer disconnects. A long poll stays open until cancellation or a deliberate update. Disable requires observed peer EOF or reset, followed by a quiet period. A sibling whose held connection closes fails even if it immediately reconnects. Overlapping long polls or probes while a long poll is still active also fail.
- `--delivery` adds one synthetic sender to each configured alias. Before editing and after each transition the fixture injects a local `/model` update on the active target and up to two siblings. It requires a response with the expected model from the same alias to the same sender, plus the next update offset. Sending this command deliberately completes the current Bot API request. Only that completion permits the next poll. A fresh target activation can start a new polling sequence.
- Control mode records an interruption, refusal, queued change or loss of the RPC connection and terminates that cell at the first such event. `saved_only` denotes a successful CLI write with unchanged daemon publication after a two-second observation window. A control that completes the cycle is labeled `control_continued`. Control mode must never be counted as evidence of candidate adoption.

## Reading results

Each process produces one row in `runs.jsonl`. The run manifest contains binary and source hashes, compiler-independent machine metadata, load averages, fixture seed and parameters. `SHA256SUMS` covers both raw files. The report verifies those hashes and rejects incomplete matrices, missing candidate receipts or incorrect provider counts.

Timings use a monotonic clock. The edit starts immediately before submitting the writer request. Writer time ends when the writer returns. Receipt time ends when RPC status confirms the matching acknowledgement, including any polling delay. A poll can start before the caller receives its acknowledgement. Activation time ends at the first held positive-timeout request. Disable time ends at observed peer closure. The optional reply timer starts when the fixture releases a message and ends when it receives the correct Bot API response request. It does not measure a public network round trip.

CPU and memory metrics include only the daemon process. CPU is summed across its threads. RSS and physical footprint overlap. FD counts and resource snapshots after the settle period help identify retained state after a cycle. Idle CPU is sampled before RPC warmup. The high-water mark includes the entire process lifetime to the final sample. The report shows pooled median and nearest-rank p95 where indicated. With few cycles p95 may be the maximum. Inspect raw measurements and rerun with more rounds before setting performance budgets.

This experiment does not cover arbitrary channel creation, owner reassignment, token replacement, live Telegram accounts, or cross-platform behavior. A quiet interval can catch a prompt retry but cannot rule out a much later restart.
