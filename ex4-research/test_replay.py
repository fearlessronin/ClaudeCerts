"""Offline replay of one recorded live run (fixtures/music-film-haiku). No API calls.

These tests check the saved output of a real run: parsing, the report check, logging, and
context passing. They do not check what the model would say today; that needs a live run.
"""

from __future__ import annotations

import json
from pathlib import Path

from report_check import check_report
from research import parse_subagent_text

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "music-film-haiku"


def _records(name: str) -> list[dict]:
    return [json.loads(line) for line in (FIXTURE / name).read_text(encoding="utf-8").splitlines() if line]


def test_recorded_report_passes_the_checker() -> None:
    report = (FIXTURE / "report.md").read_text(encoding="utf-8")
    assert check_report(report) == []


def test_every_recorded_subagent_result_parses_to_its_logged_result() -> None:
    results = [r for r in _records("results.jsonl") if r["type"] == "subagent_result" and "result" in r]
    assert results, "fixture should contain validated subagent results"
    for record in results:
        parsed, error, _notes = parse_subagent_text(record["raw"])
        assert error == ""
        assert parsed is not None
        assert parsed.model_dump() == record["result"]


def test_validation_errors_are_logged_with_their_raw_output() -> None:
    errors = [r for r in _records("results.jsonl") if r["type"] == "validation_error"]
    for record in errors:
        assert record["error"], "a validation error must say what failed"
        assert record["raw"], "a validation error must keep the raw output"


def test_analyst_received_the_urls_it_needed() -> None:
    analyst_calls = [c for c in _records("calls.jsonl") if c["subagent_type"] == "analyst"]
    assert analyst_calls
    assert "https://" in analyst_calls[0]["input_prompt"]


def test_synthesizer_received_the_findings_json() -> None:
    synth_calls = [c for c in _records("calls.jsonl") if c["subagent_type"] == "synthesizer"]
    assert synth_calls
    assert '"findings"' in synth_calls[0]["input_prompt"]


def test_default_searchers_were_batched_in_one_message() -> None:
    searchers = [c for c in _records("calls.jsonl") if c["subagent_type"] == "searcher"]
    assert len(searchers) == 2
    assert len({c["message_id"] for c in searchers}) == 1
