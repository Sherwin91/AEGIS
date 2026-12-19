from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4
import re
from . import classifier
from .context import Context, REQUESTED, PRESSURE, verified_rule
from .advice import HINTS
from .detection import detect, detect_language
from .policy import CONFIG, classify, decide
from .rsi import scam_stage, tactic_names


class Conflict(ValueError):
    pass


TRANSITIONS = {"pending": {"active", "withdrawn"}, "active": {
    "paused", "withdrawn"}, "paused": {"active", "withdrawn"}, "withdrawn": set()}


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid4().hex)
    caller: str = field(default_factory=lambda: "Caller-" + uuid4().hex[:6])
    order: str = "DEMO-42"
    consent: str = "pending"
    turn: int = 0
    risk: int = 0
    peak: int = 0
    state: str = "INSUFFICIENT_EVIDENCE"
    history: list = field(default_factory=list)
    evidence: dict = field(default_factory=dict)
    first_warning: int | None = None
    last_warning: int = -100
    actions: dict = field(default_factory=dict)
    hint: str | None = None
    delivery_context: bool = False
    classifier_estimate: float | None = None
    context: Context = field(default_factory=Context)
    semantic_consent: bool = False
    semantic_generation: int = 0
    semantic_status: str = "disabled"
    semantic_assessment: dict | None = None
    semantic_shadow: dict | None = None
    rsi_room: str | None = None
    rsi_stage: str = "rapport"
    rsi_tactics: list = field(default_factory=list)
    rsi_reason: str = "Awaiting caller evidence."
    rsi_confidence: str = "uncertain"
    rsi_action: str = "CONTINUE_MONITORING"
    rsi_takeover_status: str = "not_available"
    rsi_transcript: list = field(default_factory=list)

    def transition(self, target):
        if target not in TRANSITIONS[self.consent]:
            raise Conflict("Invalid consent transition")
        self.consent = target
        self.context.pending_bank_code = None
        self.semantic_generation += 1
        if target != "active":
            self.semantic_consent = False
            self.semantic_status = "disabled"
            self.semantic_assessment = None
            self.semantic_shadow = None
            self.rsi_room = None
            self.rsi_takeover_status = "not_available"

    def process(self, number, speaker, text, safe_lines):
        if self.consent != "active":
            raise Conflict("Active monitoring consent required")
        if number != self.turn + 1:
            raise Conflict("Turn already processed or out of order")
        self.turn = number
        old = self.risk
        if speaker == "caller":
            hits = detect(text)
            support = self.context.assess(text, number, hits)
            language = detect_language(text)
            self.rsi_stage = scam_stage(hits, text)
            self.rsi_tactics = tactic_names(hits, text)
            if hits:
                self.rsi_reason = " ".join(
                    dict.fromkeys(
                        rule.explanation
                        for rule in hits.values()
                        if getattr(rule, "explanation", None)
                    )
                )[:500]
            elif self.rsi_reason == "Awaiting caller evidence.":
                self.rsi_confidence = "uncertain"
            new_categories = hits.keys() - self.evidence.keys()
            for key, rule in hits.items():
                if not verified_rule(key, rule, speaker, number, self.turn):
                    continue
                weight = CONFIG["weights"].get(key, rule.weight)
                self.evidence.setdefault(key, dict(id=key, category=key, severity=weight, message=number,
                                                   speaker=speaker, explanation=rule.explanation, recommended_action="Verify independently",
                                                   verification="uncertain" if key == "uncertain" else "rule_matched",
                                                   confidence=rule.confidence, language=language))
            if support and self.evidence["bank_otp"]["message"] == number:
                self.evidence["bank_otp"]["antecedent_message"] = support
            if self.delivery_context and new_categories & {"bank_otp", "payment", "financial", "password", "pin_cvv"}:
                self.evidence.setdefault("purpose_change", dict(id="purpose_change", category="purpose_change", severity=15,
                                                                message=number, speaker=speaker, explanation="A delivery discussion shifted to money or credentials.",
                                                                recommended_action="Pause and verify", verification="rule_matched",
                                                                confidence=0.78, language=language))
            if self.context.current_purpose == "delivery":
                self.delivery_context = True
            if not hits and re.search(r"\b(?:only the delivery window|just the delivery time)\b", text, re.I):
                self.evidence.pop("uncertain", None)
        self.risk = min(100, sum(e["severity"]
                                 for e in self.evidence.values()))
        self.peak = max(self.peak, self.risk)
        self.state = classify(self.risk)
        if speaker == "caller":
            if self.risk >= CONFIG["thresholds"]["CRITICAL"]:
                self.rsi_confidence = "high"
                self.rsi_action = "URGENT_ALERT"
            elif self.risk >= CONFIG["thresholds"]["HIGH_RISK"]:
                self.rsi_confidence = "medium"
                self.rsi_action = "URGENT_ALERT"
            elif hits:
                self.rsi_confidence = "medium"
                self.rsi_action = "SOFT_WARNING"
            else:
                self.rsi_confidence = "uncertain"
                self.rsi_action = "CONTINUE_MONITORING"
        if self.state == "SAFE" and text not in safe_lines:
            self.state = "INSUFFICIENT_EVIDENCE"
        # At elevated risk, free-form replies require review, including
        # unlabelled secrets.
        sensitive = text not in safe_lines and (self.risk >= CONFIG["thresholds"]["HIGH_RISK"] or
                                                re.search(r"\d{3}|password|\botp\b|\bcvv\b|\bpin\b|@", text, re.I))
        actions = decide(self.state, speaker, sensitive, classify(
            old) != self.state or number - self.last_warning >= CONFIG["cooldown_turns"])
        if classifier.MODEL is not None:
            try:
                categories = {k for k,e in self.evidence.items() if e["verification"]=="rule_matched"}
                self.classifier_estimate = classifier.estimate(categories, classifier.MODEL)
            except (ArithmeticError, TypeError, ValueError, KeyError):
                self.classifier_estimate = None
        if speaker == "user":
            self.context.speaker_intent["user"] = "possible disclosure" if sensitive else "reply"
        self.hint = HINTS["verify"] if self.risk else None
        if any("WARNING" in a for a in actions):
            self.last_warning = number
            self.first_warning = self.first_warning or number
        for a in actions:
            self.actions.setdefault(a, number)
        self.history.append(dict(turn=number, speaker=speaker, text=text if text in safe_lines else "[Free-form text masked]",
                                 risk=self.risk, actions=actions, delivered="PAUSE_OUTGOING_MESSAGE" not in actions))
        self.history = self.history[-80:]

    def snapshot(self):
        from dataclasses import asdict
        result = asdict(self)
        result["context"].update(
            stage=("payment request" if "payment" in self.evidence else
                   "information request" if self.evidence.keys() & REQUESTED else
                   "pressure" if self.evidence.keys() & PRESSURE else "undetermined"),
            requested_categories=sorted(self.evidence.keys() & REQUESTED),
            manipulation_indicators=sorted(self.evidence.keys() & PRESSURE),
            verified_references={k:e["message"] for k,e in self.evidence.items() if e["verification"]=="rule_matched"},
            previous_interventions={k:v for k,v in self.actions.items() if k not in {"ALLOW","MONITOR"}},
            risk_trajectory=[h["risk"] for h in self.history[-8:]],
            uncertainty=self.state if self.state in {"INSUFFICIENT_EVIDENCE","PROTECTION_UNAVAILABLE"} else "heuristic",
        )
        return result

    def report(self):
        verified = [e for e in self.evidence.values(
        ) if e["verification"] == "rule_matched"]
        if not verified or self.consent != "active" or self.state == "PROTECTION_UNAVAILABLE":
            raise Conflict("Active consent and rule-matched evidence required")
        actions = decide(self.state, "user", False, False, incident=True)
        return dict(incident_id=uuid4().hex, session_id=self.id, timestamp=datetime.now(timezone.utc).isoformat(),
                    classification=self.state, peak_risk=self.peak, final_risk=self.risk, first_warning_turn=self.first_warning,
                    evidence=[{"category": e["category"],
                               "message":e["message"], **({"antecedent_message":e["antecedent_message"]}
                                 if "antecedent_message" in e else {})} for e in verified],
                    protective_actions=[a for a in self.actions if a not in {
                        "ALLOW", "MONITOR"}] + actions,
                    consent=self.consent, redaction="metadata only", explanation=" ".join(e["explanation"] for e in verified))
