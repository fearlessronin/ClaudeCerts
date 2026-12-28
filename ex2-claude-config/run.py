"""Config checker for Exercise 2. Checks the shared Claude Code files and reports problems. It runs no model calls.

Usage:
  python ex2-claude-config/run.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "repo-summary" / "SKILL.md"
COMMAND = ROOT / ".claude" / "commands" / "run-tests.md"
HOOK = ROOT / ".claude" / "hooks" / "ruff_check.py"
SETTINGS = ROOT / ".claude" / "settings.json"
MCP = ROOT / ".mcp.json"
RAW_TOKEN = re.compile(r"ghp_|gho_|github_pat_")


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    fields: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"')
    return fields


def check_mcp(problems: list[str]) -> None:
    if not MCP.exists():
        problems.append(".mcp.json is missing")
        return
    raw = MCP.read_text(encoding="utf-8")
    if RAW_TOKEN.search(raw):
        problems.append(".mcp.json contains a raw GitHub token. Use ${GITHUB_TOKEN} instead.")
    servers = json.loads(raw).get("mcpServers", {})
    github = servers.get("github")
    if github is None:
        problems.append(".mcp.json has no github server")
        return
    auth = github.get("headers", {}).get("Authorization", "")
    if "${GITHUB_TOKEN}" not in auth:
        problems.append("github server Authorization header does not use ${GITHUB_TOKEN}")


def check_settings(problems: list[str]) -> None:
    data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    deny = data.get("permissions", {}).get("deny", [])
    for rule in ("Read(./.env)", "Read(./.env.*)"):
        if rule not in deny:
            problems.append(f"settings.json is missing deny rule {rule}")
    hooks = data.get("hooks", {}).get("PostToolUse", [])
    commands = [h.get("command", "") for group in hooks for h in group.get("hooks", [])]
    if not any("ruff_check.py" in c for c in commands):
        problems.append("settings.json has no PostToolUse hook for ruff_check.py")


def check_skill(problems: list[str]) -> None:
    if not SKILL.exists():
        problems.append("repo-summary skill is missing")
        return
    fields = parse_frontmatter(SKILL.read_text(encoding="utf-8"))
    for key in ("name", "description", "allowed-tools"):
        if not fields.get(key):
            problems.append(f"repo-summary skill frontmatter has no {key}")
    if fields.get("context") != "fork":
        problems.append("repo-summary skill should set context: fork")


def check_command(problems: list[str]) -> None:
    if not COMMAND.exists():
        problems.append("run-tests command is missing")
        return
    text = COMMAND.read_text(encoding="utf-8")
    if "allowed-tools" not in parse_frontmatter(text):
        problems.append("run-tests command has no allowed-tools")
    if "$ARGUMENTS" not in text:
        problems.append("run-tests command does not use $ARGUMENTS")


def check_hook(problems: list[str]) -> None:
    if not HOOK.exists():
        problems.append("ruff_check.py hook script is missing")


def main() -> int:
    problems: list[str] = []
    for check in (check_mcp, check_settings, check_skill, check_command, check_hook):
        try:
            check(problems)
        except (OSError, json.JSONDecodeError) as error:
            problems.append(f"{check.__name__}: {error}")
    if problems:
        for problem in problems:
            print(f"PROBLEM: {problem}")
        return 1
    print("OK: .mcp.json, settings.json, skill, command, and hook all pass.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
