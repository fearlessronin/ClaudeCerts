"""Offline tests for the whole run with a fake client: a failed validation is retried once with feedback,
a long document is split into custom_ids, and the budget cap stops work before the API is called."""

from __future__ import annotations

import re

import pytest

from cost import BudgetExceeded, Pricing, estimate_usd
from extract import build_request
from fakes import FakeClient, tool_message
from pipeline import plan_requests, run_pipeline

PRICING = Pricing(input_per_mtok=1.0, output_per_mtok=5.0, batch_discount=0.5)
PARTS = [("Paper", 150.0), ("Toner", 75.0), ("Handling", 40.0)]
DOC_A = "ACME LTD\nInvoice A-1\nPaper 150.00\nToner 75.00\nHandling 40.00\nTOTAL 275.00\n"
DOC_B = "BETA LTD\nFee 40.00\nTOTAL 40.00\n"


def _raw_a(conflict: bool) -> dict:
    return {
        "vendor": "Acme Ltd", "document_type": "invoice", "stated_total": 275.0,
        "invoice_date": "2026-01-11", "conflict_detected": conflict,
        "line_items": [{"description": d, "amount": a} for d, a in PARTS],
        "field_confidence": {"stated_total": 0.9},
    }


RAW_B = {
    "vendor": "Beta Ltd", "document_type": "invoice", "stated_total": 40.0,
    "line_items": [{"description": "Fee", "amount": 40.0}], "conflict_detected": False,
    "field_confidence": {"stated_total": 0.95},
}


def test_plan_gives_plain_ids_for_short_documents_and_part_ids_for_long_ones() -> None:
    long_doc = "\n\n".join(["y" * 400] * 5)
    requests, cids = plan_requests({"short.txt": DOC_B, "long.txt": long_doc}, "claude-haiku-5-5")
    assert cids["short.txt"] == ["short_txt"]
    assert len(cids["long.txt"]) > 1
    assert cids["long.txt"] == [f"long_txt-part{i}" for i in range(1, len(cids["long.txt"]) + 1)]
    assert [cid for cid, _ in requests] == cids["short.txt"] + cids["long.txt"]


def test_every_custom_id_matches_the_batch_api_pattern() -> None:
    pattern = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
    docs = {"01-northwind-table.txt": DOC_B, "10-maplegrove-long.txt": "\n\n".join(["z" * 900] * 4)}
    requests, _ = plan_requests(docs, "claude-haiku-5-5")
    assert requests and all(pattern.match(cid) for cid, _ in requests)


def test_failed_validation_is_retried_once_and_fixed() -> None:
    # Batch: doc A forgets to flag the mismatch; doc B is clean.
    client = FakeClient(
        batch_results={"a_txt": tool_message(_raw_a(conflict=False)), "b_txt": tool_message(RAW_B)},
        sync_responses=[tool_message(_raw_a(conflict=True))],
    )
    records, cost = run_pipeline(client, {"a.txt": DOC_A, "b.txt": DOC_B}, "claude-haiku-5-5", 1.0, PRICING,
                                 sleep=lambda _s: None)
    a, b = records["a.txt"], records["b.txt"]
    assert a.retry == "fixed" and a.extraction is not None
    assert any("conflict_detected" in r for r in a.review_reasons)
    assert b.retry == "not_needed" and b.review_reasons == []
    retry_call = client.sync.calls[0]
    assert "set conflict_detected to true" in retry_call["messages"][0]["content"]
    # Documents are processed in turn, so a retry can be logged before a later document's batch entry.
    assert sorted(e["stage"] for e in cost.entries) == ["batch", "batch", "retry"]


def test_retry_that_still_fails_is_classified_and_not_accepted() -> None:
    bad = _raw_a(conflict=False)
    client = FakeClient(batch_results={"a_txt": tool_message(bad)}, sync_responses=[tool_message(bad)])
    records, _ = run_pipeline(client, {"a.txt": DOC_A}, "claude-haiku-5-5", 1.0, PRICING, sleep=lambda _s: None)
    assert records["a.txt"].retry == "other"
    assert records["a.txt"].extraction is None
    assert records["a.txt"].review_reasons == ["no valid extraction"]


def test_batch_error_is_retried_without_feedback() -> None:
    client = FakeClient(batch_results={"b_txt": ("errored", "overloaded")},
                        sync_responses=[tool_message(RAW_B)])
    records, _ = run_pipeline(client, {"b.txt": DOC_B}, "claude-haiku-5-5", 1.0, PRICING, sleep=lambda _s: None)
    assert records["b.txt"].retry == "fixed"
    assert "Validation errors" not in client.sync.calls[0]["messages"][0]["content"]


