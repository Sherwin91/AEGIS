# AEGIS 0.5.0 model comparison

## Result and decision

**No candidate is integrated into the application.** Every statistical model reached 95.2-100% recall on the small grouped synthetic validation split, while scoring 0-25% recall on the 19-family external ICFD diagnostic at its calibration-selected threshold. The deterministic baseline scored 25% on that pilot. The one positive-looking result (word Logistic Regression: 2/8 detected, 0/11 false positives) is too small to establish improvement; its story-family bootstrap interval overlaps the rule baseline. Retain the deterministic 0.4 protection and its existing fail-closed authorization behavior.

The pilot also shows that increasing recall by lowering thresholds is not free: at threshold 0.5, word, combined-word/character and SVM flagged all 11 benign pilot stories; character Logistic Regression reached 7/8 recall with 5/11 false positives. At the calibration-selected threshold, those candidates were conservative and missed most or all positives. The precision/recall target is not met at a supported operating point.

## Method

The reproducible command is:

```bash
.venv/bin/pip install -r backend/requirements-ml.txt
.venv/bin/python -m benchmarks.compare_models_05 --icfd-root /tmp/ICFD-31k
```

The deterministic rules, word TF-IDF + Logistic Regression, character TF-IDF + Logistic Regression, combined word/character TF-IDF + Logistic Regression, combined Linear SVM, and binary hybrid (rule alert **OR** statistical score over threshold) are compared. Vocabularies are bounded at 12,000 word and 18,000 character features. The linear SVM and logistic outputs are sigmoid-calibrated on a separate calibration partition. The hybrid never averages a rule score with a model probability.

Inputs for training and evaluation are complete conversation prefixes available at the time of a decision. AEGIS development conversations are grouped by inferred category, declared language and generator template before splitting. The 500-row development partition is:

| Partition | Conversations | Positive / negative | Template groups |
|---|---:|---:|---:|
| Train | 296 | 146 / 150 | 57 |
| Calibration | 94 | 41 / 53 | 19 |
| Validation | 110 | 63 / 47 | 20 |

Model fitting uses train only. Sigmoid calibration and threshold selection use calibration only. Validation and the source-disjoint ICFD diagnostic do not select features, calibrators or thresholds. Threshold choices are max F1, maximum calibration precision among thresholds with recall at least 90%, maximum calibration recall among thresholds with precision at least 95%, and fixed 0.5.

## Grouped development validation

| Candidate | TP | TN | FP | FN | Precision | Recall | F1 | FPR | Calibrated-model p95 inference | Serialized model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Deterministic rules | 63 | 47 | 0 | 0 | 100% | 100% | 100% | 0% | — | — |
| Word Logistic | 63 | 47 | 0 | 0 | 100% | 100% | 100% | 0% | 3.84 ms | 76,965 B |
| Character Logistic | 60 | 47 | 0 | 3 | 100% | 95.2% | 97.6% | 0% | 3.79 ms | 408,269 B |
| Combined Logistic | 63 | 47 | 0 | 0 | 100% | 100% | 100% | 0% | 8.36 ms | 483,677 B |
| Combined Linear SVM | 63 | 47 | 0 | 0 | 100% | 100% | 100% | 0% | 7.02 ms | 483,576 B |
| Hybrid | 63 | 47 | 0 | 0 | 100% | 100% | 100% | 0% | — | — |

These are generator-derived synthetic validation scores, not independent accuracy. The rules also score perfectly on this partition despite the previously measured 86.0% on the full development corpus, illustrating the split's limited number of inferred template groups and generator effects. Validation model Brier scores range from 0.0014 to 0.0019; 10-bin expected calibration errors range from 0.0335 to 0.0391. These calibration statistics do not override the observed external shift.

## Source-disjoint ICFD diagnostic

The frozen threshold is selected from AEGIS calibration data. The ICFD subset has 8 positive and 11 negative stories, all classified as English by the detector's coarse script/keyword labeling. Confusion matrix layout is `[[TN, FP], [FN, TP]]`.

