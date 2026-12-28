"""Offline tests: the schema accepts valid extractions, rejects bad ones, and the tool input_schema matches the model."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from schema import DOCUMENT_TYPES, EXTRACT_INVOICE_TOOL, REQUIRED_FIELDS, Extraction


def _valid(**overrides: object) -> dict:
    base = {
        "vendor": "Northwind Print Supply",
        "document_type": "invoice",
        "stated_total": 235.0,
        "invoice_date": "2026-01-03",
        "due_date": "2026-02-02",
        "po_number": "PO-8821",
        "line_items": [{"description": "Paper", "amount": 100.0}],
        "calculated_total": 100.0,
        "conflict_detected": False,
        "field_confidence": {"vendor": 0.95, "stated_total": 0.9},
    }
    base.update(overrides)
    return base


def test_complete_extraction_is_accepted() -> None:
    assert Extraction.model_validate(_valid()).vendor == "Northwind Print Supply"


def test_optional_fields_can_be_omitted() -> None:
    minimal = {"vendor": "X", "document_type": "receipt", "stated_total": 4.5}
    extraction = Extraction.model_validate(minimal)
    assert extraction.due_date is None and extraction.line_items == [] and extraction.conflict_detected is False


def test_null_stated_total_is_accepted() -> None:
    assert Extraction.model_validate(_valid(stated_total=None)).stated_total is None


@pytest.mark.parametrize("missing", ["vendor", "document_type", "stated_total"])
def test_missing_required_key_is_rejected(missing: str) -> None:
    raw = _valid()
    del raw[missing]
    with pytest.raises(ValidationError):
        Extraction.model_validate(raw)


def test_unknown_document_type_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Extraction.model_validate(_valid(document_type="contract"))


@pytest.mark.parametrize("bad_date", ["Jan 3 2026", "03/01/26", "2026-02-30"])
def test_non_iso_or_impossible_date_is_rejected(bad_date: str) -> None:
    with pytest.raises(ValidationError):
        Extraction.model_validate(_valid(invoice_date=bad_date))


def test_other_type_requires_detail() -> None:
    with pytest.raises(ValidationError):
        Extraction.model_validate(_valid(document_type="other", document_type_detail=None))
    ok = Extraction.model_validate(_valid(document_type="other", document_type_detail="purchase order"))
    assert ok.document_type_detail == "purchase order"


def test_confidence_outside_zero_to_one_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Extraction.model_validate(_valid(field_confidence={"vendor": 1.4}))


def test_tool_required_fields_match_the_model() -> None:
    model_required = {name for name, f in Extraction.model_fields.items() if f.is_required()}
    tool_required = set(EXTRACT_INVOICE_TOOL["input_schema"]["required"])
    assert model_required == set(REQUIRED_FIELDS) == tool_required


def test_tool_enum_matches_the_model_enum() -> None:
    enum = EXTRACT_INVOICE_TOOL["input_schema"]["properties"]["document_type"]["enum"]
    assert tuple(enum) == DOCUMENT_TYPES


def test_tool_properties_cover_every_model_field() -> None:
    tool_props = set(EXTRACT_INVOICE_TOOL["input_schema"]["properties"])
    assert tool_props == set(Extraction.model_fields)


def test_line_item_without_a_printed_amount_is_accepted() -> None:
    extraction = Extraction.model_validate(_valid(line_items=[{"description": "Placement fee", "amount": None}]))
    assert extraction.line_items[0].amount is None
