# Telegram listener lifecycle

batch writer, 3 round(s) per case. Binary SHA-256 `7534f751880d6eac909e1a03328b907a9cd3c14e78645d46319d482ff33efdb0`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | 378.52 | 0.13 | 19.17 | 40.61 | 44.00 | 5.84 / 6.84 | 11.38 / 12.21 |
| 2 | 2 | on | 384.43 | 0.13 | 19.22 | 40.66 | 45.00 | 5.61 / 6.37 | 9.02 / 15.50 |

## Live transitions

Each pair is median / nearest-rank p95 in ms. Wire is time to a held positive-timeout poll on enable or observed TCP closure on disable. CPU is median daemon CPU time through confirmation, excluding CLI and mock processes. Reply measures a local /model command from update release to the matching sendMessage.

| Agents | Siblings | Initial | Action | Count | Writer | Receipt | Wire | CPU ms | Reply |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | enable | 6 | 148.69 / 162.01 | 183.69 / 193.13 | 150.27 / 163.54 | 85.36 | 9.54 / 16.08 |
| 2 | 2 | off | disable | 6 | 37.50 / 46.72 | 39.82 / 66.18 | 37.50 / 46.66 | 16.02 | 9.14 / 16.97 |
| 2 | 2 | on | enable | 6 | 160.98 / 167.41 | 195.21 / 211.97 | 162.49 / 168.89 | 94.19 | 7.91 / 17.47 |
| 2 | 2 | on | disable | 6 | 33.47 / 36.30 | 37.31 / 44.09 | 33.45 / 36.29 | 8.62 | 9.46 / 13.82 |

## Resources across complete cycles

Compare the original held state and the settled state after returning to the same number of active bots. The lifetime peak also includes startup and follow-up turns.

| Agents | Siblings | Initial | Held MiB | After cycles MiB | FD change | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 2 | off | 27.16 | 29.14 | 0.00 | 29.73 |
| 2 | 2 | on | 27.19 | 29.36 | 0.00 | 29.67 |
