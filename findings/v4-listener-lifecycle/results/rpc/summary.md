# Matched daemon results

54 paired starts with the rpc writer. The control recorded 54 prompt_interrupted. The candidate completed 216 changes across 54 processes with 1458 held turns. There were 0 overlapping alias polls.

The release executable changed from 28,685,424 to 28,735,408 bytes (+49,984 bytes, +0.17%).

## Comparable work before the first edit

Each entry shows control → candidate medians. Ready is time to RPC and all initial polls. CPU is relative to one core at idle. A prompt batch includes every agent. Footprint and resident memory can overlap.

| Agents | Ready ms | Idle CPU % | Idle MiB | Held MiB | Held RSS MiB | Held descriptors | Batch ms | CPU ms per agent |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 353.126 → 357.085 | 0.136 → 0.133 | 17.797 → 17.782 | 22.907 → 22.501 | 46.219 → 45.625 | 44.500 → 44.500 | 4.305 → 4.301 | 4.691 → 4.565 |
| 16 | 371.370 → 377.716 | 0.139 → 0.141 | 32.446 → 32.485 | 77.243 → 76.149 | 100.469 → 99.195 | 179.500 → 179.500 | 41.278 → 43.096 | 5.697 → 5.739 |
| 64 | 495.899 → 515.367 | 0.141 → 0.131 | 105.212 → 104.868 | 275.415 → 275.462 | 304.680 → 302.898 | 614.000 → 613.000 | 92.150 → 93.604 | 5.905 → 5.976 |

## Candidate activation and recovery

Median / nearest-rank p95 in milliseconds. Each group pools matching events. The first start from zero can construct channel contexts for every enabled agent. Warm starts include both later starts from zero and additions alongside siblings.

| Phase | Events | Writer | Poll or close | Receipt | Daemon CPU |
|---|---:|---:|---:|---:|---:|
| Cold first | 9 | 151.46 / 165.12 | 419.76 / 615.03 | 440.20 / 639.19 | 291.87 / 514.29 |
| Warm enable | 99 | 167.25 / 192.59 | 168.78 / 194.18 | 198.81 / 231.68 | 101.05 / 120.95 |
| Disable | 108 | 39.78 / 54.60 | 39.83 / 54.52 | 50.67 / 76.97 | 19.37 / 36.30 |

The candidate verified 324 post-edit /model replies. Median / p95 reply time was 11.34 / 17.32 ms. The maximum lifetime footprint was 287.36 MiB. The final settled descriptor change ranged from -3 to +257.

Daemon shutdown time in ms, median / p95. This includes releasing the fixtures. Control 595.39 / 661.13. Candidate 598.78 / 664.98. The control stops at its first interruption or refusal, so shutdown work differs.

The mock observes closure and status at approximately 10 ms intervals. Local service and startup times are descriptive. No public-network or significance claim.
