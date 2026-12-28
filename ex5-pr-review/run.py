"""Local dry run of the PR review: the same rules, schema, and prompt as the workflow, but nothing is posted.

Usage:
  python ex5-pr-review/run.py                    # diff of HEAD against origin/main
  python ex5-pr-review/run.py --base HEAD~1      # diff against an earlier commit
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "claude-haiku-5-5"
PROMPT = (
    "Review the diff on stdin against the rules in your instructions. Return findings in the JSON schema, "
    "or an empty list."
)


def get_diff(base: str) -> str:
    result = subprocess.run(["git", "diff", f"{base}...HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout


def run_review(diff: str, budget: float) -> dict:
    claude = shutil.which("claude")
    if claude is None:
        raise SystemExit("claude is not on PATH. Install Claude Code, then try again.")
    command = [
        claude, "-p", PROMPT,
        "--model", MODEL,
        "--output-format", "json",
        "--json-schema", (ROOT / "review-schema.json").read_text(encoding="utf-8"),
        "--max-turns", "4",
        "--max-budget-usd", str(budget),
        "--append-system-prompt", (ROOT / "REVIEW.md").read_text(encoding="utf-8"),
        "--settings", str(ROOT / ".claude" / "settings.json"),
        "--disallowedTools", "Bash", "Edit", "Write",
    ]
    result = subprocess.run(command, input=diff, capture_output=True, text=True, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(f"claude exited with {result.returncode}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="origin/main", help="branch or commit to diff against")
    parser.add_argument("--max-budget-usd", type=float, default=0.50)
    args = parser.parse_args(argv)

    diff = get_diff(args.base)
    if not diff.strip():
        print(f"No changes between {args.base} and HEAD. Nothing to review.")
        return 0
    envelope = run_review(diff, args.max_budget_usd)
    findings = envelope.get("structured_output", {}).get("findings") if isinstance(envelope.get("structured_output"), dict) else None
    if findings is None:
        sys.path.insert(0, str(ROOT / ".github" / "scripts"))
        from post_review import parse_findings  # the same parser the workflow uses

        findings = parse_findings(envelope)
    if not findings:
        print("No findings.")
    for f in findings:
        print(f"[{f['severity']}] {f['file']}:{f['line']}  {f['detected_pattern']}")
        print(f"    {f['issue']}")
        print(f"    fix: {f['suggested_fix']}")
    print(f"\ncost: ${envelope.get('total_cost_usd', 0):.4f}  (nothing was posted)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
