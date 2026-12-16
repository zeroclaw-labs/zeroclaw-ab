# Telegram listener lifecycle

rpc writer, 1 round(s) per case. Binary SHA-256 `7534f751880d6eac909e1a03328b907a9cd3c14e78645d46319d482ff33efdb0`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | 1 | off | 350.38 | 0.14 | 32.05 | 53.50 | 99.00 | 39.66 / 42.01 | 63.28 / 118.23 |
| 16 | 1 | on | 400.50 | 0.14 | 33.33 | 54.75 | 100.00 | 43.34 / 57.33 | 61.16 / 88.22 |

## Live transitions

Each pair is median / nearest-rank p95 in ms. Wire is time to a held positive-timeout poll on enable or observed TCP closure on disable. CPU is median daemon CPU time through confirmation, excluding CLI and mock processes. Reply measures a local /model command from update release to the matching sendMessage.

| Agents | Siblings | Initial | Action | Count | Writer | Receipt | Wire | CPU ms | Reply |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | 1 | off | enable | 20 | 172.90 / 214.65 | 204.54 / 248.40 | 174.50 / 216.58 | 100.14 | 11.09 / 15.71 |
| 16 | 1 | off | disable | 20 | 43.29 / 90.69 | 59.57 / 103.86 | 43.26 / 90.56 | 20.94 | 13.51 / 17.65 |
| 16 | 1 | on | enable | 20 | 169.60 / 177.55 | 200.75 / 207.27 | 171.10 / 179.01 | 100.04 | 10.19 / 16.12 |
| 16 | 1 | on | disable | 20 | 38.39 / 43.51 | 54.09 / 63.59 | 38.45 / 43.60 | 19.45 | 15.06 / 17.03 |

## Resources across complete cycles

Compare the original held state and the settled state after returning to the same number of active bots. The lifetime peak also includes startup and follow-up turns.

| Agents | Siblings | Initial | Held MiB | After cycles MiB | FD change | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | 1 | off | 76.84 | 82.24 | 0.00 | 82.97 |
| 16 | 1 | on | 79.06 | 84.34 | 0.00 | 84.97 |
