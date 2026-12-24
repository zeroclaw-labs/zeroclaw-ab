## ZeroClaw models on macos-15

[Run 51527090229](https://github.com/zeroclaw-labs/zeroclaw/actions/runs/51527090229/attempts/1) · 2026-12-24T09:54:50Z

- Baseline `f5e111e889bb8c3f3630003137b2ccab015321a8`
- Candidate `a662ba4d9e6a9a5935d492a7c2918a455b96ca7d`
- Harness `dc1d56da4b6ac54cda8a0ffe09d8c45e1a3280bc`

3 round(s) · arm64 · Python 3.12.10

Timings use the median of process medians. A dash means no observation.

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| `Busy refusal (ms)` | 3057.2755 | — |
| `First turn after release (ms)` | 13.7012 | 9.1395 |
| `Held stream save (ms)` | — | 41.7375 |
| `Live adoption (% of processes)` | 0 | 100 |
| `Loaded RSS (MiB)` | 40.734375 | 41.28125 |
| `Next first chunk (ms)` | 3.4246 | 2.8063 |
| `RPC edit (ms)` | 13.38355 | 11.3381 |
| `Support turn during hold (ms)` | 10.2125 | 5.1402 |
