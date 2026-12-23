"""Offline tests for subagent output schemas. Good output passes; bad output is rejected."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from schemas import Finding, SubagentResult

GOOD_FINDING = {
    "claim": "35% of musicians reported using AI tools in 2025.",
    "evidence_excerpt": "35% reported using AI tools somewhere in their production",
    "source_url": "https://example.com/report/creator-survey-2025",
    "source_title": "2025 Creator Survey: AI adoption among musicians",
    "publication_date": "2025-05-22",
}


def test_good_finding_is_accepted() -> None:
    assert Finding.model_validate(GOOD_FINDING).source_url.startswith("https://")


def test_finding_without_source_url_is_rejected() -> None:
    bad = {k: v for k, v in GOOD_FINDING.items() if k != "source_url"}
    with pytest.raises(ValidationError):
        Finding.model_validate(bad)


def test_finding_with_bad_date_format_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Finding.model_validate({**GOOD_FINDING, "publication_date": "May 2025"})


def test_ok_result_with_findings_is_accepted() -> None:
    result = SubagentResult.model_validate({"status": "ok", "findings": [GOOD_FINDING], "error": None})
    assert len(result.findings) == 1


def test_failed_result_requires_error_context() -> None:
    with pytest.raises(ValidationError):
        SubagentResult.model_validate({"status": "failed", "findings": [], "error": None})


def test_failed_result_with_error_context_is_accepted() -> None:
    result = SubagentResult.model_validate({
        "status": "failed",
        "findings": [],
        "error": {
            "failure_type": "transient",
            "attempted_query": "film AI guidelines",
            "partial_results": [],
            "alternatives": ["visual art", "music"],
        },
    })
    assert result.error is not None and result.error.failure_type == "transient"


def test_ok_result_must_not_carry_an_error() -> None:
    with pytest.raises(ValidationError):
        SubagentResult.model_validate({
            "status": "ok",
            "findings": [GOOD_FINDING],
            "error": {"failure_type": "transient", "attempted_query": "x"},
        })


def test_unknown_status_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SubagentResult.model_validate({"status": "success", "findings": []})
