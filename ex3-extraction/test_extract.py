"""Offline tests: the request forces extract_invoice, and the answer is read only from the tool_use block."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from extract import ExtractionError, build_request, call_sync, parse_tool_input
from fakes import FakeClient, text_message, tool_message
from schema import EXTRACT_INVOICE_TOOL


def test_request_forces_the_extraction_tool() -> None:
    params = build_request("claude-haiku-5-5", "Total 5.00")
    assert params["tool_choice"] == {"type": "tool", "name": "extract_invoice"}
    assert params["tools"] == [EXTRACT_INVOICE_TOOL]


def test_request_wraps_the_document_and_has_the_few_shot_examples() -> None:
    params = build_request("claude-haiku-5-5", "Total 5.00")
    assert "<document>\nTotal 5.00\n</document>" in params["messages"][0]["content"]
    assert "Example 1 (table layout)" in params["system"]
    assert "Example 2 (narrative layout)" in params["system"]


def test_chunk_request_says_which_part_it_is() -> None:
    text = build_request("claude-haiku-5-5", "page", part=(2, 3))["messages"][0]["content"]
    assert "part 2 of 3" in text


def test_feedback_is_appended_to_the_request() -> None:
    text = build_request("claude-haiku-5-5", "doc", feedback="Validation errors: x")["messages"][0]["content"]
    assert text.endswith("Validation errors: x")


def test_parse_reads_the_tool_use_block_and_ignores_text() -> None:
    message = SimpleNamespace(content=[
        SimpleNamespace(type="text", text="Here is the data."),
        SimpleNamespace(type="tool_use", name="extract_invoice", input={"vendor": "Acme"}),
    ])
    assert parse_tool_input(message) == {"vendor": "Acme"}


def test_text_only_response_raises() -> None:
    with pytest.raises(ExtractionError):
        parse_tool_input(text_message())


def test_call_sync_returns_input_and_usage() -> None:
    client = FakeClient(sync_responses=[tool_message({"vendor": "Acme"}, input_tokens=321, output_tokens=45)])
    raw, usage = call_sync(client, build_request("claude-haiku-5-5", "doc"))
    assert raw == {"vendor": "Acme"}
    assert (usage.input_tokens, usage.output_tokens) == (321, 45)
    assert client.sync.calls[0]["tool_choice"]["name"] == "extract_invoice"
