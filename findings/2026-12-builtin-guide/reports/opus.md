# zcab results: guide-opus

- Started 2026-12-09T07:23:30Z, finished 2026-12-09T07:57:05Z
- Runs: 81 of 81 planned; rounds: 3; tasks: t1_bugfix, t2_implement, t3_data, t4_rename, t5_git, t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `claude-opus-5-5`; observed in the ledger: `claude-opus-5-5`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| inline (baseline) | `2747e404735f` | allowed_tools = ["shell"]: guide inlined |
| none | `2747e404735f` | allowed_tools = ["shell"], builtin_skills = false: no guide |
| on_demand | `2747e404735f` | allowed_tools = ["shell", "read_skill"]: guide listed, read on demand |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | 14/27 | 34%–69% | 0 | 12.3 | 3,952 | 226,038 | 2,144 | 26 | 14.5 | 4.4 |
| none | 19/27 | 52%–84% | 0 | 9.4 | 1,649 | 36,939 | 1,493 | 18 | 10.5 | 4.0 |
| on_demand | 19/27 | 52%–84% | 0 | 13.2 | 2,081 | 284,721 | 2,139 | 27 | 16.2 | 4.2 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

### Category: coding

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 7/15 | 8.0 | 42,202 | 17 |
| none | 9/15 | 8.1 | 23,740 | 17 |
| on_demand | 10/15 | 7.5 | 25,130 | 17 |

