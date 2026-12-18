# Demo: zcab on your own machine in a few minutes

`demo/run.py` takes one or more ZeroClaw binaries and walks through what zcab does, live.
It needs no model, no API key and no Python packages. It prints every command before
running it, so each step can be repeated by hand.

```sh
./demo/run.py bin/zeroclaw-master bin/zeroclaw-pr          # the first binary is the baseline
./demo/run.py master=bin/zeroclaw-master pr13201=bin/zeroclaw-pr13201   # your own arm names
./demo/run.py bin/zeroclaw                                 # one binary as two arms
./demo/run.py bin/zeroclaw-master bin/zeroclaw-pr --quick  # under half a minute, to try the demo itself
```

The runs quoted below took 95 seconds with two arms on Linux, all four steps, and 136
seconds with three arms on a Mac. The trace-log session folder goes to `results/`, and the
spec the demo writes goes to `experiments/demo-trace-log.toml`; git ignores both. Run one
demo at a time in a checkout: they share that spec file and would disturb each other's
timings.

| Step | What runs | Where |
|---|---|---|
| 1 | `python3 -m unittest discover -s tests`: every task check against an unsolved and a solved workspace, the statistics, the reports | Linux and macOS |
| 2 | `./zcab.py tracelog`: the binaries compared on what the runtime trace log costs them, with no agent and no model | Linux and macOS |
| 3 | `./zcab.py probe`: what a process inside the sandbox can see and reach | Linux |
| 4 | `./zcab.py selftest`: two arms through the sandbox with a scripted stand-in for the model | Linux |

On macOS the demo stops after step 2, because agent runs need Linux user namespaces.

## Step 2: a live A/B

