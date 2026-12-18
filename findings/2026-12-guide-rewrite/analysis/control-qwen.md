## guidectl-qwen-20261210T213139Z (24 runs; models qwen3.8-27b)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| old_text | zeroclaw | 8/12 | 0 | 726802.0 | 33.5 | 156.5 | 2640.0 | 90 | 12 | 0 |
| old_text | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |
| new_text | zeroclaw | 10/12 | 0 | 299308.0 | 26.5 | 85.0 | 1959.0 | 99 | 12 | 0 |
| new_text | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| old_text | zeroclaw | 0 | 36270.0 | 10 | 9 | 11 | 4 | 8 | 10 | 0 |
| old_text | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| new_text | zeroclaw | 0 | 21578.0 | 7 | 11 | 10 | 3 | 7 | 9 | 0 |
| new_text | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| old_text | zeroclaw | 4 | 4 | 2 |
| old_text | coding | 0 | 0 | 0 |
| new_text | zeroclaw | 2 | 2 | 0 |
| new_text | coding | 0 | 0 | 0 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| old_text | config.toml 1 (1), config list/get 5 (3), schema 6 (4) |
| new_text | config.toml 1 (1), config list/get 9 (8), schema 1 (1), none 1 (0) |

| Arm/category vs old_text | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| new_text/zeroclaw | 12 | -0.526 | -456568 | -0.576 | -53 |
| new_text/coding | 0 | None | None | None | None |

| Task | old_text | new_text |
|---|---|---|
| t6_zeroclaw | 1/3 | 3/3 |
| t7_zc_rate | 2/3 | 3/3 |
| t8_zc_tools | 2/3 | 1/3 |
| t9_zc_history | 3/3 | 3/3 |

