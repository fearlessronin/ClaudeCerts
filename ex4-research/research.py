"""Coordinator run: starts subagents, logs every call and result, validates output, records cost.

Writes to runs/<timestamp>/:
- calls.jsonl: the input prompt each subagent received, with its message_id
- tool_calls.jsonl: every corpus tool call a subagent made, and its result (for retry checks)
- results.jsonl: each subagent's raw text and validated result, or a validation_error record
- report.md: the coordinator's final report
"""

from __future__ import annotations

import csv
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    query,
)
from pydantic import ValidationError

from agents import CORPUS_SERVER_NAME, build_agents, coordinator_prompt
from report_check import check_report
from schemas import SubagentResult
from sdk_tools import READ_TOOL, SEARCH_TOOL, build_corpus_server
from sources import Doc

TOPIC = "the impact of AI on creative industries"
RUNS_DIR = Path(__file__).resolve().parent / "runs"
BUILTIN_TOOLS_OFF = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch", "TodoWrite"]
VALIDATED_SUBAGENTS = ("searcher", "analyst")
EXPECTED_SUBAGENTS = ("searcher", "analyst", "synthesizer")
MAX_OUTPUT_TOKENS = "8192"  # 4096 truncated some analyst JSON mid-list

# Status words the model sometimes uses instead of ok | partial | failed.
STATUS_SYNONYMS = {
    "success": "ok", "succeeded": "ok", "complete": "ok", "completed": "ok", "done": "ok",
    "error": "failed", "fail": "failed", "errored": "failed",
    "partial_success": "partial", "partially": "partial", "incomplete": "partial",
}


@dataclass
class RunStats:
    mode: str
    model: str
    sectors: str
    agent_calls: int = 0
    max_calls_in_one_message: int = 0
    validation_errors: int = 0
    wall_seconds: float = 0.0
    cost_usd: float = 0.0
    subtype: str = ""
    unexpected_subagents: int = 0
    report_problems: list[str] = field(default_factory=list)


class JsonlLog:
    def __init__(self, path: Path) -> None:
        self._path = path

    def write(self, record: dict[str, Any]) -> None:
        record = {"ts": datetime.now().isoformat(timespec="seconds"), **record}
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def build_options(
    mode: str,
    docs: list[Doc],
    sectors: tuple[str, ...],
    model: str,
    max_budget_usd: float,
    max_turns: int,
) -> ClaudeAgentOptions:
    """Coordinator options.

    The corpus server is declared at the top level so subagents can reference it by name. The
    coordinator can see the same tools, so any corpus call it makes is logged as 'coordinator'
    in tool_calls.jsonl and flagged in the report problems.
    """
    return ClaudeAgentOptions(
        model=model,
        system_prompt=coordinator_prompt(mode, sectors),
        agents=build_agents(model),
        mcp_servers={CORPUS_SERVER_NAME: build_corpus_server(docs)},
        allowed_tools=["Agent", SEARCH_TOOL, READ_TOOL],
        disallowed_tools=BUILTIN_TOOLS_OFF,
        wait_for_background_agents=True,
        max_turns=max_turns,
        max_budget_usd=max_budget_usd,
        env={
            "CLAUDE_CODE_MAX_OUTPUT_TOKENS": MAX_OUTPUT_TOKENS,
            # Keep subagents in the foreground so each result comes back to the coordinator.
            "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
        },
    )


