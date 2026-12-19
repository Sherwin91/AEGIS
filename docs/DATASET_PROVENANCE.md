# AEGIS 0.5.0 dataset provenance

## Data separation

| Corpus | Use in 0.5 | Label status | Protection |
|---|---|---|---|
| `evaluation/heldout.jsonl` (500) | Development training, calibration and grouped validation only | Synthetic labels from the existing generator; no independent adjudication | Split by inferred category/language/template group; the full generated corpus passes its duplicate and 0.9 trigram-Jaccard check |
| `evaluation/blind-0.4.jsonl` (540) | Root-cause diagnostic only; not training, feature selection or threshold calibration | Original frozen labels retained unchanged; independent agreement not measured | File and original result preserved; exact normalized text overlap with development is zero |
| ICFD source-conversation pilot (19) | One-shot external diagnostic after feature and calibration choices; not training or threshold selection | Upstream final and progressive chunk verdicts, not re-adjudicated by AEGIS | Source-pinned hashes in `evaluation/icfd-pilot-manifest.json`; one example inspected before model work is excluded |

The development set is synthetic and comes from one generator/author. Template grouping prevents the same inferred story template from crossing train, calibration and validation, but cannot create source or author diversity that the corpus does not have. It remains possible for common generator vocabulary and category conventions to leak across distinct templates. Validation scores must not be interpreted as field accuracy.

The ICFD pilot contains 19 different scenario files from 10 source categories: 8 positive and 11 negative final labels. The external sample has no exact full-conversation or message overlap with AEGIS development and no pair at or above 0.9 trigram Jaccard; its highest within-pilot conversation similarity is 0.0506. The maximum cross-split development/pilot similarity is 0.0145. These checks are duplicate guards, not proof of semantic independence. All 19 were ultimately evaluated and their results inspected while fixing the evaluation harness, so this set is now **diagnostic**, not an untouched blind release test.

The ICFD repository is pinned to commit `5d02311657b2ca6454b5fb1c67bcdeb056b589c3`. Its public `examples/source_conversations` README identifies these as representative examples. The full ICFD-31k dataset is gated; an unauthenticated data request returned HTTP 401. No credentials were used, and no gated files were imported. The public data terms permit defensive research and education, prohibit offensive use, and require written permission for commercial deployment. Do not redistribute conversation text; the repository stores only paths, labels and SHA-256 hashes for the pilot.

The hackathon/competition was not named and its official technology rules were not supplied in the repository or task context. Consequently, formal rule compliance is unverified. The experiment adds no application runtime dependency or external service, but the optional scikit-learn training lock must still be checked against the event's actual rules before submission.

The selected files and labels are fixed in the manifest. To reproduce, obtain the pinned repository using its applicable terms, then run:

```bash
git clone https://github.com/SPELLAILab/ICFD-31k /tmp/ICFD-31k
git -C /tmp/ICFD-31k checkout 5d02311657b2ca6454b5fb1c67bcdeb056b589c3
.venv/bin/python -m benchmarks.compare_models_05 --icfd-root /tmp/ICFD-31k
```

The benchmark verifies every file hash and final label against the manifest and excludes the previously inspected example. It constructs features from messages visible by each annotation timestamp. The official ICFD test split, independent AEGIS label review, author/source metadata for the AEGIS synthetic corpus, and an untouched multilingual final test set remain unavailable.

## 0.6 separation

The 0.6 semantic work does not modify, train against or relabel `evaluation/blind-0.4.jsonl` or `evaluation/heldout.jsonl`. The frozen blind corpus remains the unchanged diagnostic and the held-out corpus remains development/inspected. No independent human-labelled 0.6 final partition was obtained.

Mock semantic results use only synthetic assessments authored in tests. Mock provider output is never reported as language-model accuracy. Olostep uses public authority URLs and public advisory extraction only; no conversation text or incident metadata is included.
