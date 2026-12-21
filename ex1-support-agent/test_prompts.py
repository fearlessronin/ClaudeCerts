"""Tests that the system prompt carries the escalation criteria. Offline."""

from __future__ import annotations

from prompts import SYSTEM_PROMPT


def test_prompt_covers_each_escalation_criterion() -> None:
    assert "asks for a human" in SYSTEM_PROMPT
    assert "outside policy" in SYSTEM_PROMPT
    assert "several matching customers" in SYSTEM_PROMPT
    assert "Never guess" in SYSTEM_PROMPT


def test_prompt_explains_each_error_category() -> None:
    for category in ("transient", "validation", "permission"):
        assert category in SYSTEM_PROMPT


def test_prompt_has_three_examples() -> None:
    assert SYSTEM_PROMPT.count("-> Escalate") + SYSTEM_PROMPT.count("-> Resolve") == 3
