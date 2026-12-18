# What does a live model switch cost on V4 and V5?

[Open the offline comparison](comparison.html) · [Measurements](data/) · [Build revisions](revisions.json)

Measured December 13, 2026 UTC (December 14 JST). This local study informs [RFC #13258](https://github.com/zeroclaw-labs/zeroclaw/issues/13258).

## Recommendation

**Keep the direct V4 switch independent of the registry.** It solves the busy-edit problem with a 16,640-byte increase over the matched V4 control. The V5 alternative provides shared configuration and broader model-policy changes, but a migration does not automatically consolidate duplicated connections. Evaluate that workflow separately. Both [#13283](https://github.com/zeroclaw-labs/zeroclaw/pull/13283) and [#13290](https://github.com/zeroclaw-labs/zeroclaw/pull/13290) are back in draft. The independent V4 implementation is local.

## Matched release builds

| Configuration | Stripped binary | Daemon RSS after turns | Steady RPC save | Research first chunk | Support p95 first chunk | CLI change with Research streaming |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| V4 control | 26.574 MiB | 44.45 MiB | 27.00 ms | 2.02 ms | 2.32 ms | Busy in 3.030 s |
| **V4 with live switching** | **26.590 MiB** | **45.66 MiB** | **26.19 ms** | **2.09 ms** | **2.35 ms** | **Saved in 50.8 ms** |
| V5 registry | 26.956 MiB | 47.23 MiB | 26.67 ms | 2.34 ms | 2.54 ms | Busy in 3.032 s |
| V5 with live switching, migrated | 26.956 MiB | 47.55 MiB | 28.23 ms | 2.45 ms | 2.74 ms | Saved in 51.7 ms |
| Same V5 live binary, one explicit connection | 26.956 MiB | 46.52 MiB | 26.50 ms | 2.23 ms | 2.38 ms | Saved in 49.8 ms |

Times are medians unless indicated. In every live case the old request completed on the old model, the new choice was saved before release of the stream and the next prompt reached the new model. Both matched controls without the handoff refused the edit with `-32002` and left the file and selection on the old model. Support answered after the CLI returned and before the Research stream was released. This sequence does not test scheduling during the write itself. The benchmark ran 100 daemons, 2,400 timed RPC changes, 4,800 measured turns and 100 separate CLI edits under an open stream. Of those CLI edits, 30 succeeded and 70 exercised an expected refusal.

### What the differences mean

- **V4 handoff cost.** Relative to V4, the executable grew 0.060%. The paired median change in loaded RSS was +1.19 MiB (bootstrap 95% interval +0.70 to +1.69). The median change in Research first-chunk time was +0.030 ms (−0.112 to +0.239), within the range of variation in this experiment.
- **V5 versus V4 with live switching.** The migrated V5 executable was 384,208 bytes (+1.38%) larger. Paired median differences were +1.91 MiB loaded RSS (+1.44 to +2.44), +0.38 ms for Research's first chunk (+0.23 to +0.51), and +1.74 ms on the CLI save (−0.02 to +5.10). There was no clear CLI save-time winner. The V5 handoff layer alone changed the final executable by 32 bytes over the registry build. Linker layout and padding can obscure the size of a small addition. V5's daemon became ready in 56.9 ms versus 64.4 ms for V4 live. That difference is also uncertain, with a paired interval of −13.75 to +2.42 ms.
- **Explicit sharing.** The same V5 binary with one shared connection used less memory than the migrated layout. Relative to V4 live the paired difference was +0.77 MiB (+0.41 to +1.30). This comparison also changes the amount of default configuration.
- **Control.** Repeating the same V4 executable in the main rotation gave paired median differences of +0.006 ms for Research's first chunk (−0.166 to +0.125), −0.14 ms for steady RPC edits (−2.69 to +0.88) and +0.08 MiB loaded RSS (−0.27 to +0.30). [Early cooldown check](data/aa.jsonl) · [All timed rounds](data/turns.jsonl)

The steady RPC and held CLI columns use different clients and workloads. CLI timing includes a new process. It ends when the save or refusal returns. It excludes the rest of the held stream. A saved change can be pending adoption until the current turn ends.

### The original stack and the HTTP transport change

| Revision | Binary | Research first chunk | TCP connections for 48 timed POSTs, equal deadlines | TCP connections, distinct deadlines | Busy edit |
| --- | ---: | ---: | ---: | ---: | --- |
| Older source base | 24.971 MiB | 121.07 ms | 48 | 48 | Refused |
| Through #12455 | 25.003 MiB | 122.20 ms | 48 | 48 | Refused |
| Through #12456 | 25.003 MiB | 2.70 ms | 1–2 | 3 | Refused |
| Full original #12453 | 25.559 MiB | 3.09 ms | 1 | 3 | Refused |
| Later V4 control | 26.574 MiB | 2.02 ms | 1–2 | 3 | Refused |
| V5 registry #13283 | 26.956 MiB | 2.34 ms | 1 | 3 | Refused |

NiuBlibing's full original stack was **617,296 bytes (+2.36%)** larger than its older control. The large latency drop was already present at the [#12456](https://github.com/zeroclaw-labs/zeroclaw/pull/12456) transport step, before the connection registry was activated. That step added only 64 bytes over #12455. The paired reduction in first-chunk time was 119.54 ms (117.53 to 121.28). Almost all of it preceded the server receiving the POST. This isolates the effect of the whole layer in this test. The share of time spent in each library or network operation remains unknown.

The later V4 base already contains [#12952](https://github.com/zeroclaw-labs/zeroclaw/pull/12952), which introduced pooled clients on the tested OpenAI Responses path. Across 10 primary rounds, V4, V4 live and #12456 each used two serving sockets once and one in the other nine runs. The V4 repeat used two twice. The full original stack and both V5 registry builds used one in all 10 runs. In the [timeout comparison](data/timeouts.jsonl), each pooled build used exactly three connections on every run and none crossed models. The pre-pooling builds used a fresh connection for each measured request. I would look for specific remaining transport gaps before porting the older layer.

### What centralization buys

| Models | V4 file | Automatic V5 migration | Explicit V5 sharing | Median config read, V4 / migrated / shared |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 346 B | 884 B | 509 B | 20.96 / 20.99 / 20.99 ms |
| 8 | 2,103 B | 6,414 B | 1,860 B | 25.71 / 25.48 / 23.88 ms |
| 32 | 8,127 B | 25,374 B | 6,492 B | 45.61 / 43.69 / 31.92 ms |

At 32 models the same endpoint appeared in 32 V4 profiles and 32 migrated V5 connections. Explicit sharing cut that to one URI field, reduced the complete file by 20.1% relative to V4 and had a 30.0% lower median read time in this small test. The advantage was negligible in a one-model install. [Profile measurements](data/profiles.json)

The practical distinction is ownership of shared connection settings. V4 can repeat a URL and reuse an [external credential reference](https://github.com/zeroclaw-labs/zeroclaw/blob/618a63a1344e2157aa894868359d7c0331064fe0/docs/book/src/providers/configuration.md#L163-L167). A session can also temporarily change the model on a shared profile. For independently persistent defaults using different primary models, the existing V4 selection points at different profiles. The registry lets those model identities share one connection record. Its value depends on how often operators actually reuse and change those settings.

### Stock zeroclaw-ab measurements

With an empty trace log, the median warmed CLI startup was 18.46 ms on V4, 17.94 ms on V4 live, 18.34 ms on V5 and 18.42 ms on V5 live. The V4 repeat was 17.97 ms. The [load run](data/load/summary.md) recorded no failed requests, no dropped events and no failed writes over 4,800 local health requests. Each main build took about 0.2 s per 300-request burst. [Startup report](data/startup/summary.md)

### Memory over 500 edits

Four additional rotations ran 500 alternating changes on each of four builds or configurations, for 8,000 writes. Both agents took one turn at the start and then every 25 changes. The graph in the [offline report](comparison.html) uses all 21 samples per daemon. The table shows selected checkpoints. All numbers are MiB of resident memory.

| Edits | V4 | V4 live | V5 live, migrated | V5 live, shared |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 39.55 | 39.41 | 40.11 | 39.90 |
| 25 | 41.29 | 41.89 | 43.18 | 43.03 |
| 125 | 43.14 | 44.09 | 46.01 | 45.38 |
| 250 | 44.77 | 45.67 | 47.70 | 46.97 |
| 375 | 46.17 | 47.12 | 49.14 | 48.49 |
| 500 | 47.71 | 48.60 | 50.56 | 50.00 |

The V4 live and control medians rose by 4.51 and 4.57 MiB respectively from edit 125 to 500. For the same four rounds, the table below gives the median of paired differences and the full observed range in parentheses. A median of differences can differ from subtracting medians.

| Edits | V4 live minus V4 | Migrated V5 live minus V4 live | Shared V5 live minus V4 live |
| ---: | ---: | ---: | ---: |
| 125 | +0.87 (0.44 to 1.55) | +1.91 (1.28 to 2.69) | +1.44 (0.78 to 1.88) |
| 250 | +0.84 (0.61 to 1.50) | +2.17 (1.27 to 2.73) | +1.52 (0.69 to 1.58) |
| 375 | +1.03 (0.61 to 1.52) | +2.02 (1.27 to 2.62) | +1.36 (0.94 to 1.48) |
| 500 | +0.98 (0.19 to 1.45) | +1.96 (1.23 to 2.77) | +1.33 (1.08 to 1.50) |

There was no clear divergence between the two V4 curves after 125 edits. Memory kept rising in every arm. The [samples](data/memory.jsonl) include the growing conversation and memory retained by the allocator. Four rotations cannot rule out slow drift or a leak common to these builds.

#### Can conversation history explain the growth?

Two further controls each ran four paired rounds on the V4 binaries. Both started with one Research and one Support turn, then sampled memory 20 more times. The table gives median growth from each daemon’s own starting measurement, alongside the final difference between builds paired by round.

| Work after the initial pair | V4 growth | V4 live growth | Final V4 live minus V4, median (range) |
| --- | ---: | ---: | ---: |
| 500 edits and 20 more pairs of turns | +8.09 MiB | +9.14 MiB | +0.98 MiB (+0.19 to +1.45) |
| [500 edits alone](data/memory-writes.jsonl) | +5.00 MiB | +5.84 MiB | +0.81 MiB (+0.72 to +0.97) |
| [20 more pairs alone](data/memory-turns.jsonl) | +3.33 MiB | +2.95 MiB | +0.02 MiB (−0.86 to +0.47) |

Growth persisted without additional prompts. The prompt-only run ended near 42.4 MiB on both builds. These controls match operation counts and differ in elapsed time. They cannot distinguish live allocations from retained pages or time-dependent background work. I would profile allocations on the stock and patched save paths before setting a memory budget for long-running deployments.

### Checks prompted by review

Fable 5.2 and Neon reviewed the plan, the main results and the follow-up measurements. Both recommended keeping the V4 implementation separate and testing the memory gap and connection policies before drawing performance conclusions. Their feedback led to the longer runs above and the [extra timeout runs](data/timeouts-live.jsonl). Both live builds used exactly three connections in each of four runs of 48 timed POSTs when the three profiles used different timeout settings. No connection served two models in those runs.

The Python fixture logged five connection resets while waiting to read a request line. In the serial run logs they preceded the completion records for `v4_live` round 5, `v4_repeat` round 6 and `v5` round 9 in the main run, then `v4` round 3 in each of the mixed and prompt-only memory runs. These are associations by log order. The tracebacks do not establish why the peer closed each socket. None occurred in the distinct-timeout runs. Every measured turn had exactly one observed POST and completed successfully. The harness checked streamed content, target and terminal outcome. No trial was removed for these resets.

## What to keep from the registry proposal

| Work | Recommendation |
| --- | --- |
| Direct agent-default switching | Review the independent V4 implementation. It uses the existing `agents.<alias>.model_provider` property and distinguishes a saved selection from installation by each session. It does not promise live adoption for every config key. |
| [Client construction and stream policies, #12456](https://github.com/zeroclaw-labs/zeroclaw/pull/12456) | Check cases outside #12952’s standard path, including custom headers, TLS and other provider adapters. Measure those cases before porting the fixes. The Responses result here does not justify introducing the whole stack for pooling. |
| [Shared protocols, #12455](https://github.com/zeroclaw-labs/zeroclaw/pull/12455) and [config tooling, #12457](https://github.com/zeroclaw-labs/zeroclaw/pull/12457) | Consider targeted improvements for speech, embeddings, validation and safe edits if a concrete defect calls for them. No independent benefit for those capabilities was measured here. These cumulative PRs would need to be separated first. |
| [Typed connections, #12454](https://github.com/zeroclaw-labs/zeroclaw/pull/12454), [V5 transition, #12448](https://github.com/zeroclaw-labs/zeroclaw/pull/12448), [activation, #12450](https://github.com/zeroclaw-labs/zeroclaw/pull/12450), [ZeroCode, #12452](https://github.com/zeroclaw-labs/zeroclaw/pull/12452) and [dashboard, #12453](https://github.com/zeroclaw-labs/zeroclaw/pull/12453) | Evaluate the migration as a separate proposal for operators managing many models and shared transport settings. Presets, exact model identities, override inheritance and a common editor are real capabilities. The current stack implements them together. |

**Scope correction.** A feature that can be designed for V4 may still require code changes across multiple layers. Some options, such as a new durable per-agent model ID on one shared profile, would add configuration even if old files remain readable. Replacing the released V4 structure warrants an explicit migration path. The schema number and the product release version are different decisions.

## What changed between builds

All eight local binaries were built for Apple Silicon on a 32 GiB M2 Pro running macOS 26.5.2, with Rust 1.98.0 and the same dependency-lock policy. Each uses the upstream size-optimized release profile, fat LTO, one codegen unit, symbol stripping and abort-on-panic. The tested binary includes the agent runtime and gateway. It excludes the separate ZeroCode executable and Web bundle. Each file was measured in bytes, with MiB equal to 1,048,576 bytes.

| Arm | Source | What the comparison isolates |
| --- | --- | --- |
| `v4` | [df0243849a](https://github.com/zeroclaw-labs/zeroclaw/commit/df0243849a40ebf479281244927eee74549d4c1e) | Common upstream control for the maintainer candidates |
| `v4_repeat` | Same executable and hash as `v4` | Variation between two observations of the same code |
| `v4_live` | Local `2554afd18f` | The independent nine-file V4 handoff applied to the common control |
| `v5` | [#13283](https://github.com/zeroclaw-labs/zeroclaw/pull/13283) · `db50b7e45b` | Registry, migration, editor and provider changes on that same control |
| `v5_live` | [#13290](https://github.com/zeroclaw-labs/zeroclaw/pull/13290) · `21d75e1505` | Live-switch layer on the registry |
| `shared` | Same executable and hash as `v5_live` | Explicitly shared chat connection instead of auto-migrated profiles |
| `source_base` | [4b3e1d8466](https://github.com/zeroclaw-labs/zeroclaw/commit/4b3e1d8466afe707c4ada9e8b594cdb78cb09056) | Older merge base of the contributor series |
| `proto` | [#12455](https://github.com/zeroclaw-labs/zeroclaw/pull/12455) · `c387998129` | Cumulative through capability protocols, schema 5 stamp, older profile layout |
| `transport` | [#12456](https://github.com/zeroclaw-labs/zeroclaw/pull/12456) · `f2b66b962f` | Direct child of `proto`, includes the chat transport changes |
| `source` | [NiuBlibing’s #12453](https://github.com/zeroclaw-labs/zeroclaw/pull/12453) · `aa57c766f8` | Original cumulative stack compared with `source_base` |

The independent V4 commit was developed on `618a63a134`. All nine touched files were identical on the chosen common base. The same patch applied without conflicts. Both its stable patch ID and the resulting file contents matched. The V4 and V5 handoffs implement the same operator workflow with different code, so their comparison measures the whole candidate choice. Use `v5` versus `v4` to measure the registry integration without the handoff. The original contributor stack has an older base. Comparing that older binary directly against a newer master would mix in hundreds of unrelated file changes.

## Test design

- **Startup.** The repository’s [trace benchmark](../../README.md#trace-log-benchmark) measured `zeroclaw providers` from a fresh process with warm filesystem caches, reading a V4 fixture with either zero or 200 existing trace rows. Nine rounds of 12 calls per build and log size, including a second copy of the V4 control. A separate load test ran four rounds of 300 back-to-back local health requests per build at log cap 200.
- **Session workload.** The [daemon benchmark](runtime.py) starts a fresh installation for each observation. All three model profiles use one loopback HTTP origin. It runs `config migrate` before timing, using V4 input except for the intentionally shared V5 arm. Readiness runs from process launch through connecting and initializing two RPC clients. Resident memory is sampled from the daemon with `ps` after readiness and after the last normal pair of turns. Snapshots measure resident memory at selected times. Peak memory and allocation lifetimes were outside the test.
- **Steady state.** In each of 10 rounds the ten arms each run once. Two warmup writes precede 24 timed RPC edits to Research’s default. Each edit is followed by one Research turn and one Support turn, in that order. Each turn must send exactly one POST to the expected model and complete successfully. The first-chunk time starts just before sending the prompt and ends at the first client-visible text delta. The local server emits a fixed response with no model compute or added network delay.
- **Busy session.** At the end of each run the provider pauses a real Research response for at least 3.2 seconds. A separate CLI process edits the default. The Support turn must finish during the hold. Support starts after the CLI returns. The test checks disk state, the terminal reply, the model on the next turn, both session IDs and the listener. Live arms must also show matching pending and applied receipts. Refusal and acceptance have different outcomes and are not interchangeable timing samples.
- **Transport.** The fixture counts distinct accepted TCP connections serving measured POSTs, including those established during warmup. A second run varies the three request timeouts (90, 360 and 600 seconds), crossing the 300-second streaming idle floor. Six rounds cover all six selected arms at every position. This checks socket reuse with one origin over HTTP/1.1. No TLS handshake, remote service, token costs or model-quality conclusions follow from this workload.
- **Statistics.** Use the median of per-process medians for repeated operations, and the median across processes for once-per-run measurements. Report pooled p95 separately. Differences and 95% intervals in [the summary](data/runtime.json) use per-round paired differences with the repository’s 5,000-resample bootstrap. The round is the unit of resampling. Rotation balances position. One-minute system load varied between 2.58 and 7.50 during the primary run. The ten rounds and one shared workstation limit precision, especially in the tails. No outlier runs were discarded.
- **Configuration.** [The profile matrix](profile_matrix.py) compares complete files for 1, 8 and 32 chat models with an agent per model. It validates model references, endpoint, request timeout and wire settings. The migrated layout includes additional defaults. The shared example is intentionally chat-only. Each read timing is the median of 21 fresh CLI processes after warmup. Migration time is excluded from read timings.

These runs use trusted local builds and temporary data, with no user credentials or hosted provider. The sandboxed agent-task runner in zeroclaw-ab requires Linux. These are macOS trace and local-daemon tests. They measure latency and correctness of the selected path. Coding-task quality, cloud performance and token efficiency remain untested.

## Reproducing the study

Use the zeroclaw-ab repository at `07560ece` plus the files in this study and Python 3.11 or newer on macOS. The local benchmark invokes each binary directly. Use only builds you trust. The expected layout is `bin/<arm>/zeroclaw` under the repository root. The aliases `v4_repeat` and `shared` reuse existing binaries. [Source manifest](revisions.json)

In a disposable ZeroClaw checkout, fetch all referenced commits. Check out each listed source in turn and build with the exact same command. Copy the output to the corresponding directory in zeroclaw-ab before moving to the next revision. For `v4_live`, start with `df0243849a`, apply the local change from `102bd51a4a` with `git diff --binary 618a63a134 102bd51a4a` piped to `git apply --index` (or run `git apply --index /path/to/v4-live-switch.patch` from the archive), and check that `git write-tree` returns `f2f6867c8ec32afc50c56fe4f147766fccc86e4d`. A copy of the patch accompanies the local evidence archive.

```sh
env RUSTC_WRAPPER= CARGO_INCREMENTAL=0 cargo +1.98.0 build --release --locked \
    --bin zeroclaw -p zeroclaw --no-default-features --features agent-runtime,gateway --jobs 6
```

Stop all builds and let the system settle. Run the following from the zeroclaw-ab root. Use fresh output paths. Allow about 24 minutes on this machine for `run.sh`, excluding compilation. Per-process metadata contains SHA-256 digests, tool versions, UTC start time and one-minute load.

```sh
mkdir -p results
python3 -B -m unittest discover -s tests
python3 -B findings/v4-v5/runtime.py --bin-dir bin --edits 12 --rounds 4 \
    --arms v4 v4_repeat --out results/aa.jsonl
sh findings/v4-v5/run.sh results/comparison
```

The [full workload](run.sh) also uses the [startup](specs/startup.toml) and [load](specs/load.toml) specifications. Pilot runs used for debugging or run during compilation are excluded. During setup the fixture changed from Chat Completions to Responses to require real streaming on every build. The harness also gained a specific test for status reads while a prompt is open. Only complete validated runs of the final workload contribute to the measurements.

To verify the included data and regenerate the offline comparison without a build, run the following from `findings/v4-v5`.

```sh
(cd data && shasum -a 256 -c SHA256SUMS)
(cd traces && shasum -a 256 -c SHA256SUMS)
python3 -B summarize.py data/turns.jsonl | cmp - data/runtime.json
python3 -B visual.py data/runtime.json data/profiles.json data/startup/results.json comparison.html \
    --memory data/memory.jsonl
```

[Session archives](traces/) preserve the synthetic measurements for each included run. The JSONL records contain completed measurements and the outcomes of the harness checks. They omit message bodies, revision identifiers for individual receipts and session transcripts. The two native trace-log runs retain their specifications, process metadata, results and generated reports. [Run index, including excluded pilots](../README.md#model-switch-sessions)
