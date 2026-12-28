"""The single retry: feedback message, and the outcome classification written to the run log.

Outcomes:
- fixed: the retry passed validation
- format: the retry still breaks the schema
- information_absent: the retry still states a total the document does not contain
- other: the retry still fails a semantic check (for example, a sum mismatch it did not flag)
"""

from __future__ import annotations

import json
from typing import Any

from validate import Issue

OUTCOMES = ("fixed", "format", "information_absent", "other")


def build_feedback(document_text: str, failed_raw: dict[str, Any], issues: list[Issue]) -> str:
    """Original document, the failed extraction, and the specific errors. Kept as plain text for the model."""
    problems = "\n".join(f"- [{issue.kind}] {issue.message}" for issue in issues)
    failed = json.dumps(failed_raw, indent=2, ensure_ascii=False)
    return (
        "Your previous extraction of this document failed validation.\n\n"
        f"Validation errors:\n{problems}\n\n"
        f"Previous extraction:\n{failed}\n\n"
        f"Original document:\n<document>\n{document_text}\n</document>\n\n"
        "Call extract_invoice again. Fix only the errors listed. Use null for any value the document "
        "does not state, and do not change values that were correct."
    )


def classify(issues_after_retry: list[Issue]) -> str:
    if not issues_after_retry:
        return "fixed"
    kinds = {issue.kind for issue in issues_after_retry}
    if "format" in kinds:
        return "format"
    if "grounding" in kinds:
        return "information_absent"
    return "other"
