"""Hardened Reality-Scam-Intercept protocol adapter.

This module adapts reviewed RSI concepts to AEGIS. It does not execute mobile
model tools, expose microphone access outside the browser, or change policy.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RSI_MAX_ROOM_LENGTH = 80
RSI_MAX_SIGNAL_BYTES = 16_384
RSI_MAX_PEERS = 2


class RSISignal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["offer", "answer", "ice-candidate", "peer-info"]
    sdp: str | None = Field(default=None, max_length=8_000)
    candidate: dict[str, str | int | None] | None = None
    description: str | None = Field(default=None, max_length=120)


class RSIDeferral(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    answer: Literal["safe", "scam", "uncertain"]


class RSITakeover(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    approved: bool


@dataclass
class RSIRoomPeer:
    websocket: object
    actor: str
    role: Literal["sender", "receiver"]
    joined_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class RSIRoom:
    room_id: str
    peers: dict[Literal["sender", "receiver"], RSIRoomPeer] = field(
        default_factory=dict
    )
    messages: deque = field(default_factory=lambda: deque(maxlen=64))


def tactic_names(evidence: dict, text: str = "") -> list[str]:
    names = []
    lowered = text.lower()
    if evidence.keys() & {"identity", "impersonation", "claimed_authority"} or any(
        term in lowered for term in ("cbi", "police", "official", "bank", "rbi", "inspector")
    ):
        names.append("authority impersonation")
    if evidence.keys() & {"threat", "coercion"} or any(
        term in lowered for term in ("warrant", "arrest", "digital arrest")
    ):
        names.append("coercion")
    if evidence.keys() & {"urgency", "pressure"} or any(
        term in lowered for term in ("now", "immediately", "thirty minutes")
    ):
        names.append("manufactured urgency")
    if evidence.keys() & {"secrecy", "isolation"} or any(
        term in lowered for term in ("do not tell", "don't tell", "disconnect", "secret")
    ):
        names.append("isolation")
    if evidence.keys() & {"bank_otp", "pin_cvv", "password", "personal"} or any(
        term in lowered for term in ("otp", "pin", "password", "account number")
    ):
        names.append("credential extraction")
    if evidence.keys() & {"payment", "financial"} or any(
        term in lowered for term in ("transfer", "upi", "pay", "fund", "payment")
    ):
        names.append("financial demand")
    if evidence.keys() & {"link", "screen", "screen_access"} or any(
        term in lowered for term in ("link", "screen", "remote", "download")
    ):
        names.append("device or link access")
    for category in evidence:
        pass
    if names:
        return sorted(set(names))[:8]
    # Preserve evidence-only behavior for category names not covered above.
    for category in evidence:
        if category in {"identity", "impersonation", "claimed_authority"}:
            names.append("authority impersonation")
        elif category in {"threat", "coercion"}:
            names.append("coercion")
        elif category in {"urgency", "pressure"}:
            names.append("manufactured urgency")
        elif category in {"secrecy", "isolation"}:
            names.append("isolation")
        elif category in {"bank_otp", "pin_cvv", "password", "personal"}:
            names.append("credential extraction")
        elif category in {"payment", "financial"}:
            names.append("financial demand")
        elif category in {"link", "screen", "screen_access"}:
            names.append("device or link access")
    return sorted(set(names))[:8]


def scam_stage(evidence: dict, text: str = "") -> str:
    lowered = text.lower()
    has_authority = bool(
        evidence.keys() & {"identity", "impersonation", "claimed_authority"}
        or any(
            term in lowered
            for term in (
                "cbi",
                "police",
                "official",
                "bank",
                "rbi",
                "inspector",
                "department",
            )
        )
    )
    has_payment = bool(
        evidence.keys() & {"payment", "financial"}
        or any(
            term in lowered
            for term in ("transfer", "upi", "pay", "fund", "payment")
        )
    )
    has_extraction = bool(
        evidence.keys()
        & {"bank_otp", "pin_cvv", "password", "personal", "screen", "screen_access"}
        or any(
            term in lowered
            for term in ("otp", "pin", "password", "account number", "aadhar", "aadhaar")
        )
    )
    has_isolation = bool(
        evidence.keys() & {"threat", "coercion", "secrecy"}
        or any(
            term in lowered
            for term in ("do not tell", "don't tell", "disconnect", "don't disconnect", "secret")
        )
    )
    has_fear = bool(
        evidence.keys() & {"urgency", "pressure"}
        or any(
            term in lowered
            for term in ("now", "immediately", "warrant", "arrest", "thirty minutes")
        )
    )
    if has_payment:
        return "payment"
    if has_extraction:
        return "extraction"
    if has_isolation:
        return "isolation"
    if has_fear:
        return "fear"
    if has_authority:
        return "authority"
    return "rapport"
