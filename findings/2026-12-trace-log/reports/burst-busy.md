# trace-log-burst

Trace-log benchmark, 2026-12-10, 3 round(s), on Darwin arm64. Figures are medians over the rounds. The machine's 1-minute load average was 19.5 at the start and 29.7 at the end.

| Arm | Binary | Version | sha256 | Description |
|---|---|---|---|---|
| `master` (baseline) | zeroclaw-master | zeroclaw 0.9.0 (v0.9.0-443-g0eb77d6372) | `e5fa49b9eeac` | master at 0eb77d6372 |
| `pr13199` | zeroclaw-pr13199 | zeroclaw 0.9.0 (v0.9.0-445-gbbf8ff7851) | `606f6605a081` | start-up check parses only possible legacy rows |
| `pr13201` | zeroclaw-pr13201 | zeroclaw 0.9.0 (v0.9.0-445-g75e3b45480) | `18249ac56f5b` | rolling log trimmed in batches |

## Start-up

Wall time of `zeroclaw providers` with this many current-format rows already in the trace log: the median of 5 runs, then the fastest single run. On a busy machine the fastest run is the steadier figure.

| Median, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 39.0 ms | 43.3 ms (+4.3 ms) | 41.5 ms (+2.5 ms) |

| Fastest run, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 33.1 ms | 31.6 ms (-1.5 ms) | 31.3 ms (-1.8 ms) |

## Load, `log_persistence_max_entries = 200`

One daemon at `--log-level trace`, 4,000 `GET /health` requests sent back to back.

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 13.5 s | 9.7 s | 7.2 s |
| Rows that reached the file | 2,429 | 2,110 | 16,036 |
| Events dropped (`writer queue full`) | 12,897 | 13,391 | 0 |
| Times the file was replaced (seen) | 994 | 801 | 305 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 219 MB | 188 MB | 185 MB |
| Daemon disk writes per row | 90.0 KB | 88.9 KB | 11.6 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.
