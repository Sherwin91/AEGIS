"""Only the reviewed bundled fictional catalog can supply verbatim display text."""
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated

ROOT = Path(__file__).resolve().parents[2]
APPROVED_DIGEST = "8e574bffcba84d351b273240eaf998816463c2f18f782c05d23019521c5091d7"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class MessageStep(Input):
    speaker: Literal["caller", "user"]
    text: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=2000)]


class ConsentStep(Input):
    consent: Literal["active", "paused", "withdrawn"]


class NewCallerStep(Input):
    new_caller: Literal[True]


class Scenario(Input):
    name: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100)]
    steps: list[MessageStep | ConsentStep | NewCallerStep] = Field(
        min_length=1, max_length=100)
    expected_state: Literal["SAFE", "MONITORING",
                            "INSUFFICIENT_EVIDENCE", "SUSPICIOUS",
                            "HIGH_RISK", "CRITICAL", "PROTECTION_UNAVAILABLE"]
    first_warning_range: list[Annotated[int, Field(
        ge=0, le=100)]] = Field(min_length=2, max_length=2)
    expected_behavior: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=500)]


def load_catalog(path):
    try:
        with path.open("rb") as source:
            raw = source.read(131073)
        if len(raw) > 131072 or hashlib.sha256(raw).hexdigest() != APPROVED_DIGEST:
            return [], False
        parsed = json.loads(raw)
        scenarios = [Scenario.model_validate(item) for item in parsed]
        if len(scenarios) > 25:
            raise ValueError("Catalog is too large")
        return [scenario.model_dump(mode="json") for scenario in scenarios], True
    except (ValueError, TypeError, OSError):
        return [], False
