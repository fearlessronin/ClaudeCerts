# ex4: Research (multi-agent coordinator with subagents)

Section 8 of the Claude Certified Architect exam guide. Build a research coordinator that
delegates to subagents, passes context explicitly, validates their output, and reports
conflicts and gaps honestly.

## Status

- Offline tests: 48 passing (no API key needed).
- Live runs: parallel, sequential, and `--full` all pass the report check on the current code.
- Costs: the default run costs about $0.02 with Haiku; `--full` about $0.03.
- Coordinator restriction: the coordinator has no corpus tools in its prompt or options, but it can see the same tools as subagents. This is enforced by logging, not by blocking: any corpus call the coordinator makes appears as `coordinator` in `tool_calls.jsonl` and is flagged in the report problems. Blocking the tool names stopped the subagents too, so that approach didn't work with this SDK version.
- Searcher limit: each searcher makes at most 6 search calls, and a failed query is retried once with the same query. The prompt asks for this; the logs show it, but the model does not always follow it exactly.

## Files

- `smoke.py`: Step 0. One query through the Agent SDK ("say ok").
- `corpus/`: 10 fictional JSON documents on AI and creative industries. Their URLs use `example.com`, and the statistics are invented for practice. The musician statistic conflicts on purpose: 35% in a 2025 survey vs 60% in a 2026 report.
- `sources.py`: search and read over the corpus. Any query containing "film" fails with a structured transient error, so the film sector always fails.
- `sdk_tools.py`: search and read as in-process SDK tools (`mcp__corpus__search_sources`, `mcp__corpus__read_source`).
- `schemas.py`: pydantic models for findings and subagent results. A finding without `source_url` is rejected, and so is a `failed` result without error context. Invalid output is logged, not dropped.
- `agents.py`: searcher, analyst, and synthesizer definitions, and the coordinator's goals. The subagent tool is named `Agent` in the bundled CLI (2.1.353); the exam guide calls it `Task`.
- `research.py`: runs the coordinator. Logs every subagent call, corpus tool call, and result; validates output; and records cost and timing. Also repairs three known output shapes (a status synonym, a missing status, and a list-valued `attempted_query`), and logs each repair.
- `report_check.py`: checks a finished report. Needs both conflicting values, sources, and dates under "Contested findings", a "Coverage gaps" section naming film, and a source URL on every claim.
- `run.py`: the entry point.
- `fixtures/music-film-haiku/`: one recorded live run (calls, results, report), replayed by the offline tests.
- `test_corpus.py`, `test_schemas.py`, `test_report_check.py`, `test_scope.py`, `test_replay.py`, `test_parsing.py`: offline tests.

## Run

Offline tests:

```
python -m pytest ex4-research
```

Step 0 smoke test (needs `.env` with `ANTHROPIC_API_KEY`):

```
python ex4-research/smoke.py
```

Live research runs. Each one spends API credits.

```
python ex4-research/run.py                       # parallel, music + film (default)
python ex4-research/run.py --mode sequential     # one subagent per turn
python ex4-research/run.py --full                # all four sectors
python ex4-research/run.py --model claude-sonnet-5-5 --max-budget-usd 2
```

Defaults and limits:
- Model: `claude-haiku-5-5`. Override with `--model` or `RESEARCH_MODEL` in `.env`.
- Budget: `--max-budget-usd` (default $0.50), passed to the SDK's `max_budget_usd`. The run stops when it's reached.
- Turns: `--max-turns` (default 20) for the coordinator, passed to `max_turns`. Each subagent has its own limit: searcher 8, analyst 8, synthesizer 2.

Each run writes to `ex4-research/runs/<timestamp>/`:
- `calls.jsonl`: the input prompt each subagent received, with its `message_id`
- `tool_calls.jsonl`: each corpus tool call and its result, tagged with the subagent that made it (`coordinator` if none)
- `results.jsonl`: each subagent's raw output and validated result, or a `validation_error` record. Validated results list any repairs in `normalized`.
- `report.md`: the final report

Each run also appends a line to `ex4-research/runs/timing.csv`: mode, model, sectors, outcome, cost, wall time, Agent calls, the largest number of Agent calls in one API message, validation errors, and report problems.

`runs/` is gitignored, because the logs contain prompts and model output.

## Timing: parallel vs sequential

Default scope (music and film), Haiku, current code. Wall time from `runs/timing.csv`:

| Mode | Runs (seconds) | Mean | Median | Cost per run |
|---|---|---|---|---|
| parallel | 90.0, 95.4, 75.7 | 87.0 | 90.0 | $0.018 to $0.023 |
| sequential | 106.8, 87.9, 73.2 | 89.3 | 87.9 | $0.014 to $0.021 |

On these runs parallel was not measurably faster. The spread within each mode (about 30 seconds) is larger than the gap between the means. Batching is confirmed (2 searchers in one message in parallel mode, 1 per message in sequential), so the lack of speedup comes from elsewhere: the synthesizer and the analyst run one after another in both modes, and they take most of the time. Parallelism only helps with the searcher step. Testing with more sectors (`--full`) would show a clearer gap, but that wasn't measured.

## Things to check in the logs

- **Batching:** in parallel mode, `max_calls_in_one_message` should match the number of sectors (2 by default, 4 with `--full`). It's counted by `message_id`.
- **Context passing:** each analyst prompt should contain URLs, and the synthesizer prompt should contain the findings JSON. `test_replay.py` checks this on the recorded run.
- **Tool use:** `tool_calls.jsonl` should show only `searcher` and `analyst` entries. A `coordinator` entry means the coordinator used a corpus tool.
- **Retry:** a film query should fail once with a transient error, then appear once more with the same query text.
- **Fallbacks:** a subagent type other than searcher, analyst, or synthesizer is flagged in the report problems.
- **Validation:** `validation_error` records mean a subagent returned output that didn't match the schema. They are logged, not dropped.
- **Source attribution:** every claim should carry its own URL. The report check fails if any claim lacks one.