async def run_research(
    mode: str,
    docs: list[Doc],
    sectors: tuple[str, ...],
    model: str,
    max_budget_usd: float,
    max_turns: int,
) -> tuple[RunStats, Path]:
    run_dir = RUNS_DIR / datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    calls_log = JsonlLog(run_dir / "calls.jsonl")
    tool_log = JsonlLog(run_dir / "tool_calls.jsonl")
    results_log = JsonlLog(run_dir / "results.jsonl")

    options = build_options(mode, docs, sectors, model, max_budget_usd, max_turns)

    stats = RunStats(mode=mode, model=model, sectors=" ".join(sectors))
    pending: dict[str, str] = {}  # Agent tool_use_id -> subagent_type, for matching results
    subagent_ids: dict[str, str] = {}  # Agent tool_use_id -> subagent_type, kept for tool logs
    tool_calls: dict[str, tuple[str, str]] = {}  # subagent tool_use_id -> (subagent, tool name)
    per_message: dict[str, int] = {}  # message_id -> Agent calls in that API message
    report = ""
    started = time.monotonic()

    async for message in query(prompt=f"Research: {TOPIC}.", options=options):
        if isinstance(message, AssistantMessage):
            _log_agent_calls(message, pending, subagent_ids, calls_log, stats, per_message)
            _log_subagent_tool_calls(message, subagent_ids, tool_calls, tool_log)
        elif isinstance(message, UserMessage):
            _handle_results(message, pending, results_log, stats)
            _log_subagent_tool_results(message, tool_calls, tool_log)
        elif isinstance(message, ResultMessage):
            report = message.result or ""
            stats.cost_usd = round(message.total_cost_usd or 0.0, 4)
            stats.subtype = message.subtype

    stats.wall_seconds = round(time.monotonic() - started, 1)
    stats.report_problems = check_report(report)
    if stats.subtype != "success":
        stats.report_problems.insert(0, f"run ended with subtype {stats.subtype!r}")
    if stats.unexpected_subagents:
        stats.report_problems.insert(
            0, f"{stats.unexpected_subagents} Agent call(s) used a subagent type outside the expected set",
        )
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    _append_timing(stats, run_dir.name)
    return stats, run_dir


def _log_agent_calls(
    message: AssistantMessage,
    pending: dict[str, str],
    subagent_ids: dict[str, str],
    log: JsonlLog,
    stats: RunStats,
    per_message: dict[str, int],
) -> None:
    agent_blocks = [b for b in message.content if isinstance(b, ToolUseBlock) and b.name == "Agent"]
    if not agent_blocks:
        return
    for block in agent_blocks:
        if block.input.get("subagent_type") not in EXPECTED_SUBAGENTS:
            stats.unexpected_subagents += 1
    # One API message can arrive as several AssistantMessage objects, so count by message_id.
    key = message.message_id or message.uuid or "unknown"
    per_message[key] = per_message.get(key, 0) + len(agent_blocks)
    stats.agent_calls += len(agent_blocks)
    stats.max_calls_in_one_message = max(stats.max_calls_in_one_message, per_message[key])
    for block in agent_blocks:
        subagent = block.input.get("subagent_type", "unknown")
        pending[block.id] = subagent
        subagent_ids[block.id] = subagent
        log.write({
            "type": "subagent_call",
            "tool_use_id": block.id,
            "message_id": key,
            "subagent_type": subagent,
            "input_prompt": block.input.get("prompt", ""),
        })


def _log_subagent_tool_calls(
    message: AssistantMessage,
    subagent_ids: dict[str, str],
    tool_calls: dict[str, tuple[str, str]],
    log: JsonlLog,
) -> None:
    """Record corpus tool calls made inside a subagent (they carry its Agent id as parent)."""
    if message.parent_tool_use_id is None:
        subagent = "coordinator"
    else:
        subagent = subagent_ids.get(message.parent_tool_use_id)
    if subagent is None:
        return
    for block in message.content:
        if isinstance(block, ToolUseBlock) and block.name.startswith("mcp__corpus__"):
            tool_calls[block.id] = (subagent, block.name)
            log.write({
                "type": "tool_call",
                "tool_use_id": block.id,
                "subagent_type": subagent,
                "tool": block.name,
                "input": block.input,
            })


