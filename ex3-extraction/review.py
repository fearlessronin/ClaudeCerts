"""Human review routing, and accuracy against labels.json.

Routed to review: any field with confidence below 0.7, any conflict_detected, any null required field,
and any document with no valid extraction. Confidence is the model's own estimate, so the accuracy
table is how you check whether it means anything.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from schema import REQUIRED_FIELDS, Extraction

CONFIDENCE_THRESHOLD = 0.7
LABEL_FIELDS = ("vendor", "document_type", "stated_total", "invoice_date", "due_date", "po_number", "conflict_detected")
AMOUNT_TOLERANCE = 0.01


def route(extraction: Extraction | None) -> list[str]:
    """Reasons this document needs a human. An empty list means no review needed."""
    if extraction is None:
        return ["no valid extraction"]
    reasons = [
        f"low confidence on {name} ({score:.2f})"
        for name, score in sorted(extraction.field_confidence.items())
        if score < CONFIDENCE_THRESHOLD
    ]
    if extraction.conflict_detected:
        reasons.append("conflict_detected")
    reasons += [f"required field {name} is null" for name in REQUIRED_FIELDS if getattr(extraction, name) in (None, "")]
    return reasons


def load_labels(path: Path) -> dict[str, dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def field_matches(field: str, expected: Any, actual: Any) -> bool:
    if field == "stated_total":
        if expected is None or actual is None:
            return expected is None and actual is None
        return abs(float(expected) - float(actual)) <= AMOUNT_TOLERANCE
    if isinstance(expected, str) or isinstance(actual, str):
        return _norm(expected) == _norm(actual)
    return expected == actual


def _norm(value: Any) -> str | None:
    return None if value is None else " ".join(str(value).split()).lower()


def accuracy(
    extractions: dict[str, Extraction | None],
    labels: dict[str, dict[str, Any]],
) -> tuple[dict[str, tuple[int, int]], dict[str, tuple[int, int]]]:
    """Returns (by document_type, by field), each as (correct, checked). Groups use the labelled type."""
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_field: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for name, label in labels.items():
        extraction = extractions.get(name)
        for field in LABEL_FIELDS:
            if field not in label:
                continue
            actual = getattr(extraction, field) if extraction is not None else None
            correct = field_matches(field, label[field], actual)
            for bucket in (by_type[label["document_type"]], by_field[field]):
                bucket[0] += int(correct)
                bucket[1] += 1
    return {k: (v[0], v[1]) for k, v in by_type.items()}, {k: (v[0], v[1]) for k, v in by_field.items()}


def format_accuracy(by_type: dict[str, tuple[int, int]], by_field: dict[str, tuple[int, int]]) -> str:
    lines = ["Accuracy by document_type:"]
    lines += [f"  {name:<14} {ok}/{n} ({ok / n:.0%})" for name, (ok, n) in sorted(by_type.items())]
    lines.append("Accuracy by field:")
    lines += [f"  {name:<18} {ok}/{n} ({ok / n:.0%})" for name, (ok, n) in sorted(by_field.items())]
    return "\n".join(lines)
