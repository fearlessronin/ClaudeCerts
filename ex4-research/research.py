"""Coordinator run: starts subagents, logs every call and result, validates output, records cost.

Writes to runs/<timestamp>/:
- calls.jsonl: the input prompt each subagent received, with its message_id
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

from agents import build_agents, coordinator_prompt
from report_check import check_report
from schemas import SubagentResult
from sdk_tools import READ_TOOL, SEARCH_TOOL, build_corpus_server
from sources import Doc

TOPIC = "the impact of AI on creative industries"
RUNS_DIR = Path(__file__).resolve().parent / "runs"
BUILTIN_TOOLS_OFF = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch", "TodoWrite"]
VALIDATED_SUBAGENTS = ("searcher", "analyst")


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
    report_problems: list[str] = field(default_factory=list)


class JsonlLog:
    def __init__(self, path: Path) -> None:
        self._path = path

    def write(self, record: dict[str, Any]) -> None:
        record = {"ts": datetime.now().isoformat(timespec="seconds"), **record}
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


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
    results_log = JsonlLog(run_dir / "results.jsonl")

    options = ClaudeAgentOptions(
        model=model,
        system_prompt=coordinator_prompt(mode, sectors),
        agents=build_agents(model),
        mcp_servers={"corpus": build_corpus_server(docs)},
        # Subagents need their corpus tools pre-approved, or every call is denied (permission_denied).
        allowed_tools=["Agent", SEARCH_TOOL, READ_TOOL],
        disallowed_tools=BUILTIN_TOOLS_OFF,
        wait_for_background_agents=True,
        max_turns=max_turns,
        max_budget_usd=max_budget_usd,
        env={
            "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "4096",
            # Keep subagents in the foreground so each result comes back to the coordinator.
            "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
        },
    )

    stats = RunStats(mode=mode, model=model, sectors=" ".join(sectors))
    pending: dict[str, str] = {}  # tool_use_id -> subagent_type, for matching results
    per_message: dict[str, int] = {}  # message_id -> Agent calls in that API message
    report = ""
    started = time.monotonic()

    async for message in query(prompt=f"Research: {TOPIC}.", options=options):
        if isinstance(message, AssistantMessage):
            _log_agent_calls(message, pending, calls_log, stats, per_message)
        elif isinstance(message, UserMessage):
            _handle_results(message, pending, results_log, stats)
        elif isinstance(message, ResultMessage):
            report = message.result or ""
            stats.cost_usd = round(message.total_cost_usd or 0.0, 4)
            stats.subtype = message.subtype

    stats.wall_seconds = round(time.monotonic() - started, 1)
    stats.report_problems = check_report(report)
    if stats.subtype != "success":
        stats.report_problems.insert(0, f"run ended with subtype {stats.subtype!r}")
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    _append_timing(stats, run_dir.name)
    return stats, run_dir


def _log_agent_calls(
    message: AssistantMessage,
    pending: dict[str, str],
    log: JsonlLog,
    stats: RunStats,
    per_message: dict[str, int],
) -> None:
    agent_blocks = [b for b in message.content if isinstance(b, ToolUseBlock) and b.name == "Agent"]
    if not agent_blocks:
        return
    # One API message can arrive as several AssistantMessage objects, so count by message_id.
    key = message.message_id or message.uuid or "unknown"
    per_message[key] = per_message.get(key, 0) + len(agent_blocks)
    stats.agent_calls += len(agent_blocks)
    stats.max_calls_in_one_message = max(stats.max_calls_in_one_message, per_message[key])
    for block in agent_blocks:
        subagent = block.input.get("subagent_type", "unknown")
        pending[block.id] = subagent
        log.write({
            "type": "subagent_call",
            "tool_use_id": block.id,
            "message_id": key,
            "subagent_type": subagent,
            "input_prompt": block.input.get("prompt", ""),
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
        result, error = parse_subagent_text(text)
        if result is None:
            stats.validation_errors += 1
            log.write({"type": "validation_error", "subagent": subagent, "error": error, "raw": text[:20000]})
        else:
            log.write({
                "type": "subagent_result",
                "subagent": subagent,
                "raw": text[:20000],
                "result": result.model_dump(),
            })


def parse_subagent_text(text: str) -> tuple[SubagentResult | None, str]:
    """Parse and validate one subagent's JSON. Returns (result, "") or (None, error message).

    The CLI sometimes wraps subagent output in extra notes ("[Subagent hand-back]..."), so take
    the outermost JSON object. Anything that still fails validation is reported, not dropped.
    """
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None, "no JSON object found in subagent output"
    try:
        return SubagentResult.model_validate_json(text[start : end + 1]), ""
    except (ValidationError, ValueError) as err:
        return None, str(err)[:500]


def _text_of_result(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(item.get("text", "") for item in content if isinstance(item, dict))
    return ""


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    return text.strip()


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
