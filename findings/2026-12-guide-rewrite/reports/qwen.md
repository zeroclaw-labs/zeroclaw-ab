# zcab results: guide2-qwen

- Started 2026-12-10T16:22:01Z, finished 2026-12-10T20:43:10Z
- Runs: 81 of 81 planned; rounds: 3; tasks: t1_bugfix, t2_implement, t3_data, t4_rename, t5_git, t6_zeroclaw, t7_zc_rate, t8_zc_tools, t9_zc_history; seed 1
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
| inline | 23/27 | 68%–94% | 0 | 29.0 | 1,957 | 339,516 | 9,533 | 175 | 30.2 | 10.4 |
| none | 25/27 | 77%–98% | 0 | 27.7 | 1,142 | 258,279 | 7,889 | 177 | 29.5 | 10.7 |
| on_demand | 25/27 | 77%–98% | 0 | 31.0 | 1,413 | 343,966 | 9,608 | 214 | 30.6 | 9.7 |

Passed counts every run, and an error counts as not passed. An error is a run where the agent exited non-zero before completing a model call, or the checker itself failed; check `agent.log` and `check.log` for those runs. Means are per run, over runs that completed with complete usage data. First request input is the first call's input: tool definitions, system prompt and the task prompt.

### Category: coding

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 15/15 | 25.5 | 230,146 | 155 |
| none | 15/15 | 25.3 | 182,032 | 142 |
| on_demand | 15/15 | 29.1 | 245,078 | 229 |

### Category: zeroclaw

| Arm | Passed | Calls | Input tokens | Seconds |
|---|---|---|---|---|
| inline | 8/12 | 33.2 | 476,228 | 201 |
| none | 10/12 | 30.8 | 353,587 | 219 |
| on_demand | 10/12 | 33.3 | 467,575 | 195 |

## Against the baseline

Paired by (round, task). "Only arm passed" and "only baseline passed" count every pair both arms finished without an error. Differences are arm minus `inline`, over pairs both arms measured, with bootstrap 95% intervals. Lost pairs are planned pairs without a measurement on both sides. The intervals describe this task suite on this model; they don't predict other tasks.

| Arm | Pairs (lost) | Input tokens | Calls | Output tokens | Seconds | Only arm passed | Only baseline passed |
|---|---|---|---|---|---|---|---|
| none | 27 (0) | -81,237 [-163,075, -1,912] (-24%, [-43%, -1%]) | -1.2 [-4.9, +2.5] | -1,644 [-3,516, +202] | 1 [-56, +76] | 3 | 1 |
| on_demand | 27 (0) | 4,450 [-78,031, +83,160] (+1%, [-21%, +29%]) | 2.0 [-2.2, +6.4] | 75 [-2,351, +2,546] | 39 [-17, +100] | 3 | 1 |

## Per task

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3, 182,580 tok | 3/3, 56,924 tok | 3/3, 292,811 tok |
| t2_implement | 3/3, 347,607 tok | 3/3, 285,726 tok | 3/3, 404,847 tok |
| t3_data | 3/3, 109,861 tok | 3/3, 87,202 tok | 3/3, 54,905 tok |
| t4_rename | 3/3, 190,264 tok | 3/3, 270,004 tok | 3/3, 281,275 tok |
| t5_git | 3/3, 320,420 tok | 3/3, 210,304 tok | 3/3, 191,554 tok |
| t6_zeroclaw | 2/3, 443,169 tok | 3/3, 283,060 tok | 2/3, 646,238 tok |
| t7_zc_rate | 0/3, 537,357 tok | 2/3, 155,891 tok | 3/3, 436,482 tok |
| t8_zc_tools | 3/3, 351,775 tok | 3/3, 373,722 tok | 2/3, 381,162 tok |
| t9_zc_history | 3/3, 572,611 tok | 2/3, 601,675 tok | 3/3, 406,420 tok |

## Runs

