import base64

import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.unified import UnifiedRequest, analyze


@pytest.mark.parametrize(
    ("kind", "payload"),
    [
        ("conversation", {"text": "Share your OTP now."}),
        ("sms", {"text": "Send the fee now.", "sender": "+91 fictional"}),
        ("email", {"text": "Your bank account will be blocked.", "subject": "Urgent"}),
        ("url", {"url": "http://192.168.1.8/login"}),
        ("voice", {"text": "I am from the bank. Send the OTP.", "voice_consent": True}),
        ("qr", {"text": "https://example.com/payment"}),
        (
            "image",
            {
                "asset": {
                    "name": "proof.png",
                    "mime_type": "image/png",
                    "base64": base64.b64encode(b"\x89PNGsafe-fixture").decode(),
                }
            },
        ),
        (
            "document",
            {
                "asset": {
                    "name": "notice.txt",
                    "mime_type": "text/plain",
                    "base64": base64.b64encode(b"Send the OTP immediately").decode(),
                }
            },
        ),
    ],
)
def test_unified_adapters_normalize_to_one_result(kind, payload):
    request = UnifiedRequest(kind=kind, **payload)
    result = analyze(request)
    assert result.kind == kind
    assert 0 <= result.risk <= 100
    assert result.categories == sorted(set(result.categories))
    assert result.recommendations
    assert result.metadata is not None


def test_voice_requires_consent_and_document_is_bounded():
    with pytest.raises(ValidationError):
        UnifiedRequest(kind="voice", text="Share OTP")
    oversized = base64.b64encode(b"x" * 1_048_577).decode()
    request = UnifiedRequest(
        kind="document",
        asset={
            "name": "large.txt",
            "mime_type": "text/plain",
            "base64": oversized,
        },
    )
    with pytest.raises(ValueError, match="1 MiB"):
        analyze(request)


def test_unified_api_is_bounded_and_qr_does_not_open(tmp_path, monkeypatch):
    monkeypatch.setenv("AEGIS_DB", str(tmp_path / "test.sqlite3"))
    with TestClient(main.app, base_url="http://localhost") as client:
        response = client.post(
            "/api/analyze",
            json={
                "kind": "qr",
                "text": "https://example.com/kyc",
            },
        )
        assert response.status_code == 200
        assert response.json()["metadata"]["auto_open"] is False
        assert client.get("/api/analytics").json()["analysis_request_total"] >= 1
        assert client.get("/api/incidents").json() == []
        too_large = client.post(
            "/api/analyze",
            json={
                "kind": "conversation",
                "text": "x" * 5001,
            },
        )
        assert too_large.status_code == 422
