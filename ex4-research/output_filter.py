"""PostToolUse hook: removes unverified findings from analyst output before the coordinator sees it.

The coordinator forwards analyst output to the synthesizer through its own context. Logging a
rejection after the fact does not stop it from being used, so this hook rewrites the Agent tool's
result. It only acts on analyst results, and only when it removes at least one finding.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from research import _text_of_result, parse_subagent_text, verify_findings
from sources import Doc

HookFn = Callable[[dict[str, Any], str | None, Any], Awaitable[dict[str, Any]]]


def filter_analyst_text(text: str, corpus: list[Doc]) -> tuple[str | None, list[str]]:
    """Return (replacement JSON, rejection reasons). The replacement is None when nothing changed."""
    result, error, _notes = parse_subagent_text(text)
    if result is None:
        return None, [error] if error else []
    verified, reasons = verify_findings(result, corpus)
    if not reasons:
        return None, []
    return verified.model_dump_json(), reasons


def make_filter_hook(corpus: list[Doc], on_filtered: Callable[[list[str]], None]) -> HookFn:
    """Build the hook. `on_filtered` receives the rejection reasons for each rewritten output."""

    async def drop_unverified_findings(
        input_data: dict[str, Any], tool_use_id: str | None, context: Any
    ) -> dict[str, Any]:
        tool_input = input_data.get("tool_input") or {}
        if tool_input.get("subagent_type") != "analyst":
            return {}
        text = _text_of_result(input_data.get("tool_response"))
        replacement, reasons = filter_analyst_text(text, corpus)
        if replacement is None:
            return {}
        on_filtered(reasons)
        return {
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "updatedToolOutput": replacement,
            }
        }

    return drop_unverified_findings
