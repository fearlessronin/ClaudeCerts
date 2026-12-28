"""The run: plan requests, submit one batch, check each part, retry failing parts synchronously, record everything.

The retry unit is a part: one chunk of a long document, or the whole document when it is not split.
- A part with no output (API error) or a malformed output is retried alone, with feedback where there is output.
- A merged document that fails validation is retried once as a whole, with feedback.
- A document never gets a whole-document retry after a part retry, so it uses at most one retry per failing part.

Retries are synchronous because a second batch round cannot fit a 30-hour SLA (a batch can take 24 hours).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from batch import BatchOutcome, collect_results, submit_batch, wait_for_batch
from cost import BudgetExceeded, CostLog, Pricing, check_budget, estimate_usd
from extract import build_request, call_sync
from retry import build_feedback, classify
from review import route
from schema import Extraction
from validate import Issue, merge_chunks, part_shape_problems, split_document, validate_extraction

CUSTOM_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")  # the Message Batches API's rule


@dataclass
class DocRecord:
    name: str
    first_pass_issues: list[str] = field(default_factory=list)
    retry: str = "not_needed"  # not_needed | fixed | format | information_absent | other | budget_skipped | api_error
    retry_detail: str = ""
    part_retries: list[str] = field(default_factory=list)  # e.g. "part 3: fixed"
    raw: dict[str, Any] | None = None
    parts: list[dict[str, Any] | None] = field(default_factory=list)  # each part's output, for review
    extraction: Extraction | None = None
    review_reasons: list[str] = field(default_factory=list)


def custom_id_for(name: str, part: int | None = None) -> str:
    """A batch custom_id derived from the filename: '.' and other characters become '_'.
    Chunks get a '-partN' suffix. The result is checked against the API's pattern."""
    base = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    cid = base if part is None else f"{base}-part{part}"
    if not CUSTOM_ID_PATTERN.match(cid):
        raise ValueError(f"custom_id {cid!r} does not match the Message Batches pattern")
    return cid


def plan_requests(docs: dict[str, str], model: str) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, list[str]]]:
    """One request per document, or one per part for long documents. Returns the requests and the custom_ids per doc."""
    requests: list[tuple[str, dict[str, Any]]] = []
    cids_by_doc: dict[str, list[str]] = {}
    for name, text in docs.items():
        parts = split_document(text)
        cids = []
        for index, part in enumerate(parts, 1):
            cid = custom_id_for(name) if len(parts) == 1 else custom_id_for(name, index)
            part_info = None if len(parts) == 1 else (index, len(parts))
            requests.append((cid, build_request(model, part, part=part_info)))
            cids.append(cid)
        cids_by_doc[name] = cids
    return requests, cids_by_doc


