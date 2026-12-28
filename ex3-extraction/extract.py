"""Builds the extraction request and reads the result from the tool_use block.

The same request is used by the batch path and the synchronous retry, so the two cannot drift apart.
The model is forced to call extract_invoice (tool_choice), and the answer is read from that tool_use block only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from extraction_prompts import FULL_SYSTEM
from schema import EXTRACT_INVOICE_TOOL

TOOL_NAME = EXTRACT_INVOICE_TOOL["name"]
MAX_TOKENS = 4096  # the 60-item fixture needs about 2,500 output tokens; leave headroom


class ExtractionError(Exception):
    """The response had no extract_invoice tool_use block."""


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


def build_request(
    model: str,
    document_text: str,
    feedback: str | None = None,
    part: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Params for messages.create, also used as one batch request. `part` is (index, total) for a chunk."""
    content = f"<document>\n{document_text}\n</document>"
    if part is not None:
        index, total = part
        content += (
            f"\n\nThis is part {index} of {total} of a longer document. Extract only the fields visible in "
            "this part. For a required field that is not in this part, write UNKNOWN (vendor) or unclear "
            "(document_type); use null for the other fields."
        )
    if feedback:
        content += f"\n\n{feedback}"
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": FULL_SYSTEM,
        "tools": [EXTRACT_INVOICE_TOOL],
        "tool_choice": {"type": "tool", "name": TOOL_NAME},
        "messages": [{"role": "user", "content": content}],
    }


def parse_tool_input(message: Any) -> dict[str, Any]:
    """Return the input of the extract_invoice tool_use block. Text blocks are ignored."""
    for block in message.content:
        if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == TOOL_NAME:
            return dict(block.input)
    raise ExtractionError("response had no extract_invoice tool_use block")


def usage_of(message: Any) -> Usage:
    return Usage(int(message.usage.input_tokens), int(message.usage.output_tokens))


def call_sync(client: Any, params: dict[str, Any]) -> tuple[dict[str, Any], Usage]:
    message = client.messages.create(**params)
    return parse_tool_input(message), usage_of(message)
