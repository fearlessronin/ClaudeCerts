"""Offline tests for scoring one answer against the key: each field, nulls, bad JSON and accuracy."""

from ccarp.labs.lab2_1_tokens.scoring import FIELDS, accuracy, parse_answer, score

KEY = {
    "counterparty": "Harbor Logistics LLC",
    "effective_date": "2026-03-15",
    "termination_clause": "Either party may terminate this agreement on thirty (30) days' written notice.",
    "notice_days": 30,
    "liability_cap": 400000,
    "risk_level": "medium",
}
GOOD = {
    "counterparty": "Harbor Logistics LLC",
    "effective_date": "2026-03-15",
    "termination_clause": "Either party may terminate this agreement on thirty (30) days' written notice.",
    "liability_cap": 400000,
    "risk_level": "medium",
}


def test_a_correct_answer_scores_every_field() -> None:
    assert all(score(GOOD, KEY).values())


def test_counterparty_is_matched_after_punctuation_and_case_are_dropped() -> None:
    answer = {**GOOD, "counterparty": "harbor logistics llc."}
    assert score(answer, KEY)["counterparty"]


def test_notice_is_read_from_the_clause_not_from_a_number_field() -> None:
    answer = {**GOOD, "termination_clause": "Either party may terminate on 60 days' notice."}
    assert not score(answer, KEY)["notice_days"]


def test_a_wrong_risk_level_fails_only_that_field() -> None:
    result = score({**GOOD, "risk_level": "high"}, KEY)
    assert result["risk_level"] is False
    assert all(value for name, value in result.items() if name != "risk_level")


def test_a_null_cap_must_match_a_null_cap() -> None:
    null_key = {**KEY, "liability_cap": None}
    assert score({**GOOD, "liability_cap": None}, null_key)["liability_cap"]
    assert not score(GOOD, null_key)["liability_cap"]


def test_a_cap_of_the_right_value_in_float_form_is_accepted() -> None:
    assert score({**GOOD, "liability_cap": 400000.0}, KEY)["liability_cap"]


def test_an_unreadable_answer_scores_nothing() -> None:
    assert parse_answer("not json") is None
    assert not any(score(None, KEY).values())


def test_a_json_list_is_not_an_answer() -> None:
    assert parse_answer("[1, 2]") is None


def test_accuracy_is_the_share_of_fields_correct() -> None:
    all_right = score(GOOD, KEY)
    all_wrong = {name: False for name in FIELDS}
    assert accuracy([all_right, all_wrong]) == 0.5
    assert accuracy([]) == 0.0
