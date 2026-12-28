"""Validation of one extraction: schema (format), line-item sums (semantic), and grounding of stated amounts.

Every issue has a kind, so a retry outcome can say why it failed:
- format: the output does not match the schema (missing key, bad date, bad enum)
- semantic: line items do not sum to stated_total, and conflict_detected is false
- grounding: stated_total is not a number that appears in the document (the model invented it)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from schema import Extraction

SUM_TOLERANCE = 0.01
CHUNK_CHARS = 1500


@dataclass(frozen=True)
class Issue:
    kind: str  # "format" | "semantic" | "grounding"
    message: str


def validate_extraction(raw: dict[str, Any], document_text: str) -> tuple[Extraction | None, list[Issue]]:
    """Return (validated extraction or None, issues). Schema errors stop the other checks."""
    try:
        extraction = Extraction.model_validate(raw)
    except ValidationError as err:
        return None, [Issue("format", _format_message(e)) for e in err.errors()]
    issues = [Issue("semantic", m) for m in sum_errors(extraction)]
    issues += [Issue("grounding", m) for m in grounding_errors(extraction, document_text)]
    return extraction, issues


def _format_message(error: dict[str, Any]) -> str:
    where = ".".join(str(part) for part in error["loc"]) or "(root)"
    return f"{where}: {error['msg']}"


def sum_errors(extraction: Extraction) -> list[str]:
    """Line items must sum to stated_total within a cent, or conflict_detected must be true."""
    if extraction.stated_total is None or not extraction.line_items:
        return []
    if any(item.amount is None for item in extraction.line_items):
        return []  # cannot sum an amount the document does not print
    line_sum = round(sum(item.amount for item in extraction.line_items), 2)
    if abs(line_sum - extraction.stated_total) <= SUM_TOLERANCE:
        return []
    if extraction.conflict_detected:
        return []
    return [
        f"line items sum to {line_sum:.2f} but stated_total is {extraction.stated_total:.2f}; "
        "set conflict_detected to true"
    ]


def grounding_errors(extraction: Extraction, document_text: str) -> list[str]:
    """A non-null stated_total must appear in the document as written (e.g. 2,500.00 or 2500.00)."""
    value = extraction.stated_total
    if value is None or amount_in_text(value, document_text):
        return []
    return [f"stated_total {value:.2f} does not appear in the document; use null if no total is stated"]


def amount_in_text(value: float, text: str) -> bool:
    variants = {f"{value:.2f}", f"{value:,.2f}", f"{value:g}"}
    return any(re.search(rf"(?<![\d.,]){re.escape(v)}(?![\d])", text) for v in variants)


def split_document(text: str, max_chars: int = CHUNK_CHARS) -> list[str]:
    """Split on blank lines into parts of at most max_chars. A short document is returned as one part."""
    if len(text) <= max_chars:
        return [text]
    parts: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        candidate = f"{current}\n\n{paragraph}" if current else paragraph
        if current and len(candidate) > max_chars:
            parts.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


def part_shape_problems(part: Any) -> list[str]:
    """Structural checks needed before merging: the parts must be objects, and line items must be objects."""
    if not isinstance(part, dict):
        return ["output is not a JSON object"]
    problems = []
    items = part.get("line_items") or []
    if not isinstance(items, list):
        problems.append("line_items is not a list")
    elif any(not isinstance(item, dict) for item in items):
        problems.append("a line item is not an object")
    if not isinstance(part.get("field_confidence") or {}, dict):
        problems.append("field_confidence is not an object")
    return problems


SCALAR_FIELDS = ("vendor", "document_type", "document_type_detail", "stated_total",
                 "invoice_date", "due_date", "po_number")


def merge_chunks(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine per-part extractions into one. First non-null value wins; two different non-null values
    set conflict_detected. Line items are concatenated and the sum check runs on the merged result only,
    because a part alone may hold some line items and not the total.
    """
    merged: dict[str, Any] = {}
    disagreement = False
    for field in SCALAR_FIELDS:
        values = [p.get(field) for p in parts if not _is_missing(p.get(field))]
        if field == "document_type" and any(v != "unclear" for v in values):
            values = [v for v in values if v != "unclear"]  # a chunk's 'unclear' says nothing when another chunk is specific
        merged[field] = values[0] if values else None
        if len({_comparable(v) for v in values}) > 1:
            disagreement = True
    line_items = [item for p in parts for item in (p.get("line_items") or [])]
    merged["line_items"] = line_items
    amounts = [i.get("amount") for i in line_items]
    merged["calculated_total"] = round(sum(amounts), 2) if line_items and None not in amounts else None
    merged["conflict_detected"] = disagreement
    merged["field_confidence"] = _min_confidence(parts)
    return merged


PLACEHOLDERS = {"unknown", "n/a", "none", "null", "not stated", ""}


def _is_missing(value: Any) -> bool:
    """None, or a placeholder the model wrote to fill a required field (for example 'UNKNOWN' for a chunk
    that does not contain the header). Such a value says nothing about the document."""
    if value is None:
        return True
    return isinstance(value, str) and value.strip().lower() in PLACEHOLDERS


def _comparable(value: Any) -> Any:
    """Text compares case- and space-insensitively, so 'MAPLE GROVE' and 'Maple Grove' agree. Numbers compare
    as rounded floats, so 275 and 275.00 agree."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    return " ".join(str(value).split()).lower()


def _min_confidence(parts: list[dict[str, Any]]) -> dict[str, float]:
    """Lowest confidence for each field, across only the parts that actually supplied that field.
    A part that did not supply a field says nothing about it."""
    result: dict[str, float] = {}
    for part in parts:
        for name, score in (part.get("field_confidence") or {}).items():
            if _is_missing(part.get(name)):
                continue
            result[name] = min(score, result.get(name, score))
    return result