def test_first_pass_over_budget_is_refused_before_submitting() -> None:
    client = FakeClient(batch_results={})
    with pytest.raises(BudgetExceeded):
        run_pipeline(client, {"b.txt": DOC_B}, "claude-haiku-5-5", 0.0000001, PRICING, sleep=lambda _s: None)
    assert client.messages.batches.submitted == []


def test_retry_is_skipped_when_it_would_exceed_the_cap() -> None:
    requests, _ = plan_requests({"a.txt": DOC_A}, "claude-haiku-5-5")
    first_pass = sum(estimate_usd(p, PRICING, batch=True) for _, p in requests)
    cap = first_pass + 0.000001  # first pass fits; the retry (non-batch, larger estimate) does not
    client = FakeClient(batch_results={"a_txt": tool_message(_raw_a(conflict=False))})
    records, _ = run_pipeline(client, {"a.txt": DOC_A}, "claude-haiku-5-5", cap, PRICING, sleep=lambda _s: None)
    assert records["a.txt"].retry == "budget_skipped"
    assert client.sync.calls == []


def test_long_document_is_merged_from_its_parts() -> None:
    page1 = "MAPLE\nPaper 60.00\n"
    page2 = "Toner 40.00\nTOTAL 100.00\n"
    long_text = "\n\n".join([page1 + "x" * 900, page2 + "y" * 900])
    part1 = {"vendor": "Maple", "document_type": "invoice", "stated_total": None,
             "line_items": [{"description": "Paper", "amount": 60.0}], "field_confidence": {"vendor": 0.9}}
    part2 = {"vendor": None, "document_type": "invoice", "stated_total": 100.0,
             "line_items": [{"description": "Toner", "amount": 40.0}], "field_confidence": {"stated_total": 0.9}}
    client = FakeClient(batch_results={"m_txt-part1": tool_message(part1), "m_txt-part2": tool_message(part2)})
    records, _ = run_pipeline(client, {"m.txt": long_text}, "claude-haiku-5-5", 1.0, PRICING, sleep=lambda _s: None)
    assert records["m.txt"].retry == "not_needed"
    assert records["m.txt"].extraction is not None
    assert records["m.txt"].extraction.stated_total == 100.0


def test_build_request_is_the_same_for_batch_and_sync() -> None:
    requests, _ = plan_requests({"b.txt": DOC_B}, "claude-haiku-5-5")
    assert requests[0][1] == build_request("claude-haiku-5-5", DOC_B)


def test_malformed_chunk_goes_to_retry_instead_of_crashing() -> None:
    long_text = "\n\n".join([("MAPLE\nPaper 60.00\n" + "x" * 900), ("Toner 40.00\nTOTAL 100.00\n" + "y" * 900)])
    part1 = {"vendor": "Maple", "document_type": "invoice", "stated_total": None,
             "line_items": [{"description": "Paper", "amount": 60.0}]}
    bad = {"vendor": None, "document_type": "invoice", "stated_total": 100.0, "line_items": ["Toner 40.00"]}
    # The retried part 2 returns only its own item, so the merged sum is 100.00.
    part2_fixed = {"vendor": None, "document_type": "invoice", "stated_total": 100.0,
                   "line_items": [{"description": "Toner", "amount": 40.0}]}
    client = FakeClient(batch_results={"m_txt-part1": tool_message(part1), "m_txt-part2": tool_message(bad)},
                        sync_responses=[tool_message(part2_fixed)])
    records, _ = run_pipeline(client, {"m.txt": long_text}, "claude-haiku-5-5", 1.0, PRICING, sleep=lambda _s: None)
    assert records["m.txt"].retry == "fixed"
    assert any("line item is not an object" in i for i in records["m.txt"].first_pass_issues)
    assert records["m.txt"].part_retries == ["part 2: fixed"]
    assert records["m.txt"].extraction.stated_total == 100.0
    assert len(client.sync.calls) == 1  # only the bad part was sent again


def test_only_the_failing_part_is_retried_not_the_whole_document() -> None:
    long_text = "\n\n".join([("MAPLE\nPaper 60.00\n" + "x" * 900), ("Toner 40.00\nTOTAL 100.00\n" + "y" * 900)])
    good_1 = {"vendor": "Maple", "document_type": "invoice", "stated_total": None,
              "line_items": [{"description": "Paper", "amount": 60.0}]}
    good_2 = {"vendor": None, "document_type": "invoice", "stated_total": 100.0,
              "line_items": [{"description": "Toner", "amount": 40.0}]}
    client = FakeClient(batch_results={"m_txt-part1": tool_message(good_1), "m_txt-part2": tool_message(good_2)})
    records, _ = run_pipeline(client, {"m.txt": long_text}, "claude-haiku-5-5", 1.0, PRICING, sleep=lambda _s: None)
    assert records["m.txt"].retry == "not_needed"
    assert client.sync.calls == []
