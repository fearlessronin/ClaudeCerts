# Claude Certified Architect – Professional: labs

These rules add to the root `CLAUDE.md`.

## Layout
- `core/`: reusable library, such as the client factory, config, tracing and cost.
  It must never know about faults or labs.
- `apps/<tool>/`: small tools built on core. Each has a `README.md`, a `run.py`
  and its tests.
- `labs/<lab>/`: the exam exercise. Each has a `README.md` with the steps and a
  "Done when" checklist, a `run.py`, and the faults.
- `docs/`: decision records.
- Lab folders: `lab1_1_surface`, `lab2_1_tokens`, `lab3_1_reliability`,
  `lab3_2_retrieval`, `lab4_1_evals`, `lab4_2_root_cause`, `lab5_1_guardrails`,
  `lab6_1_handoff`, `lab7_1_packaging`. Create each one only when its lab starts.

## Running
- Run from the repo root as modules, for example
  `python -m ccarp.labs.lab1_1_surface.run`.
- Import with full paths, such as `from ccarp.core.config import load_config`.
- Default runs are offline. Live calls need `--live`.
- Choose a fault with `--fault <name>`. If a lab prompt says `FAULT=name`, it means
  this flag.

## Models and cost
- Keep model IDs, regions and prices in config files, never in code. Check them
  against current docs.
- Use Haiku unless a lab says otherwise. Stop a run at $0.50 estimated spend unless
  the lab sets its own budget.
- Bedrock on this account: use only Claude Haiku 4.5, in us-east-2. Haiku 5.5 and
  Opus 5.5 return 403. Labs after 1.1 use the Anthropic API.
- Keep `anthropic[bedrock]` below version 2. Version 2 can return a 400 error with
  Haiku 4.5 on Bedrock.

## Evidence
- Each run writes a JSONL trace to `labs/<lab>/runs/`, which is gitignored: time,
  provider, region, model, latency, input, output and cache tokens, tool calls,
  errors, fault.
- Copy the healthy run and one run per fault to `labs/<lab>/fixtures/`, with a
  `summary.md` that compares them. Fixtures are committed, so check that they hold
  no keys, account IDs or ARNs.

## Data
- This repo is public. Use only synthetic or public data.

## Left for the owner
- Keep code short, with comments for a reader who is learning it.
- Do not fill in `ccarp/NOTES.md`, the "How it works (in my words)" sections,
  decision records, or any step marked "Left for me".

## Commits
- One commit per finished step, named like `CCAR-P Lab 1.1: residency guard`.
  Tests must pass first. Do not push.
