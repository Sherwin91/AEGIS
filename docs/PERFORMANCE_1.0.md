# AEGIS 1.0 performance

## Measured environment

The benchmark ran against a fresh development process after the frontend and backend
were started locally.

| Check | 1.0 result |
|---|---:|
| Concurrent sessions | 25 |
| Validated API turns | 500 |
| API p95 | 58.376 ms |
| Detection p95 | 0.046 ms |
| Backend idle RSS | 52.9 MiB |
| App process-tree idle RSS | 158.6 MiB |
| App process-tree sampled peak | 160.5 MiB |
| Wall time | 1.70 s |
| Live LLM calls | 0 |
| Estimated model tokens | 0 |

The API p95 and backend memory target are met in this isolated run. The 160.5 MiB
process-tree peak includes the Vite development frontend and is not a dedicated-device
4 GiB certification.

Hosted provider latency and cost remain unmeasured because no live credential was
authorized.

## Stability smoke

A clean 226.50-second run completed 1,875 turns across 25 sessions with zero failed
workers and an API p95 upper bound of 52 ms. Backend peak RSS was 54.27 MiB. This is
a stability smoke, not a four-hour sustained run.
