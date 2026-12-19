# Known limitations and verification status

## Detection

The immutable 540-row diagnostic corpus remains at 20 TP, 270 TN, 0 FP and 250 FN: 100% observed precision, 7.41% recall, 13.79% F1. The missed positive cases include all 90 English positives and 80 positives each in Hindi and Hinglish. These results make the detector unsuitable for production protection. The corpus is diagnostic, not an independent test set; no human-reviewed, source-disjoint multilingual validation set was available.

## Provider and intelligence

Olostep request construction, bounded response parsing, source allowlisting, mocked tests and local review workflow are implemented. No live request or account balance was verified in this run. The web UI displays approved/curated advisories but does not provide the full owner review and change-diff workflow described in the competition specification; owner refresh and approval are currently CLI operations.

Semantic analysis remains optional and shadow-only. No live provider or accuracy gain was verified. Hosted inference is unavailable in strict evaluation mode.

## Product and platform

- Browser E2E coverage checks selected navigation and flows, not every route or all failure states.
- This pass visually inspected the Command Center at 1366x768, 1440x900 and 390x844 and checked for horizontal overflow. Other routes, light theme, keyboard-only navigation and mobile interactions were not exhaustively inspected.
- Current UI is dark-only; requested light/system theme, command palette, and collapsible desktop navigation are not implemented.
- Voice input is a consented transcript; there is no automatic speech recognition. Image/document support is bounded passive input, not OCR.
- Full four-hour stability, target-machine RSS/latency, production installation, and end-to-end release signing were not performed.
- The standalone Stargazing demonstration is separate from AEGIS's primary navigation and does not consume AEGIS conversations.

## Verification from this pass

`./scripts/check`: 248 backend tests passed and the TypeScript/Vite production build passed. `frontend/tests/simulation.cjs` passed the local investigation event/result display, opt-in case retention/export/deletion, consented conversation, URL scanner, and selected intelligence, case-memory, analytics, health, and settings routes. This browser run is selected-flow coverage, not exhaustive route/control verification. Responsive-width checks from an earlier pass covered only the Command Center at 1366, 1440, and 390 CSS pixels. These results are software checks, not model efficacy or whole-machine qualification.

The investigation UI was corrected to unwrap the result snapshot and stop replaying completed WebSocket streams. Its metadata report remains owner-scoped and raw submitted content is not retained.
