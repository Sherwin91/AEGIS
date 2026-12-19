# AEGIS 0.4.0 verification

The local recovery baseline is commit bc79f09 on development/0.3.0. The existing .artifacts/aegis-0.2.0 manifest verified before development. The separate 0.3.0 bundle was staged after building 0.3.0 and verified against its own manifest. No remote branch was published.

All 190 baseline tests passed before changes and after multilingual detection changes. The full 0.4 suite adds 15 cases for context binding, consent boundaries, bounded nonverbatim summaries, multilingual demands, genuine delivery and advisory isolation. The temporary-storage test first points SQLite at an unavailable directory and observes a 503 without losing the committed conversation. After restoring the synthetic directory, report retention and ownership-scoped retrieval succeed.

The 25-session local workload committed all 500 turns. Detector p95 was 0.028 ms and API p95 was 36.859 ms (0.3: 0.041 ms and 43.846 ms). Backend idle RSS was 47.0 MiB and sampled peak was 48.8 MiB (0.3: 46.9/48.5). CPU during the short run was 60.3% of one core. Provider calls and estimated tokens were both zero. Playwright measured a 94.06 ms p95 click-to-visible latency over 20 turns and verified the complete consent, held-reply, export and withdrawal flow. Browser timing was collected separately after the API workload's global request-limit window cleared.

The four-hour harness runs with its own loopback network namespace, temporary state directory, read-only staged bundle and no development credentials. Each turn validates session ID, expected risk and turn sequence. One caller's credential request should leave the other 24 at zero risk. The harness records request errors, millisecond-bucket latency p95 and sampled RSS/swap. RSS differences include paging effects; a steady or falling RSS alone cannot establish absence of a leak. Launch using scripts/stability-isolated /absolute/path/to/staged/bundle. benchmarks/stability-smoke-0.4.json records the short run.

Watchdog may be evaluated as an advisory adapter with minimized evidence. Production integration or reliance on the detector for unsupervised decisions is premature given the failure distribution in EVALUATION_0.4.md.
