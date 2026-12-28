"""Offline tests: routing sends the right documents to a human, and accuracy compares against labels."""

from __future__ import annotations

from review import accuracy, field_matches, route
from schema import Extraction


def _ex(**overrides: object) -> Extraction:
    base = {"vendor": "Acme", "document_type": "invoice", "stated_total": 10.0,
            "field_confidence": {"vendor": 0.95, "stated_total": 0.9}}
    base.update(overrides)
    return Extraction.model_validate(base)


def test_clean_extraction_is_not_routed() -> None:
    assert route(_ex()) == []


def test_low_confidence_field_is_routed() -> None:
    reasons = route(_ex(field_confidence={"due_date": 0.4, "vendor": 0.95}))
    assert reasons == ["low confidence on due_date (0.40)"]


def test_confidence_exactly_at_threshold_is_not_routed() -> None:
    assert route(_ex(field_confidence={"due_date": 0.7})) == []


def test_conflict_is_routed() -> None:
    assert "conflict_detected" in route(_ex(conflict_detected=True))


def test_null_required_total_is_routed() -> None:
    assert "required field stated_total is null" in route(_ex(stated_total=None))


def test_missing_extraction_is_routed() -> None:
    assert route(None) == ["no valid extraction"]


def test_matching_fields_compare_loosely() -> None:
    assert field_matches("vendor", "Blue Harbor Cleaning Ltd", "BLUE  HARBOR CLEANING LTD")
    assert field_matches("stated_total", 275.0, 275.004)
    assert field_matches("stated_total", None, None)
    assert not field_matches("stated_total", None, 10.0)
    assert not field_matches("due_date", "2026-02-02", None)


def test_accuracy_groups_by_labelled_type_and_by_field() -> None:
    labels = {
        "a.txt": {"vendor": "Acme", "document_type": "invoice", "stated_total": 10.0, "due_date": None},
        "b.txt": {"vendor": "Beta", "document_type": "receipt", "stated_total": 5.0, "due_date": None},
    }
    extractions = {
        "a.txt": _ex(vendor="Acme", stated_total=10.0, due_date=None),
        "b.txt": _ex(vendor="Wrong", document_type="receipt", stated_total=5.0, due_date="2026-01-01"),
    }
    by_type, by_field = accuracy(extractions, labels)
    assert by_type["invoice"] == (4, 4)
    assert by_type["receipt"] == (2, 4)  # vendor wrong; due_date wrongly filled
    assert by_field["vendor"] == (1, 2)
    assert by_field["due_date"] == (1, 2)


def test_missing_extraction_scores_as_wrong_for_non_null_labels() -> None:
    labels = {"a.txt": {"vendor": "Acme", "document_type": "invoice", "stated_total": None}}
    by_type, _ = accuracy({"a.txt": None}, labels)
    assert by_type["invoice"] == (1, 3)  # only the null total matches
