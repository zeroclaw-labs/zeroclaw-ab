## guide-sol-20261209T002336Z (81 runs; models gpt-6.2-sol)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 12/12 | 0 | 237753.0 | 17.0 | 57.5 | 2291.0 | 72 | 12 | 0 |
| inline | coding | 12/15 | 0 | 29428 | 9 | 35 | 2290 | 98 | 0 | 0 |
| none | zeroclaw | 11/12 | 0 | 60109.5 | 15.0 | 61.0 | 847.0 | 73 | 11 | 0 |
| none | coding | 12/15 | 0 | 25726 | 12 | 50 | 846 | 121 | 0 | 0 |
| on_demand | zeroclaw | 12/12 | 0 | 260931.5 | 18.0 | 67.0 | 1092.0 | 86 | 12 | 5 |
| on_demand | coding | 12/15 | 0 | 20839 | 9 | 36 | 1091 | 93 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 1066261.5 | 12 | 7 | 12 | 3 | 11 | 2 | 0 |
| inline | coding | 0 | 3853 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| none | zeroclaw | 0 | 9209.0 | 7 | 7 | 5 | 1 | 8 | 7 | 3 |
| none | coding | 0 | 5484 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_demand | zeroclaw | 5 | 1066743.5 | 12 | 7 | 11 | 3 | 11 | 7 | 0 |
| on_demand | coding | 0 | 4120 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 0 | 0 | 0 |
| inline | coding | 3 | 3 | 3 |
| none | zeroclaw | 1 | 1 | 1 |
| none | coding | 3 | 3 | 3 |
| on_demand | zeroclaw | 0 | 0 | 0 |
| on_demand | coding | 3 | 3 | 2 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | schema 12 (12) |
| none | config.toml 8 (7), config list/get 3 (3), schema 1 (1) |
| on_demand | config list/get 2 (2), schema 5 (5), read_skill 5 (5) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | -0.712 | -154318 | -0.764 | -15 |
| none/coding | 15 | -0.209 | -8654 | -0.306 | 9 |
| on_demand/zeroclaw | 12 | 0.126 | 50971 | 0.23 | 14 |
| on_demand/coding | 15 | -0.369 | -10149 | -0.377 | -4 |

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3 | 3/3 | 3/3 |
| t2_implement | 3/3 | 3/3 | 2/3 |
| t3_data | 0/3 | 0/3 | 1/3 |
| t4_rename | 3/3 | 3/3 | 3/3 |
| t5_git | 3/3 | 3/3 | 3/3 |
| t6_zeroclaw | 3/3 | 3/3 | 3/3 |
| t7_zc_rate | 3/3 | 2/3 | 3/3 |
| t8_zc_tools | 3/3 | 3/3 | 3/3 |
| t9_zc_history | 3/3 | 3/3 | 3/3 |

