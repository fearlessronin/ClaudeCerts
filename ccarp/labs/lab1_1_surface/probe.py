"""Feature probe: one tiny request per feature on one surface.

Each probe returns a Row with a status:
  supported     the feature worked and the expected block or field came back
  not_observed  the call succeeded, but the expected result did not appear
  error        the provider returned an error; the detail holds the scrubbed text
  not_tested   this SDK version or client has no such feature, so no call was made
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ccarp.core.client import request_extras
from ccarp.core.config import Surface
from ccarp.core.cost import estimate_cost, usage_tokens
from ccarp.core.trace import Trace

# About 6,000 tokens, so it clears Haiku 4.5's 4,096-token minimum for caching.
LONG_SYSTEM = "\n".join(f"Clause {i}: the parties agree to the terms in this sentence." for i in range(450))


@dataclass(frozen=True)
class Row:
    feature: str
    surface: str
    status: str
    detail: str
    cost_usd: float = 0.0


def scrub(text: str) -> str:
    """Remove account numbers and ARNs from error text before it is written to a fixture."""
    text = re.sub(r"arn:[^\s'\"]+", "<arn>", text)
    text = re.sub(r"\b\d{12}\b", "<account>", text)
    return text[:300]


def _cost(surface: Surface, usage: Any) -> float:
    if surface.price is None or usage is None:
        return 0.0
    tokens = usage_tokens(usage)
    return estimate_cost(surface.price, tokens["input_tokens"], tokens["output_tokens"],
                         tokens["cache_write_tokens"], tokens["cache_read_tokens"], surface.price_multiplier)


def _run(feature: str, surface: Surface, trace: Trace, action: Callable[[], Row]) -> Row:
    try:
        row = action()
    except Exception as error:  # noqa: BLE001 - the provider's error is the data this probe records
        row = Row(feature, surface.name, "error", scrub(f"{type(error).__name__}: {error}"))
    trace.write({"event": "probe", "feature": feature, "surface": surface.name,
                 "status": row.status, "detail": row.detail, "cost_usd": row.cost_usd})
    return row


def probe_tool_use(client: Any, surface: Surface, trace: Trace) -> Row:
    def action() -> Row:
        tool = {"name": "get_time", "description": "Return the time.",
                "input_schema": {"type": "object", "properties": {}}}
        response = client.messages.create(
            model=surface.model_id, max_tokens=64, tools=[tool],
            tool_choice={"type": "tool", "name": "get_time"},
            messages=[{"role": "user", "content": "Call get_time."}], **request_extras(surface))
        found = any(block.type == "tool_use" for block in response.content)
        return Row("tool_use", surface.name, "supported" if found else "not_observed",
                   "tool_use block returned" if found else "no tool_use block",
                   _cost(surface, response.usage))
    return _run("tool_use", surface, trace, action)


def probe_prompt_caching(client: Any, surface: Surface, trace: Trace) -> Row:
    def action() -> Row:
        system = [{"type": "text", "text": LONG_SYSTEM, "cache_control": {"type": "ephemeral"}}]
        cost = 0.0
        reads = 0
        for _ in range(2):  # the first call writes the cache; the second should read it
            response = client.messages.create(
                model=surface.model_id, max_tokens=16, system=system,
                messages=[{"role": "user", "content": "Reply with ok."}], **request_extras(surface))
            cost += _cost(surface, response.usage)
            reads = getattr(response.usage, "cache_read_input_tokens", 0) or 0
        found = reads > 0
        return Row("prompt_caching", surface.name, "supported" if found else "not_observed",
                   f"second call read {reads} cached tokens", cost)
    return _run("prompt_caching", surface, trace, action)


def probe_structured_output(client: Any, surface: Surface, trace: Trace) -> Row:
    # The installed SDK takes the schema in output_config.format (output_format is the older, deprecated name).
    if "output_config" not in inspect.signature(client.messages.create).parameters:
        return Row("structured_output", surface.name, "not_tested",
                   "this SDK's messages.create has no output_config parameter")

    def action() -> Row:
        schema = {"type": "object", "properties": {"ok": {"type": "boolean"}},
                  "required": ["ok"], "additionalProperties": False}
        response = client.messages.create(
            model=surface.model_id, max_tokens=32,
            output_config={"format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": "Return ok true."}], **request_extras(surface))
        text = "".join(getattr(block, "text", "") for block in response.content)
        return Row("structured_output", surface.name, "supported" if '"ok"' in text else "not_observed",
                   scrub(text), _cost(surface, response.usage))
    return _run("structured_output", surface, trace, action)


def probe_extended_thinking(client: Any, surface: Surface, trace: Trace) -> Row:
    def action() -> Row:
        response = client.messages.create(
            model=surface.model_id, max_tokens=1500,
            thinking={"type": "enabled", "budget_tokens": 1024},
            messages=[{"role": "user", "content": "What is 17 times 3?"}], **request_extras(surface))
        found = any(block.type == "thinking" for block in response.content)
        return Row("extended_thinking", surface.name, "supported" if found else "not_observed",
                   "thinking block returned" if found else "no thinking block", _cost(surface, response.usage))
    return _run("extended_thinking", surface, trace, action)


def probe_batches(client: Any, surface: Surface, trace: Trace) -> Row:
    batches = getattr(client.messages, "batches", None)
    if batches is None:
        return _not_tested("batches", surface, "client has no messages.batches resource")

    def action() -> Row:
        # A read-only call: it lists batches and creates none, so nothing is billed.
        batches.list(limit=1)
        return Row("batches", surface.name, "supported", "list call succeeded (no batch created)")
    return _run("batches", surface, trace, action)


def probe_files(client: Any, surface: Surface, trace: Trace) -> Row:
    files = getattr(getattr(client, "beta", None), "files", None)
    if files is None:
        return _not_tested("files", surface, "client has no beta.files resource")

    def action() -> Row:
        # A read-only call: it lists files and uploads none.
        files.list(limit=1)
        return Row("files", surface.name, "supported", "list call succeeded (no file uploaded)")
    return _run("files", surface, trace, action)


def probe_web_search(client: Any, surface: Surface, trace: Trace) -> Row:
    def action() -> Row:
        tool = {"type": "web_search_20250305", "name": "web_search", "max_uses": 1}
        response = client.messages.create(
            model=surface.model_id, max_tokens=300, tools=[tool],
            messages=[{"role": "user", "content": "Search for the capital of France."}],
            **request_extras(surface))
        found = any(getattr(block, "type", "") in ("server_tool_use", "web_search_tool_result")
                    for block in response.content)
        return Row("web_search", surface.name, "supported" if found else "not_observed",
                   "search block returned" if found else "no search block", _cost(surface, response.usage))
    return _run("web_search", surface, trace, action)


def probe_citations(client: Any, surface: Surface, trace: Trace) -> Row:
    def action() -> Row:
        document = {"type": "document", "title": "lab note", "citations": {"enabled": True},
                    "source": {"type": "text", "media_type": "text/plain",
                               "data": "The lab code is 42. It is a synthetic value."}}
        response = client.messages.create(
            model=surface.model_id, max_tokens=200,
            messages=[{"role": "user", "content": [document, {"type": "text", "text": "What is the lab code?"}]}],
            **request_extras(surface))
        found = any(getattr(block, "citations", None) for block in response.content)
        return Row("citations", surface.name, "supported" if found else "not_observed",
                   "citation returned" if found else "no citation", _cost(surface, response.usage))
    return _run("citations", surface, trace, action)


def _not_tested(feature: str, surface: Surface, reason: str) -> Row:
    return Row(feature, surface.name, "not_tested", reason)


PROBES: list[Callable[[Any, Surface, Trace], Row]] = [
    probe_tool_use,
    probe_prompt_caching,
    probe_structured_output,
    probe_extended_thinking,
    probe_batches,
    probe_files,
    probe_web_search,
    probe_citations,
]


def run_all_probes(client: Any, surface: Surface, trace: Trace, only: str | None = None) -> list[Row]:
    """Run every probe, or only the one named by `only` (for example "structured_output")."""
    chosen = [probe for probe in PROBES if only is None or probe.__name__ == f"probe_{only}"]
    if only is not None and not chosen:
        raise ValueError(f"unknown feature {only!r}; choose from {[p.__name__[6:] for p in PROBES]}")
    return [probe(client, surface, trace) for probe in chosen]
