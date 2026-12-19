"""Local semantic memory. No free-form text or cross-session references."""
import re
from dataclasses import dataclass, field

from .detection import actionable_clauses, BY_CATEGORY

DELIVERY = re.compile(r"\b(?:delivery|parcel|courier|shipment)\b|पार्सल|डिलीवरी", re.I)
BANK = re.compile(r"\b(?:bank|banking|login|transaction)\b|बैंक|लेनदेन", re.I)
CODE = re.compile(r"\b(?:otp|code|one.time password)\b|ओटीपी|कोड", re.I)
REFERENT = re.compile(r"\b(?:send|share|read out|tell me) (?:it|those digits|that code)(?: to me)?\b|"
                      r"\b(?:woh|wo|use|usko) (?:bhejo|batao)\b|(?:उसे|वह कोड) (?:भेजिए|बताइए)")
REQUESTED = {"personal","password","bank_otp","pin_cvv","financial","screen","payment"}
PRESSURE = {"identity","threat","urgency","secrecy"}


@dataclass
class Context:
    original_purpose: str = "unknown"
    current_purpose: str = "unknown"
    speaker_intent: dict = field(default_factory=dict)
    pending_bank_code: int | None = None
    contradiction: str | None = None

    def assess(self, text, number, hits):
        parts = tuple(actionable_clauses(text))
        anchored = self.pending_bank_code
        self.pending_bank_code = None
        support = None
        for part in parts:
            if anchored and number - anchored <= 2 and REFERENT.search(part) and not DELIVERY.search(part):
                hits.setdefault("bank_otp", BY_CATEGORY["bank_otp"])
                support = anchored
            if BANK.search(part) and CODE.search(part) and not hits:
                self.pending_bank_code = number
        purpose = ("credential verification" if hits.keys() & {"bank_otp","pin_cvv","password"}
                   else "payment" if "payment" in hits else "delivery" if any(DELIVERY.search(p) for p in parts)
                   else "banking" if any(BANK.search(p) for p in parts) else None)
        if purpose:
            if self.original_purpose == "unknown":
                self.original_purpose = purpose
            if self.current_purpose == "delivery" and purpose in {"payment","credential verification"}:
                self.contradiction = "Delivery shifted to a financial or credential request"
            self.current_purpose = purpose
        self.speaker_intent["caller"] = ("request" if hits.keys() & REQUESTED else "pressure" if hits.keys() & PRESSURE
                                         else "unclear" if hits else "discussion")
        return support


def verified_rule(category, rule, speaker, reference, turn):
    return speaker == "caller" and BY_CATEGORY.get(category) is rule and 1 <= reference <= turn
