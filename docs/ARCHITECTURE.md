# Architecture

A React dashboard operates a single-worker loopback FastAPI service. Each fresh session has independent evidence, consent and turn sequencing. The service evaluates caller clauses, updates weighted evidence and invokes one protective policy before simulated delivery. Redacted history lives in bounded process memory. SQLite stores only explicitly retained incident metadata. WebSockets provide current snapshots on connection and after changes.

Detection is deterministic and accumulates distinct rule evidence across caller turns. Selected English, Hindi (Devanagari) and Hinglish patterns emit fixed explanations, a coarse language label and a rule-strength confidence value. Quoted, reported, negated and safety-question contexts are filtered conservatively. Generic/unspecified requests remain low-confidence monitoring evidence. These confidence values are not statistically calibrated probabilities.

Future reasoning, classifier, verifier and MCP adapters should consume minimized evidence and return advisory data. Only the session controller applies policy decisions. Neither future reference repository is linked at runtime.

The optional async reasoning adapter is registered by trusted host code on main.advisor.provider. Its strict contract, evidence checks, timeout, cancellation and circuit breaker are documented in SECURITY_ARCHITECTURE.md and RELIABILITY.md. The default runtime runs offline.

## 0.6 semantic and public-intelligence boundaries

The session controller remains the sole authoritative decision maker. A configured hosted semantic provider is separate from the deterministic detector and can contribute only shadow recommendations. It receives a bounded Pydantic request containing masked turn text, existing structured context and turn IDs. Separate semantic consent is required per session. Strict evaluation mode constructs no hosted provider.

Semantic provider output is validated as a strict Pydantic assessment. Supporting evidence must reference an existing caller turn in the same session; counterevidence may reference existing caller or user turns. The shadow policy preserves the deterministic baseline action and records the proposed action separately. It cannot grant consent, alter authorization, remove disclosure holds or affect session state.

LangGraph is not installed or part of the runtime. The fixed controller sequence was assessed as smaller and easier to verify than adding graph dependencies, especially on a 4 GB host. The request/state pipeline remains direct and bounded.

Olostep is isolated behind the public-advisory service. The dashboard displays only seed or owner-approved cache entries and never sends a conversation or incident. Refresh is a paid CLI operation with an explicit environment authorization, a CLI/owner credit budget, source allowlisting, bounded HTTP responses, balance checks, pending-review storage and owner publication. The service adds no LLM inference to local detection.

## Reality Scam Intercept adaptation

The external RSI repository is pinned as a submodule for independent architecture review.
AEGIS exposes a separate text-only shadow stage and owner-bound room relay. The relay
exchanges WebRTC offer, answer and ICE metadata only. Browser media remains explicit and
local to the peer. Cloud takeover, mobile audio and Gemini Live are not enabled.

## 0.4 conversation context

Each Session owns its original and current purpose, per-speaker intent and a single pending banking-code antecedent. A caller's anaphoric disclosure directive can reference a recent caller antecedent within two turns. Intervening caller discussion replaces the antecedent; consent transitions clear it. No raw text is retained in this memory. Existing evidence, history and actions supply the snapshot's stage, categories, interventions, eight-point trajectory and uncertainty. Verified multi-turn evidence includes its antecedent turn in the report. Callers sharing an order still receive separate state.

The optional offline Bernoulli naive Bayes component uses only a bounded set of verified categories. Its class counts are learned from the retired 500-conversation development fixture set. Enable it at startup with AEGIS_CLASSIFIER=enabled. The displayed API estimate is uncalibrated and excluded from risk scoring, evidence creation, policy arbitration and incident classification. No trained external model or added runtime dependency is required. It cannot detect semantics the underlying category extractor missed.
