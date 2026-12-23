"""Fixture research corpus: keyword search and full-text read over local JSON documents.

Pure functions, no network. sdk_tools.py wraps these as SDK tools.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CORPUS_DIR = Path(__file__).resolve().parent / "corpus"

# Simulated outage: any query containing this word always fails with a transient error.
FAILING_TERM = "film"
STOPWORDS = {"the", "and", "for", "with", "use", "of", "in", "on", "to", "ai"}
MAX_RESULTS = 5


@dataclass(frozen=True)
class Doc:
    title: str
    url: str
    source_type: str
    publication_date: str
    body: str


class CorpusError(Exception):
    """Structured tool failure. error_category is 'transient' or 'validation'."""

    def __init__(self, error_category: str, is_retryable: bool, message: str) -> None:
        super().__init__(message)
        self.error_category = error_category
        self.is_retryable = is_retryable
        self.message = message

    def to_dict(self) -> dict[str, Any]:
        return {
            "isError": True,
            "errorCategory": self.error_category,
            "isRetryable": self.is_retryable,
            "message": self.message,
        }


def load_corpus(directory: Path = CORPUS_DIR) -> list[Doc]:
    docs = []
    for path in sorted(directory.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        docs.append(Doc(**raw))
    return docs


def search(query: str, docs: list[Doc]) -> list[dict[str, str]]:
    if FAILING_TERM in query.lower():
        raise CorpusError(
            "transient",
            True,
            "Search timed out for queries about this subtopic. Retrying may succeed.",
        )
    terms = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 2 and t not in STOPWORDS]
    scored = []
    for doc in docs:
        haystack = f"{doc.title} {doc.body}".lower()
        score = sum(haystack.count(term) for term in terms)
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda pair: (-pair[0], pair[1].url))
    return [
        {
            "url": doc.url,
            "title": doc.title,
            "snippet": doc.body[:160],
            "publication_date": doc.publication_date,
        }
        for _, doc in scored[:MAX_RESULTS]
    ]


def read(url: str, docs: list[Doc]) -> dict[str, str]:
    for doc in docs:
        if doc.url == url:
            return {
                "url": doc.url,
                "title": doc.title,
                "source_type": doc.source_type,
                "publication_date": doc.publication_date,
                "body": doc.body,
            }
    raise CorpusError(
        "validation",
        False,
        f"No document has url {url!r}. Use search_sources to find valid URLs.",
    )
