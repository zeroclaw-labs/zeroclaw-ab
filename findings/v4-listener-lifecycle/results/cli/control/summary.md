# Telegram listener lifecycle

cli writer, 3 round(s) per case. Binary SHA-256 `64eaf54744ed680c61506fd14bffe87d8a03c80e2f8bac34c01aa93d029c7382`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | 371.15 | 0.10 | 19.31 | 40.97 | 44.00 | 5.62 / 6.45 | — |
| 2 | 2 | on | 418.45 | 0.08 | 20.19 | 41.84 | 45.00 | 6.04 / 6.57 | — |

## Control outcomes

These are observations at the first interruption or refusal. A save does not establish activation. Detection includes the two-second wait in the CLI saved-only case. The final columns count processes.

| Agents | Siblings | Initial | Observed | Detection ms | Saved | Sibling poll closed |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | 3 × saved_only | 2155.45 | 3 | 0 |
| 2 | 2 | on | 3 × saved_only | 2060.09 | 3 | 0 |
