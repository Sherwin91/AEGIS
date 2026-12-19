# AEGIS 0.6 performance

## Measured evidence

Measured on the current host while hosted providers were unavailable:

| Check | Result |
|---|---|
| Backend suite | 226 passed |
| Browser workflow | Passed |
| Backend idle RSS | 51.7 MiB |
| 25-session app process-tree peak | 178.9 MiB |
| Detection p95 | 0.106 ms |
| API p95 | 527.570 ms |
| Validated API turns | 500 |
| Live hosted provider calls | 0 |
| Live provider latency/tokens/cost | Unverified |

The 527.570 ms API p95 is an actual development-stack result and exceeds the 150 ms engineering target. The 178.9 MiB process-tree peak includes Vite and is not a backend-only certification. Uvicorn idle RSS was 51.7 MiB.

The repository smoke ran for 228.42 seconds with 25 sessions, 1,861 successful requests, 0 failed workers and an API p95 upper bound of 115 ms. Backend peak RSS was 52.83 MiB. It is not a four-hour run; prior and current four-hour stability remain unverified.

No LangGraph package was installed. No large local model was downloaded. Semantic provider memory, inference latency and cost remain untested with no credentials.
