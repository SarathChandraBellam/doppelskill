"""Core Pydantic data models for doppelskill."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


class SkillDocument(BaseModel):
    """Parsed representation of a SKILL.md file."""

    id: str = Field(description="Stable identifier derived from skill name or relative path.")
    name: str = Field(description="Skill name from frontmatter or directory/file name.")
    description: str = Field(default="", description="Skill description from frontmatter.")
    body: str = Field(default="", description="Markdown body excluding YAML frontmatter.")
    path: Path = Field(description="Filesystem path to the SKILL.md file.")
    plugin_name: str | None = Field(
        default=None,
        description="Inferred parent plugin or marketplace namespace, if present.",
    )
    frontmatter: dict[str, Any] = Field(
        default_factory=dict,
        description="Raw YAML frontmatter dictionary.",
    )

    def render_for_analysis(self, max_body_chars: int = 3000) -> str:
        """Render a concise, structured text representation for intent evaluation."""
        body_excerpt = self.body.strip()
        if len(body_excerpt) > max_body_chars:
            body_excerpt = body_excerpt[:max_body_chars].rstrip() + "\n...[truncated]"

        parts = [f"Skill Name: {self.name}"]
        if self.plugin_name:
            parts.append(f"Plugin/Namespace: {self.plugin_name}")
        if self.description:
            parts.append(f"Description: {self.description}")
        if body_excerpt:
            parts.append(f"Instructions:\n{body_excerpt}")
        return "\n".join(parts)

    def render_summary(self, max_body_chars: int = 900) -> str:
        """Render a compact summary suitable for embedding inside a decision question."""
        parts = [f"Name: {self.name}"]
        if self.plugin_name:
            parts.append(f"Plugin: {self.plugin_name}")
        if self.description:
            parts.append(f"Description: {self.description}")
        body_excerpt = " ".join(self.body.split())
        if body_excerpt:
            if len(body_excerpt) > max_body_chars:
                body_excerpt = body_excerpt[:max_body_chars].rstrip() + "..."
            parts.append(f"Excerpt: {body_excerpt}")
        return " | ".join(parts)


class DecisionQuestion(BaseModel):
    """Provider-agnostic typed question for a Decisions API."""

    type: Literal["noul", "choice", "score"]
    instructions: str
    criteria: dict[str, str] | None = None
    levels: list[str] | dict[str, str] | None = None


class DecisionAnswer(BaseModel):
    """Normalized answer returned by a Decisions API provider."""

    type: Literal["noul", "choice", "score"]
    noul: float | None = None
    choice: str | None = None
    score: float | None = None
    probabilities: dict[str, float] = Field(default_factory=dict)
    confidence: float | None = None


class UsageStats(BaseModel):
    """Token and API call usage metadata."""

    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    api_calls: int = 0


class DecisionBatchResult(BaseModel):
    """Batch response from a single Decisions API evaluation call."""

    answers: dict[str, DecisionAnswer] = Field(default_factory=dict)
    usage: UsageStats = Field(default_factory=UsageStats)
    provider: str = ""
    model: str = ""


class IntentRelationship(str, Enum):
    """Classified intent relationship between target skill and a candidate skill."""

    EXACT_DUPLICATE = "exact_duplicate"
    SUBSET = "subset"
    SUPERSET = "superset"
    OVERLAPPING_TRIGGER = "overlapping_trigger"
    DISTINCT = "distinct"


class Verdict(str, Enum):
    """Final high-level duplicate verdict for a candidate skill."""

    DUPLICATE = "duplicate"
    OVERLAP = "overlap"
    DISTINCT = "distinct"


class IntentMatch(BaseModel):
    """Intent duplicate analysis result for one candidate skill."""

    candidate_id: str
    candidate_name: str
    candidate_path: str
    candidate_plugin: str | None = None
    candidate_description: str = ""

    duplicate_probability: float = Field(
        ge=0.0,
        le=1.0,
        description="Calibrated P(yes) from the binary intent-duplicate question.",
    )
    duplicate_confidence: float | None = None
    relationship: IntentRelationship = IntentRelationship.DISTINCT
    relationship_probabilities: dict[str, float] = Field(default_factory=dict)
    overlap_score: float = Field(
        default=0.0,
        ge=0.0,
        le=3.0,
        description="Probability-weighted rubric score on a 0.0-3.0 scale.",
    )
    verdict: Verdict = Verdict.DISTINCT


class AnalysisReport(BaseModel):
    """Complete intent duplicate analysis report for a target skill vs. a catalog."""

    target_name: str
    target_path: str
    target_description: str = ""
    catalog_path: str
    provider: str
    model: str
    duplicate_threshold: float
    overlap_threshold: float
    total_candidates: int
    duplicates_found: int
    overlaps_found: int
    matches: list[IntentMatch] = Field(default_factory=list)
    usage: UsageStats = Field(default_factory=UsageStats)

    def has_findings(self, fail_on: Literal["duplicate", "overlap", "any"] = "duplicate") -> bool:
        """Check whether report findings should trigger a non-zero CI exit code."""
        if fail_on == "duplicate":
            return self.duplicates_found > 0
        if fail_on == "overlap":
            return self.overlaps_found > 0
        return (self.duplicates_found + self.overlaps_found) > 0
