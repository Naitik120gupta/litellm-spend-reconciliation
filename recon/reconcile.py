"""Recompute the correct cost for a call and flag spend-log discrepancies.

For a given (model, native usage) it:
  1. normalizes usage across providers,
  2. computes the correct, category-aware cost from LiteLLM's pricing map, and
  3. flags the discrepancy classes that drive real enterprise bill disputes:

     MISSING_PRICE          model absent from the map -> spend log records $0
     CACHE_READ_IGNORED     cache-hit tokens that a naive bill charges at the
                            full input rate (overbill) instead of the cache rate
     REASONING_UNDERCOUNTED reasoning tokens reported but not folded into
                            completion_tokens -> output tokens never billed
     TOTAL_MISMATCH         provider's own total != sum of categories

Each finding carries a signed USD delta per call: positive = overbill (customer
overpays), negative = underbill (revenue leak).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from recon import pricing
from recon.usage import CanonicalUsage, normalize


@dataclass
class Finding:
    code: str
    severity: str  # "high" | "medium" | "low"
    detail: str
    usd_delta_per_call: float  # + overbill (customer overpays), - underbill (leak)


@dataclass
class ReconResult:
    model: str
    provider: str
    usage: CanonicalUsage
    correct_cost: float
    findings: List[Finding] = field(default_factory=list)

    def ok(self) -> bool:
        return not self.findings

    def codes(self) -> List[str]:
        return sorted(f.code for f in self.findings)


def correct_cost(entry: dict, usage: CanonicalUsage) -> float:
    """Category-aware cost, the way LiteLLM's cost_calculator is meant to."""
    in_rate = pricing.input_rate(entry) or 0.0
    out_rate = pricing.output_rate(entry) or 0.0
    read_rate = pricing.cache_read_rate(entry)
    create_rate = pricing.cache_creation_rate(entry)

    cost = usage.non_cached_input() * in_rate
    cost += usage.cached_read_tokens * (read_rate if read_rate is not None else in_rate)
    cost += usage.cache_creation_tokens * (create_rate if create_rate is not None else 0.0)
    cost += usage.completion_tokens * out_rate
    return cost


def reconcile(
    model: str,
    native_usage: Dict,
    provider: Optional[str] = None,
    prices: Optional[Dict[str, dict]] = None,
    reported_total_tokens: Optional[int] = None,
) -> ReconResult:
    prices = prices if prices is not None else pricing.load_prices()
    entry = prices.get(model)
    prov = provider or (entry or {}).get("litellm_provider") or ""
    usage = normalize(prov, native_usage)
    findings: List[Finding] = []

    if entry is None:
        return ReconResult(
            model,
            prov,
            usage,
            0.0,
            [
                Finding(
                    "MISSING_PRICE",
                    "high",
                    f"'{model}' is not in the pricing map -> every call logs $0.00",
                    0.0,
                )
            ],
        )

    cost = correct_cost(entry, usage)
    in_rate = pricing.input_rate(entry) or 0.0
    out_rate = pricing.output_rate(entry) or 0.0

    # 1) cache-hit tokens a naive bill would charge at the full input rate
    read_rate = pricing.cache_read_rate(entry)
    if usage.cached_read_tokens > 0 and read_rate is not None and read_rate < in_rate:
        overbill = usage.cached_read_tokens * (in_rate - read_rate)
        findings.append(
            Finding(
                "CACHE_READ_IGNORED",
                "medium",
                f"{usage.cached_read_tokens} cache-read tokens: worth "
                f"${overbill:.6f}/call if billed at the input rate instead of the "
                f"cache-read rate -- verify the discount is applied",
                +overbill,
            )
        )

    # 2) reasoning tokens reported but not included in completion_tokens
    if usage.reasoning_tokens > usage.completion_tokens:
        missing = usage.reasoning_tokens - usage.completion_tokens
        findings.append(
            Finding(
                "REASONING_UNDERCOUNTED",
                "high",
                f"{usage.reasoning_tokens} reasoning tokens reported but "
                f"completion_tokens is only {usage.completion_tokens}; "
                f"{missing} output tokens are never billed",
                -missing * out_rate,
            )
        )

    # 3) provider's own total disagrees with the sum of the categories
    if reported_total_tokens is not None:
        summed = usage.prompt_tokens + usage.completion_tokens + usage.cache_creation_tokens
        if summed != reported_total_tokens:
            findings.append(
                Finding(
                    "TOTAL_MISMATCH",
                    "low",
                    f"category sum {summed} != provider-reported total "
                    f"{reported_total_tokens}",
                    0.0,
                )
            )

    return ReconResult(model, prov, usage, cost, findings)
