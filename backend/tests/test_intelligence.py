import json
import os
import stat
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.intelligence import (
    ADVISORY_TTL_DAYS,
    ESTIMATED_LLM_EXTRACT_CREDITS,
    OLOSTEP_CREDITS_URL,
    OLOSTEP_SCRAPE_URL,
    SOURCES,
    IntelligenceService,
    OlostepClient,
)


def test_offline_seed_and_advisory_expiration(tmp_path):
    service = IntelligenceService(tmp_path / "state")
    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    cards = service.advisories(now)
    assert len(cards) == 5
    assert all(card.review_status == "curated_seed" for card in cards)
    assert all(card.source_url.startswith("https://") for card in cards)
    assert service.snapshot()["refresh_owner_controlled"] is True
    assert not (tmp_path / "state").exists()
    assert service.advisories(datetime(2028, 1, 1, tzinfo=timezone.utc)) == []


def test_source_allowlist_and_spend_authorization(tmp_path):
    service = IntelligenceService(tmp_path / "state")
    client = OlostepClient("test-key")
    with pytest.raises(PermissionError, match="authorization"):
        service.refresh(client, owner_authorized=False, credit_budget=50)
    with pytest.raises(ValueError, match="budget"):
        service.refresh(client, owner_authorized=True, credit_budget=49)
    from backend.app.intelligence import AdvisorySource

    with pytest.raises(ValueError, match="approved"):
        client.extract(
            AdvisorySource(
                "user-url",
                "Untrusted",
                "https://attacker.invalid",
                "phishing",
            )
        )
    assert client.request_count == 0


def test_olostep_refresh_extracts_only_allowlisted_urls_to_pending(tmp_path):
    credit_requests = 0
    scraped: list[str] = []

    def handler(request):
        nonlocal credit_requests
        if request.url == httpx.URL(OLOSTEP_CREDITS_URL):
            credit_requests += 1
            balance = 100 if credit_requests == 1 else 50
            return httpx.Response(
                200,
                json={
                    "credits": balance,
                    "allow_usage": True,
                    "breakdown": [],
                    "active_subscription": None,
                },
            )
        assert request.url == httpx.URL(OLOSTEP_SCRAPE_URL)
        body = json.loads(request.content)
        scraped.append(body["url_to_scrape"])
        source = next(item for item in SOURCES if item.url == body["url_to_scrape"])
        assert body["formats"] == ["json"]
        assert body["llm_extract"]["schema"]["additionalProperties"] is False
        content = {
            "title": f"Official {source.category} advisory",
            "category": source.category,
            "guidance": (
                f"Follow the official {source.category} guidance and verify requests "
                "through an independently trusted public service."
            ),
        }
        return httpx.Response(
            200,
            json={"result": {"json_content": json.dumps(content)}},
        )

    service = IntelligenceService(tmp_path / "private-state")
    client = OlostepClient(
        "test-key-not-a-secret",
        transport=httpx.MockTransport(handler),
    )
    pending = service.refresh(
        client,
        owner_authorized=True,
        credit_budget=len(SOURCES) * ESTIMATED_LLM_EXTRACT_CREDITS,
        now=datetime(2026, 12, 19, tzinfo=timezone.utc),
    )
    assert len(pending) == len(SOURCES)
    assert len(scraped) == len(SOURCES)
    assert set(scraped) == {source.url for source in SOURCES}
    assert client.request_count == len(SOURCES) + 2
    assert service.status.request_count == client.request_count
    assert service.status.estimated_credits == 50
    assert service.status.observed_credit_use == 50
    assert service.status.credit_balance == 50
    assert len(service.advisories()) == 5
    assert all(card.review_status == "pending_review" for card in service.pending())
    assert stat.S_IMODE((tmp_path / "private-state").stat().st_mode) == 0o700
    assert stat.S_IMODE(service.pending_path.stat().st_mode) == 0o600


def test_owner_approval_is_required_before_guidance_is_published(tmp_path):
    service = IntelligenceService(tmp_path / "state")
    from backend.app.intelligence import Advisory

    card = service.seed[0].model_copy(
        update={
            "advisory_id": "001122334455",
            "review_status": "pending_review",
            "reviewed_at": None,
        }
    )
    service._write_advisories(service.pending_path, [card])
    with pytest.raises(PermissionError, match="confirmation"):
        service.approve(card.advisory_id, owner_confirmed=False)
    approved = service.approve(card.advisory_id, owner_confirmed=True)
    assert approved.review_status == "owner_approved"
    assert approved.reviewed_at is not None
    assert card.advisory_id not in {item.advisory_id for item in service.pending()}
    assert service.snapshot()["published_count"] == 5
    assert all(item.review_status != "pending_review" for item in service.advisories())


def test_corrupt_cache_falls_back_to_curated_seed_and_reports_warning(tmp_path):
    service = IntelligenceService(tmp_path / "state")
    service.cache_dir.mkdir()
    service.approved_path.write_text('[{"untrusted":true}]')
    snapshot = service.snapshot()
    assert len(snapshot["advisories"]) == 5
    assert snapshot["provider_status"] == "Cache warning; curated seed available"
    assert snapshot["error_code"] == "approved_cache_invalid"


def test_local_dashboard_advisories_are_offline_and_metadata_only(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    with TestClient(main.app, base_url="http://localhost") as client:
        with pytest.MonkeyPatch.context() as patcher:
            patcher.setattr(
                main,
                "intelligence",
                IntelligenceService(tmp_path / "app-state"),
            )
            result = client.get("/api/intelligence")
        assert result.status_code == 200
        data = result.json()
        assert len(data["advisories"]) == 5
        assert data["request_count"] == 0
        assert data["refresh_owner_controlled"] is True
        assert all(
            card["review_status"] == "curated_seed"
            for card in data["advisories"]
        )


def test_stargazing_agent_uses_fixed_nasa_source_and_validates_result():
    import asyncio
    from backend.app.stargazing import StargazingAgent
    requested=[]
    def handler(request):
        body=json.loads(request.content)
        requested.append(body["url_to_scrape"])
        assert body["url_to_scrape"].startswith("https://science.nasa.gov/")
        return httpx.Response(200,json={"result":{"json_content":json.dumps({
            "source":"NASA Skywatching","topic":"meteor showers",
            "summary":"Check local darkness and weather before choosing a viewing site.",
            "viewing_safety":"Never view the Sun directly. Use safe equipment for solar events."
        })}})
    agent=StargazingAgent("test-only",transport=httpx.MockTransport(handler))
    result=asyncio.run(agent.research("NASA Skywatching","meteor showers"))
    assert result["source"]=="NASA Skywatching" and agent.calls==1
    assert requested==["https://science.nasa.gov/solar-system/skywatching/"]


def test_stargazing_rejects_arbitrary_urls_and_mismatched_output():
    import asyncio
    from backend.app.stargazing import StargazingAgent
    agent=StargazingAgent("test-only",transport=httpx.MockTransport(
        lambda request:httpx.Response(200,json={"result":{"json_content":"{}"}})))
    with pytest.raises(ValueError): asyncio.run(agent.research("https://attacker.invalid","night sky"))
    with pytest.raises(RuntimeError): asyncio.run(agent.research("NASA Skywatching","night sky"))
    assert agent.calls==1


def test_stargazing_offline_status_exposes_no_credentials():
    import os
    from backend.app.stargazing import status
    os.environ.pop("OLOSTEP_API_KEY",None)
    result=status()
    assert result["configured"] is False and "api_key" not in result