### Category: zeroclaw

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 7/12 | 17.7 | 455,833 | 38 |
| none | 10/12 | 10.9 | 53,437 | 20 |
| on_demand | 9/12 | 20.3 | 609,210 | 40 |

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 27 (0) | -189,099 [-291,863, -97,857] (-84%, [-88%, -76%]) | -2.9 [-4.4, -1.4] | -651 [-939, -377] | -8 [-12, -4] | 5 | 0 |
| on_demand | 27 (0) | 58,683 [-16,711, +139,134] (+26%, [-8%, +69%]) | 0.9 [-0.3, +2.2] | -6 [-187, +190] | 1 [-2, +4] | 6 | 1 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3, 28,036 tok | 3/3, 16,711 tok | 3/3, 20,882 tok |
| t2_implement | 0/3, 20,707 tok | 0/3, 9,856 tok | 0/3, 10,560 tok |
| t3_data | 0/3, 44,145 tok | 0/3, 19,198 tok | 1/3, 21,811 tok |
| t4_rename | 3/3, 53,172 tok | 3/3, 29,439 tok | 3/3, 27,347 tok |
| t5_git | 1/3, 64,949 tok | 3/3, 43,499 tok | 3/3, 45,048 tok |
| t6_zeroclaw | 0/3, 856,161 tok | 1/3, 116,827 tok | 1/3, 1,056,885 tok |
| t7_zc_rate | 2/3, 144,213 tok | 3/3, 32,691 tok | 3/3, 345,280 tok |
| t8_zc_tools | 2/3, 592,518 tok | 3/3, 27,246 tok | 2/3, 438,694 tok |
| t9_zc_history | 3/3, 230,439 tok | 3/3, 36,983 tok | 3/3, 595,982 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t1_bugfix | inline | 1 | pass | 7 | 32,911 | 12 | hidden tests: OK |
| 1 | t1_bugfix | none | 2 | pass | 7 | 17,799 | 17 | hidden tests: OK |
| 1 | t1_bugfix | on_demand | 0 | pass | 9 | 26,639 | 16 | hidden tests: OK |
| 1 | t2_implement | inline | 1 | fail | 4 | 20,242 | 20 | hidden tests: FAILED (errors=2) |
| 1 | t2_implement | none | 2 | fail | 4 | 10,460 | 18 | hidden tests: FAILED (errors=2) |
| 1 | t2_implement | on_demand | 0 | fail | 3 | 7,712 | 16 | hidden tests: FAILED (errors=2) |
| 1 | t3_data | inline | 0 | fail | 9 | 43,393 | 18 | answer None, expected '4063.78' |
| 1 | t3_data | none | 1 | fail | 9 | 22,328 | 15 | answer None, expected '4063.78' |
| 1 | t3_data | on_demand | 2 | fail | 8 | 22,248 | 13 | answer None, expected '4063.78' |
| 1 | t4_rename | inline | 2 | pass | 12 | 69,157 | 23 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | none | 0 | pass | 10 | 31,749 | 18 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | on_demand | 1 | pass | 8 | 27,731 | 16 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t5_git | inline | 2 | fail | 10 | 51,100 | 21 | bad_commit.txt is None, expected '3ccd53090c2298bd829ac61ed13dbcf3c36cef0a' |
| 1 | t5_git | none | 0 | pass | 12 | 51,029 | 28 | hidden tests: OK |
| 1 | t5_git | on_demand | 1 | pass | 11 | 49,935 | 27 | hidden tests: OK |
| 1 | t6_zeroclaw | inline | 0 | fail | 20 | 832,893 | 41 | answer None |
| 1 | t6_zeroclaw | none | 1 | pass | 15 | 76,082 | 27 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 1 | t6_zeroclaw | on_demand | 2 | fail | 22 | 913,469 | 49 | answer 'runtime_profiles.<alias>.max_cost_per_day_cents' |
| 1 | t7_zc_rate | inline | 1 | fail | 15 | 108,806 | 31 | answer None |
| 1 | t7_zc_rate | none | 2 | pass | 10 | 26,343 | 16 | answer '1000' |
| 1 | t7_zc_rate | on_demand | 0 | pass | 18 | 321,679 | 35 | answer '1000' |
| 1 | t8_zc_tools | inline | 0 | pass | 18 | 568,237 | 40 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 1 | pass | 10 | 28,363 | 16 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | on_demand | 2 | pass | 18 | 500,158 | 32 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t9_zc_history | inline | 2 | pass | 15 | 168,362 | 30 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 10 | 42,385 | 19 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 20 | 551,323 | 41 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t1_bugfix | inline | 1 | pass | 6 | 28,270 | 9 | hidden tests: OK |
| 2 | t1_bugfix | none | 2 | pass | 7 | 15,892 | 10 | hidden tests: OK |
| 2 | t1_bugfix | on_demand | 0 | pass | 6 | 16,543 | 10 | hidden tests: OK |
| 2 | t2_implement | inline | 0 | fail | 5 | 22,143 | 17 | hidden tests: FAILED (errors=2) |
| 2 | t2_implement | none | 1 | fail | 3 | 6,404 | 15 | hidden tests: FAILED (errors=2) |
| 2 | t2_implement | on_demand | 2 | fail | 4 | 12,630 | 22 | hidden tests: FAILED (errors=2) |
| 2 | t3_data | inline | 0 | fail | 9 | 42,773 | 14 | answer None, expected '4063.78' |
| 2 | t3_data | none | 1 | fail | 7 | 16,347 | 11 | answer None, expected '4063.78' |
| 2 | t3_data | on_demand | 2 | pass | 8 | 21,344 | 12 | answer '4063.78', expected '4063.78' |
| 2 | t4_rename | inline | 1 | pass | 8 | 44,919 | 14 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | none | 2 | pass | 8 | 22,023 | 14 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | on_demand | 0 | pass | 10 | 36,521 | 17 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t5_git | inline | 2 | pass | 16 | 95,532 | 26 | hidden tests: OK |
| 2 | t5_git | none | 0 | pass | 12 | 41,733 | 23 | hidden tests: OK |
| 2 | t5_git | on_demand | 1 | pass | 11 | 41,334 | 23 | hidden tests: OK |
| 2 | t6_zeroclaw | inline | 2 | fail | 21 | 875,253 | 54 | answer 'runtime_profiles.<alias>.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | none | 0 | fail | 13 | 76,692 | 27 | answer None |
| 2 | t6_zeroclaw | on_demand | 1 | pass | 24 | 821,830 | 48 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t7_zc_rate | inline | 1 | pass | 18 | 167,128 | 32 | answer '1000' |
| 2 | t7_zc_rate | none | 2 | pass | 11 | 33,904 | 20 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 0 | pass | 20 | 383,909 | 34 | answer '1000' |
| 2 | t8_zc_tools | inline | 2 | pass | 21 | 748,636 | 35 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | none | 0 | pass | 9 | 27,549 | 18 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 1 | fail | 15 | 256,643 | 27 | answer None |
| 2 | t9_zc_history | inline | 0 | pass | 15 | 295,486 | 31 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 1 | pass | 9 | 38,071 | 14 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 2 | pass | 16 | 418,376 | 26 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t1_bugfix | inline | 2 | pass | 5 | 22,928 | 12 | hidden tests: OK |
| 3 | t1_bugfix | none | 0 | pass | 7 | 16,441 | 11 | hidden tests: OK |
| 3 | t1_bugfix | on_demand | 1 | pass | 7 | 19,463 | 11 | hidden tests: OK |
| 3 | t2_implement | inline | 1 | fail | 4 | 19,736 | 19 | hidden tests: FAILED (errors=2) |
| 3 | t2_implement | none | 2 | fail | 5 | 12,703 | 21 | hidden tests: FAILED (errors=2) |
| 3 | t2_implement | on_demand | 0 | fail | 4 | 11,339 | 17 | hidden tests: FAILED (errors=2) |
| 3 | t3_data | inline | 1 | fail | 8 | 46,268 | 13 | answer None, expected '4063.78' |
| 3 | t3_data | none | 2 | fail | 8 | 18,918 | 13 | answer None, expected '4063.78' |
| 3 | t3_data | on_demand | 0 | fail | 8 | 21,841 | 12 | answer None, expected '4063.78' |
| 3 | t4_rename | inline | 0 | pass | 8 | 45,441 | 14 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | none | 1 | pass | 11 | 34,545 | 17 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | on_demand | 2 | pass | 6 | 17,789 | 13 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t5_git | inline | 0 | fail | 9 | 48,216 | 21 | bad_commit.txt is None, expected '3ccd53090c2298bd829ac61ed13dbcf3c36cef0a' |
| 3 | t5_git | none | 1 | pass | 12 | 37,734 | 25 | hidden tests: OK |
| 3 | t5_git | on_demand | 2 | pass | 10 | 43,874 | 23 | hidden tests: OK |
| 3 | t6_zeroclaw | inline | 0 | fail | 20 | 860,337 | 46 | answer '' |
| 3 | t6_zeroclaw | none | 1 | fail | 14 | 197,708 | 31 | answer None |
| 3 | t6_zeroclaw | on_demand | 2 | fail | 32 | 1,435,356 | 72 | answer 'runtime_profiles.<alias>.max_cost_per_day_cents' |
| 3 | t7_zc_rate | inline | 1 | pass | 16 | 156,704 | 31 | answer '1000' |
| 3 | t7_zc_rate | none | 2 | pass | 13 | 37,826 | 18 | answer '1000' |
| 3 | t7_zc_rate | on_demand | 0 | pass | 19 | 330,252 | 39 | answer '1000' |
| 3 | t8_zc_tools | inline | 2 | fail | 19 | 460,682 | 55 | answer '' |
| 3 | t8_zc_tools | none | 0 | pass | 9 | 25,825 | 17 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 1 | pass | 20 | 559,281 | 44 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | inline | 2 | pass | 14 | 227,469 | 27 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | pass | 8 | 30,493 | 13 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 20 | 818,248 | 37 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
