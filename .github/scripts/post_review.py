"""Posts Claude review findings as inline pull request comments, without duplicates.

Two subcommands, both run by the review workflow:
  previous            print the findings already posted on this PR (JSON), so the review prompt can skip them
  post REVIEW.json    post the findings in REVIEW.json, skipping any already posted

Each comment carries a hidden fingerprint: file + detected_pattern + the text of the flagged line.
The fingerprint survives new commits that move the line, so a re-run does not repeat a finding.

Needs GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_EVENT_PATH (set by Actions). No third-party packages.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any, Callable

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
MARKER = re.compile(r"<!-- claude-review:fp=([0-9a-f]{16}) -->")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
SUMMARY_HEADER = re.compile(r"^`([^`]+)` line (\d+)")
SEVERITIES = ("low", "medium", "high")


def fingerprint(file: str, pattern: str, line_text: str) -> str:
    normalized = " ".join(line_text.split())
    return hashlib.sha256(f"{file}|{pattern}|{normalized}".encode("utf-8")).hexdigest()[:16]


def marker_of(body: str) -> str | None:
    match = MARKER.search(body or "")
    return match.group(1) if match else None


def _count(value: str | None) -> int:
    """A hunk header leaves out the count when it is 1."""
    return 1 if value is None else int(value)


def parse_diff_lines(diff_text: str) -> dict[str, set[int]]:
    """Map each file to the new-side line numbers the diff shows (added or unchanged lines in a hunk).
    GitHub accepts an inline comment only on these lines.

    The @@ header says how many old and new lines follow it. Inside a hunk, every line is counted
    by its first character, so content such as '+++ b/x' or '--- y' is a changed line, not a file header.
    Only outside a hunk are 'diff --git', '+++ ' and '@@' read as structure."""
    lines: dict[str, set[int]] = {}
    current: str | None = None
    new_line = 0
    old_left = 0  # old-side lines the current hunk still owes
    new_left = 0  # new-side lines the current hunk still owes
    for raw in diff_text.splitlines():
        if old_left or new_left:
            if raw.startswith("\\"):
                continue  # "\ No newline at end of file" does not count
            kind = "add" if raw.startswith("+") else "remove" if raw.startswith("-") else "context"
            if kind != "remove":
                if current is not None:
                    lines[current].add(new_line)
                new_line += 1
                new_left -= 1
            if kind != "add":
                old_left -= 1
        elif raw.startswith("diff --git"):
            current = None
        elif raw.startswith("+++ "):
            path = raw[4:].strip()
            current = path[2:] if path.startswith("b/") else None
            if current is not None:
                lines.setdefault(current, set())
        elif raw.startswith("@@"):
            match = HUNK.match(raw)
            if match:
                old_left = _count(match.group(2))
                new_line = int(match.group(3))
                new_left = _count(match.group(4))
    return lines


def parse_findings(envelope: dict[str, Any]) -> list[dict[str, Any]]:
    """Accept the structured output in either place Claude Code may put it: a field, or JSON text in 'result'."""
    if isinstance(envelope.get("structured_output"), dict):
        return list(envelope["structured_output"].get("findings", []))
    result = envelope.get("result")
    if isinstance(result, str):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", result.strip())
        data = json.loads(text)
        return list(data.get("findings", []))
    if isinstance(envelope.get("findings"), list):
        return list(envelope["findings"])
    raise ValueError("review output has no findings: expected 'structured_output', 'result' or 'findings'")


def valid_finding(finding: dict[str, Any]) -> bool:
    return (
        isinstance(finding.get("file"), str)
        and isinstance(finding.get("line"), int)
        and finding.get("severity") in SEVERITIES
        and isinstance(finding.get("issue"), str)
        and isinstance(finding.get("suggested_fix"), str)
        and isinstance(finding.get("detected_pattern"), str)
    )


def plan_posts(
    findings: list[dict[str, Any]],
    already_posted: set[str],
    diff_lines: dict[str, set[int]],
    read_line: Callable[[str, int], str],
) -> list[tuple[str, dict[str, Any], str]]:
    """Decide what to do with each finding, without calling the API.
    Returns (action, finding, fingerprint) where action is 'inline', 'summary', or 'skip'."""
    plan = []
    seen: set[tuple[str, int]] = set()
    for finding in findings:
        if not valid_finding(finding):
            continue
        fp = fingerprint(finding["file"], finding["detected_pattern"], read_line(finding["file"], finding["line"]))
        # Across runs, the text fingerprint identifies a finding. Within one run, two findings on
        # identical-text lines are different findings, so the line number is part of that key.
        if fp in already_posted or (fp, finding["line"]) in seen:
            plan.append(("skip", finding, fp))
            continue
        seen.add((fp, finding["line"]))
        on_diff = finding["line"] in diff_lines.get(finding["file"], set())
        plan.append(("inline" if on_diff else "summary", finding, fp))
    return plan


def comment_body(finding: dict[str, Any], fp: str) -> str:
    return (
        f"**Claude review ({finding['severity']}): `{finding['detected_pattern']}`**\n\n"
        f"{finding['issue']}\n\n"
        f"Suggested fix: {finding['suggested_fix']}\n\n"
        f"<!-- claude-review:fp={fp} -->"
    )


def read_line_from_checkout(path: str, line: int) -> str:
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return lines[line - 1] if 0 < line <= len(lines) else ""


# --- GitHub API ---

def api(method: str, path: str, token: str, body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(f"{API}{path}", data=data, method=method)
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode("utf-8")
    return json.loads(text) if text else None


def _list_all(token: str, path: str) -> list[dict[str, Any]]:
    comments: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = api("GET", f"{path}?per_page=100&page={page}", token)
        comments += batch
        if len(batch) < 100:
            return comments
        page += 1


def list_review_comments(token: str, repo: str, pr: int) -> list[dict[str, Any]]:
    """Inline comments on diff lines."""
    return _list_all(token, f"/repos/{repo}/pulls/{pr}/comments")


def list_summary_comments(token: str, repo: str, pr: int) -> list[dict[str, Any]]:
    """PR-level comments. Findings on lines outside the diff are posted here, so they must be read too."""
    return _list_all(token, f"/repos/{repo}/issues/{pr}/comments")


def posted_markers(comments: list[dict[str, Any]]) -> set[str]:
    return {fp for fp in (marker_of(c.get("body", "")) for c in comments) if fp}


def previous_entry(comment: dict[str, Any]) -> dict[str, Any] | None:
    """Describe one earlier finding for the review prompt. Inline comments carry a path and line;
    PR-level comments carry them in the first line of the body."""
    fp = marker_of(comment.get("body", ""))
    if not fp:
        return None
    if "path" in comment:
        file, line = comment.get("path"), comment.get("line") or comment.get("original_line")
    else:
        header = SUMMARY_HEADER.match(comment.get("body", ""))
        file, line = (header.group(1), int(header.group(2))) if header else (None, None)
    return {
        "file": file,
        "line": line,
        "fingerprint": fp,
        "summary": comment["body"].split("\n\n")[0][:200],
    }


def pr_context() -> tuple[str, int, str]:
    repo = os.environ["GITHUB_REPOSITORY"]
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as fh:
        event = json.load(fh)
    pr = event["pull_request"]
    return repo, int(pr["number"]), pr["head"]["sha"]


def cmd_previous() -> int:
    token = os.environ["GITHUB_TOKEN"]
    repo, pr, _sha = pr_context()
    comments = list_review_comments(token, repo, pr) + list_summary_comments(token, repo, pr)
    posted = [entry for entry in (previous_entry(c) for c in comments) if entry]
    print(json.dumps({"previous_findings": posted}, indent=2))
    return 0


def cmd_post(review_path: str, diff_path: str) -> int:
    token = os.environ["GITHUB_TOKEN"]
    repo, pr, sha = pr_context()
    envelope = json.loads(Path(review_path).read_text(encoding="utf-8"))
    findings = parse_findings(envelope)
    diff_lines = parse_diff_lines(Path(diff_path).read_text(encoding="utf-8"))
    comments = list_review_comments(token, repo, pr) + list_summary_comments(token, repo, pr)
    plan = plan_posts(findings, posted_markers(comments), diff_lines, read_line_from_checkout)

    failures = 0
    for action, finding, fp in plan:
        if action == "skip":
            print(f"skip (already posted): {finding.get('file')}:{finding.get('line')} {finding.get('detected_pattern')}")
            continue
        body = comment_body(finding, fp)
        try:
            if action == "inline":
                api("POST", f"/repos/{repo}/pulls/{pr}/comments", token, {
                    "body": body, "commit_id": sha, "path": finding["file"],
                    "line": finding["line"], "side": "RIGHT",
                })
            else:  # the line is not in the diff, so GitHub cannot anchor an inline comment there
                api("POST", f"/repos/{repo}/issues/{pr}/comments", token, {
                    "body": f"`{finding['file']}` line {finding['line']} (not in this diff's lines):\n\n{body}",
                })
            print(f"posted ({action}): {finding['file']}:{finding['line']} {finding['detected_pattern']}")
        except Exception as err:  # keep going; report at the end
            failures += 1
            print(f"FAILED: {finding.get('file')}:{finding.get('line')}: {err}", file=sys.stderr)
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["previous"]:
        return cmd_previous()
    if argv[:1] == ["post"] and len(argv) == 3:
        return cmd_post(argv[1], argv[2])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
