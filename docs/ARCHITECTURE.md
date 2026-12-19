# Architecture

A React dashboard operates a single-worker loopback FastAPI service. Each fresh session has independent evidence, consent and turn sequencing. The service evaluates caller clauses, updates weighted evidence and invokes one protective policy before simulated delivery. Redacted history lives in bounded process memory. SQLite stores only explicitly retained incident metadata. WebSockets provide current snapshots on connection and after changes.

Detection is deterministic and accumulates distinct rule evidence across caller turns. Selected English, Hindi (Devanagari) and Hinglish patterns emit fixed explanations, a coarse language label and a rule-strength confidence value. Quoted, reported, negated and safety-question contexts are filtered conservatively. Generic/unspecified requests remain low-confidence monitoring evidence. These confidence values are not statistically calibrated probabilities.

Future reasoning, classifier, verifier and MCP adapters should consume minimized evidence and return advisory data. Only the session controller applies policy decisions. Neither future reference repository is linked at runtime.

The optional async reasoning adapter is registered by trusted host code on main.advisor.provider. Its strict contract, evidence checks, timeout, cancellation and circuit breaker are documented in SECURITY_ARCHITECTURE.md and RELIABILITY.md. The default runtime runs offline.
