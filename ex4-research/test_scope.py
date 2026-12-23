"""Offline tests for cost controls: default scope, --full, model choice, and turn limits."""

from __future__ import annotations

import run as run_module
from agents import (
    ALL_SECTORS,
    ANALYST_MAX_TURNS,
    DEFAULT_SECTORS,
    SEARCHER_MAX_TURNS,
    SYNTHESIZER_MAX_TURNS,
    build_agents,
    coordinator_prompt,
)


def test_default_scope_is_music_and_film() -> None:
    assert DEFAULT_SECTORS == ("music", "film")


def test_full_scope_covers_all_four_sectors() -> None:
    assert set(ALL_SECTORS) == {"visual art", "music", "writing", "film"}


def test_coordinator_prompt_names_only_its_scope() -> None:
    prompt = coordinator_prompt("parallel", DEFAULT_SECTORS)
    assert "music, film" in prompt
    assert "visual art" not in prompt


def test_full_prompt_names_all_sectors() -> None:
    prompt = coordinator_prompt("parallel", ALL_SECTORS)
    for sector in ALL_SECTORS:
        assert sector in prompt


def test_every_subagent_uses_the_chosen_model() -> None:
    agents = build_agents("claude-haiku-5-5")
    assert {a.model for a in agents.values()} == {"claude-haiku-5-5"}


def test_every_subagent_has_a_turn_limit() -> None:
    agents = build_agents("claude-haiku-5-5")
    assert agents["searcher"].maxTurns == SEARCHER_MAX_TURNS
    assert agents["analyst"].maxTurns == ANALYST_MAX_TURNS
    assert agents["synthesizer"].maxTurns == SYNTHESIZER_MAX_TURNS
    assert all(a.maxTurns and a.maxTurns > 0 for a in agents.values())


def test_default_model_is_haiku_and_budget_is_capped(monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["run.py"])
    args = run_module.parse_args()
    assert args.model == "claude-haiku-5-5"
    assert args.max_budget_usd == run_module.DEFAULT_BUDGET_USD
    assert args.max_budget_usd <= 1.0
    assert args.full is False


def test_full_flag_switches_scope(monkeypatch) -> None:
    monkeypatch.setattr("sys.argv", ["run.py", "--full"])
    assert run_module.parse_args().full is True


def test_corpus_tools_are_permitted_for_subagents_and_watched_for_the_coordinator() -> None:
    from research import build_options
    from sources import load_corpus
    from sdk_tools import READ_TOOL, SEARCH_TOOL

    options = build_options("parallel", load_corpus(), DEFAULT_SECTORS, "claude-haiku-5-5", 0.5, 20)
    # Blocking the names globally stopped subagents too, so the coordinator's corpus calls are
    # detected in the logs instead (tool_calls.jsonl, subagent 'coordinator').
    assert options.allowed_tools == ["Agent", SEARCH_TOOL, READ_TOOL]
    assert "corpus" in options.mcp_servers


def test_subagents_reference_corpus_server_and_only_their_tools() -> None:
    from agents import CORPUS_SERVER_NAME, build_agents
    from sdk_tools import READ_TOOL, SEARCH_TOOL

    agents = build_agents("claude-haiku-5-5")
    assert agents["searcher"].tools == [SEARCH_TOOL]
    assert agents["analyst"].tools == [READ_TOOL]
    assert agents["synthesizer"].tools == []
    assert agents["searcher"].mcpServers == [CORPUS_SERVER_NAME]
    assert agents["analyst"].mcpServers == [CORPUS_SERVER_NAME]
    assert agents["synthesizer"].mcpServers is None
