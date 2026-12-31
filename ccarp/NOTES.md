# Professional study notes

Each lab has a Tried / Broke / Exam rule section. Fill these in as each lab runs.

## Lab 1.1: surface and runtime

### Tried

- The same contract agent on Bedrock (Haiku 4.5, `us.` profile, us-east-2) and the Anthropic API, through a hand-written Messages loop and the Agent SDK.
- A residency guard that logs PASS or VIOLATION and never blocks, checked against a global-profile fault.
- A feature probe: one tiny request per feature per surface, recorded as supported, error, not_observed or not_tested.

### Broke

- Bedrock refused every call with a 404 until an Anthropic use-case form was approved on the account. The form appeared only in the legacy console. The approval reached the API about 20 minutes later, and two of four calls still failed on the first retry.
- The login sign-in needed `botocore[crt]`, which the first run did not report clearly.
- Bedrock rejects the web search tool type (400), and its batch API says it is not supported there.
- The Agent SDK's trace reported no tool calls and reused the desk's event name, so each run appeared twice. Both were fixed and rerun.
- The Agent SDK costs about 3.5 times the hand-written loop for the same work.

### Exam rule it shows

- Residency depends on routing, not on the provider name: the `us.` profile passes, the `global.` profile fails, and Anthropic's API fails unless `inference_geo` is set.
- Check each feature on each surface before relying on it. Documentation and the SDK's own parameter list disagreed, and web search failed on Bedrock in practice.
- An account-level gate can block a whole surface regardless of configuration. Check access before designing around a surface.

## Lab 2.1: tokens

### Tried

### Broke

### Exam rule it shows

## Lab 3.1: reliability

### Tried

### Broke

### Exam rule it shows

## Lab 3.2: retrieval

### Tried

### Broke

### Exam rule it shows

## Lab 4.1: evals

### Tried

### Broke

### Exam rule it shows

## Lab 4.2: root cause

### Tried

### Broke

### Exam rule it shows

## Lab 5.1: guardrails

### Tried

### Broke

### Exam rule it shows

## Lab 6.1: handoff

### Tried

### Broke

### Exam rule it shows

## Lab 7.1: packaging

### Tried

### Broke

### Exam rule it shows
