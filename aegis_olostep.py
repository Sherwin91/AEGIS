"""Owner-controlled Olostep refresh and offline public-advisory access.

Run ``python3 aegis_olostep.py test`` for the offline cache check.
Paid refreshes are explicit CLI operations and require two spend gates.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

CACHE = Path(__file__).with_name("olostep_cache.json")
SIGNALS = {
    "upi_pin_request": "npci-upi-faq",
    "delivery_link": "india-post-fraud-alert",
}


def _service(path: Path | None = None) -> IntelligenceService:
    from backend.app.intelligence import IntelligenceService

    if path is not None:
        return IntelligenceService(path)
    return IntelligenceService.for_profile(os.getenv("AEGIS_PROFILE", "development"))


def guidance(signal: str, path: Path = CACHE) -> dict | None:
    """Compatibility lookup that serves only curated or owner-approved cards."""
    source_id = SIGNALS.get(signal)
    if source_id is None:
        return None
    seed_path = Path(__file__).resolve().parent / "backend/app/advisory_seed.json"
    try:
        cards = json.loads(seed_path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    now = datetime.now(timezone.utc)
    for card in cards:
        if card.get("source_id") != source_id:
            continue
        try:
            valid_until = datetime.fromisoformat(card["valid_until"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError):
            continue
        if valid_until <= now:
            continue
        return {
            "source": card["source_name"],
            "url": card["source_url"],
            "checked_at": card["retrieved_at"],
            "guidance": card["guidance"],
            "provider": "Olostep advisory cache",
            "category": card["category"],
            "review_status": card["review_status"],
        }
    return None


def test() -> None:
    seed_path = Path(__file__).resolve().parent / "backend/app/advisory_seed.json"
    cards = json.loads(seed_path.read_text())
    assert len(cards) == 5
    assert all(
        row["review_status"] in {"curated_seed", "owner_approved"}
        for row in cards
    )
    assert all(row["source_url"].startswith("https://") for row in cards)
    assert guidance("upi_pin_request") is not None
    assert guidance("delivery_link") is not None
    assert guidance("unknown") is None
    print("Offline curated advisory cache check passed.")


def _refresh(args: argparse.Namespace) -> int:
    from backend.app.intelligence import OlostepClient, SOURCES

    if os.getenv("OLOSTEP_ALLOW_CREDIT_SPEND", "").lower() != "true":
        raise PermissionError("Set OLOSTEP_ALLOW_CREDIT_SPEND=true to authorize refresh")
    configured_budget = int(os.getenv("OLOSTEP_MAX_CREDITS_PER_REFRESH", "0"))
    if not 1 <= args.max_credits <= configured_budget:
        raise PermissionError("CLI budget exceeds or lacks the configured owner budget")
    if not args.authorize_spend:
        raise PermissionError("Pass --authorize-spend to confirm this paid refresh")
    api_key = os.getenv("OLOSTEP_API_KEY", "").strip()
    if not api_key:
        raise PermissionError("OLOSTEP_API_KEY is required in this owner shell")
    service = _service()
    pending = service.refresh(
        OlostepClient(api_key),
        owner_authorized=True,
        credit_budget=args.max_credits,
    )
    print(
        json.dumps(
            {
                "status": service.snapshot()["provider_status"],
                "request_count": service.status.request_count,
                "estimated_credits": service.status.estimated_credits,
                "observed_credit_use": service.status.observed_credit_use,
                "credit_balance": service.status.credit_balance,
                "pending_review": [
                    {
                        "advisory_id": item.advisory_id,
                        "source": item.source_name,
                        "title": item.title,
                    }
                    for item in pending
                ],
            },
            indent=2,
        )
    )
    return 0 if pending else 1


def _approve(args: argparse.Namespace) -> int:
    service = _service()
    candidate = next(
        (item for item in service.pending() if item.advisory_id == args.candidate),
        None,
    )
    if candidate is None:
        raise ValueError("Pending advisory not found")
    print(f"Source: {candidate.source_name} — {candidate.source_url}")
    print(f"Category: {candidate.category}")
    print(f"Title: {candidate.title}")
    print(f"Extracted guidance: {candidate.guidance}")
    confirmation = input(f"Type APPROVE {candidate.advisory_id} after reviewing: ")
    if confirmation != f"APPROVE {candidate.advisory_id}":
        print("Approval cancelled.", file=sys.stderr)
        return 1
    published = service.approve(candidate.advisory_id, owner_confirmed=True)
    print(f"Published {published.advisory_id}; review time recorded.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("test", help="check the offline curated advisory cache")
    refresh = commands.add_parser("refresh", help="paid owner-authorized public-source refresh")
    refresh.add_argument("--authorize-spend", action="store_true")
    refresh.add_argument("--max-credits", type=int, required=True)
    approve = commands.add_parser("approve", help="review and publish one pending advisory")
    approve.add_argument("candidate")
    args = parser.parse_args()
    try:
        if args.command == "test":
            test()
            return 0
        if args.command == "refresh":
            return _refresh(args)
        return _approve(args)
    except (OSError, PermissionError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
