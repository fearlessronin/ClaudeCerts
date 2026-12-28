"""The extraction schema: a pydantic model for validation, and the matching tool input_schema for the API.

The two must agree on which fields are required. tests in test_schema.py check that.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

DOCUMENT_TYPES = ("invoice", "receipt", "credit_note", "unclear", "other")
DocumentType = Literal["invoice", "receipt", "credit_note", "unclear", "other"]
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED_FIELDS = ("vendor", "document_type", "stated_total")
DATE_FIELDS = ("invoice_date", "due_date")
CONFIDENCE_FIELDS = ("vendor", "document_type", "stated_total", "invoice_date", "due_date", "po_number")


class LineItem(BaseModel):
    description: str
    amount: float | None = None  # null when the document prints no amount for the item


class Extraction(BaseModel):
    """One extracted document. Required fields have no default, so pydantic rejects a missing key.

    stated_total is required but nullable: null means the document does not state a total.
    """

    vendor: str
    document_type: DocumentType
    document_type_detail: str | None = None
    stated_total: float | None
    invoice_date: str | None = None
    due_date: str | None = None
    po_number: str | None = None
    line_items: list[LineItem] = Field(default_factory=list)
    calculated_total: float | None = None
    conflict_detected: bool = False
    field_confidence: dict[str, float] = Field(default_factory=dict)

    @field_validator("invoice_date", "due_date")
    @classmethod
    def _iso_date(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not ISO_DATE.match(value):
            raise ValueError(f"must be YYYY-MM-DD, got {value!r}")
        date.fromisoformat(value)  # rejects impossible dates such as 2026-02-30
        return value

    @field_validator("field_confidence")
    @classmethod
    def _confidence_range(cls, value: dict[str, float]) -> dict[str, float]:
        for name, score in value.items():
            if not 0.0 <= score <= 1.0:
                raise ValueError(f"confidence for {name} must be between 0 and 1, got {score}")
        return value

    @model_validator(mode="after")
    def _detail_for_other(self) -> Extraction:
        if self.document_type == "other" and not self.document_type_detail:
            raise ValueError("document_type_detail is required when document_type is 'other'")
        return self


def _nullable(json_type: str) -> dict[str, Any]:
    return {"type": [json_type, "null"]}


EXTRACT_INVOICE_TOOL: dict[str, Any] = {
    "name": "extract_invoice",
    "description": (
        "Record the fields of one business document (invoice, receipt, credit note, or other). "
        "Use null for any value the document does not state. Never calculate a value that is not written."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "vendor": {"type": "string", "description": "The company that issued the document."},
            "document_type": {
                "type": "string",
                "enum": list(DOCUMENT_TYPES),
                "description": "Use 'other' for any type not listed, and set document_type_detail.",
            },
            "document_type_detail": {
                **_nullable("string"),
                "description": "Required when document_type is 'other', e.g. 'purchase order'.",
            },
            "stated_total": {
                **_nullable("number"),
                "description": "The total as written in the document. Null if no amount is stated.",
            },
            "invoice_date": {**_nullable("string"), "description": "The date the invoice was issued, as YYYY-MM-DD. Not an order date, delivery date, or due date. For a purchase order, null: an order date is not an invoice date."},
            "due_date": {**_nullable("string"), "description": "ISO 8601 YYYY-MM-DD, or null if no date is written."},
            "po_number": {**_nullable("string"), "description": "Purchase order number, or null."},
            "line_items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "amount": {**_nullable("number"), "description": "Null if the document prints no amount."},
                    },
                    "required": ["description", "amount"],
                },
            },
            "calculated_total": {
                **_nullable("number"),
                "description": "The sum of line_items amounts, or null if there are no line items.",
            },
            "conflict_detected": {
                "type": "boolean",
                "description": "True if the line items do not sum to stated_total, or the document contradicts itself.",
            },
            "field_confidence": {
                "type": "object",
                "description": "Confidence from 0 to 1 for each extracted field, keyed by field name.",
                "additionalProperties": {"type": "number"},
            },
        },
        "required": list(REQUIRED_FIELDS),
    },
}
