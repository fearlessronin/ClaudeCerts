# token_meter

A small tool for one question: for a prompt that repeats, where should the cache breakpoint go, and is caching worth it at this call rate?

It has two parts:

- **The meter** (`meter.py`): builds a prompt in a fixed order, places one cache breakpoint, and records each call's input, output, cache-write and cache-read tokens, latency and cost. The lab uses it to measure real calls.
- **The calculator** (`calc.py`, run with `--project`): works offline. It compares no cache, a 5-minute cache and a 1-hour cache for a given call rate.

## Prompt order

1. Instructions (stable)
2. Reference document, such as a playbook (stable). The breakpoint normally sits here.
3. Output schema (stable)
4. The item, such as one contract (changes every call; never cached)

Stable content comes before changing content, so the cached prefix is as long as possible.

## Commands

```
python -m ccarp.apps.token_meter.run --project --model haiku_4_5 --prefix-tokens 4600 --suffix-tokens 300 --output-tokens 200 --calls-per-hour 60
python -m ccarp.apps.token_meter.run --project --model haiku_4_5 --calls-per-hour 1
python -m ccarp.apps.token_meter.run --project --model sonnet_5_6 --calls-per-hour 60
python -m pytest -q ccarp/apps/token_meter
```

`--model` takes a name from the `models:` block in `config.yaml`: `haiku_4_5`, `haiku_5_5` or `sonnet_5_6`.

## The formula

Let P be the cacheable prefix in tokens, S the uncached suffix, O the output, N the calls per hour, and s = 3600 / N the gap between calls in seconds. Prices are per token; write and read prices are per million tokens.

- **No cache:** cost per hour = N × [(P + S) × input + O × output] / 1,000,000
- **Cache (5-minute or 1-hour TTL, T seconds):**
  - If s ≤ T, the cache stays warm. Hits refresh the TTL, so there is 1 write and N − 1 reads per hour.
  - If s > T, the cache expires between calls. Every call writes, with 0 reads.
  - Cost per hour = [writes × (P × write + S × input + O × output) + reads × (P × read + S × input + O × output)] / 1,000,000
- **Write prices:** 5-minute = the `cache_write` field in `config.yaml`. 1-hour = 2 × base input.

Caching costs more than it saves when the writes outweigh the reads. At one call an hour with a 5-minute TTL, every call writes, so the write premium is paid with no reads to earn it back. The calculator prints this case.

## How it works (in my words)

