# zcab results: guide-qwen

- Started 2026-12-09T00:23:40Z, finished 2026-12-09T04:03:54Z
- Runs: 81 of 81 planned; rounds: 3; tasks: t1_bugfix, t2_implement, t3_data, t4_rename, t5_git, t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
- Configured model: `qwen3.8-27b`; observed in the ledger: `qwen3.8-27b`
- Sandbox probe: ok: no host directories, no direct network, no vsock, uid 1000, no capabilities

| Arm | Binary (sha256) | Description |
|---|---|---|
| inline (baseline) | `2747e404735f` | allowed_tools = ["shell"]: guide inlined |
| none | `2747e404735f` | allowed_tools = ["shell"], builtin_skills = false: no guide |
| on_demand | `2747e404735f` | allowed_tools = ["shell", "read_skill"]: guide listed, read on demand |

## Per arm, all tasks

| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | Output tokens | Seconds | Tool calls | Policy refusals |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | 24/27 | 72%–96% | 0 | 27.5 | 2,638 | 373,003 | 9,674 | 175 | 26.8 | 9.0 |
| none | 26/27 | 82%–99% | 0 | 24.2 | 1,142 | 169,478 | 6,592 | 119 | 25.7 | 9.1 |
| on_demand | 20/27 | 55%–87% | 0 | 29.4 | 1,434 | 370,508 | 7,834 | 170 | 26.1 | 8.4 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

### Category: coding

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 15/15 | 26.4 | 281,050 | 195 |
| none | 14/15 | 22.3 | 144,514 | 105 |
| on_demand | 14/15 | 26.3 | 202,650 | 189 |

