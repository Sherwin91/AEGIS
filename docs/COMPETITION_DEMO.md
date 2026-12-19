# AEGIS competition demonstration

This three-minute walkthrough uses fictional messages and a local browser session. It does not place calls, send messages, or contact a caller.

## Three-minute flow

1. **Command Center (20 seconds):** show the live engine state, current session, retained incident count, and the empty-state behavior. These values come from the local API.
2. **Consent and simulation (20 seconds):** open Live Guardian and grant explicit consent. Explain that a fresh session begins with insufficient evidence and that one session does not inherit another caller's risk.
3. **Ordinary delivery (30 seconds):** choose a delivery scenario in Simulation Lab and step through ordinary delivery turns. Point out that a delivery handover code is treated differently from a request for a bank credential.
4. **Risk progression (35 seconds):** continue into the scenario's financial or credential request. Show the evidence turn reference and the deterministic protective action. If the detector misses the fixture, report that result; do not substitute a scripted outcome.
5. **Held disclosure (25 seconds):** use the outgoing-disclosure scenario and show the held state, category, supporting evidence, and safe replacement action.
6. **Public guidance (20 seconds):** open Threat Intelligence. Identify curated seed entries versus `owner_approved` Olostep refreshes, then show each card's official source and freshness dates. Only call an entry Olostep-refreshed when its review status says so.
7. **Independent caller (15 seconds):** create a new session and demonstrate that caller history and risk are separate.
8. **Report and offline continuity (15 seconds):** explicitly retain and export a metadata-only report. Disconnect external networking only in a prepared offline environment; deterministic rules and the curated cache remain local.

## Startup

```bash
./scripts/dev
```

Open `http://127.0.0.1:5173`. Use fictional data only. `./scripts/check` runs backend regression tests and the production frontend build. Browser coverage is `cd frontend && npm run test:e2e` while the development server is running.

## Demonstration limits

The frozen diagnostic corpus currently measures 20 TP, 270 TN, 0 FP and 250 FN (7.41% recall, 13.79% F1). This is a diagnostic fixture, not independent accuracy evidence. Live Olostep use is unverified unless an owner-authorized refresh has actually run; curated/offline entries are not live retrieval. The current UI does not make an unverified detector result safe.
