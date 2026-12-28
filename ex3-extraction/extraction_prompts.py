"""System prompt for extraction: rules, date normalization, and few-shot examples.

The examples are separate from docs/, so the labelled fixtures are not test answers the model has seen.
"""

from __future__ import annotations

SYSTEM_PROMPT = """You extract fields from one business document by calling the extract_invoice tool.

Rules:
- Record only what the document states. Never calculate a value the document does not write.
  Example: "payment due thirty days after delivery" is not a due date. Use null for due_date.
- If a value is not in the document, use null. Do not guess.
- invoice_date is the date an invoice was issued. It is not an order date, a delivery date, or a due date.
  A purchase order has an order date, which is not an invoice date: use null for invoice_date on a purchase order.
- stated_total is the total as written. If no total is written as an amount, use null.
- Dates: output ISO 8601, YYYY-MM-DD. Read a numeric date like 03/01/26 as MM/DD/YY (March 1, 2026),
  unless the document says otherwise. When a date is ambiguous, lower its field_confidence.
- line_items: one entry per itemised line, with the amount as printed, or null if the document prints no amount for it.
  Leave the list empty if there are none.
- calculated_total: the sum of the line item amounts, or null if there are no line items.
- conflict_detected: true if the line items do not sum to stated_total, or the document contradicts itself.
- document_type: one of invoice, receipt, credit_note, unclear, other. For any other kind of document
  (for example a purchase order), use 'other' and set document_type_detail.
- field_confidence: a number from 0 to 1 for each field you filled in, keyed by field name.
"""

EXAMPLE_TABLE = """Example 1 (table layout)
Document:
ACME TOOLS LTD
Invoice A-88
Date: 03/02/26
Due: 2026-03-30
Item        Qty   Amount
Drill         2    90.00
Bits          1    30.00
TOTAL                120.00

Tool call:
{"vendor": "Acme Tools Ltd", "document_type": "invoice", "document_type_detail": null,
 "stated_total": 120.0, "invoice_date": "2026-03-02", "due_date": "2026-03-30", "po_number": null,
 "line_items": [{"description": "Drill", "amount": 90.0}, {"description": "Bits", "amount": 30.0}],
 "calculated_total": 120.0, "conflict_detected": false,
 "field_confidence": {"vendor": 0.98, "document_type": 0.95, "stated_total": 0.98,
                      "invoice_date": 0.8, "due_date": 0.98, "po_number": 0.9}}
"""

EXAMPLE_NARRATIVE = """Example 2 (narrative layout)
Document:
Bramble Consulting
Invoice 0456, issued January 20, 2026.
Our fee for the January audit is 750.00. Please pay within 14 days of this invoice.

Tool call:
{"vendor": "Bramble Consulting", "document_type": "invoice", "document_type_detail": null,
 "stated_total": 750.0, "invoice_date": "2026-01-20", "due_date": null, "po_number": null,
 "line_items": [], "calculated_total": null, "conflict_detected": false,
 "field_confidence": {"vendor": 0.95, "document_type": 0.9, "stated_total": 0.9,
                      "invoice_date": 0.95, "due_date": 0.9}}
"""

FEW_SHOT = EXAMPLE_TABLE + "\n" + EXAMPLE_NARRATIVE

FULL_SYSTEM = SYSTEM_PROMPT + "\n" + FEW_SHOT
