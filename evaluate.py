"""Run the reconciler over the labeled fixtures and report detection quality.

    python evaluate.py

Prints, per fixture, the correct cost and any findings, then the detection
precision/recall against the hand-labeled codes and the aggregate dollar impact
scaled to 1,000,000 calls.
"""
from __future__ import annotations

from data.fixtures import FIXTURES
from recon import pricing
from recon.reconcile import reconcile

SCALE = 1_000_000


def main() -> int:
    prices = pricing.load_prices()

    tp = fp = fn = 0
    overbill_per_call = 0.0
    underbill_per_call = 0.0

    print("=" * 78)
    print("LiteLLM spend-log reconciliation -- fixture run")
    print("=" * 78)

    for fx in FIXTURES:
        result = reconcile(
            fx["model"],
            fx["native"],
            provider=fx.get("provider"),
            prices=prices,
            reported_total_tokens=fx.get("reported_total_tokens"),
        )
        got = set(result.codes())
        want = set(fx["expected"])
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)

        mark = "OK " if got == want else "XX "
        print(f"\n{mark}{fx['name']}")
        print(f"    model={result.model}  provider={result.provider}  "
              f"correct_cost=${result.correct_cost:.6f}")
        if not result.findings:
            print("    (no discrepancies)")
        for finding in result.findings:
            sign = "+" if finding.usd_delta_per_call >= 0 else "-"
            print(f"    [{finding.severity:<6}] {finding.code}: {finding.detail}")
            print(f"             bill delta {sign}${abs(finding.usd_delta_per_call):.6f}/call")
            if finding.usd_delta_per_call > 0:
                overbill_per_call += finding.usd_delta_per_call
            else:
                underbill_per_call += -finding.usd_delta_per_call

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0

    print("\n" + "=" * 78)
    print("Detection vs. hand-labeled fixtures")
    print("=" * 78)
    print(f"    findings: {tp} true positive, {fp} false positive, {fn} false negative")
    print(f"    precision {precision:.1%}   recall {recall:.1%}")
    print("\n    Dollar impact across these fixtures (illustrative token counts):")
    print(f"      overbilling risk : ${overbill_per_call:.6f}/call  "
          f"-> ${overbill_per_call * SCALE:,.2f} per {SCALE:,} calls")
    print(f"      revenue leak     : ${underbill_per_call:.6f}/call  "
          f"-> ${underbill_per_call * SCALE:,.2f} per {SCALE:,} calls")

    ok = (fp == 0 and fn == 0)
    print("\n    RESULT:", "all fixtures classified correctly" if ok
          else "MISMATCH -- see XX rows above")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
