"""Pre-tool hooks: code that runs before each tool call and can block, change, or redirect it.

The rules here are enforced in code. A prompt instruction can be ignored; these checks cannot.
Search checks: a customer's orders need a verified session, and only for the verified email.
Refund checks run in this order:
  1. no verified customer -> block (permission)
  2. order belongs to someone else -> block (permission)
  3. amount over the limit -> redirect to escalation
(The order-status check is a business error inside issue_refund itself.)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from tools import REFUND_LIMIT_USD, OrderService, SessionState, ToolError


@dataclass(frozen=True)
class HookDecision:
    tool_name: str
    tool_input: dict[str, Any]
    redirected: bool = False
    # When set, the tool is not run and this structured result goes back to the model.
    blocked_result: dict[str, Any] | None = None


Hook = Callable[[str, dict[str, Any], SessionState], HookDecision]


def make_refund_guard(service: OrderService) -> Hook:
    """Build the pre-tool hook for one service. Only issue_refund is guarded."""

    def guard(tool_name: str, tool_input: dict[str, Any], state: SessionState) -> HookDecision:
        if tool_name == "search_orders":
            return _check_search(tool_input, state)
        if tool_name != "issue_refund":
            return HookDecision(tool_name=tool_name, tool_input=tool_input)
        return _check_refund(tool_input, state, service)

    return guard


def _check_search(tool_input: dict[str, Any], state: SessionState) -> HookDecision:
    """Listing a customer's orders reveals account data, so it needs the same verification as a refund."""
    if state.verified_email is None:
        return _block(
            "search_orders",
            tool_input,
            ToolError(
                "permission",
                False,
                "Verify the customer first: call verify_customer with their email address, then retry.",
            ),
        )
    if tool_input.get("customer_email") != state.verified_email:
        return _block(
            "search_orders",
            tool_input,
            ToolError(
                "permission",
                False,
                "Orders can only be listed for the verified customer's own email address.",
            ),
        )
    return HookDecision(tool_name="search_orders", tool_input=tool_input)


def _check_refund(tool_input: dict[str, Any], state: SessionState, service: OrderService) -> HookDecision:
    if state.verified_email is None:
        return _block(
            "issue_refund",
            tool_input,
            ToolError(
                "permission",
                False,
                "Verify the customer first: call verify_customer with their email address, then retry.",
            ),
        )

    order_id = tool_input.get("order_id")
    order = service.peek_order(order_id) if isinstance(order_id, str) else None
    if order is not None and order["customer_email"] != state.verified_email:
        return _block(
            "issue_refund",
            tool_input,
            ToolError(
                "permission",
                False,
                f"Order {order_id} does not belong to the verified customer. "
                "Refunds can only be issued on that customer's own orders.",
            ),
        )

    amount = tool_input.get("amount")
    is_number = isinstance(amount, (int, float)) and not isinstance(amount, bool)
    if is_number and amount > REFUND_LIMIT_USD:
        return _handoff(state, order_id, float(amount))

    return HookDecision(tool_name="issue_refund", tool_input=tool_input)


def _block(tool_name: str, tool_input: dict[str, Any], error: ToolError) -> HookDecision:
    return HookDecision(tool_name=tool_name, tool_input=tool_input, blocked_result=error.to_result())


def _handoff(state: SessionState, order_id: Any, amount: float) -> HookDecision:
    handoff_input = {
        "reason": "refund_over_limit",
        "customer_email": state.verified_email,
        "issue": f"Refund of ${amount:.2f} requested on order {order_id}.",
        "root_cause": f"Refund amount exceeds the ${REFUND_LIMIT_USD:.2f} automated limit.",
        "amount": amount,
        "recommended_action": "Check the order and the charge, then approve or decline the refund.",
    }
    return HookDecision(tool_name="escalate_to_human", tool_input=handoff_input, redirected=True)