Three rounds. Each round times `zeroclaw providers` with no trace log and with 20,000 rows
in it, then starts a daemon at trace level with the default 200-row rolling log and sends
it 1,000 `GET /health` requests at 100 a second. [The main README](../README.md#trace-log-benchmark)
explains each figure.

This is the report from an Apple silicon Mac on 2026-12-10, comparing ZeroClaw master at
`0eb77d6372` with the two pull requests studied in
[the trace-log findings](../findings/2026-12-trace-log/):

```text
| Median, rows in the log | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| 0 | 18.7 ms | 18.8 ms (+0.1 ms) | 18.0 ms (-0.7 ms) |
| 20,000 | 81.4 ms | 23.5 ms (-57.9 ms) | 80.9 ms (-0.6 ms) |

| | `master` | `pr13199` | `pr13201` |
|---|---|---|---|
| Seconds to send the requests | 10.0 s | 10.0 s | 10.0 s |
| Rows that reached the file | 2,102 | 1,810 | 4,036 |
| Events dropped (`writer queue full`) | 1,367 | 1,673 | 0 |
| Times the file was replaced (seen) | 774 | 743 | 75 |
| Most rows in the file | 201 | 201 | 251 |
| Fewest rows once full | 200 | 200 | 200 |
| Temp files left after stopping | 1 | 1 | 0 |
| Daemon disk writes | 174 MB | 149 MB | 46 MB |
| Daemon disk writes per row | 82.8 KB | 82.2 KB | 11.4 KB |
```

How to read it:

- **Each change shows in its own figures.** `pr13199` changes the start-up check: 81.4 ms
  becomes 23.5 ms with a long log, while under load it behaves like `master`, dropping
  1,673 events against 1,367 and replacing the file about 750 times. `pr13201` changes
  the rolling trim: no events dropped and a seventh of the disk writes per row, while its
  start-up times are within a millisecond of `master`'s. An arm that should not differ
  from the baseline works as a control for the one that should.
- **Rows and drops are two separate counts, and they need not add up.** Rows are the
  distinct row ids the benchmark saw in the file up to its last reading, three seconds
  after the last request; drops are the daemon's `writer queue full` warnings. Events
  still in the daemon's writer queue at that reading, 1,024 at most, are in neither
  count. `pr13201` showed 4,036 rows in every round and no drops. In round 1 `master`
  showed 2,102 rows and 1,376 drops, 3,478 in all, which is 558 short of the other arm's
  4,036. `master` and `pr13199` came up 548 to 575 short in every round here, and were
  stopped in the middle of a rewrite, which is the temp file each left behind.
- **Check the last line of the report.** Snapshots with a row missing from the middle of
  the file, snapshots out of order, invalid lines, failed writes and failed requests
  should all be 0. Each figure there is the worst single run.
- **Look at the load average and at the rounds.** The report's first line gives the
  machine's load average, 7 to 8 here. The progress lines show each round: with 20,000
  rows `master` took 80.5, 81.5 and 81.4 ms, so the rounds agree. Each figure in the
  first table is the median of the three rounds' medians, so one slow round can't set
  it. The report also gives the fastest single run of all.

## One binary as two arms

Give the demo a single binary and it runs it twice, the second time as `same-again`. Any
difference between the two columns is noise, so this is a sample of how much two runs of
one build can differ on the machine today. Run it before you trust a difference between
two builds.

One build of master (`64888dc55d`) as two arms, on a 32-core Linux machine that was running
other jobs (load average 24 at the start and 8 at the end). This is a later master than the
Mac's, with both pull requests above merged, so compare its two columns with each other and
not with the Mac's table:

```text
| Median, rows in the log | `master` | `same-again` |
|---|---|---|
| 0 | 13.2 ms | 11.3 ms (-1.8 ms) |
| 20,000 | 16.1 ms | 15.1 ms (-0.9 ms) |

| Fastest run, rows in the log | `master` | `same-again` |
|---|---|---|
| 0 | 11.1 ms | 10.6 ms (-0.5 ms) |
| 20,000 | 13.3 ms | 13.6 ms (+0.3 ms) |

| | `master` | `same-again` |
|---|---|---|
| Rows that reached the file | 4,036 | 4,034 |
| Events dropped (`writer queue full`) | 0 | 0 |
| Times the file was replaced (seen) | 75 | 75 |
```

- **Start-up medians differed by one to two milliseconds** for the same binary, and the
  fastest runs by half a millisecond or less. On this machine that day, a start-up
  difference of that size between two builds would have been within noise.
- **Dropped events did not agree from run to run that day.** In this session no run
  dropped anything. In four sessions with the same binary during the hour before, 18 load
  runs dropped nothing and the other 8 dropped between 58 and 1,690 events, and one
  three-round session's medians came out as 711 against 0. A difference in dropped events
  between two builds meant little there. Use a quieter machine or many more rounds.
- **Four of those 26 runs also came up short**, by 470 to 1,005 events in rows plus drops,
  and they are the only four that left a temp file. The daemon had fallen behind and was
  still writing its queue when the benchmark took its last reading and stopped it. The
  report's medians showed none of the four temp files, so read the progress lines or
  `results.json` when a run looks short.
- The progress lines the benchmark prints as it goes, such as
  `round 2 load 200 same-again: 3588 rows, 446 dropped, 63 replacements` in one of those
  earlier sessions, show each round, which the report's medians hide.

## Step 3: the sandbox probe

```text
uid: 1000
root: ['bench', 'bin', 'dev', 'etc', 'lib', 'lib64', 'proc', 'sbin', 'tmp', 'usr']
visible: []
direct_internet_errno: 101
relay_errno: 0
vsock: refused
cap_eff: 0000000000000000
problems: []
```

This is what a process inside a run sees: the root directory holds system files and the
run's own folder (`bench`), no host directory such as `/home` or `/mnt` is visible, a
direct connection to the internet fails (101 is "network is unreachable"), a connection
through the relay to zcab's gateway succeeds, vsock sockets are refused, and the process is not root and holds
no capabilities. The probe only connects through the relay; step 4 sends real requests
that way. zcab runs the same probe before every agent session and refuses to start if
`problems` is not empty.

## Step 4: an agent A/B with a stand-in model

`selftest` runs task `t3_data` on two arms of the last binary given: the default tools, and
`allowed_tools = ["shell"]`. In place of a model, a small scripted server answers the
first request with one `ls -la` shell call and the second with a final message. It reports
each request's size in bytes divided by four as the input tokens.

```text
| Arm | Passed | 95% CI | Errors | Model calls | First request input | Input tokens | ...
| full | 0/1 | 0%–79% | 0 | 2.0 | 13,889 | 27,867 | ...
| shell_only | 0/1 | 0%–79% | 0 | 2.0 | 2,758 | 5,605 | ...

SELFTEST PASSED: sandbox probe, gateway, config, ledger, checks and report all worked
```

- **Both runs fail their check, and that is expected.** The stand-in never writes the
  answer, so the checker reports `answer None, expected '4063.78'`. `SELFTEST PASSED` means
  the plumbing worked: two model calls reached the stand-in through the gateway, ZeroClaw's
  usage ledger recorded them, the check ran in its own sandbox, and the generated
  `config.toml` was deleted afterwards.
- **The first request is about five times larger with the default tools** (13,889 against
  2,758). The tool set is the only difference between the two arms. The stand-in counts
  bytes, not a real tokenizer's tokens, so read the ratio and not the numbers.
- With one run per arm there is one pair, which the report shows as `1 (0)`: one pair
  measured, none lost. zcab needs two pairs before it prints a difference and an interval.

## What the demo is not

- **Not a measurement.** Three rounds of 1,000 requests show the report and the size of
  large effects. For a result to publish, use a fuller spec such as
  [`examples/trace-log.toml`](../examples/trace-log.toml) on a quiet machine.
  [The trace-log findings](../findings/2026-12-trace-log/) are a fuller study, with their
  own specs and a section on how busy the machine was.
- **Not a model benchmark.** Step 4 says nothing about how a model behaves. For agent A/B
  results on three real models, with per-run data and traces, see
  [the built-in guide findings](../findings/2026-12-builtin-guide/).

## Next

For an agent A/B, copy an agent spec such as
[`examples/two-binaries.toml`](../examples/two-binaries.toml) to `experiments/`, point it at
your binaries and a model, and run `./zcab.py run` on it.
[The main README](../README.md#experiment-specs) describes the spec and
[how to read the report](../README.md#reading-the-report). For a fuller trace-log
comparison, do the same with [`examples/trace-log.toml`](../examples/trace-log.toml) and
`./zcab.py tracelog`.
