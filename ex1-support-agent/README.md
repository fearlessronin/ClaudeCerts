# ex1: Support agent (Multi-Tool Agent with Escalation Logic)

## Objective

Practice designing an agentic loop with tool integration, structured error handling, and escalation patterns.

## Steps

1. Define 3-4 tools with detailed descriptions that clearly differentiate each tool's purpose, expected inputs, and boundary conditions. Include at least two tools with similar functionality that require careful description to avoid selection confusion.
2. Implement an agentic loop that checks `stop_reason` to determine whether to continue tool execution or present the final response. Handle both `"tool_use"` and `"end_turn"` stop reasons correctly.
3. Add structured error responses to your tools: include `errorCategory` (transient / validation / permission), an `isRetryable` boolean, and human-readable descriptions. Test that the agent handles each error type appropriately (retrying transient errors, explaining business errors to the user).
4. Implement a programmatic hook that intercepts tool calls to enforce a business rule (e.g., blocking operations above a threshold amount), redirecting to an escalation workflow when triggered.
5. Test with multi-concern messages (e.g., requests involving multiple issues) and verify the agent decomposes the request, handles each concern, and synthesizes a unified response.

## Files

- `tools.py`: tool schemas (step 1), structured errors (step 3), handlers
- `agent.py`: the loop on `stop_reason` (step 2), plus retries for transient errors (step 3)
- `hooks.py`: the refund-limit hook (step 4)
- `test_tools.py`, `test_agent.py`: offline tests for all five steps (no API key needed)
- `run.py`: runs the real API with a multi-concern message (step 5)

## Run

Offline tests:

```
python -m pytest ex1-support-agent
```

Live run (needs `.env` with `ANTHROPIC_API_KEY`):

```
python ex1-support-agent/run.py
```
