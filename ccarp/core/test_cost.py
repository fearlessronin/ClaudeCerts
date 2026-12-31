"""Offline tests for cost estimates and the per-run budget."""

import pytest

from ccarp.core.config import Price
from ccarp.core.cost import Budget, BudgetExceeded, estimate_cost


def test_estimate_uses_price_per_million_tokens() -> None:
    cost = estimate_cost(Price(input=1.00, output=5.00), input_tokens=1_000_000, output_tokens=0)
    assert cost == pytest.approx(1.00)


def test_estimate_adds_input_and_output() -> None:
    cost = estimate_cost(Price(input=1.00, output=5.00), input_tokens=500_000, output_tokens=100_000)
    assert cost == pytest.approx(0.50 + 0.50)


def test_budget_stops_when_spend_passes_the_limit() -> None:
    budget = Budget(limit_usd=0.50)
    budget.add(0.40)
    with pytest.raises(BudgetExceeded, match="over the \\$0.50 limit"):
        budget.add(0.20)
