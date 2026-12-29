# Limitations

Honest scope, so nobody is misled.

- **Not run against live providers.** Fixtures are real-shaped usage objects, not
  captured from live API calls, so no API keys are needed. The field *shapes* and
  the *pricing* are real; the token *counts* are illustrative, chosen to make the
  dollar deltas easy to read.
- **The dollar figures are per-fixture illustrations, not a benchmark.** "$56K per
  1M calls" scales the fixture deltas linearly; real impact depends on a customer's
  traffic mix. The point is the method and the per-call deltas, not the headline.
- **`CACHE_READ_IGNORED` is a risk flag, not proof of a bug.** It quantifies the
  cache-read discount at stake so you can confirm the gateway actually applied it;
  a correctly configured LiteLLM deployment will have applied it already.
- **Pricing subset is trimmed.** `data/prices.json` carries only the fixture
  models. Point `reconcile(..., prices=...)` at the full
  `model_prices_and_context_window.json` (or `litellm.model_cost`) for real use.
  The cost math models the common rate tiers (input, output, cache read, cache
  write); it does not yet model batch / priority / flex tiers, per-image or
  per-second pricing, or the `_above_Nk_tokens` long-context tiers that some
  models carry.
- **Three providers wired up.** OpenAI/Azure (OpenAI-compatible), Anthropic, and
  Gemini normalizers are implemented. Adding a provider is one function in
  `recon/usage.py`.
- **Not affiliated with LiteLLM / BerriAI.** Independent work using their public
  pricing data and documented usage schemas.
