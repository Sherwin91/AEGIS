"""Evidence-bound display advice. Provider output has no action authority."""
import asyncio
import os
from time import monotonic
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

HINTS = {"verify":"Verify through an independently selected channel.", "review":"Review the evidence before continuing."}


class Advice(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)
    session_id: str = Field(min_length=32, max_length=32)
    message: int = Field(ge=1)
    category: str = Field(max_length=64)
    speaker: Literal["caller"]
    action: Literal["DISPLAY_HINT"]
    hint: Literal["verify", "review"]
    confidence: float = Field(ge=0, le=1)


class AdvisoryEngine:
    def __init__(self):
        self.provider = None
        self.calls = 0
        self.failures = 0
        self.open_until = 0.0
        self.busy = False
        self.timeout = float(os.getenv("AEGIS_ADVICE_TIMEOUT", "0.3"))
        if not 0.01 <= self.timeout <= 2:
            raise ValueError("Invalid advisory timeout")

    @property
    def status(self):
        if self.provider is None:
            return "Offline"
        if monotonic() < self.open_until:
            return "Circuit open"
        return "Degraded" if self.failures else "Configured"

    async def advise(self, session, current):
        if self.provider is None or self.busy or monotonic() < self.open_until or session.consent != "active":
            return
        refs = tuple((e["message"],e["category"],e["speaker"]) for e in session.evidence.values()
                     if e["verification"]=="rule_matched")
        if not refs:
            return
        self.busy = True
        try:
            self.calls += 1
            async with asyncio.timeout(self.timeout):
                data = await self.provider.suggest({"session_id":session.id, "evidence":refs, "state":session.state})
            result = Advice.model_validate(data)
            if result.session_id != session.id or (result.message,result.category,result.speaker) not in refs:
                raise ValueError("Unsupported evidence")
            if current() is session and session.consent == "active":
                session.hint = HINTS[result.hint]
            self.failures = 0
        except Exception:
            self.failures += 1
            if self.failures >= 3:
                self.open_until = monotonic() + 30
        finally:
            self.busy = False
