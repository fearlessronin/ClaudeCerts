"""Offline tests for the playbook rules: risk levels in order, and the notice-period conversions."""

import pytest

from ccarp.labs.lab2_1_tokens.rules import parse_notice_days, risk_level


def test_no_cap_is_high_even_with_a_short_notice() -> None:
    assert risk_level(None, 10) == "high"


def test_unlimited_liability_is_high() -> None:
    assert risk_level(None, 90, cap_is_unlimited=True) == "high"


def test_cap_of_one_million_or_more_is_high_before_the_notice_rule() -> None:
    # Rule 2 comes before Rule 3, so a short notice does not lower a high cap.
    assert risk_level(1_000_000, 10) == "high"


def test_short_or_unknown_notice_is_medium_below_the_cap_threshold() -> None:
    assert risk_level(400_000, 30) == "medium"
    assert risk_level(90_000, None) == "medium"


def test_otherwise_low() -> None:
    assert risk_level(250_000, 60) == "low"


@pytest.mark.parametrize(
    ("clause", "days"),
    [
        ("Either party may end this agreement on 60 days' written notice.", 60),
        ("Either party may terminate on thirty (30) days' written notice.", 30),
        ("Either party may terminate on one month's notice to the other.", 30),
        ("Either party may end this agreement on ninety (90) days' written notice.", 90),
        ("Either party may terminate on three months' notice.", 90),
        ("The Customer may terminate on two weeks' notice.", 14),
        ("Either party may terminate on two (2) weeks' notice.", 14),
        ("Either party may terminate on one year's notice.", 365),
        ("Either party may terminate on one hundred twenty days' notice.", 120),
        ("Ironbridge may terminate for convenience on thirty days' notice.", 30),
        ("Either party may terminate immediately on written notice.", 0),
    ],
)
def test_notice_periods_convert_to_days(clause: str, days: int) -> None:
    assert parse_notice_days(clause) == days


def test_a_clause_with_no_timing_has_no_notice_period() -> None:
    assert parse_notice_days("Either party may end this agreement at any time by giving notice.") is None


def test_missing_clause_has_no_notice_period() -> None:
    assert parse_notice_days(None) is None
