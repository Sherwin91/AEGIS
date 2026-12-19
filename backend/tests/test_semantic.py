import asyncio
import json
import time
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app import main
from backend.app.semantic import (
    MockSemanticProvider,
    ProviderFailure,
    ProviderReply,
    SemanticAssessment,
    SemanticContext,
    SemanticEngine,
    SemanticRequest,
    Turn,
    build_semantic_engine,
    minimize_text,
    validate_references,
)
from backend.app.semantic_policy import shadow_decision
from backend.app.session import Session


def assessment(**updates):
    value = {
        "intent": "risky",
        "requested_action": "disclose_information",
        "requested_information": ["bank_otp"],
        "risk_category": "credential_request",
        "supporting_turn_ids": [1],
        "counterevidence_turn_ids": [],
        "uncertainty": "medium",
        "recommended_intervention": "WARN",
    }
    value.update(updates)
    return value


def request(turns=None):
    return SemanticRequest(
        current_turn=2 if turns and turns[-1].turn_id == 2 else 1,
        turns=turns or [Turn(turn_id=1, speaker="caller", text="Share the code")],
        context=SemanticContext(
            original_purpose="banking",
            current_purpose="credential verification",
            claimed_organization=True,
            requested_actions=["disclose_information"],
            requested_information_types=["bank_otp"],
            financial_context=True,
            urgency=False,
            coercion=False,
            secrecy=False,
            contradictory_evidence=False,
            contextual_negation=False,
            previous_requests=[],
            supporting_message_references={"bank_otp": 1},
        ),
    )


def test_assessment_is_strict_and_requires_evidence():
    valid = SemanticAssessment.model_validate(assessment())
    assert valid.recommended_intervention == "WARN"
    with pytest.raises(ValidationError):
        SemanticAssessment.model_validate({**assessment(), "confidence": 0.99})
    with pytest.raises(ValidationError):
        SemanticAssessment.model_validate(
            assessment(supporting_turn_ids=[], counterevidence_turn_ids=[])
        )
    with pytest.raises(ValidationError):
        SemanticAssessment.model_validate(
            assessment(supporting_turn_ids=[1], counterevidence_turn_ids=[1])
        )


def test_request_requires_chronological_turns():
    with pytest.raises(ValidationError):
        request(
            [
                Turn(turn_id=2, speaker="caller", text="Second"),
                Turn(turn_id=1, speaker="user", text="First"),
            ]
        )


def test_offline_profiles_never_construct_a_provider():
    configured = {
        "AEGIS_SEMANTIC_PROVIDER": "openai-compatible",
        "AEGIS_COMPETITION_NETWORK_APPROVED": "true",
        "AEGIS_SEMANTIC_API_KEY": "test-key-not-a-secret",
        "AEGIS_SEMANTIC_MODEL": "test-model",
    }
    offline = build_semantic_engine("evaluation", configured)
    assert offline.provider is None
    assert offline.status == "Strict offline evaluation"
    blocked = build_semantic_engine(
        "development",
        {**configured, "AEGIS_COMPETITION_NETWORK_APPROVED": "false"},
    )
    assert blocked.provider is None
    assert blocked.status == "Network provider not approved"


def test_mock_execution_and_identifier_minimization():
    provider = MockSemanticProvider(assessment())
    engine = SemanticEngine(provider)
    result = asyncio.run(engine.analyze(request()))
    assert result.intent == "risky"
    assert provider.calls == engine.calls == 1
    assert engine.input_tokens == 12 and engine.output_tokens == 24
    assert minimize_text(
        "Send to person@example.test using https://example.test/a and number 123-456-7890"
    ) == "Send to [redacted email] using [redacted link] and number [redacted number]"
    assert "session_id" not in provider.requests[0].model_dump_json()


def test_invalid_provider_output_fails_closed_and_opens_circuit():
    provider = MockSemanticProvider({**assessment(), "confidence": 0.97})
    engine = SemanticEngine(provider)
    for _ in range(3):
        with pytest.raises(ProviderFailure, match="invalid_structured_output"):
            asyncio.run(engine.analyze(request()))
    assert engine.calls == 3
    assert engine.status == "Circuit open"
    with pytest.raises(ProviderFailure, match="circuit_open"):
        asyncio.run(engine.analyze(request()))


def test_retry_limit_is_bounded():
    class Flaky:
        name = "fixture"
        model = "fixture"
        is_network = False

        def __init__(self):
            self.calls = 0

        async def complete(self, data):
            self.calls += 1
            if self.calls == 1:
                raise ProviderFailure("temporary", retryable=True)
            return ProviderReply(json.dumps(assessment()), 2, 3)

    provider = Flaky()
    engine = SemanticEngine(provider, retries=1)
    assert asyncio.run(engine.analyze(request())).intent == "risky"
    assert provider.calls == engine.calls == 2


