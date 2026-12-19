# Performance snapshot

Measured on Linux Mint, Intel i3-1115G4, 3.6 GiB usable RAM. Eight independent HTTP clients each processed 20 sequential turns with real loopback requests and checked the committed turn number. Detection timing used 950 individual rule evaluations. Browser latency used 20 sends in headless Chrome, timed from Playwright click initiation to a visible committed turn.

| Metric | Evaluation build |
|---|---:|
| Detection p95 | 0.033 ms |
| Message API p95 under eight concurrent sessions | 14.229 ms |
| Browser click to visible update p95 | 115.92 ms |
| Backend and whole application idle RSS | 46.3 MiB |
| Sampled peak application RSS | 47.8 MiB |
| Application CPU during workload, relative to one core | 45.6% |
| Elapsed concurrent workload | 0.57 s |
| Model calls / estimated tokens | 0 / 0 |

The evaluation build met all three requested targets in this run. Development with Vite sampled 492.7 MiB idle and 511.4 MiB peak, above the application memory target. Use scripts/evaluation for the constrained demonstration machine. The browser, benchmark driver, dependency installation and compilation are excluded from application RSS. Samples every approximately 20 ms can miss short peaks. CPU comes from Linux process clock ticks. These short fixture runs do not establish sustained-load performance.

For evaluation, start scripts/evaluation, then run .venv/bin/python -m benchmarks.performance BACKEND_PID BACKEND_PID 8001. For development, pass the scripts/dev PID and its Uvicorn PID. Run AEGIS_TEST_URL=http://127.0.0.1:8001 node frontend/tests/latency.cjs for the browser measurement. Machine-readable snapshots are in benchmarks/.

## Version 0.3.0 development-branch run

Measured in this checkout on the configured Linux host, against the isolated loopback API at port 8002. Twenty-five simulated sessions each completed 20 validated API turns. This is a short fixture workload, not a four-hour stability result.

| Metric | Measured |
|---|---:|
| Concurrent sessions / validated turns | 25 / 500 |
| Detection p95 | 0.041 ms |
| API p95 | 43.846 ms |
| Browser click-to-visible p95 (20 sends) | 103.96 ms |
| Backend idle RSS | 46.9 MiB |
| Sampled peak application RSS | 48.5 MiB |
| Wall time | 1.22 s |
| CPU, relative to one core | 55.6% |
| Provider calls | 0 |

This run meets the stated memory, detection, API and concurrency targets. Process RSS was sampled at approximately 20 ms intervals; browser memory and frontend development server memory are excluded. Browser latency includes UI rendering and is not an API target. The four-hour sustained test and measurements under a 4 GiB machine-wide memory cap have not been independently verified.

The 0.4.0 comparison and workload conditions are recorded in VERIFICATION_0.4.md and benchmarks/performance-0.4.json.
