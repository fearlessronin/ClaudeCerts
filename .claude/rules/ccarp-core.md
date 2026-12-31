---
paths:
  - "ccarp/core/**"
---

# Core library rules

- Core never reads a fault setting: no `--fault` flag, no `FAULT` variable, no fault entry in config.
- Core never imports from `ccarp.labs` or `ccarp.apps`.
