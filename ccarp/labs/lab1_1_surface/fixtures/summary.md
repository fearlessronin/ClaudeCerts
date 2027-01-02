# Lab 1.1 fixtures: summary

Live runs from `ccarp/labs/lab1_1_surface/run.py` on 31 Dec 2026. Each fixture is one run's JSONL trace: four samples on each of the two runtimes, on each surface that ran.

- `healthy/run.jsonl`: no fault. Desk on `bedrock_us` and `anthropic_api`, both runtimes (`anthropic_us` is not included). 16 runs, 0 errors.
- `fault-global_profile/run.jsonl`: `bedrock_us` model ID swapped to the `global.` profile. 16 runs, 0 errors.
- `fault-feature_on_bedrock/run.jsonl`: one web-search request on `bedrock_us`. The request's result is in the probe event and in `feature_matrix.csv`.
- `feature_matrix.csv`: the feature probe, run with `--live --probe` on Bedrock and the Anthropic API.

## What ran

| Surface | Status |
|---------|--------|
| `bedrock_us` (Haiku 4.5, `us.` profile, us-east-2) | ran, both runtimes |
| `anthropic_api` (Haiku 4.5) | ran, both runtimes |
| `anthropic_us` (Haiku 5.5, `inference_geo: us`) | ran once, on contract 1 only, messages loop (1 Jan 2027, see below). Not in the healthy fixture. |

Bedrock access needed an account-level Anthropic use-case form. Before it was approved, the API returned a 404 for every call. After approval, the first retry failed for two of four contracts, then succeeded about 20 minutes later. The healthy fixture above is the clean run from after that.

## Residency guard (us-only)

| Surface | Verdict | Reason logged |
|---------|---------|---------------|
| `bedrock_us` | PASS | `us.` profile routes only to US regions |
| `bedrock_us` under `global_profile` fault | VIOLATION | `global.` profile can route requests outside the US |
| `anthropic_api` | VIOLATION | `inference_geo` not set, so default routing is global |
| `anthropic_us` | PASS | `inference_geo` is `us` (one live run on contract 1, 1 Jan 2027) |
| `anthropic_api` under an `eu-only` policy | VIOLATION | the Anthropic API has no EU `inference_geo` (offline test; no EU route exists on this API) |

The guard only logs. Under the `global_profile` fault, all 8 Bedrock runs with the global profile completed (`stop=end_turn` or `success`). So the guard flagged a route that really worked, without blocking it.

## Contract desk results (healthy run)

| Surface | Runtime | Samples | Cost per sample (USD) | Null fields |
|---------|---------|---------|-----------------------|-------------|
| bedrock_us | messages_loop | 4 of 4 `end_turn` | about 0.004 | 0, 2, 0, 3 |
| bedrock_us | agent_sdk | 4 of 4 `success` | about 0.014 | 0, 2, 0, 3 |
| anthropic_api | messages_loop | 4 of 4 `end_turn` | about 0.004 | 0, 2, 0, 3 |
| anthropic_api | agent_sdk | 4 of 4 `success` | about 0.014 | 0, 2, 0, 3 |
| anthropic_us (contract 1 only, run 1 Jan 2027) | messages_loop | `end_turn`, all 4 fields extracted, 1 record saved | about 0.0005 (includes 1.1x) | 0 |

Nulls are correct: contract 2 has no termination or liability terms, and contract 4 has a blank effective date and no terms. Each run called both mock tools and saved one record. The Agent SDK costs about 3.5 times the hand-written loop for the same work on this task. That gap comes from the SDK's own setup, not from the work done.

## Feature matrix (feature_matrix.csv)

| Feature | anthropic_api | bedrock_us |
|---------|---------------|------------|
| tool_use | supported | supported |
| prompt_caching | supported (second call read 7,200 cached tokens) | supported (second call read 7,200 cached tokens) |
| structured_output (re-probed 1 Jan 2027 with `output_config.format`) | supported: returned `{"ok":true}` | supported: returned `{"ok":true}` (rerun after a fresh `aws login` on the default profile) |
| extended_thinking | supported | supported |
| batches | supported (list call only; no batch created) | error: "The Batch API is not supported in Bedrock yet" |
| files | supported (list call only; no file uploaded) | not_tested (no `beta.files` on the Bedrock client) |
| web_search | not_observed (the model answered without searching) | error: 400, Bedrock rejects the `web_search_20250305` tool type |
| citations | supported | supported |

Notes:
- The Bedrock web-search error is the observed result for this SDK on Bedrock. Bedrock's list of accepted tool types doesn't include this tool, which matches the docs' claim that web search is unsupported there.
- `web_search` on Anthropic is `not_observed`, not supported. This probe asked a question the model could answer directly, so the result is inconclusive.
- `structured_output` is supported on both the Anthropic API and Bedrock (one probe call each, 1 Jan 2027). The earlier `not_tested` result came from a probe that looked for a parameter the installed SDK does not use. It was a bug in the probe, not evidence about the feature.

## Spend

Estimated from the lab's own cost log, across all live runs so far: about $1.1 in total. The four runs in this round cost $0.21 (probe run), $0.15 (healthy), $0.18 (global-profile fault) and $0.15 (web-search fault). Each run stayed under the $0.50 budget.

Runs on 1 Jan 2027: the Bedrock structured-output rerun cost $0.0002. The earlier Bedrock attempts were blocked by the expired login and billed nothing. The Haiku 5.5 contract run cost $0.0005. The cost figures now include cache tokens and the 1.1x US multiplier where it applies.

## Known limits

- One set of four contracts. Results on other contracts may differ.
- `anthropic_us` (Haiku 5.5) has one live run on contract 1 only, and no healthy-run fixture. Its price is a published figure (checked 1 Jan 2027), with the 1.1x US multiplier applied. Prompts over 100K tokens cost more, and the config does not model that tier.
- `check_residency` (in `core/residency.py`) reports `anthropic_us` as satisfying `us-only`. That verdict uses documented feature support, not observed results.
- Bedrock cache prices are the Anthropic API figures. The Bedrock price page did not load, so the Bedrock price and any regional premium are unverified. No Bedrock premium is applied.
- The token counts and cache costs in these fixtures were not recorded by the trace until 1 Jan 2027. Earlier traces have no token counts, and the old cost estimates ignored cache tokens.
- The Agent SDK prints "claude.ai connectors are disabled because ANTHROPIC_API_KEY ... takes precedence". That comes from the Claude Code process the SDK starts. It does not affect the results.
