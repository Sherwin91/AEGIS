"""Unified, adapter-neutral scam observation and analysis."""
from __future__ import annotations

import base64
import binascii
import json
import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .detection import detect, detect_language
from .policy import CONFIG, classify

MAX_TEXT = 5000
MAX_ASSET_BYTES = 1_048_576

ScenarioKind = Literal[
    "conversation",
    "sms",
    "email",
    "url",
    "voice",
    "qr",
    "image",
    "document",
]


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    category: str = Field(min_length=1, max_length=64)
    severity: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    explanation: str = Field(min_length=1, max_length=500)
    message_reference: int | None = Field(default=None, ge=1)


class Asset(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(min_length=1, max_length=128)
    mime_type: str = Field(min_length=1, max_length=128)
    base64: str = Field(min_length=1, max_length=1_400_000)


class UnifiedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: ScenarioKind
    text: str = Field(default="", max_length=MAX_TEXT)
    sender: str = Field(default="", max_length=256)
    subject: str = Field(default="", max_length=256)
    url: str = Field(default="", max_length=2048)
    voice_consent: bool = False
    transcript_provider: Literal["none", "configured"] = "none"
    asset: Asset | None = None

    @model_validator(mode="after")
    def validate_kind_payload(self) -> "UnifiedRequest":
        if self.kind == "voice" and not self.voice_consent:
            raise ValueError("Voice analysis requires explicit consent")
        if self.kind == "url" and not self.url:
            raise ValueError("URL analysis requires a URL")
        if self.kind == "qr" and not self.text:
            raise ValueError("QR analysis requires decoded text")
        if self.kind in {"sms", "email", "conversation"} and not self.text:
            raise ValueError("Text analysis requires text")
        if self.kind == "voice" and not self.text:
            raise ValueError("Voice analysis requires a consented transcript")
        if self.kind in {"image", "document"} and self.asset is None:
            raise ValueError("This kind requires an uploaded asset")
        return self


class UnifiedAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: ScenarioKind
    language: Literal["en", "hi", "hinglish", "unknown"]
    risk: int = Field(ge=0, le=100)
    state: Literal[
        "SAFE",
        "MONITORING",
        "INSUFFICIENT_EVIDENCE",
        "SUSPICIOUS",
        "HIGH_RISK",
        "CRITICAL",
        "PROTECTION_UNAVAILABLE",
    ]
    evidence: list[Evidence] = Field(max_length=32)
    categories: list[str] = Field(max_length=32)
    uncertainty: Literal["low", "medium", "high"]
    recommendations: list[str] = Field(min_length=1, max_length=8)
    incident_eligible: bool
    provider_status: str
    metadata: dict[str, str | int | bool | None] = Field(max_length=32)


def _text_analysis(text: str) -> tuple[list[Evidence], str]:
    hits = detect(text)
    evidence = []
    for category, rule in hits.items():
        evidence.append(
            Evidence(
                category=category,
                severity=CONFIG["weights"].get(category, rule.weight),
                confidence=rule.confidence,
                explanation=rule.explanation,
            )
        )
    language = detect_language(text) if text else "unknown"
    return evidence, language


def _url_analysis(raw_url: str) -> list[Evidence]:
    evidence = []
    try:
        parsed = urlsplit(raw_url)
    except ValueError:
        return [
            Evidence(
                category="malformed_url",
                severity=35,
                confidence=0.7,
                explanation="The URL is malformed or could not be parsed safely.",
            )
        ]
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        evidence.append(
            Evidence(
                category="unsafe_url_scheme",
                severity=45,
                confidence=0.88,
                explanation="The destination does not use a recognized web scheme.",
            )
        )
    if re.search(r"^(?:10|127|169\.254|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.", parsed.hostname or ""):
        evidence.append(
            Evidence(
                category="private_network_url",
                severity=40,
                confidence=0.92,
                explanation="The URL targets a private or loopback network address.",
            )
        )
    if re.search(r"^(?:bit\.ly|tinyurl\.com|t\.co|is\.gd|cutt\.ly)$", parsed.hostname or "", re.I):
        evidence.append(
            Evidence(
                category="shortened_url",
                severity=25,
                confidence=0.66,
                explanation="The URL uses a shortening service that hides the destination.",
            )
        )
    if parsed.scheme == "http":
        evidence.append(
            Evidence(
                category="unencrypted_url",
                severity=20,
                confidence=0.62,
                explanation="The URL is not using HTTPS.",
            )
        )
    combined = raw_url.lower()
    if re.search(r"(?:login|verify|otp|pin|bank|kyc|payment|reward|prize)", combined):
        evidence.append(
            Evidence(
                category="credential_or_payment_url",
                severity=35,
                confidence=0.64,
                explanation="The URL contains wording commonly associated with credential or payment pages.",
            )
        )
    return evidence


def _asset_bytes(asset: Asset) -> bytes:
    try:
        value = base64.b64decode(asset.base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Uploaded asset is not valid base64") from exc
    if len(value) > MAX_ASSET_BYTES:
        raise ValueError("Uploaded asset exceeds the 1 MiB limit")
    return value


def analyze(request: UnifiedRequest) -> UnifiedAnalysis:
    evidence: list[Evidence] = []
    language: str = "unknown"
    metadata: dict[str, str | int | bool | None] = {}
    provider_status = "Offline deterministic"

    if request.kind in {"conversation", "sms", "email", "voice", "qr"}:
        text = request.text
        if request.kind == "sms" and request.sender:
            text = f"sender: {request.sender}\n{text}"
        if request.kind == "email" and (request.sender or request.subject):
            text = f"from: {request.sender}\nsubject: {request.subject}\n{text}"
        evidence, detected_language = _text_analysis(text)
        language = "unknown" if detected_language == "unknown" else detected_language
        if request.kind == "sms":
            metadata["sender_provided"] = bool(request.sender)
        if request.kind == "email":
            metadata["subject_provided"] = bool(request.subject)
        if request.kind == "voice":
            metadata["voice_consent"] = True
            metadata["transcript_provider"] = request.transcript_provider
            provider_status = (
                "Consent-gated transcript"
                if request.transcript_provider == "configured"
                else "Consented text transcript"
            )
        if request.kind == "qr":
            metadata["auto_open"] = False
            if re.search(r"https?://", text, re.I):
                evidence.extend(_url_analysis(text.strip()))
    elif request.kind == "url":
        evidence = _url_analysis(request.url)
        language = "unknown"
        metadata["url_opened"] = False
        metadata["network_lookup"] = False
    elif request.kind == "image":
        raw = _asset_bytes(request.asset)
        metadata["asset_size_bytes"] = len(raw)
        metadata["mime_type"] = request.asset.mime_type
        metadata["ocr_performed"] = False
        metadata["destination_opened"] = False
        if request.asset.mime_type not in {"image/png", "image/jpeg", "image/webp"}:
            evidence.append(
                Evidence(
                    category="unsupported_image_type",
                    severity=20,
                    confidence=0.76,
                    explanation="The image type is not in the reviewed PNG, JPEG or WebP allowlist.",
                )
            )
    elif request.kind == "document":
        raw = _asset_bytes(request.asset)
        metadata["asset_size_bytes"] = len(raw)
        metadata["mime_type"] = request.asset.mime_type
        metadata["safe_text_extracted"] = False
        allowed_text = {"text/plain", "application/json"}
        if request.asset.mime_type not in allowed_text:
            evidence.append(
                Evidence(
                    category="unsupported_document_type",
                    severity=20,
                    confidence=0.76,
                    explanation="Only bounded plain text and JSON documents are analyzed automatically.",
                )
            )
        else:
            try:
                text = raw.decode("utf-8")[:MAX_TEXT]
            except UnicodeDecodeError:
                evidence.append(
                    Evidence(
                        category="invalid_document_encoding",
                        severity=25,
                        confidence=0.82,
                        explanation="The document is not valid UTF-8 text.",
                    )
                )
            else:
                metadata["safe_text_extracted"] = True
                evidence, detected_language = _text_analysis(text)
                language = "unknown" if detected_language == "unknown" else detected_language

    risk = min(100, sum(item.severity for item in evidence))
    state = classify(risk)
    categories = sorted({item.category for item in evidence})
    if not evidence:
        uncertainty = "high"
    elif risk >= 60:
        uncertainty = "low"
    else:
        uncertainty = "medium"

    recommendations = []
    if risk >= 60:
        recommendations.append("Pause before sharing information or making a payment.")
    if categories:
        recommendations.append("Verify the request through an independently selected official channel.")
    recommendations.append("Do not open untrusted links or execute downloaded instructions.")
    if not recommendations:
        recommendations = ["No verified threat evidence; continue with normal caution."]

    return UnifiedAnalysis(
        kind=request.kind,
        language=language,
        risk=risk,
        state=state,
        evidence=evidence,
        categories=categories,
        uncertainty=uncertainty,
        recommendations=recommendations[:8],
        incident_eligible=bool(evidence) and risk >= 40,
        provider_status=provider_status,
        metadata=metadata,
    )
