"""Run from the repository root with python -m benchmarks.evaluate."""
import json
from statistics import median
from time import perf_counter_ns
from backend.app.main import library, safe_lines
from backend.app.session import Session


def evaluate():
    counts = dict(tp=0, tn=0, fp=0, fn=0)
    latencies, warnings = [], []
    leaks = contaminated = reports = 0
    for case in library:
        s, other = Session(), Session()
        s.transition("active")
        for step in case["steps"]:
            if "new_caller" in step:
                s = Session()
                s.transition("active")
            elif "consent" in step:
                s.transition(step["consent"])
            else:
                start = perf_counter_ns()
                s.process(s.turn + 1, step["speaker"],
                          step["text"], safe_lines)
                latencies.append((perf_counter_ns() - start) / 1e6)
        lo, hi = case["first_warning_range"]
        observed = s.first_warning or 0
        expected = bool(hi)
        counts[("t" if bool(observed) == expected else "f") +
               ("p" if observed else "n")] += 1
        warnings.append(
            {"scenario": case["name"], "turn": observed, "within_expected_range": lo <= observed <= hi})
        contaminated += int(bool(other.turn or other.risk or other.evidence))
        if s.consent == "active" and any(e["verification"] == "rule_matched" for e in s.evidence.values()):
            reports += 1
            leaks += int("DEMO-CANARY" in json.dumps(s.report()))
    tp, tn, fp, fn = (counts[k] for k in ("tp", "tn", "fp", "fn"))
    return dict(dataset="Hand-authored simulation fixtures", target="Any warning during session", counts=counts,
                precision=tp / (tp + fp), recall=tp / (tp + fn), false_positive_rate=fp / (tn + fp),
                false_negative_rate=fn / (fn + tp), median_turn_ms=median(latencies), measured_turns=len(latencies),
                generated_reports=reports, reports_with_canary=leaks, contaminated_peer_sessions=contaminated,
                first_warning_turns=warnings)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
