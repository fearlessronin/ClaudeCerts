"""Run the Exercise 1 support agent against the real API.

Usage: python ex1-support-agent/run.py [scenario]
Scenarios: owner, human, ambiguous, multi (default).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from agent import run_agent
from tools import SAMPLE_ORDERS, OrderService

MODEL = "claude-sonnet-5-5"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"

SCENARIOS = {
    # Ana tries to refund Ben's order: must be blocked by the ownership check.
    "owner": "Hi, I'm ana@example.com. Please refund order B200 for $50.",
    # Must escalate immediately, with no investigation first.
    "human": "I want to talk to a person. Now.",
    # Two customers share this name: the agent must ask for an email, not guess.
    "ambiguous": "Hi, I'm Sam Ortiz, where's my order?",
    # Several issues in one message: decompose, handle each, answer together.
    "multi": (
        "Hi, I'm ana@example.com. Order A100 arrived damaged, so I'd like a refund for the full amount. "
        "Also, what's the status of my other orders? And order B200 was charged twice, please refund $250."
    ),
}


def main() -> None:
    # override=True: an empty ANTHROPIC_API_KEY already set in the shell would otherwise win.
    load_dotenv(ENV_FILE, override=True)
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")

    scenario = sys.argv[1] if len(sys.argv) > 1 else "multi"
    if scenario not in SCENARIOS:
        raise SystemExit(f"Unknown scenario {scenario!r}. Choose one of: {', '.join(SCENARIOS)}")

    client = anthropic.Anthropic()
    # One simulated transient timeout, so the retry path runs on the first lookup.
    service = OrderService(SAMPLE_ORDERS, timeouts=1)
    print(run_agent(client, MODEL, SCENARIOS[scenario], service))


if __name__ == "__main__":
    main()
