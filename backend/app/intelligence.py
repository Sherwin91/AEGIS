"""Owner-refreshed, source-allowlisted public advisories."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

logger = logging.getLogger("aegis.intelligence")
OLOSTEP_SCRAPE_URL = "https://api.olostep.com/v1/scrapes"
OLOSTEP_CREDITS_URL = "https://api.olostep.com/user/credits/info"
MAX_RESPONSE_BYTES = 256_000
ESTIMATED_LLM_EXTRACT_CREDITS = 10
ADVISORY_TTL_DAYS = 90
CATEGORY = Literal[
    "upi_safety",
    "bank_fraud",
    "cyber_reporting",
    "phishing",
    "postal_delivery",
]


@dataclass(frozen=True)
class AdvisorySource:
    source_id: str
    name: str
    url: str
    category: str


SOURCES = (
    AdvisorySource(
        "npci-upi-faq",
        "National Payments Corporation of India",
        "https://www.npci.org.in/faqs/upi",
        "upi_safety",
    ),
    AdvisorySource(
        "rbi-cyber-fraud",
        "Reserve Bank of India",
        "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=53185",
        "bank_fraud",
    ),
    AdvisorySource(
        "cert-in-cyber-awareness",
        "Indian Computer Emergency Response Team",
        "https://www.cert-in.org.in/PDF/CSH_Booklet.pdf",
        "phishing",
    ),
    AdvisorySource(
        "india-post-fraud-alert",
        "Department of Posts, India",
        "https://www.indiapost.gov.in/",
        "postal_delivery",
    ),
    AdvisorySource(
        "national-cybercrime-portal",
        "National Cyber Crime Reporting Portal",
        "https://cybercrime.gov.in/",
        "cyber_reporting",
    ),
)
SOURCE_BY_ID = {source.source_id: source for source in SOURCES}
SOURCE_BY_URL = {source.url: source for source in SOURCES}


class Advisory(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    advisory_id: str = Field(pattern=r"^[a-f0-9]{12}$")
    source_id: str = Field(min_length=1, max_length=48)
    source_name: str = Field(min_length=1, max_length=120)
    source_url: str = Field(min_length=1, max_length=300)
    category: CATEGORY
    title: str = Field(min_length=4, max_length=120)
    guidance: str = Field(min_length=20, max_length=500)
    retrieved_at: datetime
    valid_until: datetime
    review_status: Literal["curated_seed", "pending_review", "owner_approved"]
    reviewed_at: datetime | None

    @model_validator(mode="after")
    def review_metadata_matches_status(self) -> "Advisory":
        if self.review_status == "pending_review" and self.reviewed_at is not None:
            raise ValueError("Pending advisory cannot have a review timestamp")
        if self.review_status != "pending_review" and self.reviewed_at is None:
            raise ValueError("Published advisory requires a review timestamp")
        return self


class RefreshStatus(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    provider_status: str = Field(max_length=80)
    last_refresh_at: datetime | None
    request_count: int = Field(ge=0)
    estimated_credits: int = Field(ge=0)
    observed_credit_use: int | None = Field(default=None, ge=0)
    credit_balance: int | None = Field(default=None, ge=0)
    pending_count: int = Field(ge=0)
    published_count: int = Field(ge=0)
    error_code: str | None = Field(default=None, max_length=80)


class CreditInfo(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    credits: int = Field(ge=0)
    allow_usage: bool


class ExtractedAdvisory(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    title: str = Field(min_length=4, max_length=120)
    category: CATEGORY
    guidance: str = Field(min_length=20, max_length=500)


class OlostepClient:
    """Minimal direct HTTP client; only preapproved source URLs are accepted."""

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 30,
    ):
        if not api_key.strip():
            raise ValueError("Olostep API key is required")
        if not 1 <= timeout <= 45:
            raise ValueError("Olostep timeout is outside the permitted range")
        self.api_key = api_key.strip()
        self.transport = transport
        self.timeout = timeout
        self.request_count = 0

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self.timeout,
            follow_redirects=False,
            trust_env=False,
            transport=self.transport,
        )

    def credits(self) -> CreditInfo:
        self.request_count += 1
        try:
            with self._client() as client:
                response = client.get(
                    OLOSTEP_CREDITS_URL,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("invalid_credit_response")
            return CreditInfo.model_validate(
                {
                    "credits": payload.get("credits"),
                    "allow_usage": payload.get("allow_usage"),
                }
            )
        except (httpx.HTTPError, ValidationError, ValueError, TypeError) as exc:
            raise RuntimeError("credit_check_failed") from exc

    def extract(self, source: AdvisorySource) -> ExtractedAdvisory:
        if SOURCE_BY_ID.get(source.source_id) != source:
            raise ValueError("Source is not approved")
        self.request_count += 1
        body = {
            "url_to_scrape": source.url,
            "formats": ["json"],
            "llm_extract": {
                "schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["title", "category", "guidance"],
                    "properties": {
                        "title": {"type": "string"},
                        "category": {
                            "type": "string",
                            "enum": [
                                "upi_safety",
                                "bank_fraud",
                                "cyber_reporting",
                                "phishing",
                                "postal_delivery",
                            ],
                        },
                        "guidance": {"type": "string"},
                    },
                }
            },
        }
        try:
            with self._client() as client:
                with client.stream(
                    "POST",
                    OLOSTEP_SCRAPE_URL,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=body,
                ) as response:
                    response.raise_for_status()
                    chunks: list[bytes] = []
                    size = 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > MAX_RESPONSE_BYTES:
                            raise ValueError("oversized_response")
                        chunks.append(chunk)
                    raw = b"".join(chunks)
            outer = json.loads(raw)
            content = outer["result"]["json_content"]
            extracted = json.loads(content) if isinstance(content, str) else content
            result = ExtractedAdvisory.model_validate(extracted)
            if result.category != source.category:
                raise ValueError("category_mismatch")
            return result
        except (httpx.HTTPError, KeyError, TypeError, json.JSONDecodeError, ValidationError, ValueError) as exc:
            raise RuntimeError("scrape_or_extraction_failed") from exc


class IntelligenceService:
    def __init__(
        self,
        cache_dir: Path,
        seed_path: Path | None = None,
    ):
        self.cache_dir = cache_dir
        self.seed_path = seed_path or Path(__file__).with_name("advisory_seed.json")
        self.seed = self._read_advisories(self.seed_path)
        self.approved_path = cache_dir / "approved.json"
        self.pending_path = cache_dir / "pending.json"
        self.status_path = cache_dir / "status.json"
        self.cache_error: str | None = None

    @classmethod
    def for_profile(cls, profile: str) -> "IntelligenceService":
        if profile not in {"development", "evaluation"}:
            raise ValueError("Unknown profile")
        state_home = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state"))
        return cls(state_home / "aegis" / profile / "intelligence")

    @property
    def status(self) -> RefreshStatus:
        status = self._read_status()
        if status:
            if self.cache_error:
                status = status.model_copy(
                    update={
                        "provider_status": "Cache warning; curated seed available",
                        "error_code": self.cache_error,
                    }
                )
            return status
        configured = bool(os.getenv("OLOSTEP_API_KEY", "").strip())
        return RefreshStatus(
            provider_status=(
                "Cache warning; curated seed available"
                if self.cache_error
                else "Configured; owner refresh only"
                if configured
                else "Offline/cache only"
            ),
            last_refresh_at=None,
            request_count=0,
            estimated_credits=0,
            observed_credit_use=None,
            credit_balance=None,
            pending_count=0,
            published_count=len(self.seed),
            error_code=self.cache_error,
        )

    def advisories(self, now: datetime | None = None) -> list[Advisory]:
        current = now or datetime.now(timezone.utc)
        try:
            cached = self._read_advisories(self.approved_path, missing_ok=True)
        except (OSError, ValidationError, ValueError):
            if self.cache_error != "approved_cache_invalid":
                logger.error("Advisory cache rejected (approved_cache_invalid)")
            self.cache_error = "approved_cache_invalid"
            cached = []
        selected = {card.source_id: card for card in self.seed}
        for card in cached:
            if card.review_status == "owner_approved":
                selected[card.source_id] = card
        return [
            card
            for card in selected.values()
            if card.valid_until > current
        ]

    def refresh(
        self,
        client: OlostepClient,
        *,
        owner_authorized: bool,
        credit_budget: int,
        now: datetime | None = None,
    ) -> list[Advisory]:
        if not owner_authorized:
            raise PermissionError("Explicit owner spend authorization required")
        if not 1 <= credit_budget <= 1000:
            raise ValueError("Credit budget must be between 1 and 1000")
        estimated = len(SOURCES) * ESTIMATED_LLM_EXTRACT_CREDITS
        if estimated > credit_budget:
            raise ValueError("Refresh exceeds configured credit budget")

        existing = self._read_advisories(self.pending_path, missing_ok=True)
        stamp = now or datetime.now(timezone.utc)
        before = client.credits()
        if not before.allow_usage or before.credits < estimated:
            raise RuntimeError("insufficient_credits_or_usage_disabled")

        pending: list[Advisory] = []
        errors: list[str] = []
        for source in SOURCES:
            try:
                extracted = client.extract(source)
                pending.append(
                    Advisory(
                        advisory_id=_advisory_id(source.source_id, extracted.title, stamp),
                        source_id=source.source_id,
                        source_name=source.name,
                        source_url=source.url,
                        category=extracted.category,
                        title=_safe_text(extracted.title, 120),
                        guidance=_safe_text(extracted.guidance, 500),
                        retrieved_at=stamp,
                        valid_until=stamp + timedelta(days=ADVISORY_TTL_DAYS),
                        review_status="pending_review",
                        reviewed_at=None,
                    )
                )
            except (RuntimeError, ValidationError, ValueError) as exc:
                errors.append(
                    exc.args[0]
                    if isinstance(exc, RuntimeError) and exc.args
                    else "invalid_advisory"
                )

        after = None
        try:
            after = client.credits()
        except RuntimeError:
            errors.append("post_refresh_credit_check_failed")

        merged = (existing + pending)[-50:]
        self._write_advisories(self.pending_path, merged)
        status = RefreshStatus(
            provider_status="Pending review" if pending else "Refresh failed",
            last_refresh_at=stamp,
            request_count=client.request_count,
            estimated_credits=estimated,
            observed_credit_use=(
                max(0, before.credits - after.credits) if after is not None else None
            ),
            credit_balance=after.credits if after is not None else before.credits,
            pending_count=len(merged),
            published_count=len(self.advisories(stamp)),
            error_code=";".join(errors)[:80] or None,
        )
        self._write_status(status)
        return pending

    def approve(self, advisory_id: str, *, owner_confirmed: bool) -> Advisory:
        if not owner_confirmed:
            raise PermissionError("Owner confirmation is required")
        pending = self._read_advisories(self.pending_path, missing_ok=True)
        candidate = next((item for item in pending if item.advisory_id == advisory_id), None)
        if candidate is None or candidate.review_status != "pending_review":
            raise ValueError("Pending advisory not found")
        source = SOURCE_BY_ID.get(candidate.source_id)
        if source is None or candidate.source_url != source.url:
            raise ValueError("Advisory source validation failed")
        approved = candidate.model_copy(
            update={
                "review_status": "owner_approved",
                "reviewed_at": datetime.now(timezone.utc),
            }
        )
        existing = self._read_advisories(self.approved_path, missing_ok=True)
        published = [card for card in existing if card.source_id != approved.source_id]
        published.append(approved)
        self._write_advisories(self.approved_path, published[-50:])
        remaining = [item for item in pending if item.advisory_id != advisory_id]
        self._write_advisories(self.pending_path, remaining)
        status = self.status
        self._write_status(
            status.model_copy(
                update={
                    "provider_status": "Owner-approved guidance available",
                    "pending_count": len(remaining),
                    "published_count": len(self.advisories()),
                }
            )
        )
        return approved

    def snapshot(self) -> dict:
        cards = self.advisories()
        status = self.status
        return {
            "provider_status": status.provider_status,
            "last_refresh_at": (
                status.last_refresh_at.isoformat() if status.last_refresh_at else None
            ),
            "request_count": status.request_count,
            "estimated_credits": status.estimated_credits,
            "observed_credit_use": status.observed_credit_use,
            "credit_balance": status.credit_balance,
            "pending_count": status.pending_count,
            "published_count": len(cards),
            "error_code": status.error_code,
            "refresh_owner_controlled": True,
            "advisories": [
                card.model_dump(mode="json") for card in cards
            ],
        }

    def pending(self) -> list[Advisory]:
        return self._read_advisories(self.pending_path, missing_ok=True)

    def _read_status(self) -> RefreshStatus | None:
        try:
            raw = self.status_path.read_bytes()
            if len(raw) > 16_384:
                raise ValueError("oversized_status")
            return RefreshStatus.model_validate_json(raw)
        except FileNotFoundError:
            return None
        except (OSError, ValidationError, ValueError):
            self.cache_error = "status_cache_invalid"
            logger.error("Advisory status rejected (status_cache_invalid)")
            return None

    @staticmethod
    def _read_advisories(path: Path, missing_ok: bool = False) -> list[Advisory]:
        try:
            raw = path.read_bytes()
            if len(raw) > 1_000_000:
                raise ValueError("oversized_advisory_cache")
            cards = TypeAdapter(list[Advisory]).validate_json(raw)
            for card in cards:
                source = SOURCE_BY_ID.get(card.source_id)
                if (
                    source is None
                    or card.source_name != source.name
                    or card.source_url != source.url
                    or card.category != source.category
                    or not _is_aware(card.retrieved_at)
                    or not _is_aware(card.valid_until)
                    or (card.reviewed_at is not None and not _is_aware(card.reviewed_at))
                ):
                    raise ValueError("advisory_source_validation_failed")
            return cards
        except FileNotFoundError:
            if missing_ok:
                return []
            raise

    def _write_advisories(self, path: Path, advisories: list[Advisory]) -> None:
        self._atomic_write(path, json.dumps(
            [item.model_dump(mode="json") for item in advisories],
            ensure_ascii=True,
            separators=(",", ":"),
        ).encode())

    def _write_status(self, status: RefreshStatus) -> None:
        self._atomic_write(
            self.status_path,
            json.dumps(status.model_dump(mode="json"), separators=(",", ":")).encode(),
        )

    def _atomic_write(self, path: Path, data: bytes) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.cache_dir, 0o700)
        fd, temp_path = tempfile.mkstemp(prefix=".aegis-", dir=self.cache_dir)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, path)
        except Exception:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
            raise


def _is_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


def _safe_text(value: str, limit: int) -> str:
    value = re.sub(r"<[^>]{0,200}>", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) > limit:
        value = value[:limit].rsplit(" ", 1)[0].strip()
    if not value:
        raise ValueError("empty_advisory_text")
    return value


def _advisory_id(source_id: str, title: str, stamp: datetime) -> str:
    digest = hashlib.sha256(
        f"{source_id}\0{title}\0{stamp.isoformat()}".encode()
    ).hexdigest()
    return digest[:12]
