"""Offline tests for the structured-output probe, the single-feature option and the matrix merge."""

import csv
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ccarp.core.config import load_config, load_surface
from ccarp.core.trace import Trace
from ccarp.labs.lab1_1_surface.probe import Row, probe_structured_output, run_all_probes
from ccarp.labs.lab1_1_surface.run import _merge_rows


class _Messages:
    """A fake messages resource that records the arguments of each create call."""

    def __init__(self, response: Any) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def create(self, output_config: Any = None, **kwargs: Any) -> Any:
        self.calls.append({"output_config": output_config, **kwargs})
        return self.response


def _client(messages: _Messages) -> Any:
    return SimpleNamespace(messages=messages)


def _trace(tmp_path: Path) -> Trace:
    return Trace(tmp_path / "t.jsonl", context={})


def test_structured_output_sends_the_schema_in_output_config(tmp_path: Path) -> None:
    response = SimpleNamespace(content=[SimpleNamespace(type="text", text='{"ok": true}')],
                               usage=SimpleNamespace(input_tokens=5, output_tokens=3))
    messages = _Messages(response)
    surface = load_surface(load_config(), "anthropic_api")
    row = probe_structured_output(_client(messages), surface, _trace(tmp_path))
    sent = messages.calls[0]["output_config"]
    assert sent["format"]["type"] == "json_schema"
    assert sent["format"]["schema"]["required"] == ["ok"]
    assert row.status == "supported"


def test_merge_replaces_only_the_matching_rows(tmp_path: Path) -> None:
    path = tmp_path / "feature_matrix.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["feature", "surface", "status", "detail"])
        writer.writerow(["tool_use", "bedrock_us", "supported", "kept"])
        writer.writerow(["structured_output", "bedrock_us", "not_tested", "old"])
        writer.writerow(["structured_output", "anthropic_api", "not_tested", "old"])
    fresh = [Row("structured_output", "bedrock_us", "supported", "new")]
    merged = _merge_rows(path, fresh)
    assert [(row.feature, row.surface, row.status) for row in merged] == [
        ("tool_use", "bedrock_us", "supported"),
        ("structured_output", "bedrock_us", "supported"),
        ("structured_output", "anthropic_api", "not_tested"),
    ]


def test_unknown_single_feature_is_rejected(tmp_path: Path) -> None:
    surface = load_surface(load_config(), "anthropic_api")
    with pytest.raises(ValueError, match="unknown feature"):
        run_all_probes(_client(_Messages(None)), surface, _trace(tmp_path), only="no_such_feature")
