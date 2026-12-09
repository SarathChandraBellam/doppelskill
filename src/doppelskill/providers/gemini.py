"""Gemini Decisions API provider powered by google-genai (gemini-decision-1)."""

from __future__ import annotations

import os
from typing import Any

from google import genai

from doppelskill.models import (
    DecisionAnswer,
    DecisionBatchResult,
    DecisionQuestion,
    UsageStats,
)
from doppelskill.providers.base import DecisionsProvider


class GeminiDecisionsProvider(DecisionsProvider):
    """Decisions API provider using Google's Gemini Decisions API (`gemini-decision-1`).

    Evaluates up to 1,000 typed closed-set questions (`noul`, `choice`, `score`)
    in a single forward pass over a shared input with zero output tokens billed.
    """

    name = "gemini"
    max_questions_per_call = 1000

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str = "gemini-decision-1",
        api_version: str = "v1beta",
        timeout: float | None = None,
        client: Any | None = None,
    ) -> None:
        self.model = model
        self.api_version = api_version
        self.timeout = timeout

        if client is not None:
            self._client = client
        else:
            resolved_key = (
                api_key
                or os.environ.get("GEMINI_API_KEY")
                or os.environ.get("GOOGLE_API_KEY")
            )
            if not resolved_key:
                raise ValueError(
                    "GEMINI_API_KEY (or GOOGLE_API_KEY) environment variable or api_key "
                    "argument is required for GeminiDecisionsProvider."
                )
            self._client = genai.Client(
                api_key=resolved_key,
                http_options={"api_version": api_version},
            )

    def _serialize_question(self, question: DecisionQuestion) -> dict[str, Any]:
        """Convert provider-agnostic DecisionQuestion to google-genai Decisions payload."""
        if question.type == "noul":
            return {
                "type": "noul",
                "instructions": question.instructions,
            }
        if question.type == "choice":
            if not question.criteria:
                raise ValueError("Choice question requires non-empty 'criteria'.")
            return {
                "type": "choice",
                "instructions": question.instructions,
                "criteria": question.criteria,
            }
        if question.type == "score":
            if not question.levels:
                raise ValueError("Score question requires non-empty 'levels'.")
            criteria_list = (
                list(question.levels.values())
                if isinstance(question.levels, dict)
                else list(question.levels)
            )
            return {
                "type": "score",
                "instructions": question.instructions,
                "criteria": criteria_list,
            }
        raise ValueError(f"Unsupported question type: {question.type}")

    def _parse_answer(self, question: DecisionQuestion, raw: Any) -> DecisionAnswer:
        """Normalize a google-genai decision answer into DecisionAnswer."""
        if raw is None:
            return DecisionAnswer(type=question.type)

        if isinstance(raw, dict):
            get_attr = raw.get
        else:
            get_attr = lambda field, default=None: getattr(raw, field, default)  # noqa: E731

        probs_raw = get_attr("probabilities", None) or {}
        probs = {str(k): float(v) for k, v in dict(probs_raw).items()}
        confidence = get_attr("confidence", None)

        return DecisionAnswer(
            type=question.type,
            noul=float(get_attr("noul")) if (question.type == "noul" and get_attr("noul") is not None) else None,
            choice=str(get_attr("choice")) if (question.type == "choice" and get_attr("choice") is not None) else None,
            score=float(get_attr("score")) if (question.type == "score" and get_attr("score") is not None) else None,
            probabilities=probs,
            confidence=float(confidence) if confidence is not None else None,
        )

    def _parse_usage(self, raw_usage: Any) -> UsageStats:
        if raw_usage is None:
            return UsageStats(api_calls=1)

        if isinstance(raw_usage, dict):
            get_attr = raw_usage.get
        else:
            get_attr = lambda field, default=0: getattr(raw_usage, field, default)  # noqa: E731

        input_tokens = int(get_attr("total_input_tokens", 0) or 0)
        output_tokens = int(get_attr("total_output_tokens", 0) or 0)
        total_tokens = int(get_attr("total_tokens", input_tokens + output_tokens) or 0)
        return UsageStats(
            total_input_tokens=input_tokens,
            total_output_tokens=output_tokens,
            total_tokens=total_tokens,
            api_calls=1,
        )

    def evaluate(
        self,
        shared_input: str,
        questions: dict[str, DecisionQuestion],
    ) -> DecisionBatchResult:
        if not questions:
            return DecisionBatchResult(provider=self.name, model=self.model)

        payload_questions = {
            key: self._serialize_question(q) for key, q in questions.items()
        }
        kwargs: dict[str, Any] = {
            "model": self.model,
            "input": shared_input,
            "questions": payload_questions,
        }
        if self.timeout is not None:
            kwargs["timeout"] = self.timeout

        response = self._client.decisions.create(**kwargs)
        raw_answers = getattr(response, "answers", None) or {}
        answers = {
            key: self._parse_answer(q, raw_answers.get(key))
            for key, q in questions.items()
        }
        usage = self._parse_usage(getattr(response, "usage", None))

        return DecisionBatchResult(
            answers=answers,
            usage=usage,
            provider=self.name,
            model=self.model,
        )
