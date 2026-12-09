"""Provider registry and factory for doppelskill Decisions API backends."""

from __future__ import annotations

from typing import Any

from doppelskill.providers.base import DecisionsProvider
from doppelskill.providers.gemini import GeminiDecisionsProvider
from doppelskill.providers.openai_luna import OpenAILunaDecisionsProvider

_PROVIDER_REGISTRY: dict[str, type[DecisionsProvider]] = {
    "gemini": GeminiDecisionsProvider,
    "openai": OpenAILunaDecisionsProvider,
}


def register_provider(name: str, provider_cls: type[DecisionsProvider]) -> None:
    """Register a custom DecisionsProvider implementation by name."""
    if not issubclass(provider_cls, DecisionsProvider):
        raise TypeError("provider_cls must inherit from DecisionsProvider")
    _PROVIDER_REGISTRY[name.lower().strip()] = provider_cls


def list_providers() -> list[str]:
    """Return registered provider names."""
    return sorted(_PROVIDER_REGISTRY.keys())


def create_provider(name: str = "gemini", **kwargs: Any) -> DecisionsProvider:
    """Instantiate a registered DecisionsProvider by name."""
    key = name.lower().strip()
    if key not in _PROVIDER_REGISTRY:
        available = ", ".join(list_providers())
        raise ValueError(f"Unknown provider '{name}'. Available providers: {available}")
    provider_cls = _PROVIDER_REGISTRY[key]
    return provider_cls(**kwargs)


__all__ = [
    "DecisionsProvider",
    "GeminiDecisionsProvider",
    "OpenAILunaDecisionsProvider",
    "create_provider",
    "list_providers",
    "register_provider",
]
