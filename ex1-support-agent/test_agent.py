"""Tests for the agentic loop, retries, verification, ownership, and escalation.

A fake client replaces the API, so these run offline.
"""

from __future__ import annotations

import json
from types import SimpleNamespace as NS
from typing import Any

import pytest

from agent import MAX_TURNS, AgentError, run_agent
from prompts import SYSTEM_PROMPT
from tools import SAMPLE_ORDERS, OrderService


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


def service(timeouts: int = 0) -> OrderService:
    return OrderService(SAMPLE_ORDERS, timeouts=timeouts)


def results_sent(client: FakeClient) -> list[dict[str, Any]]:
    """The tool_result blocks the loop sent back on its last request."""
    return client.messages.calls[-1]["messages"][-1]["content"]


def _all_results(client: FakeClient) -> list[dict[str, Any]]:
    """Every tool_result the loop sent back during the run, in order."""
    history = client.messages.calls[-1]["messages"]
    blocks = [b for m in history if isinstance(m["content"], list) for b in m["content"]]
    return [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_result"]


def payload(client: FakeClient, index: int = 0) -> dict[str, Any]:
    return json.loads(results_sent(client)[index]["content"])


def verify_then(*blocks: Any) -> list[Any]:
    """Scripted turns: verify ana by email, then the given tool turns, then a final answer."""
    return [
        reply("tool_use", tool("v1", "verify_customer", {"email": "ana@example.com"})),
        *blocks,
    ]


# --- loop control -------------------------------------------------------------

def test_end_turn_returns_text() -> None:
    client = FakeClient([reply("end_turn", text("Hello"))])
    assert run_agent(client, "m", "hi", service()) == "Hello"


def test_tool_use_then_end_turn_feeds_result_back() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "A100"})),
        reply("end_turn", text("Your order was delivered.")),
    ])
    assert run_agent(client, "m", "where is A100?", service()) == "Your order was delivered."

    [result] = results_sent(client)
    assert result["tool_use_id"] == "t1"
    assert result["is_error"] is False
    assert json.loads(result["content"])["status"] == "delivered"


def test_unexpected_stop_reason_raises() -> None:
    client = FakeClient([reply("max_tokens", text("cut off"))])
    with pytest.raises(AgentError, match="max_tokens"):
        run_agent(client, "m", "hi", service())


def test_loop_stops_after_max_turns() -> None:
    looping = [reply("tool_use", tool(f"t{i}", "lookup_order", {"order_id": "A100"})) for i in range(MAX_TURNS)]
    with pytest.raises(AgentError, match="No final answer"):
        run_agent(FakeClient(looping), "m", "loop forever", service())


def test_multi_concern_message_runs_every_tool_in_one_turn() -> None:
    client = FakeClient([
        reply("tool_use", tool("v1", "verify_customer", {"email": "ana@example.com"})),
        reply(
            "tool_use",
            tool("t1", "lookup_order", {"order_id": "A100"}),
            tool("t2", "search_orders", {"customer_email": "ana@example.com"}),
        ),
        reply("end_turn", text("Both handled.")),
    ])
    run_agent(client, "m", "two things", service())
    assert [r["tool_use_id"] for r in results_sent(client)] == ["t1", "t2"]


def test_search_orders_before_verification_is_blocked() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "search_orders", {"customer_email": "ana@example.com"})),
        reply("end_turn", text("Please verify first.")),
    ])
    run_agent(client, "m", "my orders", service())
    body = payload(client, 0)
    assert body["errorCategory"] == "permission"
    assert "orders" not in body


def test_search_orders_for_another_email_is_blocked() -> None:
    client = FakeClient([
        reply("tool_use", tool("v1", "verify_customer", {"email": "ana@example.com"})),
        reply("tool_use", tool("t2", "search_orders", {"customer_email": "ben@example.com"})),
        reply("end_turn", text("I can only list your own orders.")),
    ])
    run_agent(client, "m", "show ben's orders", service())
    assert payload(client, 0)["errorCategory"] == "permission"


def test_system_prompt_is_passed_on_every_call() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "A100"})),
        reply("end_turn", text("done")),
    ])
    run_agent(client, "m", "hi", service())
    assert all(call["system"] == SYSTEM_PROMPT for call in client.messages.calls)


# --- structured errors --------------------------------------------------------

