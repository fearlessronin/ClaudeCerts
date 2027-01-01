"""Hand-written Messages API loop. It branches on stop_reason and stops after a fixed number of turns."""

from __future__ import annotations

import time
from typing import Any

from ccarp.apps.contract_desk.tools import TOOL_SCHEMAS, RecordStore, run_tool
from ccarp.core.client import request_extras
from ccarp.core.config import Surface
from ccarp.core.cost import estimate_cost, usage_tokens
from ccarp.core.trace import Trace

MAX_ITERATIONS = 8  # the guard: the loop cannot run forever
MODEL_MAX_TOKENS = 1024


def run_messages_loop(
    client: Any,
    surface: Surface,
    system: str,
    user_text: str,
    store: RecordStore,
    trace: Trace,
) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_text}]
    usage = {"input_tokens": 0, "output_tokens": 0, "cache_write_tokens": 0, "cache_read_tokens": 0}
    tool_log: list[str] = []

    for iteration in range(1, MAX_ITERATIONS + 1):
        started = time.perf_counter()
        response = client.messages.create(
            model=surface.model_id,
            max_tokens=MODEL_MAX_TOKENS,
            system=system,
            tools=TOOL_SCHEMAS,
            messages=messages,
            **request_extras(surface),
        )
        latency = round(time.perf_counter() - started, 3)
        call = usage_tokens(getattr(response, "usage", None))
        for key, value in call.items():
            usage[key] += value
        trace.write({
            "event": "model_call", "runtime": "messages_loop", "provider": surface.provider,
            "region": surface.region, "model": surface.model_id, "iteration": iteration,
            "latency_s": latency, "stop_reason": response.stop_reason,
            **call, "cost_usd": _call_cost(surface, call),
        })

        # Branch on stop_reason, never on the text of the response.
        if response.stop_reason == "end_turn":
            return _result(response, usage, tool_log, iteration, stop_reason="end_turn")
        if response.stop_reason != "tool_use":
            return _result(response, usage, tool_log, iteration, stop_reason=response.stop_reason)

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": _run_tool_blocks(response, store, trace, tool_log)})

    trace.write({"event": "guard", "runtime": "messages_loop", "reason": "max_iterations"})
    return {"text": "", "stop_reason": "max_iterations", "iterations": MAX_ITERATIONS,
            "tool_calls": tool_log, "usage": usage}


def _run_tool_blocks(response: Any, store: RecordStore, trace: Trace, tool_log: list[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for block in response.content:
        if getattr(block, "type", None) != "tool_use":
            continue
        output = run_tool(block.name, dict(block.input), store)
        tool_log.append(block.name)
        trace.write({"event": "tool_call", "runtime": "messages_loop", "tool": block.name})
        results.append({
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": str(output),
            "is_error": output.get("status") == "error",
        })
    return results


def _call_cost(surface: Surface, call: dict[str, int]) -> float | None:
    if surface.price is None:
        return None
    return estimate_cost(surface.price, call["input_tokens"], call["output_tokens"],
                         call["cache_write_tokens"], call["cache_read_tokens"], surface.price_multiplier)


def _result(response: Any, usage: dict[str, int], tool_log: list[str], iteration: int, stop_reason: str) -> dict[str, Any]:
    text = "".join(getattr(block, "text", "") for block in response.content if getattr(block, "type", None) == "text")
    return {"text": text, "stop_reason": stop_reason, "iterations": iteration,
            "tool_calls": tool_log, "usage": usage}
