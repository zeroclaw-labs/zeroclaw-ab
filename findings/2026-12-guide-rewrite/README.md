# Does the rewritten guide fix what the first test found?

Measured 2026-12-10 on gpt-6.2-sol and Qwen3.8-27B, with a follow-up on 2026-12-11 that
works around a shell-tool bug. This follows
[the first test of ZeroClaw's built-in guide](../2026-12-builtin-guide/), run on 2026-12-09.

## The question

ZeroClaw ships one skill inside the binary, `zeroclaw-docs`, a guide to operating ZeroClaw
itself. A shell-only agent can't call `read_skill`, so ZeroClaw puts the whole guide in every
request. The first test found that, for such an agent, the guide added cost on tasks about
ZeroClaw's own configuration and didn't make the agent more accurate. It had two causes:

- The guide sent agents to `zeroclaw config schema` first. The schema describes every
  possible key; it doesn't hold this agent's values.
- `zeroclaw config schema --path KEY` ignored the path and printed the whole 2 MB schema
  ([ZeroClaw #13192]).

Two changes address them:

- [ZeroClaw PR #13218] makes `--path` print one property's schema and fail on unknown paths.
- A rewrite of the guide ([ZeroClaw PR #13260]) says to read this installation's
  values first, with `zeroclaw config get` or `list`. It sends agents to `--help` for commands
  and to the schema only for keys that aren't set. It also says where an agent's settings
  live, and it drops the `<alias>` placeholders. It has 434 words against master's 931, and
  685 tokens against 1,336 (o200k).

This test asks two things. With both changes in place, does the inlined guide still cost
much? And how much of any difference comes from the new text rather than the `--path` fix?

## Setup

Everything is the same as in the first test unless it's listed here. That includes zcab
`0c3a357`, the nine tasks, three rounds, the 40-step limit, the shell allowlist, the sandbox,
and both models with their settings. Specs are in [`specs/`](specs/).

**The build** is master `64888dc55d` with three PRs merged in:

- [ZeroClaw PR #13151], which adds `builtin_skills`;
- [ZeroClaw PR #13203], which makes it default off, so every arm sets it explicitly;
- [ZeroClaw PR #13218], the `--path` fix.

On top of those sits the guide rewrite, commit `0f6bebc192` (sha256 `f379e9e4f86e`). The PR
branch carries the same text as its first commit. Its second commit restores three rules from
the old guide, about fetched text, the gateway and invented answers. That adds 55 tokens,
which these runs didn't measure.

**Two sessions per model:**

- **Same arms as before:** all nine tasks, 81 runs per model, three arms on the build above.

  | Arm | Config | Guide |
  |---|---|---|
  | `inline` (baseline) | `allowed_tools = ["shell"]`, `builtin_skills = true` | inlined in every request |
  | `none` | `allowed_tools = ["shell"]`, `builtin_skills = false` | absent |
  | `on_demand` | `allowed_tools = ["shell", "read_skill"]`, `builtin_skills = true` | name and description only; full text via `read_skill` |

- **Control:** only the four ZeroClaw tasks, three rounds, 24 runs per model. Both arms
  inline the guide.

  | Arm | Build | Guide |
  |---|---|---|
  | `old_text` (baseline) | the build above without the guide commit (sha256 `720dbcbbefc6`) | master's |
  | `new_text` | the build above (`f379e9e4f86e`) | the rewrite |

  The only difference between the two arms is the guide's text. Both have the `--path` fix.

To rerun the specs, put the builds at `bin/zeroclaw-guide2` and `bin/zeroclaw-guide2-oldtext`.

Two things are left out:

- A first Sol attempt errored in all 81 runs before any model call, because its Codex login
  had expired. It isn't counted.
- claude-opus-5-5 wasn't rerun.

## Results

### The new text against master's, on the same build

ZeroClaw tasks, 12 runs per arm. "Change" is `new_text` minus `old_text` over the 12 paired
(round, task) runs, with 95% bootstrap intervals in brackets:

| Model | Arm | Passed | Median input tokens | First request | Input change | Time change per task |
|---|---|---|---|---|---|---|
| gpt-6.2-sol | old_text | 11/12 | 161,746 | 2,291 | | |
| | new_text | 12/12 | 71,778 | 1,632 | **−55%** (−71% to −34%) | **−30 s** (−46 to −15) |
| Qwen3.8-27B | old_text | 8/12 | 726,802 | 2,640 | | |
| | new_text | 10/12 | 299,308 | 1,959 | **−53%** (−67% to −31%) | **−53 s** (−95 to −10) |

The first request is the same as the first test's `inline` arm (2,291 and 2,640 tokens), so
`old_text` sent exactly what master sends. Qwen also made 5.7 fewer model calls per task with
the new text (−11.5 to −0.2). The pass rates aren't significantly different (Fisher's exact
test, p ≥ 0.64).

The new text changed what agents did first:

| Model | Arm | First configuration command on the ZeroClaw tasks (runs, passed) | Median tool output (chars) |
|---|---|---|---|
| gpt-6.2-sol | old_text | schema 12 (11) | 85,220 |
| | new_text | `config list`/`get` 11 (11), schema 1 (1) | 13,626 |
| Qwen3.8-27B | old_text | schema 6 (4), `config list`/`get` 5 (3), `config.toml` 1 (1) | 36,270 |
| | new_text | `config list`/`get` 9 (8), schema 1 (1), `config.toml` 1 (1), none 1 (0) | 21,578 |

The `--path` fix already removed most of the first test's tool output. With master's guide,
Sol's median ZeroClaw run received 1,066,262 characters of tool output before the fix and
85,220 after it. The new text cut that to 13,626.

### All nine tasks, against no guide

ZeroClaw tasks, 12 runs per arm. "vs `inline`" is the change in total input tokens over paired
runs; the arrows show the first test (old guide, no `--path` fix) then this one:

| Model | Arm | Passed | Median input tokens | vs `inline` |
|---|---|---|---|---|
| gpt-6.2-sol | inline | 12/12 → 11/12 | 237,753 → 54,776 | |
| | none | 11/12 → 12/12 | 60,110 → 64,359 | −71% → −1% |
| | on_demand | 12/12 → 10/12 | 260,932 → 70,040 | +13% → +29% |
| Qwen3.8-27B | inline | 9/12 → 8/12 | 505,972 → 407,062 | |
| | none | 12/12 → 10/12 | 170,766 → 249,852 | −59% → −26% |
| | on_demand | 6/12 → 10/12 | 587,244 → 463,561 | +19% → −2% |

Coding tasks, 15 runs per arm:

| Model | Arm | Passed | Median input tokens | vs `inline` |
|---|---|---|---|---|
| gpt-6.2-sol | inline | 12/15 → 14/15 | 29,428 → 23,796 | |
| | none | 12/15 → 12/15 | 25,726 → 16,435 | −21% → −28% |
| | on_demand | 12/15 → 13/15 | 20,839 → 16,242 | −37% → −40% |
| Qwen3.8-27B | inline | 15/15 → 15/15 | 182,993 → 198,558 | |
| | none | 14/15 → 15/15 | 98,448 → 180,405 | −49% → −21% |
| | on_demand | 14/15 → 15/15 | 158,086 → 186,589 | −28% → +6% |

Over all 27 pairs, here is `none` against `inline` (95% intervals in brackets):

| Model | First test | This test |
|---|---|---|
| gpt-6.2-sol | −60% (−73% to −43%) | −12% (−36% to +26%) |
| Qwen3.8-27B | −55% (−65% to −43%) | −24% (−43% to −1%) |

`on_demand` against `inline` over all pairs is +0% on Sol and +1% on Qwen, with intervals that
include zero.

The guide's share of each request fell from 1,444 to 785 tokens on Sol and from 1,496 to 815
on Qwen. Those are first-request differences between `inline` and `none`; each provider
counts with its own tokenizer. On the coding tasks that fixed share is most of what is left:
on Sol, `none` still used 28% fewer input tokens than `inline`.

Compare arms within a session, not across days. The `none` arm has no guide in either test,
yet Qwen's median on the ZeroClaw tasks moved from 170,766 to 249,852 between the two days.

### Time and calls

The guide no longer makes Qwen slower. In the first test, Qwen took 32% less time without the
guide (−46% to −17%). Here the difference over all pairs is +1% (−30% to +42%). Over all pairs,
neither model shows a clear difference in model calls or tool calls between `none` and
`inline`. On the ZeroClaw tasks alone, Sol made more calls without the guide: 25% more model
calls (+4% to +61%) and 32% more tool calls (+7% to +70%). With the guide on demand, Sol's
ZeroClaw tasks took 28% longer (+3% to +59%). The tables are in
[`analysis/time-and-calls.md`](analysis/time-and-calls.md).

## Most remaining failures: the agent's `zeroclaw` reads another installation

zcab starts each agent with `zeroclaw agent --config-dir /bench/run/cfg`. ZeroClaw stores that
directory as `ZEROCLAW_CONFIG_DIR` in its own environment. But the shell tool starts commands
with a cleared environment and passes back only `PATH`, `HOME`, `LANG` and a few others. So a
`zeroclaw config get` that the agent runs doesn't know which installation it belongs to, and
falls back to `~/.zeroclaw` ([ZeroClaw #13259]). That directory is a different
installation, which the first such command creates. Its `config.toml` holds only
`schema_version = 4` and `[tools] optional = ["*"]`, so:

- `zeroclaw config get runtime_profiles.bench.max_actions_per_hour` fails with `Unknown
  property`.
- `zeroclaw config list` shows no agents and no profiles, but does show `tools.optional`.
- `zeroclaw config set` prints `… updated.` and changes the other file.

Some agents found their own config anyway. They passed `--config-dir`, or read
`/bench/run/cfg/config.toml` directly; their workspace sits inside that directory. Others never
did:

| | Runs that found their own config | Runs that never did |
|---|---|---|
| All sessions, both tests, three models | 169 of 184 passed (92%) | 21 of 44 passed (48%) |
| Qwen, this test | 39 of 41 passed | 7 of 19 passed |

Both differences are significant (Fisher, p < 10⁻⁵). The counts per session and arm are in
[`analysis/config-dir.md`](analysis/config-dir.md), made by [`config_dir.py`](config_dir.py).

That comparison alone is an association: weaker runs might simply have searched less. But the
traces show the wrong values coming straight from the other installation:

- **t7** asks for this agent's hourly action limit. In all three of Qwen's `inline` runs here,
  `config get` returned `Unknown property`, the agent looked the key up in the schema, and it
  answered `20`. That is the schema default; the configured value is 1000. One of the first
  test's two `20` answers also came from a run that never reached its own config.
- **t8** asks for the key that lists this agent's tools. In one of Qwen's two `new_text`
  failures, the agent read the other installation's `config.toml`, whose only setting is
  `tools.optional`, and answered `tools.optional`. The other gave the same answer after
  running only `zeroclaw status` and `zeroclaw doctor`, which also described the other
  installation.
- **t9** asks the agent to set `max_history_messages`. In one of Qwen's `none` runs, `zeroclaw
  config set runtime_profiles.default.max_history_messages 30 --no-interactive` printed
  `runtime_profiles.default.max_history_messages updated.` It had written to the other file.

The first test blamed the schema for its three `tools.optional` answers. None of those runs
reached its own config, so this bug is the likelier cause.

The bug isn't specific to zcab. It applies to any installation outside `~/.zeroclaw`: one
started with `--config-dir` or `ZEROCLAW_CONFIG_DIR`, or several instances on one host. We
reproduced it on the v0.9.0 release without a model. A scripted endpoint makes one shell call
to `zeroclaw config get`, which returns `Unknown property` and creates `~/.zeroclaw`. With
`shell_env_passthrough = ["ZEROCLAW_CONFIG_DIR"]` in the risk profile, it returns `1000`. A
default installation in `~/.zeroclaw` doesn't hit it: there, the guide's first step reads the
right file.

## With the bug worked around, the inlined guide halves the search

On 2026-12-11 we ran the four ZeroClaw tasks again with
`shell_env_passthrough = ["ZEROCLAW_CONFIG_DIR"]` in every arm's risk profile
([`specs/fix-sol.toml`](specs/fix-sol.toml), [`specs/fix-qwen.toml`](specs/fix-qwen.toml)). The
build, the guide text and the arms are the same as above, with three rounds and 36 runs per
model. Now a plain `zeroclaw config get` reads the agent's own configuration, so the guide's
first step works.

**Over whole runs, the guide still shows no clear gain.** Input tokens are paired by task and
round against `none`, as a geometric mean with a 95% bootstrap interval
([`analysis/vs-none.md`](analysis/vs-none.md), made by [`vs_none.py`](vs_none.py)):

| Model | Passed: none, inline, on demand | Input tokens, inline vs none | On demand vs none |
|---|---|---|---|
| Sol | 11/12, 10/12, 7/12 | −29% (−66% to +45%) | −37% (−68% to +24%) |
| Qwen | 12/12, 12/12, 12/12 | −5% (−40% to +51%) | +69% (+3% to +178%) |

All eight failures were Sol's. In every one, the agent had the right answer in its final reply.
The shell policy refused its writes to `answer.txt` (`>`, `tee`, `python3 -c`), and it ended the
run without the file.
Sol's `none` and `on_demand` pass rates don't differ significantly (Fisher, p = 0.16).

**Up to the answer, the inlined guide halves the work.** Each run spends much of its time
getting the answer past the shell policy, in every arm. So we also counted the model calls and
input tokens until the agent first tried to write the right answer
([`analysis/to-answer.md`](analysis/to-answer.md), made by [`to_answer.py`](to_answer.py)). The
first three columns show the median calls and median input tokens:

| Model | None | Inline | On demand | Inline vs none | On demand vs none |
|---|---|---|---|---|---|
| Sol | 7 calls, 8,387 | 3 calls, 5,029 | 4 calls, 6,558 | −52% (−73% to −17%) | −44% (−69% to −5%) |
| Qwen | 12 calls, 38,947 | 4 calls, 20,426 | 6 calls, 38,517 | −50% (−65% to −27%) | +14% (−37% to +94%) |

On the 2026-12-10 sessions, which ran with the bug, the same measure shows no gain: inline
−10% (−50% to +55%) for Sol and +21% (−56% to +259%) for Qwen. On demand, it shows +62% and
+193%. The guide's advice pays off only when it reaches the agent's own installation.

Without the guide, agents mostly read `/bench/run/cfg/config.toml` directly: Sol in 11 of 12
runs, Qwen in 10. With it inlined, they began with `zeroclaw config list` or `get` instead
(Sol 12 of 12, Qwen 8 of 12). The largest gains were on t9, setting the history limit: −86%
for Sol and −73% for Qwen. Next came t6, the daily cost limit: −68% and −43%. The guide names
both as limits that live in the agent's runtime profile.

The workaround also helped the agents without the guide. Against the 2026-12-10 sessions,
Qwen's `none` arm passed 12 of 12 instead of 10 of 12. Its median input fell from 249,852
tokens to 113,566, and Sol's fell from 64,358 to 48,681. Across all three arms, Qwen passed 36
of 36 instead of 28 of 36. Runs on different days aren't paired, so treat these as indicative.

Two limits apply. We chose the "up to the answer" measure after seeing that refused writes
dominated the whole-run totals. And this bench's `config.toml` is short enough to read in one
`cat`; on a larger installation the guide's route through `config get` may matter more, but
that wasn't measured.

## What this does and doesn't show

- The new text is cheaper than master's on ZeroClaw tasks. On the same build, it used about
  half the input tokens on both models, and took less time. It's at least as accurate here, but
  12 runs per arm can't show an accuracy difference.
- Most of the guide's extra cost is gone. Without the guide, Sol's difference over all tasks is
  now within noise, and Qwen's fell from −55% to −24%. Part of that is the `--path` fix. The
  control shows how much is the text.
- The guide still costs about 800 tokens per request: 843 (o200k) with the PR's second commit,
  down from 1,446 for master's guide. On coding tasks that's most of the difference that
  remains. `builtin_skills = false` ([ZeroClaw PR #13203] makes it the
  default) avoids it for agents that don't administer ZeroClaw.
- With the shell bug present, loading the guide on demand saves nothing on the ZeroClaw tasks.
  With the bug worked around, it got Sol to the answer sooner but not Qwen.
- With the shell bug worked around, the inlined guide got both models to the right answer with
  about half the input tokens. Over whole runs, the calls spent on refused writes hide that
  gain.
- Two of the four ZeroClaw tasks can be answered from the config file. Tasks that need
  knowledge the file doesn't hold, such as setting up a channel, may favour a guide more.
- zcab `0c3a357` counted each failed tool call twice, as in the first test. The `Tool
  failures` column in [`reports/`](reports/) is doubled; [`analyze.py`] recounts. Pass rates,
  tokens and refusals are unaffected.

## Logs and traces

[`traces/`](traces/) holds one archive per session, with the same files as
[the first test's archives](../2026-12-builtin-guide/README.md#logs-and-traces): 560 files
for each full session, 156 for each control and 231 for each follow-up session. [`SHA256SUMS`](traces/SHA256SUMS) has their
checksums. Before publishing, the extracted archives were scanned with gitleaks and for key,
token, account and host patterns. The only gitleaks match was the placeholder Discord ID from
ZeroClaw's own documentation. The other hits were key names and documentation text in the
schema.

Per-run results are in [`results/`](results/), zcab's reports in [`reports/`](reports/), and
behaviour counts in [`analysis/`](analysis/). These were made with [`analyze.py`], which now
reads each session's arms and treats the first as the baseline; its output for the first test
is unchanged. They also use [`metrics.py`](../2026-12-builtin-guide/metrics.py) and
[`config_dir.py`](config_dir.py), [`vs_none.py`](vs_none.py) and [`to_answer.py`](to_answer.py).
To recompute them:

```bash
mkdir -p /tmp/guide2 && for f in findings/2026-12-guide-rewrite/traces/*.tar.gz; do tar -xzf "$f" -C /tmp/guide2; done
python3 findings/2026-12-builtin-guide/analyze.py /tmp/guide2/guidectl-sol-* > control-sol.json
python3 findings/2026-12-guide-rewrite/config_dir.py /tmp/guide2/guide2-qwen-*
python3 findings/2026-12-guide-rewrite/to_answer.py /tmp/guide2/guidefix-sol-* /tmp/guide2/guidefix-qwen-*
```

## Suggested changes to ZeroClaw

1. Pass `ZEROCLAW_CONFIG_DIR` to the commands the shell tool runs, so an agent's `zeroclaw`
   reaches its own installation ([ZeroClaw #13259]). Until then,
   `shell_env_passthrough = ["ZEROCLAW_CONFIG_DIR"]` in the risk profile works around it.
   This is also what lets the guide help: with the workaround, the inlined guide halved the
   input tokens agents spent finding the answer.
2. Ship the rewritten guide ([ZeroClaw PR #13260]). [ZeroClaw PR #13218], the `--path`
   fix, merged on 2026-12-10.
3. Let shell-only agents write files in their workspace ([ZeroClaw #13154]). As in the first
   test, every failed run in this test had at least one write refused. In the follow-up, every
   failed run had the right answer in the agent's final reply.

[`analyze.py`]: ../2026-12-builtin-guide/analyze.py
[ZeroClaw PR #13151]: https://github.com/zeroclaw-labs/zeroclaw/pull/13151
[ZeroClaw PR #13203]: https://github.com/zeroclaw-labs/zeroclaw/pull/13203
[ZeroClaw PR #13218]: https://github.com/zeroclaw-labs/zeroclaw/pull/13218
[ZeroClaw PR #13260]: https://github.com/zeroclaw-labs/zeroclaw/pull/13260
[ZeroClaw #13154]: https://github.com/zeroclaw-labs/zeroclaw/issues/13154
[ZeroClaw #13192]: https://github.com/zeroclaw-labs/zeroclaw/issues/13192
[ZeroClaw #13259]: https://github.com/zeroclaw-labs/zeroclaw/issues/13259
