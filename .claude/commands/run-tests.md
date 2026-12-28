---
description: Run the offline tests for one exercise folder, or for the whole repo
argument-hint: "[folder]"
allowed-tools: Bash(python -m pytest:*)
---

Run the tests. If `$ARGUMENTS` is empty, run the whole repo. Otherwise run only that folder.

Command: `python -m pytest $ARGUMENTS -q`

Report the final pass or fail count. If anything fails, show the failing test names and the first error line for each. Do not change any code.
