# What happens when the last bot stops?

Retain is the listener draft. Teardown is a rejected experiment that drops the whole channel dispatcher and rebuilds it on the next start. Both arms include the same CLI changes.

36 matched process pairs, 144 edits and 972 held RPC turns per arm. Release executables were 28,735,408 and 28,751,952 bytes. Neither arm lost a held turn or overlapped polls. These probes do not test in-memory channel history or continuity of channel policy counters.

## Starting and ending with zero listeners

Each value is the median of 3 per-process differences after 2 complete on/off cycles. We compare the last settled snapshot with the same process holding the original RPC streams before first activation. RSS and physical footprint overlap. CPU is summed across the measured edits in each run.

| Agents | Build | Δ open FDs | Δ footprint MiB | Δ RSS MiB | Δ threads | Edit CPU ms |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Retain | +6 | +3.20 | +4.38 | +0 | 377.68 |
| 1 | Teardown | +3 | +3.48 | +4.78 | +0 | 386.47 |
| 16 | Retain | +66 | +12.27 | +13.42 | +0 | 431.17 |
| 16 | Teardown | +33 | +15.86 | +17.17 | +0 | 491.28 |
| 64 | Retain | +257 | +66.17 | +72.06 | +0 | 654.12 |
| 64 | Teardown | +126 | +69.22 | +70.42 | +0 | 887.67 |

## Timings under load

Median / nearest-rank p95 in milliseconds. The first start is the first edit of an empty daemon. A restart follows an observed stop, including runs that began with the bot enabled. Wire time ends at the first long poll or observed connection close. Receipt time includes confirmation. The sibling group keeps a second listener active. With three first starts per size the p95 is the maximum.

| Agents | Siblings | Edit | Build | Count | Wire | Receipt | CPU |
|---:|---:|---|---|---:|---:|---:|---:|
| 1 | 0 | first start | Retain | 3 | 385.32 / 387.60 | 407.11 / 413.75 | 248.59 / 252.98 |
| 1 | 0 | first start | Teardown | 3 | 380.38 / 386.07 | 404.96 / 422.62 | 242.59 / 252.97 |
| 1 | 0 | restart | Retain | 9 | 167.81 / 186.82 | 199.14 / 223.58 | 96.29 / 106.26 |
| 1 | 0 | restart | Teardown | 9 | 178.19 / 194.28 | 211.32 / 229.15 | 104.21 / 109.38 |
| 1 | 0 | stop | Retain | 12 | 36.12 / 43.00 | 39.54 / 58.54 | 15.04 / 21.88 |
| 1 | 0 | stop | Teardown | 12 | 38.36 / 49.76 | 55.02 / 68.45 | 18.54 / 23.35 |
| 1 | 1 | add beside sibling | Retain | 12 | 166.01 / 175.98 | 194.24 / 209.91 | 94.54 / 100.33 |
| 1 | 1 | add beside sibling | Teardown | 12 | 163.44 / 177.44 | 192.21 / 206.76 | 93.39 / 100.75 |
| 1 | 1 | stop | Retain | 12 | 37.72 / 46.72 | 39.73 / 57.74 | 15.39 / 20.67 |
| 1 | 1 | stop | Teardown | 12 | 36.20 / 40.40 | 43.59 / 58.69 | 15.40 / 21.63 |
| 16 | 0 | first start | Retain | 3 | 412.73 / 422.72 | 449.46 / 455.92 | 288.18 / 294.91 |
| 16 | 0 | first start | Teardown | 3 | 409.82 / 417.48 | 444.49 / 448.54 | 287.81 / 295.42 |
| 16 | 0 | restart | Retain | 9 | 177.50 / 187.45 | 215.57 / 228.51 | 107.39 / 112.73 |
| 16 | 0 | restart | Teardown | 9 | 215.07 / 218.34 | 251.74 / 257.80 | 142.34 / 146.67 |
| 16 | 0 | stop | Retain | 12 | 39.75 / 44.56 | 48.63 / 58.48 | 19.27 / 25.26 |
| 16 | 0 | stop | Teardown | 12 | 42.16 / 46.04 | 61.56 / 67.30 | 29.27 / 35.34 |
| 16 | 1 | add beside sibling | Retain | 12 | 167.93 / 179.90 | 199.11 / 208.00 | 98.70 / 107.31 |
| 16 | 1 | add beside sibling | Teardown | 12 | 168.55 / 176.22 | 199.49 / 214.50 | 96.21 / 105.51 |
| 16 | 1 | stop | Retain | 12 | 40.46 / 47.40 | 49.72 / 67.03 | 19.54 / 23.80 |
| 16 | 1 | stop | Teardown | 12 | 39.13 / 43.88 | 50.82 / 64.85 | 19.00 / 24.38 |
| 64 | 0 | first start | Retain | 3 | 544.18 / 547.03 | 566.61 / 573.26 | 465.72 / 471.31 |
| 64 | 0 | first start | Teardown | 3 | 551.74 / 554.88 | 584.56 / 590.62 | 482.48 / 492.80 |
| 64 | 0 | restart | Retain | 9 | 184.69 / 189.75 | 219.25 / 231.60 | 119.21 / 123.30 |
| 64 | 0 | restart | Teardown | 9 | 352.15 / 368.36 | 383.45 / 399.41 | 287.91 / 308.36 |
| 64 | 0 | stop | Retain | 12 | 49.34 / 58.78 | 72.32 / 83.03 | 34.29 / 44.73 |
| 64 | 0 | stop | Teardown | 12 | 52.89 / 59.37 | 90.51 / 98.89 | 59.25 / 65.19 |
| 64 | 1 | add beside sibling | Retain | 12 | 175.25 / 222.38 | 207.60 / 258.06 | 113.34 / 120.28 |
| 64 | 1 | add beside sibling | Teardown | 12 | 170.71 / 239.77 | 205.85 / 275.85 | 109.06 / 133.38 |
| 64 | 1 | stop | Retain | 12 | 46.84 / 53.60 | 66.61 / 78.56 | 31.35 / 38.84 |
| 64 | 1 | stop | Teardown | 12 | 49.05 / 116.30 | 71.25 / 138.22 | 32.97 / 39.57 |
