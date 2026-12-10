# trace-log-paced

Trace-log benchmark, 2026-12-10, 3 round(s), on Darwin arm64. Figures are medians over the rounds. The machine's 1-minute load average was 13.9 at the start and 20.7 at the end.

| Arm | Binary | Version | sha256 | Description |
|---|---|---|---|---|
| `master` (baseline) | zeroclaw-master | zeroclaw 0.9.0 (v0.9.0-443-g0eb77d6372) | `e5fa49b9eeac` | master at 0eb77d6372 |
| `pr13199` | zeroclaw-pr13199 | zeroclaw 0.9.0 (v0.9.0-445-gbbf8ff7851) | `606f6605a081` | start-up check parses only possible legacy rows |
| `pr13201` | zeroclaw-pr13201 | zeroclaw 0.9.0 (v0.9.0-445-g75e3b45480) | `18249ac56f5b` | rolling log trimmed in batches |

## Start-up

Wall time of `zeroclaw providers` with this many current-format rows already in the trace log: the median of 20 runs, then the fastest single run. On a busy machine the fastest run is the steadier figure.

| Median, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 24.0 ms | 23.3 ms (-0.6 ms) | 24.6 ms (+0.6 ms) |
| 200 | 24.8 ms | 24.0 ms (-0.8 ms) | 24.9 ms (+0.1 ms) |
| 2,000 | 32.9 ms | 23.9 ms (-9.0 ms) | 32.2 ms (-0.7 ms) |
| 20,000 | 108.8 ms | 31.1 ms (-77.7 ms) | 108.3 ms (-0.5 ms) |

| Fastest run, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 22.2 ms | 22.3 ms (+0.1 ms) | 22.4 ms (+0.2 ms) |
| 200 | 23.2 ms | 22.1 ms (-1.1 ms) | 23.0 ms (-0.2 ms) |
| 2,000 | 29.6 ms | 22.4 ms (-7.3 ms) | 31.1 ms (+1.4 ms) |
| 20,000 | 105.7 ms | 28.7 ms (-77.0 ms) | 106.9 ms (+1.2 ms) |

## Load, `log_persistence_max_entries = 200`

One daemon at `--log-level trace`, 3,000 `GET /health` requests sent 100 a second.

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 30.0 s | 30.0 s | 30.0 s |
| Rows that reached the file | 4,698 | 5,252 | 12,036 |
| Events dropped (`writer queue full`) | 6,756 | 6,228 | 0 |
| Times the file was replaced (seen) | 2,267 | 2,341 | 232 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 429 MB | 484 MB | 139 MB |
| Daemon disk writes per row | 91.3 KB | 92.1 KB | 11.6 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.

## Load, `log_persistence_max_entries = 2000`

One daemon at `--log-level trace`, 3,000 `GET /health` requests sent 100 a second.

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 30.0 s | 30.0 s | 30.0 s |
| Rows that reached the file | 5,621 | 5,921 | 12,036 |
| Events dropped (`writer queue full`) | 5,806 | 5,502 | 0 |
| Times the file was replaced (seen) | 1,351 | 1,342 | 20 |
| Most rows in the file | 2,001 | 2,001 | 2,501 |
| Fewest rows once full | 2,000 | 2,000 | 2,000 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 3,104 MB | 3,361 MB | 168 MB |
| Daemon disk writes per row | 552.3 KB | 567.6 KB | 14.0 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.
