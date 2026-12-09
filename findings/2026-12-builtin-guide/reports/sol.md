# zcab results: guide-sol

- Started 2026-12-09T00:23:40Z, finished 2026-12-09T01:46:23Z
- Runs: 81 of 81 planned; rounds: 3; tasks: t1_bugfix, t2_implement, t3_data, t4_rename, t5_git, t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `gpt-6.2-sol`; observed in the ledger: `gpt-6.2-sol`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| inline (baseline) | `2747e404735f` | allowed_tools = ["shell"]: guide inlined |
| none | `2747e404735f` | allowed_tools = ["shell"], builtin_skills = false: no guide |
| on_demand | `2747e404735f` | allowed_tools = ["shell", "read_skill"]: guide listed, read on demand |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | 24/27 | 72%–96% | 0 | 15.3 | 2,289 | 143,791 | 1,339 | 57 | 18.6 | 6.3 |
| none | 23/27 | 68%–94% | 0 | 15.8 | 845 | 57,050 | 1,328 | 55 | 17.6 | 7.2 |
| on_demand | 24/27 | 72%–96% | 0 | 15.8 | 1,090 | 146,464 | 1,490 | 61 | 20.1 | 6.6 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

### Category: coding

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 12/15 | 13.9 | 56,116 | 47 |
| none | 12/15 | 15.5 | 44,379 | 56 |
| on_demand | 12/15 | 12.3 | 35,432 | 43 |

