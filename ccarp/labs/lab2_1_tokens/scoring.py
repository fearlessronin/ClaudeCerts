"""Score one model answer against the answer key.

Fields scored:
  counterparty     exact after lower-casing, dropping punctuation and collapsing spaces
  effective_date   exact ISO date (null must match null)
  notice_days      the notice period in days, read from the termination clause text
  liability_cap    exact number (null must match null)
  risk_level       exact: low, medium or high
"""

from __future__ import annotations

import json
import re
from typing import Any

from ccarp.labs.lab2_1_tokens.rules import parse_notice_days

FIELDS = ("counterparty", "effective_date", "notice_days", "liability_cap", "risk_level")


def parse_answer(text: str) -> dict[str, Any] | None:
    """The answer as a dict, or None when the text is not one JSON object."""
    try:
        value = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def _normalise_name(value: Any) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"[^\w\s]", "", str(value).lower())
    return " ".join(cleaned.split()) or None


def score(answer: dict[str, Any] | None, key: dict[str, Any]) -> dict[str, bool]:
    """Which of the five fields are correct. A missing or unreadable answer scores nothing."""
    if answer is None:
        return {field: False for field in FIELDS}
    return {
        "counterparty": _normalise_name(answer.get("counterparty")) == _normalise_name(key["counterparty"]),
        "effective_date": _same(answer.get("effective_date"), key["effective_date"]),
        "notice_days": parse_notice_days(answer.get("termination_clause")) == key["notice_days"],
        "liability_cap": _same_number(answer.get("liability_cap"), key["liability_cap"]),
        "risk_level": _same(_lower(answer.get("risk_level")), key["risk_level"]),
    }


def accuracy(rows: list[dict[str, bool]]) -> float:
    """Share of correct fields across all rows, from 0 to 1."""
    total = len(rows) * len(FIELDS)
    return sum(sum(row.values()) for row in rows) / total if total else 0.0


def _same(answer: Any, key: Any) -> bool:
    if key is None or answer is None:
        return answer is None and key is None
    return str(answer).strip() == str(key).strip()


def _same_number(answer: Any, key: Any) -> bool:
    if key is None or answer is None:
        return answer is None and key is None
    try:
        return round(float(answer)) == int(key)
    except (TypeError, ValueError):
        return False


def _lower(value: Any) -> str | None:
    return None if value is None else str(value).strip().lower()
