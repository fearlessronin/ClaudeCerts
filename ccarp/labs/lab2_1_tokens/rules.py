"""The playbook's rules as code: the risk level and the notice-period conversion.

The data generator uses these to write the answer key, and the scorer uses the notice parser
to read the model's termination clause. Both must follow the playbook, section 4 and section 6.
"""

from __future__ import annotations

import re

HIGH_CAP_THRESHOLD = 1_000_000
MEDIUM_NOTICE_DAYS = 30

DAYS_PER_UNIT = {"day": 1, "week": 7, "month": 30, "year": 365}
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14, "twenty": 20,
    "thirty": 30, "forty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90,
    "one hundred twenty": 120,
}


def risk_level(cap: int | None, notice_days: int | None, cap_is_unlimited: bool = False) -> str:
    """Section 6 of the playbook, applied in order. The first rule that matches wins."""
    if cap is None or cap_is_unlimited:
        return "high"  # Rule 1: no cap, or unlimited liability
    if cap >= HIGH_CAP_THRESHOLD:
        return "high"  # Rule 2
    if notice_days is None or notice_days <= MEDIUM_NOTICE_DAYS:
        return "medium"  # Rule 3
    return "low"  # Rule 4


def parse_notice_days(text: str | None) -> int | None:
    """Read a notice period from a termination clause, in days, using the playbook's conversions.

    Returns None when the clause gives no timing. "immediately" is 0.
    """
    if not text:
        return None
    lowered = text.lower()
    if "immediately" in lowered:
        return 0
    digits = re.search(r"(\d+)\s*\)?\s*(day|week|month|year)s?\b", lowered)
    if digits:
        return int(digits.group(1)) * DAYS_PER_UNIT[digits.group(2)]
    words = re.search(r"\b([a-z][a-z\- ]*?)\s*(?:\(\s*\d+\s*\)\s*)?(day|week|month|year)s?\b", lowered)
    if words:
        amount = _number_before(words.group(1).strip())
        if amount is not None:
            return amount * DAYS_PER_UNIT[words.group(2)]
    return None


def _number_before(phrase: str) -> int | None:
    """The number word that ends the phrase. The longest word wins, so "one hundred twenty" beats "twenty"."""
    for word in sorted(NUMBER_WORDS, key=len, reverse=True):
        if phrase == word or phrase.endswith(" " + word):
            return NUMBER_WORDS[word]
    return None
