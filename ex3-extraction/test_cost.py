"""Offline tests: pricing arithmetic, the batch discount, and the budget check."""

from __future__ import annotations

import pytest

from cost import BudgetExceeded, CostLog, Pricing, check_budget
from extract import Usage

PRICING = Pricing(input_per_mtok=1.0, output_per_mtok=5.0, batch_discount=0.5)


def test_usd_uses_per_million_token_rates() -> None:
    assert PRICING.usd(Usage(1_000_000, 0), batch=False) == pytest.approx(1.0)
    assert PRICING.usd(Usage(0, 1_000_000), batch=False) == pytest.approx(5.0)


def test_batch_requests_get_the_discount() -> None:
    assert PRICING.usd(Usage(1_000_000, 0), batch=True) == pytest.approx(0.5)


def test_budget_allows_spend_up_to_the_cap() -> None:
    check_budget(0.4, 0.1, 0.5, "ok")  # exactly at the cap is allowed


def test_budget_refuses_spend_over_the_cap() -> None:
    with pytest.raises(BudgetExceeded):
        check_budget(0.4, 0.2, 0.5, "too much")


def test_cost_log_totals_and_records_stage() -> None:
    log = CostLog()
    log.add("a.txt", "batch", Usage(100, 10), 0.001)
    log.add("a.txt", "retry", Usage(200, 20), 0.002)
    assert log.total_usd == pytest.approx(0.003)
    assert [e["stage"] for e in log.entries] == ["batch", "retry"]
    assert log.as_dict(0.5, "claude-haiku-5-5")["cap_usd"] == 0.5
