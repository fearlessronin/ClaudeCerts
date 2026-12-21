"""Run the Exercise 1 support agent against the real API with a multi-concern message."""

from __future__ import annotations

import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from agent import run_agent
from tools import SAMPLE_ORDERS, OrderService, build_handlers

MODEL = "claude-sonnet-5-5"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"

CUSTOMER_MESSAGE = (
    "Hi, I'm ana@example.com. Order A100 arrived damaged, so I'd like a refund for the full amount. "
    "Also, what's the status of my other orders? And order B200 was charged twice, please refund $250."
)


def main() -> None:
    # override=True: an empty ANTHROPIC_API_KEY already set in the shell would otherwise win.
    load_dotenv(ENV_FILE, override=True)
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")

    client = anthropic.Anthropic()
    # One simulated transient timeout, so the retry path runs on the first lookup.
    handlers = build_handlers(OrderService(SAMPLE_ORDERS, timeouts=1))
    print(run_agent(client, MODEL, CUSTOMER_MESSAGE, handlers))


if __name__ == "__main__":
    main()
