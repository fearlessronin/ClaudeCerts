"""Token meter: build a prompt in a fixed order, place one cache breakpoint, and measure each call.

Order of the prompt, stable content first and changing content last:
  1. instructions   (the system text; stable)
  2. reference      (the playbook; stable, and where the cache breakpoint normally sits)
  3. schema         (output_config.format; stable, counted for the breakdown)
  4. item           (the one contract; changes every call, never cached)
"""

from __future__ import annotations

import statistics
import time
from dataclasses import dataclass
from typing import Any

from ccarp.core.config import Model
from ccarp.core.cost import estimate_cost, usage_tokens


@dataclass(frozen=True)
class Prompt:
    instructions: str
    reference: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class CallStats:
    model: str
    input_tokens: int  # uncached input only
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    latency_s: float
    cost_usd: float
    stop_reason: str
    text: str

    @property
    def total_input(self) -> int:
        """Every input token the call was charged for, cached or not."""
        return self.input_tokens + self.cache_write_tokens + self.cache_read_tokens


def build_system(prompt: Prompt, breakpoint_after: str | None = "reference") -> list[dict[str, Any]]:
    """The system blocks, with one cache breakpoint after the named block.

    breakpoint_after is "instructions", "reference", or None for no breakpoint at all.
    A breakpoint caches everything up to and including its block.
    """
    blocks: list[dict[str, Any]] = [
        {"type": "text", "text": prompt.instructions},
        {"type": "text", "text": prompt.reference},
    ]
    if breakpoint_after is not None:
        if breakpoint_after not in ("instructions", "reference"):
            raise ValueError(f"breakpoint_after must be 'instructions', 'reference' or None, not {breakpoint_after!r}")
        index = 0 if breakpoint_after == "instructions" else 1
        blocks[index]["cache_control"] = {"type": "ephemeral"}
    return blocks


def output_config(model: Model, schema: dict[str, Any]) -> dict[str, Any]:
    """The structured-output format, plus the effort level when the model takes one."""
    config: dict[str, Any] = {"format": {"type": "json_schema", "schema": schema}}
    if model.effort is not None:
        config["effort"] = model.effort
    return config


def user_message(item: str) -> list[dict[str, Any]]:
    return [{"role": "user", "content": [{"type": "text", "text": f"Contract:\n{item}"}]}]


def measure_call(client: Any, model: Model, prompt: Prompt, item: str,
                 breakpoint_after: str | None = "reference", max_tokens: int = 4096) -> CallStats:
    """Make one call and return its token counts, latency, cost and text.

    Text is read from text blocks only, because a thinking block can come first.
    """
    started = time.perf_counter()
    response = client.messages.create(
        model=model.model_id,
        max_tokens=max_tokens,
        system=build_system(prompt, breakpoint_after),
        messages=user_message(item),
        output_config=output_config(model, prompt.schema),
    )
    latency = round(time.perf_counter() - started, 3)
    tokens = usage_tokens(response.usage)
    cost = estimate_cost(model.price, tokens["input_tokens"], tokens["output_tokens"],
                         tokens["cache_write_tokens"], tokens["cache_read_tokens"])
    text = "".join(getattr(block, "text", "") for block in response.content
                   if getattr(block, "type", None) == "text")
    return CallStats(model=model.name, input_tokens=tokens["input_tokens"],
                     output_tokens=tokens["output_tokens"],
                     cache_write_tokens=tokens["cache_write_tokens"],
                     cache_read_tokens=tokens["cache_read_tokens"],
                     latency_s=latency, cost_usd=cost, stop_reason=response.stop_reason, text=text)


def breakdown(client: Any, model: Model, prompt: Prompt, item: str) -> dict[str, int]:
    """Approximate tokens for each part of the prompt, from the token counting endpoint.

    Each part is counted alone and the empty-prompt baseline is subtracted.
    """
    baseline_messages = [{"role": "user", "content": "."}]
    baseline = _count(client, model, None, baseline_messages, None)
    return {
        "instructions": _count(client, model, [{"type": "text", "text": prompt.instructions}],
                               baseline_messages, None) - baseline,
        "reference": _count(client, model, [{"type": "text", "text": prompt.reference}],
                            baseline_messages, None) - baseline,
        "schema": _count(client, model, None, baseline_messages,
                         output_config(model, prompt.schema)) - baseline,
        "item": _count(client, model, None, user_message(item), None) - baseline,
    }


def _count(client: Any, model: Model, system: Any, messages: Any, config: Any) -> int:
    kwargs: dict[str, Any] = {"model": model.model_id, "messages": messages}
    if system is not None:
        kwargs["system"] = system
    if config is not None:
        kwargs["output_config"] = config
    return int(client.messages.count_tokens(**kwargs).input_tokens)


def summarise(stats: list[CallStats]) -> dict[str, float | int | str | None]:
    """Per-model figures: cache hit rate, latency, cost per call and per 1,000 calls."""
    if not stats:
        return {"calls": 0}
    total_input = sum(s.total_input for s in stats)
    reads = sum(s.cache_read_tokens for s in stats)
    latencies = [s.latency_s for s in stats]
    cost = sum(s.cost_usd for s in stats)
    return {
        "model": stats[0].model,
        "calls": len(stats),
        "cache_hit_rate": round(reads / total_input, 4) if total_input else 0.0,
        "median_latency_s": round(statistics.median(latencies), 3),
        "slowest_latency_s": round(max(latencies), 3),
        "cost_per_call_usd": round(cost / len(stats), 6),
        "cost_per_1000_calls_usd": round(cost / len(stats) * 1000, 2),
        "total_cost_usd": round(cost, 6),
    }
