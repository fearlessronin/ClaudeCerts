# Claude Certified Architect – Professional (superseded)

This folder was an early plan. The work now lives in `ccarp/`, which has its own
`README.md` (lab table), `CLAUDE.md` (rules) and `NOTES.md`. Do not add to this folder.

Exam: CCAR-P, guide v1.1 (effective December 7, 2026). Source PDF:
`Downloads/claude certs/cert-arch-professional/Claude_Certified_Architect_-_Professional_Exam_Guide_Updated_Dec_7.pdf`.

## Lab map (matches `ccarp/README.md`)

| Lab | Folder (created when the lab starts) | Tool | Exam domain (weight) |
|-----|--------------------------------------|------|----------------------|
| 1.1 | `ccarp/labs/lab1_1_surface/` | `surface_check` | 1. Solution Design and Architecture (18%) |
| 2.1 | `ccarp/labs/lab2_1_tokens/` | `token_meter` | 2. Claude Models, Prompting, and Context Engineering (13%) |
| 3.1 | `ccarp/labs/lab3_1_reliability/` | `safe_caller` | 3. Integration (21%) |
| 3.2 | `ccarp/labs/lab3_2_retrieval/` | `doc_search` | 3. Integration (21%) |
| 4.1 | `ccarp/labs/lab4_1_evals/` | `eval_kit` | 4. Evaluation, Testing, and Optimization (17%) |
| 4.2 | `ccarp/labs/lab4_2_root_cause/` | `trace_doctor` | 4. Evaluation, Testing, and Optimization (17%) |
| 5.1 | `ccarp/labs/lab5_1_guardrails/` | `agent_guard` | 5. Governance, Safety, and Risk Management (16%) |
| 6.1 | `ccarp/labs/lab6_1_handoff/` | `handoff_kit` | 6. Stakeholder Communication and Lifecycle Management (7%) |
| 7.1 | `ccarp/labs/lab7_1_packaging/` | Claude Code plugin | 7. Developer Productivity and Operational Enablement (8%) |

Status: 1.1 in progress; the others not started.

## Sample-question drills (guide Section 7)

- Sample 1 (Domain 1): residency is a hard constraint, and zero-data-retention does not satisfy it. Lab 1.1 covers this.
- Sample 2 (Domain 3): idempotency keys stop duplicate side effects on retry. Lab 3.1 covers this.
- Sample 3 (Domain 5): gate irreversible steps deterministically. Lab 5.1 covers this.
