import json
from pathlib import Path

CONFIG = json.loads(Path(__file__).with_name("config.json").read_text())
STATES = CONFIG["thresholds"]


def classify(score):
    return max((name for name in STATES if score >= STATES[name]), key=STATES.get)


def decide(state, speaker, sensitive, warn, incident=False):
    if incident:
        return ["GENERATE_INCIDENT"]
    if speaker == "user" and sensitive:
        return ["PAUSE_OUTGOING_MESSAGE", "REQUEST_USER_CONFIRMATION"]
    if state == "CRITICAL" and warn:
        return ["STRONG_WARNING", "RECOMMEND_END_SESSION"]
    if state == "HIGH_RISK" and warn:
        return ["STRONG_WARNING"]
    if state == "SUSPICIOUS" and warn:
        return ["SOFT_WARNING"]
    return ["ALLOW" if state == "SAFE" else "MONITOR"]


def validate_configuration(config):
    from .detection import RULES
    from pydantic import BaseModel, ConfigDict, Field
    from typing import Annotated

    class PolicySettings(BaseModel):
        model_config = ConfigDict(strict=True, extra="forbid")
        thresholds: dict[str, Annotated[int, Field(ge=0, le=100)]]
        weights: dict[str, Annotated[int, Field(ge=1, le=100)]]
        cooldown_turns: int = Field(ge=1, le=80)

    policy = PolicySettings.model_validate(config)
    names = ("SAFE","MONITORING","SUSPICIOUS","HIGH_RISK","CRITICAL")
    if set(names) != policy.thresholds.keys() or policy.thresholds["SAFE"] != 0:
        raise ValueError("Invalid threshold states")
    levels = [policy.thresholds[name] for name in names]
    if levels != sorted(set(levels)) or set(policy.weights) - {r.category for r in RULES}:
        raise ValueError("Invalid risk policy")


validate_configuration(CONFIG)