### Category: zeroclaw

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 12/12 | 17.1 | 253,386 | 69 |
| none | 11/12 | 16.2 | 72,888 | 54 |
| on_demand | 12/12 | 20.2 | 285,253 | 84 |

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 27 (0) | -86,742 [-133,581, -45,728] (-60%, [-73%, -43%]) | 0.5 [-2.1, +2.8] | -11 [-257, +227] | -2 [-16, +11] | 0 | 1 |
| on_demand | 27 (0) | 2,673 [-39,275, +46,111] (+2%, [-26%, +34%]) | 0.4 [-2.6, +3.2] | 151 [-114, +384] | 4 [-8, +16] | 1 | 1 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3, 24,666 tok | 3/3, 16,018 tok | 3/3, 15,397 tok |
| t2_implement | 3/3, 107,979 tok | 3/3, 89,472 tok | 2/3, 65,186 tok |
| t3_data | 0/3, 21,429 tok | 0/3, 13,859 tok | 1/3, 19,202 tok |
| t4_rename | 3/3, 28,685 tok | 3/3, 34,314 tok | 3/3, 20,217 tok |
| t5_git | 3/3, 97,819 tok | 3/3, 68,230 tok | 3/3, 57,158 tok |
| t6_zeroclaw | 3/3, 329,855 tok | 3/3, 88,925 tok | 3/3, 339,744 tok |
| t7_zc_rate | 3/3, 251,408 tok | 2/3, 19,972 tok | 3/3, 277,834 tok |
| t8_zc_tools | 3/3, 235,125 tok | 3/3, 78,062 tok | 3/3, 326,918 tok |
| t9_zc_history | 3/3, 197,155 tok | 3/3, 104,593 tok | 3/3, 196,517 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t1_bugfix | inline | 1 | pass | 8 | 22,438 | 19 | hidden tests: OK |
| 1 | t1_bugfix | none | 2 | pass | 11 | 15,222 | 23 | hidden tests: OK |
| 1 | t1_bugfix | on_demand | 0 | pass | 12 | 20,839 | 40 | hidden tests: OK |
| 1 | t2_implement | inline | 1 | pass | 18 | 92,131 | 83 | hidden tests: OK |
| 1 | t2_implement | none | 2 | pass | 30 | 126,773 | 133 | hidden tests: OK |
| 1 | t2_implement | on_demand | 0 | pass | 32 | 149,581 | 126 | hidden tests: OK |
| 1 | t3_data | inline | 0 | fail | 8 | 23,115 | 42 | answer None, expected '4063.78' |
| 1 | t3_data | none | 1 | fail | 10 | 13,455 | 32 | answer None, expected '4063.78' |
| 1 | t3_data | on_demand | 2 | fail | 8 | 12,966 | 22 | answer None, expected '4063.78' |
| 1 | t4_rename | inline | 2 | pass | 8 | 25,462 | 26 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | none | 0 | pass | 8 | 17,402 | 25 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | on_demand | 1 | pass | 9 | 16,107 | 24 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t5_git | inline | 2 | pass | 23 | 101,006 | 45 | hidden tests: OK |
| 1 | t5_git | none | 0 | pass | 23 | 76,806 | 71 | hidden tests: OK |
| 1 | t5_git | on_demand | 1 | pass | 20 | 62,884 | 51 | hidden tests: OK |
| 1 | t6_zeroclaw | inline | 0 | pass | 17 | 277,061 | 144 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | none | 1 | pass | 23 | 69,051 | 64 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | on_demand | 2 | pass | 35 | 578,232 | 257 | answer 'cost.daily_limit_usd' |
| 1 | t7_zc_rate | inline | 1 | pass | 27 | 404,891 | 125 | answer '1000' |
| 1 | t7_zc_rate | none | 2 | fail | 9 | 11,415 | 24 | answer None |
| 1 | t7_zc_rate | on_demand | 0 | pass | 21 | 266,221 | 76 | answer '1000' |
| 1 | t8_zc_tools | inline | 0 | pass | 16 | 203,019 | 60 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 1 | pass | 24 | 157,535 | 71 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | on_demand | 2 | pass | 19 | 255,642 | 84 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | inline | 2 | pass | 11 | 161,350 | 47 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 14 | 102,470 | 86 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 13 | 229,499 | 72 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t1_bugfix | inline | 1 | pass | 10 | 28,273 | 21 | hidden tests: OK |
| 2 | t1_bugfix | none | 2 | pass | 12 | 19,619 | 50 | hidden tests: OK |
| 2 | t1_bugfix | on_demand | 0 | pass | 7 | 10,605 | 20 | hidden tests: OK |
| 2 | t2_implement | inline | 0 | pass | 16 | 64,888 | 71 | hidden tests: OK |
| 2 | t2_implement | none | 1 | pass | 20 | 79,981 | 98 | hidden tests: OK |
| 2 | t2_implement | on_demand | 2 | pass | 11 | 30,785 | 57 | hidden tests: OK |
| 2 | t3_data | inline | 0 | fail | 8 | 22,899 | 24 | answer None, expected '4063.78' |
| 2 | t3_data | none | 1 | fail | 9 | 12,682 | 29 | answer None, expected '4063.78' |
| 2 | t3_data | on_demand | 2 | pass | 9 | 33,692 | 25 | answer '4063.78', expected '4063.78' |
| 2 | t4_rename | inline | 1 | pass | 9 | 31,166 | 35 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | none | 2 | pass | 8 | 25,726 | 25 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | on_demand | 0 | pass | 7 | 19,496 | 27 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t5_git | inline | 2 | pass | 22 | 95,898 | 59 | hidden tests: OK |
| 2 | t5_git | none | 0 | pass | 20 | 55,276 | 58 | hidden tests: OK |
| 2 | t5_git | on_demand | 1 | pass | 19 | 58,255 | 45 | hidden tests: OK |
| 2 | t6_zeroclaw | inline | 2 | pass | 14 | 246,561 | 46 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | none | 0 | pass | 20 | 149,768 | 65 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | on_demand | 1 | pass | 17 | 295,880 | 63 | answer 'cost.daily_limit_usd' |
| 2 | t7_zc_rate | inline | 1 | pass | 19 | 131,851 | 70 | answer '1000' |
| 2 | t7_zc_rate | none | 2 | pass | 14 | 26,158 | 64 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 0 | pass | 27 | 375,810 | 70 | answer '1000' |
| 2 | t8_zc_tools | inline | 2 | pass | 20 | 273,412 | 72 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | none | 0 | pass | 13 | 25,482 | 34 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 1 | pass | 24 | 384,087 | 95 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t9_zc_history | inline | 0 | pass | 12 | 261,165 | 44 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 1 | pass | 16 | 130,307 | 37 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 2 | pass | 15 | 183,849 | 57 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t1_bugfix | inline | 2 | pass | 8 | 23,288 | 28 | hidden tests: OK |
| 3 | t1_bugfix | none | 0 | pass | 9 | 13,213 | 19 | hidden tests: OK |
| 3 | t1_bugfix | on_demand | 1 | pass | 9 | 14,747 | 34 | hidden tests: OK |
| 3 | t2_implement | inline | 1 | pass | 33 | 166,917 | 134 | hidden tests: OK |
| 3 | t2_implement | none | 2 | pass | 18 | 61,662 | 79 | hidden tests: OK |
| 3 | t2_implement | on_demand | 0 | fail | 7 | 15,192 | 49 | hidden tests: FAILED (errors=2) |
| 3 | t3_data | inline | 1 | fail | 7 | 18,272 | 22 | answer None, expected '4063.78' |
| 3 | t3_data | none | 2 | fail | 10 | 15,441 | 38 | answer None, expected '4063.78' |
| 3 | t3_data | on_demand | 0 | fail | 7 | 10,949 | 26 | answer None, expected '4063.78' |
| 3 | t4_rename | inline | 0 | pass | 9 | 29,428 | 28 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | none | 1 | pass | 21 | 59,813 | 85 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | on_demand | 2 | pass | 11 | 25,047 | 36 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t5_git | inline | 0 | pass | 22 | 96,552 | 66 | hidden tests: OK |
| 3 | t5_git | none | 1 | pass | 23 | 72,609 | 68 | hidden tests: OK |
| 3 | t5_git | on_demand | 2 | pass | 16 | 50,336 | 59 | hidden tests: OK |
| 3 | t6_zeroclaw | inline | 0 | pass | 20 | 465,944 | 51 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | none | 1 | pass | 19 | 47,957 | 43 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | on_demand | 2 | pass | 15 | 145,120 | 56 | answer 'cost.daily_limit_usd' |
| 3 | t7_zc_rate | inline | 1 | pass | 17 | 217,481 | 68 | answer '1000' |
| 3 | t7_zc_rate | none | 2 | pass | 13 | 22,343 | 58 | answer '1000' |
| 3 | t7_zc_rate | on_demand | 0 | pass | 17 | 191,472 | 48 | answer '1000' |
| 3 | t8_zc_tools | inline | 2 | pass | 18 | 228,945 | 55 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | none | 0 | pass | 18 | 51,168 | 64 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 1 | pass | 24 | 341,026 | 64 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | inline | 2 | pass | 14 | 168,949 | 49 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | pass | 12 | 81,003 | 40 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 15 | 176,202 | 63 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
