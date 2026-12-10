# Time, model calls and tool calls

Made by [`metrics.py`](../metrics.py) from [`results/`](../results/). Seconds are wall-clock time per run. Model calls are counted from ZeroClaw's cost ledger, tool calls from the start events in its runtime trace. Intervals are percentile bootstrap 95% intervals over (round, task) pairs both arms measured, as in zcab's reports.

## ZeroClaw tasks

Median per run (`inline` / `none` / `on_demand`):

| Model | Seconds | Model calls | Tool calls |
|---|---|---|---|
| gpt-6.2-sol | 57.5 / 61 / 67 | 17 / 15 / 18 | 26 / 22 / 29 |
| Qwen3.8-27B | 117 / 133 / 144 | 27 / 28.5 / 33 | 29 / 29 / 27 |
| claude-opus-5-5 | 33.5 / 18 / 38 | 18 / 10 / 20 | 21.5 / 11.5 / 26 |

Against `inline`, change in the total (95% interval); mean change per task in brackets:

| Model | Arm | Pairs | Seconds | Model calls | Tool calls |
|---|---|---|---|---|---|
| gpt-6.2-sol | none | 12 | -22% (-44% to +9%) [-15.1] | -5% (-26% to +18%) [-0.8] | -20% (-38% to +1%) [-4.9] |
| gpt-6.2-sol | on_demand | 12 | +21% (-6% to +47%) [+14.5] | +18% (-0% to +41%) [+3.1] | +12% (-4% to +35%) [+3.0] |
| Qwen3.8-27B | none | 12 | -9% (-25% to +9%) [-13.2] | -8% (-25% to +11%) [-2.2] | -2% (-9% to +4%) [-0.6] |
| Qwen3.8-27B | on_demand | 12 | -2% (-25% to +34%) [-2.2] | +15% (-5% to +36%) [+4.4] | -3% (-14% to +7%) [-0.8] |
| claude-opus-5-5 | none | 12 | -48% (-55% to -41%) [-18.1] | -38% (-44% to -32%) [-6.8] | -46% (-51% to -40%) [-9.5] |
| claude-opus-5-5 | on_demand | 12 | +7% (-7% to +24%) [+2.6] | +15% (+2% to +29%) [+2.7] | +18% (+4% to +36%) [+3.8] |

## Coding tasks

Median per run (`inline` / `none` / `on_demand`):

| Model | Seconds | Model calls | Tool calls |
|---|---|---|---|
| gpt-6.2-sol | 35 / 50 / 36 | 9 / 12 / 9 | 9 / 13 / 11 |
| Qwen3.8-27B | 118 / 64 / 114 | 25 / 24 / 28 | 29 / 27 / 28 |
| claude-opus-5-5 | 17 / 17 / 16 | 8 / 8 / 8 | 9 / 8 / 8 |

Against `inline`, change in the total (95% interval); mean change per task in brackets:

| Model | Arm | Pairs | Seconds | Model calls | Tool calls |
|---|---|---|---|---|---|
| gpt-6.2-sol | none | 15 | +18% (-9% to +54%) [+8.7] | +11% (-10% to +36%) [+1.5] | +15% (-5% to +40%) [+2.1] |
| gpt-6.2-sol | on_demand | 15 | -9% (-33% to +18%) [-4.1] | -12% (-37% to +16%) [-1.7] | +2% (-23% to +26%) [+0.3] |
| Qwen3.8-27B | none | 15 | -46% (-60% to -29%) [-90.1] | -15% (-31% to +3%) [-4.1] | -5% (-16% to +6%) [-1.4] |
| Qwen3.8-27B | on_demand | 15 | -3% (-36% to +41%) [-6.5] | -0% (-17% to +19%) [-0.1] | -2% (-18% to +15%) [-0.5] |
| claude-opus-5-5 | none | 15 | +1% (-8% to +12%) [+0.2] | +2% (-10% to +15%) [+0.1] | +3% (-10% to +19%) [+0.3] |
| claude-opus-5-5 | on_demand | 15 | -2% (-12% to +10%) [-0.3] | -6% (-17% to +7%) [-0.5] | +0% (-11% to +14%) [+0.0] |

## All tasks

Median per run (`inline` / `none` / `on_demand`):

| Model | Seconds | Model calls | Tool calls |
|---|---|---|---|
| gpt-6.2-sol | 49 / 58 / 56 | 16 / 14 / 15 | 20 / 19 / 22 |
| Qwen3.8-27B | 118 / 91 / 129 | 26 / 24 / 32 | 29 / 28 / 27 |
| claude-opus-5-5 | 23 / 17 / 23 | 12 / 9 / 11 | 14 / 10 / 17 |

Against `inline`, change in the total (95% interval); mean change per task in brackets:

| Model | Arm | Pairs | Seconds | Model calls | Tool calls |
|---|---|---|---|---|---|
| gpt-6.2-sol | none | 27 | -3% (-24% to +21%) [-1.9] | +3% (-12% to +20%) [+0.5] | -6% (-21% to +12%) [-1.0] |
| gpt-6.2-sol | on_demand | 27 | +7% (-13% to +28%) [+4.1] | +3% (-15% to +22%) [+0.4] | +8% (-7% to +24%) [+1.5] |
| Qwen3.8-27B | none | 27 | -32% (-46% to -17%) [-56.0] | -12% (-24% to +1%) [-3.3] | -4% (-11% to +3%) [-1.0] |
| Qwen3.8-27B | on_demand | 27 | -3% (-25% to +26%) [-4.6] | +7% (-6% to +21%) [+1.9] | -2% (-12% to +8%) [-0.6] |
| claude-opus-5-5 | none | 27 | -30% (-40% to -18%) [-7.9] | -24% (-32% to -14%) [-2.9] | -28% (-38% to -15%) [-4.0] |
| claude-opus-5-5 | on_demand | 27 | +4% (-6% to +15%) [+1.0] | +8% (-3% to +18%) [+0.9] | +11% (+1% to +23%) [+1.7] |

