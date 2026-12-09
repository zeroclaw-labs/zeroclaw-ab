## guide-qwen-20261209T002336Z (81 runs; models qwen3.8-27b)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 9/12 | 0 | 505971.5 | 27.0 | 117.0 | 2640.0 | 90 | 12 | 0 |
| inline | coding | 15/15 | 0 | 182993 | 25 | 118 | 2639 | 153 | 1 | 0 |
| none | zeroclaw | 12/12 | 0 | 170765.5 | 28.5 | 133.0 | 1144.0 | 102 | 10 | 0 |
| none | coding | 14/15 | 0 | 98448 | 24 | 64 | 1143 | 144 | 0 | 0 |
| on_demand | zeroclaw | 6/12 | 0 | 587243.5 | 33.0 | 144.0 | 1436.0 | 87 | 12 | 1 |
| on_demand | coding | 14/15 | 0 | 158086 | 28 | 114 | 1435 | 139 | 0 | 2 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 27114.0 | 11 | 9 | 10 | 3 | 9 | 8 | 1 |
| inline | coding | 0 | 5296 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |
| none | zeroclaw | 0 | 6094.5 | 5 | 5 | 3 | 2 | 5 | 10 | 2 |
| none | coding | 0 | 4424 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_demand | zeroclaw | 1 | 30016.5 | 10 | 8 | 11 | 3 | 6 | 9 | 0 |
| on_demand | coding | 1 | 3909 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 3 | 3 | 0 |
| inline | coding | 0 | 0 | 0 |
| none | zeroclaw | 0 | 0 | 0 |
| none | coding | 1 | 1 | 1 |
| on_demand | zeroclaw | 6 | 6 | 1 |
| on_demand | coding | 1 | 1 | 0 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | config list/get 2 (1), schema 10 (8) |
| none | config.toml 8 (8), config list/get 2 (2), schema 2 (2) |
| on_demand | config.toml 3 (1), config list/get 2 (2), schema 6 (2), read_skill 1 (1) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | -0.589 | -273318 | -0.613 | -13 |
| none/coding | 15 | -0.486 | -111096 | -0.45 | -90 |
| on_demand/zeroclaw | 12 | 0.189 | 64896 | 0.077 | -2 |
| on_demand/coding | 15 | -0.279 | -114409 | -0.389 | -6 |

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3 | 3/3 | 3/3 |
| t2_implement | 3/3 | 3/3 | 2/3 |
| t3_data | 3/3 | 3/3 | 3/3 |
| t4_rename | 3/3 | 3/3 | 3/3 |
| t5_git | 3/3 | 2/3 | 3/3 |
| t6_zeroclaw | 3/3 | 3/3 | 2/3 |
| t7_zc_rate | 2/3 | 3/3 | 1/3 |
| t8_zc_tools | 1/3 | 3/3 | 1/3 |
| t9_zc_history | 3/3 | 3/3 | 2/3 |

