"""Corpus tools as a stdio MCP server, started by each searcher and analyst subagent.

The coordinator never connects to this server, so it has no corpus tools. Limits are enforced
here, in code, rather than only in the prompt:
- at most MAX_SEARCHES search calls per server process (each searcher gets its own process)
- the same query text may be sent at most MAX_QUERY_ATTEMPTS times (the first try plus one retry)
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.mcpserver import MCPServer  # noqa: E402

from sources import CorpusError, load_corpus, read, search  # noqa: E402

MAX_SEARCHES = 6
MAX_QUERY_ATTEMPTS = 2

server = MCPServer("corpus")
_docs = load_corpus()
_search_calls = 0
_query_attempts: Counter[str] = Counter()


def _error(category: str, retryable: bool, message: str) -> str:
    return json.dumps({"isError": True, "errorCategory": category, "isRetryable": retryable, "message": message})


@server.tool(
    name="search_sources",
    description=(
        "Search the research corpus by keywords. Returns up to 5 matches, each with url, title, "
        "snippet, and publication_date. Use it to find candidate sources for a subtopic. It does not "
        "return full text; call read_source on a URL for that. Errors with isRetryable true may be retried once."
    ),
)
def search_sources(query: str) -> str:
    global _search_calls
    if _search_calls >= MAX_SEARCHES:
        return _error("permission", False, f"Search limit of {MAX_SEARCHES} calls reached for this subtopic.")
    if _query_attempts[query] >= MAX_QUERY_ATTEMPTS:
        return _error("permission", False, "This exact query has already been tried twice. Use a different query.")
    _search_calls += 1
    _query_attempts[query] += 1
    try:
        return json.dumps(search(query, _docs))
    except CorpusError as err:
        return json.dumps(err.to_dict())


@server.tool(
    name="read_source",
    description=(
        "Return the full text of one source by its exact url, as returned by search_sources. Use it "
        "after searching, to extract findings. It cannot search: pass a URL you already have."
    ),
)
def read_source(url: str) -> str:
    try:
        return json.dumps(read(url, _docs))
    except CorpusError as err:
        return json.dumps(err.to_dict())


if __name__ == "__main__":
    server.run("stdio")
