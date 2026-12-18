# zcab results: guidefix-sol

- Started 2026-12-11T00:58:49Z, finished 2026-12-11T01:29:25Z
- Runs: 36 of 36 planned; rounds: 3; tasks: t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `gpt-6.2-sol`; observed in the ledger: `gpt-6.2-sol`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| inline (baseline) | `f379e9e4f86e` | allowed_tools = ["shell"], builtin_skills = true: rewritten guide inlined |
| none | `f379e9e4f86e` | allowed_tools = ["shell"], builtin_skills = false: no guide |
| on_demand | `f379e9e4f86e` | allowed_tools = ["shell", "read_skill"], builtin_skills = true: rewritten guide listed, read on demand |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | 10/12 | 55%–95% | 0 | 11.8 | 1,632 | 43,858 | 860 | 49 | 10.8 | 3.8 |
| none | 11/12 | 65%–99% | 0 | 15.1 | 847 | 67,935 | 887 | 48 | 18.0 | 5.4 |
| on_demand | 7/12 | 32%–81% | 0 | 11.2 | 1,071 | 41,067 | 901 | 53 | 10.2 | 3.8 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 12 (0) | 24,077 [-17,020, +67,264] (+55%, [-29%, +240%]) | 3.2 [-1.5, +7.7] | 27 [-341, +380] | -1 [-21, +19] | 2 | 1 |
| on_demand | 12 (0) | -2,790 [-36,619, +33,909] (-6%, [-56%, +96%]) | -0.7 [-2.6, +1.3] | 41 [-132, +214] | 4 [-5, +16] | 0 | 3 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t6_zeroclaw | 2/3, 80,897 tok | 3/3, 119,217 tok | 1/3, 86,768 tok |
| t7_zc_rate | 2/3, 38,919 tok | 3/3, 18,227 tok | 1/3, 25,767 tok |
| t8_zc_tools | 3/3, 41,891 tok | 2/3, 17,984 tok | 2/3, 39,394 tok |
| t9_zc_history | 3/3, 13,725 tok | 3/3, 116,311 tok | 3/3, 12,341 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t6_zeroclaw | inline | 0 | pass | 12 | 46,481 | 67 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t6_zeroclaw | none | 1 | pass | 27 | 124,421 | 66 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | on_demand | 2 | pass | 19 | 190,828 | 95 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t7_zc_rate | inline | 2 | pass | 17 | 56,166 | 66 | answer '1000' |
| 1 | t7_zc_rate | none | 0 | pass | 12 | 18,320 | 61 | answer '1000' |
| 1 | t7_zc_rate | on_demand | 1 | fail | 14 | 31,326 | 122 | answer None |
| 1 | t8_zc_tools | inline | 1 | pass | 20 | 57,947 | 86 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 2 | fail | 9 | 13,975 | 23 | answer None |
| 1 | t8_zc_tools | on_demand | 0 | pass | 15 | 37,419 | 87 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | inline | 2 | pass | 5 | 14,088 | 14 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 18 | 161,946 | 51 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 5 | 12,267 | 14 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t6_zeroclaw | inline | 1 | pass | 16 | 169,443 | 56 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | none | 2 | pass | 22 | 75,257 | 56 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | on_demand | 0 | fail | 10 | 32,099 | 51 | answer None |
| 2 | t7_zc_rate | inline | 2 | fail | 7 | 12,417 | 20 | answer None |
| 2 | t7_zc_rate | none | 0 | pass | 10 | 14,255 | 26 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 1 | fail | 6 | 10,477 | 15 | answer None |
| 2 | t8_zc_tools | inline | 0 | pass | 12 | 26,665 | 72 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | none | 1 | pass | 12 | 19,021 | 33 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 2 | fail | 12 | 27,209 | 62 | answer None |
| 2 | t9_zc_history | inline | 1 | pass | 4 | 10,499 | 12 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 2 | pass | 13 | 95,001 | 41 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 0 | pass | 5 | 12,191 | 14 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t6_zeroclaw | inline | 1 | fail | 8 | 26,766 | 35 | answer None |
| 3 | t6_zeroclaw | none | 2 | pass | 17 | 157,973 | 105 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | on_demand | 0 | fail | 11 | 37,376 | 45 | answer None |
| 3 | t7_zc_rate | inline | 0 | pass | 20 | 48,174 | 58 | answer '1000' |
| 3 | t7_zc_rate | none | 1 | pass | 14 | 22,105 | 29 | answer '1000' |
| 3 | t7_zc_rate | on_demand | 2 | pass | 16 | 35,497 | 54 | answer '1000' |
| 3 | t8_zc_tools | inline | 0 | pass | 16 | 41,061 | 84 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | none | 1 | pass | 12 | 20,956 | 52 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 2 | pass | 16 | 53,555 | 71 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | inline | 2 | pass | 5 | 16,587 | 20 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | pass | 15 | 91,985 | 34 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 5 | 12,565 | 11 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
