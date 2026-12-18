# zcab results: guidectl-sol

- Started 2026-12-10T21:31:41Z, finished 2026-12-10T22:01:40Z
- Runs: 24 of 24 planned; rounds: 3; tasks: t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `gpt-6.2-sol`; observed in the ledger: `gpt-6.2-sol`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| old_text (baseline) | `720dbcbbefc6` | allowed_tools = ["shell"], builtin_skills = true: master guide inlined, --path fixed |
| new_text | `f379e9e4f86e` | allowed_tools = ["shell"], builtin_skills = true: rewritten guide inlined |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| old_text | 11/12 | 65%–99% | 0 | 16.8 | 2,291 | 189,988 | 1,620 | 86 | 25.0 | 6.4 |
| new_text | 12/12 | 76%–100% | 0 | 15.3 | 1,632 | 85,034 | 1,035 | 56 | 14.5 | 5.2 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `old_text`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| new_text | 12 (0) | -104,955 [-154,374, -58,826] (-55%, [-71%, -34%]) | -1.5 [-4.2, +1.4] | -584 [-867, -304] | -30 [-46, -15] | 1 | 0 |

## Per task

| Task | old_text | new_text |
|---|---|---|
| t6_zeroclaw | 2/3, 251,627 tok | 3/3, 163,295 tok |
| t7_zc_rate | 3/3, 183,343 tok | 3/3, 69,165 tok |
| t8_zc_tools | 3/3, 207,607 tok | 3/3, 70,328 tok |
| t9_zc_history | 3/3, 117,375 tok | 3/3, 37,346 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t6_zeroclaw | old_text | 1 | pass | 18 | 327,349 | 79 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | new_text | 0 | pass | 11 | 67,884 | 25 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t7_zc_rate | old_text | 1 | pass | 22 | 164,987 | 77 | answer '1000' |
| 1 | t7_zc_rate | new_text | 0 | pass | 13 | 49,128 | 30 | answer '1000' |
| 1 | t8_zc_tools | old_text | 0 | pass | 18 | 187,045 | 87 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | new_text | 1 | pass | 20 | 75,671 | 70 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | old_text | 0 | pass | 11 | 134,080 | 48 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | new_text | 1 | pass | 7 | 25,796 | 23 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t6_zeroclaw | old_text | 0 | pass | 20 | 269,028 | 154 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | new_text | 1 | pass | 18 | 200,975 | 65 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t7_zc_rate | old_text | 1 | pass | 19 | 129,346 | 74 | answer '1000' |
| 2 | t7_zc_rate | new_text | 0 | pass | 17 | 79,057 | 72 | answer '1000' |
| 2 | t8_zc_tools | old_text | 0 | pass | 19 | 157,734 | 78 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | new_text | 1 | pass | 20 | 76,519 | 60 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t9_zc_history | old_text | 1 | pass | 9 | 121,067 | 37 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | new_text | 0 | pass | 6 | 20,563 | 21 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t6_zeroclaw | old_text | 1 | fail | 14 | 158,505 | 85 | answer None |
| 3 | t6_zeroclaw | new_text | 0 | pass | 25 | 221,025 | 89 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 3 | t7_zc_rate | old_text | 1 | pass | 19 | 255,697 | 81 | answer '1000' |
| 3 | t7_zc_rate | new_text | 0 | pass | 19 | 79,311 | 88 | answer '1000' |
| 3 | t8_zc_tools | old_text | 0 | pass | 24 | 278,043 | 134 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | new_text | 1 | pass | 18 | 58,794 | 75 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | old_text | 0 | pass | 9 | 96,977 | 99 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | new_text | 1 | pass | 10 | 65,680 | 53 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
