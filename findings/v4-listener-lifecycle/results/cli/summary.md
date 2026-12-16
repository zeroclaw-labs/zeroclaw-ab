# Matched daemon results

6 paired starts with the cli writer. The control recorded 6 saved_only. The candidate completed 24 changes across 6 processes with 12 held turns. There were 0 overlapping alias polls.

The release executable changed from 28,685,424 to 28,735,408 bytes (+49,984 bytes, +0.17%).

## Comparable work before the first edit

Each entry shows control → candidate medians. Ready is time to RPC and all initial polls. CPU is relative to one core at idle. A prompt batch includes every agent. Footprint and resident memory can overlap.

| Agents | Ready ms | Idle CPU % | Idle MiB | Held MiB | Held RSS MiB | Held descriptors | Batch ms | CPU ms per agent |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 381.784 → 380.537 | 0.092 → 0.116 | 19.383 → 19.211 | 27.204 → 27.297 | 50.500 → 50.430 | 54.500 → 54.500 | 5.832 → 5.737 | 4.848 → 4.815 |

## Candidate activation and recovery

Median / nearest-rank p95 in milliseconds. Each group pools matching events. The first start from zero can construct channel contexts for every enabled agent. Warm starts include both later starts from zero and additions alongside siblings.

| Phase | Events | Writer | Poll or close | Receipt | Daemon CPU |
|---|---:|---:|---:|---:|---:|
| Warm enable | 12 | 184.90 / 195.02 | 185.20 / 196.68 | 217.90 / 229.29 | 85.72 / 90.88 |
| Disable | 12 | 70.05 / 75.58 | 68.54 / 74.39 | 71.38 / 77.11 | 10.64 / 13.01 |

The candidate verified 60 post-edit /model replies. Median / p95 reply time was 9.98 / 15.41 ms. The maximum lifetime footprint was 30.59 MiB. The final settled descriptor change ranged from +0 to +0.

Daemon shutdown time in ms, median / p95. This includes releasing the fixtures. Control 594.69 / 607.06. Candidate 591.73 / 601.54. The control stops at its first interruption or refusal, so shutdown work differs.

The mock observes closure and status at approximately 10 ms intervals. Local service and startup times are descriptive. No public-network or significance claim.
