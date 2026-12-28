"""PostToolUse hook: lint a Python file right after Claude edits it.

Claude Code sends the tool call as JSON on stdin. If ruff finds problems, this
exits with code 2, which sends the output back to Claude so it can fix them.
Other exit codes do not block anything.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


def edited_path(payload: dict) -> str | None:
    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("path")
    return path if isinstance(path, str) else None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    path = edited_path(payload)
    if not path or not path.endswith(".py"):
        return 0
    ruff = shutil.which("ruff")
    if ruff is None:
        return 0
    result = subprocess.run([ruff, "check", "--quiet", path], capture_output=True, text=True)
    if result.returncode != 0:
        sys.stderr.write(result.stdout or result.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
