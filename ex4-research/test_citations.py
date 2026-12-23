"""Offline tests: findings must match the corpus, reports must cite only corpus URLs, runs disclose rejections."""

from __future__ import annotations

from report_check import check_report
from research import _run_notes, RunStats, verify_findings
from schemas import SubagentResult
from sources import load_corpus

CORPUS = load_corpus()
SURVEY = next(d for d in CORPUS if d.publication_date == "2025-05-22")


def _finding(**overrides):
    base = {
        "claim": "35% of musicians used AI tools in 2025.",
        "evidence_excerpt": "35% reported using AI tools somewhere in their production",
        "source_url": SURVEY.url,
        "source_title": SURVEY.title,
        "publication_date": "2025-05-22",
    }
    base.update(overrides)
    return base


def _result(*findings):
    return SubagentResult.model_validate({"status": "ok", "findings": list(findings), "error": None})


def test_real_quote_from_corpus_is_kept() -> None:
    kept, reasons = verify_findings(_result(_finding()), CORPUS)
    assert len(kept.findings) == 1 and reasons == []


def test_quote_not_in_source_is_rejected_with_reason() -> None:
    kept, reasons = verify_findings(_result(_finding(evidence_excerpt="90% of musicians love AI")), CORPUS)
    assert kept.findings == []
    assert any("not found" in r for r in reasons)


def test_url_not_in_corpus_is_rejected() -> None:
    fake = _finding(source_url="https://example.com/invented-source")
    kept, reasons = verify_findings(_result(fake), CORPUS)
    assert kept.findings == []
    assert any("not in corpus" in r for r in reasons)


def test_whitespace_and_case_differences_are_tolerated() -> None:
    loose = _finding(evidence_excerpt="35%   REPORTED using ai tools somewhere in their production")
    kept, _ = verify_findings(_result(loose), CORPUS)
    assert len(kept.findings) == 1


def test_report_citing_a_url_outside_the_corpus_fails_the_check() -> None:
    report = (
        "## Well-established findings\n- Claim. Source: https://example.com/invented, 2025-01-01\n\n"
        "## Contested findings\n- 35% vs 60%\n\n## Coverage gaps\n- film\n"
    )
    corpus_urls = {d.url for d in CORPUS}
    problems = check_report(report, corpus_urls)
    assert any("not in the corpus" in p and "invented" in p for p in problems)


def test_run_notes_disclose_rejections_and_repairs() -> None:
    stats = RunStats(mode="parallel", model="m", sectors="music film")
    stats.validation_errors, stats.rejected_findings, stats.repairs = 2, 3, 4
    stats.notes = ["status 'Success' -> 'ok'"]
    text = _run_notes(stats)
    assert "## Run notes" in text
    assert "rejected by validation: 2" in text
    assert "Findings rejected" in text and ": 3" in text
    assert "status 'Success'" in text


def test_url_followed_by_semicolon_is_read_without_it() -> None:
    from report_check import URL_PATTERN

    found = URL_PATTERN.findall("Source: https://example.com/report/music-production-outlook-2026; published")
    assert found == ["https://example.com/report/music-production-outlook-2026"]


def test_url_followed_by_colon_is_read_without_it() -> None:
    from report_check import URL_PATTERN

    found = URL_PATTERN.findall("- Source: https://example.com/news/labels-ai-mixing:\n  Next line")
    assert found == ["https://example.com/news/labels-ai-mixing"]
