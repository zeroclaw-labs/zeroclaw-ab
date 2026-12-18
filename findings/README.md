# Findings

Each folder here is one study: its question, setup, results, specs, per-run results and trace
archives. This page indexes them. It lists every decision the studies informed, every run
session, including the ones not published, and the fixed-token measurements over time. Times
are UTC.

| Study | Measured | Question |
|---|---|---|
| [2026-12-tool-sets](2026-12-tool-sets/) | 2026-12-07 | Does a smaller tool set save tokens, and how much of shell only's prompt is the built-in guide? |
| [2026-12-builtin-guide](2026-12-builtin-guide/) | 2026-12-09 | Does the built-in `zeroclaw-docs` guide help shell-only agents? |
| [2026-12-guide-rewrite](2026-12-guide-rewrite/) | 2026-12-10 and 11 | Does a rewritten guide fix what the first test found, and does the guide help once a shell-tool bug is worked around? |
| [2026-12-trace-log](2026-12-trace-log/) | 2026-12-10 | What does the runtime trace log cost? No model involved. |
| [2026-12-telegram-channel](2026-12-telegram-channel/) | 2026-12-12 | Does the telegram plugin behave like the built-in Telegram channel, and what does it cost? No model involved. |
| [V4 and V5 live switching](v4-v5/) | 2026-12-13 UTC | Do live model changes need the registry, and what do size, memory and timings show? |
| [V4 live checks](v4-live-checks/) | 2026-12-15 | How much do policy, peer, route and listener checks cost during reads and edits? |
| [V4 listener lifecycle](v4-listener-lifecycle/) | 2026-12-16 | Can one bot start and stop with other polls, agent streams and approvals still active? |

## Decisions

