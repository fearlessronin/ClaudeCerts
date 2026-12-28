"""Offline tests: the retry message carries the document, the failed output and each error;
outcomes are classified as fixed, format, information_absent, or other."""

from __future__ import annotations

from retry import build_feedback, classify
from validate import Issue


def test_feedback_contains_document_failed_output_and_each_error() -> None:
    issues = [
        Issue("semantic", "line items sum to 265.00 but stated_total is 275.00; set conflict_detected to true"),
        Issue("format", "invoice_date: must be YYYY-MM-DD"),
    ]
    text = build_feedback("PIONEER FREIGHT CO\nTotal due: 275.00", {"vendor": "Pioneer Freight Co"}, issues)
    assert "PIONEER FREIGHT CO" in text
    assert '"vendor": "Pioneer Freight Co"' in text
    assert "[semantic] line items sum to 265.00" in text
    assert "[format] invoice_date: must be YYYY-MM-DD" in text
    assert "Fix only the errors listed" in text


def test_feedback_tells_the_model_to_use_null_rather_than_invent() -> None:
    text = build_feedback("doc", {}, [Issue("grounding", "stated_total 500.00 does not appear")])
    assert "null" in text and "do not change values that were correct" in text


def test_no_issues_after_retry_is_fixed() -> None:
    assert classify([]) == "fixed"


def test_format_error_after_retry_is_format() -> None:
    assert classify([Issue("format", "due_date: must be YYYY-MM-DD")]) == "format"


def test_ungrounded_total_after_retry_is_information_absent() -> None:
    assert classify([Issue("grounding", "stated_total 500.00 does not appear")]) == "information_absent"


def test_remaining_semantic_issue_is_other() -> None:
    assert classify([Issue("semantic", "line items sum to 265.00 but stated_total is 275.00")]) == "other"


def test_format_takes_precedence_over_grounding() -> None:
    issues = [Issue("grounding", "stated_total 500.00 does not appear"), Issue("format", "vendor: missing")]
    assert classify(issues) == "format"
