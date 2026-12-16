# Matched daemon results

6 paired starts with the batch writer. The control recorded 6 prompt_interrupted. The candidate completed 24 changes across 6 processes with 12 held turns. There were 0 overlapping alias polls.

The release executable changed from 28,685,424 to 28,735,408 bytes (+49,984 bytes, +0.17%).

## Comparable work before the first edit

Each entry shows control → candidate medians. Ready is time to RPC and all initial polls. CPU is relative to one core at idle. A prompt batch includes every agent. Footprint and resident memory can overlap.

| Agents | Ready ms | Idle CPU % | Idle MiB | Held MiB | Held RSS MiB | Held descriptors | Batch ms | CPU ms per agent |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 366.412 → 383.875 | 0.116 → 0.128 | 19.251 → 19.196 | 27.118 → 27.172 | 50.406 → 50.297 | 54.500 → 55.000 | 5.761 → 5.727 | 4.937 → 4.819 |

## Candidate activation and recovery

Median / nearest-rank p95 in milliseconds. Each group pools matching events. The first start from zero can construct channel contexts for every enabled agent. Warm starts include both later starts from zero and additions alongside siblings.

| Phase | Events | Writer | Poll or close | Receipt | Daemon CPU |
|---|---:|---:|---:|---:|---:|
| Warm enable | 12 | 155.75 / 167.41 | 157.28 / 168.89 | 185.93 / 211.97 | 89.80 / 99.10 |
| Disable | 12 | 35.73 / 46.72 | 35.74 / 46.66 | 37.83 / 66.18 | 14.88 / 18.72 |

The candidate verified 60 post-edit /model replies. Median / p95 reply time was 9.27 / 15.25 ms. The maximum lifetime footprint was 30.27 MiB. The final settled descriptor change ranged from -1 to +0.

Daemon shutdown time in ms, median / p95. This includes releasing the fixtures. Control 583.61 / 594.36. Candidate 587.38 / 602.19. The control stops at its first interruption or refusal, so shutdown work differs.

The mock observes closure and status at approximately 10 ms intervals. Local service and startup times are descriptive. No public-network or significance claim.
