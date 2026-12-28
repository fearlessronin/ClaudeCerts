---
name: repo-summary
description: Summarize one exercise folder in this repo: its purpose, its files, its entry point, and how to run it. Use when asked for an overview of an exercise.
argument-hint: "<exercise-folder>"
context: fork
allowed-tools: Read, Grep, Glob
---

Summarize the exercise folder named in the argument: $ARGUMENTS

If no folder is given, list the exercise folders at the repo root and ask which one.

Read the folder's README.md first, then list its Python files. Report:

1. Purpose, in two sentences.
2. The main files and what each one does (one line each).
3. The entry point (`run.py`) and the command to run it.
4. The command to run its tests.

Do not edit anything. Do not read `.env` or any file named `.env.*`.
