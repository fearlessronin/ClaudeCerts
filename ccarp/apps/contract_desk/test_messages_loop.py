"""Offline tests for the Messages loop, using a fake client that replays scripted responses."""

from types import SimpleNamespace
from typing import Any

from ccarp.apps.contract_desk.messages_loop import MAX_ITERATIONS, run_messages_loop
from ccarp.apps.contract_desk.tools import RecordStore
from ccarp.core.config import Surface
from ccarp.core.trace import Trace

SURFACE = Surface("bedrock_us", "bedrock", "us-east-2", "us.x", None, None, "default")


class FakeMessages:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if not self.responses:
            raise AssertionError("fake client ran out of scripted responses")
        return self.responses.pop(0)


class FakeClient:
    def __init__(self, responses: list[Any]) -> None:
        self.messages = FakeMessages(responses)


def text(value: str, stop: str = "end_turn") -> Any:
    block = SimpleNamespace(type="text", text=value)
    return SimpleNamespace(content=[block], stop_reason=stop, usage=_usage())


def tool_use(name: str, args: dict[str, Any], tool_id: str = "t1") -> Any:
    block = SimpleNamespace(type="tool_use", id=tool_id, name=name, input=args)
    return SimpleNamespace(content=[block], stop_reason="tool_use", usage=_usage())


def _usage() -> SimpleNamespace:
    return SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=0)


def run(client: FakeClient, tmp_path: Any) -> dict[str, Any]:
    return run_messages_loop(client, SURFACE, "system", "contract", RecordStore(), Trace(tmp_path / "t.jsonl"))


def test_loop_runs_a_tool_then_ends_on_end_turn(tmp_path: Any) -> None:
    client = FakeClient([tool_use("lookup_counterparty", {"name": "Acme Corp"}), text("done")])
    outcome = run(client, tmp_path)
    assert outcome["stop_reason"] == "end_turn"
    assert outcome["tool_calls"] == ["lookup_counterparty"]
    assert outcome["iterations"] == 2


def test_loop_stops_at_the_iteration_guard(tmp_path: Any) -> None:
    client = FakeClient([tool_use("lookup_counterparty", {"name": "x"}) for _ in range(MAX_ITERATIONS)])
    outcome = run(client, tmp_path)
    assert outcome["stop_reason"] == "max_iterations"
    assert outcome["iterations"] == MAX_ITERATIONS


def test_loop_branches_on_stop_reason_not_on_text(tmp_path: Any) -> None:
    # The text says to call a tool, but stop_reason is max_tokens: no tool may run.
    client = FakeClient([text("I will now call lookup_counterparty", stop="max_tokens")])
    outcome = run(client, tmp_path)
    assert outcome["stop_reason"] == "max_tokens"
    assert outcome["tool_calls"] == []


def test_unknown_tool_is_returned_as_an_error_result(tmp_path: Any) -> None:
    client = FakeClient([tool_use("delete_everything", {}), text("ok")])
    run(client, tmp_path)
    second_call_messages = client.messages.calls[1]["messages"]
    tool_result = second_call_messages[-1]["content"][0]
    assert tool_result["is_error"] is True
    assert tool_result["tool_use_id"] == "t1"


def test_usage_is_summed_across_iterations(tmp_path: Any) -> None:
    client = FakeClient([tool_use("lookup_counterparty", {"name": "Acme Corp"}), text("done")])
    outcome = run(client, tmp_path)
    assert outcome["usage"]["input_tokens"] == 200
    assert outcome["usage"]["output_tokens"] == 40


def test_the_model_request_carries_the_surface_model_id(tmp_path: Any) -> None:
    client = FakeClient([text("done")])
    run(client, tmp_path)
    assert client.messages.calls[0]["model"] == "us.x"
