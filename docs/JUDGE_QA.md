# Judge questions and answers

**What does AEGIS protect?**  AEGIS is a local defensive simulator for fictional conversations aligned to CYBER-02. It evaluates caller messages, can hold risky simulated outgoing disclosures, and emits minimal incident metadata only after the user elects to retain it.

**Does it contact or bait real scammers?**  No. Callers and messages are fictional, and the application has no real calling or messaging action.

**What makes an intervention?**  Deterministic detection and the single session policy controller. Optional semantic output is consent-gated, reference-validated, and shadow-only; it cannot execute actions or override consent.

**How accurate is it?**  The current frozen diagnostic result is 20 TP, 270 TN, 0 FP, 250 FN: 100% observed precision, 7.41% recall, and 13.79% F1 on 540 diagnostic fixtures. This is not an independent estimate, and recall is far below the competition target. Do not describe AEGIS as production-ready.

**What is the Olostep integration?**  An owner-controlled backend client retrieves from a fixed allowlist of public safety sources, validates structured extraction, stores pending items locally, and requires owner review before publication. No transcript or user-supplied URL is submitted. Live credentials, current balance, actual paid credits and live-provider success have not been verified in this environment.

**What happens offline?**  The deterministic engine and curated advisory seed operate locally. Hosted semantic inference and Olostep refresh are optional and unavailable offline. Provider failure does not imply that a message is safe.

**What data is retained?**  Transient session state is bounded and browser-principal scoped. Incident reports contain masked metadata and are retained only on explicit request. SQLite is local and not encrypted; in-memory sessions do not survive a process restart.

**Is it qualified for the target laptop?**  Not in this verification pass. A prior environment record describes an i3-class machine, but no current memory/latency measurement, full-duration stability run, or whole-machine qualification was performed here.
