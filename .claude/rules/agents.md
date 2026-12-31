---
paths:
  - "ex1-support-agent/**"
  - "ex4-research/**"
  - "ccarp/core/**"
  - "ccarp/apps/**"
---

# Agent loop rules

- Branch on `response.stop_reason` (for example `"tool_use"` or `"end_turn"`), never on the text content of the response.
- Always include a max-iterations guard so the loop cannot run forever.
