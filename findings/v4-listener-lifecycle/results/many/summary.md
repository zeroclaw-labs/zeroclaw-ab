# Matched daemon results

8 paired starts with the rpc writer. The control recorded 8 prompt_interrupted. The candidate completed 32 changes across 8 processes with 260 held turns. There were 0 overlapping alias polls.

The release executable changed from 28,685,424 to 28,735,408 bytes (+49,984 bytes, +0.17%).

## Comparable work before the first edit

Each entry shows control → candidate medians. Ready is time to RPC and all initial polls. CPU is relative to one core at idle. A prompt batch includes every agent. Footprint and resident memory can overlap.

| Agents | Ready ms | Idle CPU % | Idle MiB | Held MiB | Held RSS MiB | Held descriptors | Batch ms | CPU ms per agent |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 395.979 → 412.322 | 0.127 → 0.109 | 25.251 → 25.602 | 29.797 → 30.079 | 53.102 → 53.219 | 82.500 → 83.000 | 4.184 → 4.252 | 4.623 → 4.581 |
| 64 | 580.706 → 581.267 | 0.126 → 0.148 | 121.133 → 121.680 | 298.009 → 284.181 | 325.680 → 324.672 | 651.000 → 651.500 | 94.404 → 91.324 | 5.978 → 5.969 |

## Candidate activation and recovery

Median / nearest-rank p95 in milliseconds. Each group pools matching events. The first start from zero can construct channel contexts for every enabled agent. Warm starts include both later starts from zero and additions alongside siblings.

| Phase | Events | Writer | Poll or close | Receipt | Daemon CPU |
|---|---:|---:|---:|---:|---:|
| Warm enable | 16 | 160.61 / 178.49 | 162.15 / 179.82 | 197.65 / 214.55 | 110.27 / 146.06 |
| Disable | 16 | 48.42 / 56.07 | 48.36 / 55.93 | 67.94 / 81.20 | 32.48 / 53.93 |

The candidate verified 80 post-edit /model replies. Median / p95 reply time was 9.36 / 14.71 ms. The maximum lifetime footprint was 316.42 MiB. The final settled descriptor change ranged from -3 to +0.

Daemon shutdown time in ms, median / p95. This includes releasing the fixtures. Control 589.98 / 649.23. Candidate 620.75 / 696.65. The control stops at its first interruption or refusal, so shutdown work differs.

The mock observes closure and status at approximately 10 ms intervals. Local service and startup times are descriptive. No public-network or significance claim.
