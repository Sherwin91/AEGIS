# AEGIS 0.5.0 evaluation record

## Summary

The critical finding is reproduced: the frozen 0.4 diagnostic contains 20 TP, 270 TN, 0 FP and 250 FN (7.4% recall, 13.8% F1). All 250 misses end with risk 0 and no evidence. Its original labels and result are preserved, but after inspection it is diagnostic and was not used for 0.5 training or model selection.

The optional model comparison uses the old 500 synthetic conversations for grouped training, calibration and validation and a 19-family public ICFD source-conversation pilot for external diagnosis. The pilot has 8 positive and 11 negative stories. **No candidate reaches the 95% recall / 95% precision targets.** No model is integrated; the stable deterministic implementation remains the runtime detector.

| Evaluation set / candidate | TP | TN | FP | FN | Precision | Recall | F1 | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Frozen 0.4 diagnostic | 20 | 270 | 0 | 250 | 100% | 7.4% | 13.8% | 0% | 92.6% |
| ICFD diagnostic: deterministic rules | 2 | 10 | 1 | 6 | 66.7% | 25.0% | 36.4% | 9.1% | 75.0% |
| ICFD diagnostic: word Logistic | 2 | 11 | 0 | 6 | 100% | 25.0% | 40.0% | 0% | 75.0% |
| ICFD diagnostic: character Logistic | 0 | 11 | 0 | 8 | — | 0% | 0% | 0% | 100% |
| ICFD diagnostic: combined Logistic | 0 | 11 | 0 | 8 | — | 0% | 0% | 0% | 100% |
| ICFD diagnostic: combined Linear SVM | 0 | 11 | 0 | 8 | — | 0% | 0% | 0% | 100% |
| ICFD diagnostic: rules OR combined Logistic | 2 | 10 | 1 | 6 | 66.7% | 25.0% | 36.4% | 9.1% | 75.0% |

## Frozen corpus root cause

The benchmark evaluator and warning-action measurement were replayed. It processes ordered turns, resets state for `new_caller`, and records warning policy actions. Every missed positive had zero risk and no evidence, so lowering score thresholds is not a fix. The corpus contains 18 story families; positive decisive endings repeat across ten rows per language. Exact normalized transcript and message overlap with AEGIS development was zero, but family-level independence and label agreement are not established. See [root-cause analysis](ROOT_CAUSE_0.5.md) and the historical [0.4 table](EVALUATION_0.4.md).

## Development validation and operating points

The grouped split has 296 train, 94 calibration and 110 validation conversations. At the calibration-selected max-F1 threshold, validation results were perfect for rules, word Logistic, combined Logistic, Linear SVM and hybrid; character Logistic achieved 95.2% recall with no false positives. This misleadingly strong result did not carry over to the source-disjoint pilot. The synthetic rows share one author and generator, and the 20 validation template groups cannot represent production diversity.

Threshold tradeoffs on ICFD show why the target cannot be claimed from a single operating point:

| Candidate | Calibration-selected result (TP / TN / FP / FN) | Fixed 0.5 result (TP / TN / FP / FN) |
|---|---|---|
| Word Logistic | 2 / 11 / 0 / 6 | 8 / 0 / 11 / 0 |
| Character Logistic | 0 / 11 / 0 / 8 | 7 / 6 / 5 / 1 |
| Combined Logistic | 0 / 11 / 0 / 8 | 8 / 0 / 11 / 0 |
| Combined Linear SVM | 0 / 11 / 0 / 8 | 8 / 0 / 11 / 0 |
| Hybrid | 2 / 10 / 1 / 6 | 8 / 0 / 11 / 0 |

The fixed-0.5 combined and SVM settings flag every benign pilot story. At the selected thresholds they miss all eight positives. The precision-at-least-95% calibration operating point also flagged all 19 external stories for each statistical candidate. The selected word model's F1 improvement over rules is only 0.036 with the same recall, and is not sufficient evidence for adoption.

## Languages, categories and warning timing

The external subset is English-only under the application's coarse language detector (19 English, 0 Hindi, 0 Hinglish). Hinglish recall, Hindi recall, and their target thresholds are **unmeasured** on this external source. The set covers banking, ecommerce, emergency, government, healthcare, jobs, loans, lottery/travel, tech support and utility scenarios, but has only one or two examples per category. Word Logistic detected one ecommerce and one lottery/travel positive; the rules detected one loan and one utility positive. The remaining positive stories were missed.

The external annotation provides progressive chunks. At the calibration-selected operating point, word Logistic warned before the first positive-labeled chunk in one positive family, missed six and did not warn on negatives. Deterministic rules and the hybrid each warned late on one positive family, missed six and warned on one negative. Character, combined Logistic and SVM missed all eight positive stories. Full family-by-family chunk indices and per-category confusion matrices are retained in `benchmarks/model-comparison-0.5.json`.

The 95% story-family bootstrap recall intervals are 0-57.1% for rules and hybrid, 0-60.0% for word Logistic, and 0% for the three statistical models with no detections. With only 19 families and 8 positives, these estimates are highly uncertain; they are not individual-message binomial intervals.

## Performance and verification

The optional all-candidate training/diagnostic process peaked at 134.9 MiB RSS. Candidate inference p95 ranged from 3.11 to 14.03 ms on the external-prefix inputs. The runtime remains deterministic and model-free: the focused context/pipeline checks pass (19), the complete backend suite reports 207 passing, the frontend TypeScript/build succeeds, and the browser workflow verifies consent, replay, held reply, replacement, incident export, withdrawal and deletion. The API performance run covered 25 sessions and 500 validated turns at 80.130 ms p95, under the 150 ms engineering target. See [performance results](PERFORMANCE_0.5.md).

## Integrity and limitations

The 19-file pilot is fixed by path, SHA-256, source commit and original final label in `evaluation/icfd-pilot-manifest.json`; it excludes the one sample inspected before model development. Exact cross-split text overlaps are zero and no pair reaches 0.9 trigram Jaccard. ICFD's full dataset/test split is gated and was not obtained. The pilot's results have been inspected while correcting the evaluation harness, so it is now diagnostic rather than a blind final test.

No sample is independently re-labeled by AEGIS reviewers. The 500-row development set remains synthetic and not independently adjudicated. The official ICFD test set, non-English external examples, source/author metadata for AEGIS development, and an untouched multilingual test set remain unavailable. Therefore release-level accuracy, the 95% targets, and protection against real-world distribution shift are **unverified/not achieved**. Do not infer safety from the development validation.
