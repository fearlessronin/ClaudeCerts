"""Lab 2.1: token economics on one contract-review task, with three models and three lab-only faults.

Offline by default: it prints the plan and a worst-case estimate, and makes no model call.
Live modes:
  --smoke                 one tiny call per model (step 2.1). A failed model is shown and the others go on.
  --count                 count the prompt tokens on each model (free endpoint); writes fixtures/prompt_tokens.json
  --live                  the contract review, one call at a time, for --model and --fault
  --report                write fixtures/tables.md from the saved results (no model call)

The lab budget (default $2.00) covers every live run, and it is checked before each call.
Each call's estimate uses the full prompt as uncached input, plus 400 output tokens, so it errs high.

Usage:
  python -m ccarp.labs.lab2_1_tokens.run
  python -m ccarp.labs.lab2_1_tokens.run --smoke
  python -m ccarp.labs.lab2_1_tokens.run --count
  python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 haiku_5_5 sonnet_5_6
  python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 --fault timestamp_first --contracts 5
  python -m ccarp.labs.lab2_1_tokens.run --report
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from ccarp.apps.token_meter.meter import CallStats, breakdown, measure_call
from ccarp.core.client import make_client
from ccarp.core.config import Model, load_config, load_env, load_model
from ccarp.core.cost import Budget, estimate_cost
from ccarp.labs.lab2_1_tokens.faults import FAULTS, build_prompt
from ccarp.labs.lab2_1_tokens.scoring import FIELDS, parse_answer, score

LAB_DIR = Path(__file__).resolve().parent
DATA_DIR = LAB_DIR / "data"
RUNS_DIR = LAB_DIR / "runs"  # gitignored; the ledger of spend lives here
FIXTURES_DIR = LAB_DIR / "fixtures"
MODELS = ["haiku_4_5", "haiku_5_5", "sonnet_5_6"]
LAB_BUDGET_USD = 2.00
OUTPUT_ESTIMATE_TOKENS = 400  # generous: a contract answer is about 100 to 150 tokens
MAX_TOKENS = 4096


class LabStop(RuntimeError):
    """Raised when the next call would pass the lab budget."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lab 2.1: token economics.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="run the contract review and make real calls")
    mode.add_argument("--smoke", action="store_true", help="one tiny call per model")
    mode.add_argument("--count", action="store_true", help="count prompt tokens (free endpoint)")
    mode.add_argument("--report", action="store_true", help="write fixtures/tables.md from saved results")
    parser.add_argument("--model", nargs="+", choices=MODELS, default=MODELS)
    parser.add_argument("--fault", choices=FAULTS, help="run one lab-only fault (5 contracts is enough)")
    parser.add_argument("--contracts", type=int, default=20, help="how many contracts to review (1 to 20)")
    parser.add_argument("--label", help="fixture folder name for this run; default healthy or fault-<name>. "
                                        "Use a new label for an experiment so the healthy results are kept")
    parser.add_argument("--budget-usd", type=float, default=LAB_BUDGET_USD, help="whole-lab budget")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.report:
        from ccarp.labs.lab2_1_tokens.report import write_tables
        print(f"wrote {write_tables(FIXTURES_DIR)}")
        return 0
    load_env()
    config = load_config()
    models = [load_model(config, name) for name in args.model]
    if args.smoke:
        return _smoke(models)
    if args.count:
        return _count(models)
    if args.live:
        return _live(args, models)
    return _plan(args, models)


def _plan(args: argparse.Namespace, models: list[Model]) -> int:
    fault = args.fault
    print(f"contracts={args.contracts} fault={fault or 'none'} budget=${args.budget_usd:.2f} "
          f"already spent=${ledger_total():.4f}")
    for model in models:
        print(f"  {model.name:12} {model.model_id:34} effort={model.effort or 'not sent'} "
              f"min cache={model.min_cache_tokens} tokens")
    print("offline: no model call made. Add --live to run. Add --smoke first, then --count.")
    print("commands:")
    print("  python -m ccarp.labs.lab2_1_tokens.run --smoke")
    print("  python -m ccarp.labs.lab2_1_tokens.run --count")
    print("  python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 haiku_5_5 sonnet_5_6")
    print("  python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 --fault no_breakpoint --contracts 5")
    return 0


def _smoke(models: list[Model]) -> int:
    """One tiny live call per model. A failure is shown and the next model still runs."""
    budget = Budget(LAB_BUDGET_USD)
    for model in models:
        try:
            client = make_client(model.as_surface())
            kwargs: dict[str, Any] = {
                "model": model.model_id, "max_tokens": 64,
                "messages": [{"role": "user", "content": "Return ok true."}],
                "output_config": {"format": {"type": "json_schema", "schema": {
                    "type": "object", "properties": {"ok": {"type": "boolean"}},
                    "required": ["ok"], "additionalProperties": False}}},
            }
            if model.effort is not None:
                kwargs["output_config"]["effort"] = model.effort
            started = time.perf_counter()
            response = client.messages.create(**kwargs)
            latency = round(time.perf_counter() - started, 3)
            text = "".join(getattr(b, "text", "") for b in response.content if getattr(b, "type", None) == "text")
            cost = _cost_of(model, response.usage)
            budget.add(cost)
            _append_ledger("smoke", model.name, cost)
            print(f"{model.name}: ok stop={response.stop_reason} latency={latency}s text={text!r} cost=${cost:.6f}")
        except Exception as error:  # noqa: BLE001 - the error is the result here; show it and go on
            print(f"{model.name}: FAILED {type(error).__name__}: {str(error)[:300]}")
    return 0


