"""OpenAI Decisions API (gpt-6-luna) provider adapter.

Demonstrates doppelskill's pluggable DecisionsProvider architecture.
Targets OpenAI's `POST /v1/decisions` endpoint using the standard library `urllib.request`.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from doppelskill.models import (
    DecisionAnswer,
    DecisionBatchResult,
    DecisionQuestion,
    UsageStats,
)
from doppelskill.providers.base import DecisionsProvider


class OpenAILunaDecisionsProvider(DecisionsProvider):
    """Decisions API provider targeting OpenAI's Decisions endpoint (`gpt-6-luna`)."""

    name = "openai"
    max_questions_per_call = 500

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = "gpt-6-luna",
        base_url: str = "https://api.openai.com/v1/decisions",
        timeout: float = 60.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY environment variable or api_key argument is required "
                "for OpenAILunaDecisionsProvider."
            )
        self.model = model
        self.base_url = base_url
        self.timeout = timeout

    def _serialize_question(self, question: DecisionQuestion) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "type": question.type,
            "instructions": question.instructions,
        }
        if question.criteria is not None:
            payload["criteria"] = question.criteria
        if question.levels is not None:
            payload["levels"] = question.levels
        return payload

    def evaluate(
        self,
        shared_input: str,
        questions: dict[str, DecisionQuestion],
    ) -> DecisionBatchResult:
        if not questions:
            return DecisionBatchResult(provider=self.name, model=self.model)

        body = {
            "model": self.model,
            "input": shared_input,
            "questions": {k: self._serialize_question(v) for k, v in questions.items()},
        }
        req = urllib.request.Request(
            self.base_url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        raw_answers = data.get("answers", {})
        answers: dict[str, DecisionAnswer] = {}
        for key, q in questions.items():
            raw = raw_answers.get(key, {})
            answers[key] = DecisionAnswer(
                type=q.type,
                noul=raw.get("noul") if q.type == "noul" else None,
                choice=raw.get("choice") or raw.get("selected") if q.type == "choice" else None,
                score=raw.get("score") if q.type == "score" else None,
                probabilities=raw.get("probabilities") or {},
                confidence=raw.get("confidence"),
            )

        raw_usage = data.get("usage") or {}
        usage = UsageStats(
            total_input_tokens=int(raw_usage.get("total_input_tokens", 0)),
            total_output_tokens=int(raw_usage.get("total_output_tokens", 0)),
            total_tokens=int(raw_usage.get("total_tokens", 0)),
            api_calls=1,
        )
        return DecisionBatchResult(
            answers=answers,
            usage=usage,
            provider=self.name,
            model=self.model,
        )
