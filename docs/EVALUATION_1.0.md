# AEGIS 1.0 evaluation status

## Frozen diagnostic

The immutable `evaluation/blind-0.4.jsonl` corpus was rerun without label or text changes:

| Metric | Result |
|---|---:|
| True positives | 20 |
| True negatives | 270 |
| False positives | 0 |
| False negatives | 250 |
| Precision | 100% |
| Recall | 7.41% |
| F1 | 13.79% |

This is a diagnostic result, not an independent production accuracy estimate.

## 1.0 production gates

The proposed recall 90%, precision 95% and F1 90% gates are not demonstrated.
Independent human-labelled, source-disjoint multilingual data was not available in
this work cycle. Mock, offline and development corpus results are not reported as
independent language-model accuracy.

## Unified adapters

The 1.0 scanner adapters provide normalized risk and evidence results for conversation,
SMS, email, URL, voice transcript, QR, image and document inputs. Their purpose is
controlled defensive analysis and input integration, not an independent benchmark
accuracy claim.
