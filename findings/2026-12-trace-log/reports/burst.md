# trace-log-burst

Trace-log benchmark, 2026-12-10, 3 round(s), on Darwin arm64. Figures are medians over the rounds. The machine's 1-minute load average was 20.7 at the start and 16.5 at the end.

| Arm | Binary | Version | sha256 | Description |
|---|---|---|---|---|
| `master` (baseline) | zeroclaw-master | zeroclaw 0.9.0 (v0.9.0-443-g0eb77d6372) | `e5fa49b9eeac` | master at 0eb77d6372 |
| `pr13199` | zeroclaw-pr13199 | zeroclaw 0.9.0 (v0.9.0-445-gbbf8ff7851) | `606f6605a081` | start-up check parses only possible legacy rows |
| `pr13201` | zeroclaw-pr13201 | zeroclaw 0.9.0 (v0.9.0-445-g75e3b45480) | `18249ac56f5b` | rolling log trimmed in batches |

## Start-up

Wall time of `zeroclaw providers` with this many current-format rows already in the trace log: the median of 5 runs, then the fastest single run. On a busy machine the fastest run is the steadier figure.

| Median, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 23.7 ms | 24.4 ms (+0.7 ms) | 23.3 ms (-0.5 ms) |

| Fastest run, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 21.8 ms | 23.2 ms (+1.3 ms) | 22.1 ms (+0.2 ms) |

## Load, `log_persistence_max_entries = 200`

One daemon at `--log-level trace`, 4,000 `GET /health` requests sent back to back.

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 5.6 s | 5.6 s | 3.2 s |
| Rows that reached the file | 1,691 | 1,764 | 14,603 |
| Events dropped (`writer queue full`) | 13,866 | 13,807 | 1,433 |
| Times the file was replaced (seen) | 674 | 665 | 243 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 146 MB | 153 MB | 168 MB |
| Daemon disk writes per row | 86.5 KB | 86.8 KB | 11.5 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.