def test_transient_error_is_retried_and_recovers() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "A100"})),
        reply("end_turn", text("ok")),
    ])
    run_agent(client, "m", "hi", service(timeouts=1))

    [result] = results_sent(client)
    assert result["is_error"] is False
    assert json.loads(result["content"])["status"] == "delivered"


def test_validation_error_is_returned_to_model() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "lookup_order", {"order_id": "ZZZ9"})),
        reply("end_turn", text("I couldn't find that order.")),
    ])
    run_agent(client, "m", "hi", service())

    [result] = results_sent(client)
    assert result["is_error"] is True
    assert json.loads(result["content"])["errorCategory"] == "validation"


def test_processing_order_refund_is_business_error_not_retried() -> None:
    client = FakeClient(verify_then(
        reply("tool_use", tool("t2", "issue_refund", {"order_id": "C300", "amount": 50.0})),
        reply("end_turn", text("Not yet refundable.")),
    ))
    run_agent(client, "m", "refund C300", service())

    refund = payload(client, 0)
    assert refund["errorCategory"] == "business"
    assert refund["isRetryable"] is False


# --- verification and ownership (enforced in the hook) -------------------------

def test_refund_before_verification_is_blocked_and_handler_not_run() -> None:
    client = FakeClient([
        reply("tool_use", tool("t1", "issue_refund", {"order_id": "A100", "amount": 40.0})),
        reply("end_turn", text("I need to verify you first.")),
    ])
    run_agent(client, "m", "refund A100", service())

    [result] = results_sent(client)
    assert result["is_error"] is True
    body = json.loads(result["content"])
    assert body["errorCategory"] == "permission"
    assert body["isRetryable"] is False
    assert "verify_customer" in body["message"]
    assert "refunded" not in body


def test_refund_on_another_customers_order_is_blocked() -> None:
    client = FakeClient(verify_then(
        reply("tool_use", tool("t2", "issue_refund", {"order_id": "B200", "amount": 50.0})),
        reply("end_turn", text("That order isn't on your account.")),
    ))
    run_agent(client, "m", "refund B200", service())

    body = payload(client, 0)
    assert body["errorCategory"] == "permission"
    assert "refunded" not in body


def test_refund_under_limit_runs_after_verification() -> None:
    client = FakeClient(verify_then(
        reply("tool_use", tool("t2", "issue_refund", {"order_id": "A100", "amount": 40.0})),
        reply("end_turn", text("Refund issued.")),
    ))
    run_agent(client, "m", "refund A100", service())

    body = payload(client, 0)
    assert body["status"] == "refund_issued"
    assert "redirected_to_human" not in body


def test_name_matching_two_customers_does_not_verify() -> None:
    """A name verifies nothing, so the session stays unverified and the refund is blocked."""
    client = FakeClient([
        reply("tool_use", tool("v1", "verify_customer", {"name": "Sam Ortiz"})),
        reply("tool_use", tool("t2", "issue_refund", {"order_id": "A100", "amount": 40.0})),
        reply("end_turn", text("Please give me your email address.")),
    ])
    run_agent(client, "m", "I'm Sam Ortiz, refund A100", service())

    # Shared history: [user, assistant, results(verify), assistant, results(refund)].
    verify_result, refund_result = (json.loads(r["content"]) for r in _all_results(client))
    assert verify_result["verified"] is False
    assert refund_result["errorCategory"] == "permission"


# --- escalation ---------------------------------------------------------------

def test_refund_over_limit_is_redirected_with_full_handoff() -> None:
    client = FakeClient([
        reply("tool_use", tool("v1", "verify_customer", {"email": "ben@example.com"})),
        reply("tool_use", tool("t2", "issue_refund", {"order_id": "B200", "amount": 250.0})),
        reply("end_turn", text("Sent to a human for approval.")),
    ])
    run_agent(client, "m", "refund B200 for 250", service())

    body = payload(client, 0)
    assert body["redirected_to_human"] is True
    assert body["ticket_id"] == "ESC-1001"
    assert "refunded" not in body

    handoff = body["handoff"]
    for field in ("reason", "customer_email", "issue", "root_cause", "amount", "recommended_action"):
        assert field in handoff, f"handoff is missing {field}"
    assert handoff["reason"] == "refund_over_limit"
    assert handoff["customer_email"] == "ben@example.com"
    assert handoff["amount"] == 250.0
