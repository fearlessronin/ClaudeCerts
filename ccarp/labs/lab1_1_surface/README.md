# Lab 1.1: surface and runtime

Exam domain 1 (Solution Design and Architecture). The exam asks where Claude should run (the surface) and who runs the agent loop (the runtime), under limits such as data residency. This lab runs one contract agent on two surfaces and two runtimes, breaks a residency rule on purpose, and records what each choice gives and costs.

## What this exercise covers (exam goals)

- **Surface and runtime selection (Domain 1, 18%):** pick a deployment surface and an agent runtime for a workload with a data-residency rule, and state the trade-offs on latency, feature availability, session state and data custody.
- **Compliance as an architectural control (Domain 5, 16%):** treat data residency as a hard constraint. The residency guard checks each surface against a policy, and a violation is a finding, not a pass.
- **Model availability and feature lag (Domain 1, 18%):** the same model can have different IDs and feature sets per surface. The feature probe checks which features each surface supports.

## Steps

1. **Check the config.** Confirm the three surfaces and their IDs in `ccarp/config.yaml`: `bedrock_us` (Haiku 4.5, `us.` profile, us-east-2), `anthropic_api` (Haiku 4.5), and `anthropic_us` (Haiku 5.5 with `inference_geo: us`). Check them against current docs.
2. **Plan offline.** Run `python -m ccarp.labs.lab1_1_surface.run`. It prints each surface's residency verdict. No model is called.
3. **Run the contract desk live** on each surface and runtime (`--live`). Each sample contract goes through the same flow, and the residency verdict is logged.
4. **Probe the features** (`--live --probe`). One tiny request per feature per surface. The results go to `fixtures/feature_matrix.csv`.
5. **Inject the global-profile fault** (`--fault global_profile`). The `us.` profile on Bedrock becomes `global.`. The guard should log VIOLATION. The call still goes through, because the guard only logs.
6. **Inject the web-search fault** (`--live --fault feature_on_bedrock`). One web search call on Bedrock, with the error recorded.
7. **Copy the evidence** into `fixtures/` (see below). Write the comparison in `fixtures/summary.md`.
8. **Decide from the evidence.** `ccarp/docs/adr-001-surface.md` records the decision drawn from these runs. Read it against `fixtures/summary.md` and change anything you disagree with.

## Commands

```
python -m ccarp.labs.lab1_1_surface.run                              # offline plan
python -m ccarp.labs.lab1_1_surface.run --fault global_profile       # offline, shows the violation
python -m ccarp.labs.lab1_1_surface.run --live                       # desk on every surface and runtime
python -m ccarp.labs.lab1_1_surface.run --live --probe               # plus the feature probe
python -m ccarp.labs.lab1_1_surface.run --live --fault feature_on_bedrock
python -m ccarp.labs.lab1_1_surface.run --live --probe --feature structured_output --surfaces bedrock_us anthropic_api   # one feature only
python -m pytest -q ccarp/labs/lab1_1_surface
```

`--budget-usd` (default $0.50) stops a run when estimated spend passes it. `anthropic_us` (Haiku 5.5) runs with the price in `config.yaml`, checked against Anthropic's pricing page on 1 Jan 2027. The 1.1x US multiplier is applied.

## Credentials

Setup steps are in [PREREQUISITES.md](../../PREREQUISITES.md). In short:

- `ANTHROPIC_API_KEY`: in `.env`, which is gitignored. Needed for `anthropic_api` and `anthropic_us`.
- Bedrock: an AWS profile, named by `AWS_PROFILE` (default `default`), with Bedrock access in us-east-2 and the Anthropic use-case form approved. Keys stay in your AWS profile. Nothing is written to this repo.

## Evidence (committed)

- `fixtures/healthy/`: one healthy run's JSONL trace.
- `fixtures/fault-global_profile/` and `fixtures/fault-feature_on_bedrock/`: one run per fault.
- `fixtures/feature_matrix.csv`: the probe results.
- `fixtures/summary.md`: a comparison of the runs.

Before committing fixtures, check that they hold no keys, account IDs or ARNs. Probe errors are scrubbed automatically, but check anyway.

## Done when

- [x] Offline tests pass: `python -m pytest -q ccarp`.
- [x] The offline plan shows PASS for `bedrock_us` and `anthropic_us`, and VIOLATION for `anthropic_api`, under `us-only`.
- [x] `--fault global_profile` logs a VIOLATION for `bedrock_us` in its trace.
- [x] A live run completes on `bedrock_us` and `anthropic_api` for both runtimes, or the error is recorded with its cause. (Bedrock structured output was first blocked by an expired AWS login, then rerun and supported; see `fixtures/summary.md`.)
- [x] `fixtures/feature_matrix.csv` has a row for every feature on every live surface, with `supported`, `error`, `not_observed` or `not_tested`.
- [x] `fixtures/` holds the healthy run, one run per fault, and `summary.md`. No keys, account IDs or ARNs.
- [x] `config.yaml` feature table updated by hand from the matrix.

The eu-only policy is in `config.yaml` and `core/residency.py`, with offline tests. No surface in this lab passes it yet.
