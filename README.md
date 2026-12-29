# LiteLLM spend-log reconciliation

A small auditor for LiteLLM spend logs: it recomputes each call's cost from first
principles across providers and flags the discrepancy classes that drive real
enterprise bill disputes.

Built as a proof-of-work for the LiteLLM **Forward Deployed Engineer** role,
whose core loop is *reproduce a customer's issue → find the root cause → ship the
fix*. Cost/token accuracy is one of the most common things an FDE has to defend,
because every provider reports usage differently and the cost math has to be
right for all of them at once.

## What it does

For a `(model, raw provider usage)` pair it:

1. **Normalizes** the provider-native usage into one canonical shape
   (`recon/usage.py`). OpenAI, Anthropic, and Gemini each disagree about whether
   `prompt`/`input` already includes cached tokens, whether completion includes
   reasoning, and whether cache-write is a separate bucket. This is where
   cost bugs are born, so it is handled in exactly one place.
2. **Prices** it with LiteLLM's own pricing schema (`recon/pricing.py`) —
   `input_cost_per_token`, `output_cost_per_token`, `cache_read_input_token_cost`,
   `cache_creation_input_token_cost`.
3. **Flags** discrepancies, each with a signed dollar delta per call
   (`recon/reconcile.py`):

   | code | severity | what it catches |
   | --- | --- | --- |
   | `MISSING_PRICE` | high | model absent from the map → every call silently logs **$0.00** |
   | `REASONING_UNDERCOUNTED` | high | reasoning tokens reported but not folded into `completion_tokens` → output tokens never billed (revenue leak) |
   | `CACHE_READ_IGNORED` | medium | cache-hit tokens that a naive bill charges at the full input rate instead of the cache-read rate (overbilling risk) |
   | `TOTAL_MISMATCH` | low | the provider's own total ≠ the sum of the categories |

   `+` delta = customer overpays; `−` delta = revenue leak.

## Run it

No API keys, no network — pricing is bundled.

```bash
python evaluate.py        # reconcile the labeled fixtures, print findings + $ impact
pip install pytest && pytest -q
```

## Results

- **27/27 tests pass** (`tests/test_reconcile.py`).
- **14 labeled fixtures** across OpenAI / Anthropic / Azure / Gemini — clean calls
  and seeded bugs — classified at **100% precision and recall**.
- On those (illustrative) token counts the tool surfaces **~$56K per 1M calls**
  of cache-discount overbilling risk and **~$15K per 1M calls** of revenue leak
  from undercounted reasoning tokens.

Example finding:

```
azure grok-4, reasoning tokens not folded into completion
    [high] REASONING_UNDERCOUNTED: 900 reasoning tokens reported but
           completion_tokens is only 120; 780 output tokens are never billed
           bill delta -$0.011700/call
```

## Grounded in real LiteLLM data

`data/prices.json` is a trimmed-but-unmodified subset of LiteLLM's
`model_prices_and_context_window.json` (same keys, same values). To run against
the full live map:

```python
from recon.reconcile import reconcile
import litellm                     # if installed; litellm.model_cost has the same schema
reconcile("gpt-4o", usage, prices=litellm.model_cost)
```

## Layout

```
recon/pricing.py      # load pricing, per-rate accessors (LiteLLM schema)
recon/usage.py        # provider-native usage -> CanonicalUsage
recon/reconcile.py    # correct cost + discrepancy detectors
data/prices.json      # real LiteLLM pricing subset
data/fixtures.py      # labeled cross-provider usage fixtures
evaluate.py           # run over fixtures, report detection + $ impact
tests/                # pytest
```

See [LIMITATIONS.md](LIMITATIONS.md) for scope and honest caveats.