def run_pipeline(
    client: Any,
    docs: dict[str, str],
    model: str,
    cap_usd: float,
    pricing: Pricing,
    poll_seconds: float = 60.0,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[dict[str, DocRecord], CostLog]:
    requests, cids_by_doc = plan_requests(docs, model)
    log = CostLog()
    estimate = sum(estimate_usd(params, pricing, batch=True) for _, params in requests)
    check_budget(0.0, estimate, cap_usd, f"first pass of {len(requests)} batch requests")

    batch_id = submit_batch(client, requests)
    wait_for_batch(client, batch_id, poll_seconds, sleep)
    outcomes = collect_results(client, batch_id)

    records: dict[str, DocRecord] = {}
    for name, text in docs.items():
        record = DocRecord(name=name)
        _process(client, model, text, record, cids_by_doc[name], outcomes, log, pricing, cap_usd)
        record.review_reasons = route(record.extraction)
        records[name] = record
    return records, log


def _process(
    client: Any,
    model: str,
    text: str,
    record: DocRecord,
    cids: list[str],
    outcomes: dict[str, BatchOutcome],
    log: CostLog,
    pricing: Pricing,
    cap_usd: float,
) -> None:
    """Batch outputs -> part checks -> part retries -> merge -> validate -> at most one whole-document retry."""
    part_texts = split_document(text)
    raws = _collect_batch_parts(record, cids, outcomes, log, pricing)

    retried = False
    for index, raw in enumerate(raws):
        problems = _part_problems(raw, index, record)
        if not problems:
            continue
        retried = True
        issues = [Issue("format", p) for p in problems]
        part_info = (index + 1, len(part_texts)) if len(part_texts) > 1 else None
        new_raw, outcome, detail = _retry_unit(client, model, record.name, part_texts[index], raw, issues,
                                               part_info, log, pricing, cap_usd)
        if new_raw is None:
            record.part_retries.append(f"part {index + 1}: {outcome}")
            record.retry, record.retry_detail = outcome, detail
            return
        still_bad = part_shape_problems(new_raw)
        record.part_retries.append(f"part {index + 1}: {'format' if still_bad else 'fixed'}")
        if still_bad:
            record.retry, record.retry_detail = "format", "; ".join(still_bad)
            return
        raws[index] = new_raw
    record.parts = raws if len(raws) > 1 else []

    merged = merge_chunks(raws) if len(raws) > 1 else raws[0]
    record.raw = merged
    extraction, issues = validate_extraction(merged, text)
    if not issues:
        record.extraction = extraction
        record.retry = "fixed" if retried else "not_needed"
        return
    if retried:  # a part was already retried; no second retry for the document
        record.retry = classify(issues)
        record.retry_detail = _describe(issues)
        return
    _whole_document_retry(client, model, text, record, issues, log, pricing, cap_usd)


def _collect_batch_parts(
    record: DocRecord,
    cids: list[str],
    outcomes: dict[str, BatchOutcome],
    log: CostLog,
    pricing: Pricing,
) -> list[dict[str, Any] | None]:
    raws: list[dict[str, Any] | None] = []
    for cid in cids:
        outcome = outcomes.get(cid)
        if outcome is None or outcome.raw is None:
            detail = outcome.error if outcome else "no result returned"
            record.first_pass_issues.append(f"api: {detail}")
            raws.append(None)
            continue
        log.add(cid, "batch", outcome.usage, pricing.usd(outcome.usage, batch=True))
        raws.append(outcome.raw)
    return raws


def _part_problems(raw: dict[str, Any] | None, index: int, record: DocRecord) -> list[str]:
    if raw is None:
        return [f"part {index + 1}: no output"]
    problems = part_shape_problems(raw)
    record.first_pass_issues += [f"format: part {index + 1}: {p}" for p in problems]
    return [f"part {index + 1}: {p}" for p in problems]


def _whole_document_retry(
    client: Any,
    model: str,
    text: str,
    record: DocRecord,
    issues: list[Issue],
    log: CostLog,
    pricing: Pricing,
    cap_usd: float,
) -> None:
    record.first_pass_issues += [f"{i.kind}: {i.message}" for i in issues]
    new_raw, outcome, detail = _retry_unit(client, model, record.name, text, record.raw, issues, None,
                                           log, pricing, cap_usd)
    if new_raw is None:
        record.retry, record.retry_detail = outcome, detail
        return
    record.raw = new_raw
    extraction, retry_issues = validate_extraction(new_raw, text)
    if not retry_issues:
        record.extraction = extraction
        record.retry = "fixed"
        return
    record.retry = classify(retry_issues)
    record.retry_detail = _describe(retry_issues)


def _retry_unit(
    client: Any,
    model: str,
    name: str,
    unit_text: str,
    failed_raw: dict[str, Any] | None,
    issues: list[Issue],
    part: tuple[int, int] | None,
    log: CostLog,
    pricing: Pricing,
    cap_usd: float,
) -> tuple[dict[str, Any] | None, str, str]:
    """One synchronous retry for a part or a whole document. Returns (new output or None, outcome, detail).
    Feedback is sent when there is a failed output to correct. A part with no output is sent again plainly."""
    feedback = build_feedback(unit_text, failed_raw, issues) if failed_raw is not None else None
    params = build_request(model, unit_text, feedback=feedback, part=part)
    try:
        check_budget(log.total_usd, estimate_usd(params, pricing, batch=False), cap_usd, f"retry for {name}")
    except BudgetExceeded as err:
        return None, "budget_skipped", str(err)
    try:
        raw, usage = call_sync(client, params)
    except Exception as err:  # the retry failed at the API level; record it and move on
        return None, "api_error", str(err)
    log.add(name, "retry", usage, pricing.usd(usage, batch=False))
    return raw, "", ""


def _describe(issues: list[Issue]) -> str:
    return "; ".join(f"{i.kind}: {i.message}" for i in issues)
