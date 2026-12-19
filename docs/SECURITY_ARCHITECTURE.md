# Security architecture

FastAPI holds authoritative state. The controller validates the actor, consent, role and expected turn before evaluating a bounded candidate state. The policy chooses protective actions from a fixed vocabulary. A successful turn atomically replaces the previous state in one worker. The detector and policy operate offline. Browser input and model advice have no action dispatch path.

| Role | Authority |
|---|---|
| OWNER | OS owner of the installation validates or atomically applies policy with python -m scripts.owner, runs diagnostics and controls official signing keys outside the checkout. Configuration changes take effect on backend restart. There is no web owner role. |
| EVALUATOR | Default local simulator role. Can script caller and user turns, consent on behalf of the fictional participant, and manage only the current browser's sessions and records. |
| USER | Set AEGIS_ROLE=USER at launch. Can manage personal consent, submit user turns and view or delete owned data. The backend denies caller turns and omits the scenario library. |

The operator chooses one client role per running instance. A signed, timed HttpOnly SameSite=Strict cookie carries a random identifier. The signer is scoped to role and profile, and the key lives under XDG_STATE_HOME/aegis outside the checkout. Cookies expire after 30 days. Stateless browser identities avoid an unbounded account table. The development HTTP listener assumes a trusted local machine and browser. Run a separate OS account or VM when changing trust domains.

Request bodies are bounded to 16 KiB, messages to 2,000 characters and ingress reads to five seconds. The HTTP limiter allows 300 requests per signed browser and 5,000 requests process-wide per rolling minute; message intake is separately capped at 60 turns per session per rolling minute using a fixed-size timestamp deque. The launcher caps connections; WebSockets additionally require a signed owner cookie, an exact allowed Origin and an available slot (four per actor, 32 total). Cross-site browser traffic is rejected. React renders text nodes, and parameterized queries bind owner and session. Only the reviewed catalog digest allows scripted text to be displayed verbatim. Approved catalog JSON is additionally schema-validated with strict Pydantic models and bounded fields before replay data becomes available.

Local investigations use a strict wrapper around the unified input adapter. The orchestrator caps active work at eight per process and two per signed browser. Progress WebSockets require the same signed browser identity and an allowed local Origin. The event schema excludes raw input and sensitive matched values. Retained records are opt-in and parameterized SQLite rows bind both owner and investigation ID. Cancellation is owner-scoped. The investigation path does not dispatch external tools or model-generated actions.

INSUFFICIENT_EVIDENCE represents initialization or a free-form turn with no verified risk. A detector failure changes the assessment to PROTECTION_UNAVAILABLE, preserves the last committed turn and evidence, and holds outgoing delivery until a successful caller assessment. A low numerical risk is the previous score during failure. Caller identity and criminal intent cannot be established by a rule match.

Messages, catalogs and provider outputs are data; message content has no tool or policy-dispatch path. Optional async adapters receive synthetic session ID, state and rule-matched references. Pydantic rejects extra fields, invalid confidence and unauthorized actions. A suggestion must match the session, speaker, category and supporting turn before it can display a predefined hint. No production adapter, external service or model tool is configured. Displayed rule confidence is a heuristic value, not a calibrated probability.

## 0.6 semantic and public-advisory controls

The optional hosted semantic provider is fail-open only for local availability, never for protective actions: the deterministic controller commits before shadow analysis and remains authoritative. Separate session consent is required, evaluator role is required, evaluation profile disables networking, and pause/withdrawal cancels pending work and clears semantic state. Stale turn/generation checks prevent late output from updating a newer or withdrawn session.

Provider responses are not executed instructions. Pydantic rejects extra fields and unsupported values. Caller evidence is limited to existing caller turn IDs; unsupported references invalidate the entire result. The provider's confidence field is not requested or treated as calibrated. Model output cannot change consent, authorization, session isolation or disclosure policy.

Olostep public refresh has a separate owner-controlled CLI and credit budget. It accepts only a fixed list of government/public authority HTTPS URLs. It sends no conversation text. Responses are bounded, schema-validated and stored as pending; publication requires an interactive owner approval. Curated seed guidance remains available offline and the cache is bounded and fail-soft.

## RSI room boundary

RSI WebSocket rooms are created only for an active owner-scoped session. Each room may
contain one sender and one receiver. Origin, actor and role are checked before
acceptance. Offer, answer and ICE fields are strict Pydantic objects capped at 16 KiB
per message. Relay records only metadata, never audio or message text. Withdrawal,
pause and session deletion invalidate the room. RSI stage, tactic and deferral fields
are shadow data and cannot change risk or delivery policy.
