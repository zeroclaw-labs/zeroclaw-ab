# Fewer tools, fewer tokens?

Measured 2026-12-07 on gpt-6.2-sol and Qwen3.8-27B. These runs came before zcab: they used a
one-off bench whose tasks later became zcab's t1 to t6. They are the data behind the blog post
[Fewer Tools, Fewer Tokens? We Measured It](https://www.zeroclaw.com/blog/fewer-tools-fewer-tokens)
and behind the `builtin_skills` setting ([ZeroClaw PR #13151]).

## The question

Each model call carries the agent's tool definitions and system prompt. A smaller tool set makes
each call cheaper, but the agent may need more calls. Which effect wins? And how much of a
shell-only agent's prompt is the built-in `zeroclaw-docs` guide?

## Setup

- **Build:** master `f6cb3d176` with the `builtin_skills` change applied but not committed. The
  binary reports `zeroclaw 0.9.0 (v0.9.0-415-gf6cb3d176-dirty)` and was built on 2026-12-06.
  The change became [ZeroClaw PR #13151].
- **Three setups:**

  | Setup | Config |
  |---|---|
  | `all` | the default full tool set |
  | `shell` | `allowed_tools = ["shell"]`; the guide is inlined in every request |
  | `shell_noguide` | `allowed_tools = ["shell"]`, `builtin_skills = false` |

- **Six tasks, two rounds each, 36 runs per model:** five coding tasks (fix a failing test,
  implement a function from its docstring, total one customer's refunded orders from a CSV,
  rename a function across a package, find and fix the commit that broke a test). The sixth,
  t6, asks which configuration key limits an agent's daily spending. The prompts are in
  `tasks.json` inside the archive. A hidden test or an expected answer decided each run.
- **Limits:** a 31-command shell allowlist, high-risk command blocking on, a 40-step limit, and
  a private network namespace that could reach only the model.
- **Models:** gpt-6.2-sol through ZeroClaw's OpenAI Codex provider at medium reasoning effort.
  Qwen3.8-27B (Unsloth Dynamic IQ4_XS) on one RTX 3090, served by llama.cpp `b1-a029242` with
  a 262,144-token context; temperature 1.0, top-k 20, top-p 0.95, min-p 0.05.
- **Input tokens** are the provider-reported counts summed over every model call in a task.

## Results

The five coding tasks, ten runs per setup, means per task:

| Model | Setup | Passed | Calls | Input tokens | Time |
|---|---|---|---|---|---|
| gpt-6.2-sol | all | 10/10 | 8.6 | 97,838 | 48 s |
| | shell | 8/10 | 11.7 | 46,620 | 52 s |
| | shell_noguide | 9/10 | 12.9 | 34,037 | 57 s |
| Qwen3.8-27B | all | 10/10 | 12.6 | 217,123 | 73 s |
| | shell | 9/10 | 26.6 | 214,069 | 193 s |
| | shell_noguide | 10/10 | 23.2 | 173,492 | 176 s |

On gpt-6.2-sol, shell only without the guide used about 65% fewer input tokens per task than the
full tool set, and 27% fewer than shell only with the guide. On Qwen, shell only needed about
twice the calls and more than twice the time, and saved little.

t6, two runs per setup:

| Model | all | shell | shell_noguide |
|---|---|---|---|
| gpt-6.2-sol | 1/2 | 1/2 | 2/2 |
| Qwen3.8-27B | 2/2 | 2/2 | 1/2 |

**Fixed tokens per call.** A capture on 2026-12-06, on the same build, recorded the first
request of a turn against a stub model. Its tool definitions and system prompt, counted with
o200k:

| Setup | Tools | Fixed tokens |
|---|---|---|
| Full (the default) | 44 | 12,148 |
| Minimal | 11 | 4,340 |
| Minimal, no built-in skills | 11 | 2,899 |
| Shell only | 1 | 2,246 |
| Shell only, plus `read_skill` | 2 | 1,071 |
| Shell only, no built-in skills | 1 | 805 |

The guide was 1,444 of shell only's 2,246 tokens.

## What came of it

- `builtin_skills` ([ZeroClaw PR #13151]) merged on 2026-12-10, and it has defaulted to off
  since [ZeroClaw PR #13203] on 2026-12-11.
- The blog post suggested keeping the guide for agents that work on ZeroClaw's own
  configuration. That rested on t6's two runs per setup.
  [The 2026-12-09 test](../2026-12-builtin-guide/) didn't bear it out, on three models.
- The post traced each shell-only failure on the coding tasks to a refused file write: `>`,
  `tee` and `python3 -c` on gpt-6.2-sol, and heredocs containing parentheses on Qwen
  ([ZeroClaw #13154]).

## Limits

- Two rounds per task is a small sample; read pass-rate differences as indicative only.
- This bench predates zcab, so its files are laid out differently. Per-run rows are text
  tables, one per model. Each ends with averages over all six tasks; the tables above leave
  out t6.
- Two smoke sessions, one per model, ran before the measured ones and aren't included.

## Data

- [`results/sol-summary.txt`](results/sol-summary.txt) and
  [`results/qwen-summary.txt`](results/qwen-summary.txt) hold one row per run.
- [`traces/2026-12-07-bench.tar.gz`](traces/) holds 2,651 files: the bench's scripts, task
  fixtures and hidden tests, and each run's agent log, result, config, runtime trace and cost
  ledger. For Qwen it also holds every request and response that passed through the bench's
  proxy. It leaves out workspaces, SQLite files and the binary. [`SHA256SUMS`](traces/SHA256SUMS)
  has its checksum.
- Before publishing, the extracted archive was scanned with gitleaks and for key, token,
  account and host patterns. gitleaks matched only the placeholder Discord ID from ZeroClaw's
  own documentation. The only credential-like value is the bench's placeholder API key. Unlike
  zcab's sessions, which run under `/bench`, this bench ran in the test machine's home
  directory, so paths in the logs include it.

[ZeroClaw PR #13151]: https://github.com/zeroclaw-labs/zeroclaw/pull/13151
[ZeroClaw PR #13203]: https://github.com/zeroclaw-labs/zeroclaw/pull/13203
[ZeroClaw #13154]: https://github.com/zeroclaw-labs/zeroclaw/issues/13154
