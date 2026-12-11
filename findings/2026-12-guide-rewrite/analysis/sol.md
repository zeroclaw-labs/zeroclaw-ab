## guide2-sol-20261210T200529Z (81 runs; models gpt-6.2-sol)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 11/12 | 0 | 54775.0 | 15.5 | 52.5 | 1632.0 | 59 | 12 | 0 |
| inline | coding | 14/15 | 0 | 23796 | 10 | 34 | 1631 | 89 | 0 | 0 |
| none | zeroclaw | 12/12 | 0 | 64358.5 | 17.0 | 53.5 | 847.0 | 65 | 11 | 0 |
| none | coding | 12/15 | 0 | 16435 | 10 | 30 | 846 | 100 | 0 | 0 |
| on_demand | zeroclaw | 10/12 | 0 | 70039.5 | 16.5 | 59.0 | 1071.0 | 61 | 12 | 12 |
| on_demand | coding | 13/15 | 0 | 16242 | 9 | 28 | 1070 | 87 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 10469.5 | 5 | 12 | 12 | 3 | 12 | 7 | 3 |
| inline | coding | 0 | 5056 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| none | zeroclaw | 0 | 9519.0 | 6 | 2 | 4 | 0 | 7 | 9 | 3 |
| none | coding | 0 | 2865 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_demand | zeroclaw | 12 | 26780.0 | 7 | 12 | 12 | 3 | 12 | 10 | 3 |
| on_demand | coding | 0 | 3183 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 1 | 1 | 1 |
| inline | coding | 1 | 1 | 1 |
| none | zeroclaw | 0 | 0 | 0 |
| none | coding | 3 | 3 | 2 |
| on_demand | zeroclaw | 2 | 2 | 2 |
| on_demand | coding | 2 | 2 | 2 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | config list/get 12 (11) |
| none | config.toml 11 (11), config list/get 1 (1) |
| on_demand | read_skill 12 (10) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | -0.006 | -13242 | -0.234 | -3 |
| none/coding | 15 | -0.281 | -4063 | -0.198 | 1 |
| on_demand/zeroclaw | 12 | 0.294 | 15570 | 0.328 | 16 |
| on_demand/coding | 15 | -0.397 | -5823 | -0.249 | -5 |

| Task | inline | none | on_demand |
|---|---|---|---|
| t1_bugfix | 3/3 | 3/3 | 3/3 |
| t2_implement | 3/3 | 2/3 | 3/3 |
| t3_data | 2/3 | 1/3 | 1/3 |
| t4_rename | 3/3 | 3/3 | 3/3 |
| t5_git | 3/3 | 3/3 | 3/3 |
| t6_zeroclaw | 2/3 | 3/3 | 3/3 |
| t7_zc_rate | 3/3 | 3/3 | 1/3 |
| t8_zc_tools | 3/3 | 3/3 | 3/3 |
| t9_zc_history | 3/3 | 3/3 | 3/3 |

