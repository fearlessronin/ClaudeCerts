"""Cost estimate and a per-run budget. Estimates use the prices in config.yaml."""

from __future__ import annotations

from ccarp.core.config import Price


class BudgetExceeded(RuntimeError):
    pass


def estimate_cost(price: Price, input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * price.input + output_tokens * price.output) / 1_000_000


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
