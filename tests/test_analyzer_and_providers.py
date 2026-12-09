"""Tests for DecisionsProvider implementations and IntentDuplicateAnalyzer."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from doppelskill.analyzer import IntentDuplicateAnalyzer
from doppelskill.models import (
    DecisionAnswer,
    DecisionBatchResult,
    DecisionQuestion,
    IntentRelationship,
    SkillDocument,
    UsageStats,
    Verdict,
)
from doppelskill.providers import (
    DecisionsProvider,
    GeminiDecisionsProvider,
    create_provider,
    list_providers,
    register_provider,
)


class FakeGeminiClient:
    """In-memory stub matching google-genai's client.decisions.create contract."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.decisions = self

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        questions: dict[str, dict[str, Any]] = kwargs["questions"]
        answers: dict[str, Any] = {}
        for key, q in questions.items():
            instructions = q["instructions"]
            is_dup = "deploy-vercel" in instructions
            is_overlap = "workers-deploy" in instructions

            if q["type"] == "noul":
                answers[key] = SimpleNamespace(
                    type="noul",
                    noul=0.94 if is_dup else (0.52 if is_overlap else 0.05),
                    confidence=0.94 if is_dup else 0.85,
                )
            elif q["type"] == "choice":
                if is_dup:
                    choice = "exact_duplicate"
                    probs = {"exact_duplicate": 0.92, "distinct": 0.08}
                elif is_overlap:
                    choice = "overlapping_trigger"
                    probs = {"overlapping_trigger": 0.65, "distinct": 0.35}
                else:
                    choice = "distinct"
                    probs = {"distinct": 0.96, "exact_duplicate": 0.04}
                answers[key] = SimpleNamespace(
                    type="choice",
                    choice=choice,
                    probabilities=probs,
                    confidence=max(probs.values()),
                )
            elif q["type"] == "score":
                score = 2.85 if is_dup else (1.70 if is_overlap else 0.20)
                answers[key] = SimpleNamespace(
                    type="score",
                    score=score,
                    probabilities={"0": 0.05, "3": 0.95} if is_dup else {"0": 0.9, "1": 0.1},
                    confidence=0.90,
                )

        return SimpleNamespace(
            answers=answers,
            usage=SimpleNamespace(
                total_input_tokens=420,
                total_output_tokens=0,
                total_tokens=420,
            ),
        )


def _make_skill(name: str, desc: str, plugin: str = "demo") -> SkillDocument:
    return SkillDocument(
        id=f"{plugin}/{name}",
        name=name,
        description=desc,
        body=f"Instructions for {name}: {desc}",
        path=Path(f"/tmp/{plugin}/{name}/SKILL.md"),
        plugin_name=plugin,
    )


def test_gemini_provider_serialization_and_zero_output_tokens() -> None:
    fake_client = FakeGeminiClient()
    provider = GeminiDecisionsProvider(client=fake_client, model="gemini-decision-1")

    questions = {
        "q_noul": DecisionQuestion(type="noul", instructions="Check deploy-vercel"),
        "q_choice": DecisionQuestion(
            type="choice",
            instructions="Classify deploy-vercel",
            criteria={"exact_duplicate": "Same", "distinct": "Different"},
        ),
        "q_score": DecisionQuestion(
            type="score",
            instructions="Score deploy-vercel",
            levels=["Low", "Medium", "High"],
        ),
    }

    result = provider.evaluate("Target skill text", questions)
    assert len(fake_client.calls) == 1
    sent_questions = fake_client.calls[0]["questions"]
    # google-genai ScoreQuestion expects 'criteria' as a list[str]
    assert sent_questions["q_score"]["criteria"] == ["Low", "Medium", "High"]
    assert "levels" not in sent_questions["q_score"]

    assert result.usage.total_output_tokens == 0
    assert result.usage.total_input_tokens == 420
    assert result.answers["q_noul"].noul == 0.94
    assert result.answers["q_choice"].choice == "exact_duplicate"
    assert result.answers["q_score"].score == 2.85


def test_analyzer_classifies_sorts_and_batches() -> None:
    fake_client = FakeGeminiClient()
    provider = GeminiDecisionsProvider(client=fake_client)
    analyzer = IntentDuplicateAnalyzer(provider, batch_size=2)

    target = _make_skill("ship-nextjs", "Deploy Next.js applications to production.")
    candidates = [
        _make_skill("env-vars", "Manage Vercel environment variables and secrets.", "vercel"),
        _make_skill("workers-deploy", "Deploy web apps to Cloudflare Workers.", "cloudflare"),
        _make_skill("deploy-vercel", "Deploy and promote apps on Vercel.", "vercel"),
    ]

    report = analyzer.analyze(target, candidates, catalog_path="/tmp/marketplace")

    # batch_size=2 over 3 candidates -> 2 Decisions API calls
    assert report.usage.api_calls == 2
    assert report.usage.total_output_tokens == 0
    assert report.total_candidates == 3
    assert report.duplicates_found == 1
    assert report.overlaps_found == 1

    # Results must be sorted: DUPLICATE first, OVERLAP second, DISTINCT last
    assert [m.candidate_name for m in report.matches] == [
        "deploy-vercel",
        "workers-deploy",
        "env-vars",
    ]
    assert report.matches[0].verdict == Verdict.DUPLICATE
    assert report.matches[0].relationship == IntentRelationship.EXACT_DUPLICATE
    assert report.matches[1].verdict == Verdict.OVERLAP
    assert report.matches[1].relationship == IntentRelationship.OVERLAPPING_TRIGGER
    assert report.matches[2].verdict == Verdict.DISTINCT
    assert report.has_findings("duplicate") is True


def test_custom_provider_registration() -> None:
    class DummyProvider(DecisionsProvider):
        name = "dummy"
        model = "dummy-1"

        def evaluate(
            self,
            shared_input: str,
            questions: dict[str, DecisionQuestion],
        ) -> DecisionBatchResult:
            return DecisionBatchResult(
                answers={k: DecisionAnswer(type=q.type, noul=0.1) for k, q in questions.items()},
                usage=UsageStats(api_calls=1),
                provider=self.name,
                model=self.model,
            )

    register_provider("dummy-test", DummyProvider)
    assert "dummy-test" in list_providers()
    instance = create_provider("dummy-test")
    assert isinstance(instance, DummyProvider)
