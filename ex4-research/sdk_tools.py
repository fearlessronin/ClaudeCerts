"""Corpus tools exposed to agents as in-process SDK tools (an MCP server named 'corpus').

Tool names seen by the model: mcp__corpus__search_sources and mcp__corpus__read_source.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from claude_agent_sdk import create_sdk_mcp_server, tool

from sources import CorpusError, Doc, read, search

SEARCH_TOOL = "mcp__corpus__search_sources"
READ_TOOL = "mcp__corpus__read_source"


def build_corpus_server(docs: list[Doc]) -> Any:
    @tool(
        "search_sources",
        "Search the research corpus by keywords. Returns up to 5 matches, each with url, title, "
        "snippet, and publication_date. Use it to find candidate sources for a subtopic. It does not "
        "return full text; call read_source on a URL for that. Errors with isRetryable true may be retried once.",
        {"query": str},
    )
    async def search_sources(args: dict[str, Any]) -> dict[str, Any]:
        return _run(lambda: search(args["query"], docs))

    @tool(
        "read_source",
        "Return the full text of one source by its exact url, as returned by search_sources. Use it "
        "after searching, to extract findings. It cannot search: pass a URL you already have.",
        {"url": str},
    )
    async def read_source(args: dict[str, Any]) -> dict[str, Any]:
        return _run(lambda: read(args["url"], docs))

    return create_sdk_mcp_server(name="corpus", version="1.0.0", tools=[search_sources, read_source])


def _run(action: Callable[[], Any]) -> dict[str, Any]:
    try:
        payload = action()
    except CorpusError as err:
        return {"content": [{"type": "text", "text": json.dumps(err.to_dict())}], "is_error": True}
    return {"content": [{"type": "text", "text": json.dumps(payload)}]}
