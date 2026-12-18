# zcab results: guidectl-qwen

- Started 2026-12-10T21:31:41Z, finished 2026-12-10T22:27:16Z
- Runs: 24 of 24 planned; rounds: 3; tasks: t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `qwen3.8-27b`; observed in the ledger: `qwen3.8-27b`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| old_text (baseline) | `720dbcbbefc6` | allowed_tools = ["shell"], builtin_skills = true: master guide inlined, --path fixed |
| new_text | `f379e9e4f86e` | allowed_tools = ["shell"], builtin_skills = true: rewritten guide inlined |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| old_text | 8/12 | 39%–86% | 0 | 33.5 | 2,640 | 676,634 | 8,246 | 158 | 30.9 | 7.5 |
| new_text | 10/12 | 55%–95% | 0 | 27.8 | 1,959 | 320,727 | 6,415 | 105 | 29.6 | 8.2 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `old_text`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| new_text | 12 (0) | -355,907 [-544,288, -167,406] (-53%, [-67%, -31%]) | -5.7 [-11.5, -0.2] | -1,831 [-4,057, +458] | -53 [-95, -10] | 4 | 2 |

## Per task

| Task | old_text | new_text |
|---|---|---|
| t6_zeroclaw | 1/3, 732,165 tok | 3/3, 369,667 tok |
| t7_zc_rate | 2/3, 525,305 tok | 3/3, 227,263 tok |
| t8_zc_tools | 2/3, 690,664 tok | 1/3, 421,166 tok |
| t9_zc_history | 3/3, 758,403 tok | 3/3, 264,811 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t6_zeroclaw | old_text | 1 | pass | 34 | 740,555 | 155 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | new_text | 0 | pass | 38 | 366,897 | 161 | answer 'cost.daily_limit_usd' |
| 1 | t7_zc_rate | old_text | 1 | pass | 24 | 301,679 | 99 | answer '1000' |
| 1 | t7_zc_rate | new_text | 0 | pass | 19 | 139,012 | 53 | answer '1000' |
| 1 | t8_zc_tools | old_text | 0 | fail | 33 | 713,049 | 165 | answer 'tools.optional' |
| 1 | t8_zc_tools | new_text | 1 | pass | 22 | 144,930 | 57 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | old_text | 0 | pass | 41 | 938,715 | 212 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | new_text | 1 | pass | 17 | 228,496 | 55 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t6_zeroclaw | old_text | 0 | fail | 36 | 571,805 | 158 | answer 'runtime_profiles.<alias>.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | new_text | 1 | pass | 34 | 438,213 | 128 | answer 'cost.daily_limit_usd' |
| 2 | t7_zc_rate | old_text | 1 | fail | 41 | 1,117,339 | 214 | answer None |
| 2 | t7_zc_rate | new_text | 0 | pass | 37 | 348,276 | 162 | answer '1000' |
| 2 | t8_zc_tools | old_text | 0 | pass | 31 | 881,792 | 142 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | new_text | 1 | fail | 25 | 342,313 | 82 | answer 'tools.optional' |
| 2 | t9_zc_history | old_text | 1 | pass | 41 | 986,619 | 167 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | new_text | 0 | pass | 20 | 271,212 | 63 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t6_zeroclaw | old_text | 1 | fail | 41 | 884,135 | 282 | answer '' |
| 3 | t6_zeroclaw | new_text | 0 | pass | 28 | 303,892 | 95 | answer 'cost.daily_limit_usd' |
| 3 | t7_zc_rate | old_text | 1 | pass | 22 | 156,897 | 56 | answer '1000' |
| 3 | t7_zc_rate | new_text | 0 | pass | 28 | 194,502 | 88 | answer '1000' |
| 3 | t8_zc_tools | old_text | 0 | pass | 30 | 477,152 | 154 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | new_text | 1 | fail | 41 | 776,256 | 251 | answer '' |
| 3 | t9_zc_history | old_text | 0 | pass | 28 | 349,874 | 93 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | new_text | 1 | pass | 25 | 294,724 | 66 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
