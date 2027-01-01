"""Offline tests for the token meter: breakpoint placement, output config, measurement and breakdown."""

from types import SimpleNamespace
from typing import Any

import pytest

from ccarp.apps.token_meter.meter import (
    CallStats,
    Prompt,
    breakdown,
    build_system,
    measure_call,
    output_config,
    summarise,
)
from ccarp.core.config import load_config, load_model

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
PROMPT = Prompt(instructions="Extract four fields.", reference="Playbook text here.", schema=SCHEMA)


class _Messages:
    def __init__(self, response: Any) -> None:
        self.response = response
        self.created: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.created.append(kwargs)
        return self.response

    def count_tokens(self, **kwargs: Any) -> Any:
        # Count words in the system text and the user text, plus one for each output_config key.
        words = sum(len(block["text"].split()) for block in kwargs.get("system", []) or [])
        for message in kwargs.get("messages", []):
            content = message["content"]
            words += len(content.split()) if isinstance(content, str) else sum(
                len(block["text"].split()) for block in content)
        words += len(kwargs.get("output_config", {}) or {})
        return SimpleNamespace(input_tokens=words)


def _client(response: Any) -> Any:
    messages = _Messages(response)
    return SimpleNamespace(messages=messages)


def _model(name: str = "haiku_5_5") -> Any:
    return load_model(load_config(), name)


def test_breakpoint_after_reference_marks_only_the_reference_block() -> None:
    blocks = build_system(PROMPT, "reference")
    assert "cache_control" not in blocks[0]
    assert blocks[1]["cache_control"] == {"type": "ephemeral"}


def test_breakpoint_after_instructions_marks_only_the_instructions_block() -> None:
    blocks = build_system(PROMPT, "instructions")
    assert blocks[0]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in blocks[1]


def test_no_breakpoint_marks_nothing() -> None:
    assert all("cache_control" not in block for block in build_system(PROMPT, None))


def test_unknown_breakpoint_is_rejected() -> None:
    with pytest.raises(ValueError, match="breakpoint_after"):
        build_system(PROMPT, "item")


def test_effort_is_sent_only_when_the_model_takes_one() -> None:
    assert output_config(_model("haiku_5_5"), SCHEMA)["effort"] == "low"
    assert "effort" not in output_config(_model("haiku_4_5"), SCHEMA)


def test_measure_call_reads_text_blocks_and_skips_thinking() -> None:
    usage = SimpleNamespace(input_tokens=10, output_tokens=4, cache_creation_input_tokens=100,
                            cache_read_input_tokens=200)
    response = SimpleNamespace(
        content=[SimpleNamespace(type="thinking", thinking="hmm"), SimpleNamespace(type="text", text='{"ok": true}')],
        usage=usage, stop_reason="end_turn")
    stats = measure_call(_client(response), _model(), PROMPT, "Contract text.")
    assert stats.text == '{"ok": true}'
    assert stats.total_input == 10 + 100 + 200
    assert stats.cache_read_tokens == 200


def test_measure_call_sends_the_breakpoint_and_the_schema() -> None:
    usage = SimpleNamespace(input_tokens=1, output_tokens=1, cache_creation_input_tokens=0,
                            cache_read_input_tokens=0)
    client = _client(SimpleNamespace(content=[], usage=usage, stop_reason="end_turn"))
    measure_call(client, _model("haiku_5_5"), PROMPT, "Contract text.")
    sent = client.messages.created[0]
    assert sent["system"][1]["cache_control"] == {"type": "ephemeral"}
    assert sent["output_config"]["format"]["schema"] == SCHEMA
    assert sent["output_config"]["effort"] == "low"


def test_breakdown_counts_each_part_without_the_baseline() -> None:
    parts = breakdown(_client(None), _model(), PROMPT, "Contract text here.")
    assert parts["instructions"] == 3  # "Extract four fields." is three words
    assert parts["reference"] == 3  # "Playbook text here." is three words
    # "Contract:" plus the three words of the item is four words, minus the one-word baseline.
    assert parts["item"] == 3


def test_summarise_gives_hit_rate_and_cost_per_1000_calls() -> None:
    stats = [CallStats("m", 100, 10, 0, 300, 1.0, 0.001, "end_turn", "{}"),
             CallStats("m", 100, 10, 0, 300, 3.0, 0.003, "end_turn", "{}")]
    figures = summarise(stats)
    # Each call has 100 uncached tokens and 300 cache reads, so 600 reads out of 800 input tokens.
    assert figures["cache_hit_rate"] == pytest.approx(600 / 800)
    assert figures["median_latency_s"] == 2.0
    assert figures["slowest_latency_s"] == 3.0
    assert figures["cost_per_1000_calls_usd"] == pytest.approx(2.0)


def test_summarise_of_nothing_reports_zero_calls() -> None:
    assert summarise([]) == {"calls": 0}
