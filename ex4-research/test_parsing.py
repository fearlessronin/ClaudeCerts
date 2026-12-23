"""Offline tests for subagent output parsing and the repairs it is allowed to make."""

from __future__ import annotations

from research import normalize_result, parse_subagent_text

GOOD = (
    '{"status": "ok", "findings": [{"claim": "c", "evidence_excerpt": "e", '
    '"source_url": "https://example.com/a", "source_title": "t", "publication_date": "2025-05-22"}], '
    '"error": null}'
)


def test_plain_json_parses_with_no_notes() -> None:
    result, error, notes = parse_subagent_text(GOOD)
    assert error == "" and result is not None and notes == []


def test_wrapper_text_before_json_is_skipped() -> None:
    result, error, _ = parse_subagent_text("[Subagent hand-back] report follows:\n  " + GOOD)
    assert result is not None, error


def test_trailing_text_after_json_is_ignored() -> None:
    result, error, _ = parse_subagent_text(GOOD + "\n\nNote: done.")
    assert result is not None, error


def test_status_synonym_is_mapped_and_logged() -> None:
    result, error, notes = parse_subagent_text(GOOD.replace('"ok"', '"Success"'))
    assert result is not None and result.status == "ok"
    assert any("Success" in n for n in notes)


def test_missing_status_is_inferred_and_logged() -> None:
    no_status = GOOD.replace('"status": "ok", ', "")
    result, error, notes = parse_subagent_text(no_status)
    assert result is not None and result.status == "ok"
    assert any("status missing" in n for n in notes)


def test_missing_status_with_error_is_inferred_failed() -> None:
    text = '{"findings": [], "error": {"failure_type": "transient", "attempted_query": "film"}}'
    result, error, _ = parse_subagent_text(text)
    assert result is not None and result.status == "failed", error


def test_no_json_at_all_is_an_error_not_a_success() -> None:
    result, error, _ = parse_subagent_text("NOTE: this agent stopped at its turn limit.")
    assert result is None and "no JSON" in error


def test_truncated_json_is_an_error() -> None:
    result, error, _ = parse_subagent_text(GOOD[:-20])
    assert result is None and error


def test_missing_source_url_is_still_rejected_not_repaired() -> None:
    bad = GOOD.replace('"source_url": "https://example.com/a", ', "")
    result, error, notes = parse_subagent_text(bad)
    assert result is None and "source_url" in error
    assert notes == []


def test_normalize_leaves_non_dict_alone() -> None:
    assert normalize_result(["x"]) == (["x"], [])


def test_attempted_query_list_is_joined_and_logged() -> None:
    text = ('{"status": "failed", "findings": [], "error": {"failure_type": "transient", '
            '"attempted_query": ["a", "b"]}}')
    result, error, notes = parse_subagent_text(text)
    assert result is not None, error
    assert result.error is not None and result.error.attempted_query == "a; b"
    assert any("attempted_query" in n for n in notes)


def test_analyst_short_field_names_are_mapped_and_logged() -> None:
    short = (
        '{"status": "ok", "findings": [{"claim": "c", "excerpt": "e", "url": "https://example.com/a", '
        '"title": "t", "date": "2025-05-22", "publisher": "x"}]}'
    )
    result, error, notes = parse_subagent_text(short)
    assert result is not None, error
    assert result.findings[0].evidence_excerpt == "e"
    assert result.findings[0].source_url == "https://example.com/a"
    assert any("excerpt" in n for n in notes)
