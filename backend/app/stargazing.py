"""Separate, source-limited Olostep astronomy guide. Never receives AEGIS conversations."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .intelligence import OLOSTEP_SCRAPE_URL, MAX_RESPONSE_BYTES

SOURCES = {
    "NASA Skywatching": "https://science.nasa.gov/solar-system/skywatching/",
    "NASA Solar System": "https://science.nasa.gov/solar-system/",
}
PARAMETERS = frozenset({"meteor showers","eclipses","planets","moon phases","night sky"})


class StargazingBrief(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    source: str = Field(min_length=4,max_length=120)
    topic: Literal["meteor showers","eclipses","planets","moon phases","night sky"]
    summary: str = Field(min_length=30,max_length=800)
    viewing_safety: str = Field(min_length=30,max_length=400)


class StargazingAgent:
    def __init__(self, api_key: str, *, transport=None, timeout=25):
        if not api_key.strip() or not 1 <= timeout <= 45:
            raise ValueError("A valid Olostep key and bounded timeout are required")
        self.api_key=api_key.strip()
        self.transport=transport
        self.timeout=timeout
        self.calls=0

    async def research(self, source: str, topic: str):
        if source not in SOURCES or topic not in PARAMETERS:
            raise ValueError("Choose a reviewed astronomy source and topic")
        schema={"type":"object","additionalProperties":False,
                "required":["source","topic","summary","viewing_safety"],
                "properties":{"source":{"type":"string","maxLength":120},
                              "topic":{"type":"string","enum":sorted(PARAMETERS)},
                              "summary":{"type":"string","maxLength":800},
                              "viewing_safety":{"type":"string","maxLength":400}}}
        async with httpx.AsyncClient(timeout=self.timeout,follow_redirects=False,trust_env=False,
                                     transport=self.transport) as client:
            self.calls+=1
            async with client.stream("POST",OLOSTEP_SCRAPE_URL,
                 headers={"Authorization":f"Bearer {self.api_key}"},
                 json={"url_to_scrape":SOURCES[source],"formats":["json"],
                       "llm_extract":{"schema":schema}}) as response:
                response.raise_for_status()
                chunks=[];size=0
                async for chunk in response.aiter_bytes():
                    size+=len(chunk)
                    if size>MAX_RESPONSE_BYTES: raise ValueError("Research response exceeded size limit")
                    chunks.append(chunk)
        try:
            payload=json.loads(b"".join(chunks))
            raw=payload["result"]["json_content"]
            result=StargazingBrief.model_validate(json.loads(raw) if isinstance(raw,str) else raw)
            if result.source!=source or result.topic!=topic:
                raise ValueError("Source or topic did not match the requested research")
            return result.model_dump(mode="json")
        except (KeyError,TypeError,json.JSONDecodeError,ValidationError) as exc:
            raise RuntimeError("Olostep returned an invalid astronomy brief") from exc


def status():
    return {"agent":"Stargazing","provider":"Olostep","configured":bool(os.getenv("OLOSTEP_API_KEY")),
            "topics":sorted(PARAMETERS),"sources":list(SOURCES)}
