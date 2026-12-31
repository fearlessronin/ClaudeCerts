# Claude certifications: study workspace

## Code standards
- Python 3.11+
- Type hints on every function signature
- Small functions, one job each

## Layout
- Foundations: each exercise folder (`ex1-support-agent/`, `ex2-claude-config/`, `ex3-extraction/`, `ex4-research/`, `ex5-pr-review/`) has a `README.md` with the exercise steps and a `run.py` entry point.
- Professional: `ccarp/` has its own `CLAUDE.md` with its rules, layout and labs.

## Secrets
- Never commit secrets.
- `ANTHROPIC_API_KEY` lives in `.env`, which is gitignored. Only `.env.example` is committed.
- Load config with `python-dotenv`.

## Notes
- Record each Foundations exercise's Tried / Broke / Exam rule in `NOTES.md`.
- Professional labs use `ccarp/NOTES.md`.
