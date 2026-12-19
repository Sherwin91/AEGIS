"""Future adapters return advice only. The offline controller needs no provider."""
from typing import Protocol, TypedDict


class Observation(TypedDict):
    session_id: str
    evidence: tuple[tuple[int, str, str], ...]
    state: str


class Suggestion(TypedDict):
    session_id: str
    message: int
    category: str
    speaker: str
    action: str
    hint: str
    confidence: float


class ReasoningProvider(Protocol):
    async def suggest(self, observation: Observation) -> Suggestion: ...


class Classifier(Protocol):
    def estimate(self, observation: Observation) -> float: ...


class EvidenceVerifier(Protocol):
    def verify(self, observation: Observation, category: str) -> bool: ...


class DecisionAdvisor(Protocol):
    def review(self, observation: Observation,
               suggestions: tuple[Suggestion, ...]) -> Suggestion: ...


class InterventionView(Protocol):
    def display(self, authorized_actions: tuple[str, ...]) -> None: ...


class MCPContextSource(Protocol):
    def describe(self, observation: Observation) -> Suggestion: ...