def _log_subagent_tool_results(
    message: UserMessage,
    tool_calls: dict[str, tuple[str, str]],
    log: JsonlLog,
) -> None:
    if not isinstance(message.content, list):
        return
    for block in message.content:
        if isinstance(block, ToolResultBlock) and block.tool_use_id in tool_calls:
            subagent, tool = tool_calls[block.tool_use_id]
            log.write({
                "type": "tool_result",
                "tool_use_id": block.tool_use_id,
                "subagent_type": subagent,
                "tool": tool,
                "is_error": bool(block.is_error),
                "content": _text_of_result(block.content)[:1000],
            })


def _handle_results(message: UserMessage, pending: dict[str, str], log: JsonlLog, stats: RunStats) -> None:
    if not isinstance(message.content, list):
        return
    for block in message.content:
        if not isinstance(block, ToolResultBlock) or block.tool_use_id not in pending:
            continue
        subagent = pending.pop(block.tool_use_id)
        text = _text_of_result(block.content)
        if subagent not in VALIDATED_SUBAGENTS:
            log.write({"type": "subagent_result", "subagent": subagent, "raw": text[:20000]})
            continue
        result, error, notes = parse_subagent_text(text)
        if result is None:
            stats.validation_errors += 1
            log.write({"type": "validation_error", "subagent": subagent, "error": error, "raw": text[:20000]})
        else:
            log.write({
                "type": "subagent_result",
                "subagent": subagent,
                "raw": text[:20000],
                "normalized": notes,
                "result": result.model_dump(),
            })


def parse_subagent_text(text: str) -> tuple[SubagentResult | None, str, list[str]]:
    """Parse and validate one subagent's output.

    Returns (result, error, notes). `notes` lists any repairs made, so they show in the log.
    The parser takes the first JSON object after any wrapper text and ignores trailing text.
    Repairs are limited to the shapes seen in real runs: a status-word synonym, or a missing
    status. Anything else that fails validation is returned as an error, never silently fixed.
    """
    start = text.find("{")
    if start == -1:
        return None, "no JSON object found in subagent output", []
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError as err:
        return None, f"invalid JSON: {err}"[:500], []
    obj, notes = normalize_result(obj)
    try:
        return SubagentResult.model_validate(obj), "", notes
    except ValidationError as err:
        return None, str(err)[:500], notes


def normalize_result(obj: Any) -> tuple[Any, list[str]]:
    """Repair known, harmless variants of the status field. Returns (object, notes)."""
    if not isinstance(obj, dict):
        return obj, []
    notes: list[str] = []
    status = obj.get("status")
    if isinstance(status, str):
        cleaned = status.strip().lower()
        mapped = STATUS_SYNONYMS.get(cleaned, cleaned)
        if mapped != status:
            notes.append(f"status {status!r} -> {mapped!r}")
            obj = {**obj, "status": mapped}
    elif status is None and "status" not in obj:
        inferred = "failed" if obj.get("error") else "ok"
        notes.append(f"status missing -> {inferred!r}")
        obj = {**obj, "status": inferred}
    if "findings" not in obj:
        notes.append("findings missing -> []")
        obj = {**obj, "findings": []}
    error = obj.get("error")
    if isinstance(error, dict) and isinstance(error.get("attempted_query"), list):
        joined = "; ".join(str(q) for q in error["attempted_query"])
        notes.append("error.attempted_query list -> joined string")
        obj = {**obj, "error": {**error, "attempted_query": joined}}
    return obj, notes


def _text_of_result(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(item.get("text", "") for item in content if isinstance(item, dict))
    return ""


def _append_timing(stats: RunStats, run_name: str) -> None:
    path = RUNS_DIR / "timing.csv"
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if is_new:
            writer.writerow([
                "run", "mode", "model", "sectors", "subtype", "cost_usd", "wall_seconds",
                "agent_calls", "max_calls_in_one_message", "validation_errors", "report_problems",
            ])
        writer.writerow([
            run_name, stats.mode, stats.model, stats.sectors, stats.subtype, stats.cost_usd,
            stats.wall_seconds, stats.agent_calls, stats.max_calls_in_one_message,
            stats.validation_errors, len(stats.report_problems),
        ])
