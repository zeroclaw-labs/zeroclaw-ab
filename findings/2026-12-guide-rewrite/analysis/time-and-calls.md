## ZeroClaw tasks

Median per run (`inline` / `none` / `on_demand`):

| Model | Seconds | Model calls | Tool calls |
|---|---|---|---|
| sol | 52.5 / 53.5 / 59 | 15.5 / 17 / 16.5 | 16.5 / 19 / 16 |
| qwen | 167 / 104.5 / 165.5 | 34 / 28 / 32 | 32 / 33 / 33 |

Against `inline`, change in the total (95% interval); mean change per task in brackets:

| Model | Arm | Pairs | Seconds | Model calls | Tool calls |
|---|---|---|---|---|---|
| sol | none | 12 | -5% (-23% to +20%) [-3.0] | +25% (+4% to +61%) [+3.7] | +32% (+7% to +70%) [+5.1] |
| sol | on_demand | 12 | +28% (+3% to +59%) [+16.1] | +11% (-7% to +36%) [+1.7] | +8% (-15% to +38%) [+1.3] |
| qwen | none | 12 | +9% (-44% to +80%) [+18.5] | -8% (-22% to +8%) [-2.5] | -1% (-8% to +6%) [-0.3] |
| qwen | on_demand | 12 | -3% (-29% to +30%) [-5.6] | +0% (-14% to +16%) [+0.1] | -1% (-8% to +6%) [-0.2] |

## Coding tasks

Median per run (`inline` / `none` / `on_demand`):

| Model | Seconds | Model calls | Tool calls |
|---|---|---|---|
| sol | 34 / 30 / 28 | 10 / 10 / 9 | 10 / 13 / 10 |
| qwen | 110 / 139 / 179 | 27 / 25 / 28 | 31 / 31 / 31 |

Against `inline`, change in the total (95% interval); mean change per task in brackets:

| Model | Arm | Pairs | Seconds | Model calls | Tool calls |
|---|---|---|---|---|---|
| sol | none | 15 | +1% (-32% to +49%) [+0.7] | +3% (-23% to +29%) [+0.4] | -1% (-26% to +28%) [-0.2] |
| sol | on_demand | 15 | -10% (-22% to +8%) [-5.1] | -15% (-27% to +1%) [-1.9] | -17% (-29% to +0%) [-2.4] |
| qwen | none | 15 | -8% (-33% to +37%) [-12.3] | -1% (-19% to +23%) [-0.2] | -3% (-19% to +15%) [-0.9] |
| qwen | on_demand | 15 | +48% (-8% to +133%) [+74.1] | +14% (-10% to +45%) [+3.6] | +3% (-14% to +23%) [+0.8] |

## All tasks

Median per run (`inline` / `none` / `on_demand`):

| Model | Seconds | Model calls | Tool calls |
|---|---|---|---|
| sol | 41 / 47 / 55 | 13 / 15 / 14 | 15 / 15 / 13 |
| qwen | 141 / 138 / 179 | 29 / 27 / 32 | 32 / 32 / 32 |

Against `inline`, change in the total (95% interval); mean change per task in brackets:

| Model | Arm | Pairs | Seconds | Model calls | Tool calls |
|---|---|---|---|---|---|
| sol | none | 27 | -2% (-22% to +25%) [-1.0] | +14% (-4% to +34%) [+1.9] | +14% (-6% to +38%) [+2.1] |
| sol | on_demand | 27 | +8% (-8% to +27%) [+4.3] | -2% (-15% to +12%) [-0.3] | -5% (-19% to +13%) [-0.7] |
| qwen | none | 27 | +1% (-30% to +42%) [+1.4] | -4% (-16% to +9%) [-1.2] | -2% (-11% to +7%) [-0.7] |
| qwen | on_demand | 27 | +22% (-9% to +64%) [+38.7] | +7% (-7% to +24%) [+2.0] | +1% (-8% to +11%) [+0.4] |

