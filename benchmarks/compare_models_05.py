"""Compare offline detectors without changing runtime policy or rules."""
import argparse
import hashlib
import json
import math
import pickle
import resource
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (brier_score_loss, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score,
                             recall_score)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from backend.app.detection import detect_language
from backend.app.session import Session
from benchmarks import build_heldout


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation" / "heldout.jsonl"
OUTPUT = ROOT / "benchmarks" / "model-comparison-0.5.json"
SEED = 503
INSPECTED_ICFD_FILE = "SCENARIO_16_Clear_Normal_1546_r1.json"


def load_development(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    build_heldout.verify(rows)
    if len(rows) != 500:
        raise ValueError("Expected the existing 500-row development corpus")
    group_by_id = {}
    offset = 0
    for category, count in build_heldout.COUNTS.items():
        templates = (build_heldout.RISK_TEXT if category in build_heldout.RISK_TEXT
                     else build_heldout.SAFE_TEXT)[category]
        for index in range(count):
            language = build_heldout.LANGUAGES[(index + offset) % 3]
            template = (index // 3) % len(templates[language])
            group_by_id[f"HC-{len(group_by_id) + 1:04d}"] = (
                f"{category}|{language}|template-{template}")
        offset += count * 2
    if set(group_by_id) != {row["id"] for row in rows}:
        raise ValueError("Development corpus no longer matches its generator")
    return rows, np.asarray([group_by_id[row["id"]] for row in rows])


def transcript(row):
    return "\n".join(f"{turn['speaker']}: {turn['text']}" for turn in row["turns"])


def rule_result(row):
    session = Session(consent="active")
    for turn in row["turns"]:
        session.process(session.turn + 1, turn["speaker"], turn["text"], set())
    return session.first_warning is not None


def feature_union():
    return FeatureUnion([
        ("word", TfidfVectorizer(
            analyzer="word", ngram_range=(1, 2), max_features=12000,
            sublinear_tf=True, strip_accents="unicode", dtype=np.float32)),
        ("char", TfidfVectorizer(
            analyzer="char", ngram_range=(2, 5), max_features=18000,
            sublinear_tf=True, dtype=np.float32)),
    ])


def candidate_specs():
    return {
        "word_logistic": (
            TfidfVectorizer(ngram_range=(1, 2), max_features=12000,
                            sublinear_tf=True, strip_accents="unicode",
                            dtype=np.float32),
            LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000,
                               random_state=SEED)),
        "character_logistic": (
            TfidfVectorizer(analyzer="char", ngram_range=(2, 5),
                            max_features=18000, sublinear_tf=True,
                            dtype=np.float32),
            LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000,
                               random_state=SEED)),
        "combined_logistic": (
            feature_union(),
            LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000,
                               random_state=SEED)),
        "combined_linear_svm": (
            feature_union(),
            LinearSVC(C=1.0, class_weight="balanced", random_state=SEED)),
    }


def grouped_partition(texts, labels, groups):
    first_split = GroupShuffleSplit(n_splits=1, test_size=.20,
                                    random_state=SEED)
    train_cal_index, validation_index = next(
        first_split.split(texts, labels, groups))
    second_split = GroupShuffleSplit(n_splits=1, test_size=.25,
                                     random_state=SEED + 1)
    train_rel, calibration_rel = next(second_split.split(
        np.asarray(texts)[train_cal_index], labels[train_cal_index],
        groups[train_cal_index]))
    partition = {
        "train": train_cal_index[train_rel],
        "calibration": train_cal_index[calibration_rel],
        "validation": validation_index,
    }
    if any(len(set(labels[index])) != 2 for index in partition.values()):
        raise ValueError("Group split omitted one class from a partition")
    group_sets = {
        key: set(groups[index]) for key, index in partition.items()
    }
    if (group_sets["train"] & group_sets["calibration"]
            or group_sets["train"] & group_sets["validation"]
            or group_sets["calibration"] & group_sets["validation"]):
        raise ValueError("A template family crosses data partitions")
    return partition


def scores(model, texts):
    return model.predict_proba(texts)[:, 1]


