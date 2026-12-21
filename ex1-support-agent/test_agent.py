"""Tests for the agentic loop, retries, and the refund hook. A fake client replaces the API."""

from __future__ import annotations

import json
from types import SimpleNamespace as NS
from typing import Any

import pytest

from agent import MAX_TURNS, AgentError, run_agent
from tools import SAMPLE_ORDERS, OrderService, build_handlers


class FakeMessages:
    def __init__(self, scripted: list[Any]) -> None:
        self._scripted = list(scripted)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return self._scripted.pop(0)


class FakeClient:
    def __init__(self, scripted: list[Any]) -> None:
        self.messages = FakeMessages(scripted)


def text(value: str) -> Any:
    return NS(type="text", text=value)


def tool(block_id: str, name: str, tool_input: dict[str, Any]) -> Any:
    return NS(type="tool_use", id=block_id, name=name, input=tool_input)


def reply(stop_reason: str, *blocks: Any) -> Any:
    return NS(stop_reason=stop_reason, content=list(blocks))


def handlers(timeouts: int = 0):
    return build_handlers(OrderService(SAMPLE_ORDERS, timeouts=timeouts))


def tool_results_sent(client: FakeClient) -> list[dict[str, Any]]:
    """The tool_result blocks the loop sent back on its last request."""
    return client.messages.calls[-1]["messages"][-1]["content"]


def test_end_turn_returns_text() -> None:
    client = FakeClient([reply("end_turn", text("Hello"))])
    assert run_agent(client, "m", "hi", handlers()) == "Hello"


def test_tool_use_then_end_turn_feeds_result_back() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "A100"})),
        reply("end_turn", text("Your order was delivered.")),
    ])
    answer = run_agent(client, "m", "where is A100?", handlers())

    assert answer == "Your order was delivered."
    [result] = tool_results_sent(client)
    assert result["tool_use_id"] == "t1"
    assert result["is_error"] is False
    assert json.loads(result["content"])["status"] == "delivered"


def test_unexpected_stop_reason_raises() -> None:
    client = FakeClient([reply("max_tokens", text("cut off"))])
    with pytest.raises(AgentError, match="max_tokens"):
        run_agent(client, "m", "hi", handlers())


def test_multi_concern_message_runs_every_tool_in_one_turn() -> None:
    client = FakeClient([
        reply(
            "tool_use",
            tool("t1", "lookup_order", {"order_id": "A100"}),
            tool("t2", "search_orders", {"customer_email": "ana@example.com"}),
        ),
        reply("end_turn", text("Both handled.")),
    ])
    run_agent(client, "m", "two things", handlers())

    results = tool_results_sent(client)
    assert [r["tool_use_id"] for r in results] == ["t1", "t2"]


def test_transient_error_is_retried_and_recovers() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "A100"})),
        reply("end_turn", text("ok")),
    ])
    run_agent(client, "m", "hi", handlers(timeouts=1))

    [result] = tool_results_sent(client)
    assert result["is_error"] is False
    assert json.loads(result["content"])["status"] == "delivered"


def test_validation_error_is_returned_to_model_not_retried() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "ZZZ9"})),
        reply("end_turn", text("I couldn't find that order.")),
    ])
    run_agent(client, "m", "hi", handlers())

    [result] = tool_results_sent(client)
    assert result["is_error"] is True
    assert json.loads(result["content"])["errorCategory"] == "validation"


def test_refund_over_limit_is_redirected_to_escalation() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "issue_refund", {"order_id": "B200", "amount": 250.0})),
        reply("end_turn", text("Sent to a human for approval.")),
    ])
    run_agent(client, "m", "refund B200", handlers())

    [result] = tool_results_sent(client)
    payload = json.loads(result["content"])
    assert payload["redirected_to_human"] is True
    assert payload["ticket_id"] == "ESC-1001"
    assert "refunded" not in payload  # the refund itself never ran


def test_refund_under_limit_runs_directly() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "issue_refund", {"order_id": "A100", "amount": 40.0})),
        reply("end_turn", text("Refund issued.")),
    ])
    run_agent(client, "m", "refund A100", handlers())

    payload = json.loads(tool_results_sent(client)[0]["content"])
    assert payload["status"] == "refund_issued"
    assert "redirected_to_human" not in payload


def test_loop_stops_after_max_turns() -> None:
    looping = [reply("tool_use", tool(f"t{i}", "lookup_order", {"order_id": "A100"})) for i in range(MAX_TURNS)]
    with pytest.raises(AgentError, match="No final answer"):
        run_agent(FakeClient(looping), "m", "loop forever", handlers())
