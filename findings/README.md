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
