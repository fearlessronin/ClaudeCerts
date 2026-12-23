"""Run the Exercise 4 research coordinator against the fixture corpus.

Defaults are cheap: Haiku, two sectors (music, film), a $0.50 budget cap, and a turn limit.

Usage:
  python ex4-research/run.py                       # parallel, music + film
  python ex4-research/run.py --mode sequential    # one subagent per turn
  python ex4-research/run.py --full               # all four sectors (costs more)
  python ex4-research/run.py --model claude-sonnet-5-5 --max-budget-usd 2

Model can also be set with RESEARCH_MODEL in .env.
"""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv

from agents import ALL_SECTORS, DEFAULT_SECTORS
from research import run_research
from sources import load_corpus

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_BUDGET_USD = 0.50
DEFAULT_MAX_TURNS = 20


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["parallel", "sequential"], default="parallel")
    parser.add_argument("--full", action="store_true", help="research all four sectors")
    parser.add_argument("--model", default=os.getenv("RESEARCH_MODEL", DEFAULT_MODEL))
    parser.add_argument("--max-budget-usd", type=float, default=DEFAULT_BUDGET_USD,
                        help="hard cap on the whole run's spend (SDK max_budget_usd)")
    parser.add_argument("--max-turns", type=int, default=DEFAULT_MAX_TURNS,
                        help="cap on coordinator turns (SDK max_turns)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv(ENV_FILE, override=True)  # override: an empty shell variable must not win
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Add it to .env first.")

    sectors = ALL_SECTORS if args.full else DEFAULT_SECTORS
    stats, run_dir = asyncio.run(run_research(
        args.mode, load_corpus(), sectors, args.model, args.max_budget_usd, args.max_turns,
    ))

    print(f"\nRun: {run_dir}")
    print(f"mode={stats.mode} model={stats.model} sectors={stats.sectors} subtype={stats.subtype}")
    print(f"cost=${stats.cost_usd:.4f} (budget ${args.max_budget_usd:.2f}) wall={stats.wall_seconds}s "
          f"agent_calls={stats.agent_calls} max_calls_in_one_message={stats.max_calls_in_one_message} "
          f"validation_errors={stats.validation_errors}")
    if stats.report_problems:
        print("Report check problems:")
        for problem in stats.report_problems:
            print(f"  - {problem}")
    else:
        print("Report check: passed")
    print("\n" + (run_dir / "report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
