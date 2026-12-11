## guide2-qwen-20261210T162043Z (81 runs; models qwen3.8-27b)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 8/12 | 0 | 407061.5 | 34.0 | 167.0 | 1959.0 | 123 | 12 | 0 |
| inline | coding | 15/15 | 0 | 198558 | 27 | 110 | 1958 | 158 | 5 | 0 |
| none | zeroclaw | 10/12 | 0 | 249851.5 | 28.0 | 104.5 | 1144.0 | 122 | 12 | 0 |
| none | coding | 15/15 | 0 | 180405 | 25 | 139 | 1143 | 166 | 0 | 0 |
| on_demand | zeroclaw | 10/12 | 0 | 463560.5 | 32.0 | 165.5 | 1415.0 | 101 | 12 | 8 |
| on_demand | coding | 15/15 | 0 | 186589 | 28 | 179 | 1414 | 161 | 0 | 1 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 22469.0 | 12 | 10 | 11 | 3 | 9 | 7 | 1 |
| inline | coding | 0 | 6024 | 0 | 4 | 3 | 0 | 2 | 4 | 0 |
| none | zeroclaw | 0 | 31650.0 | 8 | 7 | 5 | 2 | 7 | 11 | 2 |
| none | coding | 0 | 5151 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |
| on_demand | zeroclaw | 7 | 34326.5 | 11 | 10 | 12 | 3 | 9 | 12 | 0 |
| on_demand | coding | 1 | 4969 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 4 | 4 | 0 |
| inline | coding | 0 | 0 | 0 |
| none | zeroclaw | 2 | 2 | 0 |
| none | coding | 0 | 0 | 0 |
| on_demand | zeroclaw | 2 | 2 | 1 |
| on_demand | coding | 0 | 0 | 0 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | config.toml 1 (1), config list/get 7 (5), schema 4 (2) |
| none | config.toml 6 (6), config list/get 3 (2), schema 3 (2) |
| on_demand | config.toml 3 (3), config list/get 2 (1), schema 1 (0), read_skill 6 (6) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | -0.258 | -185222 | -0.37 | 18 |
| none/coding | 15 | -0.209 | -43803 | -0.181 | -12 |
| on_demand/zeroclaw | 12 | -0.018 | 39947 | 0.06 | -6 |
| on_demand/coding | 15 | 0.065 | -20002 | -0.123 | 74 |

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3 | 3/3 | 3/3 |
| t2_implement | 3/3 | 3/3 | 3/3 |
| t3_data | 3/3 | 3/3 | 3/3 |
| t4_rename | 3/3 | 3/3 | 3/3 |
| t5_git | 3/3 | 3/3 | 3/3 |
| t6_zeroclaw | 2/3 | 3/3 | 2/3 |
| t7_zc_rate | 0/3 | 2/3 | 3/3 |
| t8_zc_tools | 3/3 | 3/3 | 2/3 |
| t9_zc_history | 3/3 | 2/3 | 3/3 |

