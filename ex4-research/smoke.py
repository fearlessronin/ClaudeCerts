"""Step 0 smoke test: one query through the Claude Agent SDK. Prints the reply.

Usage: python ex4-research/smoke.py
Needs ANTHROPIC_API_KEY in .env (see .env.example).
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock, query
from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
MODEL = "claude-haiku-5-5"  # cheapest model; the smoke test only checks the connection


async def run_smoke() -> None:
    # The 402 "maximum cost" error comes from the SDK's default output budget, so cap it.
    options = ClaudeAgentOptions(
        model=MODEL,
        max_turns=1,
        env={"CLAUDE_CODE_MAX_OUTPUT_TOKENS": "1024"},
    )
    async for message in query(prompt="Say ok", options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    print("assistant:", block.text)
        elif isinstance(message, ResultMessage):
            print("result:", message.subtype, "| cost_usd:", message.total_cost_usd)


def main() -> None:
    load_dotenv(ENV_FILE, override=True)  # override: an empty shell variable must not win
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Add it to .env first.")
    asyncio.run(run_smoke())


if __name__ == "__main__":
    main()