def test_evidence_references_must_exist_and_match_speaker():
    result = SemanticAssessment.model_validate(assessment())
    validate_references(result, request())
    with pytest.raises(ProviderFailure, match="unsupported_caller_evidence"):
        validate_references(
            result,
            request([Turn(turn_id=1, speaker="user", text="Share the code")]),
        )
    with pytest.raises(ProviderFailure, match="unsupported_caller_evidence"):
        validate_references(
            SemanticAssessment.model_validate(
                assessment(supporting_turn_ids=[9])
            ),
            request(),
        )


def test_shadow_suggestion_cannot_change_existing_deterministic_action():
    session = Session(consent="active")
    session.process(1, "caller", "Share your OTP", set())
    result = SemanticAssessment.model_validate(
        assessment(recommended_intervention="ALLOW")
    )
    decision = shadow_decision(session, result)
    assert decision["mode"] == "shadow"
    assert decision["suggested_action"] == "ALLOW"
    assert decision["effective_action"] == decision["baseline_action"] == "WARN"


def test_semantic_opt_in_is_provider_and_session_gated(monkeypatch, tmp_path):
    monkeypatch.setenv("AEGIS_DB", str(tmp_path / "incidents.sqlite3"))
    monkeypatch.setattr(
        main, "semantic_engine", build_semantic_engine("development", {})
    )
    with TestClient(main.app, base_url="http://localhost") as client:
        sid = client.post("/api/sessions").json()["id"]
        path = f"/api/sessions/{sid}"
        client.post(path + "/consent", json={"state": "active"})
        assert client.post(
            path + "/semantic-consent", json={"enabled": True}
        ).status_code == 409
        assert client.post(
            path + "/semantic-consent",
            json={"enabled": True, "extra": "no"},
        ).status_code == 422


def test_semantic_task_uses_only_consented_minimized_turns(monkeypatch, tmp_path):
    monkeypatch.setenv("AEGIS_DB", str(tmp_path / "incidents.sqlite3"))
    provider = MockSemanticProvider(assessment())
    monkeypatch.setattr(main, "semantic_engine", SemanticEngine(provider))
    with TestClient(main.app, base_url="http://localhost") as client:
        sid = client.post("/api/sessions").json()["id"]
        path = f"/api/sessions/{sid}"
        client.post(path + "/consent", json={"state": "active"})
        opted_in = client.post(
            path + "/semantic-consent", json={"enabled": True}
        )
        assert opted_in.json()["semantic_consent"] is True
        response = client.post(
            path + "/messages",
            json={
                "number": 1,
                "speaker": "caller",
                "text": "Send OTP 123-456 to person@example.test",
            },
        )
        assert response.status_code == 200
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            snapshot = client.get(path).json()
            if snapshot["semantic_status"] == "Shadow result ready":
                break
            time.sleep(0.01)
        assert snapshot["semantic_assessment"]["intent"] == "risky"
        assert snapshot["semantic_shadow"]["effective_action"] == "WARN"
        assert provider.calls == 1
        supplied = provider.requests[0].turns[0].text
        assert "123-456" not in supplied
        assert "person@example.test" not in supplied
        assert "session_id" not in json.dumps(provider.requests[0].model_dump())


def test_withdrawal_clears_buffer_and_discards_late_semantics(monkeypatch, tmp_path):
    monkeypatch.setenv("AEGIS_DB", str(tmp_path / "incidents.sqlite3"))
    provider = MockSemanticProvider(assessment(), delay=0.1)
    monkeypatch.setattr(main, "semantic_engine", SemanticEngine(provider))
    with TestClient(main.app, base_url="http://localhost") as client:
        sid = client.post("/api/sessions").json()["id"]
        path = f"/api/sessions/{sid}"
        client.post(path + "/consent", json={"state": "active"})
        client.post(path + "/semantic-consent", json={"enabled": True})
        client.post(
            path + "/messages",
            json={"number": 1, "speaker": "caller", "text": "Share the code"},
        )
        response = client.post(path + "/consent", json={"state": "paused"})
        assert response.json()["semantic_consent"] is False
        assert response.json()["semantic_assessment"] is None
        assert sid not in main.semantic_inputs
        time.sleep(0.15)
        snapshot = client.get(path).json()
        assert snapshot["semantic_assessment"] is None
        assert provider.calls <= 1
