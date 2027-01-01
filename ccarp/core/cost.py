"""Cost estimate and a per-run budget. Estimates use the prices in config.yaml."""

from __future__ import annotations

from ccarp.core.config import Price


class BudgetExceeded(RuntimeError):
    pass


def estimate_cost(
    price: Price,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    multiplier: float = 1.0,
) -> float:
    """Estimate USD for one call or a whole run.

    input_tokens is the uncached input only. Cache writes and reads are billed at their own prices.
    multiplier covers surcharges such as the 1.1x for inference_geo "us".
    """
    base = (
        input_tokens * price.input
        + output_tokens * price.output
        + cache_write_tokens * price.cache_write
        + cache_read_tokens * price.cache_read
    )
    return base * multiplier / 1_000_000


def usage_tokens(usage: object) -> dict[str, int]:
    """Read the four token counts from an API usage object (or dict-like) as plain ints."""
    def pick(name: str) -> int:
        value = usage.get(name) if isinstance(usage, dict) else getattr(usage, name, 0)
        return int(value or 0)

    return {
        "input_tokens": pick("input_tokens"),
        "output_tokens": pick("output_tokens"),
        "cache_write_tokens": pick("cache_creation_input_tokens"),
        "cache_read_tokens": pick("cache_read_input_tokens"),
    }


class Budget:
    def __init__(self, limit_usd: float) -> None:
        self.limit_usd = limit_usd
        self.spent_usd = 0.0

    def add(self, cost_usd: float) -> None:
        self.spent_usd += cost_usd
        if self.spent_usd > self.limit_usd:
            raise BudgetExceeded(
                f"estimated spend ${self.spent_usd:.4f} is over the ${self.limit_usd:.2f} limit"
            )
