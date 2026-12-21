"""Agentic loop: call Claude, run any tools it requests, and repeat until it ends its turn.

Control flow depends only on response.stop_reason. We never parse response text to decide
what happens next.
"""

from __future__ import annotations

import json
from typing import Any

from hooks import Hook, make_refund_guard
from prompts import SYSTEM_PROMPT
from tools import TOOL_SCHEMAS, Handler, OrderService, SessionState, build_handlers, run_tool

MAX_OUTPUT_TOKENS = 1024
MAX_TURNS = 8  # guard: stop a runaway loop
MAX_RETRIES = 2  # extra attempts for errors marked isRetryable


class AgentError(RuntimeError):
    """The loop ended without a usable final answer."""


def run_agent(client: Any, model: str, user_message: str, service: OrderService) -> str:
    handlers = build_handlers(service)
    guard = make_refund_guard(service)
    state = SessionState()  # one per run: what the code has verified so far
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]

    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            system=SYSTEM_PROMPT,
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
            _run_block(block, handlers, guard, state)
            for block in response.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": results})

    raise AgentError(f"No final answer after {MAX_TURNS} turns")


def _run_block(block: Any, handlers: dict[str, Handler], guard: Hook, state: SessionState) -> dict[str, Any]:
    decision = guard(block.name, block.input, state)

    if decision.blocked_result is not None:
        result = decision.blocked_result  # the tool never runs
    else:
        result = _with_retries(decision.tool_name, decision.tool_input, handlers)
        if decision.redirected:
            result = {**result, "redirected_to_human": True}
        if block.name == "verify_customer" and result.get("verified") is True:
            state.verified_email = result["email"]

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