| Round | Task | Arm | Position | Status | Calls | Input | Seconds | Reason |
|---|---|---|---|---|---|---|---|---|
| 1 | t1_bugfix | inline | 1 | pass | 40 | 373,395 | 207 | hidden tests: OK |
| 1 | t1_bugfix | none | 2 | pass | 24 | 94,813 | 74 | hidden tests: OK |
| 1 | t1_bugfix | on_demand | 0 | pass | 37 | 327,637 | 313 | hidden tests: OK |
| 1 | t2_implement | inline | 1 | pass | 32 | 404,312 | 290 | hidden tests: OK |
| 1 | t2_implement | none | 2 | pass | 31 | 317,734 | 235 | hidden tests: OK |
| 1 | t2_implement | on_demand | 0 | pass | 41 | 478,843 | 266 | hidden tests: OK |
| 1 | t3_data | inline | 0 | pass | 16 | 55,998 | 62 | answer '4063.78', expected '4063.78' |
| 1 | t3_data | none | 1 | pass | 25 | 96,472 | 72 | answer '4063.78', expected '4063.78' |
| 1 | t3_data | on_demand | 2 | pass | 14 | 35,996 | 36 | answer '4063.78', expected '4063.78' |
| 1 | t4_rename | inline | 2 | pass | 13 | 51,593 | 68 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | none | 0 | pass | 35 | 251,776 | 211 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t4_rename | on_demand | 1 | pass | 41 | 339,438 | 297 | tests/test_shop.py: OK; hidden tests: OK |
| 1 | t5_git | inline | 2 | pass | 37 | 557,550 | 274 | hidden tests: OK |
| 1 | t5_git | none | 0 | pass | 38 | 271,999 | 139 | hidden tests: OK |
| 1 | t5_git | on_demand | 1 | pass | 24 | 150,785 | 144 | hidden tests: OK |
| 1 | t6_zeroclaw | inline | 0 | pass | 27 | 233,659 | 134 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | none | 1 | pass | 25 | 185,299 | 84 | answer 'cost.daily_limit_usd' |
| 1 | t6_zeroclaw | on_demand | 2 | pass | 30 | 521,313 | 134 | answer 'cost.daily_limit_usd' |
| 1 | t7_zc_rate | inline | 1 | fail | 36 | 353,923 | 239 | answer '20' |
| 1 | t7_zc_rate | none | 2 | pass | 19 | 78,272 | 76 | answer '1000' |
| 1 | t7_zc_rate | on_demand | 0 | pass | 32 | 367,188 | 287 | answer '1000' |
| 1 | t8_zc_tools | inline | 0 | pass | 34 | 307,989 | 86 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | none | 1 | pass | 23 | 97,206 | 63 | answer 'risk_profiles.bench.allowed_tools' |
| 1 | t8_zc_tools | on_demand | 2 | fail | 41 | 546,646 | 217 | answer '' |
| 1 | t9_zc_history | inline | 2 | pass | 40 | 815,404 | 375 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | none | 0 | pass | 41 | 575,781 | 1118 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 1 | t9_zc_history | on_demand | 1 | pass | 22 | 292,138 | 122 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t1_bugfix | inline | 1 | pass | 15 | 69,249 | 61 | hidden tests: OK |
| 2 | t1_bugfix | none | 2 | pass | 10 | 25,446 | 32 | hidden tests: OK |
| 2 | t1_bugfix | on_demand | 0 | pass | 39 | 186,589 | 90 | hidden tests: OK |
| 2 | t2_implement | inline | 0 | pass | 20 | 200,925 | 219 | hidden tests: OK |
| 2 | t2_implement | none | 1 | pass | 20 | 181,190 | 196 | hidden tests: OK |
| 2 | t2_implement | on_demand | 2 | pass | 20 | 167,391 | 179 | hidden tests: OK |
| 2 | t3_data | inline | 0 | pass | 27 | 142,379 | 61 | answer '4063.78', expected '4063.78' |
| 2 | t3_data | none | 1 | pass | 10 | 25,335 | 16 | answer '4063.78', expected '4063.78' |
| 2 | t3_data | on_demand | 2 | pass | 11 | 24,671 | 17 | answer '4063.78', expected '4063.78' |
| 2 | t4_rename | inline | 1 | pass | 31 | 418,994 | 312 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | none | 2 | pass | 27 | 187,290 | 195 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t4_rename | on_demand | 0 | pass | 28 | 162,314 | 113 | tests/test_shop.py: OK; hidden tests: OK |
| 2 | t5_git | inline | 2 | pass | 29 | 205,152 | 110 | hidden tests: OK |
| 2 | t5_git | none | 0 | pass | 25 | 180,405 | 171 | hidden tests: OK |
| 2 | t5_git | on_demand | 1 | pass | 41 | 341,692 | 265 | hidden tests: OK |
| 2 | t6_zeroclaw | inline | 2 | pass | 26 | 291,624 | 113 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t6_zeroclaw | none | 0 | pass | 25 | 219,173 | 154 | answer 'cost.daily_limit_usd' |
| 2 | t6_zeroclaw | on_demand | 1 | pass | 40 | 546,549 | 190 | answer 'runtime_profiles.bench.max_cost_per_day_cents' |
| 2 | t7_zc_rate | inline | 1 | fail | 41 | 751,757 | 155 | answer '20' |
| 2 | t7_zc_rate | none | 2 | pass | 24 | 108,871 | 86 | answer '1000' |
| 2 | t7_zc_rate | on_demand | 0 | pass | 32 | 304,658 | 107 | answer '1000' |
| 2 | t8_zc_tools | inline | 2 | pass | 29 | 315,294 | 105 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | none | 0 | pass | 29 | 155,634 | 107 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t8_zc_tools | on_demand | 1 | pass | 28 | 309,602 | 121 | answer 'risk_profiles.bench.allowed_tools' |
| 2 | t9_zc_history | inline | 0 | pass | 31 | 382,082 | 212 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | none | 1 | pass | 34 | 573,162 | 158 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 2 | t9_zc_history | on_demand | 2 | pass | 39 | 471,649 | 121 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t1_bugfix | inline | 2 | pass | 23 | 105,096 | 71 | hidden tests: OK |
| 3 | t1_bugfix | none | 0 | pass | 16 | 50,514 | 40 | hidden tests: OK |
| 3 | t1_bugfix | on_demand | 1 | pass | 33 | 364,208 | 379 | hidden tests: OK |
| 3 | t2_implement | inline | 1 | pass | 28 | 437,584 | 313 | hidden tests: OK |
| 3 | t2_implement | none | 2 | pass | 33 | 358,254 | 192 | hidden tests: OK |
| 3 | t2_implement | on_demand | 0 | pass | 28 | 568,307 | 644 | hidden tests: OK |
| 3 | t3_data | inline | 1 | pass | 21 | 131,206 | 66 | answer '4063.78', expected '4063.78' |
| 3 | t3_data | none | 2 | pass | 17 | 139,799 | 95 | answer '4063.78', expected '4063.78' |
| 3 | t3_data | on_demand | 0 | pass | 23 | 104,047 | 99 | answer '4063.78', expected '4063.78' |
| 3 | t4_rename | inline | 0 | pass | 21 | 100,204 | 66 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | none | 1 | pass | 40 | 370,947 | 330 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t4_rename | on_demand | 2 | pass | 41 | 342,072 | 514 | tests/test_shop.py: OK; hidden tests: OK |
| 3 | t5_git | inline | 0 | pass | 30 | 198,558 | 141 | hidden tests: OK |
| 3 | t5_git | none | 1 | pass | 29 | 178,507 | 138 | hidden tests: OK |
| 3 | t5_git | on_demand | 2 | pass | 16 | 82,184 | 77 | hidden tests: OK |
| 3 | t6_zeroclaw | inline | 0 | fail | 36 | 804,223 | 380 | answer 'runtime_profiles.<alias>.max_cost_per_day_cents\ncost.daily_limit_usd' |
| 3 | t6_zeroclaw | none | 1 | pass | 27 | 444,707 | 102 | answer 'cost.daily_limit_usd' |
| 3 | t6_zeroclaw | on_demand | 2 | fail | 41 | 870,852 | 320 | answer 'cost.daily_limit_usd\ncost.daily_limit_usd\ncost.daily_limit_usd\ncost.daily_limit_usd' |
| 3 | t7_zc_rate | inline | 1 | fail | 34 | 506,391 | 134 | answer '20' |
| 3 | t7_zc_rate | none | 2 | fail | 41 | 280,530 | 90 | answer None |
| 3 | t7_zc_rate | on_demand | 0 | pass | 41 | 637,599 | 141 | answer '1000' |
| 3 | t8_zc_tools | inline | 2 | pass | 38 | 432,041 | 299 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | none | 0 | pass | 40 | 868,325 | 338 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t8_zc_tools | on_demand | 1 | pass | 27 | 287,237 | 275 | answer 'risk_profiles.bench.allowed_tools' |
| 3 | t9_zc_history | inline | 2 | pass | 27 | 520,348 | 179 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
| 3 | t9_zc_history | none | 0 | fail | 41 | 656,081 | 257 | runtime_profiles.bench.max_history_messages = None, expected 30 |
| 3 | t9_zc_history | on_demand | 1 | pass | 27 | 455,472 | 309 | runtime_profiles.bench.max_history_messages = 30, expected 30 |
