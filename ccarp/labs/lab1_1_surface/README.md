# Lab 1.1: surface and runtime

Exam domain 1 (Solution Design and Architecture). The exam asks where Claude should run (the surface) and who runs the agent loop (the runtime), under limits such as data residency. This lab runs one contract agent on two surfaces and two runtimes, breaks a residency rule on purpose, and records what each choice gives and costs.

## The exam (CCAR-P, guide v1.1)

- **Goal:** show that you can design, build and run production Claude solutions as an architect. That covers model and surface choice, prompts and context, integration, evaluation, governance, stakeholder communication, and developer tooling.
- **Format:** 70 scenario-based multiple-choice items (60 scored), 120 minutes, pass at a scaled score of 720 out of 1,000.
- **Domains and weights:** 1 Solution Design and Architecture 18% · 2 Models, Prompting and Context 13% · 3 Integration 21% · 4 Evaluation, Testing and Optimization 17% · 5 Governance, Safety and Risk 16% · 6 Stakeholder Communication and Lifecycle 7% · 7 Developer Productivity and Operations 8%.
- **Prerequisite:** none required. The Foundations certification is recommended and its scope is assumed knowledge.

## What this exercise tests

This lab covers Domain 1 (18%), one objective: **Deployment Surface and Agent Runtime Selection**. The exam expects you to pick:

- a **deployment surface** (Anthropic API, Amazon Bedrock, Google Vertex AI, Microsoft Foundry), and
- an **agent runtime** (a hand-written Messages API loop, a self-hosted Agent SDK, headless Claude Code, or Claude Managed Agents),

under data residency, compliance, model availability and operational ownership. Then you justify the trade-offs on latency, feature availability, hosting, session state, sandboxing and data custody.

The sample exam item for this domain (guide section 7, Sample 1) makes the point: a residency obligation is a hard constraint. Zero-data-retention controls how long data is kept, not where it is processed, so it does not satisfy residency. Feature lag and ownership of the runtime and its session state are the trade-offs to accept.

In the lab you will see this directly: the same contract agent runs on Bedrock and on the Anthropic API, the residency guard checks each surface, and the feature probe shows which features each surface supports.

## Steps

1. **Check the config.** Confirm the three surfaces and their IDs in `ccarp/config.yaml`: `bedrock_us` (Haiku 4.5, `us.` profile, us-east-2), `anthropic_api` (Haiku 4.5), and `anthropic_us` (Haiku 5.5 with `inference_geo: us`). Check them against current docs.
2. **Plan offline.** Run `python -m ccarp.labs.lab1_1_surface.run`. It prints each surface's residency verdict. No model is called.
3. **Run the contract desk live** on each surface and runtime (`--live`). Each sample contract goes through the same flow, and the residency verdict is logged.
4. **Probe the features** (`--live --probe`). One tiny request per feature per surface. The results go to `fixtures/feature_matrix.csv`.
5. **Inject the global-profile fault** (`--fault global_profile`). The `us.` profile on Bedrock becomes `global.`. The guard should log VIOLATION. The call still goes through, because the guard only logs.
6. **Inject the web-search fault** (`--live --fault feature_on_bedrock`). One web search call on Bedrock, with the error recorded.
7. **Copy the evidence** into `fixtures/` (see below). Write the comparison in `fixtures/summary.md`.
8. **Fill in the ADR.** `ccarp/docs/adr-001-surface.md` is an empty template. Write it yourself.

## Commands

```
python -m ccarp.labs.lab1_1_surface.run                              # offline plan
python -m ccarp.labs.lab1_1_surface.run --fault global_profile       # offline, shows the violation
python -m ccarp.labs.lab1_1_surface.run --live                       # desk on every surface and runtime
python -m ccarp.labs.lab1_1_surface.run --live --probe               # plus the feature probe
python -m ccarp.labs.lab1_1_surface.run --live --fault feature_on_bedrock
python -m pytest -q ccarp/labs/lab1_1_surface
```

`--budget-usd` (default $0.50) stops a run when estimated spend passes it. `anthropic_us` is skipped while its price is null in `config.yaml`.

## Credentials

- `ANTHROPIC_API_KEY`: in `.env`, which is gitignored. Needed for `anthropic_api` and `anthropic_us`.
- Bedrock: an AWS profile, named by `AWS_PROFILE` (default `default`), with access to Bedrock in us-east-2. Keys stay in your AWS profile. Nothing is written to this repo.

## Evidence (committed)

- `fixtures/healthy/`: one healthy run's JSONL trace.
- `fixtures/fault-global_profile/` and `fixtures/fault-feature_on_bedrock/`: one run per fault.
- `fixtures/feature_matrix.csv`: the probe results.
- `fixtures/summary.md`: a comparison of the runs.

Before committing fixtures, check that they hold no keys, account IDs or ARNs. Probe errors are scrubbed automatically, but check anyway.

## Done when

- [ ] Offline tests pass: `python -m pytest -q ccarp`.
- [ ] The offline plan shows PASS for `bedrock_us` and `anthropic_us`, and VIOLATION for `anthropic_api`, under `us-only`.
- [ ] `--fault global_profile` logs a VIOLATION for `bedrock_us` in its trace.
- [ ] A live run completes on `bedrock_us` and `anthropic_api` for both runtimes, or the error is recorded with its cause.
- [ ] `fixtures/feature_matrix.csv` has a row for every feature on every live surface, with `supported`, `error`, `not_observed` or `not_tested`.
- [ ] `fixtures/` holds the healthy run, one run per fault, and `summary.md`. No keys, account IDs or ARNs.
- [ ] `config.yaml` feature table updated by hand from the matrix.

Left for me: adding an eu-only residency policy, and writing `docs/adr-001-surface.md`.
