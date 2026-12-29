"""Normalize each provider's native usage object into one canonical shape.

Every provider reports token usage differently, which is exactly where
cost-tracking bugs come from. This module collapses those shapes into a single
`CanonicalUsage` so the cost math is written once.

Conventions (chosen to match the OpenAI usage object, LiteLLM's internal norm):
  * prompt_tokens      INCLUDES cached_read_tokens
  * completion_tokens  INCLUDES reasoning_tokens
  * cache_creation_tokens are billed separately (Anthropic prompt-cache write)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass
class CanonicalUsage:
    prompt_tokens: int
    completion_tokens: int
    cached_read_tokens: int = 0
    cache_creation_tokens: int = 0
    reasoning_tokens: int = 0

    def non_cached_input(self) -> int:
        """Input tokens billed at the full input rate (prompt minus cache hits)."""
        return max(self.prompt_tokens - self.cached_read_tokens, 0)


def _get(data: Dict, *path, default: int = 0) -> int:
    cur = data
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
        if cur is None:
            return default
    return cur


# provider -> family, so aliases collapse to one normalizer
_OPENAI_LIKE = {"openai", "azure", "azure_ai", "openai_compatible", "text-completion-openai"}
_ANTHROPIC = {"anthropic"}
_GEMINI = {"vertex_ai", "vertex_ai-language-models", "gemini", "google"}


def normalize(provider: str, native: Dict) -> CanonicalUsage:
    """Map a provider-native usage dict to CanonicalUsage."""
    family = (provider or "").lower()

    if family in _OPENAI_LIKE:
        # OpenAI: prompt_tokens includes cached; completion_tokens includes reasoning.
        return CanonicalUsage(
            prompt_tokens=_get(native, "prompt_tokens"),
            completion_tokens=_get(native, "completion_tokens"),
            cached_read_tokens=_get(native, "prompt_tokens_details", "cached_tokens"),
            reasoning_tokens=_get(native, "completion_tokens_details", "reasoning_tokens"),
        )

    if family in _ANTHROPIC:
        # Anthropic: input_tokens EXCLUDES cache read and cache write (both separate).
        fresh_input = _get(native, "input_tokens")
        cache_read = _get(native, "cache_read_input_tokens")
        return CanonicalUsage(
            prompt_tokens=fresh_input + cache_read,
            completion_tokens=_get(native, "output_tokens"),
            cached_read_tokens=cache_read,
            cache_creation_tokens=_get(native, "cache_creation_input_tokens"),
        )

    if family in _GEMINI:
        # Gemini: promptTokenCount includes cached; thoughts are reasoning.
        return CanonicalUsage(
            prompt_tokens=_get(native, "promptTokenCount") or _get(native, "prompt_tokens"),
            completion_tokens=(
                _get(native, "candidatesTokenCount") or _get(native, "completion_tokens")
            ),
            cached_read_tokens=(
                _get(native, "cachedContentTokenCount")
                or _get(native, "prompt_tokens_details", "cached_tokens")
            ),
            reasoning_tokens=_get(native, "thoughtsTokenCount"),
        )

    raise ValueError(f"unknown provider family: {provider!r}")
