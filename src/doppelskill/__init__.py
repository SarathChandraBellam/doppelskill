"""doppelskill: Intent-level duplicate detection framework for AI agent skills."""

from doppelskill.analyzer import IntentDuplicateAnalyzer
from doppelskill.models import (
    AnalysisReport,
    DecisionAnswer,
    DecisionBatchResult,
    DecisionQuestion,
    IntentMatch,
    IntentRelationship,
    SkillDocument,
    UsageStats,
    Verdict,
)
from doppelskill.parser import parse_skill_file
from doppelskill.providers import (
    DecisionsProvider,
    GeminiDecisionsProvider,
    OpenAILunaDecisionsProvider,
    create_provider,
    list_providers,
    register_provider,
)
from doppelskill.scanner import discover_skill_files, scan_catalog

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AnalysisReport",
    "DecisionAnswer",
    "DecisionBatchResult",
    "DecisionQuestion",
    "DecisionsProvider",
    "GeminiDecisionsProvider",
    "IntentDuplicateAnalyzer",
    "IntentMatch",
    "IntentRelationship",
    "OpenAILunaDecisionsProvider",
    "SkillDocument",
    "UsageStats",
    "Verdict",
    "create_provider",
    "discover_skill_files",
    "list_providers",
    "parse_skill_file",
    "register_provider",
    "scan_catalog",
]
