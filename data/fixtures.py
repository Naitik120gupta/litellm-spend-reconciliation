"""Labeled usage fixtures across providers.

Each fixture is a real-shaped provider usage object plus the discrepancy codes
it should raise. `native` uses each provider's own field names (what the raw API
returns); the normalizer is responsible for collapsing them. Token counts are
illustrative but the field shapes and pricing are real.
"""

FIXTURES = [
    # ---- clean: no discrepancies -------------------------------------------
    {
        "name": "openai gpt-4o, plain call",
        "model": "gpt-4o",
        "native": {"prompt_tokens": 1200, "completion_tokens": 300},
        "expected": [],
    },
    {
        "name": "openai gpt-4o-mini, plain call",
        "model": "gpt-4o-mini",
        "native": {"prompt_tokens": 500, "completion_tokens": 150},
        "expected": [],
    },
    {
        "name": "openai o1, reasoning folded into completion (correct)",
        "model": "o1",
        "native": {
            "prompt_tokens": 1000,
            "completion_tokens": 2000,
            "completion_tokens_details": {"reasoning_tokens": 1500},
        },
        "expected": [],
    },
    {
        "name": "anthropic claude-sonnet-4-5, no caching",
        "model": "claude-sonnet-4-5",
        "native": {"input_tokens": 2000, "output_tokens": 400},
        "expected": [],
    },
    {
        "name": "gemini-2.5-flash, no caching",
        "model": "gemini-2.5-flash",
        "native": {"promptTokenCount": 3000, "candidatesTokenCount": 500},
        "expected": [],
    },
    # ---- CACHE_READ_IGNORED: cache hits worth a discount -------------------
    {
        "name": "openai gpt-4o, 8k cached prompt tokens",
        "model": "gpt-4o",
        "native": {
            "prompt_tokens": 10000,
            "completion_tokens": 500,
            "prompt_tokens_details": {"cached_tokens": 8000},
        },
        "expected": ["CACHE_READ_IGNORED"],
    },
    {
        "name": "openai gpt-5, 18k cached prompt tokens",
        "model": "gpt-5",
        "native": {
            "prompt_tokens": 20000,
            "completion_tokens": 1000,
            "prompt_tokens_details": {"cached_tokens": 18000},
        },
        "expected": ["CACHE_READ_IGNORED"],
    },
    {
        "name": "anthropic claude, cache read hit",
        "model": "claude-sonnet-4-5",
        "native": {
            "input_tokens": 500,
            "output_tokens": 300,
            "cache_read_input_tokens": 4000,
        },
        "expected": ["CACHE_READ_IGNORED"],
    },
    {
        "name": "anthropic claude, cache write + cache read",
        "model": "claude-sonnet-4-5",
        "native": {
            "input_tokens": 500,
            "output_tokens": 300,
            "cache_creation_input_tokens": 4000,
            "cache_read_input_tokens": 1000,
        },
        "expected": ["CACHE_READ_IGNORED"],
    },
    {
        "name": "gemini-2.5-flash, 9k cached context",
        "model": "gemini-2.5-flash",
        "native": {
            "promptTokenCount": 10000,
            "candidatesTokenCount": 400,
            "cachedContentTokenCount": 9000,
        },
        "expected": ["CACHE_READ_IGNORED"],
    },
    # ---- REASONING_UNDERCOUNTED: reasoning not in completion ---------------
    {
        "name": "azure grok-4, reasoning tokens not folded into completion",
        "model": "azure_ai/grok-4",
        "native": {
            "prompt_tokens": 800,
            "completion_tokens": 120,
            "completion_tokens_details": {"reasoning_tokens": 900},
        },
        "expected": ["REASONING_UNDERCOUNTED"],
    },
    # ---- MISSING_PRICE: unknown model -> $0 --------------------------------
    {
        "name": "unknown model gpt-6-turbo (not in map)",
        "model": "gpt-6-turbo",
        "provider": "openai",
        "native": {"prompt_tokens": 100, "completion_tokens": 50},
        "expected": ["MISSING_PRICE"],
    },
    # ---- TOTAL_MISMATCH: provider total != category sum --------------------
    {
        "name": "openai gpt-4o-mini, provider total off by 100",
        "model": "gpt-4o-mini",
        "native": {"prompt_tokens": 1000, "completion_tokens": 200},
        "reported_total_tokens": 1300,
        "expected": ["TOTAL_MISMATCH"],
    },
    # ---- compound: two discrepancies at once ------------------------------
    {
        "name": "openai gpt-4o, cached prompt AND reasoning undercounted",
        "model": "gpt-4o",
        "native": {
            "prompt_tokens": 10000,
            "completion_tokens": 50,
            "prompt_tokens_details": {"cached_tokens": 8000},
            "completion_tokens_details": {"reasoning_tokens": 400},
        },
        "expected": ["CACHE_READ_IGNORED", "REASONING_UNDERCOUNTED"],
    },
]
