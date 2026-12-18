# Telegram listener lifecycle

rpc writer, 1 round(s) per case. Binary SHA-256 `64eaf54744ed680c61506fd14bffe87d8a03c80e2f8bac34c01aa93d029c7382`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 15 | off | 314.29 | 0.15 | 19.58 | 41.23 | 53.00 | 4.33 / 4.52 | — |
| 1 | 15 | on | 373.10 | 0.11 | 21.00 | 42.67 | 54.00 | 4.19 / 4.61 | — |
| 1 | 63 | off | 434.26 | 0.12 | 29.50 | 51.16 | 101.00 | 4.16 / 4.60 | — |
| 1 | 63 | on | 418.86 | 0.13 | 29.88 | 51.52 | 102.00 | 4.18 / 4.29 | — |
| 64 | 15 | off | 554.27 | 0.09 | 111.36 | 132.98 | 305.00 | 93.61 / 102.46 | — |
| 64 | 15 | on | 532.60 | 0.15 | 111.66 | 133.28 | 306.00 | 85.90 / 100.71 | — |
| 64 | 63 | off | 607.14 | 0.11 | 130.99 | 152.59 | 353.00 | 95.20 / 97.22 | — |
| 64 | 63 | on | 610.80 | 0.22 | 130.61 | 152.22 | 354.00 | 103.50 / 2108.99 | — |

## Control outcomes

These are observations at the first interruption or refusal. A save does not establish activation. Detection includes the two-second wait in the CLI saved-only case. The final columns count processes.

| Agents | Siblings | Initial | Observed | Detection ms | Saved | Sibling poll closed |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 15 | off | 1 × prompt_interrupted | 32.41 | 1 | 1 |
| 1 | 15 | on | 1 × prompt_interrupted | 32.79 | 1 | 1 |
| 1 | 63 | off | 1 × prompt_interrupted | 34.57 | 1 | 1 |
| 1 | 63 | on | 1 × prompt_interrupted | 36.28 | 1 | 1 |
| 64 | 15 | off | 1 × prompt_interrupted | 40.50 | 1 | 1 |
| 64 | 15 | on | 1 × prompt_interrupted | 42.87 | 1 | 1 |
| 64 | 63 | off | 1 × prompt_interrupted | 46.60 | 1 | 1 |
| 64 | 63 | on | 1 × prompt_interrupted | 38.93 | 1 | 1 |
