"""Offline tests: batch requests carry custom_id, polling waits for 'ended', and results are matched by custom_id."""

from __future__ import annotations

from batch import collect_results, submit_batch, wait_for_batch
from extract import build_request
from fakes import FakeClient, tool_message


def test_submit_sends_one_request_per_custom_id() -> None:
    client = FakeClient()
    params = build_request("claude-haiku-5-5", "doc")
    batch_id = submit_batch(client, [("01-a_txt", params), ("02-b_txt-part1", params)])
    assert batch_id == "batch_test_1"
    assert [r["custom_id"] for r in client.messages.batches.submitted] == ["01-a_txt", "02-b_txt-part1"]
    assert client.messages.batches.submitted[0]["params"]["tool_choice"]["name"] == "extract_invoice"


def test_wait_polls_until_ended() -> None:
    client = FakeClient(statuses=("in_progress", "in_progress", "ended"))
    sleeps: list[float] = []
    batch = wait_for_batch(client, "batch_test_1", poll_seconds=5, sleep=sleeps.append)
    assert batch.processing_status == "ended"
    assert sleeps == [5, 5]


def test_collect_matches_results_by_custom_id() -> None:
    client = FakeClient(batch_results={
        "b.txt": tool_message({"vendor": "B"}, input_tokens=10, output_tokens=2),
        "a.txt": tool_message({"vendor": "A"}, input_tokens=30, output_tokens=4),
    })
    outcomes = collect_results(client, "batch_test_1")
    assert outcomes["a.txt"].raw == {"vendor": "A"} and outcomes["a.txt"].error is None
    assert outcomes["b.txt"].usage.input_tokens == 10


def test_errored_entry_is_recorded_as_an_error() -> None:
    client = FakeClient(batch_results={"c.txt": ("errored", "overloaded")})
    outcome = collect_results(client, "batch_test_1")["c.txt"]
    assert outcome.raw is None
    assert "overloaded" in outcome.error
