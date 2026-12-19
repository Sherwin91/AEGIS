"""Shadow arbitration that cannot weaken the deterministic controller."""
from __future__ import annotations

from .semantic import SemanticAssessment


def baseline_action(session) -> str:
    if "PAUSE_OUTGOING_MESSAGE" in session.actions:
        return "PAUSE_DISCLOSURE"
    if any("WARNING" in action for action in session.actions):
        return "WARN"
    if session.state in {"INSUFFICIENT_EVIDENCE", "PROTECTION_UNAVAILABLE"}:
        return "INSUFFICIENT_EVIDENCE"
    if session.state == "SAFE":
        return "ALLOW"
    return "MONITOR"


def shadow_decision(session, assessment: SemanticAssessment) -> dict:
    baseline = baseline_action(session)
    return {
        "mode": "shadow",
        "baseline_action": baseline,
        "suggested_action": assessment.recommended_intervention,
        "effective_action": baseline,
        "supporting_turn_ids": assessment.supporting_turn_ids,
        "counterevidence_turn_ids": assessment.counterevidence_turn_ids,
        "safety_note": "Suggestion is not authoritative and does not authorize disclosure or action.",
    }
