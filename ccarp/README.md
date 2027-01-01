# Claude Certified Architect – Professional: labs

Hands-on labs for the Professional exam (CCAR-P). The rules are in [CLAUDE.md](CLAUDE.md), and the notes are in [NOTES.md](NOTES.md). The root `CLAUDE.md` also applies.

Each lab is an exam domain turned into a small tool and a runnable exercise. Lab folders are created when the lab starts.

**Project prerequisites:** read [PREREQUISITES.md](PREREQUISITES.md) before you run anything live: Python setup, the Anthropic API key, and the AWS Bedrock setup that Lab 1.1 needs.

## Labs

| Lab | Folder | Tool | Exam domain | Status |
|-----|--------|------|-------------|--------|
| 1.1 | `labs/lab1_1_surface/` | `apps/surface_check` | 1. Solution Design and Architecture | done |
| 2.1 | `labs/lab2_1_tokens/` | `apps/token_meter` | 2. Claude Models, Prompting, and Context Engineering | live results in |
| 3.1 | `labs/lab3_1_reliability/` | `apps/safe_caller` | 3. Integration | not started |
| 3.2 | `labs/lab3_2_retrieval/` | `apps/doc_search` | 3. Integration | not started |
| 4.1 | `labs/lab4_1_evals/` | `apps/eval_kit` | 4. Evaluation, Testing, and Optimization | not started |
| 4.2 | `labs/lab4_2_root_cause/` | `apps/trace_doctor` | 4. Evaluation, Testing, and Optimization | not started |
| 5.1 | `labs/lab5_1_guardrails/` | `apps/agent_guard` | 5. Governance, Safety, and Risk Management | not started |
| 6.1 | `labs/lab6_1_handoff/` | `apps/handoff_kit` | 6. Stakeholder Communication and Lifecycle Management | not started |
| 7.1 | `labs/lab7_1_packaging/` | Claude Code plugin | 7. Developer Productivity and Operational Enablement | not started |

## Results

Lab 1.1 (surface and runtime), live on 31 Dec 2026:

- [Lab 1.1 instructions and Done-when checklist](labs/lab1_1_surface/README.md)
- [ADR 001: surface and runtime decision](docs/adr-001-surface.md)
- [Summary of the runs and what each result shows](labs/lab1_1_surface/fixtures/summary.md)
- [Feature matrix: Bedrock and Anthropic API, feature by feature](labs/lab1_1_surface/fixtures/feature_matrix.csv)
- Traces: [healthy](labs/lab1_1_surface/fixtures/healthy/run.jsonl), [global profile fault](labs/lab1_1_surface/fixtures/fault-global_profile/run.jsonl), [web search fault](labs/lab1_1_surface/fixtures/fault-feature_on_bedrock/run.jsonl)
- Lab notes: [Tried / Broke / Exam rule](NOTES.md)

Lab 2.1 (token economics), live on 1 Jan 2027:

- [Lab 2.1 instructions and Done-when checklist](labs/lab2_1_tokens/README.md)
- [Summary: the three models, and healthy against each fault](labs/lab2_1_tokens/fixtures/summary.md)
- [Tables only](labs/lab2_1_tokens/fixtures/tables.md)
- [Token meter: tool and offline calculator](apps/token_meter/README.md)

## Layout

- `core/`: the shared library (client factory, config, tracing, cost, residency guard). It never reads a fault setting.
- `apps/`: small tools built on `core`.
- `labs/`: the exam exercises, each with `README.md`, `run.py` and its faults.
- `docs/`: decision records.

## Install

From the repo root, with Python 3.11 or later:

```
python -m pip install -r ccarp/requirements.txt
```

## Run

Run from the repo root as modules. Default runs are offline; live calls need `--live`.

```
python -m pytest -q ccarp
python -m ccarp.labs.lab1_1_surface.run
```

Live runs need an AWS profile (`AWS_PROFILE`, default `default`) and `ANTHROPIC_API_KEY` in `.env`. Keys stay in your AWS profile and in `.env`; they are never committed.