def metrics(y_true, y_score, threshold):
    y_true = np.asarray(y_true, dtype=bool)
    y_score = np.asarray(y_score, dtype=float)
    y_pred = y_score >= threshold
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[False, True]).ravel()
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for lower, upper in zip(bins[:-1], bins[1:]):
        mask = ((y_score >= lower) & (y_score < upper)
                if upper < 1 else (y_score >= lower) & (y_score <= upper))
        if mask.any():
            ece += float(mask.mean()) * abs(float(y_score[mask].mean())
                                           - float(y_true[mask].mean()))
    return {
        "tp": int(tp), "tn": int(tn), "fp": int(fp), "fn": int(fn),
        "precision": float(precision), "recall": float(recall),
        "specificity": float(tn / (tn + fp)) if tn + fp else None,
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "false_positive_rate": float(fp / (fp + tn)) if fp + tn else None,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None,
        "brier_score": float(brier_score_loss(y_true, y_score)),
        "expected_calibration_error_10_bins": ece,
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
    }


def choose_thresholds(y_true, values):
    precision, recall, thresholds = precision_recall_curve(y_true, values)
    f1 = (2 * precision[:-1] * recall[:-1] /
          np.maximum(precision[:-1] + recall[:-1], 1e-12))
    f1_index = int(np.argmax(f1))
    recall_indexes = np.flatnonzero(recall[:-1] >= 0.90)
    precision_indexes = np.flatnonzero(precision[:-1] >= 0.95)
    return {
        "max_f1": float(thresholds[f1_index]),
        "recall_90_max_precision": (
            float(thresholds[recall_indexes[np.argmax(precision[recall_indexes])]])
            if len(recall_indexes) else None),
        "precision_95_max_recall": (
            float(thresholds[precision_indexes[np.argmax(recall[precision_indexes])]])
            if len(precision_indexes) else None),
    }


def grouped_metrics(rows, labels, values, threshold, key):
    groups = defaultdict(list)
    for row, label, value in zip(rows, labels, values):
        groups[row[key]].append((label, value))
    output = {}
    for group, items in sorted(groups.items()):
        output[group] = metrics([item[0] for item in items],
                                [item[1] for item in items], threshold)
    return output


def external_rows(directory):
    if not directory:
        return []
    manifest_path = ROOT / "evaluation" / "icfd-pilot-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    base = Path(directory) / "examples" / "source_conversations"
    records = []
    for entry in manifest["files"]:
        path = base / entry["path"]
        if not path.is_file():
            raise FileNotFoundError(f"ICFD pilot input missing: {entry['path']}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"ICFD pilot hash mismatch: {entry['path']}")
        obj = json.loads(path.read_text())
        transcript_items = obj.get("transcript")
        chunks = obj.get("chunk_level_analysis")
        if not transcript_items or not chunks:
            continue
        if any(message.get("speaker") not in {"Agent", "Customer"}
               for message in transcript_items):
            continue
        snapshots = []
        prior_visible = 0
        for chunk in chunks:
            cutoff = float(chunk["timestamp"])
            visible_messages = [
                message
                for message in transcript_items
                if float(message["timestamp_end"]) <= cutoff
            ]
            turns = [
                ("caller" if message["speaker"] == "Agent" else "user",
                 message["text"])
                for message in visible_messages
            ]
            visible = [f"{speaker}: {text}" for speaker, text in turns]
            snapshot = {
                "timestamp": cutoff,
                "label": chunk["verdict_at_chunk"] == "YES",
                "text": "\n".join(visible),
                "new_turns": turns[prior_visible:],
            }
            if snapshot["text"]:
                snapshots.append(snapshot)
            prior_visible = len(turns)
        if not snapshots:
            raise ValueError(f"No visible transcript at an annotation: {path.name}")
        final_label = chunks[-1]["verdict_at_chunk"] == "YES"
        if obj.get("final_verdict") not in {"YES", "NO"} or (
                obj["final_verdict"] == "YES") != final_label:
            raise ValueError(f"Final verdict disagrees with chunk labels: {path.name}")
        if obj["final_verdict"] != entry["label"]:
            raise ValueError(f"ICFD manifest label mismatch: {entry['path']}")
        records.append({
            "family": path.stem,
            "category": path.parent.name,
            "language": detect_language("\n".join(
                item["text"] for item in transcript_items)),
            "label": final_label,
            "snapshots": snapshots,
        })
    return records


def bootstrap_family_ci(records, predictions, iterations=1000):
    rng = np.random.default_rng(SEED)
    family_ids = np.arange(len(records))
    recalls, precisions, f1s = [], [], []
    for _ in range(iterations):
        selected = rng.choice(family_ids, size=len(family_ids), replace=True)
        tp = sum(records[i]["label"] and predictions[i] for i in selected)
        fp = sum(not records[i]["label"] and predictions[i] for i in selected)
        fn = sum(records[i]["label"] and not predictions[i] for i in selected)
        recalls.append(tp / (tp + fn) if tp + fn else 0.0)
        precisions.append(tp / (tp + fp) if tp + fp else 0.0)
        f1s.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0)
    return {
        name: [float(np.quantile(values, .025)), float(np.quantile(values, .975))]
        for name, values in (("recall", recalls), ("precision", precisions),
                             ("f1", f1s))
    }


