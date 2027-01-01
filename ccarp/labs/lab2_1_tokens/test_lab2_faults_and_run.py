"""Offline tests for the lab: each fault's prompt, the generated data, the budget stop and the offline default."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from ccarp.labs.lab2_1_tokens import run as lab_run
from ccarp.labs.lab2_1_tokens.faults import build_prompt
from ccarp.labs.lab2_1_tokens.prompts import INSTRUCTIONS, load_playbook

DATA = Path(lab_run.DATA_DIR)


def test_healthy_prompt_places_the_breakpoint_after_the_reference() -> None:
    prompt, breakpoint_after = build_prompt(None)
    assert breakpoint_after == "reference"
    assert prompt.reference == load_playbook()


def test_no_breakpoint_fault_sends_no_breakpoint() -> None:
    _, breakpoint_after = build_prompt("no_breakpoint")
    assert breakpoint_after is None


def test_below_minimum_fault_uses_the_short_playbook() -> None:
    prompt, breakpoint_after = build_prompt("below_minimum")
    assert prompt.reference == load_playbook(short=True)
    assert len(prompt.reference) < len(load_playbook())
    assert breakpoint_after == "reference"


def test_timestamp_fault_puts_a_time_at_the_top_of_the_instructions() -> None:
    prompt, _ = build_prompt("timestamp_first", datetime(2027, 1, 1, 9, 30, 5))
    assert prompt.instructions.startswith("Current time: 2027-01-01T09:30:05\n")
    assert prompt.instructions.endswith(INSTRUCTIONS)


def test_timestamp_fault_changes_between_calls() -> None:
    first, _ = build_prompt("timestamp_first", datetime(2027, 1, 1, 9, 0, 0))
    second, _ = build_prompt("timestamp_first", datetime(2027, 1, 1, 9, 0, 1))
    assert first.instructions != second.instructions


def test_an_unknown_fault_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown fault"):
        build_prompt("no_such_fault")


def test_full_playbook_is_the_long_form_and_the_short_form_is_shorter() -> None:
    assert len(load_playbook()) > len(load_playbook(short=True)) > 0


def test_answer_key_has_twenty_contracts_and_each_file_exists() -> None:
    key = json.loads((DATA / "answer_key.json").read_text(encoding="utf-8"))
    assert len(key) == 20
    for entry in key:
        assert (DATA / entry["file"]).exists()


def test_answer_key_risk_levels_follow_the_playbook_rules() -> None:
    from ccarp.labs.lab2_1_tokens.rules import risk_level

    key = json.loads((DATA / "answer_key.json").read_text(encoding="utf-8"))
    for entry in key:
        assert entry["risk_level"] == risk_level(entry["liability_cap"], entry["notice_days"])


def test_answer_key_has_the_planned_gaps() -> None:
    key = json.loads((DATA / "answer_key.json").read_text(encoding="utf-8"))
    assert sum(1 for e in key if e["effective_date"] is None) == 3
    assert sum(1 for e in key if e["notice_days"] is None) == 2
    assert sum(1 for e in key if e["liability_cap"] is None) == 3


def test_offline_default_makes_no_model_call(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    def no_client(*_: Any, **__: Any) -> None:
        raise AssertionError("the offline default must not call a model")

    monkeypatch.setattr(lab_run, "make_client", no_client)
    assert lab_run.main([]) == 0
    assert "offline: no model call made" in capsys.readouterr().out


def test_the_budget_stops_a_run_before_the_next_call(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(lab_run, "FIXTURES_DIR", tmp_path)
    monkeypatch.setattr(lab_run, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(lab_run, "ledger_total", lambda: 1.99)
    monkeypatch.setattr(lab_run, "make_client", lambda *_, **__: object())
    monkeypatch.setattr(lab_run, "_count_request", lambda *_args, **_kw: 100_000)

    def fail_if_called(*_: Any, **__: Any) -> None:
        raise AssertionError("no call may be made once the estimate passes the budget")

    monkeypatch.setattr(lab_run, "_review", fail_if_called)
    contracts = lab_run._load_contracts(2)
    out_path = tmp_path / "results.jsonl"
    with pytest.raises(lab_run.LabStop, match="Nothing more was called"):
        lab_run._run_model(lab_run.load_model(lab_run.load_config(), "haiku_4_5"), None, contracts,
                           out_path, budget_usd=2.00)
