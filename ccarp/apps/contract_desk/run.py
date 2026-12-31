"""CLI for the contract desk.

Offline by default: it prints the plan and the residency verdict, and makes no model call.
Add --live to call the model.

Usage:
  python -m ccarp.apps.contract_desk.run --surface bedrock_us --runtime messages_loop --file ccarp/apps/contract_desk/samples/contract_1.txt
  python -m ccarp.apps.contract_desk.run --live --surface anthropic_api --runtime agent_sdk --file ...
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ccarp.apps.contract_desk.desk import run_desk
from ccarp.core.config import load_config, load_env, load_policy, load_surface
from ccarp.core.cost import Budget
from ccarp.core.residency import check_residency
from ccarp.core.trace import Trace

RUNS_DIR = Path(__file__).resolve().parent / "runs"  # gitignored


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read a contract and extract four fields.")
    parser.add_argument("--surface", default="bedrock_us")
    parser.add_argument("--runtime", default="messages_loop", choices=["messages_loop", "agent_sdk"])
    parser.add_argument("--policy", default="none")
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="call the model; without it, nothing is sent")
    parser.add_argument("--budget-usd", type=float, default=0.50)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    load_env()
    config = load_config()
    surface = load_surface(config, args.surface)
    policy = load_policy(config, args.policy)
    verdict = check_residency(surface, policy)
    print(f"surface={surface.name} runtime={args.runtime} residency={verdict.label}: {verdict.reason}")

    if not args.live:
        print("offline: no model call made. Add --live to run.")
        return 0

    budget = Budget(args.budget_usd)
    trace = Trace(RUNS_DIR / "contract_desk.jsonl")
    result = run_desk(surface, policy, args.runtime, args.file, trace)
    if result["cost_usd"] is not None:
        budget.add(result["cost_usd"])
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
