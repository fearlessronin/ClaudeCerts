"""Lab 1.1: run the contract desk on each surface and runtime, and probe what each surface supports.

Offline by default: it prints the residency verdict for each surface, and makes no model call.
Add --live to run the desk. Add --probe with --live to run the feature probe.

Usage:
  python -m ccarp.labs.lab1_1_surface.run
  python -m ccarp.labs.lab1_1_surface.run --fault global_profile
  python -m ccarp.labs.lab1_1_surface.run --live --probe
  python -m ccarp.labs.lab1_1_surface.run --live --fault feature_on_bedrock
"""

from __future__ import annotations

import argparse
import csv
import time
from collections.abc import Callable
from pathlib import Path

from ccarp.apps.contract_desk.desk import run_desk
from ccarp.core.client import make_client
from ccarp.core.config import (
    Policy,
    Surface,
    load_config,
    load_env,
    load_policy,
    load_surface,
)
from ccarp.core.cost import Budget, BudgetExceeded
from ccarp.core.residency import check_residency
from ccarp.core.trace import Trace
from ccarp.labs.lab1_1_surface.faults import FAULTS, apply_fault
from ccarp.labs.lab1_1_surface.probe import Row, probe_web_search, run_all_probes, scrub

LAB_DIR = Path(__file__).resolve().parent
RUNS_DIR = LAB_DIR / "runs"  # gitignored
FIXTURES_DIR = LAB_DIR / "fixtures"
SAMPLES_DIR = Path(__file__).resolve().parents[2] / "apps" / "contract_desk" / "samples"
SURFACES = ["bedrock_us", "anthropic_api", "anthropic_us"]
RUNTIMES = ["messages_loop", "agent_sdk"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lab 1.1: surface and runtime.")
    parser.add_argument("--live", action="store_true", help="make real model calls")
    parser.add_argument("--probe", action="store_true", help="run the feature probe (needs --live)")
    parser.add_argument("--feature", help="probe one feature only, for example structured_output (needs --probe); "
                                          "skips the desk and updates only that feature's rows in the matrix")
    parser.add_argument("--surfaces", nargs="+", choices=SURFACES, default=SURFACES,
                        help="limit the run to these surfaces")
    parser.add_argument("--fault", choices=FAULTS, help="lab-only fault to inject")
    parser.add_argument("--policy", default="us-only", help="residency policy from config.yaml")
    parser.add_argument("--budget-usd", type=float, default=0.50, help="stop when estimated spend passes this")
    return parser


def plan(surfaces: list[Surface], policy: Policy) -> None:
    for surface in surfaces:
        verdict = check_residency(surface, policy)
        print(f"{surface.name:15} {surface.model_id:55} residency={verdict.label}: {verdict.reason}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.probe and not args.live:
        print("--probe needs --live")
        return 2
    if args.feature and not args.probe:
        print("--feature needs --probe")
        return 2
    load_env()
    config = load_config()
    policy = load_policy(config, args.policy)
    surfaces = [apply_fault(args.fault, load_surface(config, name)) for name in args.surfaces]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    trace = Trace(RUNS_DIR / f"lab1_1-{stamp}.jsonl", context={"fault": args.fault, "live": args.live})

    print(f"fault={args.fault or 'none'} policy={policy.name} live={args.live}")
    plan(surfaces, policy)
    if not args.live:
        print("offline: no model call made. Add --live to run.")
        return 0
    return _live(args, surfaces, policy, trace)


def _live(args: argparse.Namespace, surfaces: list[Surface], policy: Policy, trace: Trace) -> int:
    budget = Budget(args.budget_usd)
    try:
        if args.feature is None:  # a single-feature probe skips the desk
            for surface in surfaces:
                if surface.price is None:
                    print(f"skip {surface.name}: price is unknown in config.yaml; set it before a live run")
                    continue
                for runtime in RUNTIMES:
                    for sample in sorted(SAMPLES_DIR.glob("contract_*.txt")):
                        _desk_run(surface, policy, runtime, sample, trace, budget)
        if args.probe:
            _probe(surfaces, trace, budget, only=args.feature)
        if args.fault == "feature_on_bedrock":
            _guarded("feature_on_bedrock", trace, lambda: _feature_fault(surfaces[0], trace, budget))
    except BudgetExceeded as error:
        print(f"stopped: {error}")
        return 1
    print(f"estimated spend this run: ${budget.spent_usd:.4f}")
    return 0


def _desk_run(surface: Surface, policy: Policy, runtime: str, sample: Path,
              trace: Trace, budget: Budget) -> None:
    label = f"{surface.name} {runtime} {sample.name}"
    # Each run's events carry its surface, runtime and sample, so the trace can be read per run.
    run_trace = Trace(trace.path, context={**trace.context, "surface": surface.name,
                                           "runtime": runtime, "sample": sample.name})
    try:
        result = run_desk(surface, policy, runtime, sample, run_trace)
    except BudgetExceeded:
        raise
    except Exception as error:  # noqa: BLE001 - a failed surface is evidence; record it and go on
        _record_error(trace, label, error)
        return
    if result["cost_usd"] is not None:
        budget.add(result["cost_usd"])
    print(f"{label}: residency={result['residency']} stop={result['stop_reason']} cost=${result['cost_usd']}")


def _guarded(label: str, trace: Trace, action: Callable[[], None]) -> None:
    try:
        action()
    except BudgetExceeded:
        raise
    except Exception as error:  # noqa: BLE001 - record and go on
        _record_error(trace, label, error)


def _record_error(trace: Trace, label: str, error: Exception) -> None:
    text = scrub(f"{type(error).__name__}: {error}")
    trace.write({"event": "error", "where": label, "error": text})
    print(f"error in {label}: {text}")


def _probe(surfaces: list[Surface], trace: Trace, budget: Budget, only: str | None = None) -> None:
    rows: list[Row] = []
    for surface in surfaces:
        if surface.price is None:
            continue
        _guarded(f"probe {surface.name}", trace,
                 lambda s=surface: rows.extend(_probe_one(s, trace, budget, only)))
    path = FIXTURES_DIR / "feature_matrix.csv"
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    if only is None or not path.exists():
        _write_matrix(path, rows)
        print(f"wrote {len(rows)} probe rows to fixtures/feature_matrix.csv")
        return
    merged = _merge_rows(path, rows)
    _write_matrix(path, merged)
    print(f"updated {len(rows)} {only} rows in fixtures/feature_matrix.csv; {len(merged)} rows total")


def _write_matrix(path: Path, rows: list[Row]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["feature", "surface", "status", "detail"])
        for row in rows:
            writer.writerow([row.feature, row.surface, row.status, row.detail])


def _merge_rows(path: Path, fresh_rows: list[Row]) -> list[Row]:
    """Replace the existing rows that match each fresh row's feature and surface; keep the rest in place."""
    fresh = {(row.feature, row.surface): row for row in fresh_rows}
    merged: list[Row] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for old in csv.DictReader(handle):
            key = (old["feature"], old["surface"])
            if key in fresh:
                merged.append(fresh.pop(key))
            else:
                merged.append(Row(old["feature"], old["surface"], old["status"], old["detail"]))
    return merged + list(fresh.values())


def _probe_one(surface: Surface, trace: Trace, budget: Budget, only: str | None = None) -> list[Row]:
    rows = run_all_probes(make_client(surface), surface, trace, only)
    for row in rows:
        budget.add(row.cost_usd)
    return rows


def _feature_fault(surface: Surface, trace: Trace, budget: Budget) -> None:
    row = probe_web_search(make_client(surface), surface, trace)
    budget.add(row.cost_usd)
    print(f"feature_on_bedrock: web_search on {surface.name} -> {row.status}: {row.detail}")


if __name__ == "__main__":
    raise SystemExit(main())
