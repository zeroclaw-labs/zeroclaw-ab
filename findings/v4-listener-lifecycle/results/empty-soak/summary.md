# Telegram listener lifecycle

rpc writer, 1 round(s) per case. Binary SHA-256 `59f4382a043a8c8876158337823182f2a9181df94a172f4332ca852a0ee30704`. All fixtures are local.

## Startup and steady-state RPC

Medians. Ready includes initial RPC and positive-timeout polls. Before and after show median / nearest-rank p95 of concurrent prompt batch times in ms. Idle CPU is relative to one core. Footprint and RSS overlap.

| Agents | Siblings | Initial | Ready ms | Idle CPU % | Idle MiB | Idle RSS MiB | Idle FDs | Before ms | After ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | 0 | off | 85.58 | 1.34 | 18.30 | 38.33 | 32.00 | 59.74 / 59.74 | 40.32 / 40.32 |

## Live transitions

Each pair is median / nearest-rank p95 in ms. Wire is time to a held positive-timeout poll on enable or observed TCP closure on disable. CPU is median daemon CPU time through confirmation, excluding CLI and mock processes. Reply measures a local /model command from update release to the matching sendMessage.

| Agents | Siblings | Initial | Action | Count | Writer | Receipt | Wire | CPU ms | Reply |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | 0 | off | enable | 10 | 171.45 / 176.27 | 247.73 / 451.95 | 214.43 / 415.70 | 142.19 | 13.15 / 17.28 |
| 16 | 0 | off | disable | 10 | 44.22 / 46.66 | 63.39 / 65.47 | 44.20 / 46.57 | 27.53 | — |

## Resources across complete cycles

Compare the original held state and the settled state after returning to the same number of active bots. The lifetime peak also includes startup and follow-up turns.

| Agents | Siblings | Initial | Held MiB | After cycles MiB | FD change | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | 0 | off | 62.53 | 83.94 | 33.00 | 84.33 |
