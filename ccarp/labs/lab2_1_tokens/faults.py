"""Lab-only faults. Each one changes the prompt, and none of them returns an error.

  timestamp_first  a changing timestamp at the top of the instructions, so the prefix never matches
  no_breakpoint    no cache breakpoint at all, so nothing is cached
  below_minimum    the short playbook (about 1,850 tokens): Haiku 4.5 caches nothing below 4,096
                   tokens, and Haiku 5.5 caches from 512 tokens

Core never reads these. The lab passes the fault into build_prompt.
"""

from __future__ import annotations

from datetime import datetime

from ccarp.apps.token_meter.meter import Prompt
from ccarp.labs.lab2_1_tokens.prompts import INSTRUCTIONS, SCHEMA, load_playbook

FAULTS = ("timestamp_first", "no_breakpoint", "below_minimum")


def build_prompt(fault: str | None, now: datetime | None = None) -> tuple[Prompt, str | None]:
    """The prompt for one run and the breakpoint to use ("reference", or None for no breakpoint)."""
    if fault is not None and fault not in FAULTS:
        raise ValueError(f"unknown fault {fault!r}; choose from {', '.join(FAULTS)}")
    if fault == "timestamp_first":
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        return Prompt(f"Current time: {stamp}\n{INSTRUCTIONS}", load_playbook(), SCHEMA), "reference"
    if fault == "no_breakpoint":
        return Prompt(INSTRUCTIONS, load_playbook(), SCHEMA), None
    if fault == "below_minimum":
        return Prompt(INSTRUCTIONS, load_playbook(short=True), SCHEMA), "reference"
    return Prompt(INSTRUCTIONS, load_playbook(), SCHEMA), "reference"
