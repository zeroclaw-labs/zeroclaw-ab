# What does the runtime trace log cost, and what do two fixes change?

Measured 2026-12-10 on one Apple silicon Mac, with no model involved.

## The question

ZeroClaw records its events in a trace log, `data/state/runtime-trace.jsonl`, one JSON row
per line. On master at `0eb77d6372` the log costs time in two places:

- **At start-up.** Every process that starts the log writer checks the log for rows in an
  old format, and parses every row as JSON to do it ([ZeroClaw #13198]).
- **On every event.** Under the default `rolling` policy the writer keeps the newest
  `log_persistence_max_entries` rows. Once the file is full it rewrites the whole file
  after each append ([ZeroClaw #10073]).

Two pull requests address these: [ZeroClaw PR #13199] makes the start-up check parse only
the rows that could be in the old format, and [ZeroClaw PR #13201] trims the rolling log
once it is a quarter past the cap rather than after every append. What do they change in
a running binary?

## Setup

Three arms, each built with `cargo build --locked --profile ci --bin zeroclaw`:

| Arm | Revision | Change |
|---|---|---|
| `master` (baseline) | `0eb77d6372` | |
| `pr13199` | `bbf8ff7851` | the start-up check parses only possible old-format rows |
| `pr13201` | `75e3b45480` | the rolling log is trimmed in batches |

Both pull request branches start from that master commit, so each arm differs from the
baseline by its own change only. Each change touches one of the two costs, which makes the
other arm a control for it.

Two specs, three rounds each, with the arm order rotating
([how the benchmark works](../../README.md#trace-log-benchmark)):

- [`specs/paced.toml`](specs/paced.toml): start-up with 0, 200, 2,000 and 20,000 rows in
  the log, then a daemon at caps of 200 (the default) and 2,000 receiving 3,000
  `GET /health` requests at 100 a second.
- [`specs/burst.toml`](specs/burst.toml): a daemon at the default cap receiving 4,000
  requests back to back.

The daemon runs at `--log-level trace`, where one `/health` request produces about four
trace rows. That is far more log traffic per request than a default install produces; it
is there to load the writer.

To rerun, build the three revisions, copy each `target/ci/zeroclaw` to
`bin/zeroclaw-master`, `bin/zeroclaw-pr13199` and `bin/zeroclaw-pr13201` at the root of
this repository, and run `./zcab.py tracelog findings/2026-12-trace-log/specs/paced.toml`.

## Results

### Start-up

Wall time of `zeroclaw providers`, fastest of 60 runs (20 in each of three rounds):

| Rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 27.2 ms | 30.6 ms | 34.8 ms |
| 200 | 41.6 ms | 40.3 ms | 40.6 ms |
| 2,000 | 47.9 ms | 35.8 ms | 48.8 ms |
| 20,000 | 146.5 ms | 39.7 ms | 147.5 ms |

The machine was busy with other work during this run (see [Limits](#limits)), so the
fastest run is the steadier figure. The medians tell the same story with more noise: at
20,000 rows the per-round medians were 157 to 355 ms on `master` and 43 to 74 ms on
`pr13199`.

With 20,000 rows, #13199 takes start-up from about 147 ms to about 40 ms, close to what
a 200-row log costs. At the default cap of 200 rows the three builds are within 2 ms of
each other. `pr13201` does not touch the check and matches `master`.

### A daemon at 100 requests a second

Medians of three rounds. Each run offered the writer about 12,000 trace events.

| Cap 200 | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Rows that reached the file | 5,438 | 5,010 | 12,034 |
| Events dropped (`writer queue full`) | 6,084 | 6,491 | 0 |
| Times the file was replaced (seen) | 2,060 | 2,004 | 232 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 502 MB | 461 MB | 139 MB |
| Daemon disk writes per row | 92.3 KB | 92.0 KB | 11.6 KB |

| Cap 2,000 | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Rows that reached the file | 5,225 | 4,647 | 12,036 |
| Events dropped (`writer queue full`) | 6,124 | 6,610 | 0 |
| Times the file was replaced (seen) | 943 | 761 | 20 |
| Most rows in the file | 2,001 | 2,001 | 2,501 |
| Fewest rows once full | 2,000 | 2,000 | 2,001 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 2,766 MB | 2,281 MB | 167 MB |
| Daemon disk writes per row | 529.4 KB | 490.9 KB | 13.9 KB |

### A daemon with requests back to back

Cap 200, 4,000 requests, about 16,000 trace events per run:

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Rows that reached the file | 2,429 | 2,110 | 16,036 |
| Events dropped (`writer queue full`) | 12,897 | 13,391 | 0 |
| Times the file was replaced (seen) | 994 | 801 | 305 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes per row | 90.0 KB | 88.9 KB | 11.6 KB |

Full reports: [`reports/`](reports/). Per-run figures: [`results/`](results/).

## What the load runs show

- **Master drops trace events when the writer falls behind.** ZeroClaw queues up to 1,024
  events for the log writer and drops new ones while the queue is full. At 100 requests a
  second `master` dropped 5,596 to 6,673 events per run, a little over half of what it was
  offered, at both caps. Back to back it dropped about 84%. With #13201 no event was dropped
  in any of the nine runs.
- **The cause is one rewrite per event.** `master` replaced the file after every append
  once it was full, and wrote about the whole file to disk per row: 92 KB per row at a cap
  of 200 and 529 KB at a cap of 2,000. In 30 seconds at a cap of 2,000 the `master` daemon
  wrote 2.4 to 3.3 GB to disk while logging under 6,000 rows. With #13201 it wrote 167 MB
  for 12,036 rows.
- **The rolling log stays inside its new bounds.** With #13201 the file held at most 251
  rows at a cap of 200 and 2,501 at a cap of 2,000, and never fewer than the cap once
  full. It was replaced once for every 51 rows at a cap of 200.
- **No row went missing from the middle of the file** on any arm, in any run, and no line
  was invalid JSON. A trim only ever removed rows from the front.
- **Stopping the daemon mid-load leaves a temp file on master.** After SIGTERM a
  `runtime-trace.tmp.*` file was left next to the log in 8 of 9 `master` runs and 9 of 9
  `pr13199` runs, and in none of the 9 `pr13201` runs. #13201 does not clean such files up;
  it rewrites the file far less often, so a stop rarely lands in the middle of a rewrite.
- **Each fix leaves the other measurement alone.** `pr13199` behaves like `master` under
  load, and `pr13201` like `master` at start-up.

## Limits

- One machine, macOS on arm64. Nothing here was measured on Linux or Windows. On macOS a
  file sync is slow, which is part of what each rewrite costs.
- The machine was under heavy load from unrelated work: its 1-minute load average was 105
  when the paced run started and 20 when it ended. The arms ran interleaved, so they shared
  that load, but the absolute times are slower and noisier than on an idle machine. The
  counts of rows, dropped events and rewrites do not depend on timing in the same way, and
  the `pr13201` counts were the same in every round.
- Trace-level logging of one endpoint is a stress test of the log writer, not a picture of
  normal use. A default install logs far fewer rows per request, and would need more
  traffic to fill the writer's queue.
- "Times the file was replaced" comes from reading the file every 10 ms, so for `master`,
  which replaces it more often than that, the figure is a lower bound.
- Disk writes are the whole daemon's, as the operating system reports them, not the trace
  log's alone.
- Nothing here measures agent runs. ZeroClaw writes the log on a background thread, so
  these changes are not expected to change how long an agent takes to answer, and no run
  here tests that.

[ZeroClaw #13198]: https://github.com/zeroclaw-labs/zeroclaw/issues/13198
[ZeroClaw #10073]: https://github.com/zeroclaw-labs/zeroclaw/issues/10073
[ZeroClaw PR #13199]: https://github.com/zeroclaw-labs/zeroclaw/pull/13199
[ZeroClaw PR #13201]: https://github.com/zeroclaw-labs/zeroclaw/pull/13201
