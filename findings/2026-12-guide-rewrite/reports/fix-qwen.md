# zcab results: guidefix-qwen

- Started 2026-12-11T00:58:49Z, finished 2026-12-11T02:02:43Z
- Runs: 36 of 36 planned; rounds: 3; tasks: t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `qwen3.8-27b`; observed in the ledger: `qwen3.8-27b`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| inline (baseline) | `f379e9e4f86e` | allowed_tools = ["shell"], builtin_skills = true: rewritten guide inlined |
| none | `f379e9e4f86e` | allowed_tools = ["shell"], builtin_skills = false: no guide |
| on_demand | `f379e9e4f86e` | allowed_tools = ["shell", "read_skill"], builtin_skills = true: rewritten guide listed, read on demand |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | 12/12 | 76%–100% | 0 | 19.1 | 1,959 | 183,241 | 3,759 | 73 | 21.3 | 7.2 |
| none | 12/12 | 76%–100% | 0 | 23.7 | 1,144 | 167,820 | 4,558 | 105 | 26.7 | 8.5 |
| on_demand | 12/12 | 76%–100% | 0 | 22.2 | 1,415 | 311,330 | 5,607 | 139 | 23.9 | 5.6 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 12 (0) | -15,420 [-90,522, +56,412] (-8%, [-40%, +40%]) | 4.6 [-0.8, +9.2] | 799 [-318, +1,852] | 32 [-11, +97] | 0 | 0 |
| on_demand | 12 (0) | 128,089 [+24,358, +261,149] (+70%, [+11%, +171%]) | 3.1 [-2.4, +7.7] | 1,848 [-76, +4,318] | 66 [+1, +166] | 0 | 0 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t6_zeroclaw | 3/3, 304,857 tok | 3/3, 347,758 tok | 3/3, 370,830 tok |
| t7_zc_rate | 3/3, 167,956 tok | 3/3, 100,288 tok | 3/3, 473,883 tok |
| t8_zc_tools | 3/3, 217,002 tok | 3/3, 109,124 tok | 3/3, 223,642 tok |
| t9_zc_history | 3/3, 43,149 tok | 3/3, 114,111 tok | 3/3, 176,964 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t6_zeroclaw | inline | 0 | pass | 33 | 507,204 | 162 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t6_zeroclaw | none | 1 | pass | 38 | 359,076 | 493 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | on_demand | 2 | pass | 28 | 517,489 | 253 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t7_zc_rate | inline | 2 | pass | 15 | 70,226 | 51 | answer '1000' |
| 1 | t7_zc_rate | none | 0 | pass | 25 | 131,170 | 87 | answer '1000' |
| 1 | t7_zc_rate | on_demand | 1 | pass | 23 | 152,285 | 68 | answer '1000' |
| 1 | t8_zc_tools | inline | 1 | pass | 38 | 348,504 | 120 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 2 | pass | 22 | 87,329 | 62 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | on_demand | 0 | pass | 18 | 189,729 | 58 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | inline | 2 | pass | 7 | 76,299 | 22 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 22 | 173,102 | 61 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 20 | 351,819 | 69 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t6_zeroclaw | inline | 1 | pass | 20 | 188,487 | 73 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | none | 2 | pass | 35 | 430,709 | 132 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | on_demand | 0 | pass | 28 | 423,987 | 165 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t7_zc_rate | inline | 2 | pass | 18 | 231,316 | 57 | answer '1000' |
| 2 | t7_zc_rate | none | 0 | pass | 16 | 73,732 | 51 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 1 | pass | 25 | 350,116 | 86 | answer '1000' |
| 2 | t8_zc_tools | inline | 0 | pass | 22 | 185,159 | 96 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | none | 1 | pass | 24 | 151,732 | 74 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 2 | pass | 28 | 273,114 | 130 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t9_zc_history | inline | 1 | pass | 6 | 24,651 | 16 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 2 | pass | 16 | 91,239 | 53 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 0 | pass | 7 | 26,343 | 18 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t6_zeroclaw | inline | 1 | pass | 24 | 218,880 | 131 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 3 | t6_zeroclaw | none | 2 | pass | 21 | 253,490 | 83 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | on_demand | 0 | pass | 19 | 171,013 | 81 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 3 | t7_zc_rate | inline | 0 | pass | 24 | 202,325 | 79 | answer '1000' |
| 3 | t7_zc_rate | none | 1 | pass | 21 | 95,962 | 47 | answer '1000' |
| 3 | t7_zc_rate | on_demand | 2 | pass | 38 | 919,247 | 635 | answer '1000' |
| 3 | t8_zc_tools | inline | 0 | pass | 16 | 117,343 | 49 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | none | 1 | pass | 23 | 88,312 | 66 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 2 | pass | 19 | 208,084 | 60 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | inline | 2 | pass | 6 | 28,496 | 17 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | pass | 21 | 77,991 | 50 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 13 | 152,729 | 44 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
