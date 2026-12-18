# Telegram listener lifecycle

cli writer, 3 round(s) per case. Binary SHA-256 `7534f751880d6eac909e1a03328b907a9cd3c14e78645d46319d482ff33efdb0`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | 376.95 | 0.10 | 18.97 | 40.41 | 44.00 | 5.47 / 6.25 | 10.85 / 14.77 |
| 2 | 2 | on | 388.40 | 0.13 | 19.22 | 40.66 | 45.00 | 5.90 / 9.80 | 9.75 / 14.82 |

## Live transitions

Each pair is median / nearest-rank p95 in ms. Wire is time to a held positive-timeout poll on enable or observed TCP closure on disable. CPU is median daemon CPU time through confirmation, excluding CLI and mock processes. Reply measures a local /model command from update release to the matching sendMessage.

| Agents | Siblings | Initial | Action | Count | Writer | Receipt | Wire | CPU ms | Reply |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | enable | 6 | 174.31 / 186.54 | 207.47 / 229.29 | 174.61 / 186.80 | 84.85 | 9.19 / 15.41 |
| 2 | 2 | off | disable | 6 | 71.78 / 72.45 | 73.19 / 73.88 | 70.10 / 70.91 | 10.64 | 10.51 / 19.81 |
| 2 | 2 | on | enable | 6 | 193.01 / 195.02 | 224.85 / 226.11 | 193.32 / 196.68 | 88.13 | 8.44 / 17.02 |
| 2 | 2 | on | disable | 6 | 62.31 / 75.58 | 63.56 / 77.11 | 61.29 / 74.39 | 10.65 | 11.92 / 18.53 |

## Resources across complete cycles

Compare the original held state and the settled state after returning to the same number of active bots. The lifetime peak also includes startup and follow-up turns.

| Agents | Siblings | Initial | Held MiB | After cycles MiB | FD change | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | 27.13 | 29.81 | 0.00 | 30.31 |
| 2 | 2 | on | 27.64 | 29.86 | 0.00 | 30.41 |
