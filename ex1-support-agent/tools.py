"""Tools for the support agent.

Two parts:
- TOOL_SCHEMAS: what Claude sees (name, description, input_schema). Descriptions decide
  which tool Claude picks, so they say when to use each tool and what it cannot do.
- Handlers: what our code runs. Failures come back as structured results, not raw
  exceptions, so the model can decide to retry, ask the customer, or escalate.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Any, Callable

Handler = Callable[..., dict[str, Any]]

REFUND_LIMIT_USD = 100.00
ESCALATION_TICKET_ID = "ESC-1001"

SAMPLE_ORDERS: dict[str, dict[str, Any]] = {
    "A100": {"order_id": "A100", "status": "delivered", "total": 45.00, "customer_email": "ana@example.com"},
    "B200": {"order_id": "B200", "status": "shipped", "total": 480.00, "customer_email": "ben@example.com"},
    "C300": {"order_id": "C300", "status": "processing", "total": 120.00, "customer_email": "ana@example.com"},
}


@dataclass
class ToolError(Exception):
    """A structured tool failure. error_category is 'transient', 'validation', or 'permission'."""

    error_category: str
    is_retryable: bool
    message: str

    def to_result(self) -> dict[str, Any]:
        return {
            "isError": True,
            "errorCategory": self.error_category,
            "isRetryable": self.is_retryable,
            "message": self.message,
        }


class OrderService:
    """Stands in for a real order database.

    `timeouts` makes get_order fail with a transient error that many times before working,
    so the retry path can be exercised.
    """

    def __init__(self, orders: dict[str, dict[str, Any]], timeouts: int = 0) -> None:
        self._orders = orders
        self._timeouts_left = timeouts

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        if self._timeouts_left > 0:
            self._timeouts_left -= 1
            raise ToolError("transient", True, "Order service timed out. Retrying may succeed.")
        return self._orders.get(order_id)

    def find_by_email(self, email: str) -> list[dict[str, Any]]:
        return [o for o in self._orders.values() if o["customer_email"] == email]


def lookup_order(service: OrderService, order_id: str) -> dict[str, Any]:
    if not order_id.isalnum():
        raise ToolError("validation", False, "order_id must be letters and digits, like 'A100'.")
    order = service.get_order(order_id)
    if order is None:
        raise ToolError("validation", False, f"No order named {order_id!r}. Ask the customer to check the ID.")
    return {"order_id": order_id, "status": order["status"], "total": order["total"]}


def search_orders(service: OrderService, customer_email: str) -> dict[str, Any]:
    if "@" not in customer_email:
        raise ToolError("validation", False, "customer_email must contain '@'.")
    matches = [
        {"order_id": o["order_id"], "status": o["status"], "total": o["total"]}
        for o in service.find_by_email(customer_email)
    ]
    return {"orders": matches}


def issue_refund(service: OrderService, order_id: str, amount: float) -> dict[str, Any]:
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise ToolError("validation", False, "amount must be a number of dollars, like 45.00.")
    order = service.get_order(order_id)
    if order is None:
        raise ToolError("validation", False, f"No order named {order_id!r}.")
    if not 0 < amount <= order["total"]:
        raise ToolError("validation", False, f"amount must be more than 0 and at most {order['total']:.2f}.")
    return {"order_id": order_id, "refunded": amount, "status": "refund_issued"}


def escalate_to_human(reason: str, summary: str) -> dict[str, Any]:
    return {"ticket_id": ESCALATION_TICKET_ID, "status": "queued_for_human", "reason": reason}


def build_handlers(service: OrderService) -> dict[str, Handler]:
    return {
        "lookup_order": partial(lookup_order, service),
        "search_orders": partial(search_orders, service),
        "issue_refund": partial(issue_refund, service),
        "escalate_to_human": escalate_to_human,
    }


def run_tool(name: str, tool_input: dict[str, Any], handlers: dict[str, Handler]) -> dict[str, Any]:
    """Run one tool and always return a dict. Errors become structured results."""
    handler = handlers.get(name)
    if handler is None:
        return ToolError("validation", False, f"Unknown tool {name!r}.").to_result()
    try:
        return handler(**tool_input)
    except ToolError as err:
        return err.to_result()
    except TypeError as err:  # missing or unexpected arguments from the model
        return ToolError("validation", False, f"Bad arguments for {name}: {err}").to_result()


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "lookup_order",
        "description": (
            "Look up ONE order by its exact order ID (for example 'A100'). Use this when the customer "
            "gives an order ID. Returns status and total. It cannot search by email; if the customer "
            "gives an email instead, use search_orders. Returns a validation error if the ID does not exist."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "Exact order ID, e.g. 'A100'."}},
            "required": ["order_id"],
        },
    },
    {
        "name": "search_orders",
        "description": (
            "Find ALL orders for a customer by their email address. Use this when the customer gives an "
            "email but no order ID, or asks about 'my orders' in general. Returns order IDs, statuses, and "
            "totals, not full details; use lookup_order for one specific order. Returns an empty list if "
            "the email has no orders."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"customer_email": {"type": "string", "description": "Customer's email address."}},
            "required": ["customer_email"],
        },
    },
    {
        "name": "issue_refund",
        "description": (
            "Refund part or all of one order to the customer's original payment method. Only call this "
            "after confirming the order with lookup_order or search_orders. amount is in dollars: more "
            f"than 0 and no more than the order total. Refunds over ${REFUND_LIMIT_USD:.0f} need human "
            "approval and are routed to escalation automatically."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID to refund."},
                "amount": {"type": "number", "description": "Refund amount in dollars."},
            },
            "required": ["order_id", "amount"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Hand the conversation to a human support agent. Use when the customer asks for a human, "
            "when a request needs approval, or when the other tools cannot resolve it. Give a short reason "
            "code and a summary the human can act on without rereading the chat."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Short reason code, e.g. 'refund_over_limit'."},
                "summary": {"type": "string", "description": "What the human needs to know and do."},
            },
            "required": ["reason", "summary"],
        },
    },
]
