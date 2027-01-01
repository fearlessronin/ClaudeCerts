"""Offline tests for the token meter's calculator: cache strategies and the break-even case."""

import pytest

from ccarp.apps.token_meter.calc import cheapest, compare
from ccarp.core.config import load_config, load_model


def _haiku_45():  # type: ignore[no-untyped-def]
    return load_model(load_config(), "haiku_4_5")


def test_steady_traffic_writes_once_and_reads_the_rest() -> None:
    strategies = {s.name: s for s in compare(_haiku_45(), 4600, 300, 200, calls_per_hour=60)}
    assert strategies["5-minute cache"].writes_per_hour == 1
    assert strategies["5-minute cache"].reads_per_hour == 59
    assert strategies["1-hour cache"].writes_per_hour == 1


def test_sparse_traffic_writes_every_call_when_the_gap_exceeds_the_ttl() -> None:
    strategies = {s.name: s for s in compare(_haiku_45(), 4600, 300, 200, calls_per_hour=1)}
    # One call an hour: the gap (3600 s) is longer than the 5-minute TTL, so every call writes.
    assert strategies["5-minute cache"].writes_per_hour == 1
    assert strategies["5-minute cache"].reads_per_hour == 0


def test_no_cache_is_billed_as_ordinary_input_with_no_cache_counts() -> None:
    no_cache = compare(_haiku_45(), 4600, 300, 200, calls_per_hour=60)[0]
    assert no_cache.name == "no cache"
    assert (no_cache.writes_per_hour, no_cache.reads_per_hour) == (0, 0)
    assert no_cache.calls_per_hour == 60


def test_caching_costs_more_than_it_saves_for_one_call_an_hour() -> None:
    strategies = compare(_haiku_45(), 4600, 300, 200, calls_per_hour=1)
    assert cheapest(strategies).name == "no cache"


def test_caching_saves_money_at_steady_traffic() -> None:
    strategies = compare(_haiku_45(), 4600, 300, 200, calls_per_hour=60)
    no_cache = strategies[0]
    assert cheapest(strategies).cost_per_hour_usd < no_cache.cost_per_hour_usd


def test_one_hour_write_is_twice_the_base_input_price() -> None:
    model = _haiku_45()
    one_hour = compare(model, 1_000_000, 0, 0, calls_per_hour=1)[2]
    # One call an hour, 1M-token prefix: one 1-hour write at 2x base input is $2.00.
    assert one_hour.cost_per_hour_usd == pytest.approx(2 * model.price.input)


def test_zero_calls_per_hour_is_rejected() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        compare(_haiku_45(), 4600, 300, 200, calls_per_hour=0)
