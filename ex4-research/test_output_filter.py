"""Offline tests: the PostToolUse hook removes unverified analyst findings, and uncited report bullets are removed."""

from __future__ import annotations

import asyncio
import json

from output_filter import filter_analyst_text, make_filter_hook
from report_check import check_report, drop_uncited_bullets
from sources import load_corpus

CORPUS = load_corpus()
SURVEY = next(d for d in CORPUS if d.publication_date == "2025-05-22")


def _finding(excerpt: str, url: str = SURVEY.url) -> dict:
    return {
        "claim": "A claim.",
        "evidence_excerpt": excerpt,
        "source_url": url,
        "source_title": SURVEY.title,
        "publication_date": "2025-05-22",
    }


def _analyst_text(*findings: dict) -> str:
    return json.dumps({"status": "ok", "findings": list(findings), "error": None})


def test_all_verified_findings_leave_output_unchanged() -> None:
    text = _analyst_text(_finding("35% reported using AI tools somewhere in their production"))
    replacement, reasons = filter_analyst_text(text, CORPUS)
    assert replacement is None
    assert reasons == []


def test_unverified_quote_is_removed_and_kept_finding_stays() -> None:
    text = _analyst_text(
        _finding("35% reported using AI tools somewhere in their production"),
        _finding("this sentence is not in the source at all"),
    )
    replacement, reasons = filter_analyst_text(text, CORPUS)
    assert replacement is not None
    assert len(reasons) == 1
    kept = json.loads(replacement)["findings"]
    assert len(kept) == 1
    assert "35% reported" in kept[0]["evidence_excerpt"]


def test_url_outside_corpus_is_removed() -> None:
    text = _analyst_text(_finding("35% reported using AI tools", url="https://example.com/not-in-corpus"))
    replacement, reasons = filter_analyst_text(text, CORPUS)
    assert json.loads(replacement)["findings"] == []
    assert "not in corpus" in reasons[0]


def test_unparseable_output_is_left_alone() -> None:
    replacement, _reasons = filter_analyst_text("not json at all", CORPUS)
    assert replacement is None


def test_hook_ignores_non_analyst_subagents() -> None:
    hook = make_filter_hook(CORPUS, on_filtered=lambda reasons: None)
    bad = _analyst_text(_finding("this sentence is not in the source at all"))
    data = {"tool_input": {"subagent_type": "synthesizer"}, "tool_response": bad}
    assert asyncio.run(hook(data, None, None)) == {}


def test_hook_rewrites_analyst_output_and_reports_it() -> None:
    seen: list[list[str]] = []
    hook = make_filter_hook(CORPUS, on_filtered=seen.append)
    bad = _analyst_text(_finding("this sentence is not in the source at all"))
    data = {"tool_input": {"subagent_type": "analyst"}, "tool_response": bad}
    out = asyncio.run(hook(data, None, None))
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert json.loads(out["hookSpecificOutput"]["updatedToolOutput"])["findings"] == []
    assert len(seen) == 1


def test_hook_reads_content_list_responses() -> None:
    hook = make_filter_hook(CORPUS, on_filtered=lambda reasons: None)
    bad = _analyst_text(_finding("this sentence is not in the source at all"))
    data = {"tool_input": {"subagent_type": "analyst"}, "tool_response": [{"type": "text", "text": bad}]}
    out = asyncio.run(hook(data, None, None))
    assert "updatedToolOutput" in out["hookSpecificOutput"]


# --- drop_uncited_bullets ---

GOOD = "- Sourced claim. https://example.com/a (Title A, 2025-01-01)"
UNCITED = "- A statement with no source at all."


def _report(well: str, contested: str = "None.") -> str:
    return (
        "## Well-established findings\n\n" + well + "\n\n"
        "## Contested findings\n\n" + contested + "\n\n"
        "## Coverage gaps\n\nNone.\n"
    )


def test_uncited_bullet_is_removed_and_counted() -> None:
    cleaned, removed = drop_uncited_bullets(_report(f"{GOOD}\n{UNCITED}"))
    assert removed == 1
    assert UNCITED not in cleaned
    assert GOOD in cleaned


def test_bullet_whose_sub_bullet_has_a_url_counts_as_cited() -> None:
    well = f"{UNCITED}\n  - Source: https://example.com/a\n{GOOD}"
    cleaned, removed = drop_uncited_bullets(_report(well))
    assert removed == 0
    assert UNCITED in cleaned


def test_uncited_bullet_with_its_sub_lines_is_removed_together() -> None:
    well = f"{UNCITED}\n  continuation with no link\n{GOOD}"
    cleaned, removed = drop_uncited_bullets(_report(well))
    assert removed == 1
    assert "continuation with no link" not in cleaned
    assert GOOD in cleaned


def test_lead_in_bullet_ending_in_colon_is_kept() -> None:
    well = "- Lead-in with sub-claims:\n  - " + GOOD[2:]
    cleaned, removed = drop_uncited_bullets(_report(well))
    assert removed == 0
    assert "Lead-in with sub-claims:" in cleaned


def test_emptied_section_gets_none() -> None:
    cleaned, removed = drop_uncited_bullets(_report(UNCITED))
    assert removed == 1
    assert "## Well-established findings\n\nNone." in cleaned


def test_clean_report_is_unchanged() -> None:
    report = _report(GOOD)
    cleaned, removed = drop_uncited_bullets(report)
    assert removed == 0
    assert cleaned == report


def test_cleaned_report_has_no_uncited_claims_left() -> None:
    cleaned, _ = drop_uncited_bullets(_report(f"{GOOD}\n{UNCITED}\n{UNCITED}"))
    problems = check_report(cleaned, {"https://example.com/a"})
    assert not any("claim without a source URL" in p for p in problems)
