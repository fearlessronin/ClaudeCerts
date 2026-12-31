"""Claude Agent SDK runtime. The SDK runs the loop; this file only sets it up and reads the result."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from claude_agent_sdk import (
    ClaudeAgentOptions,
    ResultMessage,
    create_sdk_mcp_server,
    query,
    tool,
)

from ccarp.apps.contract_desk.tools import (
    RecordStore,
    lookup_counterparty,
    update_record,
)
from ccarp.core.config import Surface
from ccarp.core.trace import Trace

SERVER_NAME = "desk"
ALLOWED_TOOLS = [f"mcp__{SERVER_NAME}__lookup_counterparty", f"mcp__{SERVER_NAME}__update_record"]
MAX_TURNS = 8


def build_env(surface: Surface) -> dict[str, str]:
    """Environment the Claude Code process inside the SDK needs for each provider."""
    if surface.provider == "bedrock":
        env = {
            "CLAUDE_CODE_USE_BEDROCK": "1",
            "AWS_REGION": surface.region or "",
            "ANTHROPIC_MODEL": surface.model_id,
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": surface.model_id,
        }
        if surface.aws_profile:
            env["AWS_PROFILE"] = surface.aws_profile
        return env
    return {"ANTHROPIC_MODEL": surface.model_id}


def build_server(store: RecordStore, trace: Trace, calls: list[str]) -> Any:
    """In-process tools for the SDK. Each one wraps the same mock function as the Messages loop."""

    @tool("lookup_counterparty", "Look up a counterparty by company name.", {"name": str})
    async def lookup(args: dict[str, Any]) -> dict[str, Any]:
        calls.append("lookup_counterparty")
        trace.write({"event": "tool_call", "runtime": "agent_sdk", "tool": "lookup_counterparty"})
        return _text(lookup_counterparty(str(args.get("name", ""))))

    @tool("update_record", "Save extracted fields to a contract record.", {"contract_id": str, "fields": dict})
    async def update(args: dict[str, Any]) -> dict[str, Any]:
        calls.append("update_record")
        trace.write({"event": "tool_call", "runtime": "agent_sdk", "tool": "update_record"})
        return _text(update_record(store, str(args.get("contract_id", "")), dict(args.get("fields") or {})))

    return create_sdk_mcp_server(name=SERVER_NAME, tools=[lookup, update])


def build_options(surface: Surface, system: str, store: RecordStore, trace: Trace,
                  calls: list[str] | None = None) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        system_prompt=system,
        model=surface.model_id,
        mcp_servers={SERVER_NAME: build_server(store, trace, calls if calls is not None else [])},
        allowed_tools=ALLOWED_TOOLS,
        permission_mode="dontAsk",  # anything not in allowed_tools is refused
        max_turns=MAX_TURNS,
        env=build_env(surface),
    )


async def _run(surface: Surface, system: str, user_text: str, store: RecordStore, trace: Trace) -> dict[str, Any]:
    calls: list[str] = []
    options = build_options(surface, system, store, trace, calls)
    result: ResultMessage | None = None
    async for message in query(prompt=user_text, options=options):
        if isinstance(message, ResultMessage):
            result = message
    if result is None:
        return {"text": "", "stop_reason": "no_result", "iterations": 0, "tool_calls": calls, "usage": {}}
    # Named sdk_result so it is not confused with the desk's run_result event.
    trace.write({"event": "sdk_result", "runtime": "agent_sdk", "subtype": result.subtype,
                 "num_turns": result.num_turns, "cost_usd": result.total_cost_usd})
    return {"text": result.result or "", "stop_reason": result.subtype, "iterations": result.num_turns,
            "tool_calls": calls, "usage": result.usage or {}, "cost_usd": result.total_cost_usd}


def run_agent_sdk(surface: Surface, system: str, user_text: str, store: RecordStore, trace: Trace) -> dict[str, Any]:
    """Synchronous wrapper so both runtimes have the same call shape."""
    return asyncio.run(_run(surface, system, user_text, store, trace))


def _text(payload: dict[str, Any]) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload)}]}
