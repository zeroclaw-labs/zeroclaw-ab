# Telegram listener lifecycle

rpc writer, 1 round(s) per case. Binary SHA-256 `7534f751880d6eac909e1a03328b907a9cd3c14e78645d46319d482ff33efdb0`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 15 | off | 400.81 | 0.10 | 20.77 | 42.20 | 53.00 | 4.34 / 4.47 | 8.40 / 14.76 |
| 1 | 15 | on | 397.81 | 0.16 | 20.78 | 42.23 | 54.00 | 4.15 / 4.65 | 7.90 / 9.76 |
| 1 | 63 | off | 423.83 | 0.11 | 30.42 | 51.88 | 101.00 | 4.27 / 4.37 | 8.75 / 11.39 |
| 1 | 63 | on | 437.11 | 0.11 | 30.63 | 52.06 | 102.00 | 4.24 / 4.94 | 6.95 / 9.18 |
| 64 | 15 | off | 541.84 | 0.16 | 110.97 | 132.38 | 305.00 | 92.17 / 102.76 | 96.05 / 96.78 |
| 64 | 15 | on | 558.15 | 0.19 | 111.58 | 132.98 | 306.00 | 96.45 / 108.51 | 91.64 / 95.05 |
| 64 | 63 | off | 607.41 | 0.13 | 131.78 | 153.17 | 353.00 | 86.47 / 4029.41 | 96.22 / 97.51 |
| 64 | 63 | on | 604.38 | 0.14 | 132.17 | 153.58 | 354.00 | 90.48 / 95.42 | 91.35 / 100.11 |

## Live transitions

Each pair is median / nearest-rank p95 in ms. Wire is time to a held positive-timeout poll on enable or observed TCP closure on disable. CPU is median daemon CPU time through confirmation, excluding CLI and mock processes. Reply measures a local /model command from update release to the matching sendMessage.

| Agents | Siblings | Initial | Action | Count | Writer | Receipt | Wire | CPU ms | Reply |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 15 | off | enable | 2 | 153.77 / 159.07 | 187.19 / 191.28 | 155.22 / 160.50 | 90.81 | 8.90 / 13.61 |
| 1 | 15 | off | disable | 2 | 41.05 / 42.11 | 61.02 / 62.47 | 41.14 / 42.17 | 22.27 | 8.39 / 13.59 |
| 1 | 15 | on | enable | 2 | 156.48 / 158.69 | 193.63 / 199.32 | 158.00 / 160.26 | 93.16 | 8.81 / 14.53 |
| 1 | 15 | on | disable | 2 | 37.94 / 40.46 | 46.80 / 51.67 | 37.94 / 40.53 | 15.60 | 7.01 / 9.47 |
| 1 | 63 | off | enable | 2 | 162.68 / 169.24 | 199.70 / 207.12 | 164.39 / 171.04 | 104.77 | 6.60 / 12.89 |
| 1 | 63 | off | disable | 2 | 45.61 / 45.95 | 65.21 / 65.56 | 45.52 / 45.88 | 30.57 | 10.89 / 14.60 |
| 1 | 63 | on | enable | 2 | 164.07 / 166.46 | 196.79 / 200.26 | 165.43 / 167.74 | 106.44 | 7.46 / 14.49 |
| 1 | 63 | on | disable | 2 | 47.19 / 49.21 | 65.55 / 67.78 | 47.13 / 49.11 | 27.06 | 9.21 / 14.05 |
| 64 | 15 | off | enable | 2 | 165.59 / 178.49 | 202.59 / 214.55 | 167.12 / 179.82 | 118.12 | 9.76 / 17.27 |
| 64 | 15 | off | disable | 2 | 49.88 / 50.24 | 70.06 / 72.04 | 49.80 / 50.16 | 33.63 | 13.02 / 15.14 |
| 64 | 15 | on | enable | 2 | 168.13 / 176.72 | 202.93 / 209.88 | 169.80 / 178.42 | 111.14 | 10.41 / 14.10 |
| 64 | 15 | on | disable | 2 | 49.94 / 51.09 | 70.05 / 71.88 | 49.87 / 50.97 | 38.89 | 8.90 / 17.90 |
| 64 | 63 | off | enable | 2 | 171.39 / 176.76 | 208.16 / 212.93 | 172.98 / 178.46 | 137.61 | 10.95 / 14.32 |
| 64 | 63 | off | disable | 2 | 55.63 / 56.07 | 79.75 / 81.20 | 55.52 / 55.93 | 49.16 | 11.76 / 18.20 |
| 64 | 63 | on | enable | 2 | 163.48 / 171.28 | 201.79 / 209.97 | 165.16 / 172.74 | 117.50 | 9.33 / 14.71 |
| 64 | 63 | on | disable | 2 | 50.47 / 52.89 | 72.44 / 75.94 | 50.41 / 52.85 | 46.19 | 6.89 / 8.16 |

## Resources across complete cycles

Compare the original held state and the settled state after returning to the same number of active bots. The lifetime peak also includes startup and follow-up turns.

| Agents | Siblings | Initial | Held MiB | After cycles MiB | FD change | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 15 | off | 24.59 | 27.47 | 0.00 | 27.80 |
| 1 | 15 | on | 25.41 | 27.44 | 0.00 | 27.89 |
| 1 | 63 | off | 34.75 | 37.03 | -3.00 | 37.23 |
| 1 | 63 | on | 34.95 | 37.06 | 0.00 | 37.20 |
| 64 | 15 | off | 277.99 | 282.33 | -3.00 | 282.53 |
| 64 | 15 | on | 257.17 | 261.45 | 0.00 | 265.28 |
| 64 | 63 | off | 290.38 | 294.45 | -3.00 | 294.64 |
| 64 | 63 | on | 311.52 | 316.42 | -1.00 | 316.42 |
