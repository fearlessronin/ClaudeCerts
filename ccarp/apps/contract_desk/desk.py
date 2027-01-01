"""Contract desk: read one contract, pick a runtime, extract four fields, and report the residency verdict."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ccarp.apps.contract_desk.agent_sdk_runner import run_agent_sdk
from ccarp.apps.contract_desk.messages_loop import run_messages_loop
from ccarp.apps.contract_desk.tools import RecordStore
from ccarp.core.client import make_client
from ccarp.core.config import Policy, Surface
from ccarp.core.cost import estimate_cost
from ccarp.core.residency import check_residency
from ccarp.core.trace import Trace

FIELDS = ("counterparty", "effective_date", "termination_clause", "liability_cap")

SYSTEM_PROMPT = (
    "You read one contract. Extract counterparty, effective_date, termination_clause and "
    "liability_cap. Use null for any field the contract does not state; never guess. "
    "Look up the counterparty, then save the fields with update_record using contract_id "
    "from the file name. End your reply with one JSON object holding exactly those four keys."
)


def parse_extraction(text: str) -> dict[str, Any]:
    """Pull the last JSON object out of the reply. Missing keys become null."""
    start, end = text.rfind("{"), text.rfind("}")
    parsed: dict[str, Any] = {}
    if start != -1 and end > start:
        try:
            loaded = json.loads(text[start : end + 1])
            if isinstance(loaded, dict):
                parsed = loaded
        except json.JSONDecodeError:
            parsed = {}
    return {field: parsed.get(field) for field in FIELDS}


def run_desk(
    surface: Surface,
    policy: Policy,
    runtime: str,
    contract_path: Path,
    trace: Trace,
    client: Any | None = None,
) -> dict[str, Any]:
    verdict = check_residency(surface, policy)
    trace.write({
        "event": "residency", "verdict": verdict.label, "reason": verdict.reason,
        "provider": surface.provider, "region": surface.region, "model": surface.model_id,
        "inference_geo": surface.inference_geo, "policy": policy.name,
    })
    contract_text = contract_path.read_text(encoding="utf-8")
    store = RecordStore()
    user_text = f"contract_id: {contract_path.stem}\n\n{contract_text}"

    if runtime == "messages_loop":
        outcome = run_messages_loop(client or make_client(surface), surface, SYSTEM_PROMPT,
                                    user_text, store, trace)
    elif runtime == "agent_sdk":
        outcome = run_agent_sdk(surface, SYSTEM_PROMPT, user_text, store, trace)
    else:
        raise ValueError(f"unknown runtime {runtime!r}")

    cost = _cost(surface, outcome)
    fields = parse_extraction(outcome.get("text", ""))
    trace.write({"event": "run_result", "runtime": runtime, "cost_usd": cost,
                 "stop_reason": outcome.get("stop_reason"), "tool_calls": outcome.get("tool_calls"),
                 "fields": fields, "records_saved": sorted(store.records)})
    return {
        "runtime": runtime,
        "surface": surface.name,
        "residency": verdict.label,
        "fields": fields,
        "records_saved": sorted(store.records),
        "stop_reason": outcome.get("stop_reason"),
        "cost_usd": cost,
    }


def _cost(surface: Surface, outcome: dict[str, Any]) -> float | None:
    if "cost_usd" in outcome and outcome["cost_usd"] is not None:
        return float(outcome["cost_usd"])
    usage = outcome.get("usage") or {}
    if surface.price is None:
        return None
    return estimate_cost(
        surface.price,
        int(usage.get("input_tokens", 0)),
        int(usage.get("output_tokens", 0)),
        int(usage.get("cache_write_tokens", 0)),
        int(usage.get("cache_read_tokens", 0)),
        surface.price_multiplier,
    )
