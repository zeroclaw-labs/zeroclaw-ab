# Telegram listener lifecycle

rpc writer, 3 round(s) per case. Binary SHA-256 `64eaf54744ed680c61506fd14bffe87d8a03c80e2f8bac34c01aa93d029c7382`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | off | 76.74 | 0.21 | 13.02 | 33.03 | 32.00 | 4.37 / 4.76 | — |
| 1 | 0 | on | 320.82 | 0.12 | 17.16 | 38.80 | 39.00 | 4.29 / 4.49 | — |
| 1 | 1 | off | 312.34 | 0.14 | 17.11 | 38.77 | 39.00 | 4.25 / 4.74 | — |
| 1 | 1 | on | 374.45 | 0.14 | 18.52 | 40.17 | 40.00 | 4.34 / 4.68 | — |
| 1 | 2 | off | 374.66 | 0.13 | 18.64 | 40.31 | 40.00 | 4.53 / 4.96 | — |
| 1 | 2 | on | 418.04 | 0.13 | 19.45 | 41.11 | 41.00 | 4.10 / 4.79 | — |
| 16 | 0 | off | 85.10 | 1.22 | 18.56 | 38.58 | 32.00 | 39.90 / 61.00 | — |
| 16 | 0 | on | 346.61 | 0.14 | 32.16 | 53.80 | 99.00 | 39.62 / 98.00 | — |
| 16 | 1 | off | 350.73 | 0.16 | 32.19 | 53.84 | 99.00 | 45.78 / 88.93 | — |
| 16 | 1 | on | 408.70 | 0.14 | 33.69 | 55.34 | 100.00 | 41.03 / 65.28 | — |
| 16 | 2 | off | 402.38 | 0.13 | 33.17 | 54.84 | 100.00 | 56.65 / 92.30 | — |
| 16 | 2 | on | 448.31 | 0.13 | 34.38 | 56.03 | 101.00 | 39.66 / 64.58 | — |
| 64 | 0 | off | 99.18 | 4.01 | 36.47 | 56.47 | 32.00 | 89.40 / 137.63 | — |
| 64 | 0 | on | 475.99 | 0.12 | 104.42 | 126.03 | 291.00 | 87.90 / 117.27 | — |
| 64 | 1 | off | 468.89 | 0.14 | 104.53 | 126.14 | 291.00 | 82.71 / 127.44 | — |
| 64 | 1 | on | 523.67 | 0.14 | 105.98 | 127.61 | 292.00 | 93.70 / 143.22 | — |
| 64 | 2 | off | 523.68 | 0.14 | 105.75 | 127.38 | 292.00 | 98.22 / 130.74 | — |
| 64 | 2 | on | 527.41 | 0.13 | 106.16 | 127.78 | 293.00 | 93.56 / 157.94 | — |

## Control outcomes

These are observations at the first interruption or refusal. A save does not establish activation. Detection includes the two-second wait in the CLI saved-only case. The final columns count processes.

| Agents | Siblings | Initial | Observed | Detection ms | Saved | Sibling poll closed |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | off | 3 × prompt_interrupted | 29.14 | 3 | 0 |
| 1 | 0 | on | 3 × prompt_interrupted | 30.35 | 3 | 0 |
| 1 | 1 | off | 3 × prompt_interrupted | 30.07 | 3 | 3 |
| 1 | 1 | on | 3 × prompt_interrupted | 30.39 | 3 | 3 |
| 1 | 2 | off | 3 × prompt_interrupted | 30.36 | 3 | 3 |
| 1 | 2 | on | 3 × prompt_interrupted | 31.51 | 3 | 3 |
| 16 | 0 | off | 3 × prompt_interrupted | 29.82 | 3 | 0 |
| 16 | 0 | on | 3 × prompt_interrupted | 31.86 | 3 | 0 |
| 16 | 1 | off | 3 × prompt_interrupted | 34.12 | 3 | 3 |
| 16 | 1 | on | 3 × prompt_interrupted | 33.66 | 3 | 3 |
| 16 | 2 | off | 3 × prompt_interrupted | 32.41 | 3 | 3 |
| 16 | 2 | on | 3 × prompt_interrupted | 32.58 | 3 | 3 |
| 64 | 0 | off | 3 × prompt_interrupted | 43.20 | 3 | 0 |
| 64 | 0 | on | 3 × prompt_interrupted | 45.43 | 3 | 0 |
| 64 | 1 | off | 3 × prompt_interrupted | 47.00 | 3 | 3 |
| 64 | 1 | on | 3 × prompt_interrupted | 42.00 | 3 | 3 |
| 64 | 2 | off | 3 × prompt_interrupted | 39.31 | 3 | 3 |
| 64 | 2 | on | 3 × prompt_interrupted | 44.21 | 3 | 3 |
