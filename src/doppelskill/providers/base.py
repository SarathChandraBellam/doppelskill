"""Abstract base interface for Decisions API providers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from doppelskill.models import DecisionBatchResult, DecisionQuestion


class DecisionsProvider(ABC):
    """Pluggable interface for Decisions API backends.

    Implementations evaluate a batch of typed closed-set questions (`noul`,
    `choice`, `score`) against a shared input context in a single forward pass
    (or automatically chunked passes when exceeding provider batch limits).
    """

    name: str
    model: str
    max_questions_per_call: int = 1000

    @abstractmethod
    def evaluate(
        self,
        shared_input: str,
        questions: dict[str, DecisionQuestion],
    ) -> DecisionBatchResult:
        """Evaluate typed questions against a shared input text."""
