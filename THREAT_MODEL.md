# Threat model

Protect participant consent, isolation of simulated conversations, evidence integrity, local availability, the release signing key and the separation of evaluation machines from development assets.

| Boundary | Threat | Enforced control | Residual exposure |
|---|---|---|---|
| Browser to API | Forged role, guessed session or stale action | Host-selected role, signed opaque browser identity, ownership on operations, sequential turns | A stolen valid cookie grants its scoped rights until expiry |
| Browser to WebSocket | Cross-origin reading or resource pressure | Exact loopback origin, same owner check, global/per-actor capacity, bounded Uvicorn queue | Local contention can reduce availability |
| Caller text to detector | Instruction injection, ambiguous phrasing | Deterministic rules, no tool execution, masked history | Patterns miss unseen language and can misclassify context |
| Adapter to policy | Invented evidence or command | Strict schema, session, category, turn and speaker binding, fixed display hints | Operator-installed adapter code is trusted host code |
| Local storage | Unauthorized report retrieval | Scoped queries, minimal metadata, local profile key and private directory | Same OS user, administrator and browser extensions are trusted |
| Modified evaluation bundle to host | Access to developer credentials or services | Trusted external sandbox launcher with isolated network, clean environment and read-only inputs | Shared kernel and runtime. Use a separate offline VM for stronger isolation |
| Release to evaluator | Replaced files or signature | Whole-bundle inventory, trusted verifier and independently supplied Ed25519 public key | An unsigned manifest cannot authenticate its publisher |

No telephone, messaging, upload, remote administration, credential collection or model tool interface is exposed. Consent represents a fictional participant operated through the local browser. Browser identity represents possession, not a verified human identity.
