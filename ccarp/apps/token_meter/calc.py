"""Offline calculator: cost per hour with no cache, a 5-minute cache, and a 1-hour cache.

Assumptions, stated once so the numbers can be checked:
- Calls arrive evenly spaced, every 3600 / calls_per_hour seconds.
- A cache hit refreshes the cache's time to live. So with a steady stream of calls,
  the cache is written once and then read, as long as each gap is shorter than the TTL.
- If the gap is longer than the TTL, the cache expires, and every call writes it again.
- The cacheable prefix is P tokens, the uncached suffix is S tokens, and output is O tokens.
- A 1-hour write costs 2x the base input price (from the pricing table).
"""

from __future__ import annotations

from dataclasses import dataclass

from ccarp.core.config import Model

FIVE_MINUTES_S = 300
ONE_HOUR_S = 3600


@dataclass(frozen=True)
class Strategy:
    name: str
    writes_per_hour: int  # calls that wrote the cache (0 with no cache)
    reads_per_hour: int  # calls that read the cache (0 with no cache)
    calls_per_hour: int
    cost_per_hour_usd: float

    @property
    def cost_per_1000_calls_usd(self) -> float:
        return self.cost_per_hour_usd / self.calls_per_hour * 1000 if self.calls_per_hour else 0.0


def compare(model: Model, prefix_tokens: int, suffix_tokens: int, output_tokens: int,
            calls_per_hour: int) -> list[Strategy]:
    """Return the three strategies for one model at one call rate."""
    if calls_per_hour <= 0:
        raise ValueError("calls_per_hour must be at least 1")
    price = model.price
    gap = ONE_HOUR_S / calls_per_hour
    uncached_and_output = suffix_tokens * price.input + output_tokens * price.output
    strategies = [_no_cache(calls_per_hour, prefix_tokens, uncached_and_output, price.input)]
    strategies.append(_cached("5-minute cache", calls_per_hour, gap, FIVE_MINUTES_S,
                              prefix_tokens, uncached_and_output, price.cache_write, price.cache_read))
    strategies.append(_cached("1-hour cache", calls_per_hour, gap, ONE_HOUR_S,
                              prefix_tokens, uncached_and_output, 2 * price.input, price.cache_read))
    return strategies


def _no_cache(calls: int, prefix: int, uncached_and_output: float, input_price: float) -> Strategy:
    per_call = (prefix * input_price + uncached_and_output) / 1_000_000
    return Strategy("no cache", 0, 0, calls, calls * per_call)


def _cached(name: str, calls: int, gap_s: float, ttl_s: float, prefix: int,
            uncached_and_output: float, write_price: float, read_price: float) -> Strategy:
    if gap_s <= ttl_s:
        writes, reads = 1, calls - 1  # the cache stays warm; one write, then reads
    else:
        writes, reads = calls, 0  # the cache expires between calls; every call writes
    cost = (writes * (prefix * write_price + uncached_and_output)
            + reads * (prefix * read_price + uncached_and_output)) / 1_000_000
    return Strategy(name, writes, reads, calls, cost)


def cheapest(strategies: list[Strategy]) -> Strategy:
    return min(strategies, key=lambda s: s.cost_per_hour_usd)
