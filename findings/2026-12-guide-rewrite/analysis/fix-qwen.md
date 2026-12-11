## guidefix-qwen-20261211T005846Z (36 runs; models qwen3.8-27b)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 12/12 | 0 | 186823.0 | 19.0 | 65.0 | 1959.0 | 86 | 11 | 0 |
| inline | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |
| none | zeroclaw | 12/12 | 0 | 113566.0 | 22.0 | 64.0 | 1144.0 | 102 | 12 | 0 |
| none | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |
| on_demand | zeroclaw | 12/12 | 0 | 240599.0 | 21.5 | 75.0 | 1415.0 | 67 | 12 | 11 |
| on_demand | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| inline | zeroclaw | 0 | 20555.0 | 6 | 11 | 7 | 3 | 3 | 4 | 0 |
| inline | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| none | zeroclaw | 0 | 14526.0 | 4 | 6 | 4 | 3 | 6 | 10 | 0 |
| none | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_demand | zeroclaw | 11 | 37545.5 | 7 | 11 | 8 | 3 | 3 | 5 | 0 |
| on_demand | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| inline | zeroclaw | 0 | 0 | 0 |
| inline | coding | 0 | 0 | 0 |
| none | zeroclaw | 0 | 0 | 0 |
| none | coding | 0 | 0 | 0 |
| on_demand | zeroclaw | 0 | 0 | 0 |
| on_demand | coding | 0 | 0 | 0 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| inline | config.toml 1 (1), config list/get 8 (8), schema 3 (3) |
| none | config.toml 10 (10), config list/get 1 (1), none 1 (1) |
| on_demand | read_skill 11 (11), none 1 (1) |

| Arm/category vs inline | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| none/zeroclaw | 12 | -0.084 | 2790 | -0.011 | 32 |
| none/coding | 0 | None | None | None | None |
| on_demand/zeroclaw | 12 | 0.699 | 89348 | 0.643 | 66 |
| on_demand/coding | 0 | None | None | None | None |

| Task | inline | none | on_demand |
|---|---|---|---|
| t6_zeroclaw | 3/3 | 3/3 | 3/3 |
| t7_zc_rate | 3/3 | 3/3 | 3/3 |
| t8_zc_tools | 3/3 | 3/3 | 3/3 |
| t9_zc_history | 3/3 | 3/3 | 3/3 |

