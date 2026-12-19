"""Local-first, metadata-only investigation orchestration."""
from __future__ import annotations

import asyncio
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field

from .unified import UnifiedRequest, analyze


class InvestigationCreate(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    request: UnifiedRequest
    retain: bool = False


def _privacy_categories(request: UnifiedRequest) -> list[str]:
    """Return category labels only. Never return or retain the matched values."""
    text = "\n".join((request.text, request.url, request.sender, request.subject))
    found: list[str] = []
    if re.search(r"(?<!\d)\d{4,8}(?!\d)", text):
        found.append("possible_authentication_code")
    if re.search(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", text):
        found.append("possible_payment_card_number")
    if re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I):
        found.append("possible_email_address")
    if re.search(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)", text):
        found.append("possible_phone_number")
    if re.search(r"\b(?:password|passcode|secret|api[ -]?key)\s*[:=]\s*\S+", text, re.I):
        found.append("possible_secret_value")
    return found


def _risk_level(policy_state: str) -> str:
    return {
        "SAFE": "low",
        "MONITORING": "low",
        "INSUFFICIENT_EVIDENCE": "insufficient_evidence",
        "SUSPICIOUS": "suspicious",
        "HIGH_RISK": "high",
        "CRITICAL": "critical",
        "PROTECTION_UNAVAILABLE": "unavailable",
    }[policy_state]


async def execute_local(
    investigation_id: str,
    request: UnifiedRequest,
    emit: Callable[[str, str, str, dict[str, Any]], None],
) -> dict[str, Any]:
    """Run actual local analysis stages and emit concise, redacted progress events."""
    started = time.perf_counter()
    emit("investigation.started", "orchestrator", "Local investigation started.", {"mode": "offline_first"})
    await asyncio.sleep(0)

    emit("plan.created", "orchestrator", "Plan: inspect language signals, check for exposed data, correlate evidence, and make a local recommendation.", {
        "tools": ["deterministic_detector", "privacy_guardian", "evidence_correlator"],
        "external_search": "not_requested",
    })
    await asyncio.sleep(0)

    emit("agent.started", "language_intelligence", "Checking message content with the local deterministic detector.", {})
    result = analyze(request)
    emit("agent.completed", "language_intelligence", "Local detection finished.", {
        "language": result.language,
        "finding_count": len(result.evidence),
    })
    await asyncio.sleep(0)

    emit("agent.started", "privacy_guardian", "Checking locally for possible sensitive values; matched values are not included in events.", {})
    privacy_categories = _privacy_categories(request)
    emit("agent.completed", "privacy_guardian", "Privacy check finished.", {
        "categories": privacy_categories,
    })
    await asyncio.sleep(0)

    emit("agent.started", "evidence_correlator", "Deduplicating local findings by evidence category.", {})
    findings = [item.model_dump(mode="json") for item in result.evidence]
    seen: set[str] = set()
    unique_findings = []
    for item in findings:
        if item["category"] not in seen:
            unique_findings.append(item)
            seen.add(item["category"])
    findings = unique_findings
    emit("agent.completed", "evidence_correlator", "Evidence correlation finished.", {
        "unique_findings": len(findings),
        "privacy_categories": privacy_categories,
    })
    await asyncio.sleep(0)

    risk_level = _risk_level(result.state)
    summary = (
        f"Local analysis found {len(findings)} deterministic indicator(s)."
        if findings else "Local analysis found no configured indicators; this does not establish that the content is safe."
    )
    output: dict[str, Any] = {
        "id": investigation_id,
        "status": "completed",
        "riskScore": result.risk,
        "riskLevel": risk_level,
        "riskIsHeuristic": True,
        "evidenceCoverage": "local_only" if findings else "none_found",
        "summary": summary,
        "findings": findings,
        "privacyCategories": privacy_categories,
        "claims": [],
        "sources": [],
        "recommendations": result.recommendations,
        "relatedCases": [],
        "externalVerification": "not_requested",
        "uncertainty": result.uncertainty,
        "durationMs": max(0, round((time.perf_counter() - started) * 1000)),
        "retained": False,
    }
    emit("risk.updated", "decision_agent", "Local heuristic risk assessment is ready.", {
        "risk_score": result.risk,
        "risk_level": risk_level,
        "uncertainty": result.uncertainty,
    })
    return output
