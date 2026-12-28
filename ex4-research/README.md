# ex4: Research (multi-agent coordinator with subagents)

Section 8 of the Claude Certified Architect exam guide. A coordinator delegates research to subagents, passes context explicitly, validates and verifies their output, and reports conflicts and gaps.

## Status

- Offline tests: 62 passing, no API key needed.
- Live runs (Haiku): default, `--full`, and sequential all run to completion. The default run passed the report check in its latest runs; one earlier run in each mode did not (details below).
- Costs (Haiku): default about $0.013 to $0.018 per run; `--full` about $0.023; sequential about $0.015 to $0.019. Sonnet default: $0.23 (one run).

## How the controls work

| Control | How it is enforced |
|---|---|
| Coordinator has no corpus tools | The corpus is a stdio MCP server that only searcher and analyst subagents start. The coordinator has no MCP servers. |
| Searcher limits | In code, in the corpus server: at most 6 searches per searcher process, and the same query text at most twice. |
| Budget and turns | SDK `max_budget_usd` (default $0.50 per run) and `max_turns`; per-subagent turn limits. |
| Citations exist | Every `source_url` must be in the corpus. A finding whose quote isn't in its source is rejected and logged. |
| Report cites only the corpus | The report checker fails if any URL in the report is not in the corpus. |
| Lost output is disclosed | Rejected findings, validation errors, and repairs are counted in a "Run notes" section at the end of every report. |
| Fallback subagents are flagged | An Agent call with a type other than searcher, analyst, or synthesizer is a report problem. |
| Sequential mode | Prompt only, plus a report problem if one message contains more than one subagent call. |

## Files

- `corpus_server.py`: the corpus tools as a stdio MCP server, with the search limits.
- `smoke.py`: Step 0. One query through the Agent SDK ("say ok").
- `corpus/`: 10 fictional JSON documents. Their URLs use `example.com`, and the statistics are invented. The musician statistic conflicts on purpose: 35% (2025 survey) vs 60% (2026 report).
- `sources.py`: search and read over the corpus. Any query containing "film" fails with a transient error.
- `sdk_tools.py`: tool names and descriptions used in permission and agent definitions.
- `schemas.py`: pydantic models for findings and subagent results.
- `agents.py`: searcher, analyst, and synthesizer definitions and the coordinator's goals.
- `research.py`: runs the coordinator; logs calls, tool calls, and results; repairs known output shapes; verifies findings against the corpus; records cost and timing.
- `report_check.py`: checks the report: headings, the conflict, the film gap, a URL on every claim, and corpus-only URLs.
- `run.py`: the entry point.
- `fixtures/music-film-haiku/`: one recorded passing run, replayed by the offline tests.
- Tests: `test_corpus.py`, `test_schemas.py`, `test_report_check.py`, `test_scope.py`, `test_replay.py`, `test_parsing.py`, `test_corpus_server.py`, `test_citations.py`.

## Run

Offline tests:

```
python -m pytest ex4-research
```

Smoke test (needs `.env` with `ANTHROPIC_API_KEY`):

```
python ex4-research/smoke.py
```

Live runs (each spends credits):

```
python ex4-research/run.py                       # parallel, music + film (default)
python ex4-research/run.py --mode sequential     # one subagent per turn
python ex4-research/run.py --full                # all four sectors
python ex4-research/run.py --model claude-sonnet-5-5 --max-budget-usd 2
```

Each run writes to `ex4-research/runs/<timestamp>/`:
- `calls.jsonl`: the input prompt each subagent received, with its `message_id`
- `tool_calls.jsonl`: each corpus tool call and result, tagged with the subagent that made it
- `results.jsonl`: each subagent's raw output, validated result, repairs, and rejected findings, or a `validation_error` record
- `report.md`: the report, ending with a "Run notes" section

Each run appends one line to `runs/timing.csv`: mode, model, sectors, outcome, cost, wall time, Agent calls, the largest number of Agent calls in one message, validation errors, and report problems.

`runs/` is gitignored, because the logs contain prompts and model output.

## Timing (final code, Haiku, default scope)

| Mode | Runs (seconds) | Mean |
|---|---|---|
| parallel | 88.0, 65.7, 76.0 | 76.6 |
| sequential | 85.0, 84.4, 106.0 | 91.8 |

Parallel was about 15 seconds faster on average, but the runs overlap: sequential's fastest run (84.4) is close to parallel's slowest (88.0). Three runs per mode is too few to call this a reliable difference. Earlier measurements on older code showed no clear gap. The `--full` timing hasn't been measured.

## Known limits

- **Coordinator restriction** is enforced by architecture: the coordinator never starts the corpus server, so it can't call those tools.
- **Sequential mode** depends on the prompt. One run in the timing set sent two searcher calls in one message. The run is flagged, but the mode isn't enforced.
- **Uncited bullets are removed after synthesis.** `drop_uncited_bullets` in `report_check.py` deletes any findings bullet with no source URL and counts it in the run notes. A section left empty gets "None.". Coverage gaps are not touched, so a Coverage gaps bullet can still lack a URL.
- **Unverified findings are removed before the synthesizer sees them.** A `PostToolUse` hook (`output_filter.py`) rewrites each analyst's Agent result to drop findings that fail verification, and the run notes count the rewrites. The hook is covered by offline tests. The live run that added it had no rejected findings, so the live path has not been exercised yet. Whether the SDK applies the replacement to Agent results is unconfirmed until a live run has a rejection to remove.
- **The corpus is fictional**, and the report checker is written for this corpus's conflict.
- **The exam's name for the subagent tool is "Task."** The bundled CLI calls it "Agent," and the code uses that name.

## Things to check in the logs

- **Batching:** `max_calls_in_one_message` should match the number of sectors in parallel mode.
- **Tool use:** `tool_calls.jsonl` should contain only `searcher` and `analyst` entries.
- **Retry:** a film query fails once with a transient error, then appears once more with the same text.
- **Citations:** `Run notes` should show the rejected findings, if any, and the report checker should report no URL outside the corpus.
- **Fallbacks:** a subagent type other than searcher, analyst, or synthesizer is listed in the report problems.