| Date | Decision | Evidence | Where it landed |
|---|---|---|---|
| 2026-12-08 | Add a `builtin_skills` setting, so an agent can leave the built-in guide out of its prompt. | [Tool sets](2026-12-tool-sets/): the guide was 1,444 of shell only's 2,246 fixed tokens; without it, gpt-6.2-sol used 27% fewer input tokens per coding task. | [PR #13151], merged 2026-12-10 |
| 2026-12-09 | Default `builtin_skills` to off. | [Built-in guide](2026-12-builtin-guide/): without the guide, agents on all three models used 55% to 84% fewer input tokens over all 27 task pairs, with pass rates within noise. | [#13197], [PR #13203], merged 2026-12-11 |
| 2026-12-09 | Fix `config schema --path`, which printed the whole 2 MB schema whatever the path. | [Built-in guide](2026-12-builtin-guide/): 11 of 12 gpt-6.2-sol runs with the guide inlined made that call. | [#13192], fixed by [PR #13218], merged 2026-12-10 |
| 2026-12-09 | Report Qwen3.8-27B as the local model and stop the Saluki session. | Qwen already covered the local-model case. No Saluki results were reported. | [2026-12-builtin-guide](2026-12-builtin-guide/) |
| 2026-12-10 | Rewrite the guide: read this installation's values before the schema, and say where an agent's settings live. | [Guide rewrite](2026-12-guide-rewrite/) control: on the same build, the new text used 55% fewer input tokens on gpt-6.2-sol and 53% fewer on Qwen, on the ZeroClaw tasks. | [PR #13260], open |
| 2026-12-11 | Report the shell-tool bug that sends an agent's own `zeroclaw` commands to `~/.zeroclaw`. | [Guide rewrite](2026-12-guide-rewrite/): runs that reached their own config passed 169 of 184, and runs that never did passed 21 of 44. With the bug worked around, Qwen passed all 36 runs. | [#13259], open |
| 2026-12-11 | Rework how the telegram plugin receives: one long poll left open between calls, and nothing waited for inside a call. | [Telegram channel](2026-12-telegram-channel/), earlier sessions that are not published: the first plugin build answered a text in 664 ms against the built-in channel's 110 ms, and matched it in 24 of 38 conversations. | [zeroclaw-plugins PR #195], open |
| 2026-12-12 | Propose that the host poll a channel plugin when one of its HTTP requests is answered. | [Telegram channel](2026-12-telegram-channel/): on master the first request a message causes came 199 ms after it, against 1 ms for the built-in channel. With the change it came after 2 ms, and a text was answered in 106 ms against 103 ms. | [#13284], open |
| 2026-12-16 | Propose retaining channel state after the last listener stops. | [64-agent medians](v4-listener-lifecycle/results/empty/summary.md) show 185 ms to the next poll with state retained and 352 ms with teardown. Teardown reduced descriptors without lowering measured footprint. | [ZeroClaw #13435](https://github.com/zeroclaw-labs/zeroclaw/pull/13435), draft |

### Open questions

- Once [#13259] is fixed, should agents that administer ZeroClaw turn the guide back on? With the
  bug worked around, the inlined guide halved the tokens agents spent finding an answer, but
  whole runs showed no clear gain ([guide rewrite](2026-12-guide-rewrite/)).
- Shell-only agents can't write files with `>` or `tee` under the default command policy
  ([#13154]). On the answer-file tasks, that decides more pass rates than the guide does.
- claude-opus-5-5 hasn't been run since the guide rewrite.
- The channel benchmark has only run on loopback. The telegram plugin opens a connection for
  every request, 296 against the built-in channel's 134 in one session, and nothing here says
  what that costs over a real link ([Telegram channel](2026-12-telegram-channel/)).
- Does a model answer differently when a received file is described the way the plugin
  describes it? The scripted model can't say.

## Every run session

Sessions from 2026-12-08 on are zcab sessions, named `<spec>-<start time>`. Each folder links its
specs, per-run results and traces. Sessions marked "not published" are kept on the test machine
and aren't in this repository.

| Started | Session | Model | Arms | Tasks × rounds | Runs | Status |
|---|---|---|---|---|---|---|
| 2026-12-07 | pre-zcab bench, cloud | gpt-6.2-sol | `all`, `shell`, `shell_noguide` | 6 × 2 | 36 | [Tool sets](2026-12-tool-sets/) |
| 2026-12-07 | pre-zcab bench, local | Qwen3.8-27B | `all`, `shell`, `shell_noguide` | 6 × 2 | 36 | [Tool sets](2026-12-tool-sets/) |
| 2026-12-07 | pre-zcab smoke runs | both | the same | 1 session each | | Not published: a harness check |
| 2026-12-08 21:06 | `selftest-20261208T210643Z` | stub, no model | `full`, `shell_only` | t3 × 1 | 2 | Not published: zcab's own check |
| 2026-12-08 23:59 | `guide-qwen-20261208T235938Z` | Qwen3.8-27B | `inline`, `none`, `on_demand` | t7, t9 × 1 | 6 | Not published: smoke test |
| 2026-12-09 00:23 | `guide-sol-20261209T002336Z` | gpt-6.2-sol | `inline`, `none`, `on_demand` | 9 × 3 | 81 | [Built-in guide](2026-12-builtin-guide/) |
| 2026-12-09 00:23 | `guide-qwen-20261209T002336Z` | Qwen3.8-27B | `inline`, `none`, `on_demand` | 9 × 3 | 81 | [Built-in guide](2026-12-builtin-guide/) |
| 2026-12-09 04:05 | `guide-saluki-20261209T040525Z` | Saluki 27B | `inline`, `none`, `on_demand` | 9 × 3 | 23 of 81 | Not published: stopped, see Decisions |
| 2026-12-09 07:18 | `guide-opus-20261209T071805Z` | claude-opus-5-5 | `inline`, `none`, `on_demand` | t7, t9 × 1 | 6 | Not published: smoke test |
| 2026-12-09 07:21 | `guide-opus-20261209T072149Z` | claude-opus-5-5 | `inline`, `none`, `on_demand` | t9 × 1 | 3 | Not published: smoke test |
| 2026-12-09 07:23 | `guide-opus-20261209T072327Z` | claude-opus-5-5 | `inline`, `none`, `on_demand` | 9 × 3 | 81 | [Built-in guide](2026-12-builtin-guide/) |
| 2026-12-10 16:20 | `authfail-guide2-sol-20261210T162043Z` | gpt-6.2-sol | `inline`, `none`, `on_demand` | 9 × 3 | 81 | Not published: every run failed because the Codex login had expired; rerun at 20:05 |
| 2026-12-10 16:20 | `guide2-qwen-20261210T162043Z` | Qwen3.8-27B | `inline`, `none`, `on_demand` | 9 × 3 | 81 | [Guide rewrite](2026-12-guide-rewrite/) |
| 2026-12-10 20:05 | `guide2-sol-20261210T200529Z` | gpt-6.2-sol | `inline`, `none`, `on_demand` | 9 × 3 | 81 | [Guide rewrite](2026-12-guide-rewrite/) |
| 2026-12-10 21:31 | `guidectl-sol-20261210T213139Z` | gpt-6.2-sol | `old_text`, `new_text` | 4 × 3 | 24 | [Guide rewrite](2026-12-guide-rewrite/), control |
| 2026-12-10 21:31 | `guidectl-qwen-20261210T213139Z` | Qwen3.8-27B | `old_text`, `new_text` | 4 × 3 | 24 | [Guide rewrite](2026-12-guide-rewrite/), control |
| 2026-12-11 00:58 | `guidefix-sol-20261211T005846Z` | gpt-6.2-sol | `inline`, `none`, `on_demand` | 4 × 3 | 36 | [Guide rewrite](2026-12-guide-rewrite/), shell-tool bug worked around |
| 2026-12-11 00:58 | `guidefix-qwen-20261211T005846Z` | Qwen3.8-27B | `inline`, `none`, `on_demand` | 4 × 3 | 36 | [Guide rewrite](2026-12-guide-rewrite/), shell-tool bug worked around |
| 2026-12-10 19:35 | `telegram-builtin-vs-plugin-20261210T193514Z` | scripted, no model | `builtin`, `plugin` | 1 × 1 | 2 | Not published: smoke test |
| 2026-12-10 19:36 | `telegram-builtin-vs-plugin-20261210T193647Z` | scripted, no model | `builtin`, `plugin` | 38 × 1 | 76 | Not published: the first plugin build, and the benchmark was corrected afterwards |
| 2026-12-11 02:56 | `telegram-master-20261211T025655Z` | scripted, no model | `builtin`, `plugin` | 38 × 1 | 76 | Not published: the first plugin build |
| 2026-12-11 03:25 | `telegram-3arm-20261211T032541Z` | scripted, no model | `builtin`, `plugin_before`, `plugin_longpoll` | 38 × 1 | 114 | Not published: two plugin builds compared while the long poll was written |
| 2026-12-11 04:09 | `telegram-r4-20261211T040932Z` | scripted, no model | `builtin`, `plugin`, `plugin_wake` | 38 × 1 | stopped | Not published: stopped during the first round |
| 2026-12-11 04:11 | `trace-probe-20261211T041118Z` | scripted, no model | `builtin`, `plugin`, `plugin_wake` | 1 × 1 | 3 | Not published: a probe of one scenario |
| 2026-12-11 04:16 | `telegram-r5-20261211T041659Z` | scripted, no model | `builtin`, `plugin`, `plugin_wake` | 38 × 1 | 114 | Not published: an earlier plugin build and the first version of the listener change |
| 2026-12-11 04:48 | `telegram-r6-20261211T044822Z` | scripted, no model | `builtin`, `plugin`, `plugin_wake` | 38 × 1 | 114 | Not published: an earlier plugin build that waited inside a call, and an earlier listener change |
| 2026-12-11 23:27 | `mac-smoke-20261211T232728Z` | scripted, no model | `builtin`, `plugin` | 3 × 1 | 6 | Not published: a check that the benchmark runs on macOS, with the v0.9.0 release binary |
| 2026-12-11 23:55 | `telegram-r7-smoke-20261211T235545Z` | scripted, no model | `builtin`, `plugin`, `plugin_early_poll` | 3 × 1 | 9 | Not published: smoke test |
| 2026-12-12 00:13 | `telegram-r7-smoke2-20261212T001342Z` | scripted, no model | `builtin`, `plugin`, `plugin_early_poll` | 5 × 1 | 15 | Not published: smoke test |
| 2026-12-12 00:18 | `telegram-r7pre-20261212T001829Z` | scripted, no model | `builtin`, `plugin`, `plugin_early_poll` | 38 × 1 | 114 | Not published: one round on the plugin build before the last |
| 2026-12-12 00:47 | `telegram-20261212T004732Z` | scripted, no model | `builtin`, `plugin`, `plugin_early_poll` | 38 × 3 | 342 | [Telegram channel](2026-12-telegram-channel/) |

The "4 × 3" sessions ran only the ZeroClaw tasks, t6 to t9. The sessions with a scripted model
are channel benchmark sessions, and their "tasks" are scenarios.

### Model switch sessions

All times below are UTC on December 13, 2026. These local runs use the [V4 and V5 study](v4-v5/)'s arm names.
The pilots were for fixture validation and are excluded from the reported measurements.

| Started | Session | Arms or cases | Runs | Evidence or exclusion |
| --- | --- | --- | ---: | --- |
| 21:27 | dry | 3 layouts × 3 model counts | 9 | Debug builds, storage only |
| 21:28 | dry2 | Same | 9 | Debug storage repeat |
| 21:28 | dry3 | Same | 9 | Debug storage repeat |
| 21:34 | dry1 | Mixed builds | 0 complete | Fixture expected a stream from a non-streaming request |
| 21:34 | dry2 | source | 0 complete | Confirmed wire mismatch |
| 21:35 | dry3 | Mixed builds | 0 complete | Probe confused prompt and status request IDs |
| 21:36 | dry4 | Four main arms, shared, source | 6 | Mixed debug and release binaries |
| 21:36 | profile-length | shared, v4_live, v4 | 3 | Prompt history check on mixed binaries |
| 21:38 | trace-smoke-20261213T213827Z | v4, v5_live | 4 | Validate startup and load on mixed binaries |
| 21:38 | smoke-final | Four main arms, shared, source | 6 | Layout and socket instrumentation check |
| 21:43 | pilot-release-v4 | v4, v4_live, v4_repeat | 3 | Concurrent compilation |
| 21:53 | file-sizes | 3 layouts × 3 model counts | 9 | Release storage check before timing |
| 21:54 | pilot-timeouts | v4, v5 | 2 | All settings under the stream idle floor |
| 21:54 | pilot-stream-policy | v4, v5 | 2 | Verify different stream policies |
| 22:00 | pilot-matched | Four main arms and shared | 5 | Concurrent compilation, idle socket reset at teardown |
| 22:05 | pilot-source | source | 1 | Contributor smoke test during compilation |
| 22:13 | pilot-transport | transport | 1 | Verify pre-registry layout |
| 22:18 | pilot-pair | proto, transport | 2 | Concurrent compilation |
| 22:25 | smoke-base | source_base | 1 | Last binary smoke test |
| 22:25 | aa | v4, v4_repeat | 8 | [Initial repeatability check](v4-v5/data/aa.jsonl) during cooldown |
| 22:28 | turns | All ten arms × 10 rounds | 100 | [Main request and switch timings](v4-v5/data/turns.jsonl) |
| 22:38 | timeouts | Six arms × 6 rounds | 36 | [Different timeouts](v4-v5/data/timeouts.jsonl) |
| 22:42 | profiles | 9 config cases × 21 reads | 189 | [Storage and read times](v4-v5/data/profiles.json) |
| 22:42 | profile-switch-cli-20261213T224248Z | Nine arms × 2 log sizes × 9 rounds | 162 | [CLI start, 12 measured calls per run](v4-v5/data/startup/summary.md) |
| 22:43 | profile-switch-load-20261213T224331Z | Four arms × 4 rounds | 16 | [300 local health requests per run](v4-v5/data/load/summary.md) |
| 22:49 | memory | Four arms × 4 rounds | 16 | [500 edits per daemon](v4-v5/data/memory.jsonl) |
| 22:53 | timeouts-live | Both live builds × 4 rounds | 8 | [Different timeouts on the live builds](v4-v5/data/timeouts-live.jsonl) |
| 23:00 | memory-writes | V4 and V4 live × 4 rounds | 8 | [500 edits without further prompts](v4-v5/data/memory-writes.jsonl) |
| 23:02 | memory-turns | V4 and V4 live × 4 rounds | 8 | [21 pairs of turns without edits](v4-v5/data/memory-turns.jsonl) |

### V4 live checks

These model-free sessions use local Rust executables. The raw JSONL files contain the measurement traces. No conversations or service credentials are involved.

| Started UTC | Session | Processes | Result |
| --- | --- | ---: | --- |
| 2026-12-15 18:47 | Stock fixture smoke | 3 | Superseded by paired measurements |
| 2026-12-15 18:51 | Experimental fixture smoke | 3 | Superseded by paired measurements |
| 2026-12-15 18:51 | Release checks | 108 measured | [Paired measures](v4-live-checks/data/summary.md) |
| 2026-12-15 18:53 | Listener ownership | 108 measured | [Tokio simulation](v4-live-checks/listener-data/summary.md) |
| 2026-12-15 18:59 | Initial concurrency smoke | 1 | Verified the two-lock reader |
| 2026-12-15 19:00 | Two-lock concurrency pilot | 72 | Superseded by simultaneous comparison including a sibling alias |
| 2026-12-15 19:05 | Single publication smoke and pilot | 1 + 192 | Superseded by the final run including short guard lifetimes |
| 2026-12-15 19:09 | Concurrent checks and publication | 300 | [Five arms](v4-live-checks/race-data/summary.md) |
| 2026-12-16 03:30–03:42 | Daemon harness smoke tests | 6 | Debug runs checked listeners, sessions, concurrent turns and file observation. Excluded from release timings. |
| 2026-12-16 03:34 | Requested heap at 1, 16 and 64 agents and aliases | 72 | [Paired allocation differences](v4-live-checks/heap-data/summary.md) |
| 2026-12-16 03:42 | Combined draft release daemon | 30 | [Process resources](v4-live-checks/daemon-data/summary.md) |

### V4 listener lifecycle

Local fixtures only. The JSONL files are the event traces. No external model or production service was used.

| Session | Processes | Evidence |
| --- | ---: | --- |
| Initial development probes | Multiple | Excluded from benchmark data. These isolated the CLI’s file-only save, global RPC cancellation, first-listener readiness, legacy name resolution and harness checks. |
| Matched RPC | 108 | [One to 64 agents, zero to two siblings](v4-listener-lifecycle/results/rpc/summary.md) |
| Single-change batch and CLI | 24 | [Batch](v4-listener-lifecycle/results/batch/summary.md) and [CLI](v4-listener-lifecycle/results/cli/summary.md) |
| Wider listener set | 16 | [16 or 64 bots when enabled](v4-listener-lifecycle/results/many/summary.md) |
| Repeated activation | 2 | [20 full cycles each](v4-listener-lifecycle/results/soak/summary.md) |
| Recovery and held approvals | 3 | [Failure recovery](v4-listener-lifecycle/results/recovery.txt) and [approval with model changes](v4-listener-lifecycle/results/approval.txt) |
| Retain or rebuild after the last stop | 72 | [Matched cost of the two strategies](v4-listener-lifecycle/results/empty/summary.md) |
| Teardown experiment | 4 | [10 cycles from empty](v4-listener-lifecycle/results/empty-soak/summary.md), [recovery](v4-listener-lifecycle/results/empty/recovery.txt) and [approval](v4-listener-lifecycle/results/empty/approval.txt) |
| Slack polling adapter | 1 test process | [Three loopback cycles in the Rust test profile](v4-listener-lifecycle/results/slack.txt) |

## Fixed tokens per call

Tool definitions plus system prompt in the first request of a turn, captured against a stub
model and counted with o200k. These figures are fixed costs, paid again on every model call.

| Setup | 2026-12-06, [PR #13151]'s change | [PR #13203], master's guide | [PR #13260], rewritten guide |
|---|---|---|---|
| Full, no built-in skills | | 11,883 | 11,887 |
| Full, guide on demand | 12,148 | 12,152 | 12,134 |
| Minimal, no built-in skills | 2,899 | 2,898 | 2,902 |
| Minimal, guide inlined | 4,340 | 4,344 | 3,745 |
| Shell only, no built-in skills | 805 | 804 | 803 |
| Shell only, guide on demand | 1,071 | 1,075 | 1,051 |
| Shell only, guide inlined | 2,246 | 2,250 | 1,646 |

Until [PR #13203], the default was the guide on demand for the full tool set and inlined for
the others; since then it's no built-in skills. The [PR #13260] column was measured at its head,
`c66c2a47d3`, on master `23d4bbf035`.

## Adding a study

- Give every session a row in [Every run session](#every-run-session), even if it's a smoke
  test or gets thrown away. Say why it wasn't published.
- When a result changes what ZeroClaw does, add a row to [Decisions](#decisions) that links the
  study and the issue or pull request.
- In the study's folder, keep the specs, per-run results, zcab's reports, the analysis and one
  trace archive per session with a `SHA256SUMS` file. Scan the extracted archives for secrets
  and personal data before committing.

[PR #13151]: https://github.com/zeroclaw-labs/zeroclaw/pull/13151
[PR #13203]: https://github.com/zeroclaw-labs/zeroclaw/pull/13203
[PR #13218]: https://github.com/zeroclaw-labs/zeroclaw/pull/13218
[PR #13260]: https://github.com/zeroclaw-labs/zeroclaw/pull/13260
[#13154]: https://github.com/zeroclaw-labs/zeroclaw/issues/13154
[#13192]: https://github.com/zeroclaw-labs/zeroclaw/issues/13192
[#13197]: https://github.com/zeroclaw-labs/zeroclaw/issues/13197
[#13259]: https://github.com/zeroclaw-labs/zeroclaw/issues/13259
[#13284]: https://github.com/zeroclaw-labs/zeroclaw/issues/13284
[zeroclaw-plugins PR #195]: https://github.com/zeroclaw-labs/zeroclaw-plugins/pull/195
