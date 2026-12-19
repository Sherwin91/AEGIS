"""Evaluate one fixed corpus run; does not modify corpus or detection rules."""
import json
import math
import resource
import tracemalloc
from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from backend.app.session import Session
from benchmarks.build_heldout import OUTPUT, verify


def percentile(values, quantile):
    return sorted(values)[math.ceil(quantile * len(values)) - 1]


def metrics(counts):
    tp, tn, fp, fn = (counts[key] for key in ("tp", "tn", "fp", "fn"))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        **counts,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall)
        if precision + recall else 0.0,
        "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
        "false_negative_rate": fn / (fn + tp) if fn + tp else 0.0,
    }


def evaluate(path=OUTPUT):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    verify(rows)
    if any(row.get("language") not in {"en", "hi", "hinglish"} for row in rows):
        raise ValueError("Unexpected corpus language label")

    overall = defaultdict(int)
    by_language = defaultdict(lambda: defaultdict(int))
    by_category = defaultdict(lambda: defaultdict(int))
    latencies_ms = []
    max_history = max_evidence = 0
    tracemalloc.start()
    _, active_baseline = tracemalloc.get_traced_memory()
    active_peak_delta = 0

    for row in rows:
        session = Session(consent="active")
        for turn in row["turns"]:
            start = perf_counter_ns()
            session.process(session.turn + 1, turn["speaker"], turn["text"], set())
            latencies_ms.append((perf_counter_ns() - start) / 1e6)
            _, peak = tracemalloc.get_traced_memory()
            active_peak_delta = max(active_peak_delta, peak - active_baseline)
            tracemalloc.reset_peak()
        max_history = max(max_history, len(session.history))
        max_evidence = max(max_evidence, len(session.evidence))
        predicted = session.risk >= 40
        outcome = ("tp" if predicted else "fn") if row["expected_alert"] else (
            "fp" if predicted else "tn")
        overall[outcome] += 1
        by_language[row["language"]][outcome] += 1
        by_category[row["category"]][outcome] += 1
    tracemalloc.stop()

    counts = {key: overall[key] for key in ("tp", "tn", "fp", "fn")}
    return {
        "dataset": str(path.relative_to(Path.cwd())) if path.is_relative_to(Path.cwd())
        else path.name,
        "examples": len(rows),
        "provenance": (
            "Former 0.3 evaluation corpus, inspected for 0.4 development; generated "
            "without detector imports; labels are not independently validated."
        ),
        "prediction": "Final cumulative score >= 40; one result per conversation.",
        "confusion_matrix": {
            "actual_positive": {"predicted_positive": counts["tp"],
                                "predicted_negative": counts["fn"]},
            "actual_negative": {"predicted_positive": counts["fp"],
                                "predicted_negative": counts["tn"]},
        },
        "overall": metrics(counts),
        "by_language": {
            key: metrics({name: values[name] for name in ("tp", "tn", "fp", "fn")})
            for key, values in sorted(by_language.items())
        },
        "by_category": {
            key: metrics({name: values[name] for name in ("tp", "tn", "fp", "fn")})
            for key, values in sorted(by_category.items())
        },
        "turn_latency_ms": {
            "samples": len(latencies_ms),
            "median": median(latencies_ms),
            "p95": percentile(latencies_ms, 0.95),
        },
        "memory": {
            "active_detection_peak_traced_delta_mib": active_peak_delta / 1048576,
            "evaluation_process_peak_rss_mib": resource.getrusage(
                resource.RUSAGE_SELF).ru_maxrss / 1024,
            "max_session_history_turns": max_history,
            "max_session_evidence_items": max_evidence,
        },
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
