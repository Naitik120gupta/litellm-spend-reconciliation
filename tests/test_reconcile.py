"""Tests for the cross-provider cost reconciler."""
import math

import pytest

from data.fixtures import FIXTURES
from recon import pricing
from recon.reconcile import correct_cost, reconcile
from recon.usage import CanonicalUsage, normalize

PRICES = pricing.load_prices()


# ---- normalization -------------------------------------------------------
def test_openai_normalization_splits_cache_and_reasoning():
    u = normalize("openai", {
        "prompt_tokens": 1000,
        "completion_tokens": 300,
        "prompt_tokens_details": {"cached_tokens": 600},
        "completion_tokens_details": {"reasoning_tokens": 120},
    })
    assert u.prompt_tokens == 1000
    assert u.cached_read_tokens == 600
    assert u.non_cached_input() == 400
    assert u.completion_tokens == 300
    assert u.reasoning_tokens == 120


def test_anthropic_prompt_excludes_then_readds_cache_read():
    # Anthropic input_tokens excludes cache read; canonical prompt re-adds it.
    u = normalize("anthropic", {
        "input_tokens": 500,
        "output_tokens": 300,
        "cache_read_input_tokens": 4000,
        "cache_creation_input_tokens": 1000,
    })
    assert u.prompt_tokens == 4500
    assert u.cached_read_tokens == 4000
    assert u.non_cached_input() == 500
    assert u.cache_creation_tokens == 1000


def test_gemini_normalization():
    u = normalize("vertex_ai-language-models", {
        "promptTokenCount": 10000,
        "candidatesTokenCount": 400,
        "cachedContentTokenCount": 9000,
    })
    assert u.prompt_tokens == 10000
    assert u.cached_read_tokens == 9000


def test_unknown_provider_raises():
    with pytest.raises(ValueError):
        normalize("not-a-provider", {"prompt_tokens": 1})


# ---- cost math -----------------------------------------------------------
def test_correct_cost_applies_cache_read_rate():
    entry = PRICES["gpt-4o"]
    u = CanonicalUsage(prompt_tokens=10000, completion_tokens=500, cached_read_tokens=8000)
    # 2000 * input + 8000 * cache_read + 500 * output
    expected = 2000 * 2.5e-06 + 8000 * 1.25e-06 + 500 * 1e-05
    assert math.isclose(correct_cost(entry, u), expected, rel_tol=1e-12)


def test_correct_cost_prices_anthropic_cache_write():
    entry = PRICES["claude-sonnet-4-5"]
    u = CanonicalUsage(
        prompt_tokens=1500, completion_tokens=300,
        cached_read_tokens=1000, cache_creation_tokens=4000,
    )
    expected = (
        500 * 3e-06            # non-cached input
        + 1000 * 3e-07         # cache read
        + 4000 * 3.75e-06      # cache write
        + 300 * 1.5e-05        # output
    )
    assert math.isclose(correct_cost(entry, u), expected, rel_tol=1e-12)


# ---- detectors -----------------------------------------------------------
def test_missing_price_flagged_and_zero_cost():
    r = reconcile("gpt-6-turbo", {"prompt_tokens": 100, "completion_tokens": 50},
                  provider="openai", prices=PRICES)
    assert r.codes() == ["MISSING_PRICE"]
    assert r.correct_cost == 0.0


def test_cache_read_overbill_delta_is_positive_and_exact():
    r = reconcile("gpt-4o", {
        "prompt_tokens": 10000, "completion_tokens": 500,
        "prompt_tokens_details": {"cached_tokens": 8000},
    }, prices=PRICES)
    assert "CACHE_READ_IGNORED" in r.codes()
    (f,) = [x for x in r.findings if x.code == "CACHE_READ_IGNORED"]
    assert math.isclose(f.usd_delta_per_call, 8000 * (2.5e-06 - 1.25e-06), rel_tol=1e-12)
    assert f.usd_delta_per_call > 0  # overbill


def test_reasoning_undercount_is_negative_delta():
    r = reconcile("azure_ai/grok-4", {
        "prompt_tokens": 800, "completion_tokens": 120,
        "completion_tokens_details": {"reasoning_tokens": 900},
    }, prices=PRICES)
    assert "REASONING_UNDERCOUNTED" in r.codes()
    (f,) = [x for x in r.findings if x.code == "REASONING_UNDERCOUNTED"]
    assert f.usd_delta_per_call < 0  # underbill / revenue leak
    assert math.isclose(f.usd_delta_per_call, -(900 - 120) * 1.5e-05, rel_tol=1e-12)


def test_total_mismatch_flagged():
    r = reconcile("gpt-4o-mini", {"prompt_tokens": 1000, "completion_tokens": 200},
                  prices=PRICES, reported_total_tokens=1300)
    assert "TOTAL_MISMATCH" in r.codes()


def test_clean_call_has_no_findings():
    r = reconcile("gpt-4o", {"prompt_tokens": 1200, "completion_tokens": 300}, prices=PRICES)
    assert r.ok()


def test_compound_fixture_raises_both_codes():
    r = reconcile("gpt-4o", {
        "prompt_tokens": 10000, "completion_tokens": 50,
        "prompt_tokens_details": {"cached_tokens": 8000},
        "completion_tokens_details": {"reasoning_tokens": 400},
    }, prices=PRICES)
    assert r.codes() == ["CACHE_READ_IGNORED", "REASONING_UNDERCOUNTED"]


# ---- full labeled set ----------------------------------------------------
@pytest.mark.parametrize("fx", FIXTURES, ids=[f["name"] for f in FIXTURES])
def test_every_fixture_matches_its_label(fx):
    r = reconcile(fx["model"], fx["native"], provider=fx.get("provider"),
                  prices=PRICES, reported_total_tokens=fx.get("reported_total_tokens"))
    assert set(r.codes()) == set(fx["expected"])


def test_detection_is_perfect_over_fixtures():
    tp = fp = fn = 0
    for fx in FIXTURES:
        r = reconcile(fx["model"], fx["native"], provider=fx.get("provider"),
                      prices=PRICES, reported_total_tokens=fx.get("reported_total_tokens"))
        got, want = set(r.codes()), set(fx["expected"])
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
    assert fp == 0 and fn == 0
