# AEGIS 0.3.0

CYBER-02 local defensive conversation simulator. The browser and single-worker API run on loopback. Use fictional messages only. No credentials, GPU, external model, audio service or messaging account are needed.

## Start

From the checkout, with Python 3.12 and Node 22+:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
(cd frontend && npm ci)
./scripts/dev
```

Open http://127.0.0.1:5173. For separate terminals run `./scripts/backend` and `./scripts/frontend`. The combined launcher stops both processes on exit. Set AEGIS_ENV to an alternative dotenv file to change the local SQLite path. VS Code includes a development task, test task and Python debugger configuration.

## Try the simulation

Grant monitoring consent, select **Outgoing disclosure**, and press **Step** twice. The caller's credential request raises risk and the outgoing synthetic password is held before simulated delivery. Choose the safe replacement or type another message. Generate an incident to see its turn references and protective actions, then export JSON or print. Tick retention before generation to keep the metadata locally. Leave it unchecked for a transient report.

Start a new session for an independent scenario replay. The selector changes the script for subsequent turns of the current conversation. All callers share a fictional order ID to demonstrate isolation. Pause stops intake, resume enables it, and withdrawal permanently disables intake for that session. Reset deletes the current session and retained reports, then creates a fresh caller. Delete removes the session and its retained incidents. After a process restart, retained reports remain accessible with the owning browser cookie and session ID through GET /api/sessions/{id}/reports and removable by the same browser with DELETE /api/sessions/{id}.

Only curated simulation lines are displayed verbatim. Free-form text is evaluated transiently and replaced by a fixed mask before it enters conversation history. Incident JSON contains server-generated metadata and rule explanations. There is no route to send a paused value. Unknown outgoing text at high risk receives conservative review. SQLite is local and unencrypted.

## Verification

```bash
./scripts/test -q
.venv/bin/python -m benchmarks.evaluate
.venv/bin/python -m benchmarks.evaluate_heldout
(cd frontend && npm run build)
```

The original 25 replay fixtures remain regression inputs. A separately stored 500-conversation synthetic corpus lives in evaluation/heldout.jsonl; it is not human-annotated and does not establish independent real-world accuracy. Its fixed-run metrics are in benchmarks/results-0.3.0.json. For load checks, run the API and use `.venv/bin/python -m benchmarks.performance API_PID API_PID PORT`. The four-hour harness is `.venv/bin/python -m benchmarks.stability` (25 sessions, at least three seconds between turns). The sustained test has not been run for four hours.

## Layout

- backend/app contains FastAPI routes, the session controller, detection rules, demonstration policy configuration and future advisory interfaces.
- backend/tests covers scenario replay, contextual rules, state boundaries, consent, duplicate turns, isolation, validation, retention and WebSocket reconnect.
- frontend/src contains the React dashboard. Vite proxies API and WebSocket requests to the loopback backend.
- scenarios/library.json defines synthetic conversations and expected outcomes.
- benchmarks contains fixture, held-out and performance evaluators; evaluation/ contains the separate synthetic corpus.
- scripts and .vscode contain local execution entry points.
- docs contains reference analysis, architecture, implementation plan and attribution. references/scam-call-shield is an independent research checkout.

## Operating limits

Each process supports 32 concurrent sessions and retains 80 recent turns per session. Message intake is limited to 60 turns per session per rolling minute. Critical signals and summary decisions survive turn eviction. Use one worker. Restarting loses in-memory sessions. Rules support selected English, Devanagari Hindi and Hinglish patterns. The held-out synthetic set measured 86% recall overall and 66.3% on Hinglish, so missed scams remain a material limitation. Ambiguity, indirect requests, unseen phrasing and mixed clauses need independent evaluation. Rule confidence is a heuristic strength label, not a calibrated probability. Rule verification establishes a pattern match, not the caller's real identity. Weights live alongside rules in detection.py and can be overridden by category in config.json. State thresholds and cooldowns are also configurable there.

The future provider contracts in interfaces.py are advisory. Runtime uses deterministic rules only. Before attaching Reality Scam Intercept or Watchdog, test each adapter against redacted inputs and policy isolation, then calibrate against independently labelled conversations.

The implementation was exercised on Linux Mint 22.3 with an i3-1115G4 and 3.6 GiB usable memory. One post-replay process snapshot showed about 47 MiB resident for Uvicorn and 128 MiB for Vite. This excludes the browser, build tools and other processes. Local dependencies occupied 53 MiB for Python and 164 MiB for Node.

## Hardened evaluation build (0.3.0)

Build the frontend once with (cd frontend && npm ci && npm run build), then run ./scripts/evaluation and open http://127.0.0.1:8001. This profile serves the built UI and API in one process and uses its own browser key and report database. ./scripts/dev remains the hot-reload development entry point. For user-only intake set AEGIS_ROLE=USER before starting an instance. Interactive API documentation is disabled. Owner diagnostics are available with .venv/bin/python -m scripts.owner diagnostics.

Run ./scripts/check, then run npm run test:e2e in frontend with the development server running. Set AEGIS_TEST_URL=http://127.0.0.1:8001 to check the evaluation server. Use a trusted host copy of scripts/evaluate-isolated /path/to/separate/bundle for headless evaluation of modified code. It runs with an empty environment, private network and temporary home. For interactive review of modified code, use a dedicated offline VM with no shared home or development credentials. Launch profiles alone are not OS isolation.

[Security policy](SECURITY.md), [threat model](THREAT_MODEL.md), [security architecture](docs/SECURITY_ARCHITECTURE.md), [reliability](docs/RELIABILITY.md), [privacy](docs/PRIVACY.md), [recovery](docs/RECOVERY.md), [release procedures](docs/DEPENDENCIES.md), [test results](docs/TEST_RESULTS.md) and [performance measurements](docs/PERFORMANCE.md).