def _count(models: list[Model]) -> int:
    """Count the prompt tokens per model and per prompt shape. Writes fixtures/prompt_tokens.json."""
    counts: dict[str, dict[str, int]] = {}
    item = (DATA_DIR / "contracts" / "contract_01.txt").read_text(encoding="utf-8")
    for model in models:
        client = make_client(model.as_surface())
        counts[model.name] = {}
        for label, fault in (("full", None), ("short", "below_minimum")):
            prompt, breakpoint_after = build_prompt(fault)
            parts = breakdown(client, model, prompt, item)
            total = _count_request(client, model, prompt, item, breakpoint_after)
            counts[model.name][label] = total
            print(f"{model.name} {label}: total input {total} tokens, parts {parts}")
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    (FIXTURES_DIR / "prompt_tokens.json").write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    return 0


def _count_request(client: Any, model: Model, prompt: Any, item: str, breakpoint_after: str | None) -> int:
    from ccarp.apps.token_meter.meter import build_system, output_config, user_message

    response = client.messages.count_tokens(
        model=model.model_id,
        system=build_system(prompt, breakpoint_after),
        messages=user_message(item),
        output_config=output_config(model, prompt.schema),
    )
    return int(response.input_tokens)


def _live(args: argparse.Namespace, models: list[Model]) -> int:
    if not 1 <= args.contracts <= 20:
        print("--contracts must be between 1 and 20")
        return 2
    label = args.label or (f"fault-{args.fault}" if args.fault else "healthy")
    out_path = FIXTURES_DIR / label / "results.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("", encoding="utf-8")  # a fresh file for this run
    contracts = _load_contracts(args.contracts)
    print(f"live: label={label} models={[m.name for m in models]} contracts={len(contracts)} "
          f"already spent=${ledger_total():.4f} budget=${args.budget_usd:.2f}")
    try:
        for model in models:
            _run_model(model, args.fault, contracts, out_path, args.budget_usd)
    except LabStop as stop:
        print(f"stopped: {stop}")
        return 1
    print(f"done. Results in {out_path.relative_to(LAB_DIR)}. Lab spend so far ${ledger_total():.4f}.")
    return 0


def _run_model(model: Model, fault: str | None, contracts: list[tuple[dict[str, Any], str]],
               out_path: Path, budget_usd: float) -> None:
    client = make_client(model.as_surface())
    prompt, breakpoint_after = build_prompt(fault, datetime.now())
    sample_item = contracts[0][1]
    input_estimate = _count_request(client, model, prompt, sample_item, breakpoint_after)
    per_call_estimate = (input_estimate * model.price.input
                         + OUTPUT_ESTIMATE_TOKENS * model.price.output) / 1_000_000
    for entry, text in contracts:
        if ledger_total() + per_call_estimate > budget_usd:
            raise LabStop(f"the next call is estimated at ${per_call_estimate:.4f}; spent ${ledger_total():.4f} "
                          f"of the ${budget_usd:.2f} lab budget. Nothing more was called.")
        # Rebuild the prompt for every call, so a timestamp fault changes on every call, not once per run.
        prompt, breakpoint_after = build_prompt(fault, datetime.now())
        row = _review(client, model, prompt, breakpoint_after, entry, text)
        _append_ledger(fault or "healthy", model.name, row["cost_usd"])
        with out_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        print(f"{model.name} {entry['id']}: stop={row['stop_reason']} cache_write={row['cache_write_tokens']} "
              f"cache_read={row['cache_read_tokens']} correct={row['correct']}/{len(FIELDS)} cost=${row['cost_usd']:.6f}")


def _review(client: Any, model: Model, prompt: Any, breakpoint_after: str | None,
            entry: dict[str, Any], text: str) -> dict[str, Any]:
    try:
        stats: CallStats = measure_call(client, model, prompt, text, breakpoint_after, MAX_TOKENS)
    except Exception as error:  # noqa: BLE001 - record the provider's error as the result
        return {"model": model.name, "contract": entry["id"], "error": f"{type(error).__name__}: {str(error)[:300]}",
                "stop_reason": "error", "correct": 0, "fields": {}, "cost_usd": 0.0, "cache_write_tokens": 0,
                "cache_read_tokens": 0, "input_tokens": 0, "output_tokens": 0, "latency_s": 0.0}
    answer = parse_answer(stats.text) if stats.stop_reason == "end_turn" else None
    fields = score(answer, entry)
    return {**asdict(stats), "contract": entry["id"], "error": None, "correct": sum(fields.values()),
            "fields": fields, "time": datetime.now().isoformat(timespec="seconds")}


def _load_contracts(count: int) -> list[tuple[dict[str, Any], str]]:
    key = json.loads((DATA_DIR / "answer_key.json").read_text(encoding="utf-8"))
    return [(entry, (DATA_DIR / entry["file"]).read_text(encoding="utf-8")) for entry in key[:count]]


def _cost_of(model: Model, usage: Any) -> float:
    from ccarp.core.cost import usage_tokens

    tokens = usage_tokens(usage)
    return estimate_cost(model.price, tokens["input_tokens"], tokens["output_tokens"],
                         tokens["cache_write_tokens"], tokens["cache_read_tokens"])


def ledger_total() -> float:
    ledger = RUNS_DIR / "ledger.jsonl"
    if not ledger.exists():
        return 0.0
    return sum(json.loads(line)["cost_usd"] for line in ledger.read_text(encoding="utf-8").splitlines() if line)


def _append_ledger(run: str, model: str, cost: float | None) -> None:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    with (RUNS_DIR / "ledger.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"run": run, "model": model, "cost_usd": cost or 0.0}) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
