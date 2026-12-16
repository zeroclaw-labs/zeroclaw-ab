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
| 2026-12-16 | Propose retaining channel state after the last listener stops. | [64-agent medians](v4-listener-lifecycle/results/empty/summary.md) show 185 ms to the next poll with state retained and 352 ms with teardown. Teardown reduced descriptors without lowering measured footprint. | [ZeroClaw #13435](https://github.com/zeroclaw-labs/zeroclaw/pull/13435), draft |

### Open questions

- Once [#13259] is fixed, should agents that administer ZeroClaw turn the guide back on? With the
  bug worked around, the inlined guide halved the tokens agents spent finding an answer, but
  whole runs showed no clear gain ([guide rewrite](2026-12-guide-rewrite/)).
- Shell-only agents can't write files with `>` or `tee` under the default command policy
  ([#13154]). On the answer-file tasks, that decides more pass rates than the guide does.
- claude-opus-5-5 hasn't been run since the guide rewrite.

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

The "4 × 3" sessions ran only the ZeroClaw tasks, t6 to t9.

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