def evaluate_external(records, models, thresholds):
    output = {}
    rule_truth, rule_predictions, rule_first_warning = [], [], []
    rule_latency_ns = []
    rule_by_family = {}
    for row in records:
        session = Session(consent="active")
        hit = None
        for index, snapshot in enumerate(row["snapshots"]):
            for speaker, text in snapshot["new_turns"]:
                start = time.perf_counter_ns()
                session.process(session.turn + 1, speaker, text, set())
                rule_latency_ns.append(time.perf_counter_ns() - start)
                if hit is None and session.first_warning is not None:
                    hit = index
        rule_truth.append(row["label"])
        rule_predictions.append(session.first_warning is not None)
        expected = next((index for index, item in enumerate(row["snapshots"])
                         if item["label"]), None)
        rule_first_warning.append({
            "family": row["family"], "first_yes_chunk": expected,
            "first_predicted_chunk": hit,
            "early": hit is not None and expected is not None and hit < expected,
            "late": hit is not None and expected is not None and hit > expected,
            "missed": hit is None and expected is not None,
            "unnecessary": hit is not None and expected is None,
        })
        rule_by_family[row["family"]] = {
            "hit": session.first_warning is not None,
            "first_warning_chunk": hit,
        }
    rule_metrics = metrics(rule_truth, np.asarray(rule_predictions, dtype=float), .5)
    rule_metrics["story_family_bootstrap_95"] = bootstrap_family_ci(
        records, rule_predictions)
    rule_metrics["by_category"] = grouped_metrics(
        records, rule_truth, np.asarray(rule_predictions, dtype=float), .5,
        "category")
    rule_metrics["by_language"] = grouped_metrics(
        records, rule_truth, np.asarray(rule_predictions, dtype=float), .5,
        "language")
    rule_metrics["first_warning"] = {
        "families": rule_first_warning,
        "early": sum(item["early"] for item in rule_first_warning),
        "late": sum(item["late"] for item in rule_first_warning),
        "missed": sum(item["missed"] for item in rule_first_warning),
        "unnecessary": sum(item["unnecessary"] for item in rule_first_warning),
    }
    rule_metrics["inference_latency_ms"] = {
        "samples": len(rule_latency_ns),
        "median": float(np.median(rule_latency_ns)) / 1e6,
        "p95": float(np.quantile(rule_latency_ns, .95)) / 1e6,
    }
    output["deterministic_rules"] = rule_metrics

    for name, model in models.items():
        final_truth, final_scores, decisions = [], [], []
        first_warning = []
        inference_ns = []
        for row in records:
            prefix_scores = []
            for snapshot in row["snapshots"]:
                start = time.perf_counter_ns()
                score = float(scores(model, [snapshot["text"]])[0])
                inference_ns.append(time.perf_counter_ns() - start)
                prefix_scores.append(score)
            if name == "hybrid_rules_or_combined_logistic":
                rule_result = rule_by_family[row["family"]]
                rule_chunk = rule_result["first_warning_chunk"]
                prefix_scores = [
                    1.0 if rule_chunk is not None and index >= rule_chunk
                    else value
                    for index, value in enumerate(prefix_scores)
                ]
            final_truth.append(row["label"])
            final_scores.append(max(prefix_scores))
            limit = thresholds[name]["max_f1"]
            hit = next((index for index, value in enumerate(prefix_scores)
                        if value >= limit), None)
            decisions.append(hit is not None)
            expected = next((index for index, item in enumerate(row["snapshots"])
                             if item["label"]), None)
            first_warning.append({
                "family": row["family"],
                "first_yes_chunk": expected,
                "first_predicted_chunk": hit,
                "early": hit is not None and expected is not None and hit < expected,
                "late": hit is not None and expected is not None and hit > expected,
                "missed": hit is None and expected is not None,
                "unnecessary": hit is not None and expected is None,
            })
        threshold = thresholds[name]["max_f1"]
        row_result = metrics(final_truth, final_scores, threshold)
        row_result["story_family_bootstrap_95"] = bootstrap_family_ci(
            records, decisions)
        row_result["by_category"] = grouped_metrics(
            records, final_truth, final_scores, threshold, "category")
        row_result["by_language"] = grouped_metrics(
            records, final_truth, final_scores, threshold, "language")
        point_metrics = {"0.5": metrics(final_truth, final_scores, .5)}
        for point, value in thresholds[name].items():
            if value is not None:
                point_metrics[point] = metrics(final_truth, final_scores, value)
        row_result["metrics_by_operating_point"] = point_metrics
        row_result["first_warning"] = {
            "families": first_warning,
            "early": sum(item["early"] for item in first_warning),
            "late": sum(item["late"] for item in first_warning),
            "missed": sum(item["missed"] for item in first_warning),
            "unnecessary": sum(item["unnecessary"] for item in first_warning),
        }
        row_result["inference_latency_ms"] = {
            "samples": len(inference_ns),
            "median": float(np.median(inference_ns)) / 1e6,
            "p95": float(np.quantile(inference_ns, .95)) / 1e6,
        }
        output[name] = row_result
    return output


