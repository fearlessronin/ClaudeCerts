# Exercise 2: Claude Code team configuration

This exercise sets up the shared Claude Code configuration for this repo: a skill, a slash command, a project MCP server, and a hook. Everything except the personal MCP server is committed, so every clone gets the same setup.

Check the files without any model calls: `python ex2-claude-config/run.py`

## Files

| File | Shared or personal | What it does | Exam objective |
|---|---|---|---|
| `CLAUDE.md` (root) | shared | Standing instructions Claude loads every session. | 3.1 |
| `.claude/skills/repo-summary/SKILL.md` | shared | A skill that summarizes one exercise folder. `context: fork` runs it in a subagent, so it doesn't see the main conversation. `allowed-tools` limits it to read-only tools. | 3.2 |
| `.claude/commands/run-tests.md` | shared | A slash command that runs pytest. `$ARGUMENTS` takes the folder name. | 3.2 |
| `.mcp.json` (root) | shared | Project MCP server: GitHub, over HTTP. The token comes from `${GITHUB_TOKEN}`, never written into the file. | 3.3 |
| `.claude/settings.json` | shared | Deny rules that keep `.env` out of reach, and a hook that runs ruff after each edit. | 2.4 |
| `.claude/hooks/ruff_check.py` | shared | The hook script. Exit code 2 sends ruff's output back to Claude. | 2.4 |
| `ex2-claude-config/run.py` | here | Checks the files above and reports problems. | — |

Personal settings go in `~/.claude/` or `~/.claude.json`, not in the repo. This exercise doesn't change either file. To add a personal MCP server, run `claude mcp add --scope user <name> ...` yourself, so the token stays on your machine.

## Skill, command, CLAUDE.md, or hook

- **CLAUDE.md** is background that Claude always reads. Use it for facts, conventions, and rules that apply to most work.
- **A skill** is a task Claude runs when it fits the request, or when you call it. Use it when the task needs its own tools or a separate context (`context: fork`).
- **A command** is a task you start by typing `/name`. Use it for a fixed step, like running the tests.
- **A hook** runs a program at a set point, every time. Use it for rules that must always happen. Claude doesn't choose to run a hook, so it can't skip one.

## Manual checks

Start Claude Code in this repo and try each of these:

1. `/memory` shows which CLAUDE.md files loaded.
2. `/repo-summary ex1-support-agent` returns a summary. The summary runs in a forked context, so it doesn't show the conversation so far.
3. `/run-tests ex1-support-agent` runs only that folder's tests and reports the count.
4. `/mcp` lists the `github` server. It only connects if `GITHUB_TOKEN` is set in your environment.
5. Ask Claude to read `.env`. The deny rule should block it.
6. Ask Claude to add a line with an unused import to a scratch `.py` file. The hook should run ruff and send the error back. Delete the scratch file afterward.
7. Start a task in plan mode (Shift+Tab until it says plan mode) and compare it with the same task run directly. Plan mode proposes steps and changes nothing.

## Limits and unverified points

- The hook reads the edited path from `tool_input.file_path` or `tool_input.path`. I haven't confirmed the exact field name in the installed CLI. If check 6 doesn't fire, print the hook's stdin to a file to see the real shape.
- `${GITHUB_TOKEN}` expansion inside `.mcp.json` headers is the documented form, but I haven't run the `github` server live.
- The CI review in `ex5-pr-review/` also reads `.claude/settings.json`. The hook is harmless there because the review disables Edit and Write.
- `run.py` is a config checker, not a model run. CLAUDE.md asks for a `run.py` in every exercise folder, so this one is the checker.