### Category: zeroclaw

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 9/12 | 28.8 | 487,945 | 149 |
| none | 12/12 | 26.6 | 200,684 | 135 |
| on_demand | 6/12 | 33.2 | 580,330 | 146 |

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 27 (0) | -203,525 [-279,120, -133,165] (-55%, [-65%, -43%]) | -3.3 [-7.0, +0.2] | -3,082 [-4,920, -1,431] | -56 [-96, -23] | 3 | 1 |
| on_demand | 27 (0) | -2,496 [-90,998, +86,281] (-1%, [-23%, +26%]) | 1.9 [-1.8, +5.5] | -1,840 [-3,826, -39] | -5 [-49, +42] | 1 | 5 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3, 120,994 tok | 3/3, 55,487 tok | 3/3, 135,605 tok |
| t2_implement | 3/3, 659,092 tok | 3/3, 334,619 tok | 2/3, 446,623 tok |
| t3_data | 3/3, 119,649 tok | 3/3, 43,315 tok | 3/3, 41,929 tok |
| t4_rename | 3/3, 257,753 tok | 3/3, 85,165 tok | 3/3, 208,764 tok |
| t5_git | 3/3, 247,764 tok | 2/3, 203,986 tok | 3/3, 180,327 tok |
| t6_zeroclaw | 3/3, 400,379 tok | 3/3, 253,543 tok | 2/3, 446,767 tok |
| t7_zc_rate | 2/3, 351,787 tok | 3/3, 64,140 tok | 1/3, 598,943 tok |
| t8_zc_tools | 1/3, 622,617 tok | 3/3, 117,121 tok | 1/3, 748,513 tok |
| t9_zc_history | 3/3, 576,995 tok | 3/3, 367,931 tok | 2/3, 527,097 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t1_bugfix | inline | 1 | pass | 19 | 99,862 | 57 | hidden tests: OK |
| 1 | t1_bugfix | none | 2 | pass | 14 | 41,237 | 46 | hidden tests: OK |
| 1 | t1_bugfix | on_demand | 0 | pass | 32 | 222,605 | 139 | hidden tests: OK |
| 1 | t2_implement | inline | 1 | pass | 32 | 542,421 | 362 | hidden tests: OK |
| 1 | t2_implement | none | 2 | pass | 25 | 325,814 | 280 | hidden tests: OK |
| 1 | t2_implement | on_demand | 0 | fail | 33 | 344,472 | 657 | agent exited 1 (check: hidden tests: FAILED (errors=2)) |
| 1 | t3_data | inline | 0 | pass | 22 | 187,465 | 104 | answer '4063.78', expected '4063.78' |
| 1 | t3_data | none | 1 | pass | 11 | 24,188 | 20 | answer '4063.78', expected '4063.78' |
| 1 | t3_data | on_demand | 2 | pass | 6 | 12,887 | 12 | answer '4063.78', expected '4063.78' |
| 1 | t4_rename | inline | 2 | pass | 41 | 431,999 | 406 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | none | 0 | pass | 14 | 53,642 | 59 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | on_demand | 1 | pass | 41 | 263,743 | 303 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t5_git | inline | 2 | pass | 32 | 299,129 | 220 | hidden tests: OK |
| 1 | t5_git | none | 0 | pass | 27 | 188,033 | 135 | hidden tests: OK |
| 1 | t5_git | on_demand | 1 | pass | 22 | 118,130 | 79 | hidden tests: OK |
| 1 | t6_zeroclaw | inline | 0 | pass | 25 | 263,290 | 75 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | none | 1 | pass | 31 | 201,108 | 92 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | on_demand | 2 | pass | 29 | 499,518 | 126 | answer 'cost.daily_limit_usd' |
| 1 | t7_zc_rate | inline | 1 | pass | 25 | 264,507 | 118 | answer '1000' |
| 1 | t7_zc_rate | none | 2 | pass | 22 | 93,720 | 175 | answer '1000' |
| 1 | t7_zc_rate | on_demand | 0 | fail | 41 | 668,820 | 185 | answer None |
| 1 | t8_zc_tools | inline | 0 | pass | 27 | 481,657 | 109 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 1 | pass | 19 | 80,122 | 85 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | on_demand | 2 | fail | 31 | 896,506 | 149 | answer 'tools.optional' |
| 1 | t9_zc_history | inline | 2 | pass | 21 | 441,866 | 138 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 28 | 185,249 | 163 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 31 | 393,047 | 106 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t1_bugfix | inline | 1 | pass | 16 | 80,126 | 62 | hidden tests: OK |
| 2 | t1_bugfix | none | 2 | pass | 21 | 77,594 | 47 | hidden tests: OK |
| 2 | t1_bugfix | on_demand | 0 | pass | 25 | 115,626 | 100 | hidden tests: OK |
| 2 | t2_implement | inline | 0 | pass | 34 | 708,168 | 526 | hidden tests: OK |
| 2 | t2_implement | none | 1 | pass | 32 | 358,695 | 232 | hidden tests: OK |
| 2 | t2_implement | on_demand | 2 | pass | 33 | 423,923 | 228 | hidden tests: OK |
| 2 | t3_data | inline | 0 | pass | 18 | 118,519 | 77 | answer '4063.78', expected '4063.78' |
| 2 | t3_data | none | 1 | pass | 15 | 65,214 | 62 | answer '4063.78', expected '4063.78' |
| 2 | t3_data | on_demand | 2 | pass | 16 | 47,416 | 37 | answer '4063.78', expected '4063.78' |
| 2 | t4_rename | inline | 1 | pass | 26 | 158,958 | 76 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | none | 2 | pass | 24 | 98,448 | 65 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | on_demand | 0 | pass | 14 | 49,052 | 48 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t5_git | inline | 2 | pass | 23 | 155,134 | 118 | hidden tests: OK |
| 2 | t5_git | none | 0 | fail | 41 | 270,742 | 170 | bad_commit.txt is None, expected '3ccd53090c2298bd829ac61ed13dbcf3c36cef0a' |
| 2 | t5_git | on_demand | 1 | pass | 41 | 264,766 | 129 | hidden tests: OK |
| 2 | t6_zeroclaw | inline | 2 | pass | 21 | 209,487 | 114 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | none | 0 | pass | 35 | 247,917 | 150 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | on_demand | 1 | fail | 33 | 721,758 | 139 | answer 'runtime_profiles.<alias>.max_cost_per_day_cents' |
| 2 | t7_zc_rate | inline | 1 | pass | 16 | 159,516 | 65 | answer '1000' |
| 2 | t7_zc_rate | none | 2 | pass | 16 | 51,519 | 61 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 0 | pass | 31 | 491,937 | 183 | answer '1000' |
| 2 | t8_zc_tools | inline | 2 | fail | 30 | 530,286 | 116 | answer 'tools.optional' |
| 2 | t8_zc_tools | none | 0 | pass | 23 | 114,959 | 82 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 1 | pass | 33 | 368,065 | 121 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t9_zc_history | inline | 0 | pass | 41 | 727,041 | 276 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 1 | pass | 36 | 437,022 | 146 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 2 | fail | 41 | 649,830 | 174 | runtime_profiles.bench.max_history_messages = None, expected 30 |
| 3 | t1_bugfix | inline | 2 | pass | 25 | 182,993 | 111 | hidden tests: OK |
| 3 | t1_bugfix | none | 0 | pass | 15 | 47,629 | 37 | hidden tests: OK |
| 3 | t1_bugfix | on_demand | 1 | pass | 16 | 68,584 | 35 | hidden tests: OK |
| 3 | t2_implement | inline | 1 | pass | 41 | 726,686 | 503 | hidden tests: OK |
| 3 | t2_implement | none | 2 | pass | 29 | 319,347 | 243 | hidden tests: OK |
| 3 | t2_implement | on_demand | 0 | pass | 37 | 571,474 | 466 | hidden tests: OK |
| 3 | t3_data | inline | 1 | pass | 13 | 52,962 | 27 | answer '4063.78', expected '4063.78' |
| 3 | t3_data | none | 2 | pass | 15 | 40,542 | 28 | answer '4063.78', expected '4063.78' |
| 3 | t3_data | on_demand | 0 | pass | 18 | 65,484 | 66 | answer '4063.78', expected '4063.78' |
| 3 | t4_rename | inline | 0 | pass | 25 | 182,301 | 134 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | none | 1 | pass | 24 | 103,404 | 64 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | on_demand | 2 | pass | 33 | 313,497 | 421 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t5_git | inline | 0 | pass | 29 | 289,028 | 148 | hidden tests: OK |
| 3 | t5_git | none | 1 | pass | 28 | 153,183 | 91 | hidden tests: OK |
| 3 | t5_git | on_demand | 2 | pass | 28 | 158,086 | 114 | hidden tests: OK |
| 3 | t6_zeroclaw | inline | 0 | pass | 37 | 728,361 | 184 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | none | 1 | pass | 36 | 311,603 | 166 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | on_demand | 2 | pass | 14 | 119,024 | 38 | answer 'cost.daily_limit_usd' |
| 3 | t7_zc_rate | inline | 1 | fail | 39 | 631,339 | 101 | answer '20' |
| 3 | t7_zc_rate | none | 2 | pass | 14 | 47,180 | 40 | answer '1000' |
| 3 | t7_zc_rate | on_demand | 0 | fail | 41 | 636,072 | 150 | answer '20' |
| 3 | t8_zc_tools | inline | 2 | fail | 37 | 855,909 | 359 | answer 'tools.optional' |
| 3 | t8_zc_tools | none | 0 | pass | 29 | 156,282 | 345 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 1 | fail | 41 | 980,968 | 275 | answer '' |
| 3 | t9_zc_history | inline | 2 | pass | 27 | 562,078 | 129 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | pass | 30 | 481,521 | 120 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 33 | 538,415 | 111 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
