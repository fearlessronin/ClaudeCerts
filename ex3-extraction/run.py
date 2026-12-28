"""Run extraction over docs/: one batch for the first pass, one synchronous retry per failed document,
human review routing, accuracy against labels.json, and a per-run cost log.

Usage:
  python run.py                          # Haiku, $0.50 cap
  python run.py --model claude-sonnet-5-5 --max-budget-usd 2
  python run.py --estimate-only          # projected cost of the first pass, no API calls
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from cost import BudgetExceeded, load_pricing, estimate_usd
from pipeline import DocRecord, plan_requests, run_pipeline
from review import accuracy, format_accuracy, load_labels

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE.parents[0] / ".env"
DOCS_DIR = HERE / "docs"
LABELS_FILE = HERE / "labels.json"
RUNS_DIR = HERE / "runs"
DEFAULT_MODEL = os.environ.get("EXTRACT_MODEL", "claude-haiku-5-5")
DEFAULT_CAP_USD = 0.50


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-budget-usd", type=float, default=DEFAULT_CAP_USD)
    parser.add_argument("--estimate-only", action="store_true", help="print the first-pass estimate and stop")
    return parser.parse_args(argv)


def load_docs(folder: Path = DOCS_DIR) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.txt"))}


def record_to_dict(record: DocRecord) -> dict:
    return {
        "name": record.name,
        "first_pass_issues": record.first_pass_issues,
        "retry": record.retry,
        "retry_detail": record.retry_detail,
        "review_reasons": record.review_reasons,
        "extraction": record.extraction.model_dump() if record.extraction else None,
        "parts": record.parts,
    }


def print_summary(records: dict[str, DocRecord]) -> None:
    for name, record in records.items():
        status = "ok" if record.extraction else "FAILED"
        print(f"{name:<30} first pass: {'ok' if not record.first_pass_issues else 'issues'}  "
              f"retry: {record.retry:<18} {status}")
        for reason in record.review_reasons:
            print(f"    review: {reason}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_dotenv(ENV_FILE, override=True)
    docs = load_docs()
    pricing = load_pricing()
    requests, _ = plan_requests(docs, args.model)
    estimate = sum(estimate_usd(params, pricing, batch=True) for _, params in requests)
    print(f"{len(docs)} documents, {len(requests)} first-pass requests, estimated first pass ${estimate:.4f} "
          f"(cap ${args.max_budget_usd:.2f}, model {args.model})")
    if args.estimate_only:
        return 0

    import anthropic

    client = anthropic.Anthropic()
    try:
        records, cost = run_pipeline(client, docs, args.model, args.max_budget_usd, pricing)
    except BudgetExceeded as err:
        print(f"stopped: {err}", file=sys.stderr)
        return 1

    out = RUNS_DIR / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(
        json.dumps([record_to_dict(r) for r in records.values()], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out / "cost.json").write_text(
        json.dumps(cost.as_dict(args.max_budget_usd, args.model), indent=2), encoding="utf-8"
    )
    print_summary(records)
    by_type, by_field = accuracy({n: r.extraction for n, r in records.items()}, load_labels(LABELS_FILE))
    print(format_accuracy(by_type, by_field))
    print(f"cost: ${cost.total_usd:.4f} of ${args.max_budget_usd:.2f} cap (log in {out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
