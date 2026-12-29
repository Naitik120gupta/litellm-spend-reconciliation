"""Model pricing, using LiteLLM's own schema.

`data/prices.json` is a bundled subset of LiteLLM's
`model_prices_and_context_window.json` -- the exact same keys and real values,
trimmed to the models used by the fixtures so the tool runs with no network and
no API keys.

If you have the real thing, point `load_prices()` at it:

    from recon import pricing
    prices = pricing.load_prices("/path/to/model_prices_and_context_window.json")

or, with litellm installed:

    import litellm
    prices = litellm.model_cost          # identical schema

The per-rate accessors below read the same keys LiteLLM's cost_calculator uses.
"""
from __future__ import annotations

import json
import os
from typing import Dict, Optional

_DATA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "prices.json"
)


def load_prices(path: Optional[str] = None) -> Dict[str, dict]:
    """Load a model -> pricing-entry map (LiteLLM schema)."""
    with open(path or _DATA, encoding="utf-8") as fh:
        return json.load(fh)


def _rate(entry: dict, key: str) -> Optional[float]:
    value = entry.get(key)
    return float(value) if value is not None else None


def input_rate(entry: dict) -> Optional[float]:
    return _rate(entry, "input_cost_per_token")


def output_rate(entry: dict) -> Optional[float]:
    return _rate(entry, "output_cost_per_token")


def cache_read_rate(entry: dict) -> Optional[float]:
    """Discounted rate for a cache *hit* on input (prompt caching read)."""
    return _rate(entry, "cache_read_input_token_cost")


def cache_creation_rate(entry: dict) -> Optional[float]:
    """Rate for writing input into the prompt cache (Anthropic cache write)."""
    return _rate(entry, "cache_creation_input_token_cost")