| Candidate | Confusion matrix | Precision | Recall | Specificity | F1 | FPR | FNR | Story-family bootstrap 95% recall interval |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Deterministic rules | `[[10,1],[6,2]]` | 66.7% | 25.0% | 90.9% | 36.4% | 9.1% | 75.0% | 0-57.1% |
| Word Logistic | `[[11,0],[6,2]]` | 100% | 25.0% | 100% | 40.0% | 0% | 75.0% | 0-60.0% |
| Character Logistic | `[[11,0],[8,0]]` | undefined | 0% | 100% | 0% | 0% | 100% | 0-0% |
| Combined Logistic | `[[11,0],[8,0]]` | undefined | 0% | 100% | 0% | 0% | 100% | 0-0% |
| Combined Linear SVM | `[[11,0],[8,0]]` | undefined | 0% | 100% | 0% | 0% | 100% | 0-0% |
| Hybrid | `[[10,1],[6,2]]` | 66.7% | 25.0% | 90.9% | 36.4% | 9.1% | 75.0% | 0-57.1% |

The confidence intervals resample 19 story families, not individual chunks. With only 8 positive families, intervals are wide and do not support release claims. Word Logistic's point-estimate F1 gain over rules is 0.036; it has the same 2/8 recall. Do not select it as a new detector based on these data.

At fixed threshold 0.5, the external confusion matrices were:

| Candidate | Confusion matrix at 0.5 | Recall | FPR |
|---|---|---:|---:|
| Word Logistic | `[[0,11],[0,8]]` | 100% | 100% |
| Character Logistic | `[[6,5],[1,7]]` | 87.5% | 45.5% |
| Combined Logistic | `[[0,11],[0,8]]` | 100% | 100% |
| Combined Linear SVM | `[[0,11],[0,8]]` | 100% | 100% |
| Hybrid | `[[0,11],[0,8]]` | 100% | 100% |

The calibrated high-recall operating point (calibration recall at least 90%) produced the same external decisions as max-F1: no recovery for character, combined and SVM; two positive stories for word and hybrid. The high-precision calibration operating point produced an all-positive external classification for every statistical candidate, with 42.1% precision and 100% FPR. This is a material distribution-shift failure, not a threshold setting that meets both targets.

## Category, language and timing

The external pilot has 19 distinct scenario families across banking, ecommerce, emergency, government, healthcare, jobs, loans, lottery/travel, tech support and utility themes. Word Logistic detected one ecommerce and one lottery/travel positive story; it missed the other six positive stories. The rule engine detected one loan and one utility positive story, and missed six. The hybrid detected those same two stories. The ICFD files provide no Hinglish or Devanagari Hindi examples in this selected sample; multilingual recall is therefore **unmeasured**, not zero-risk.

Against the progressive chunk labels, the calibration-selected word model warned early on one positive family, missed six and had no late or unnecessary warning. The rules and hybrid each warned late on one, missed six and warned unnecessarily on one negative. Other statistical candidates missed all eight positive stories. Full per-category, per-family and per-operating-point results are in `benchmarks/model-comparison-0.5.json`.

## Runtime and safety boundary

The benchmark runs only when explicitly invoked. Scikit-learn and its numeric dependencies live in `backend/requirements-ml.txt`, not the application requirements. No trained artifact is committed or loaded at application startup. Classifier outputs do not change evidence, risk, warnings, outgoing-message holds, consent, session ownership or authorization. Missing optional packages therefore have no effect on offline application behavior.

No semantic encoder was downloaded or tested: this pilot has no multilingual coverage, and a 19-story set cannot support a meaningful semantic-model selection. The complete ICFD data is gated and was not downloaded. Further work needs a larger independently adjudicated, multilingual and source-disjoint final test set before any model integration.

## AEGIS 0.6 semantic decision

No live language model or statistical model is enabled by AEGIS 0.6. The implementation adds a provider-independent, strict-Pydantic OpenAI-compatible interface and a deterministic mock for tests. Hosted inference remains disabled in strict evaluation profile and requires separate session consent plus competition/network approval in development.

The result is shadow-only. It cannot alter the rule-derived risk, warning, disclosure hold or incident. Mock execution validates parsing, evidence reference rules, bounded retries, cancellation, stale-result guards and shadow arbitration; it does not demonstrate semantic accuracy. No live provider credentials were available, so live latency, token use and cost remain unverified.

LangGraph was not installed or integrated. The fixed sequential state flow is smaller, immediately offline and avoids framework startup/memory dependencies on the 4 GB target. Olostep is a public-advisory refresh, not a conversation classifier.
