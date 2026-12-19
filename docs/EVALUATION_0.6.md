# AEGIS 0.6 semantic evaluation

## Executed evidence

The complete backend suite passed 226 tests, including 21 semantic/advisory tests. The dashboard build passed and browser workflow passed on the development stack.

The immutable frozen 540-conversation 0.4 diagnostic corpus was rerun unchanged: 20 TP, 270 TN, 0 FP, 250 FN, 7.41% recall and 0.1379 F1. English recall was 0%, Hindi 11.11%, Hinglish 11.11%, financial 11.11%, coercion 33.33%, and credential/access/secrecy 0%. These are before/after equal results: 0.6 adds no regex or statistical change to this frozen corpus.

The former 500-conversation held-out benchmark passed 250 positive and 250 negative conversations with 100% precision/recall/F1. This corpus is explicitly development/inspected and not an independent 0.6 test set.

No independent human-labelled 0.6 semantic evaluation partition was available, no hosted-model credential was configured, and no live language model was executed. Mock-provider results only verify structured parsing, evidence validation, cancellation and shadow arbitration; they are not accuracy evidence.

## Target assessment

The frozen recall, F1 and per-category targets remain unmet. No candidate or live provider demonstrates sufficient measured improvement to enable semantic interventions. The frozen set remains diagnostic and its labels are not modified. The held-out 500 set is not used as independent confirmation.
