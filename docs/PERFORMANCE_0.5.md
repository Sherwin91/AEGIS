# AEGIS 0.5.0 performance and resource results

## Environment and measured scope

The candidate benchmark ran offline on an Intel Core i3-1115G4 (4 logical CPUs). The host reports 3.6 GiB total memory; about 493 MiB was available and 3.7 GiB of swap was in use during the environment snapshot. This is a shared-host measurement, not a clean 4 GiB device qualification. The comparison fits four sparse linear models and then measures single-prefix inference. No model is integrated into the application.

## Candidate inference

| Candidate | p95 on 110 synthetic validation conversations | p95 on 103 ICFD annotation prefixes | Serialized model |
|---|---:|---:|---:|
| Word Logistic | 3.84 ms | 3.11 ms | 75.2 KiB |
| Character Logistic | 3.79 ms | 7.84 ms | 398.7 KiB |
| Combined Logistic | 8.36 ms | 10.54 ms | 472.3 KiB |
| Combined Linear SVM | 7.02 ms | 14.03 ms | 472.2 KiB |

Deterministic rule processing on the ICFD transcript turns measured 0.35 ms p95. Hybrid inference time does not include that separate rule-processing cost. All measured model inference p95 values are below the 100 ms local target. They are small-sample, warm-process single-input timings; they are not end-to-end API timings.

The peak resident memory for a process that fits all four candidates, calibrates them, scores the pilot and serializes candidate models was **134.9 MiB**. This fits the 250 MiB experiment-process target on this run. It is not a per-model incremental memory measurement, and it is not the application backend's peak. Serialized size is not a substitute for runtime RSS.

## Application and sustained-load status

The current 0.5 API exercise created 25 concurrent sessions and validated 500 API turns. It measured API p95 **80.130 ms**, deterministic detection p95 **0.033 ms** across 950 samples, backend idle RSS 46.8 MiB and sampled app-process-tree peak 104.5 MiB. No model calls were made. The API p95 is under the 150 ms engineering target; the sampled process-tree peak is under the 250 MiB target. It is a brief load test, not a sustained or whole-device measurement.

The user-provided 0.4 baseline was backend peak memory 48.8 MiB, API p95 36.859 ms and detection p95 0.028 ms. The current backend idle RSS is comparable; the 80.130 ms API p95 is higher than that historical 36.859 ms baseline. No model is loaded in the app, and the optional dependency lock is not part of `backend/requirements.txt`; runtime startup and core detection therefore do not acquire model memory or import latency. A first overlapping API/browser exercise reached 772.845 ms API p95 and 224.6 MiB sampled process tree while exceeding the global 600-request/minute limiter. That result is excluded from the isolated steady-state 80.130 ms run but demonstrates that concurrent browser work and the request limit can materially affect latency.

The old `.artifacts/stability-0.4` evidence does **not** show a completed four-hour run: `final.json` and `soak.json` are empty and its RSS log spans 225 seconds. No four-hour 0.5 run was completed in this work. Four-hour stability and whole-device 4 GiB operation remain **unverified** pending a full-duration run on a dedicated machine.

No semantic encoder was downloaded. With the available source pilot lacking Hindi/Hinglish coverage, there is no defensible accuracy comparison to justify an encoder's additional memory and dependency cost on a 4 GiB CPU-only profile. The benchmark remains optional, sparse and offline.
