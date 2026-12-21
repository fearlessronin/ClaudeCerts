"""Tests for tool schemas, structured errors, and handlers. No network, no API key."""

from __future__ import annotations

from tools import SAMPLE_ORDERS, TOOL_SCHEMAS, OrderService, build_handlers, run_tool


def make_handlers(timeouts: int = 0):
    return build_handlers(OrderService(SAMPLE_ORDERS, timeouts=timeouts))


def test_tool_names_are_unique() -> None:
    names = [tool["name"] for tool in TOOL_SCHEMAS]
    assert len(names) == len(set(names))


def test_similar_tools_point_to_each_other() -> None:
    """lookup_order and search_orders overlap, so each description must name the other."""
    by_name = {tool["name"]: tool for tool in TOOL_SCHEMAS}
    assert "search_orders" in by_name["lookup_order"]["description"]
    assert "lookup_order" in by_name["search_orders"]["description"]


def test_refund_description_no_longer_claims_confirmation_rule() -> None:
    """The rule is enforced in code now, so the description must not be the only guard."""
    by_name = {tool["name"]: tool for tool in TOOL_SCHEMAS}
    assert "only call this after confirming" not in by_name["issue_refund"]["description"]
    assert "verify_customer" in by_name["issue_refund"]["description"]


def test_lookup_returns_order() -> None:
    result = run_tool("lookup_order", {"order_id": "A100"}, make_handlers())
    assert "isError" not in result
    assert result["status"] == "delivered"


def test_lookup_unknown_id_is_non_retryable_validation_error() -> None:
    result = run_tool("lookup_order", {"order_id": "ZZZ9"}, make_handlers())
    assert result["isError"] is True
    assert result["errorCategory"] == "validation"
    assert result["isRetryable"] is False


def test_search_returns_all_orders_for_customer() -> None:
    result = run_tool("search_orders", {"customer_email": "ana@example.com"}, make_handlers())
    assert sorted(o["order_id"] for o in result["orders"]) == ["A100", "C300"]


def test_search_rejects_non_email() -> None:
    result = run_tool("search_orders", {"customer_email": "ana"}, make_handlers())
    assert result["errorCategory"] == "validation"


def test_transient_error_is_retryable() -> None:
    result = run_tool("lookup_order", {"order_id": "A100"}, make_handlers(timeouts=1))
    assert result["errorCategory"] == "transient"
    assert result["isRetryable"] is True


def test_refund_over_total_is_validation_error() -> None:
    result = run_tool("issue_refund", {"order_id": "A100", "amount": 500}, make_handlers())
    assert result["errorCategory"] == "validation"


def test_refund_amount_must_be_a_number() -> None:
    result = run_tool("issue_refund", {"order_id": "A100", "amount": "40"}, make_handlers())
    assert result["errorCategory"] == "validation"


def test_refund_on_processing_order_is_business_error_not_retryable() -> None:
    result = run_tool("issue_refund", {"order_id": "C300", "amount": 50}, make_handlers())
    assert result["errorCategory"] == "business"
    assert result["isRetryable"] is False
    assert "processing" in result["message"]


def test_verify_by_exact_email_returns_verified() -> None:
    result = run_tool("verify_customer", {"email": "ben@example.com"}, make_handlers())
    assert result == {"verified": True, "email": "ben@example.com", "name": "Ben Carter"}


def test_verify_by_name_never_verifies_and_leaks_no_emails() -> None:
    result = run_tool("verify_customer", {"name": "Sam Ortiz"}, make_handlers())
    assert result["verified"] is False
    assert result["matches_found"] == 2
    assert "email" not in result
    assert "sam.ortiz" not in str(result)


def test_verify_needs_exactly_one_identifier() -> None:
    neither = run_tool("verify_customer", {}, make_handlers())
    both = run_tool("verify_customer", {"email": "ana@example.com", "name": "Ana Lopez"}, make_handlers())
    assert neither["errorCategory"] == "validation"
    assert both["errorCategory"] == "validation"


def test_unknown_tool_is_reported_not_raised() -> None:
    result = run_tool("delete_everything", {}, make_handlers())
    assert result["isError"] is True


def test_missing_argument_is_validation_error() -> None:
    result = run_tool("lookup_order", {}, make_handlers())
    assert result["errorCategory"] == "validation"
