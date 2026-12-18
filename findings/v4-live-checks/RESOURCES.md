# What runs for one agent and for many

[Daemon observations](daemon-data/summary.md) · [Heap deltas](heap-data/summary.md) · [Interactive comparison](comparison.html) · [Test plan](PLAN.md)

## Results at a glance

Thirty fresh macOS arm64 release processes completed 732 sessions and 2,196 local provider requests. Each process adopted one atomic file edit, switched one model while all streams were held, kept the original sessions, and acknowledged five further pacing edits. The SHA-256 of the 28,451,376-byte daemon appears in [the run manifest](daemon-data/run.json).

| Agents | Bot listeners | Configured MiB | Warm MiB | Streaming MiB | Warm CPU, one core | Open descriptors while streaming | Model edit, ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 17.0 | 20.3 | 20.7 | 0.134% | 44 | 34.6 |
| 16 | 1 | 31.8 | 49.6 | 67.3 | 0.128% | 179 | 35.2 |
| 64 | 1 | 104.0 | 188.3 | 262.6 | 0.129% | 611 | 43.6 |
| 64 | 64 | 125.9 | 214.1 | 286.6 | 0.128% | 676 | 53.3 |

The biggest change occurs when the first bot enables the channel subsystem for a large installation. With 64 agents, pre-session footprint went from 36.33 MiB with zero bots to 104.02 MiB with one. Adding 63 more bots took it to 125.94 MiB. In contrast, the one-agent case moved from 12.81 to 17.00 to 29.13 MiB. The [current initialization loop](https://github.com/zeroclaw-labs/zeroclaw/blob/adfc9e31443224cd2a74f6bb68540211ad80239c/crates/zeroclaw-channels/src/orchestrator/mod.rs#L17571-L17708) prepares channel state for every enabled agent. Profile and test lazy initialization of that state first. These runs do not isolate the individual contributions of providers, storage, tools or connection pools.

With one bot total, warm OS thread counts stayed at 17 across the three agent counts. During streaming they reached 16, 29 and 51. Warm descriptors grew from 43 to 163 to 547. Active descriptor use deserves a capacity check at deployment. Idle CPU was similar across these short samples. The 64-agent case used 19.52 ms of daemon CPU for a single model switch compared with 11.29 ms for one agent.

## Which version has a listener or a verifier?

“Current” means the combined V4 draft tree in [source.json](source.json). It is an integration candidate for [#13258](https://github.com/zeroclaw-labs/zeroclaw/issues/13258). The earlier “experimental” timings came from isolated changes in the benchmark repository. They do not represent a second complete ZeroClaw release.

| Component | What runs | What the experiment changed |
| --- | --- | --- |
| Config file observation | One task per eligible supervised Unix daemon. It checks file identity once a second, waits 250 ms for a stable change and validates eligible edits before publication. | The benchmark proposals keep one writer and observer. The daemon experiment exercises the current observer with a real atomic replacement and checks one published revision. |
| Channel listeners | One receive task for each enabled channel alias. A daemon with no bots still has its local RPC endpoint and gateway. | The earlier Tokio simulation used the same number of listening tasks on both sides. Only the lifetime of the cancellation token changed. |
| Channel permissions | Check the sender’s identities and denies for the applicable alias. | Both peer probes verify the sender. Dynamic resolves the list each time. Paired stores a prepared list at the config revision and pins it while matching. |
| Native tool policy | The caller supplies the installed authority and checks the effective policy before dispatch. | Both policy probes run the check. The experimental patch tries cheaper comparisons before falling back to the existing checks. |
| Telegram credential verification | A same-bot credential change can trigger an identity probe on the installed route. | The resource runs leave credentials unchanged. No credential verifier is started for every agent. |

The [draft observer](https://github.com/zeroclaw-labs/zeroclaw/blob/a760aaee765dbf9cc7ac1b0612510e2adea502e4/crates/zeroclaw-runtime/src/daemon/disk_updates.rs) watches a bounded set of settings. Deployment in a supervised daemon is separate from a stand-alone benchmark executable.

## Resource accounting

The daemon and allocation experiments answer different questions. Do not add their values or interpret the difference between them as a saving.

### Running daemon

- The release build contains agent runtime, gateway, filesystem and Telegram support. No filesystem channels are configured. Every process gets a new temporary home, local Unix socket, local SQLite data and synthetic HTTP server. All counters refer to the daemon PID alone. The mock service and the benchmark driver run outside it.
- Each agent has a distinct alias and session. Agents share a risk profile, runtime profile and starting provider. Enabled mock bots are assigned round-robin. With one bot total, only worker0 owns it. With one bot per agent every worker owns one. A one-agent run with 64 bots isolates listener growth. The fixture verifies each bot started polling. It does not prove uninterrupted polling over arbitrary periods.
- “Configured” is before test RPC sessions open. Some channel-owned state is already constructed then. “Warm” is after one successful streaming turn per agent. During the held sample all agents have received a chunk and are waiting for the provider to finish. The daemon saves a model switch for worker0 while these requests remain open. The next round verifies that only worker0 uses the replacement. The same PID, original RPC connection, all session IDs, completion events and provider call counts are checked. The current draft limits RPC sessions to 64.
- The sampler reads macOS process counters through the SDK. The physical footprint is the most useful per-process memory figure here. RSS can include shared mappings. The lifetime peak includes all preceding stages. Never add RSS and footprint together. The daemon's on-disk executable size is separate from RAM. Live thread and file-descriptor counts are snapshots. The temporary home’s logical file sizes are measured before shutdown.
- CPU time sums the process’s user and kernel time. A short busy loop calibrates the conversion between the kernel units and a process CPU clock on this machine. Warm idle utilization uses a two-second window, so interpret small differences cautiously. The direct-file CPU window includes normal daemon work. It is not a measure of the observer in isolation.
- No real provider, TLS handshake, large context, external plugin or production database load was measured. A held mock stream represents an outstanding request, not continuous token decoding. This study does not measure the client-side memory for a local language model. Use the raw machine and binary metadata alongside each table.

### Additional heap for prepared peer lists

The [allocation probe](allocations.rs) counts bytes requested through Rust’s global allocator. It uses one binary in both modes, with the same fixed fields, agent profiles and policy checks. Each agent registers a 16-command policy and a channel reference. No transport, model or session is started. A dedicated group and a family wildcard exercise allow, deny, revocation and unaffected aliases. All nine combinations of 1, 16 and 64 agents and aliases run four times each. The two modes alternate order.

Adding prepared lists and their alias keys retained 366 bytes at one alias, 4,196 bytes at 16 and 16,772 bytes at 64. The same alias count gave the same difference at all three agent counts. The single successful peer read used 4 allocation calls with a prepared list and 17 with dynamic resolution. Policy registration and update scratch space are reported separately. The counter excludes allocator bookkeeping, stack, RSS, service infrastructure, fixed fields common to both modes and transient internals of a realloc. A larger rule set or a long-lived reader pinning an older revision can increase memory.

## Reproduce

Use a clean source directory at the pinned tree. Build the daemon **before** any experimental patch, or in a separate checkout. The allocation executable comes from the isolated [build script](build.py). The real process sampler requires macOS, the SDK with clang, Python 3.11+ and permission to read the test child’s counters. No remote service credentials are required.

```sh
# Run in the unmodified combined V4 source tree.
env CARGO_INCREMENTAL=0 cargo +1.98.0 build --locked --release -j 5 -p zeroclaw --bin zeroclaw --no-default-features --features agent-runtime,gateway,channel-filesystem,channel-telegram
# Run in the benchmark study directory, with a new writable output root.
python3 -B daemon_resources.py "$DAEMON" "$OUT/daemon-data"
python3 -B heap.py "$SCRATCH/build/allocations" "$OUT/heap-data"
python3 -B resource_report.py "$OUT"
```

Set `DAEMON` to the newly built release executable and `SCRATCH` to the benchmark build location described in [README.md](README.md). Use the same machine and settings for comparisons. Keep thermally busy builds out of the timed run. Compare equal numbers of live sessions and configured channels. The raw JSONL records and their checksums are the source of the reported medians.
