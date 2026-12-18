# V4 draft daemon resources

Medians of 3 fresh processes per cell. Memory in MiB. The first five memory columns use macOS physical footprint. RSS is separate and can include shared pages. The peak covers startup through the last prompt.

| Agents | Bots | Configured | Sessions open | Warm | Streaming | Peak | Warm RSS | Streaming RSS |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 12.81 | 13.52 | 19.05 | 19.36 | 20.30 | 41.02 | 41.42 |
| 16 | 0 | 18.42 | 27.95 | 38.00 | 56.05 | 58.41 | 59.95 | 78.05 |
| 64 | 0 | 36.33 | 99.31 | 122.56 | 196.66 | 198.50 | 145.17 | 221.66 |
| 1 | 1 | 17.00 | 17.41 | 20.28 | 20.70 | 21.64 | 42.62 | 43.16 |
| 16 | 1 | 31.83 | 41.34 | 49.61 | 67.33 | 69.44 | 71.94 | 89.69 |
| 64 | 1 | 104.02 | 167.89 | 188.25 | 262.59 | 264.72 | 211.22 | 288.02 |
| 1 | 16 | 20.84 | 21.41 | 23.31 | 23.70 | 24.73 | 45.70 | 46.17 |
| 1 | 64 | 29.13 | 29.91 | 31.91 | 32.80 | 34.16 | 54.45 | 55.50 |
| 16 | 16 | 36.28 | 45.63 | 52.84 | 70.28 | 72.53 | 75.20 | 92.67 |
| 64 | 64 | 125.94 | 196.17 | 214.08 | 286.59 | 289.50 | 237.05 | 312.00 |

## Process resources

Warm CPU is a percentage of one core during a short idle interval. CPU per turn measures the final sequential round. Disk is logical file size in the temporary home before shutdown. Threads and descriptors are snapshots.

| Agents | Bots | Warm threads | Streaming threads | Warm FDs | Streaming FDs | Warm CPU | CPU ms/turn | Disk MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 17 | 17 | 36 | 37 | 0.117% | 8.58 | 1.22 |
| 16 | 0 | 17 | 29 | 96 | 115 | 0.100% | 6.53 | 6.14 |
| 64 | 0 | 18 | 59 | 288 | 352 | 0.139% | 6.54 | 9.39 |
| 1 | 1 | 17 | 16 | 43 | 44 | 0.134% | 7.88 | 1.22 |
| 16 | 1 | 17 | 29 | 163 | 179 | 0.128% | 6.43 | 6.14 |
| 64 | 1 | 17 | 51 | 547 | 611 | 0.129% | 6.66 | 9.40 |
| 1 | 16 | 17 | 16 | 58 | 59 | 0.137% | 7.35 | 1.26 |
| 1 | 64 | 17 | 16 | 106 | 107 | 0.167% | 7.88 | 1.29 |
| 16 | 16 | 18 | 29 | 178 | 194 | 0.148% | 6.73 | 6.13 |
| 64 | 64 | 18 | 53 | 610 | 676 | 0.128% | 6.59 | 9.44 |

## Changes on the original RPC stream

All times in ms. File CPU covers a fixed two-second window including idle work after atomic replacement. Model switching took place with every session streaming. The final two columns amortize five sequential pacing edits and two status calls. CPU is summed across daemon threads. Wall time includes local RPC.

| Agents | Bots | File CPU | Model CPU | Model wall | Pacing CPU | Pacing wall |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 4.89 | 11.25 | 37.42 | 6.55 | 29.28 |
| 16 | 0 | 6.20 | 11.65 | 34.87 | 7.36 | 30.36 |
| 64 | 0 | 8.77 | 19.68 | 43.91 | 16.17 | 41.15 |
| 1 | 1 | 4.10 | 11.29 | 34.55 | 6.09 | 28.91 |
| 16 | 1 | 5.19 | 11.40 | 35.22 | 7.42 | 30.26 |
| 64 | 1 | 8.43 | 19.52 | 43.61 | 16.19 | 40.85 |
| 1 | 16 | 5.51 | 15.04 | 43.97 | 7.37 | 29.57 |
| 1 | 64 | 8.46 | 21.96 | 49.35 | 11.34 | 34.31 |
| 16 | 16 | 4.78 | 14.75 | 39.85 | 9.14 | 33.21 |
| 64 | 64 | 11.81 | 30.12 | 53.33 | 21.48 | 45.34 |