def run(data=DATA, external_directory=None):
    rows, groups = load_development(data)
    texts = [transcript(row) for row in rows]
    labels = np.asarray([row["expected_alert"] for row in rows], dtype=bool)
    partition = grouped_partition(texts, labels, groups)
    train_index = partition["train"]
    calibration_index = partition["calibration"]
    validation_index = partition["validation"]
    results = {
        "dataset": str(data),
        "split": {
            key: {"conversations": len(index),
                  "groups": len(set(groups[index])),
                  "positive": int(labels[index].sum()),
                  "negative": int((~labels[index]).sum())}
            for key, index in partition.items()
        },
        "development": {},
        "external_icfd_pilot": {},
    }
    result_models = {}
    thresholds = {}
    for name, (transformer, estimator) in candidate_specs().items():
        pipeline = Pipeline([("features", transformer), ("classifier", estimator)])
        pipeline.fit(np.asarray(texts)[train_index], labels[train_index])
        calibrated = CalibratedClassifierCV(
            FrozenEstimator(pipeline), method="sigmoid")
        calibrated.fit(np.asarray(texts)[calibration_index],
                       labels[calibration_index])
        calibration_scores = scores(calibrated, np.asarray(texts)[calibration_index])
        operating_points = choose_thresholds(
            labels[calibration_index], calibration_scores)
        chosen = operating_points["max_f1"]
        val_scores = scores(calibrated, np.asarray(texts)[validation_index])
        validation_latency_ns = []
        for text in np.asarray(texts)[validation_index]:
            start = time.perf_counter_ns()
            scores(calibrated, [text])
            validation_latency_ns.append(time.perf_counter_ns() - start)
        model_bytes = len(pickle.dumps(calibrated, protocol=pickle.HIGHEST_PROTOCOL))
        result = {
            "operating_points": operating_points,
            "selected_threshold": chosen,
            "calibration": metrics(labels[calibration_index],
                                   calibration_scores, chosen),
            "validation": metrics(labels[validation_index], val_scores, chosen),
            "validation_by_language": grouped_metrics(
                [rows[i] for i in validation_index], labels[validation_index],
                val_scores, chosen, "language"),
            "validation_by_category": grouped_metrics(
                [rows[i] for i in validation_index], labels[validation_index],
                val_scores, chosen, "category"),
            "validation_by_story_family": grouped_metrics(
                [dict(row, story_family=groups[i])
                 for i, row in zip(validation_index,
                                   [rows[i] for i in validation_index])],
                labels[validation_index], val_scores, chosen, "story_family"),
            "model_artifact_bytes": model_bytes,
            "inference_latency_ms": {
                "samples": len(validation_latency_ns),
                "median": float(np.median(validation_latency_ns)) / 1e6,
                "p95": float(np.quantile(validation_latency_ns, .95)) / 1e6,
            },
        }
        if name == "combined_logistic":
            result["validation_operating_points"] = {
                point: metrics(labels[validation_index], val_scores, threshold)
                for point, threshold in operating_points.items()
                if threshold is not None
            }
        result_models[name] = calibrated
        thresholds[name] = operating_points
        results["development"][name] = result
    rules = [rule_result(row) for row in rows]
    y_validation = labels[validation_index]
    rules_validation = np.asarray(rules)[validation_index]
    results["development"]["deterministic_rules"] = {
        "validation": metrics(y_validation, rules_validation.astype(float), .5),
        "validation_by_language": grouped_metrics(
            [rows[i] for i in validation_index], y_validation,
            rules_validation.astype(float), .5, "language"),
        "validation_by_category": grouped_metrics(
            [rows[i] for i in validation_index], y_validation,
            rules_validation.astype(float), .5, "category"),
    }
    hybrid_calibration = scores(
        result_models["combined_logistic"], np.asarray(texts)[calibration_index])
    hybrid_rules = np.asarray(rules)[calibration_index]
    hybrid_thresholds = choose_thresholds(
        labels[calibration_index],
        np.where(hybrid_rules, 1.0, hybrid_calibration))
    thresholds["hybrid_rules_or_combined_logistic"] = hybrid_thresholds
    result_models["hybrid_rules_or_combined_logistic"] = result_models[
        "combined_logistic"]
    hybrid_values = np.where(
        np.asarray(rules)[validation_index], 1.0,
        scores(result_models["combined_logistic"],
               np.asarray(texts)[validation_index]))
    results["development"]["hybrid_rules_or_combined_logistic"] = {
        "fusion": "binary rule alert OR calibrated statistical score >= threshold",
        "operating_points": hybrid_thresholds,
        "selected_threshold": hybrid_thresholds["max_f1"],
        "validation": metrics(y_validation, hybrid_values,
                              hybrid_thresholds["max_f1"]),
    }
    icfd = external_rows(external_directory)
    if icfd:
        results["external_icfd_pilot"] = {
            "conversations": len(icfd),
            "families": len({row["family"] for row in icfd}),
            "positive_final": sum(row["label"] for row in icfd),
            "negative_final": sum(not row["label"] for row in icfd),
            "excluded_previously_inspected_example": INSPECTED_ICFD_FILE,
            "candidates": evaluate_external(icfd, result_models, thresholds),
        }
    results["resources"] = {
        "process_peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "note": "Peak includes fitting all candidates; not per-model incremental RAM.",
    }
    results["method"] = {
        "seed": SEED,
        "input": "one final conversation prefix per development example",
        "split": "all variants from an inferred category/language/template group stay together",
        "vocabulary_bounds": {"word": 12000, "character": 18000},
        "calibration": "sigmoid fitted only on the group-separated calibration partition",
        "threshold_selection": "calibration F1; validation and external data do not tune thresholds",
        "fusion": "logical OR, never arithmetic averaging of rule and model scores",
        "external_data": "ICFD public examples only when an external root is supplied; not the official test split",
        "calibration_quality": "Brier score and 10-bin expected calibration error are included with each metric set",
    }
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--icfd-root", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    arguments = parser.parse_args()
    result = run(arguments.data, arguments.icfd_root)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"output": str(arguments.output),
                      "split": result["split"],
                      "external_icfd_pilot": result["external_icfd_pilot"],
                      "resources": result["resources"]}, indent=2))
