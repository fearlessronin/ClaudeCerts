"""Mock tools for the contract desk. They read and write an in-memory store and touch no real system."""

from __future__ import annotations

from typing import Any

# Synthetic counterparties only.
COUNTERPARTIES: dict[str, dict[str, str]] = {
    "acme corp": {"id": "CP-001", "status": "active"},
    "globex ltd": {"id": "CP-002", "status": "suspended"},
}

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "lookup_counterparty",
        "description": "Look up a counterparty by its company name. Returns its id and status, or not_found.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Company name, as written in the contract"}},
            "required": ["name"],
        },
    },
    {
        "name": "update_record",
        "description": "Save extracted fields to a contract record. Use only after extraction is complete.",
        "input_schema": {
            "type": "object",
            "properties": {
                "contract_id": {"type": "string"},
                "fields": {"type": "object", "description": "Extracted fields; null means not found"},
            },
            "required": ["contract_id", "fields"],
        },
    },
]


class RecordStore:
    """Holds saved records for one run. Starts empty each time."""

    def __init__(self) -> None:
        self.records: dict[str, dict[str, Any]] = {}


def lookup_counterparty(name: str) -> dict[str, str]:
    found = COUNTERPARTIES.get(name.strip().lower())
    if found is None:
        return {"status": "not_found"}
    return dict(found)


def update_record(store: RecordStore, contract_id: str, fields: dict[str, Any]) -> dict[str, str]:
    store.records[contract_id] = dict(fields)
    return {"status": "saved", "contract_id": contract_id}


def run_tool(name: str, args: dict[str, Any], store: RecordStore) -> dict[str, Any]:
    """Dispatch a tool call. Unknown names return an error instead of raising."""
    if name == "lookup_counterparty":
        return lookup_counterparty(str(args.get("name", "")))
    if name == "update_record":
        return update_record(store, str(args.get("contract_id", "")), dict(args.get("fields") or {}))
    return {"status": "error", "reason": f"unknown tool {name}"}
