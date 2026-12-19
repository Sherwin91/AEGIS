# SNOOP DOGS · AEGIS 1.1.0 development candidate

**Sniff out deception before it becomes damage.** SNOOP DOGS is the product identity for the AEGIS local-first defensive conversation simulator. The browser and single-worker API run on loopback. Use fictional messages only. No credentials, GPU, external model, audio service or messaging account are needed for the local investigation workflow.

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

## SNOOP DOGS investigation desk

On Snoop Home, paste a message or email into **Start an investigation**. The local deterministic detector, privacy category scan, and evidence correlator run as actual bounded stages and stream redacted progress events. Results are heuristic and may miss scams. Choose **Retain redacted findings in Case Memory** only when you want the metadata result saved; raw submitted text is not included in the retained record. The current investigation desk does not send content to Olostep or another web service. See [the API contract](docs/API.md) and [implementation status](docs/IMPLEMENTATION_STATUS.md).

## Verification

```bash
./scripts/test -q
.venv/bin/python -m benchmarks.evaluate
.venv/bin/python -m benchmarks.evaluate_heldout
# Optional model comparison only:
.venv/bin/pip install -r backend/requirements-ml.txt
.venv/bin/python -m benchmarks.compare_models_05 --icfd-root /path/to/ICFD-31k
(cd frontend && npm run build)
```

The 25 replay fixtures and the former 500-conversation evaluation set are development inputs. The frozen 540-conversation corpus is now diagnostic; its 7.4% recall is not an independent release estimate. The optional model benchmark uses the existing development set plus a source-pinned, small ICFD diagnostic pilot; no statistical model is used at application startup. See [root-cause analysis](docs/ROOT_CAUSE_0.5.md), [dataset provenance](docs/DATASET_PROVENANCE.md), [model comparison](docs/MODEL_COMPARISON.md), [evaluation](docs/EVALUATION_0.5.md) and [performance](docs/PERFORMANCE_0.5.md). Set AEGIS_CLASSIFIER=enabled for the existing optional offline advisory estimate; it does not influence policy or evidence.

## Layout

- backend/app contains FastAPI routes, the session controller, detection rules, demonstration policy configuration and future advisory interfaces.
- backend/tests covers scenario replay, contextual rules, state boundaries, consent, duplicate turns, isolation, validation, retention and WebSocket reconnect.
- frontend/src contains the React dashboard. Vite proxies API and WebSocket requests to the loopback backend.
- scenarios/library.json defines synthetic conversations and expected outcomes.
- benchmarks contains fixture, held-out and performance evaluators; evaluation/ contains the separate synthetic corpus.
- scripts and .vscode contain local execution entry points.
- docs contains reference analysis, architecture, implementation plan and attribution. references/scam-call-shield is an independent research checkout.

## Operating limits

Each process supports 32 concurrent sessions and retains 80 recent turns per session. Message intake is limited to 60 turns per session per rolling minute. Critical signals and summary decisions survive turn eviction. Use one worker. Restarting loses in-memory sessions. Rules support selected English, Devanagari Hindi and Hinglish patterns. The former 500-example synthetic development corpus measured 86% recall overall and 66.3% on Hinglish; the subsequently inspected 540-example diagnostic corpus measured only 7.4% recall. Both are author-generated synthetic data, and recall on independent Hindi/Hinglish conversations is unverified. Ambiguity, indirect requests, unseen phrasing and mixed clauses remain material limitations. Rule confidence is a heuristic strength label, not a calibrated probability. Rule verification establishes a pattern match, not the caller's real identity. Weights live alongside rules in detection.py and can be overridden by category in config.json. State thresholds and cooldowns are also configurable there.

The future provider contracts in interfaces.py are advisory. Runtime uses deterministic rules only. Before attaching Reality Scam Intercept or Watchdog, test each adapter against redacted inputs and policy isolation, then calibrate against independently labelled conversations.

The 0.4 implementation baseline was exercised on Linux Mint 22.3 with an i3-1115G4 and 3.6 GiB usable memory. The 0.5 candidate benchmark is offline and optional; it does not change application dependencies or startup. See [0.5 performance results](docs/PERFORMANCE_0.5.md) for measured benchmark process memory and the limits of those measurements.

## 0.6 semantic and public advisory status

The 0.6 development build adds strict Pydantic semantic-analysis interfaces, separate session semantic consent and shadow-only provider results. Deterministic rules remain authoritative. Strict evaluation mode constructs no hosted provider. No hosted credential is bundled, no live model was executed and no mock-provider accuracy is represented as real-model accuracy.

The public advisory Intelligence Center reads curated seed or owner-approved guidance. Paid Olostep refresh is available only through `python3 aegis_olostep.py refresh --authorize-spend --max-credits N` in an owner shell with explicit environment gates. `python3 aegis_olostep.py test` verifies the offline seed without network access. LangGraph is not installed; no large local model is required.

## 1.0 unified Command Center

The 1.0 development branch provides a nine-page React Command Center and a shared
`/api/analyze` adapter contract for conversation, SMS, email, URL, voice transcript,
QR, image and document inputs. The deterministic engine remains authoritative. URLs
are parsed passively, QR content is never opened, uploads are limited to 1 MiB, and
document/image OCR is not silently performed.

Hosted semantic providers, Olostep refresh and live RSI takeover require explicit
configuration and authorization. The project has not reached an independent-accuracy
or production-ready gate; the frozen diagnostic and mobile/live-provider limitations
remain documented.

## Hardened evaluation build (0.4.0)

Build the frontend once with (cd frontend && npm ci && npm run build), then run ./scripts/evaluation and open http://127.0.0.1:8001. This profile serves the built UI and API in one process and uses its own browser key and report database. ./scripts/dev remains the hot-reload development entry point. For user-only intake set AEGIS_ROLE=USER before starting an instance. Interactive API documentation is disabled. Owner diagnostics are available with .venv/bin/python -m scripts.owner diagnostics.

Run ./scripts/check, then run npm run test:e2e in frontend with the development server running. Set AEGIS_TEST_URL=http://127.0.0.1:8001 to check the evaluation server. Use a trusted host copy of scripts/evaluate-isolated /path/to/separate/bundle for headless evaluation of modified code. It runs with an empty environment, private network and temporary home. For interactive review of modified code, use a dedicated offline VM with no shared home or development credentials. Launch profiles alone are not OS isolation.

[Security policy](SECURITY.md), [threat model](THREAT_MODEL.md), [security architecture](docs/SECURITY_ARCHITECTURE.md), [reliability](docs/RELIABILITY.md), [privacy](docs/PRIVACY.md), [recovery](docs/RECOVERY.md), [release procedures](docs/DEPENDENCIES.md), [test results](docs/TEST_RESULTS.md) and [performance measurements](docs/PERFORMANCE.md).
