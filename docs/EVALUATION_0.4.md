# Frozen evaluation

**Status update (0.5.0):** This corpus and its 0.4 result remain frozen and unchanged, but after inspection during root-cause analysis it is classified as diagnostic data, not an untouched independent test set. It was not used for 0.5 training, feature selection or calibration. See [the 0.5 evaluation](EVALUATION_0.5.md) and [provenance](DATASET_PROVENANCE.md).

The test corpus was committed in 49f0533 before the detection changes. It contains 540 unique conversations across 18 labelled story families, three language realizations, five initial situations and two user responses. Some endings introduce a fresh caller on the same order. The 54 distinct closing utterances have zero normalized exact matches across prior scripted/development turns. The story constructions were newly authored. Shared terminology and semantic overlap remain possible.

This is a development-separated, author-labelled test. The same author prepared both the fixtures and implementation; independent human label review and double-blinding were unavailable. Variation within a family is correlated. The result measures these scripts, not 540 independent scam mechanisms. The labels were frozen and the detector was not retuned on the results.

A positive is any policy warning during the conversation. Timing is counted in conversation turns, including across caller changes. The expected first warning for positive cases was turn three. Genuine scenarios have no expected warning. The result files include Wilson 95% intervals for precision, recall, unnecessary-warning rate and late rate among detected conversations. Intervals describe nominal row-level binomial uncertainty and probably understate uncertainty across new families. An em dash denotes an undefined denominator.

| Slice | TP | TN | FP | FN | 0.3 recall | 0.4 recall | Precision | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| overall | 20 | 270 | 0 | 250 | 3.7% | 7.4% | 100.0% | 13.8% |
| language/en | 0 | 90 | 0 | 90 | 0.0% | 0.0% | — | 0.0% |
| category/financial | 10 | 0 | 0 | 80 | 0.0% | 11.1% | 100.0% | 20.0% |
| language/hi | 10 | 90 | 0 | 80 | 11.1% | 11.1% | 100.0% | 20.0% |
| language/hinglish | 10 | 90 | 0 | 80 | 0.0% | 11.1% | 100.0% | 20.0% |
| category/credential | 0 | 0 | 0 | 90 | 0.0% | 0.0% | — | 0.0% |
| category/access | 0 | 0 | 0 | 30 | 0.0% | 0.0% | — | 0.0% |
| category/coercion | 10 | 0 | 0 | 20 | 33.3% | 33.3% | 100.0% | 50.0% |
| category/secrecy | 0 | 0 | 0 | 30 | 0.0% | 0.0% | — | 0.0% |
| category/delivery | 0 | 60 | 0 | 0 | — | — | — | — |
| category/support | 0 | 60 | 0 | 0 | — | — | — | — |
| category/awareness | 0 | 30 | 0 | 0 | — | — | — | — |
| category/quotation | 0 | 30 | 0 | 0 | — | — | — | — |
| category/clarification | 0 | 30 | 0 | 0 | — | — | — | — |
| category/financial_info | 0 | 30 | 0 | 0 | — | — | — | — |
| category/ambiguity | 0 | 30 | 0 | 0 | — | — | — | — |

The detector warned on turn three for 20 positive conversations. There were zero late warnings among these 20 and 250 positive conversations received no warning. Unnecessary interventions were 0/270. Overall precision and genuine false-positive rate met their point-estimate targets. Overall recall, Hinglish recall and financial manipulation recall missed theirs. The principal remaining gaps are indirect credential disclosure, paraphrased financial demands, screen-access language, concealment and conditional threats. Positive English stories produced no warnings. More independent intent families and reviewer-labelled, non-template dialogues are needed before integration decisions depend on detection quality.

Full results: benchmarks/blind-baseline-0.3.json and benchmarks/blind-results-0.4.json. Replay with .venv/bin/python -m benchmarks.evaluate_blind evaluation/blind-0.4.jsonl.
