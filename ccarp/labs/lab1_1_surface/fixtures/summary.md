# Lab 1.1 fixtures: summary

Live runs made on 31 Dec 2026, from `ccarp/labs/lab1_1_surface/run.py`. Each fixture is one run's JSONL trace, with four samples on each of the two runtimes.

- `healthy/run.jsonl`: no fault. Desk on every surface and runtime.
- `fault-global_profile/run.jsonl`: `bedrock_us` model ID swapped to the `global.` profile.
- `fault-feature_on_bedrock/run.jsonl`: one web-search request on `bedrock_us`.
- `feature_matrix.csv`: the feature probe, run once with `--live --probe`.

## What actually ran

| Surface | Status | Why |
|---------|--------|-----|
| `anthropic_api` (Haiku 4.5) | ran, both runtimes | `ANTHROPIC_API_KEY` in `.env`. |
| `bedrock_us` (Haiku 4.5, `us.` profile) | failed, both runtimes | No AWS profile on this machine: `ProfileNotFound`, and the Agent SDK reports "Could not load AWS credentials". No request reached Bedrock. |
| `anthropic_us` (Haiku 5.5, `inference_geo: us`) | skipped | Price is null in `config.yaml`, so the lab does not run it. |

Bedrock results are therefore not evidence about Bedrock. They show only that the run fails cleanly when credentials are missing.

## Residency guard (us-only)

| Surface | Verdict | Reason logged |
|---------|---------|---------------|
| `bedrock_us` | PASS | `us.` profile routes only to US regions |
| `bedrock_us` under `global_profile` fault | VIOLATION | `global.` profile can route requests outside the US |
| `anthropic_api` | VIOLATION | `inference_geo` not set, so default routing is global. (The lab notes say `inference_geo` needs a 4.6 or later model; I did not verify this against docs.) |
| `anthropic_us` | PASS | `inference_geo` is `us` (not run; see above) |

The guard logs and does not block. In the `global_profile` fault run, the call was attempted under the global profile, but the profile lookup failed before any request was sent. So the fault shows the guard's verdict only, not any routing behaviour.

## Contract desk results (anthropic_api, healthy run)

| Runtime | Samples | Stop reason | Cost per sample (USD) | Null fields |
|---------|---------|-------------|-----------------------|-------------|
| messages_loop | 4 of 4 `end_turn` | `end_turn` | about 0.004 | 0, 2, 0, 3 |
| agent_sdk | 4 of 4 `success` | `success` | about 0.014 | 0, 2, 0, 3 |

Nulls are correct: contract 2 has no termination or liability terms, and contract 4 has a blank effective date and no terms. Both runtimes saved one record per sample, and both called the two mock tools.

The Agent SDK costs about 3.5 times the hand-written loop for the same work on this task. That gap is the SDK's own setup (its system prompt and tool definitions), not a difference in the work done.

## Fault: feature_on_bedrock

One web-search request on `bedrock_us` returned `ProfileNotFound`. The request never reached Bedrock, so this fault is inconclusive. The claim that web search is unsupported on Bedrock is still unverified. Rerun this fault once an AWS profile is set up.

## Feature matrix (feature_matrix.csv)

| Feature | anthropic_api | bedrock_us |
|---------|---------------|------------|
| tool_use | supported | error: no AWS profile |
| prompt_caching | supported (second call read 7,200 cached tokens) | error: no AWS profile |
| structured_output | not_tested (SDK 1.17 has no `output_format` parameter) | not_tested (same) |
| extended_thinking | supported | error: no AWS profile |
| batches | supported (list call only; no batch created) | error: "The Batch API is not supported in Bedrock yet" |
| files | supported (list call only; no file uploaded) | not_tested (no `beta.files` on the Bedrock client) |
| web_search | not_observed (the model answered without searching) | error: no AWS profile |
| citations | supported | error: no AWS profile |

Notes:
- `web_search` on Anthropic is `not_observed`, not supported. This probe asked a question the model could answer directly, so the result is inconclusive. A future probe should force the search tool.
- `structured_output` is `not_tested`, so it is not evidence either way.
- The Bedrock batch error is a real provider message. It is the only Bedrock fact in this matrix.

## Spend

Live runs, estimated from the trace: the first probe run $0.115; the healthy run before the trace fix $0.083; the healthy run in these fixtures $0.073; the global-profile fault $0.073; the web-search fault $0.073. Total about $0.42 across five runs. Each run stayed under the $0.50 budget.

## Known limits

- The Bedrock side is unverified. Every Bedrock result above is a missing-credentials error.
- One sample set (four contracts). Results on other contracts may differ.
- The Agent SDK prints "claude.ai connectors are disabled because ANTHROPIC_API_KEY ... takes precedence". That comes from the Claude Code process the SDK starts. It does not affect the results.
- `surface_check` reports `anthropic_us` as satisfying `us-only`. That verdict uses documented feature support, not observed results, and ignores the missing price.
