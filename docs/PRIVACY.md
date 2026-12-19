# Privacy

Granting consent starts intake for one synthetic session. Pausing or withdrawing consent blocks turn evaluation. Withdrawal is terminal. Resuming after a pause requires an explicit action. Read access to already-authorized history remains scoped to the same browser. Session deletion clears owned state and retained records.

Free-form input exists transiently during validation and rule evaluation. Masking occurs before history or export. Approved synthetic catalog lines and the safe replacement may appear in bounded memory. Reports retain categories, supporting turn numbers, deterministic explanations, actions, consent and risk. Session evidence also exposes a coarse language label and heuristic rule-confidence value; neither includes message excerpts or personal content, and confidence is not a calibrated probability. Performance counters contain timings and counts. Access logging is disabled by both launchers. Validation and storage failures expose fixed text.

Profile keys and SQLite data live outside the repository by default. Record retention is opt-in. Minimal synthetic incident metadata is stored without application-level encryption. Use host storage encryption where required. No raw credentials or transcripts are retained. A lost browser cookie or key prevents normal retrieval. An operator with filesystem privileges can read metadata directly. Legacy unowned report tables are never assigned to a new browser.

Both Uvicorn launchers and the VS Code configuration use a severity-only JSON service formatter. It excludes message arguments, URLs and exception text. The API and health responses provide actionable diagnostics through fixed descriptions.

The 0.4 contextual summary retains purpose labels, speaker intents, a short-lived caller turn reference and derived views of masked history and evidence. No raw free-form text is stored by the context or classifier. The optional classifier uses category presence and aggregate synthetic class counts. Its estimate has no policy authority.

The 0.5 context metadata adds category-only requested actions and information types, pressure and negation flags, contradiction state, up to eight prior request references, and a bounded category-to-turn evidence map. It stores no message excerpts, names or organization strings. The optional scikit-learn experiment runs offline only when explicitly invoked, reads local benchmark files, and does not add a runtime model or retain incoming application conversations.
