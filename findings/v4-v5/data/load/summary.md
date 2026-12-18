# profile-switch-load

Trace-log benchmark, 2026-12-13, 4 round(s), on Darwin arm64. Figures are medians over the rounds. The machine's 1-minute load average was 5.7 at the start and 5.3 at the end.

| Arm | Binary | Version | sha256 | Description |
|---|---|---|---|---|
| `v4` (baseline) | zeroclaw | zeroclaw 0.9.0 (v0.9.0-533-gdf0243849a) | `75516abb1561` | Upstream control at df0243849a |
| `v4_live` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-534-g2554afd18f) | `35a9db8c0d60` | V4 direct switch on df0243849a |
| `v5` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-539-gdb50b7e45b) | `41d5ffb08f5d` | V5 registry at db50b7e45b |
| `v5_live` | zeroclaw | zeroclaw 0.9.0 (v0.9.0-541-g21d75e1505) | `562d33158a95` | V5 live switch at 21d75e1505 |

## Load, `log_persistence_max_entries = 200`

One daemon at `--log-level trace`, 300 `GET /health` requests sent back to back.

| | `v4` | `v4_live` | `v5` | `v5_live` |
|---|---|---|---|---|
| Seconds to send the requests | 0.2 s | 0.2 s | 0.2 s | 0.2 s |
| Rows that reached the file | 1,237 | 1,237 | 1,237 | 1,237 |
| Events dropped (`writer queue full`) | 0 | 0 | 0 | 0 |
| Times the file was replaced (seen) | 14 | 14 | 14 | 14 |
| Most rows in the file | 251 | 251 | 251 | 251 |
| Fewest rows once full | 202 | 204 | 204 | 203 |
| Temp files left after stopping | 0 | 0 | 0 | 0 |
| Daemon disk writes | 14 MB | 14 MB | 14 MB | 14 MB |
| Daemon disk writes per row | 11.1 KB | 11.1 KB | 11.1 KB | 11.1 KB |

Across every run at this cap: snapshots with a row missing from between two surviving rows 0, snapshots out of order 0, invalid lines 0, failed writes 0, failed requests 0.
