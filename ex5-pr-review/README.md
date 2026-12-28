# Exercise 5: Automated pull request review

A GitHub Actions workflow runs Claude Code on every pull request. It reads the diff, flags real problems, and posts each one as an inline comment. Re-runs after new commits don't repeat findings that are already posted.

Run it locally before opening a pull request: `python ex5-pr-review/run.py`. It uses the same rules and schema as the workflow and posts nothing.

## What it flags, and what it skips

The rules are in `REVIEW.md`, at the repo root, because the workflow reads them from there.

- **Flags:** bugs (wrong results, unhandled `None`, division by zero), security problems (hard-coded secrets, unchecked input in commands or file paths), and missing error handling around file, network, and API calls.
- **Skips:** style, naming, formatting, comments, anything a linter catches, and preferences.
- **Severity:** `high` for bugs that break normal behavior or expose data, `medium` for a likely bug or a missing error path, `low` for a minor risk.

`REVIEW.md` has two examples at each severity level. Those examples are the most useful thing to read if the review is too noisy or too quiet. Change the examples and the skip list, not the workflow.

## Files

| File | Where | Role |
|---|---|---|
| `.github/workflows/claude-review.yml` | root | The workflow. Runs on `pull_request`. |
| `REVIEW.md` | root | The review rules, read by the model as its instructions. |
| `review-schema.json` | root | The shape of a finding: `file`, `line`, `severity`, `issue`, `suggested_fix`, `detected_pattern`. |
| `.github/scripts/post_review.py` | `.github/scripts/` | Reads the findings, skips duplicates, posts comments. |
| `.github/scripts/test_post_review.py` | `.github/scripts/` | Offline tests for the posting logic. |
| `.claude/settings.json` | root | Deny rules: the review can't read `.env` or run `git push`. |
| `ex5-pr-review/run.py` | here | Local dry run. Prints findings, posts nothing. |

The files sit at the repo root because the workflow and the review rules expect them there. This folder holds the README and the local runner.

## How one pull request is reviewed

1. The workflow checks out the pull request's head commit.
2. It makes `pr.diff` from the base branch to the head.
3. `post_review.py previous` lists the findings already posted on this pull request, each with a fingerprint.
4. Claude Code reads the diff on stdin, with those findings in the prompt. It returns JSON that matches `review-schema.json`.
5. `post_review.py post` posts each new finding:
   - A finding on a line the diff changes or shows becomes an inline comment.
   - A finding on any other line becomes a PR-level comment, because GitHub only anchors inline comments to diff lines.
   - A finding whose fingerprint is already posted is skipped. This check reads both kinds of comment, inline and PR-level, so a finding posted as a PR-level comment isn't repeated either.

A fingerprint is the file, the `detected_pattern`, and the text of the flagged line. Whitespace doesn't change it, and neither does a line number that moves after a new commit. So a re-run doesn't repeat an issue unless the flagged line changed. Within one review, two findings on different lines with identical text both post, because the line number separates them.

## Setup

1. Add a repository secret named `ANTHROPIC_API_KEY`: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**. A key created only for CI is best.
2. Nothing else. The workflow uses the automatic `GITHUB_TOKEN` to post comments, which needs the `pull-requests: write` permission the workflow already sets.

Forked pull requests are skipped. GitHub doesn't give forks the repository's secrets, so the job would fail.

## Limits and cost

- **Budget:** each review is capped at $0.50 with `--max-budget-usd`. Recent local dry runs cost between $0.01 and $0.05, depending on the diff size.
- **Turns:** the workflow and `run.py` pass `--max-turns 4`. The installed CLI accepts the flag even though its `--help` text doesn't list it. The budget is the second limit on the run.
- **Version:** the workflow pins Claude Code to `2.1.183`, the version installed here. If the install step fails, the pin is the first thing to check.
- **Output location:** the posting script accepts the structured result in either of the places Claude Code may put it. The first live run will show which one is used.
- **Judgment:** the model decides what counts as a bug. Skipped style and naming follow from `REVIEW.md`, not from a check in code.

## Testing

Offline tests for the posting logic:

    python -m pytest .github/scripts -q

These cover the diff line mapping (including added lines that look like file headers), the fingerprints, the post plan, and dedupe against both kinds of comment.

The local dry run needs the `claude` command and a valid key in `.env`:

    python ex5-pr-review/run.py --base HEAD~1

What has **not** been tested yet: the workflow on a real pull request. The planned test is a pull request with one deliberate bug (an unchecked empty list) and one style nit. The bug should be flagged, the nit should not, and a second commit that fixes the bug should add no duplicate comment. Opening that pull request creates real comments, so run it only when you're ready.
