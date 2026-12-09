"""Intent-level duplicate analysis engine powered by Decisions APIs."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from doppelskill.models import (
    AnalysisReport,
    DecisionQuestion,
    IntentMatch,
    IntentRelationship,
    SkillDocument,
    UsageStats,
    Verdict,
)
from doppelskill.parser import parse_skill_file
from doppelskill.providers.base import DecisionsProvider
from doppelskill.scanner import scan_catalog

RELATIONSHIP_CRITERIA: dict[str, str] = {
    IntentRelationship.EXACT_DUPLICATE.value: (
        "Both skills solve essentially the same core user intent and would trigger on "
        "the same user requests; one makes the other redundant."
    ),
    IntentRelationship.SUBSET.value: (
        "The input target skill's intent is a narrower subset contained within the "
        "candidate skill's broader scope."
    ),
    IntentRelationship.SUPERSET.value: (
        "The input target skill's intent is a broader superset that encompasses the "
        "candidate skill's narrower scope."
    ),
    IntentRelationship.OVERLAPPING_TRIGGER.value: (
        "Distinct primary goals, but overlapping trigger conditions that could cause "
        "an AI agent router to confuse which skill to activate."
    ),
    IntentRelationship.DISTINCT.value: (
        "Clearly separate user intents and tasks, even if they share a platform, "
        "framework, or domain vocabulary."
    ),
}

OVERLAP_RUBRIC_LEVELS: list[str] = [
    "No intent overlap: completely different user goals and agent triggers.",
    "Minimal overlap: same general domain or ecosystem, but clearly distinct tasks.",
    "Partial overlap: some user requests could plausibly trigger either skill, or one is a subset/superset of the other.",
    "High/full intent duplication: both skills address the same core user intent and directly duplicate or compete with each other.",
]

_QUESTIONS_PER_CANDIDATE = 3


def _chunked(items: list[SkillDocument], size: int) -> Iterable[list[SkillDocument]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


class IntentDuplicateAnalyzer:
    """Compares a target SKILL.md against a catalog of skills using intent decisions."""

    def __init__(
        self,
        provider: DecisionsProvider,
        *,
        duplicate_threshold: float = 0.70,
        overlap_threshold: float = 0.40,
        batch_size: int = 50,
        max_target_body_chars: int = 3500,
        max_candidate_body_chars: int = 900,
    ) -> None:
        if not (0.0 <= overlap_threshold <= duplicate_threshold <= 1.0):
            raise ValueError(
                "Thresholds must satisfy 0.0 <= overlap_threshold <= duplicate_threshold <= 1.0"
            )
        max_candidates_by_provider = max(
            1, provider.max_questions_per_call // _QUESTIONS_PER_CANDIDATE
        )
        self.provider = provider
        self.duplicate_threshold = duplicate_threshold
        self.overlap_threshold = overlap_threshold
        self.batch_size = max(1, min(batch_size, max_candidates_by_provider))
        self.max_target_body_chars = max_target_body_chars
        self.max_candidate_body_chars = max_candidate_body_chars

    def _build_questions_for_batch(
        self, candidates: list[SkillDocument]
    ) -> dict[str, DecisionQuestion]:
        questions: dict[str, DecisionQuestion] = {}
        for idx, candidate in enumerate(candidates):
            summary = candidate.render_summary(max_body_chars=self.max_candidate_body_chars)
            questions[f"c{idx}__dup"] = DecisionQuestion(
                type="noul",
                instructions=(
                    "Compare the input target skill against this candidate skill from the catalog. "
                    "Do they serve the same core user intent or trigger on the same user requests, "
                    "making one functionally redundant or an intent duplicate of the other? "
                    "Judge by user intent and activation triggers, NOT superficial wording or "
                    "shared domain vocabulary.\n"
                    f"Candidate Skill: {summary}"
                ),
            )
            questions[f"c{idx}__rel"] = DecisionQuestion(
                type="choice",
                instructions=(
                    "Classify the intent relationship between the input target skill and this "
                    "candidate skill.\n"
                    f"Candidate Skill: {summary}"
                ),
                criteria=RELATIONSHIP_CRITERIA,
            )
            questions[f"c{idx}__score"] = DecisionQuestion(
                type="score",
                instructions=(
                    "Rate the degree of user-intent overlap between the input target skill and "
                    "this candidate skill, ignoring superficial wording or shared domain keywords.\n"
                    f"Candidate Skill: {summary}"
                ),
                levels=OVERLAP_RUBRIC_LEVELS,
            )
        return questions

    def _classify_verdict(
        self,
        duplicate_prob: float,
        relationship: IntentRelationship,
        overlap_score: float,
    ) -> Verdict:
        if duplicate_prob >= self.duplicate_threshold or (
            relationship == IntentRelationship.EXACT_DUPLICATE and overlap_score >= 2.0
        ):
            return Verdict.DUPLICATE
        if (
            duplicate_prob >= self.overlap_threshold
            or relationship
            in {
                IntentRelationship.EXACT_DUPLICATE,
                IntentRelationship.SUBSET,
                IntentRelationship.SUPERSET,
                IntentRelationship.OVERLAPPING_TRIGGER,
            }
            or overlap_score >= 1.5
        ):
            return Verdict.OVERLAP
        return Verdict.DISTINCT

    def analyze(
        self,
        target: SkillDocument,
        candidates: list[SkillDocument],
        *,
        catalog_path: str = "",
    ) -> AnalysisReport:
        """Analyze a target skill against a list of candidate skills."""
        shared_input = target.render_for_analysis(max_body_chars=self.max_target_body_chars)
        matches: list[IntentMatch] = []
        usage = UsageStats()

        for batch in _chunked(candidates, self.batch_size):
            questions = self._build_questions_for_batch(batch)
            result = self.provider.evaluate(shared_input=shared_input, questions=questions)

            usage.total_input_tokens += result.usage.total_input_tokens
            usage.total_output_tokens += result.usage.total_output_tokens
            usage.total_tokens += result.usage.total_tokens
            usage.api_calls += result.usage.api_calls

            for idx, candidate in enumerate(batch):
                dup_ans = result.answers.get(f"c{idx}__dup")
                rel_ans = result.answers.get(f"c{idx}__rel")
                score_ans = result.answers.get(f"c{idx}__score")

                dup_prob = float(dup_ans.noul) if (dup_ans and dup_ans.noul is not None) else 0.0
                dup_prob = max(0.0, min(1.0, dup_prob))
                dup_conf = dup_ans.confidence if dup_ans else None

                raw_rel = rel_ans.choice if (rel_ans and rel_ans.choice) else "distinct"
                try:
                    relationship = IntentRelationship(raw_rel)
                except ValueError:
                    relationship = IntentRelationship.DISTINCT

                rel_probs = dict(rel_ans.probabilities) if rel_ans else {}
                overlap_score = (
                    float(score_ans.score) if (score_ans and score_ans.score is not None) else 0.0
                )
                overlap_score = max(0.0, min(3.0, overlap_score))

                verdict = self._classify_verdict(dup_prob, relationship, overlap_score)

                matches.append(
                    IntentMatch(
                        candidate_id=candidate.id,
                        candidate_name=candidate.name,
                        candidate_path=str(candidate.path),
                        candidate_plugin=candidate.plugin_name,
                        candidate_description=candidate.description,
                        duplicate_probability=round(dup_prob, 4),
                        duplicate_confidence=(
                            round(float(dup_conf), 4) if dup_conf is not None else None
                        ),
                        relationship=relationship,
                        relationship_probabilities={
                            k: round(float(v), 4) for k, v in rel_probs.items()
                        },
                        overlap_score=round(overlap_score, 4),
                        verdict=verdict,
                    )
                )

        verdict_order = {Verdict.DUPLICATE: 0, Verdict.OVERLAP: 1, Verdict.DISTINCT: 2}
        matches.sort(
            key=lambda m: (
                verdict_order[m.verdict],
                -m.duplicate_probability,
                -m.overlap_score,
                m.candidate_name,
            )
        )

        duplicates_found = sum(1 for m in matches if m.verdict == Verdict.DUPLICATE)
        overlaps_found = sum(1 for m in matches if m.verdict == Verdict.OVERLAP)

        return AnalysisReport(
            target_name=target.name,
            target_path=str(target.path),
            target_description=target.description,
            catalog_path=catalog_path,
            provider=self.provider.name,
            model=self.provider.model,
            duplicate_threshold=self.duplicate_threshold,
            overlap_threshold=self.overlap_threshold,
            total_candidates=len(candidates),
            duplicates_found=duplicates_found,
            overlaps_found=overlaps_found,
            matches=matches,
            usage=usage,
        )

    def analyze_paths(
        self,
        target_skill_path: str | Path,
        catalog_dir: str | Path,
        *,
        skill_filename: str = "SKILL.md",
    ) -> AnalysisReport:
        """Load a target SKILL.md and scan a marketplace/plugin folder, then analyze."""
        target = parse_skill_file(target_skill_path)
        catalog_root = Path(catalog_dir).expanduser().resolve()
        candidates = scan_catalog(
            catalog_root,
            skill_filename=skill_filename,
            exclude_paths={target.path},
        )
        return self.analyze(target, candidates, catalog_path=str(catalog_root))
