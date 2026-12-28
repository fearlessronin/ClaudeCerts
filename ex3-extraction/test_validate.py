"""Offline tests: the semantic check flags the mismatched document, grounding catches invented totals,
and chunks merge correctly."""

from __future__ import annotations

from pathlib import Path

from validate import amount_in_text, merge_chunks, split_document, validate_extraction

DOCS = Path(__file__).resolve().parent / "docs"


def _raw(total: float | None, items: list[tuple[str, float]], conflict: bool = False) -> dict:
    return {
        "vendor": "Pioneer Freight Co",
        "document_type": "invoice",
        "stated_total": total,
        "invoice_date": "2026-01-11",
        "line_items": [{"description": d, "amount": a} for d, a in items],
        "conflict_detected": conflict,
    }


PIONEER_ITEMS = [("Pallet transfer", 150.0), ("Fuel surcharge", 75.0), ("Handling fee", 40.0)]


def test_mismatched_sum_without_conflict_flag_is_a_semantic_issue() -> None:
    text = (DOCS / "06-pioneer-mismatch.txt").read_text(encoding="utf-8")
    _, issues = validate_extraction(_raw(275.0, PIONEER_ITEMS, conflict=False), text)
    semantic = [i for i in issues if i.kind == "semantic"]
    assert len(semantic) == 1
    assert "265.00" in semantic[0].message and "275.00" in semantic[0].message


def test_mismatched_sum_with_conflict_flag_passes() -> None:
    text = (DOCS / "06-pioneer-mismatch.txt").read_text(encoding="utf-8")
    extraction, issues = validate_extraction(_raw(275.0, PIONEER_ITEMS, conflict=True), text)
    assert extraction is not None and issues == []


def test_sum_within_one_cent_passes() -> None:
    text = "Total 265.00"
    _, issues = validate_extraction(_raw(265.004, PIONEER_ITEMS), text)
    assert not [i for i in issues if i.kind == "semantic"]


def test_no_line_items_skips_the_sum_check() -> None:
    _, issues = validate_extraction(_raw(275.0, []), "Total 275.00")
    assert issues == []


def test_invented_total_is_a_grounding_issue() -> None:
    _, issues = validate_extraction(_raw(500.0, []), "The amount is as per master agreement.")
    assert [i.kind for i in issues] == ["grounding"]


def test_total_written_with_thousands_separator_is_grounded() -> None:
    assert amount_in_text(2500.0, "The retainer for January is $2,500.00.")
    assert amount_in_text(2500.0, "Total 2500.00")
    assert not amount_in_text(250.0, "Total 2500.00")


def test_schema_error_is_a_format_issue_and_no_extraction() -> None:
    extraction, issues = validate_extraction({"vendor": "X", "document_type": "invoice"}, "text")
    assert extraction is None
    assert issues and all(i.kind == "format" for i in issues)


def test_split_keeps_short_documents_whole() -> None:
    assert split_document("short", max_chars=100) == ["short"]


def test_split_long_document_into_parts_at_blank_lines() -> None:
    page = "x" * 60
    text = "\n\n".join([page] * 6)
    parts = split_document(text, max_chars=150)
    assert len(parts) > 1
    assert all(len(p) <= 150 for p in parts)
    assert "\n\n".join(parts).replace("\n\n", "") == text.replace("\n\n", "")


def test_merge_takes_first_non_null_and_concatenates_items() -> None:
    parts = [
        {"vendor": "Maple", "stated_total": None, "line_items": [{"description": "a", "amount": 10.0}],
         "field_confidence": {"vendor": 0.9}},
        {"vendor": None, "stated_total": 25.0, "line_items": [{"description": "b", "amount": 15.0}],
         "field_confidence": {"vendor": 0.6, "stated_total": 0.8}},
    ]
    merged = merge_chunks(parts)
    assert merged["vendor"] == "Maple"
    assert merged["stated_total"] == 25.0
    assert [i["description"] for i in merged["line_items"]] == ["a", "b"]
    assert merged["calculated_total"] == 25.0
    assert merged["conflict_detected"] is False
    # Part 2 gave no vendor, so its 0.6 says nothing about the vendor; only part 1's 0.9 counts.
    assert merged["field_confidence"]["vendor"] == 0.9


def test_merge_flags_disagreeing_parts_as_conflict() -> None:
    parts = [{"stated_total": 25.0}, {"stated_total": 30.0}]
    assert merge_chunks(parts)["conflict_detected"] is True


def test_case_and_spacing_differences_are_not_a_conflict() -> None:
    parts = [{"vendor": "MAPLE GROVE OFFICE SUPPLY"}, {"vendor": "Maple  Grove Office Supply"}]
    merged = merge_chunks(parts)
    assert merged["conflict_detected"] is False
    assert merged["vendor"] == "MAPLE GROVE OFFICE SUPPLY"


def test_number_formatting_differences_are_not_a_conflict() -> None:
    assert merge_chunks([{"stated_total": 275}, {"stated_total": 275.00}])["conflict_detected"] is False


def test_confidence_ignores_parts_that_did_not_supply_the_field() -> None:
    parts = [
        {"stated_total": None, "field_confidence": {"stated_total": 0.0}},
        {"stated_total": 3340.2, "field_confidence": {"stated_total": 0.9}},
    ]
    assert merge_chunks(parts)["field_confidence"]["stated_total"] == 0.9


def test_sum_check_is_skipped_when_an_item_has_no_amount() -> None:
    raw = _raw(480.0, [("Binding kits", None)])
    extraction, issues = validate_extraction(raw, "Total 480.00")
    assert extraction is not None and not [i for i in issues if i.kind == "semantic"]


def test_merge_with_an_unpriced_item_leaves_calculated_total_empty() -> None:
    merged = merge_chunks([{"line_items": [{"description": "a", "amount": None}]}, {"line_items": []}])
    assert merged["calculated_total"] is None


def test_placeholder_vendor_from_a_chunk_is_not_used_or_conflicting() -> None:
    parts = [{"vendor": "Maple Grove Office Supply"}, {"vendor": "UNKNOWN"}, {"vendor": "unknown"}]
    merged = merge_chunks(parts)
    assert merged["vendor"] == "Maple Grove Office Supply"
    assert merged["conflict_detected"] is False


def test_placeholder_confidence_does_not_lower_the_field_minimum() -> None:
    parts = [{"vendor": "UNKNOWN", "field_confidence": {"vendor": 0.0}},
             {"vendor": "Maple", "field_confidence": {"vendor": 0.9}}]
    assert merge_chunks(parts)["field_confidence"]["vendor"] == 0.9


def test_unclear_document_type_from_a_chunk_does_not_conflict_with_a_specific_one() -> None:
    merged = merge_chunks([{"document_type": "invoice"}, {"document_type": "unclear"}, {"document_type": "unclear"}])
    assert merged["document_type"] == "invoice"
    assert merged["conflict_detected"] is False
