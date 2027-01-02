# Agent instructions

The project rules live in CLAUDE.md, so that every coding agent shares one copy.

- Before any work, read `CLAUDE.md`.
- Before work under `ccarp/`, also read `ccarp/CLAUDE.md`.
- Before editing a file, read each file in `.claude/rules/` whose `paths` match it.
- Never read or print `.env`.
- Commit only when the owner asks. Run `git push origin main` only when the owner asks in that message. Never push on your own initiative, and never force-push.
- After editing Python files, run `ruff check` on them. Claude Code does this with
  a hook, but other agents must run it themselves.
