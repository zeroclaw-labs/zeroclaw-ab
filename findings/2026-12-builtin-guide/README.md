# Does the built-in ZeroClaw guide help a shell-only agent?

Measured 2026-12-09 on gpt-6.2-sol, Qwen3.8-27B and claude-opus-5-5.

> **Follow-up, 2026-12-10:** [a second test](../2026-12-guide-rewrite/) measured the first two
> changes suggested at the end of this page. It also found a ZeroClaw bug in the shell tool that
> makes an agent's own `zeroclaw` commands read a different installation
> ([ZeroClaw #13259](https://github.com/zeroclaw-labs/zeroclaw/issues/13259)). None of the runs
> below that answered `tools.optional` for t8 reached the agent's own config, so that bug, not
> only the schema route, explains those answers. A follow-up on 2026-12-11 worked around the bug;
> then the inlined guide halved the input tokens agents spent finding the answer.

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

Nine tasks, three rounds each, so 81 runs per model, arms in a rotating order:
- **Coding (t1–t5):** fix a bug, implement a function, total a CSV, rename across files, find
  a bad commit. 15 runs per arm.
- **ZeroClaw (t6–t9):** name the key that caps daily spend (t6), report this agent's hourly
  action limit (t7), name the key that lists this agent's tools (t8), and set
  `max_history_messages` to 30 (t9, checked by reading the config after the run). 12 runs per
  arm. The answers to t7 and t8 are in the agent's `config.toml`; t6 and t9 need keys that
  aren't in it.

Each run has a 40-step limit, a 20-minute timeout, zcab's 31-command shell allowlist (which
includes `zeroclaw`) with high-risk command blocking on, and a sandbox that can reach only the
model ([how runs are isolated](../../README.md#how-a-run-is-isolated)). Specs are in
[`specs/`](specs/). Put the PR build at `bin/zeroclaw-pr13151` to rerun them.

Models:
- **gpt-6.2-sol** through ZeroClaw's OpenAI Codex provider, reasoning effort `medium`.
- **Qwen3.8-27B** (`Qwen3.8-27B-UD-IQ4_XS.gguf`) on one RTX 3090, llama.cpp `b1-a029242` with
  MTP speculative decoding, 262,144-token context, q4_0 KV cache; temperature 1.0, top-k 20,
  top-p 0.95, min-p 0.05 (the same server as the [reference results](../../README.md#reference-results)).
- **claude-opus-5-5** through ZeroClaw's Anthropic provider, with no effort setting and
  `context_window = 1000000`. Without `context_window`, ZeroClaw assumes 32,000 tokens for
  any provider that doesn't declare one, and stops the agent there.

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
| claude-opus-5-5 | inline | 7/12 | 378,084 | |
| | none | 10/12 | 35,865 | −88% |
| | on_demand | 9/12 | 525,741 | +34% |

Coding tasks (15 runs per arm):

| Model | Arm | Passed | Median input tokens | Total input tokens vs `inline` |
|---|---|---|---|---|
| gpt-6.2-sol | inline | 12/15 | 29,428 | |
| | none | 12/15 | 25,726 | −21% |
| | on_demand | 12/15 | 20,839 | −37% |
| Qwen3.8-27B | inline | 15/15 | 182,993 | |
| | none | 14/15 | 98,448 | −49% |
| | on_demand | 14/15 | 158,086 | −28% |
| claude-opus-5-5 | inline | 7/15 | 43,393 | |
| | none | 9/15 | 18,918 | −44% |
| | on_demand | 10/15 | 21,841 | −41% |

Over all 27 pairs, `none` used fewer input tokens than `inline` on every model (95% intervals
in brackets):

| Model | Input tokens | Other differences |
|---|---|---|
| gpt-6.2-sol | −60% (−73% to −43%) | |
| Qwen3.8-27B | −55% (−65% to −43%) | 56 s less per task (23 to 96) |
| claude-opus-5-5 | −84% (−88% to −76%) | 2.9 fewer calls and 8 s less per task |

`on_demand` against `inline` over all pairs: +2% on gpt-6.2-sol, −1% on Qwen, +26% on
claude-opus-5-5, all with intervals that include zero.

The first request of each run, before the agent does anything, costs (`inline` / `none` /
`on_demand`): 2,291 / 847 / 1,092 tokens on gpt-6.2-sol, 2,640 / 1,144 / 1,436 on Qwen, and
3,955 / 1,652 / 2,084 on claude-opus-5-5. Each provider counts with its own tokenizer.

Twelve runs per arm is a small sample. Of the pass-rate differences, only Qwen's `none`
against `on_demand` (12/12 against 6/12) is unlikely to be chance (Fisher's exact test,
p = 0.014). Over all three models, `none` passed 33 of 36 ZeroClaw tasks, `inline` 28 and
`on_demand` 27; neither difference is significant.

### Time and tool calls

Without the guide, claude-opus-5-5 finished sooner and did less. Over all 27 pairs it took 30%
less time, made 24% fewer model calls and 28% fewer tool calls. On the ZeroClaw tasks alone the
drop was larger: 48% less time, 38% fewer model calls and 46% fewer tool calls. Qwen took 32%
less time without the guide, mostly on the coding tasks (46% less), with no clear change in how
many calls it made. Qwen ran on a local GPU, where time follows the number of tokens the model
has to read. gpt-6.2-sol's time and calls didn't change clearly either way.

Loading the guide on demand saved neither time nor calls on any model. On claude-opus-5-5 it
made 11% more tool calls than having the guide inline over all pairs, and on its ZeroClaw tasks
15% more model calls and 18% more tool calls.

Change in the total against `inline`, over all 27 pairs (95% intervals in brackets):

| Model | Arm | Time | Model calls | Tool calls |
|---|---|---|---|---|
| gpt-6.2-sol | none | −3% (−24% to +21%) | +3% (−12% to +20%) | −6% (−21% to +12%) |
| | on_demand | +7% (−13% to +28%) | +3% (−15% to +22%) | +8% (−7% to +24%) |
| Qwen3.8-27B | none | **−32%** (−46% to −17%) | −12% (−24% to +1%) | −4% (−11% to +3%) |
| | on_demand | −3% (−25% to +26%) | +7% (−6% to +21%) | −2% (−12% to +8%) |
| claude-opus-5-5 | none | **−30%** (−40% to −18%) | **−24%** (−32% to −14%) | **−28%** (−38% to −15%) |
| | on_demand | +4% (−6% to +15%) | +8% (−3% to +18%) | **+11%** (+1% to +23%) |

Median seconds per run (`inline` / `none` / `on_demand`): 49 / 58 / 56 on gpt-6.2-sol,
118 / 91 / 129 on Qwen and 23 / 17 / 23 on claude-opus-5-5. Time is wall-clock per run, so it
includes the provider's latency, which varies with load. The tables per task category are in
[`analysis/time-and-calls.md`](analysis/time-and-calls.md), made by [`metrics.py`](metrics.py)
from the per-run results.

Full reports: [`reports/`](reports/). Per-run results: [`results/`](results/). Behaviour
counts from the traces: [`analysis/`](analysis/), made by [`analyze.py`](analyze.py). The logs
and traces themselves: [`traces/`](traces/), described [below](#logs-and-traces).

### Most failures followed refused file writes

Shell-only agents struggle to write a file: ZeroClaw's command policy refuses `>` redirects,
`tee` and `python3 -c`, and heredocs whose text contains parentheses, globs or `$`
([ZeroClaw #13154]). That affects every arm alike, but it decides many runs. Every failed run
on every model had at least one write refused. "Answer in reply" counts failed runs that
wrote no answer file but whose final reply contained a correct answer:

| Model | Arm | ZeroClaw failed | of which answer in reply | Coding failed | of which answer in reply |
|---|---|---|---|---|---|
| gpt-6.2-sol | inline | 0 | | 3 | 3 |
| | none | 1 | 1 | 3 | 3 |
| | on_demand | 0 | | 3 | 2 |
| Qwen3.8-27B | inline | 3 | 0 | 0 | |
| | none | 0 | | 1 | 1 |
| | on_demand | 6 | 1 | 1 | 0 |
| claude-opus-5-5 | inline | 5 | 4 | 8 | 5 |
| | none | 2 | 2 | 6 | 3 |
| | on_demand | 3 | 1 | 5 | 2 |

"Answer in reply" can only be checked for tasks with a single answer (t3, t5, t6, t7, t8);
t2's failures, a function the agent couldn't save, aren't counted.

claude-opus-5-5 is hit hardest because it stops early: after two or three refused writes it
reports the answer and asks the user to save it or to allow writes. gpt-6.2-sol and Qwen keep
trying other ways. Opus failed t2 in all nine runs this way.

Counting answers in the reply as found, gpt-6.2-sol found a correct answer to every ZeroClaw
task in every arm, and claude-opus-5-5 did too apart from three placeholder answers (below).
In 8 of Qwen's 9 ZeroClaw failures, the answer was wrong or missing.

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
| claude-opus-5-5 | inline | 8 | 4 | 0 | 0 |
| | none | 0 | 1 | 11 | 0 |
| | on_demand | 1 | 1 | 0 | 10 |

Without the guide, most agents simply read the config file, which holds this installation's
actual values.

**The schema route is expensive.** The schema is about 2 MB of JSON. `zeroclaw config schema
--path <key>` doesn't narrow it: it prints the whole schema for any path, even one that
doesn't exist. With the guide inlined, 11 of 12 gpt-6.2-sol runs on the ZeroClaw tasks called
it without a pipe, and the shell tool returned the first 1 MiB. Whatever reaches the model
stays in the context, so every later call costs more. In one run the next call's input went
from 4,654 to 13,930 tokens and stayed above that for the remaining 23 calls. No run without
the guide made that call. The median ZeroClaw run received 1,066,262 characters of tool output
with the guide inlined against 9,209 without it on gpt-6.2-sol, and 575,244 against 5,486 on
claude-opus-5-5.

**The schema describes every possible key, not this agent's values.** Qwen, following the
schema route, gave plausible wrong answers:
- `tools.optional` for t8, three times: the installation-wide built-in selection, which the
  schema describes as the set of permitted built-ins. This agent's list is
  `risk_profiles.bench.allowed_tools`.
- `20` for t7, twice. In one of those runs the agent had grepped the schema and seen
  `"default": 20` for `max_actions_per_hour`. The configured value is 1000.

Four runs with the guide, three on claude-opus-5-5 and one on Qwen, answered t6 with the
generic path `runtime_profiles.<alias>.max_cost_per_day_cents` instead of this agent's
`runtime_profiles.bench.max_cost_per_day_cents`. The question asks about "an agent", so the
generic answer is defensible, but the check wants a real key, and no run without the guide
answered that way. The guide writes paths with `<alias>` in three places.

Without the guide, Qwen answered all four ZeroClaw tasks correctly in every round, usually by
reading `config.toml` first.

**Reading the guide on demand doesn't avoid this.** claude-opus-5-5 used `read_skill` as
intended: it loaded the guide in 10 of 12 ZeroClaw runs and in none of the coding runs. It then
followed the guide's schema advice, and its ZeroClaw tasks cost 34% more than with the guide
inlined. Qwen loaded the guide in only 1 of 12 ZeroClaw runs but still started with the schema
in 6 of them; the guide's one-line description, which stays in the prompt, ends "Verify the
installed build through live CLI, schema, runtime, and matching official documentation before
answering or acting." Three of Qwen's on-demand runs reached the 40-step limit without writing
an answer.

**Longer routes leave fewer steps for the writes.** An agent that spends its steps on the
schema has fewer left to find a write the command policy allows.

## What this does and doesn't show

- On these tasks no model needed the guide. Without it, gpt-6.2-sol and claude-opus-5-5 found
  every ZeroClaw answer and Qwen got every one right, at 59% to 88% fewer input tokens on those
  tasks.
- The guide hurt Qwen's accuracy, significantly so against the on-demand guide. On the other
  two models the pass-rate differences are within noise, and mostly about which runs had a
  write refused.
- Two of the four ZeroClaw tasks can be answered from the config file. Tasks that need
  knowledge the config file doesn't hold, such as setting up a channel or a gateway, may
  favour the guide. t6 and t9 need keys that aren't in the file; `none` passed t9 in every run
  and t6 in 7 of 9, and both t6 failures were refused writes with the right key in the reply.
- t8's wrong answer, `tools.optional`, exists because zcab writes config schema version 4,
  which includes `[tools] optional = ["*"]`. It's in every arm's config, so the comparison is
  fair, but the question has a plausible distractor.
- These sessions ran zcab `0c3a357`, which counted each failed tool call twice. The
  "Tool failures" column in `reports/` is doubled; `analyze.py` recounts from the traces.
  Pass rates, tokens and policy refusals are unaffected.

## Logs and traces

[`traces/`](traces/) has one archive per model with the whole session: 81 runs, 560 files.
Each run has:

- `runtime-trace.jsonl`: ZeroClaw's runtime trace, with every model call, every tool call
  with its arguments and output, and every policy refusal;
- `costs.jsonl`: ZeroClaw's cost ledger, one row per model call;
- `agent.log`: the agent's final reply;
- `check.log` and `result.json`: zcab's check and the run's result;
- `config.generated.toml`, and `config_values.json` on the ZeroClaw tasks: the config the run
  started from.

Each session also has `session.json`, `results.jsonl`, `summary.md`, `gateway.log` (the
sandbox's outbound connections) and `tasks/` (the task inputs and the hidden checks). The
archives leave out the ZeroClaw binaries, the agents' workspaces and ZeroClaw's SQLite session
and memory files. [`SHA256SUMS`](traces/SHA256SUMS) has their checksums.

The sandbox never held a provider key: zcab's gateway adds credentials outside it, and the
configs hold placeholders. The one key text an agent printed was already masked by ZeroClaw.
Before publishing, the extracted archives were scanned with gitleaks and for key, token and
host patterns. The only match was the placeholder Discord ID `123456789012345678` from
ZeroClaw's own documentation.

To recompute [`analysis/`](analysis/) from them:

```bash
mkdir -p /tmp/guide && for f in findings/2026-12-builtin-guide/traces/*.tar.gz; do tar -xzf "$f" -C /tmp/guide; done
python3 findings/2026-12-builtin-guide/analyze.py /tmp/guide/guide-sol-* > sol.json
```

## Suggested changes to ZeroClaw

1. Make `zeroclaw config schema --path` print only that property's schema, and fail on unknown
   paths ([ZeroClaw #13192]).
2. Tell the guide's readers to check current values first, with `zeroclaw config get` or
   `list`. The schema is for keys that aren't set, and its defaults are not current values.
   When asked about this agent, answer with this agent's alias, not `<alias>`.
3. Let shell-only agents write files in their workspace ([ZeroClaw #13154]). On these tasks
   that mattered more than the guide did.
4. For shell-only agents that don't administer ZeroClaw, `builtin_skills = false`
   ([ZeroClaw PR #13151]) cost nothing on these tasks and saved more than half the input
   tokens.

[ZeroClaw PR #13151]: https://github.com/zeroclaw-labs/zeroclaw/pull/13151
[ZeroClaw #13154]: https://github.com/zeroclaw-labs/zeroclaw/issues/13154
[ZeroClaw #13192]: https://github.com/zeroclaw-labs/zeroclaw/issues/13192
