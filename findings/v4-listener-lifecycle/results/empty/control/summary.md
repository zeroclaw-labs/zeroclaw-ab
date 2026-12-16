# Telegram listener lifecycle

rpc writer, 3 round(s) per case. Binary SHA-256 `7534f751880d6eac909e1a03328b907a9cd3c14e78645d46319d482ff33efdb0`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | off | 80.92 | 0.46 | 13.14 | 33.16 | 32.00 | 4.47 / 4.81 | — |
| 1 | 0 | on | 328.71 | 0.11 | 17.25 | 38.70 | 39.00 | 4.31 / 4.84 | — |
| 1 | 1 | off | 295.98 | 0.11 | 17.14 | 38.59 | 39.00 | 4.50 / 4.63 | — |
| 1 | 1 | on | 371.91 | 0.11 | 18.19 | 39.62 | 40.00 | 4.41 / 4.67 | — |
| 16 | 0 | off | 87.11 | 1.99 | 18.66 | 38.64 | 32.00 | 39.18 / 83.48 | — |
| 16 | 0 | on | 343.06 | 0.12 | 31.98 | 53.44 | 99.00 | 39.06 / 44.83 | — |
| 16 | 1 | off | 353.44 | 0.13 | 31.92 | 53.38 | 99.00 | 39.51 / 58.03 | — |
| 16 | 1 | on | 410.67 | 0.11 | 33.31 | 54.75 | 100.00 | 49.40 / 89.14 | — |
| 64 | 0 | off | 84.94 | 8.26 | 36.06 | 56.03 | 32.00 | 96.96 / 105.42 | — |
| 64 | 0 | on | 466.56 | 0.11 | 104.14 | 125.58 | 291.00 | 90.00 / 136.39 | — |
| 64 | 1 | off | 462.76 | 0.10 | 104.08 | 125.50 | 291.00 | 91.55 / 111.42 | — |
| 64 | 1 | on | 528.13 | 0.12 | 105.53 | 126.94 | 292.00 | 94.06 / 121.29 | — |

## Control outcomes

These are observations at the first interruption or refusal. A save does not establish activation. Detection includes the two-second wait in the CLI saved-only case. The final columns count processes.

| Agents | Siblings | Initial | Observed | Detection ms | Saved | Sibling poll closed |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | off | 3 × control_continued | — | 0 | 0 |
| 1 | 0 | on | 3 × control_continued | — | 0 | 0 |
| 1 | 1 | off | 3 × control_continued | — | 0 | 0 |
| 1 | 1 | on | 3 × control_continued | — | 0 | 0 |
| 16 | 0 | off | 3 × control_continued | — | 0 | 0 |
| 16 | 0 | on | 3 × control_continued | — | 0 | 0 |
| 16 | 1 | off | 3 × control_continued | — | 0 | 0 |
| 16 | 1 | on | 3 × control_continued | — | 0 | 0 |
| 64 | 0 | off | 3 × control_continued | — | 0 | 0 |
| 64 | 0 | on | 3 × control_continued | — | 0 | 0 |
| 64 | 1 | off | 3 × control_continued | — | 0 | 0 |
| 64 | 1 | on | 3 × control_continued | — | 0 | 0 |
