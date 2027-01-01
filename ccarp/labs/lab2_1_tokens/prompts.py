"""The prompt pieces the contract review uses: instructions, the output schema and the playbook."""

from __future__ import annotations

from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"

INSTRUCTIONS = (
    "You review one commercial services agreement against the playbook in the reference. "
    "Return only the JSON object that the output schema asks for."
)

# The output schema, sent as output_config.format. Every field is present; a missing fact is null.
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "counterparty": {"type": ["string", "null"]},
        "effective_date": {"type": ["string", "null"], "description": "ISO 8601 date, YYYY-MM-DD"},
        "termination_clause": {"type": ["string", "null"]},
        "liability_cap": {"type": ["number", "null"], "description": "USD, no symbols"},
        "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
    },
    "required": ["counterparty", "effective_date", "termination_clause", "liability_cap", "risk_level"],
    "additionalProperties": False,
}


def load_playbook(short: bool = False) -> str:
    """The full playbook (about 4,500 tokens on Haiku 4.5), or the short form (about 1,850)."""
    name = "playbook_short.md" if short else "playbook.md"
    return (DATA_DIR / name).read_text(encoding="utf-8")
