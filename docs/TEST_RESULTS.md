# Verification record

The core fixture set contains 25 hand-authored scenarios. Scenario expectations cover final state and first warning. Independent classification data is unavailable. The test suite includes Hypothesis-generated Unicode free-form inputs, deterministic policy tests, FastAPI contracts, WebSocket origin and reconnect tests, and real-browser replay.

| Control | Verification |
|---|---|
| Cross-browser access | Separate cookie jars could not obtain or alter the other session or its retained report |
| Consent | A withdrawn session rejected new turns before detector invocation |
| Action authorization | USER caller injection denied; extra fields and unsupported advisory actions rejected |
| Evidence integrity | Advisory category, speaker, session and turn checked against active rule evidence |
| Confidentiality | Free-form text masked; canary absent from incident export and validation errors |
| Failure containment | Injected detector failure preserved the prior turn and peak, set PROTECTION_UNAVAILABLE, and held outgoing traffic until recovery |
| Optional provider | Checked confidence ranges, successful advice, rejected proposals, timeout and open circuit |
| Scenario catalog | Strict Pydantic validation rejects malformed approved-digest data; invalid and unapproved catalog data disable scripted replay |
| Offline operation | Tested core message delivery with outbound socket connection disabled |
| Browser | Development and evaluation dashboards exercised consent, replay, held reply, replacement, export, withdrawal and deletion |

Python and npm advisory checks for the locked dependency graphs both returned zero known findings on 2026-12-18. The stored audit summaries are in release/audit.json. Advisory databases cover known reported issues. A Starlette warning remains for its httpx TestClient bridge. The measurement and audit dates describe this checkout only.

## Release candidate verification on 2026-12-19

All 175 Pytest cases passed in the workspace, after a fresh install from the locks, and in a staged bundle under the network-isolated evaluation launcher. The clean frontend build matched the workspace distribution byte for byte. Playwright verified a live WebSocket connection and the consent-to-export flow against both development and evaluation servers. All 25 replay fixtures met their expected warning ranges. The replay generated 13 reports with zero synthetic canary disclosures and zero contaminated peer sessions.

The release file list covered all 74 source and metadata files. The SBOM matched fresh generation from the installed Python packages and npm lock. A temporary Ed25519 test key signed a staged manifest. Signature verification succeeded, then file verification identified a deliberately changed VERSION in the temporary bundle. The distributed local candidate is unsigned.

## Version 0.3.0 development branch

The original 175 backend tests still pass. With 15 focused detection, privacy and rate-limit tests added, the current suite reports 190 passing tests (including property-based cases); one existing Starlette/httpx deprecation warning remains. The frontend type-check/build passes.

The separate `evaluation/heldout.jsonl` corpus contains 500 synthetic conversations across 11 categories and three declared language groups, with zero normalized duplicates and no pair exceeding the generator's 0.9 trigram-Jaccard near-duplicate threshold. One fixed evaluation run reported 215 TP, 250 TN, 0 FP and 35 FN: precision 1.000, recall 0.860, F1 0.925, FPR 0.000 and FNR 0.140. Hinglish recall was 0.663. These are measurements against synthetic, author-generated examples, not human-labelled or independent real-world accuracy.

A separate short load run completed 500 API turns across 25 sessions: detection p95 0.041 ms, API p95 43.846 ms, backend idle RSS 46.9 MiB and sampled peak 48.5 MiB. A 12-second stability-harness smoke run covered 25 sessions and 100 turns with no failed workers. Browser E2E passed against an isolated built evaluation server; browser click-to-visible p95 was 103.96 ms across 20 sends. No model/provider calls were made. A fresh source install, all 190 tests and frontend build passed via scripts/clean-build. Four-hour stability, recovery from actual storage corruption, 4 GiB whole-machine operation and external hackathon-rule compliance remain unverified. No official signature was produced.

For version 0.4.0, see VERIFICATION_0.4.md and EVALUATION_0.4.md for regression, isolation, storage recovery and frozen-corpus results. The previously held-out corpus is now development data.
