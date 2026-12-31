"""Offline tests for the Agent SDK runtime setup. They build options only and never call query()."""

from pathlib import Path

from ccarp.apps.contract_desk.agent_sdk_runner import (
    ALLOWED_TOOLS,
    build_env,
    build_options,
)
from ccarp.apps.contract_desk.tools import RecordStore
from ccarp.core.config import Surface
from ccarp.core.trace import Trace


def test_bedrock_env_points_the_sdk_at_bedrock_and_the_us_profile() -> None:
    surface = Surface("b", "bedrock", "us-east-2", "us.anthropic.x", None, None, "lab")
    env = build_env(surface)
    assert env["CLAUDE_CODE_USE_BEDROCK"] == "1"
    assert env["AWS_REGION"] == "us-east-2"
    assert env["ANTHROPIC_MODEL"] == "us.anthropic.x"
    assert env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] == "us.anthropic.x"
    assert env["AWS_PROFILE"] == "lab"


def test_anthropic_env_does_not_switch_on_bedrock() -> None:
    surface = Surface("a", "anthropic", None, "claude-haiku-5-5", "us", None, None)
    env = build_env(surface)
    assert "CLAUDE_CODE_USE_BEDROCK" not in env
    assert env["ANTHROPIC_MODEL"] == "claude-haiku-5-5"


def test_options_allow_only_the_two_desk_tools(tmp_path: Path) -> None:
    surface = Surface("a", "anthropic", None, "claude-haiku-5-5", "us", None, None)
    options = build_options(surface, "system", RecordStore(), Trace(tmp_path / "t.jsonl"))
    assert options.allowed_tools == ALLOWED_TOOLS
    assert options.permission_mode == "dontAsk"
    assert options.max_turns == 8


def test_allowed_tools_are_the_namespaced_desk_tools() -> None:
    assert ALLOWED_TOOLS == [
        "mcp__desk__lookup_counterparty",
        "mcp__desk__update_record",
    ]
