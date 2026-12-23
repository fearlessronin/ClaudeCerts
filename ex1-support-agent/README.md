# ex1: Support agent (Multi-Tool Agent with Escalation Logic)

## Objective

Practice designing an agentic loop with tool integration, structured error handling, and escalation patterns.

## Steps

1. Define 3-4 tools with detailed descriptions that clearly differentiate each tool's purpose, expected inputs, and boundary conditions. Include at least two tools with similar functionality that require careful description to avoid selection confusion.
2. Implement an agentic loop that checks `stop_reason` to determine whether to continue tool execution or present the final response. Handle both `"tool_use"` and `"end_turn"` stop reasons correctly.
3. Add structured error responses to your tools: include `errorCategory` (transient / validation / permission), an `isRetryable` boolean, and human-readable descriptions. Test that the agent handles each error type appropriately (retrying transient errors, explaining business errors to the user).
4. Implement a programmatic hook that intercepts tool calls to enforce a business rule (e.g., blocking operations above a threshold amount), redirecting to an escalation workflow when triggered.
5. Test with multi-concern messages (e.g., requests involving multiple issues) and verify the agent decomposes the request, handles each concern, and synthesizes a unified response.

## Rules enforced in code

These live in `tools.py` and `hooks.py`, not in prompts or descriptions:

- **Verify first:** a refund needs a verified customer. `verify_customer` verifies on an exact email match only. A name never verifies; it returns a count of matches and no emails.
- **Search needs verification:** `search_orders` is blocked with a `permission` error until a customer is verified, and it only accepts the verified email as `customer_email`.
- **Ownership:** a refund on an order that belongs to another customer is blocked with a `permission` error.
- **Status:** a refund on an order that isn't delivered returns a `business` error and is not retried.
- **Limit:** a refund over $100 is redirected to `escalate_to_human`, with a full handoff (reason, customer email, issue, root cause, amount, recommended action).

Blocked calls never run the handler. The structured error goes back to Claude as a `tool_result` with `is_error: true`.

## Files

- `tools.py`: tool schemas (step 1), structured errors, customer and order data, handlers
- `hooks.py`: pre-tool guard for refunds: verification, ownership, and the limit (step 4)
- `agent.py`: the loop on `stop_reason` (step 2), retries for transient errors (step 3), session state
- `prompts.py`: the system prompt with escalation criteria and examples
- `test_tools.py`, `test_agent.py`, `test_prompts.py`: offline tests (no API key needed), covering all five steps
- `run.py`: live run against the API, with scenarios `owner`, `human`, `ambiguous`, and `multi` (step 5)

## Run

Offline tests:

```
python -m pytest ex1-support-agent
```

Live run (needs `.env` with `ANTHROPIC_API_KEY`). Pass a scenario name, or omit it for `multi`:

```
python ex1-support-agent/run.py owner       # Ana tries to refund Ben's order: must be blocked
python ex1-support-agent/run.py human       # asks for a person: must escalate right away
python ex1-support-agent/run.py ambiguous   # "Sam Ortiz" matches two customers: must ask for an email
python ex1-support-agent/run.py multi       # several issues in one message
```

Live output varies from run to run, because Claude decides which tools to call. The offline tests are the deterministic check.
