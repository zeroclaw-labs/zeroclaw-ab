# Tokio listener simulation

Stock and Repeat share one cancellation token. Optimized uses a child token per listener. These labels do not imply a winner.

12 paired rounds and 13 batches per process and case. Times show the median of process medians / nearest-rank p95 of pooled batch averages in ns/op. Individual request latency is outside this measurement.

Changes are the median of per-round percentage changes in process medians. Brackets show 95% percentile bootstrap intervals over pairs (5,000 draws, seed 13258). Negative values mean faster. Repeat runs the stock code again to estimate noise.

| n | Case | Stock | Repeat | Optimized | Repeat vs stock (A/A) | Optimized vs stock |
|---:|---|---:|---:|---:|---:|---:|
| 1 | listener_drain | 15,833.00 / 21,084.00 | 15,208.50 / 19,542.00 | 15,395.50 / 20,583.00 | -1.69% [-9.30%, +5.63%] | -3.64% [-9.29%, +8.38%] |
| 1 | listener_setup | 14,291.50 / 19,875.00 | 14,292.00 / 19,458.00 | 14,478.50 / 19,167.00 | +0.15% [-2.46%, +2.86%] | +1.30% [-2.19%, +4.56%] |
| 1 | message_roundtrip | 12,663.15 / 13,673.14 | 12,764.47 / 13,847.09 | 12,702.07 / 13,391.11 | +0.54% [-0.27%, +1.11%] | -0.26% [-1.09%, +0.87%] |
| 16 | listener_drain | 21,312.50 / 26,667.00 | 20,979.50 / 26,000.00 | 21,875.50 / 26,000.00 | -3.08% [-4.91%, +8.27%] | +3.79% [-0.78%, +12.91%] |
| 16 | listener_setup | 18,500.00 / 25,792.00 | 18,291.50 / 23,792.00 | 20,083.00 / 27,500.00 | -0.78% [-6.80%, +3.54%] | +8.33% [+5.06%, +12.26%] |
| 16 | message_roundtrip | 12,742.14 / 13,702.80 | 12,772.81 / 13,579.10 | 12,759.22 / 13,914.35 | -0.05% [-0.84%, +0.79%] | -0.34% [-1.09%, +1.24%] |
| 64 | listener_drain | 47,396.00 / 57,125.00 | 47,750.00 / 56,667.00 | 51,292.00 / 61,916.00 | -0.00% [-1.66%, +2.82%] | +8.69% [+6.59%, +11.10%] |
| 64 | listener_setup | 40,896.00 / 52,916.00 | 40,812.50 / 48,000.00 | 46,687.50 / 60,208.00 | -0.35% [-1.54%, +1.13%] | +14.74% [+11.77%, +19.43%] |
| 64 | message_roundtrip | 12,836.13 / 13,907.17 | 12,709.83 / 13,983.87 | 12,753.96 / 13,865.09 | -0.36% [-1.05%, +0.32%] | -0.55% [-1.54%, +1.14%] |
