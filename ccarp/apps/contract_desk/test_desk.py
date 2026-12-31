"""Offline tests for the desk: extraction parsing, the tool store, and an end-to-end run with a fake client."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ccarp.apps.contract_desk.desk import FIELDS, parse_extraction, run_desk
from ccarp.apps.contract_desk.tools import (
    RecordStore,
    lookup_counterparty,
    run_tool,
    update_record,
)
from ccarp.core.config import load_config, load_policy, load_surface
from ccarp.core.trace import Trace

SAMPLES = Path(__file__).resolve().parent / "samples"


def test_parse_extraction_reads_the_last_json_object() -> None:
    text = 'Working... {"draft": true}\nFinal: {"counterparty": "Acme Corp", "effective_date": "2026-03-01", "termination_clause": "60 days", "liability_cap": "USD 250,000"}'
    fields = parse_extraction(text)
    assert fields["counterparty"] == "Acme Corp"
    assert fields["liability_cap"] == "USD 250,000"


def test_parse_extraction_fills_missing_fields_with_null() -> None:
    fields = parse_extraction('{"counterparty": "Globex Ltd"}')
    assert fields["counterparty"] == "Globex Ltd"
    assert fields["termination_clause"] is None
    assert set(fields) == set(FIELDS)


def test_parse_extraction_returns_all_null_for_bad_json() -> None:
    assert all(value is None for value in parse_extraction("{not json").values())


def test_lookup_finds_a_known_counterparty_case_insensitively() -> None:
    assert lookup_counterparty("  ACME corp ") == {"id": "CP-001", "status": "active"}


def test_lookup_reports_not_found() -> None:
    assert lookup_counterparty("Nobody Inc") == {"status": "not_found"}


def test_update_record_saves_fields_in_the_store() -> None:
    store = RecordStore()
    update_record(store, "c1", {"counterparty": "Acme Corp"})
    assert store.records["c1"] == {"counterparty": "Acme Corp"}


def test_run_tool_returns_an_error_for_unknown_names() -> None:
    assert run_tool("nope", {}, RecordStore())["status"] == "error"


class _ScriptedClient:
    """Calls lookup once, then saves nothing and ends with the JSON answer."""

    def __init__(self) -> None:
        self.calls = 0
        self.messages = self

    def create(self, **_: Any) -> Any:
        self.calls += 1
        usage = SimpleNamespace(input_tokens=50, output_tokens=10, cache_read_input_tokens=0)
        if self.calls == 1:
            block = SimpleNamespace(type="tool_use", id="t1", name="lookup_counterparty", input={"name": "Acme Corp"})
            return SimpleNamespace(content=[block], stop_reason="tool_use", usage=usage)
        block = SimpleNamespace(type="text", text='{"counterparty": "Acme Corp", "effective_date": "2026-03-01", "termination_clause": "60 days", "liability_cap": "USD 250,000"}')
        return SimpleNamespace(content=[block], stop_reason="end_turn", usage=usage)


def test_run_desk_end_to_end_with_a_fake_client(tmp_path: Path) -> None:
    config = load_config()
    surface = load_surface(config, "bedrock_us")
    policy = load_policy(config, "us-only")
    result = run_desk(surface, policy, "messages_loop", SAMPLES / "contract_1.txt",
                      Trace(tmp_path / "t.jsonl"), client=_ScriptedClient())
    assert result["residency"] == "PASS"
    assert result["fields"]["counterparty"] == "Acme Corp"
    assert result["stop_reason"] == "end_turn"


def test_run_desk_logs_a_violation_for_the_global_profile(tmp_path: Path) -> None:
    config = load_config()
    surface = load_surface(config, "bedrock_us")
    global_surface = replace(surface, model_id="global.anthropic.x")
    result = run_desk(global_surface, load_policy(config, "us-only"), "messages_loop",
                      SAMPLES / "contract_1.txt", Trace(tmp_path / "t.jsonl"), client=_ScriptedClient())
    assert result["residency"] == "VIOLATION"
    lines = (tmp_path / "t.jsonl").read_text(encoding="utf-8").splitlines()
    assert any('"verdict": "VIOLATION"' in line for line in lines)
