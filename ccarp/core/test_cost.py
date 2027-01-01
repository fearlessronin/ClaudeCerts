"""Offline tests for cost estimates and the per-run budget."""

from types import SimpleNamespace

import pytest

from ccarp.core.config import Price
from ccarp.core.cost import Budget, BudgetExceeded, estimate_cost, usage_tokens


def test_estimate_uses_price_per_million_tokens() -> None:
    cost = estimate_cost(Price(input=1.00, output=5.00), input_tokens=1_000_000, output_tokens=0)
    assert cost == pytest.approx(1.00)


def test_estimate_adds_input_and_output() -> None:
    cost = estimate_cost(Price(input=1.00, output=5.00), input_tokens=500_000, output_tokens=100_000)
    assert cost == pytest.approx(0.50 + 0.50)


HAIKU_55 = Price(input=0.10, output=0.50, cache_write=0.125, cache_read=0.01)


def test_cache_writes_and_reads_are_billed_at_their_own_prices() -> None:
    cost = estimate_cost(HAIKU_55, input_tokens=0, output_tokens=0,
                         cache_write_tokens=1_000_000, cache_read_tokens=1_000_000)
    assert cost == pytest.approx(0.125 + 0.01)


def test_cache_tokens_add_to_uncached_input_and_output() -> None:
    cost = estimate_cost(HAIKU_55, input_tokens=100_000, output_tokens=10_000,
                         cache_write_tokens=200_000, cache_read_tokens=700_000)
    expected = (100_000 * 0.10 + 10_000 * 0.50 + 200_000 * 0.125 + 700_000 * 0.01) / 1_000_000
    assert cost == pytest.approx(expected)


def test_multiplier_applies_to_every_price_category() -> None:
    plain = estimate_cost(HAIKU_55, 100_000, 10_000, 200_000, 700_000)
    us_only = estimate_cost(HAIKU_55, 100_000, 10_000, 200_000, 700_000, multiplier=1.1)
    assert us_only == pytest.approx(plain * 1.1)


def test_usage_tokens_reads_the_four_counts_from_an_api_object() -> None:
    usage = SimpleNamespace(input_tokens=5, output_tokens=7, cache_creation_input_tokens=11,
                            cache_read_input_tokens=13)
    assert usage_tokens(usage) == {"input_tokens": 5, "output_tokens": 7,
                                   "cache_write_tokens": 11, "cache_read_tokens": 13}


def test_usage_tokens_treats_missing_counts_as_zero() -> None:
    assert usage_tokens(None) == {"input_tokens": 0, "output_tokens": 0,
                                  "cache_write_tokens": 0, "cache_read_tokens": 0}


def test_budget_stops_when_spend_passes_the_limit() -> None:
    budget = Budget(limit_usd=0.50)
    budget.add(0.40)
    with pytest.raises(BudgetExceeded, match="over the \\$0.50 limit"):
        budget.add(0.20)
