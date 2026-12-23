"""Checks a finished report. Returns a list of problems; an empty list means the report passes.

Expectations come from the fixture corpus: the musician statistic must appear in the
Contested section with both values, both sources, and both dates.
"""

from __future__ import annotations

import re

REQUIRED_HEADINGS = ["## Well-established findings", "## Contested findings", "## Coverage gaps"]

CONFLICT = {
    "values": ["35%", "60%"],
    "sources": ["2025 Creator Survey: AI adoption among musicians", "2026 Music Production Outlook"],
    "dates": ["2025-05-22", "2026-02-11"],
}


URL_PATTERN = re.compile(r"https://[^\s,;:)>\]\"'*]+[^\s,;:.)>\]\"'*]")


def check_report(report: str, corpus_urls: set[str] | None = None) -> list[str]:
    problems = [f"missing heading: {h}" for h in REQUIRED_HEADINGS if h not in report]
    if problems:
        return problems  # later checks need the sections to exist

    contested = _section(report, "## Contested findings")
    for item in CONFLICT["values"] + CONFLICT["sources"] + CONFLICT["dates"]:
        if item not in contested:
            problems.append(f"Contested section is missing {item!r}")

    gaps = _section(report, "## Coverage gaps")
    if "film" not in gaps.lower():
        problems.append("Coverage gaps section does not name film")

    for claim in _claims(report):
        if "https://" not in claim:
            problems.append(f"claim without a source URL: {claim[:80]!r}")
    if corpus_urls is not None:
        for url in sorted(set(URL_PATTERN.findall(report))):
            if url not in corpus_urls:
                problems.append(f"cited URL is not in the corpus: {url}")
    return problems


BULLET = re.compile(r"^\s*[-*]\s")  # a real bullet: '-' or '*' then a space (not '**bold**')


def _claims(report: str) -> list[str]:
    """Each top-level bullet with its indented sub-bullets, so 'Source: <url>' lines count."""
    claims: list[str] = []
    for heading in ("## Well-established findings", "## Contested findings"):
        current: list[str] | None = None
        for line in _section(report, heading).splitlines():
            if not line.strip():
                continue
            if BULLET.match(line) and not line.startswith((" ", "\t")):  # top-level bullet
                if current is not None:
                    claims.append(" ".join(current))
                current = [line.strip()]
            elif BULLET.match(line):  # indented sub-bullet belongs to the current claim
                if current is not None:
                    current.append(line.strip())
            elif current is not None:  # plain paragraph line continues the current claim
                current.append(line.strip())
        if current is not None:
            claims.append(" ".join(current))
    # A bullet that only introduces sub-bullets ("...:") has no source of its own.
    return [c for c in claims if not c.rstrip().endswith(":")]


def _section(report: str, heading: str) -> str:
    start = report.index(heading) + len(heading)
    following = re.search(r"\n## ", report[start:])
    return report[start : start + following.start()] if following else report[start:]


def _findings_lines(report: str) -> list[str]:
    lines = []
    for heading in ("## Well-established findings", "## Contested findings"):
        for line in _section(report, heading).splitlines():
            if line.strip().startswith(("-", "*")):
                lines.append(line.strip())
    return lines
