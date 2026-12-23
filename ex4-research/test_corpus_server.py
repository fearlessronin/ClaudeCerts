"""Offline tests for the corpus MCP server's limits. Counters are reset before each test."""

from __future__ import annotations

import json

import pytest

import corpus_server as cs


@pytest.fixture(autouse=True)
def fresh_counters(monkeypatch):
    monkeypatch.setattr(cs, "_search_calls", 0)
    monkeypatch.setattr(cs, "_query_attempts", cs.Counter())


def test_film_query_returns_transient_error_payload() -> None:
    body = json.loads(cs.search_sources("film production AI"))
    assert body["isError"] is True and body["errorCategory"] == "transient" and body["isRetryable"] is True


def test_same_query_is_allowed_once_then_one_retry_then_refused() -> None:
    first = json.loads(cs.search_sources("music royalties"))
    retry = json.loads(cs.search_sources("music royalties"))
    third = json.loads(cs.search_sources("music royalties"))
    assert "isError" not in first and "isError" not in retry
    assert third["errorCategory"] == "permission" and third["isRetryable"] is False


def test_search_calls_stop_at_the_limit() -> None:
    for i in range(cs.MAX_SEARCHES):
        json.loads(cs.search_sources(f"distinct query {i}"))
    blocked = json.loads(cs.search_sources("one more query"))
    assert blocked["errorCategory"] == "permission"


def test_read_unknown_url_is_a_validation_error() -> None:
    body = json.loads(cs.read_source("https://example.com/not-in-corpus"))
    assert body["errorCategory"] == "validation"


def test_read_known_url_returns_the_document() -> None:
    body = json.loads(cs.read_source("https://example.com/report/creator-survey-2025"))
    assert body["publication_date"] == "2025-05-22"
