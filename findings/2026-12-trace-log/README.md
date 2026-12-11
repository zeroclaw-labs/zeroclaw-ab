# What does the runtime trace log cost, and what do two fixes change?

Measured 2026-12-10 on one Apple silicon Mac, with no model involved. The specs were run
twice; the figures below come from the second run, on a quieter machine, and
[the first run](#the-two-runs) is kept for comparison.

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

In the burst spec each arm went first once in each measurement. In the paced spec the order
of the arms changed from one measurement to the next but was the same in all three rounds:
zcab then moved the first arm on once per measurement, and the paced spec's six measurements
divide evenly among three arms. For example, `pr13199` went first in every load run at cap
200 and `master` in every start-up run with 20,000 rows. Anything that favours the arm that
runs first was therefore not averaged out in the paced figures. zcab has moved the first
arm on from round to round as well since then.

The daemon runs at `--log-level trace`, where one `/health` request produces about four
trace rows. That is far more log traffic per request than a default install produces; it
is there to load the writer.

To rerun, build the three revisions, copy each `target/ci/zeroclaw` to
`bin/zeroclaw-master`, `bin/zeroclaw-pr13199` and `bin/zeroclaw-pr13201` at the root of
this repository, and run `./zcab.py tracelog findings/2026-12-trace-log/specs/paced.toml`.

## Results

### Start-up

Wall time of `zeroclaw providers`, median of three rounds of 20 runs:

| Rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 24.0 ms | 23.3 ms | 24.6 ms |
| 200 | 24.8 ms | 24.0 ms | 24.9 ms |
| 2,000 | 32.9 ms | 23.9 ms | 32.2 ms |
| 20,000 | 108.8 ms | 31.1 ms | 108.3 ms |

With 20,000 rows, #13199 takes start-up from about 109 ms to about 31 ms. A start with no
log takes about 24 ms, so the log's share falls from about 85 ms to about 8 ms. At the
default cap of 200 rows the three builds are within 1 ms of each other. `pr13201` does not
touch the check and matches `master`.

The rounds agreed closely: at 20,000 rows the per-round medians were 108 to 110 ms on
`master` and 30 to 32 ms on `pr13199`.

### A daemon at 100 requests a second

Medians of three rounds. Each run offered the writer about 12,000 trace events.

| Cap 200 | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Rows that reached the file | 4,698 | 5,252 | 12,036 |
| Events dropped (`writer queue full`) | 6,756 | 6,228 | 0 |
| Times the file was replaced (seen) | 2,267 | 2,341 | 232 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 429 MB | 484 MB | 139 MB |
| Daemon disk writes per row | 91.3 KB | 92.1 KB | 11.6 KB |

| Cap 2,000 | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Rows that reached the file | 5,621 | 5,921 | 12,036 |
| Events dropped (`writer queue full`) | 5,806 | 5,502 | 0 |
| Times the file was replaced (seen) | 1,351 | 1,342 | 20 |
| Most rows in the file | 2,001 | 2,001 | 2,501 |
| Fewest rows once full | 2,000 | 2,000 | 2,000 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 3,104 MB | 3,361 MB | 168 MB |
| Daemon disk writes per row | 552.3 KB | 567.6 KB | 14.0 KB |

### A daemon with requests back to back

Cap 200, 4,000 requests, about 16,000 trace events per run. How fast those events arrive
depends on how fast the machine can send the requests, and the two runs differed:

| Second run | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 5.6 s | 5.6 s | 3.2 s |
| Rows that reached the file | 1,691 | 1,764 | 14,603 |
| Events dropped (`writer queue full`) | 13,866 | 13,807 | 1,433 |
| Times the file was replaced (seen) | 674 | 665 | 243 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes per row | 86.5 KB | 86.8 KB | 11.5 KB |

| First run | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 13.5 s | 9.7 s | 7.2 s |
| Rows that reached the file | 2,429 | 2,110 | 16,036 |
| Events dropped (`writer queue full`) | 12,897 | 13,391 | 0 |
| Times the file was replaced (seen) | 994 | 801 | 305 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes per row | 90.0 KB | 88.9 KB | 11.6 KB |

Full reports: [`reports/`](reports/). Per-run figures: [`results/`](results/).

## What the load runs show

- **Master drops trace events when the writer falls behind.** ZeroClaw queues up to 1,024
  events for the log writer and drops new ones while the queue is full. At 100 requests a
  second `master` dropped 5,546 to 6,788 events per run, about half of what it was
  offered, at both caps. Back to back it dropped about 86%.
- **With #13201 nothing was dropped at 100 requests a second**, in any of the six runs at
  either cap, and every run logged the same 12,036 rows.
- **#13201 raises the rate the writer can take; it does not remove the limit.** In the
  second run the burst reached `pr13201` in 3.2 seconds, about 5,000 events a second, and
  it dropped 1,157 to 2,122 of them (7% to 13%). In the first run the same burst took 6
  to 10 seconds, about 1,600 to 2,600 events a second, and it dropped none. The queue and
  the drop rule are the same on all three arms.
- **The cause on master is one rewrite per event.** `master` replaced the file after every
  append once it was full, and wrote about the whole file to disk per row: 91 KB per row
  at a cap of 200 and 552 KB at a cap of 2,000. In 30 seconds at a cap of 2,000 the
  `master` daemon wrote 2.9 to 3.3 GB to disk while logging under 6,000 rows. With #13201
  it wrote 168 MB for 12,036 rows.
- **The rolling log stays inside its new bounds.** With #13201 the file held at most 251
  rows at a cap of 200 and 2,501 at a cap of 2,000, and never fewer than the cap once
  full. It was replaced once for every 51 rows at a cap of 200.
- **No row went missing from the middle of the file** on any arm, in any run, and no line
  was invalid JSON. A trim only ever removed rows from the front.
- **Stopping the daemon mid-load leaves a temp file on master.** After SIGTERM a
  `runtime-trace.tmp.*` file was left next to the log in 17 of 18 `master` runs and 18 of
  18 `pr13199` runs across both runs of the specs, and in none of the 18 `pr13201` runs.
  #13201 does not clean such files up; it rewrites the file far less often, so a stop
  rarely lands in the middle of a rewrite.
- **Each fix leaves the other measurement alone.** `pr13199` behaves like `master` under
  load, and `pr13201` like `master` at start-up.

## The two runs

Both runs used the same binaries and specs, a few hours apart.

- **First run** ([`reports/paced-busy.md`](reports/paced-busy.md),
  [`reports/burst-busy.md`](reports/burst-busy.md), `results/*-busy.*`): the machine was
  under heavy load from unrelated work. Its 1-minute load average was 105 when the paced
  spec started, 20 when it ended, and 30 at the end of the burst spec.
- **Second run** ([`reports/paced.md`](reports/paced.md),
  [`reports/burst.md`](reports/burst.md)): the load average was between 14 and 21 on ten
  cores. The tables above use this run unless they say otherwise.

What agreed between them:

- At 100 requests a second `pr13201` logged 12,034 to 12,036 rows in every run, dropped
  nothing, and replaced the file 232 times at a cap of 200 and 20 times at a cap of 2,000.
- `master` dropped about half of its events at 100 requests a second in both runs (5,596
  to 6,673 per run in the first), and wrote 92 KB per row at a cap of 200 in the first run
  against 91 KB in the second.
- No run on any arm lost a row from the middle of the file, wrote an invalid line, or had
  a failed write or request.

What differed:

- **Start-up times.** On the busy machine every figure was slower and the rounds
  disagreed: at 20,000 rows the per-round medians were 157 to 355 ms on `master` and 43 to
  74 ms on `pr13199`, and the fastest single runs were 146.5 ms and 39.7 ms. The saving
  from #13199 was there in both runs; only the second gives steady absolute times.
- **The burst.** In the first run the requests went out about half as fast (7.2 seconds
  against 3.2 on `pr13201`), which was slow enough for `pr13201` to keep up. This is why
  the first run showed no drops on `pr13201` and the second did. The load average alone
  does not account for the slower sending: it was 20 to 30 during the first burst and 17
  to 21 during the second.

## Limits

- One machine, macOS on arm64. Nothing here was measured on Linux or Windows. On macOS a
  file sync is slow, which is part of what each rewrite costs.
- The machine was not idle in either run. The arms ran interleaved, so they shared the
  load, and the counts of rows, dropped events and rewrites at 100 requests a second were
  the same or close in both runs. A back-to-back burst is different: its rate is set by
  the machine, so its drop counts describe this machine at that moment, not a fixed rate.
- Trace-level logging of one endpoint is a stress test of the log writer, not a picture of
  normal use. A default install logs far fewer rows per request, and would need more
  traffic to fill the writer's queue.
- "Times the file was replaced" comes from reading the file every 10 ms, so for `master`,
  which replaces it more often than that, the figure is a lower bound.
- "Events dropped" counts the daemon's warnings, and the rows are counted up to a last
  reading three seconds after the load ends. Events still in the writer's queue at that
  reading are in neither figure. On `master` and `pr13199` the two add up to between 465
  and 634 fewer than the events offered; on `pr13201` they add up exactly in every run.
- Disk writes are the whole daemon's, as the operating system reports them, not the trace
  log's alone.
- Nothing here measures agent runs. ZeroClaw writes the log on a background thread, so
  these changes are not expected to change how long an agent takes to answer, and no run
  here tests that.

[ZeroClaw #13198]: https://github.com/zeroclaw-labs/zeroclaw/issues/13198
[ZeroClaw #10073]: https://github.com/zeroclaw-labs/zeroclaw/issues/10073
[ZeroClaw PR #13199]: https://github.com/zeroclaw-labs/zeroclaw/pull/13199
[ZeroClaw PR #13201]: https://github.com/zeroclaw-labs/zeroclaw/pull/13201
