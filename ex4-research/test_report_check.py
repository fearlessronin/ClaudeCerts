"""Offline tests for the report checker, using a hand-written good report and broken variants."""

from __future__ import annotations

from report_check import check_report

GOOD_REPORT = """## Well-established findings
- Visual artists' income shows higher variance, not a uniform decline (Artist Income study, https://example.com/paper/artist-income-cross-section, 2025-11-03).

## Contested findings
- Share of musicians using AI tools:
  - 35%: 2025 Creator Survey: AI adoption among musicians (https://example.com/report/creator-survey-2025, 2025-05-22)
  - 60%: 2026 Music Production Outlook (https://example.com/report/music-production-outlook-2026, 2026-02-11)

## Coverage gaps
- Film: search timed out for film queries; the sector is not covered (transient error).
"""


def test_good_report_passes() -> None:
    assert check_report(GOOD_REPORT) == []


def test_missing_coverage_gaps_section_is_flagged() -> None:
    report = GOOD_REPORT.split("## Coverage gaps")[0]
    assert any("Coverage gaps" in p for p in check_report(report))


def test_conflict_with_one_value_only_is_flagged() -> None:
    report = GOOD_REPORT.replace("60%: 2026", "2026")
    assert any("'60%'" in p for p in check_report(report))


def test_missing_conflict_date_is_flagged() -> None:
    report = GOOD_REPORT.replace("2026-02-11", "2026")
    assert any("2026-02-11" in p for p in check_report(report))


def test_coverage_gaps_must_name_film() -> None:
    report = GOOD_REPORT.replace(
        "- Film: search timed out for film queries; the sector is not covered (transient error).",
        "- Some sector: search timed out (transient error).",
    )
    assert any("does not name film" in p for p in check_report(report))


def test_claim_without_source_url_is_flagged() -> None:
    report = GOOD_REPORT.replace(
        "(Artist Income study, https://example.com/paper/artist-income-cross-section, 2025-11-03)",
        "(Artist Income study)",
    )
    assert any("claim without a source URL" in p for p in check_report(report))
