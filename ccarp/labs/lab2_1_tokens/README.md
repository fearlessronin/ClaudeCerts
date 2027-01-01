# Lab 2.1: token economics

Exam domain 2 (Claude Models, Prompting, and Context Engineering, 13%). The exam gives a workload, a budget and a quality bar, and asks which model to use, what fills the context, and where the cache breakpoint goes. This lab measures all three on one contract-review task. Then it breaks caching three ways that return no error, so you can spot each one from the token counts.

The tool for this lab is [token_meter](../../apps/token_meter/README.md).

## Steps

1. **Check the models** in `ccarp/config.yaml` (the `models:` block): `haiku_4_5`, `haiku_5_5` and `sonnet_5_6`, with their IDs, prices, cache minimums and effort.
2. **Smoke test.** `--smoke` makes one tiny call per model. A failed model is shown and the others still run.
3. **Count the prompt.** `--count` uses the free counting endpoint and writes `fixtures/prompt_tokens.json`.
4. **Healthy run.** `--live` reviews all 20 contracts on each model, one call at a time.
5. **Faults.** Run each fault on 5 contracts. Each fault writes its own `fixtures/fault-<name>/` folder.
6. **Report.** `--report` builds the two tables in `fixtures/tables.md` from the saved results.
7. **Write the summary.** `fixtures/summary.md` holds the tables and what they show.

## Commands

```
python -m ccarp.labs.lab2_1_tokens.run                                    # offline plan, no model call
python -m ccarp.labs.lab2_1_tokens.run --smoke                            # one tiny call per model
python -m ccarp.labs.lab2_1_tokens.run --count                            # count prompt tokens (free)
python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 haiku_5_5 sonnet_5_6
python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 --fault timestamp_first --contracts 5
python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 --fault no_breakpoint --contracts 5
python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 haiku_5_5 --fault below_minimum --contracts 5
python -m ccarp.labs.lab2_1_tokens.run --report
python -m pytest -q ccarp/labs/lab2_1_tokens ccarp/apps/token_meter
```

`--label NAME` writes a run to `fixtures/NAME/` instead of the default folder. Use it for any experiment, so the healthy results are kept.

A live run with `--fault` replaces that fault's folder, so run each model set for a fault in one command.

## The data (synthetic)

- `data/playbook.md`: the contract review playbook, about 4,550 tokens in the reference section on Haiku 4.5.
- `data/playbook_short.md`: the same rules in short form, about 1,850 tokens. Used by the `below_minimum` fault.
- `data/contracts/contract_01.txt` to `contract_20.txt`: twenty short contracts for an invented company.
- `data/answer_key.json`: the expected answer for each contract.
- `data/make_data.py`: writes the contracts and the key from one list of rows, so they always match. The risk levels come from `rules.py`, the same code the playbook rules are written in.

Re-create the data with `python -m ccarp.labs.lab2_1_tokens.data.make_data`.

## Scoring

Each answer has five fields, scored against the key:

- **counterparty:** exact, after lower-casing, removing punctuation and collapsing spaces.
- **effective_date:** exact ISO date. A null must match a null.
- **notice_days:** the notice period in days, read from the `termination_clause` text by the playbook's conversions (`rules.parse_notice_days`). The model's number field is not used.
- **liability_cap:** exact number. A null must match a null.
- **risk_level:** exact: low, medium or high.

Accuracy is the share of fields correct across all contracts. An answer that is not one JSON object, or a stop reason other than `end_turn`, scores zero on every field.

The risk rules, in order: no cap or unlimited liability is high; a cap of 1,000,000 or more is high; a missing notice or a notice of 30 days or fewer is medium; otherwise low.

## The three faults

Each fault changes the prompt and returns no error.

- **timestamp_first:** a changing timestamp at the top of the instructions. The prefix changes on every call, so the cache is never reused. The timestamp is set for each call.
- **no_breakpoint:** no cache breakpoint at all, so nothing is cached.
- **below_minimum:** the short playbook (about 1,850 tokens). Haiku 4.5 caches nothing below 4,096 tokens. Haiku 5.5 caches from 512 tokens.

## Budget

The lab budget is $2.00, across all runs. The ledger of spend is in `runs/ledger.jsonl`, which is gitignored.

Before each call, the run estimates its cost from the full prompt counted as uncached input, plus 400 output tokens. If the ledger plus that estimate would pass the budget, the run stops before the call. The estimate is high, so the real spend is usually lower.

## Evidence (committed)

- `fixtures/prompt_tokens.json`: prompt token counts per model and prompt shape.
- `fixtures/healthy/results.jsonl`: every healthy call.
- `fixtures/fault-timestamp_first/`, `fixtures/fault-no_breakpoint/`, `fixtures/fault-below_minimum/`: one results file per fault.
- `fixtures/tables.md`: the two tables.
- `fixtures/summary.md`: what the runs show and their limits.

The results hold model text and token counts. Check them for keys, account IDs or ARNs before committing. The data is synthetic.

## Done when

- [x] Offline tests pass: `python -m pytest -q ccarp`.
- [x] Smoke test makes one call per model, or shows each error.
- [x] `fixtures/prompt_tokens.json` shows the full playbook at 4,500 or more tokens on Haiku 4.5.
- [x] Healthy run completes all 20 contracts on all three models.
- [x] Each fault has a results file with cache-write and cache-read tokens per call.
- [x] `fixtures/summary.md` has both tables and reports what was measured.
- [x] Total spend is under the $2.00 lab budget.

## Left for me

These are decisions for you. They are not filled in.

**1. Choose a model.** Fill in this table from `fixtures/summary.md`. Make the decision yourself.

| Model | Meets accuracy 95% | Slowest call under 5 seconds | Cost per 1,000 calls under $5 | Why I reject it or pick it |
|---|---|---|---|---|
| haiku_4_5 | | | | |
| haiku_5_5 | | | | |
| sonnet_5_6 | | | | |

**2. Move the cache breakpoint.** Predict the token counts first, then run this. The breakpoint is set in `faults.py`, in `build_prompt`: the last `return` line, which currently ends with `"reference"`. Change that string to `"instructions"`. Then run five contracts under a new label, so the healthy results are kept:

```
python -m ccarp.labs.lab2_1_tokens.run --live --model haiku_4_5 --contracts 5 --label breakpoint-instructions
```

Change the line back afterwards, or the healthy runs will be different.

**3. The Lab 2.1 section of `ccarp/NOTES.md`.** Left empty this time.
