---
paths:
  - "**/test_*.py"
---

# Testing conventions

- Test files are named `test_*.py`, placed next to the code they cover.
- Tests never call the live Anthropic API. Mock the client.
- Use pytest with plain `assert` and descriptive test names.
- Tests must run offline, without a `.env` file.
