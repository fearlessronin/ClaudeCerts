"""Message Batches API: submit one request per document (or chunk), poll until ended, collect by custom_id.

custom_id is the filename, or 'filename#n' for a chunk. Results are matched by custom_id, never by order.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from extract import Usage, parse_tool_input, usage_of


@dataclass(frozen=True)
class BatchOutcome:
    custom_id: str
    raw: dict[str, Any] | None
    usage: Usage
    error: str | None


def submit_batch(client: Any, requests: list[tuple[str, dict[str, Any]]]) -> str:
    """Submit (custom_id, params) pairs. Returns the batch id."""
    payload = [{"custom_id": cid, "params": params} for cid, params in requests]
    return client.messages.batches.create(requests=payload).id


def wait_for_batch(
    client: Any,
    batch_id: str,
    poll_seconds: float = 60.0,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Poll until processing_status is 'ended'. Batches can take up to 24 hours, so this blocks for a long time."""
    while True:
        batch = client.messages.batches.retrieve(batch_id)
        if batch.processing_status == "ended":
            return batch
        sleep(poll_seconds)


def collect_results(client: Any, batch_id: str) -> dict[str, BatchOutcome]:
    outcomes: dict[str, BatchOutcome] = {}
    for entry in client.messages.batches.results(batch_id):
        outcomes[entry.custom_id] = _outcome_of(entry)
    return outcomes


def _outcome_of(entry: Any) -> BatchOutcome:
    result = entry.result
    if result.type != "succeeded":
        detail = getattr(getattr(result, "error", None), "message", None) or result.type
        return BatchOutcome(entry.custom_id, None, Usage(0, 0), f"batch result {result.type}: {detail}")
    try:
        raw = parse_tool_input(result.message)
    except Exception as err:  # the model answered without the forced tool call
        return BatchOutcome(entry.custom_id, None, usage_of(result.message), str(err))
    return BatchOutcome(entry.custom_id, raw, usage_of(result.message), None)
