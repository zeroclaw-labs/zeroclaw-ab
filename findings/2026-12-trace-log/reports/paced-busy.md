# trace-log-paced

Trace-log benchmark, 2026-12-10, 3 round(s), on Darwin arm64. Figures are medians over the rounds. The machine's 1-minute load average was 104.7 at the start and 19.5 at the end.

| Arm | Binary | Version | sha256 | Description |
|---|---|---|---|---|
| `master` (baseline) | zeroclaw-master | zeroclaw 0.9.0 (v0.9.0-443-g0eb77d6372) | `e5fa49b9eeac` | master at 0eb77d6372 |
| `pr13199` | zeroclaw-pr13199 | zeroclaw 0.9.0 (v0.9.0-445-gbbf8ff7851) | `606f6605a081` | start-up check parses only possible legacy rows |
| `pr13201` | zeroclaw-pr13201 | zeroclaw 0.9.0 (v0.9.0-445-g75e3b45480) | `18249ac56f5b` | rolling log trimmed in batches |

## Start-up

Wall time of `zeroclaw providers` with this many current-format rows already in the trace log: the median of 20 runs, then the fastest single run. On a busy machine the fastest run is the steadier figure.

| Median, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 47.4 ms | 48.3 ms (+0.9 ms) | 41.3 ms (-6.1 ms) |
| 200 | 48.0 ms | 44.3 ms (-3.8 ms) | 45.9 ms (-2.2 ms) |
| 2,000 | 66.4 ms | 52.3 ms (-14.1 ms) | 62.7 ms (-3.8 ms) |
| 20,000 | 275.9 ms | 54.8 ms (-221.2 ms) | 258.8 ms (-17.1 ms) |

| Fastest run, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 27.2 ms | 30.6 ms (+3.5 ms) | 34.8 ms (+7.7 ms) |
| 200 | 41.6 ms | 40.3 ms (-1.4 ms) | 40.6 ms (-1.0 ms) |
| 2,000 | 47.9 ms | 35.8 ms (-12.1 ms) | 48.8 ms (+0.9 ms) |
| 20,000 | 146.5 ms | 39.7 ms (-106.8 ms) | 147.5 ms (+1.0 ms) |

## Load, `log_persistence_max_entries = 200`

One daemon at `--log-level trace`, 3,000 `GET /health` requests sent 100 a second.

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 30.0 s | 30.0 s | 30.0 s |
| Rows that reached the file | 5,438 | 5,010 | 12,034 |
| Events dropped (`writer queue full`) | 6,084 | 6,491 | 0 |
| Times the file was replaced (seen) | 2,060 | 2,004 | 232 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 502 MB | 461 MB | 139 MB |
| Daemon disk writes per row | 92.3 KB | 92.0 KB | 11.6 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.

## Load, `log_persistence_max_entries = 2000`

One daemon at `--log-level trace`, 3,000 `GET /health` requests sent 100 a second.

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 30.0 s | 30.0 s | 30.0 s |
| Rows that reached the file | 5,225 | 4,647 | 12,036 |
| Events dropped (`writer queue full`) | 6,124 | 6,610 | 0 |
| Times the file was replaced (seen) | 943 | 761 | 20 |
| Most rows in the file | 2,001 | 2,001 | 2,501 |
| Fewest rows once full | 2,000 | 2,000 | 2,001 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 2,766 MB | 2,281 MB | 167 MB |
| Daemon disk writes per row | 529.4 KB | 490.9 KB | 13.9 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.
