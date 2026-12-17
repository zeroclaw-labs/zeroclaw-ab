# profile-switch-cli

Trace-log benchmark, 2026-12-13, 9 round(s), on Darwin arm64. Figures are medians over the rounds. The machine's 1-minute load average was 6.6 at the start and 5.7 at the end.

| Arm | Binary | Version | sha256 | Description |
|---|---|---|---|---|
| `v4` (baseline) | zeroclaw | zeroclaw 0.9.0 (v0.9.0-533-gdf0243849a) | `75516abb1561` | Upstream control at df0243849a |
| `v4_live` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-534-g2554afd18f) | `35a9db8c0d60` | V4 direct switch on df0243849a |
| `v5` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-539-gdb50b7e45b) | `41d5ffb08f5d` | V5 registry at db50b7e45b |
| `v5_live` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-541-g21d75e1505) | `562d33158a95` | V5 live switch at 21d75e1505 |
| `source_base` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-258-g4b3e1d8466) | `4ed72ed2096d` | Original series merge base at 4b3e1d8466 |
| `proto` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-341-gc387998129) | `28d05fce2a65` | Cumulative through PR 12455 |
| `transport` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-381-gf2b66b962f) | `d3c2207d1011` | Cumulative through PR 12456 |
| `source` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-621-gaa57c766f8) | `3a983d34a1b3` | Original stack at aa57c766f8 |
| `v4_repeat` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-533-gdf0243849a) | `75516abb1561` | Repeat of exact V4 control |

## Start-up

Wall time of `zeroclaw providers` with this many current-format rows already in the trace log: the median of 12 runs, then the fastest single run. On a busy machine the fastest run is the steadier figure.

| Median, rows in the log | `v4` | `v4_live` | `v5` | `v5_live` | `source_base` | `proto` | `transport` | `source` | `v4_repeat` |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 18.5 ms | 17.9 ms (-0.5 ms) | 18.3 ms (-0.1 ms) | 18.4 ms (-0.0 ms) | 17.6 ms (-0.9 ms) | 17.8 ms (-0.7 ms) | 17.8 ms (-0.7 ms) | 17.7 ms (-0.7 ms) | 18.0 ms (-0.5 ms) |
| 200 | 18.4 ms | 18.5 ms (+0.2 ms) | 19.1 ms (+0.8 ms) | 19.1 ms (+0.7 ms) | 19.2 ms (+0.9 ms) | 19.1 ms (+0.7 ms) | 19.2 ms (+0.9 ms) | 19.0 ms (+0.6 ms) | 18.4 ms (+0.1 ms) |

| Fastest run, rows in the log | `v4` | `v4_live` | `v5` | `v5_live` | `source_base` | `proto` | `transport` | `source` | `v4_repeat` |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 15.9 ms | 16.1 ms (+0.2 ms) | 16.6 ms (+0.6 ms) | 16.4 ms (+0.4 ms) | 15.8 ms (-0.2 ms) | 15.9 ms (-0.0 ms) | 15.8 ms (-0.1 ms) | 15.7 ms (-0.2 ms) | 16.0 ms (+0.0 ms) |
| 200 | 16.0 ms | 16.4 ms (+0.4 ms) | 16.4 ms (+0.4 ms) | 16.7 ms (+0.7 ms) | 16.6 ms (+0.7 ms) | 16.6 ms (+0.6 ms) | 16.6 ms (+0.6 ms) | 16.8 ms (+0.8 ms) | 16.4 ms (+0.5 ms) |
