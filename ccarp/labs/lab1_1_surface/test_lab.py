"""Offline tests for lab 1.1: faults, the probe statuses, error scrubbing, and the CLI guard rails."""

from types import SimpleNamespace
from typing import Any

from ccarp.core.config import Policy, load_config, load_surface
from ccarp.core.residency import check_residency
from ccarp.core.trace import Trace
from ccarp.labs.lab1_1_surface.faults import apply_fault, apply_global_profile
from ccarp.labs.lab1_1_surface.probe import (
    probe_batches,
    probe_prompt_caching,
    probe_structured_output,
    probe_tool_use,
    scrub,
)
from ccarp.labs.lab1_1_surface.run import main

US_ONLY = Policy(name="us-only")


class _Messages:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error

    def create(self, **_: Any) -> Any:
        if self.error is not None:
            raise self.error
        return self.response


class _NoOutputFormat:
    """A client whose messages.create has no output_format parameter, like an older SDK."""

    def create(self, model: str, max_tokens: int, messages: list[Any], **kwargs: Any) -> Any:
        raise AssertionError("must not be called")


def _client(messages: Any) -> Any:
    return SimpleNamespace(messages=messages)


def _trace(tmp_path: Any) -> Trace:
    return Trace(tmp_path / "t.jsonl")


def test_global_profile_fault_turns_the_us_profile_into_global() -> None:
    surface = load_surface(load_config(), "bedrock_us")
    faulted = apply_global_profile(surface)
    assert faulted.model_id.startswith("global.")
    assert faulted.model_id == "global.anthropic.claude-haiku-4-5-20251001-v1:0"


def test_global_profile_fault_fails_the_us_only_guard() -> None:
    faulted = apply_fault("global_profile", load_surface(load_config(), "bedrock_us"))
    verdict = check_residency(faulted, US_ONLY)
    assert verdict.label == "VIOLATION"


def test_global_profile_fault_leaves_anthropic_surfaces_alone() -> None:
    surface = load_surface(load_config(), "anthropic_api")
    assert apply_global_profile(surface) == surface


def test_no_fault_changes_nothing() -> None:
    surface = load_surface(load_config(), "bedrock_us")
    assert apply_fault(None, surface) == surface


def test_scrub_removes_account_numbers_and_arns() -> None:
    text = "AccessDenied for arn:aws:bedrock:us-east-2:123456789012:inference-profile/x in 123456789012"
    cleaned = scrub(text)
    assert "123456789012" not in cleaned
    assert "arn:" not in cleaned
    assert "<account>" in cleaned


def test_tool_use_probe_is_supported_when_a_tool_block_returns(tmp_path: Any) -> None:
    block = SimpleNamespace(type="tool_use")
    response = SimpleNamespace(content=[block], usage=None)
    surface = load_surface(load_config(), "anthropic_api")
    row = probe_tool_use(_client(_Messages(response)), surface, _trace(tmp_path))
    assert row.status == "supported"


def test_tool_use_probe_is_not_observed_without_a_tool_block(tmp_path: Any) -> None:
    response = SimpleNamespace(content=[SimpleNamespace(type="text")], usage=None)
    surface = load_surface(load_config(), "anthropic_api")
    row = probe_tool_use(_client(_Messages(response)), surface, _trace(tmp_path))
    assert row.status == "not_observed"


def test_provider_error_is_recorded_as_error_with_scrubbed_text(tmp_path: Any) -> None:
    error = RuntimeError("denied for arn:aws:iam::123456789012:role/lab")
    surface = load_surface(load_config(), "bedrock_us")
    row = probe_tool_use(_client(_Messages(error=error)), surface, _trace(tmp_path))
    assert row.status == "error"
    assert "123456789012" not in row.detail
    assert "RuntimeError" in row.detail


def test_prompt_caching_is_not_observed_when_the_second_call_reads_nothing(tmp_path: Any) -> None:
    usage = SimpleNamespace(input_tokens=10, output_tokens=2, cache_read_input_tokens=0)
    response = SimpleNamespace(content=[], usage=usage)
    surface = load_surface(load_config(), "anthropic_api")
    row = probe_prompt_caching(_client(_Messages(response)), surface, _trace(tmp_path))
    assert row.status == "not_observed"


def test_structured_output_is_not_tested_when_the_sdk_lacks_the_parameter(tmp_path: Any) -> None:
    surface = load_surface(load_config(), "anthropic_api")
    client = SimpleNamespace(messages=_NoOutputFormat())
    row = probe_structured_output(client, surface, _trace(tmp_path))
    assert row.status == "not_tested"


def test_batches_is_not_tested_when_the_client_has_no_batches(tmp_path: Any) -> None:
    surface = load_surface(load_config(), "bedrock_us")
    row = probe_batches(_client(_Messages()), surface, _trace(tmp_path))
    assert row.status == "not_tested"


def test_probe_flag_without_live_is_refused(capsys: Any) -> None:
    assert main(["--probe"]) == 2


def test_offline_run_makes_no_model_call_and_returns_zero(capsys: Any) -> None:
    assert main(["--fault", "global_profile"]) == 0
    out = capsys.readouterr().out
    assert "offline: no model call made" in out
    assert "VIOLATION" in out  # the guard flags the global profile before any call
