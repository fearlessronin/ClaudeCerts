"""Test doubles for the Anthropic client. Not a test module: pytest does not collect this file."""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any


CUSTOM_ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def tool_message(raw: dict[str, Any], input_tokens: int = 1000, output_tokens: int = 200) -> SimpleNamespace:
    block = SimpleNamespace(type="tool_use", name="extract_invoice", input=raw)
    usage = SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens)
    return SimpleNamespace(content=[block], usage=usage)


def text_message() -> SimpleNamespace:
    """A response that answered in text and never called the tool."""
    usage = SimpleNamespace(input_tokens=1000, output_tokens=20)
    return SimpleNamespace(content=[SimpleNamespace(type="text", text="I cannot help with that.")], usage=usage)


class FakeMessages:
    def __init__(self, sync_responses: list[Any]) -> None:
        self._responses = list(sync_responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **params: Any) -> Any:
        self.calls.append(params)
        return self._responses.pop(0)


class FakeBatches:
    def __init__(self, results: dict[str, Any], statuses: tuple[str, ...] = ("ended",)) -> None:
        self._results = results  # custom_id -> message, or ("errored", message) tuple
        self._statuses = list(statuses)
        self.submitted: list[dict[str, Any]] = []

    def create(self, requests: list[dict[str, Any]]) -> SimpleNamespace:
        for request in requests:  # enforce the real API's rule, so a bad custom_id fails offline
            if not CUSTOM_ID.match(request["custom_id"]):
                raise ValueError(f"400: custom_id {request['custom_id']!r} does not match the pattern")
        self.submitted = requests
        return SimpleNamespace(id="batch_test_1")

    def retrieve(self, batch_id: str) -> SimpleNamespace:
        status = self._statuses.pop(0) if len(self._statuses) > 1 else self._statuses[0]
        return SimpleNamespace(id=batch_id, processing_status=status)

    def results(self, batch_id: str) -> list[SimpleNamespace]:
        entries = []
        for cid, value in self._results.items():
            if isinstance(value, tuple):
                result = SimpleNamespace(type="errored", error=SimpleNamespace(message=value[1]))
            else:
                result = SimpleNamespace(type="succeeded", message=value)
            entries.append(SimpleNamespace(custom_id=cid, result=result))
        return entries


class FakeClient:
    def __init__(self, batch_results: dict[str, Any] | None = None, sync_responses: list[Any] | None = None,
                 statuses: tuple[str, ...] = ("ended",)) -> None:
        self.messages = SimpleNamespace(
            create=FakeMessages(sync_responses or []).create,
            batches=FakeBatches(batch_results or {}, statuses),
        )
        self.sync = self.messages.create.__self__  # the FakeMessages instance, for call inspection
