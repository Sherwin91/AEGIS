# SNOOP DOGS implementation status

This inventory records implemented behavior, not the complete long-term product request. AEGIS remains the internal project and API name; SNOOP DOGS is the user-facing product identity.

## Existing application

| Feature | Status | Evidence / limit |
|---|---|---|
| Defensive conversation controller and deterministic policy | Fully functional | `backend/app/session.py`, `policy.py`; fictional sessions only |
| English/Hindi/Hinglish deterministic indicators | Partial | Existing rules, contextual tests and diagnostic corpus; recall remains weak |
| Consent, owner-bound sessions, redacted incidents | Fully functional | Existing boundary and session tests; local SQLite metadata is not encrypted |
| Text, SMS, email, URL, QR, image, document, transcript adapters | Partial | `/api/analyze`; no OCR or speech recognition, URLs are passive |
| Hosted semantic adapter | Partial / shadow | Explicit session consent, structured validation, no action authority |
| Olostep public advisory refresh | Partial | Fixed-source scrape, owner CLI, local cache, approval; live provider unverified |
| Stargazing demo | Functional standalone demo | `backend/app/stargazing.py`, `scripts/stargazing.py`; separate from scam-protection flow |
| RSI adaptation | Partial / shadow | Text tactics and human deferral; no mobile audio or Gemini takeover |
| Existing Command Center pages | Partially implemented | Live API-backed dashboard with selected browser coverage |

## New SNOOP DOGS work in this sprint

| Feature | Status | Evidence / limit |
|---|---|---|
| Product identity and geometric hound mark | Implemented | Sidebar, page metadata, home screen and revised amber palette |
| Interactive Snoop companion | Implemented, state-derived | State follows actual API health, investigation stages, and investigation outcome; no fake thinking timers |
| Local investigation orchestrator | Implemented | `backend/app/investigations.py`, `POST /api/investigations` |
| Real investigation progress events | Implemented | Principal-bound WebSocket and ordered event endpoint |
| Privacy scan and redacted event trail | Implemented | Category-only detector; matched values do not enter events/results |
| Owner-scoped case retention/deletion | Implemented | Opt-in SQLite metadata retention, `GET /api/cases`, `DELETE /api/cases/{id}` |
| Public claim verification | Missing | No Olostep search/answer calls from investigation; no claims or sources are fabricated |
| Search cache, multi-source independence, contradiction assessment | Missing | Requires a reviewed public-query integration and live provider verification |
| OCR and speech recognition | Missing | Current upload and transcript adapters do not perform these tasks |
| Full evidence graph, replay seek/speed, What If | Missing | Existing event timeline is not a full graph/replay feature |
| Rich in-app Olostep review and diff queue | Partial | Existing review is CLI-based; Intelligence UI shows approved/cache provenance |
| Light/system theme and command palette | Missing | Current design is dark theme only |

## Imported references

### Scam Call Shield

The local reference checkout declares ISC in `package.json`. Its intended purpose is to answer or listen to real suspicious calls through Gnani speech-to-text/text-to-speech, with optional LLMs and staged voice demos. Its real-call/audio upload behavior, third-party credentials, and agent engagement flow do not fit AEGIS's fictional-only simulation boundary. No code, prompts, fonts, or media are imported at runtime. Its detector is reviewed as inspiration only; any later rule adaptation must be independently implemented and tested against benign cases.

### Reality Scam Intercept

The submodule is pinned at the commit documented in `docs/ATTRIBUTION.md`. Its README describes an iOS/Android WebRTC proof of concept, Gemma 4 E4B on-device inference, and optional Gemini Live takeover. The repository README advertises MIT, but the checkout has no repository-root license file; bundled model/runtime licensing is not established. The app's platform/audio/runtime requirements do not fit this small local web simulator. AEGIS uses only independently implemented text-stage labels, tactic summaries, and human deferral patterns; no RSI runtime code or model weights are imported.

## Competition quality gate

The frozen 540-row diagnostic remains **20 TP, 270 TN, 0 FP, 250 FN**, with **7.41% recall** and **13.79% F1**. This is synthetic diagnostic data, not an independent estimate. The detector is not production-ready and does not meet requested competition targets. No current target-hardware memory/latency or sustained stability measurement was made in this sprint.
