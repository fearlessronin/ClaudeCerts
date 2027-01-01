# Lab 2.1 fixtures: summary

Live runs from `ccarp/labs/lab2_1_tokens/run.py` on 1 Jan 2027, on the Anthropic API with global routing. Twenty synthetic contracts against one playbook (about 4,550 tokens on Haiku 4.5). Each row of each `results.jsonl` is one call, with its tokens, cost and field scores.

## What ran

| Run | Models | Contracts | Calls | Cost |
|-----|--------|-----------|-------|------|
| smoke (one tiny call per model) | all three | 1 each | 3 | about $0.001 |
| `healthy/` | haiku_4_5, haiku_5_5, sonnet_5_6 | 20 | 60 | $0.084 |
| `fault-timestamp_first/` | haiku_4_5 | 5 | 5 | $0.033 |
| `fault-no_breakpoint/` | haiku_4_5 | 5 | 5 | $0.027 |
| `fault-below_minimum/` | haiku_4_5, haiku_5_5 | 5 each | 10 | $0.036 |

Total live spend, all runs including smoke and one discarded run, from the ledger: **$0.168** of the $2.00 lab budget. Every call was made one at a time.

A first `timestamp_first` run was discarded. Its timestamp was set once per model rather than once per call, so the prefix matched across calls and the cache was read, which is not the fault. The code was fixed and the fault rerun. Its $0.010 stays in the ledger.

Token counts for each prompt shape are in `prompt_tokens.json`, from the free counting endpoint.

| Prompt shape | Haiku 4.5 | Haiku 5.5 | Sonnet 5.6 |
|---|---|---|---|
| Full playbook, total input | 5,014 | 6,566 | 6,614 |
| Short playbook, total input | 2,304 | 2,989 | 3,037 |

The full playbook's reference section is 4,545 tokens on Haiku 4.5, so it clears the 4,500-token requirement. The short playbook is 1,835 tokens in the reference section, about 2,000 as the lab requires.

## Table 1: the three models (healthy run)

| Model | Contracts | Accuracy | Cache hit rate | Median latency (s) | Slowest (s) | Cost per contract ($) | Cost per 1,000 contracts ($) | Errors |
|---|---|---|---|---|---|---|---|---|
| haiku_4_5 | 20 | 100.0% | 93.3% | 0.867 | 2.239 | 0.00116 | 1.16 | 0 |
| haiku_5_5 | 20 | 99.0% | 93.1% | 0.996 | 1.633 | 0.00019 | 0.19 | 0 |
| sonnet_5_6 | 20 | 100.0% | 93.1% | 1.155 | 1.43 | 0.00283 | 2.83 | 0 |

Cache hit rate is cache reads divided by all input tokens. The first call of each run writes the cache, so the hit rate is not 100%.

## Table 2: healthy against each fault

Cache-write and cache-read figures are averages per call. The healthy averages include the first call's write, which is why they are below the full write size. Cost is compared with the healthy run of the same model.

| Run | Model | Contracts | Cache-write tokens per call | Cache-read tokens per call | Cost per call ($) | Cost vs healthy, same model | Accuracy |
|---|---|---|---|---|---|---|---|
| healthy | haiku_4_5 | 20 | 246 | 4677 | 0.00116 | 1.00x | 100.0% |
| healthy | haiku_5_5 | 20 | 322 | 6112 | 0.00019 | 1.00x | 99.0% |
| healthy | sonnet_5_6 | 20 | 324 | 6158 | 0.00283 | 1.00x | 100.0% |
| fault-below_minimum | haiku_4_5 | 5 | 0 | 0 | 0.00261 | 2.25x | 100.0% |
| fault-below_minimum | haiku_5_5 | 5 | 571 | 2286 | 0.00022 | 1.18x | 100.0% |
| fault-no_breakpoint | haiku_4_5 | 5 | 0 | 0 | 0.00534 | 4.62x | 100.0% |
| fault-timestamp_first | haiku_4_5 | 5 | 4940 | 0 | 0.00660 | 5.71x | 100.0% |

## What the numbers show

**Each fault leaves a different token signature.**
- `timestamp_first`: every call writes about 4,940 cache tokens and reads none. The cache is never reused. Cost is 5.7 times the healthy run.
- `no_breakpoint`: no cache writes and no reads. Cost is 4.6 times the healthy run, which is the plain uncached price.
- `below_minimum` on Haiku 4.5: no writes and no reads. The total input is 2,304 tokens, below the 4,096-token minimum, so nothing is cached.
- `below_minimum` on Haiku 5.5: writes 2,857 tokens on the first call and reads them afterwards, because its minimum is 512 tokens.

The last two look the same on the cache counts alone, with zero writes and zero reads on Haiku 4.5. What tells them apart is the total input, which you see in the token counts before you look at the cache. Below 4,096 tokens, Haiku 4.5 cannot cache.

**A cache that is written every time costs more than no cache.** The timestamp fault pays the 1.25x write price on every call and never reads the cache back. It costs more per call than the no-breakpoint fault, which pays only the ordinary price. A cache breakpoint that never hits is worse than none.

**Haiku 5.5 uses about 31% more tokens for the same reference.** Its reference section is 5,974 tokens, against 4,545 for Haiku 4.5, which is a 31% increase. The lab measured it, rather than assuming the figure. Even so, at Haiku 5.5's price, a contract costs about one-sixth of what it costs on Haiku 4.5 ($0.00019 against $0.00116).

**Accuracy.** Haiku 4.5 and Sonnet 5.6 scored every field on all 20 contracts. Haiku 5.5 scored 99.0%. Its one miss was contract 4: it gave the risk level as medium, where the playbook's Rule 4 gives low. The notice is 90 days and the cap is USD 400,000, so neither Rule 2 nor Rule 3 applies. The answer was valid JSON, so this is a reasoning error, not a formatting one.

**Latency** was under 2.3 seconds for every call. The median is close across all three models, so latency does not separate them on this task. Latency numbers from a few calls are noisy.

## Limits

- One run of 20 contracts per model, so accuracy rests on 100 fields per model, and a single miss moves it by 1%.
- Fault results use 5 contracts each, and the averages are from a single run.
- Prices are from the pricing page as checked on 1 Jan 2027. Prompts over 100,000 tokens are not in this lab, so the higher tier does not apply.
- The Bedrock figures in the config are unverified, and this lab does not use Bedrock.
- The schema is about 350 to 470 tokens. The first Haiku 4.5 call wrote 4,923 cache tokens, against 4,571 for the instructions and playbook alone, so the schema appears to sit inside the cached prefix. The counts show this, but the lab does not test it directly.
