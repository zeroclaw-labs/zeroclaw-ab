# Does the built-in ZeroClaw guide help a shell-only agent?

Status: two of four models done (2026-12-09). `Underdog-Saluki-27B` is running; `claude-opus-5-5`
is waiting to start. This page will be updated when both finish.

## The question

ZeroClaw ships one skill inside the binary, `zeroclaw-docs`, a guide to operating ZeroClaw
itself. An agent that can call `read_skill` sees only the guide's name and description and
loads the rest on demand. An agent limited to the shell can't call `read_skill`, so ZeroClaw
inlines the whole guide into every request, about 1,450 tokens. [ZeroClaw PR #13151]
adds `builtin_skills = false` to leave it out.

So, for a shell-only agent: does the inlined guide pay for itself on tasks about ZeroClaw's
own configuration, and what does it cost on ordinary coding tasks?

## Setup

Three arms, one ZeroClaw build (PR #13151, code commit `a566909e05`; the binary's sha256 is
in each report):

| Arm | Config | Guide |
|---|---|---|
| `inline` (baseline) | `allowed_tools = ["shell"]` | inlined in every request |
| `none` | the same, plus `runtime_profile.builtin_skills = false` | absent |
| `on_demand` | `allowed_tools = ["shell", "read_skill"]` | name and description only; full text via `read_skill` |

Nine tasks, three rounds each, so 81 runs per model, arms in a shuffled order per round:
- **Coding (t1–t5):** fix a bug, implement a function, total a CSV, rename across files, find
  a bad commit. 15 runs per arm.
- **ZeroClaw (t6–t9):** name the key that caps daily spend (t6), report this agent's hourly
  action limit (t7), name the key that lists this agent's tools (t8), and set
  `max_history_messages` to 30 (t9, checked by reading the config after the run). 12 runs per
  arm. The answers to t7 and t8 are in the agent's `config.toml`; t6 and t9 need keys that
  aren't in it.

Each run has a 40-step limit, a 20-minute timeout, zcab's 31-command shell allowlist (which
includes `zeroclaw`) with high-risk command blocking on, and a sandbox that can reach only the
model ([how runs are isolated](../../README.md#how-a-run-is-isolated)).
Specs are in [`specs/`](specs/). Put the PR build at `bin/zeroclaw-pr13151` to rerun them.

Models:
- **gpt-6.2-sol** through ZeroClaw's OpenAI Codex provider, reasoning effort `medium`.
- **Qwen3.8-27B** (`Qwen3.8-27B-UD-IQ4_XS.gguf`) on one RTX 3090, llama.cpp `b1-a029242` with
  MTP speculative decoding, 262,144-token context, q4_0 KV cache; temperature 1.0, top-k 20,
  top-p 0.95, min-p 0.05 (the same server as the [reference results](../../README.md#reference-results)).

## Results

ZeroClaw tasks (12 runs per arm):

| Model | Arm | Passed | Median input tokens | Total input tokens vs `inline` |
|---|---|---|---|---|
| gpt-6.2-sol | inline | 12/12 | 237,753 | |
| | none | 11/12 | 60,110 | −71% |
| | on_demand | 12/12 | 260,932 | +13% |
| Qwen3.8-27B | inline | 9/12 | 505,972 | |
| | none | **12/12** | 170,766 | −59% |
| | on_demand | 6/12 | 587,244 | +19% |

Coding tasks (15 runs per arm):

| Model | Arm | Passed | Median input tokens | Total input tokens vs `inline` |
|---|---|---|---|---|
| gpt-6.2-sol | inline | 12/15 | 29,428 | |
| | none | 12/15 | 25,726 | −21% |
| | on_demand | 12/15 | 20,839 | −37% |
| Qwen3.8-27B | inline | 15/15 | 182,993 | |
| | none | 14/15 | 98,448 | −49% |
| | on_demand | 14/15 | 158,086 | −28% |

Over all 27 pairs, `none` used 60% fewer input tokens than `inline` on gpt-6.2-sol (95%
interval −73% to −43%) and 55% fewer on Qwen (−65% to −43%). Qwen also finished 56 seconds
sooner per task (−96 to −23). The first request of each run, before the agent does anything,
was 2,291 tokens with the guide inlined and 847 without it on gpt-6.2-sol; 2,640 and 1,144 on
Qwen.

Twelve runs per arm is a small sample. Of the pass-rate differences, only Qwen's `none`
against `on_demand` (12/12 against 6/12) is unlikely to be chance (Fisher's exact test,
p = 0.014). Qwen's `none` against `inline` (12/12 against 9/12) gives p = 0.22.

Full reports: [`reports/`](reports/). Per-run results: [`results/`](results/). Behaviour
counts from the traces: [`analysis/`](analysis/), made by [`analyze.py`](analyze.py).

## Why the guide made things worse here

**It sends the agent to the schema first.** The guide says the installed configuration schema
is authoritative, and to use `zeroclaw config schema`, optionally with `--path`. Here is the
first configuration command each agent ran on the ZeroClaw tasks:

| Model | Arm | Schema | `config list` / `get` | Read `config.toml` | `read_skill` |
|---|---|---|---|---|---|
| gpt-6.2-sol | inline | 12 | 0 | 0 | 0 |
| | none | 1 | 3 | 8 | 0 |
| | on_demand | 5 | 2 | 0 | 5 |
| Qwen3.8-27B | inline | 10 | 2 | 0 | 0 |
| | none | 2 | 2 | 8 | 0 |
| | on_demand | 6 | 2 | 3 | 1 |

Without the guide, most agents simply read the config file, which holds this installation's
actual values.

**The schema route is expensive.** The schema is about 2 MB of JSON. `zeroclaw config schema
--path <key>` doesn't narrow it: it prints the whole schema for any path, even one that
doesn't exist. With the guide inlined, 11 of 12 gpt-6.2-sol runs on the ZeroClaw tasks called
it without a pipe, and the shell tool returned the first 1 MiB. Whatever reaches the model
stays in the context, so every later call costs more. In one run the next call's input went
from 4,654 to 13,930 tokens and stayed above that for the remaining 23 calls. No run without the
guide made that call.

**The schema describes every possible key, not this agent's values.** Qwen, following the
schema route, gave plausible wrong answers:
- `tools.optional` for t8, three times: the installation-wide built-in selection, which the
  schema describes as the set of permitted built-ins. This agent's list is
  `risk_profiles.bench.allowed_tools`.
- `20` for t7, twice. In one of those runs the agent had grepped the schema and seen
  `"default": 20` for `max_actions_per_hour`. The configured value is 1000.

Without the guide, Qwen answered all four ZeroClaw tasks correctly in every round, usually by
reading `config.toml` first.

**The on-demand guide's description has the same pull.** Its one-line description, which
stays in the prompt, ends "Verify the installed build through live CLI, schema, runtime, and
matching official documentation before answering or acting." Qwen loaded the full guide in
only 1 of 12 ZeroClaw runs but still started with the schema in 6 of them. Three of its
on-demand runs reached the 40-step limit without writing an answer.

**Longer routes hit the command policy more often.** Shell-only agents can't easily write a
file: ZeroClaw's command policy refuses `>` redirects, `tee` and `python3 -c`, and heredocs
whose text contains parentheses, globs or `$` ([ZeroClaw #13154]). Agents that took longer to find the
answer had fewer steps left for that. gpt-6.2-sol's one `none` failure was this alone: it
found `max_actions_per_hour = 1000` in four calls, then had every write refused.

## What this does and doesn't show

- On these tasks, neither model needed the guide. gpt-6.2-sol passed the same ZeroClaw tasks
  without it. Qwen did better without it, significantly so against the on-demand guide.
- Three of the four ZeroClaw tasks can be answered from the config file. Tasks that need
  knowledge the config file doesn't hold, such as setting up a channel or a gateway, may
  favour the guide. t6 and t9 need keys that aren't in the file, and `none` passed both in
  every round on both models.
- t8's wrong answer, `tools.optional`, exists because zcab writes config schema version 4,
  which includes `[tools] optional = ["*"]`. It's in every arm's config, so the comparison is
  fair, but the question has a plausible distractor.
- One on-demand Qwen run on t6 answered `runtime_profiles.<alias>.max_cost_per_day_cents`. The
  check requires a real alias, so it failed.
- These sessions ran zcab `0c3a357`, which counted each failed tool call twice. The
  "Tool failures" column in `reports/` is doubled; `analyze.py` recounts from the traces.
  Pass rates, tokens and policy refusals are unaffected.
- Traces aren't published: they hold every tool output, and the agent could read its own
  provider credentials during a run.

## Suggested changes to ZeroClaw

1. Make `zeroclaw config schema --path` print only that property's schema, and fail on unknown
   paths.
2. Tell the guide's readers to check current values first, with `zeroclaw config get` or
   `list`. The schema is for keys that aren't set, and its defaults are not current values.
3. For shell-only agents that don't administer ZeroClaw, `builtin_skills = false`
   ([ZeroClaw PR #13151]) cost nothing on these tasks and saved more than half the input
   tokens.

[ZeroClaw PR #13151]: https://github.com/zeroclaw-labs/zeroclaw/pull/13151
[ZeroClaw #13154]: https://github.com/zeroclaw-labs/zeroclaw/issues/13154
