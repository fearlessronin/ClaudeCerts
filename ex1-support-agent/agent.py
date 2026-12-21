"""Agentic loop: call Claude, run any tools it requests, and repeat until it ends its turn.

Control flow depends only on response.stop_reason. We never parse response text to decide
what happens next.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from hooks import HookDecision, refund_limit_hook
from tools import TOOL_SCHEMAS, Handler, run_tool

MAX_OUTPUT_TOKENS = 1024
MAX_TURNS = 8  # guard: stop a runaway loop
MAX_RETRIES = 2  # extra attempts for errors marked isRetryable

Hook = Callable[[str, dict[str, Any]], HookDecision]


class AgentError(RuntimeError):
    """The loop ended without a usable final answer."""


def run_agent(
    client: Any,
    model: str,
    user_message: str,
    handlers: dict[str, Handler],
    hook: Hook = refund_limit_hook,
) -> str:
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]

    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            return _text_of(response)

        if response.stop_reason != "tool_use":
            # e.g. "max_tokens": the answer was cut off, so there is no usable result.
            raise AgentError(f"Stopped with stop_reason={response.stop_reason!r}")

        # Keep Claude's turn in history, then answer every tool_use block in one user message.
        messages.append({"role": "assistant", "content": response.content})
        results = [
            _run_block(block, handlers, hook)
            for block in response.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": results})

    raise AgentError(f"No final answer after {MAX_TURNS} turns")


def _run_block(block: Any, handlers: dict[str, Handler], hook: Hook) -> dict[str, Any]:
    decision = hook(block.name, block.input)
    result = _with_retries(decision.tool_name, decision.tool_input, handlers)
    if decision.redirected:
        result = {**result, "redirected_to_human": True}
    return {
        "type": "tool_result",
        "tool_use_id": block.id,
        "content": json.dumps(result),
        "is_error": bool(result.get("isError")),
    }


def _with_retries(name: str, tool_input: dict[str, Any], handlers: dict[str, Handler]) -> dict[str, Any]:
    """Retry only when the error is marked retryable. Business errors go back to the model."""
    result = run_tool(name, tool_input, handlers)
    for _ in range(MAX_RETRIES):
        if not (result.get("isError") and result.get("isRetryable")):
            break
        result = run_tool(name, tool_input, handlers)
    return result


def _text_of(response: Any) -> str:
    return "".join(block.text for block in response.content if block.type == "text")
