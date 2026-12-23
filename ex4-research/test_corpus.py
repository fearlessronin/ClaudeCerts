"""Offline tests for the fixture corpus, search, and read. No network, no API key."""

from __future__ import annotations

import pytest

from sources import CorpusError, load_corpus, read, search


def test_corpus_loads_ten_documents_across_four_sectors() -> None:
    docs = load_corpus()
    assert len(docs) == 10
    text = " ".join(d.title + " " + d.body for d in docs).lower()
    for sector in ("art", "music", "writing", "film"):
        assert sector in text


def test_conflicting_musician_statistic_is_in_two_dated_sources() -> None:
    docs = {d.publication_date: d for d in load_corpus()}
    survey = docs["2025-05-22"]
    outlook = docs["2026-02-11"]
    assert "35%" in survey.body
    assert "60%" in outlook.body
    assert survey.url != outlook.url


def test_search_finds_music_sources() -> None:
    results = search("musicians AI tools survey", load_corpus())
    assert results, "expected at least one match"
    assert any("musician" in r["title"].lower() or "music" in r["title"].lower() for r in results)
    assert set(results[0]) == {"url", "title", "snippet", "publication_date"}


def test_film_query_returns_structured_transient_error() -> None:
    with pytest.raises(CorpusError) as excinfo:
        search("film production AI guidelines", load_corpus())
    assert excinfo.value.error_category == "transient"
    assert excinfo.value.is_retryable is True
    assert excinfo.value.to_dict()["isError"] is True


def test_film_failure_is_case_insensitive_and_always_fails() -> None:
    for query in ("FILM", "independent films", "Film studios"):
        with pytest.raises(CorpusError):
            search(query, load_corpus())


def test_read_returns_full_document() -> None:
    doc = read("https://example.com/report/creator-survey-2025", load_corpus())
    assert doc["publication_date"] == "2025-05-22"
    assert "35%" in doc["body"]


def test_read_unknown_url_is_validation_error_not_retryable() -> None:
    with pytest.raises(CorpusError) as excinfo:
        read("https://example.com/not-in-corpus", load_corpus())
    assert excinfo.value.error_category == "validation"
    assert excinfo.value.is_retryable is False
