## guidectl-sol-20261210T213139Z (24 runs; models gpt-6.2-sol)

| Arm | Category | Passed | Errors | Median input tokens | Median calls | Median s | First call | Refusals | Runs using `zeroclaw` | read_skill calls |
|---|---|---|---|---|---|---|---|---|---|---|
| old_text | zeroclaw | 11/12 | 0 | 161746.0 | 18.5 | 80.0 | 2291.0 | 77 | 12 | 0 |
| old_text | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |
| new_text | zeroclaw | 12/12 | 0 | 71777.5 | 17.5 | 62.5 | 1632.0 | 62 | 12 | 0 |
| new_text | coding | 0/0 | 0 | None | None | None | None | 0 | 0 | 0 |

| Arm | Category | Runs reading the guide | Median tool output chars | config_schema | config_list | config_get | config_set | help | reads_config_file | edits_config_file |
|---|---|---|---|---|---|---|---|---|---|---|
| old_text | zeroclaw | 0 | 85219.5 | 12 | 5 | 12 | 3 | 12 | 2 | 0 |
| old_text | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| new_text | zeroclaw | 0 | 13625.5 | 6 | 12 | 12 | 3 | 12 | 6 | 6 |
| new_text | coding | 0 | None | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Arm | Category | Failed | Failed after a refused write | Failed, no answer file, answer in final reply |
|---|---|---|---|---|
| old_text | zeroclaw | 1 | 1 | 1 |
| old_text | coding | 0 | 0 | 0 |
| new_text | zeroclaw | 0 | 0 | 0 |
| new_text | coding | 0 | 0 | 0 |

| Arm | First config source (ZeroClaw tasks): runs, passed |
|---|---|
| old_text | schema 12 (11) |
| new_text | config list/get 11 (11), schema 1 (1) |

| Arm/category vs old_text | Pairs | Total input change | Median pair change | Median share | Mean s change |
|---|---|---|---|---|---|
| new_text/zeroclaw | 12 | -0.552 | -104394 | -0.643 | -30 |
| new_text/coding | 0 | None | None | None | None |

| Task | old_text | new_text |
|---|---|---|
| t6_zeroclaw | 2/3 | 3/3 |
| t7_zc_rate | 3/3 | 3/3 |
| t8_zc_tools | 3/3 | 3/3 |
| t9_zc_history | 3/3 | 3/3 |

