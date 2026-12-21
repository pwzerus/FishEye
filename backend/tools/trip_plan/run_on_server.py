"""Send the trip-plan prompts to the server's AI provider, never past a cap.

Run inside the backend container, which holds the key (never printed):
    python run_on_server.py bundles.json outputs.json 0.20

Before each call it adds that call's worst case (its whole prompt as
tokens, the provider's full output allowance, twice over for a retry) to
what is spent; if that would pass the cap, it stops. Spend is counted from
the tokens each reply reports, at the provider's list prices."""
from __future__ import annotations

import json
import sys

from app.core.config import get_settings
import app.services.llm.anthropic as _anthropic
from app.services.llm.anthropic import _FALLBACK_PRICE, _PRICES, AnthropicProvider
from app.services.llm.base import LLMUnavailable


def main(inp: str, out: str, cap: float, max_out: int = 6000, already: float = 0.0) -> int:
    # A plan with its thinking runs past the 2,000 tokens Ask allows; raise it
    # for this run only (complete() reads the module value at call time).
    _anthropic.MAX_OUTPUT_TOKENS = max_out
    s = get_settings()
    if (s.llm_provider or "").strip().lower() != "anthropic" or not s.llm_api_key:
        print("The AI provider here is not Anthropic with a key; nothing sent.")
        return 2
    model = s.llm_model if s.llm_model and not s.llm_model.startswith("gpt-") else None
    p = AnthropicProvider(s.llm_api_key, model=model)
    price_in, price_out = _PRICES.get(p.model, _FALLBACK_PRICE)
    cases = json.load(open(inp, encoding="utf-8"))
    spent, results = already, []
    for c in cases:
        if not c.get("system"):
            continue
        worst = 2 * ((len(c["system"]) + len(c["user"])) * price_in + max_out * price_out) / 1_000_000
        if spent + worst > cap:
            print(f"stopping before {c['id']}: ${spent:.4f} spent, this call could reach ${worst:.4f}")
            break
        try:
            r = p.complete(c["system"], c["user"])
        except LLMUnavailable as exc:
            results.append({"id": c["id"], "error": str(exc)})
            # A failed call may still have been billed: count its worst case.
            spent += worst / 2
            continue
        spent += r.estimated_cost_usd
        results.append({"id": c["id"], "cut": r.completion_tokens >= max_out, "text": r.text, "model": r.model, "in": r.prompt_tokens, "out": r.completion_tokens,
                        "cost": r.estimated_cost_usd, "ms": round(r.latency_ms)})
        print(f"{c['id']}: {r.prompt_tokens} in, {r.completion_tokens} out, ${r.estimated_cost_usd:.5f}, "
              f"{r.latency_ms / 1000:.1f} s; total ${spent:.4f}")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"model": p.model, "spent": spent, "results": results}, f, ensure_ascii=False)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"model": p.model, "spent": spent, "results": results}, f, ensure_ascii=False)
    print(f"done: {len(results)} plans, ${spent:.4f} in all (cap ${cap:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], float(sys.argv[3]),
                  int(sys.argv[4]) if len(sys.argv) > 4 else 6000,
                  float(sys.argv[5]) if len(sys.argv) > 5 else 0.0))
