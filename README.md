# ClaudeCerts

Repo for organizing and collecting Claude certification study work.

Each cert has its own section below. Click a cert to expand or collapse it.

<details>
<summary><strong>Claude Certified Architect – Foundations</strong> (complete)</summary>

Study workspace with exercises, notes, and project conventions.

- [Project conventions](CLAUDE.md)
- [Study notes (Tried / Broke / Exam rule)](NOTES.md)
- Exercises:
  - [ex1: Support agent](ex1-support-agent/README.md)
  - [ex2: Claude Code configuration](ex2-claude-config/README.md)
  - [ex3: Extraction](ex3-extraction/README.md)
  - [ex4: Research](ex4-research/README.md)
  - [ex5: PR review](ex5-pr-review/README.md)

</details>

<details>
<summary><strong>Claude Certified Architect – Professional</strong> (in progress)</summary>

Study workspace with labs, notes, and project conventions. Labs live in `ccarp/`.

- [Project conventions](ccarp/CLAUDE.md)
- [Project prerequisites (Python, API key, AWS Bedrock setup)](ccarp/PREREQUISITES.md)
- [Study notes (Tried / Broke / Exam rule)](ccarp/NOTES.md)
- [Lab map and status](ccarp/README.md)
- Labs:
  - [1.1: Surface and runtime](ccarp/labs/lab1_1_surface/README.md) (done)
    - [Results summary](ccarp/labs/lab1_1_surface/fixtures/summary.md)
    - [Feature matrix](ccarp/labs/lab1_1_surface/fixtures/feature_matrix.csv)
    - [ADR 001: surface and runtime decision](ccarp/docs/adr-001-surface.md)
    - Traces: [healthy](ccarp/labs/lab1_1_surface/fixtures/healthy/run.jsonl), [global profile fault](ccarp/labs/lab1_1_surface/fixtures/fault-global_profile/run.jsonl), [web search fault](ccarp/labs/lab1_1_surface/fixtures/fault-feature_on_bedrock/run.jsonl)
  - [2.1: Tokens](ccarp/labs/lab2_1_tokens/README.md) (live results in)
    - [Results summary](ccarp/labs/lab2_1_tokens/fixtures/summary.md)
    - [Token meter tool](ccarp/apps/token_meter/README.md)
  - 3.1: Reliability (not started)
  - 3.2: Retrieval (not started)
  - 4.1: Evals (not started)
  - 4.2: Root cause (not started)
  - 5.1: Guardrails (not started)
  - 6.1: Handoff (not started)
  - 7.1: Packaging (not started)
- Tools built for the labs: [surface_check](ccarp/apps/surface_check/README.md), [contract_desk](ccarp/apps/contract_desk/README.md)

</details>

<details>
<summary><strong>Other certs</strong> (add new certs here)</summary>

No other certs yet. When you start one, copy a section above, rename it, and link its folder or notes.

</details>
