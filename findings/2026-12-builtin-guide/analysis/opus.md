## guide-opus-20261209T072327Z (81 runs; models claude-opus-5-5)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 7/12 | 0 | 378084.0 | 18.0 | 33.5 | 3954.5 | 61 | 12 | 0 |
| inline | coding | 7/15 | 0 | 43393 | 8 | 17 | 3955 | 58 | 0 | 0 |
| none | zeroclaw | 10/12 | 0 | 35865.0 | 10.0 | 18.0 | 1651.5 | 44 | 6 | 0 |
| none | coding | 9/15 | 0 | 18918 | 8 | 17 | 1652 | 63 | 0 | 0 |
| on_demand | zeroclaw | 9/12 | 0 | 525740.5 | 20.0 | 38.0 | 2083.5 | 60 | 12 | 10 |
| on_demand | coding | 10/15 | 0 | 21841 | 8 | 16 | 2084 | 53 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 575244.0 | 12 | 12 | 11 | 1 | 12 | 6 | 0 |
| inline | coding | 0 | 2521 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| none | zeroclaw | 0 | 5486.0 | 3 | 6 | 3 | 3 | 6 | 11 | 0 |
| none | coding | 0 | 2254 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_demand | zeroclaw | 10 | 216058.5 | 12 | 12 | 10 | 2 | 11 | 4 | 0 |
| on_demand | coding | 0 | 1825 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 5 | 5 | 4 |
| inline | coding | 8 | 8 | 5 |
| none | zeroclaw | 2 | 2 | 2 |
| none | coding | 6 | 6 | 3 |
| on_demand | zeroclaw | 3 | 3 | 1 |
| on_demand | coding | 5 | 5 | 2 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | config list/get 4 (2), schema 8 (5) |
| none | config.toml 11 (10), config list/get 1 (0) |
| on_demand | config list/get 1 (0), schema 1 (1), read_skill 10 (8) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | -0.883 | -346136 | -0.869 | -18 |
| none/coding | 15 | -0.437 | -15112 | -0.483 | 0 |
| on_demand/zeroclaw | 12 | 0.336 | 148219 | 0.542 | 3 |
| on_demand/coding | 15 | -0.405 | -11727 | -0.43 | 0 |

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3 | 3/3 | 3/3 |
| t2_implement | 0/3 | 0/3 | 0/3 |
| t3_data | 0/3 | 0/3 | 1/3 |
| t4_rename | 3/3 | 3/3 | 3/3 |
| t5_git | 1/3 | 3/3 | 3/3 |
| t6_zeroclaw | 0/3 | 1/3 | 1/3 |
| t7_zc_rate | 2/3 | 3/3 | 3/3 |
| t8_zc_tools | 2/3 | 3/3 | 2/3 |
| t9_zc_history | 3/3 | 3/3 | 3/3 |

