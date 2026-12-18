## guidefix-sol-20261211T005846Z (36 runs; models gpt-6.2-sol)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 10/12 | 0 | 33913.5 | 12.0 | 57.0 | 1632.0 | 46 | 12 | 0 |
| inline | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |
| none | zeroclaw | 11/12 | 0 | 48681.0 | 13.5 | 46.0 | 847.0 | 65 | 10 | 0 |
| none | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |
| on_demand | zeroclaw | 7/12 | 0 | 31712.5 | 11.5 | 52.5 | 1071.0 | 45 | 12 | 12 |
| on_demand | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 7759.5 | 3 | 8 | 10 | 3 | 5 | 0 | 0 |
| inline | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| none | zeroclaw | 0 | 8606.0 | 5 | 1 | 3 | 1 | 6 | 8 | 3 |
| none | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_demand | zeroclaw | 12 | 9902.5 | 0 | 7 | 11 | 3 | 4 | 0 | 0 |
| on_demand | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 2 | 2 | 2 |
| inline | coding | 0 | 0 | 0 |
| none | zeroclaw | 1 | 1 | 1 |
| none | coding | 0 | 0 | 0 |
| on_demand | zeroclaw | 5 | 5 | 5 |
| on_demand | coding | 0 | 0 | 0 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | config list/get 12 (10) |
| none | config.toml 11 (10), schema 1 (1) |
| on_demand | read_skill 12 (7) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | 0.549 | -2903 | -0.069 | -1 |
| none/coding | 0 | None | None | None | None |
| on_demand/zeroclaw | 12 | -0.064 | -1880 | -0.143 | 4 |
| on_demand/coding | 0 | None | None | None | None |

| Task | inline | none | on_demand |
|---|---|---|---|
| t6_zeroclaw | 2/3 | 3/3 | 1/3 |
| t7_zc_rate | 2/3 | 3/3 | 1/3 |
| t8_zc_tools | 3/3 | 2/3 | 2/3 |
| t9_zc_history | 3/3 | 3/3 | 3/3 |

