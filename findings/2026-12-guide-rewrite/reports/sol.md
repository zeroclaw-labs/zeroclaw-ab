# zcab results: guide2-sol

- Started 2026-12-10T20:05:35Z, finished 2026-12-10T21:25:14Z
- Runs: 81 of 81 planned; rounds: 3; tasks: t1_bugfix, t2_implement, t3_data, t4_rename, t5_git, t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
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
| inline | 25/27 | 77%–98% | 0 | 13.5 | 1,630 | 58,133 | 1,291 | 55 | 15.0 | 5.5 |
| none | 24/27 | 72%–96% | 0 | 15.3 | 845 | 51,062 | 1,048 | 54 | 17.1 | 6.1 |
| on_demand | 23/27 | 68%–94% | 0 | 13.1 | 1,069 | 58,336 | 1,220 | 59 | 14.3 | 5.5 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

### Category: coding

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 14/15 | 12.5 | 44,035 | 53 |
| none | 12/15 | 12.9 | 31,679 | 54 |
| on_demand | 13/15 | 10.6 | 26,572 | 48 |

### Category: zeroclaw

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 11/12 | 14.7 | 75,756 | 58 |
| none | 12/12 | 18.3 | 75,291 | 55 |
| on_demand | 10/12 | 16.3 | 98,041 | 74 |

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 27 (0) | -7,071 [-24,613, +12,017] (-12%, [-36%, +26%]) | 1.9 [-0.6, +4.1] | -243 [-543, -3] | -1 [-14, +12] | 1 | 2 |
| on_demand | 27 (0) | 202 [-15,903, +17,933] (+0%, [-25%, +36%]) | -0.3 [-2.3, +1.5] | -71 [-328, +148] | 4 [-5, +13] | 1 | 3 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3, 21,064 tok | 3/3, 13,740 tok | 3/3, 15,078 tok |
| t2_implement | 3/3, 99,613 tok | 2/3, 54,122 tok | 3/3, 49,953 tok |
| t3_data | 2/3, 10,508 tok | 1/3, 10,495 tok | 1/3, 12,118 tok |
| t4_rename | 3/3, 25,431 tok | 3/3, 20,567 tok | 3/3, 15,702 tok |
| t5_git | 3/3, 63,560 tok | 3/3, 59,469 tok | 3/3, 40,007 tok |
| t6_zeroclaw | 2/3, 165,638 tok | 3/3, 111,188 tok | 3/3, 156,626 tok |
| t7_zc_rate | 3/3, 57,405 tok | 3/3, 28,713 tok | 1/3, 55,157 tok |
| t8_zc_tools | 3/3, 41,882 tok | 3/3, 28,887 tok | 3/3, 114,653 tok |
| t9_zc_history | 3/3, 38,100 tok | 3/3, 132,377 tok | 3/3, 65,727 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t1_bugfix | inline | 1 | pass | 10 | 23,796 | 24 | hidden tests: OK |
| 1 | t1_bugfix | none | 2 | pass | 9 | 13,273 | 27 | hidden tests: OK |
| 1 | t1_bugfix | on_demand | 0 | pass | 9 | 14,893 | 18 | hidden tests: OK |
| 1 | t2_implement | inline | 1 | pass | 17 | 61,425 | 68 | hidden tests: OK |
| 1 | t2_implement | none | 2 | pass | 25 | 89,563 | 92 | hidden tests: OK |
| 1 | t2_implement | on_demand | 0 | pass | 15 | 55,677 | 77 | hidden tests: OK |
| 1 | t3_data | inline | 0 | pass | 4 | 7,493 | 15 | answer '4063.78', expected '4063.78' |
| 1 | t3_data | none | 1 | fail | 7 | 9,509 | 27 | answer None, expected '4063.78' |
| 1 | t3_data | on_demand | 2 | pass | 5 | 6,916 | 16 | answer '4063.78', expected '4063.78' |
| 1 | t4_rename | inline | 2 | pass | 7 | 20,498 | 21 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | none | 0 | pass | 10 | 16,435 | 25 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | on_demand | 1 | pass | 8 | 14,675 | 25 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t5_git | inline | 2 | pass | 18 | 66,517 | 68 | hidden tests: OK |
| 1 | t5_git | none | 0 | pass | 20 | 46,900 | 46 | hidden tests: OK |
| 1 | t5_git | on_demand | 1 | pass | 13 | 38,912 | 83 | hidden tests: OK |
| 1 | t6_zeroclaw | inline | 0 | pass | 24 | 193,958 | 66 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t6_zeroclaw | none | 1 | pass | 24 | 97,337 | 57 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t6_zeroclaw | on_demand | 2 | pass | 17 | 121,925 | 59 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t7_zc_rate | inline | 1 | pass | 19 | 59,891 | 73 | answer '1000' |
| 1 | t7_zc_rate | none | 2 | pass | 16 | 24,384 | 46 | answer '1000' |
| 1 | t7_zc_rate | on_demand | 0 | pass | 15 | 47,527 | 53 | answer '1000' |
| 1 | t8_zc_tools | inline | 0 | pass | 10 | 29,264 | 29 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 1 | pass | 16 | 29,726 | 47 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | on_demand | 2 | pass | 22 | 68,963 | 64 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | inline | 2 | pass | 8 | 51,869 | 142 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 15 | 99,028 | 83 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 10 | 38,951 | 183 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t1_bugfix | inline | 1 | pass | 9 | 19,317 | 21 | hidden tests: OK |
| 2 | t1_bugfix | none | 2 | pass | 11 | 16,797 | 26 | hidden tests: OK |
| 2 | t1_bugfix | on_demand | 0 | pass | 9 | 15,255 | 24 | hidden tests: OK |
| 2 | t2_implement | inline | 0 | pass | 25 | 109,676 | 139 | hidden tests: OK |
| 2 | t2_implement | none | 1 | fail | 6 | 11,232 | 51 | hidden tests: FAILED (errors=2) |
| 2 | t2_implement | on_demand | 2 | pass | 14 | 45,743 | 119 | hidden tests: OK |
| 2 | t3_data | inline | 0 | fail | 7 | 14,712 | 30 | answer None, expected '4063.78' |
| 2 | t3_data | none | 1 | fail | 8 | 11,096 | 30 | answer None, expected '4063.78' |
| 2 | t3_data | on_demand | 2 | fail | 10 | 16,242 | 27 | answer None, expected '4063.78' |
| 2 | t4_rename | inline | 1 | pass | 10 | 36,244 | 34 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | none | 2 | pass | 11 | 32,606 | 52 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | on_demand | 0 | pass | 9 | 17,663 | 21 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t5_git | inline | 2 | pass | 13 | 46,222 | 64 | hidden tests: OK |
| 2 | t5_git | none | 0 | pass | 21 | 63,343 | 164 | hidden tests: OK |
| 2 | t5_git | on_demand | 1 | pass | 14 | 39,465 | 45 | hidden tests: OK |
| 2 | t6_zeroclaw | inline | 2 | fail | 16 | 95,638 | 59 | answer None |
| 2 | t6_zeroclaw | none | 0 | pass | 22 | 90,212 | 73 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | on_demand | 1 | pass | 17 | 142,551 | 55 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t7_zc_rate | inline | 1 | pass | 16 | 54,435 | 46 | answer '1000' |
| 2 | t7_zc_rate | none | 2 | pass | 14 | 23,251 | 72 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 0 | fail | 16 | 71,116 | 109 | answer None |
| 2 | t8_zc_tools | inline | 2 | pass | 15 | 55,115 | 41 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | none | 0 | pass | 14 | 22,769 | 33 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 1 | pass | 22 | 219,269 | 61 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t9_zc_history | inline | 0 | pass | 10 | 34,245 | 29 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 1 | pass | 15 | 112,263 | 36 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 2 | pass | 14 | 97,501 | 48 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t1_bugfix | inline | 2 | pass | 9 | 20,078 | 33 | hidden tests: OK |
| 3 | t1_bugfix | none | 0 | pass | 8 | 11,150 | 22 | hidden tests: OK |
| 3 | t1_bugfix | on_demand | 1 | pass | 8 | 15,085 | 56 | hidden tests: OK |
| 3 | t2_implement | inline | 1 | pass | 26 | 127,739 | 144 | hidden tests: OK |
| 3 | t2_implement | none | 2 | pass | 19 | 61,572 | 72 | hidden tests: OK |
| 3 | t2_implement | on_demand | 0 | pass | 14 | 48,438 | 95 | hidden tests: OK |
| 3 | t3_data | inline | 1 | pass | 5 | 9,319 | 15 | answer '4063.78', expected '4063.78' |
| 3 | t3_data | none | 2 | pass | 8 | 10,879 | 21 | answer '4063.78', expected '4063.78' |
| 3 | t3_data | on_demand | 0 | fail | 8 | 13,197 | 28 | answer None, expected '4063.78' |
| 3 | t4_rename | inline | 0 | pass | 8 | 19,550 | 37 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | none | 1 | pass | 8 | 12,660 | 26 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | on_demand | 2 | pass | 8 | 14,768 | 26 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t5_git | inline | 0 | pass | 20 | 77,941 | 84 | hidden tests: OK |
| 3 | t5_git | none | 1 | pass | 23 | 68,165 | 126 | hidden tests: OK |
| 3 | t5_git | on_demand | 2 | pass | 15 | 41,644 | 61 | hidden tests: OK |
| 3 | t6_zeroclaw | inline | 0 | pass | 18 | 207,318 | 65 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 3 | t6_zeroclaw | none | 1 | pass | 18 | 146,015 | 58 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | on_demand | 2 | pass | 22 | 205,403 | 111 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 3 | t7_zc_rate | inline | 1 | pass | 19 | 57,889 | 66 | answer '1000' |
| 3 | t7_zc_rate | none | 2 | pass | 20 | 38,505 | 50 | answer '1000' |
| 3 | t7_zc_rate | on_demand | 0 | fail | 14 | 46,829 | 44 | answer None |
| 3 | t8_zc_tools | inline | 2 | pass | 14 | 41,266 | 40 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | none | 0 | pass | 19 | 34,165 | 41 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 1 | pass | 17 | 55,726 | 59 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | inline | 2 | pass | 7 | 28,185 | 36 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | pass | 27 | 185,839 | 60 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 10 | 60,729 | 39 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
