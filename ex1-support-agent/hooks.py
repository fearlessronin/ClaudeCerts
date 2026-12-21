"""Programmatic hooks: code that runs before a tool call and can change or block it.

The refund limit is enforced here, in code. A prompt instruction can be ignored;
this check cannot.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tools import REFUND_LIMIT_USD


@dataclass(frozen=True)
class HookDecision:
    tool_name: str
    tool_input: dict[str, Any]
    redirected: bool = False


def refund_limit_hook(tool_name: str, tool_input: dict[str, Any]) -> HookDecision:
    """Send refunds above REFUND_LIMIT_USD to the escalation workflow instead of running them."""
    amount = tool_input.get("amount")
    is_over_limit = isinstance(amount, (int, float)) and amount > REFUND_LIMIT_USD
    if tool_name == "issue_refund" and is_over_limit:
        summary = (
            f"Refund of ${amount:.2f} on order {tool_input.get('order_id')} needs approval "
            f"(limit ${REFUND_LIMIT_USD:.2f})."
        )
        return HookDecision(
            tool_name="escalate_to_human",
            tool_input={"reason": "refund_over_limit", "summary": summary},
            redirected=True,
        )
    return HookDecision(tool_name=tool_name, tool_input=tool_input)
