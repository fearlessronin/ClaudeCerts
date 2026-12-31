"""JSONL trace writer. One line per event, so every run can be read later."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


class Trace:
    """Appends one JSON line per event. `context` (for example the fault name) is added to every line."""

    def __init__(self, path: Path, context: dict[str, Any] | None = None) -> None:
        self.path = path
        self.context = dict(context or {})
        path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: dict[str, Any]) -> None:
        line = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), **self.context, **event}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(line, default=str) + "\n")
