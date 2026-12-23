"""Agent definitions and the coordinator prompt.

The subagent tool is named 'Agent' in the bundled Claude Code CLI (2.1.353). The exam guide
calls it 'Task'; this code uses the real name.
"""

from __future__ import annotations

import sys
from pathlib import Path

from claude_agent_sdk import AgentDefinition

from sdk_tools import READ_TOOL, SEARCH_TOOL

ALL_SECTORS = ("visual art", "music", "writing", "film")
CORPUS_SERVER_NAME = "corpus"
# Each searcher and analyst starts its own copy of the corpus server over stdio. The config is plain
# JSON, so the SDK can send it inside the agent definition; a live server object cannot be sent.
CORPUS_SERVER_SCRIPT = Path(__file__).resolve().parent / "corpus_server.py"
CORPUS_SERVER_CONFIG = {
    CORPUS_SERVER_NAME: {"type": "stdio", "command": sys.executable, "args": [str(CORPUS_SERVER_SCRIPT)]},
}
DEFAULT_SECTORS = ("music", "film")  # cheap default run; --full covers ALL_SECTORS

SUBAGENT_OUTPUT = (
    "Return ONLY a JSON object, no prose and no code fences, shaped as: "
    '{"status": "ok" | "partial" | "failed", "findings": [...], "error": null | {...}}. '
    "Each finding is {claim, evidence_excerpt, source_url, source_title, publication_date} with "
    "publication_date as YYYY-MM-DD. error is null unless status is partial or failed."
)

SEARCHER_PROMPT = (
    "You find sources for one subtopic of a research corpus. Run focused keyword searches with "
    "search_sources. Make at most 6 search calls in total. If a search returns an error with isRetryable "
    "true, retry that exact same query once, and no other query. If that retry also fails, make no more "
    "search calls for this subtopic: return status failed, and in error give failure_type, attempted_query, "
    "partial_results (anything you got), and alternatives (other queries worth trying later; do not run them). "
    "Never return an empty success. For each good source, return one finding whose claim is the "
    "source's main point and whose evidence_excerpt is a short quote from its snippet. " + SUBAGENT_OUTPUT
)

ANALYST_PROMPT = (
    "You extract findings from source documents. Read every URL listed in your task with read_source. "
    "Each finding must use exactly these field names: claim, evidence_excerpt, source_url, source_title, "
    "publication_date. Each claim must be backed by an exact excerpt from that source, and every statistic must keep its "
    "exact value and the source's date. If a URL fails, record it in error and return partial or failed. "
    + SUBAGENT_OUTPUT
)

SYNTHESIZER_PROMPT = (
    "You write the research report from the findings JSON in your task. Use these headings exactly, in "
    "this order, always, even when a section is empty: '## Well-established findings', "
    "'## Contested findings', '## Coverage gaps'. If no findings conflict, write 'None.' under Contested findings. "
    "Every bullet is a claim with its source: it ends with the full source URL, title, and publication date. "
    "Do not write bullets that only describe the report (for example, 'see Contested findings below'); "
    "put comparisons inside a sourced bullet, citing both sources. Do not state that a subtopic had "
    "no findings or no conflicts in the body; say it only under Coverage gaps, with the search that came up empty. "
    "Never write 'same as above' "
    "or point to another bullet's source; repeat the URL. If findings disagree on a value, do "
    "not pick one: put the conflict under Contested findings with every value, its source, and its date. "
    "Under Coverage gaps, name each sector that failed and say why, using the error data. If no sector "
    "failed, write 'None.' Use no tools; write the report as plain Markdown."
)

# Limits per subagent: a runaway subagent should not spend the run's budget.
SEARCHER_MAX_TURNS = 8  # 4 was too few: a searcher ran out of turns before writing its result
ANALYST_MAX_TURNS = 8
SYNTHESIZER_MAX_TURNS = 2


def build_agents(model: str) -> dict[str, AgentDefinition]:
    """The searcher and analyst reference the top-level 'corpus' server by name (the SDK cannot take a live
    server object inside an agent definition). The coordinator blocks the corpus tools; see research.build_options.

    background=False: each subagent's real result must reach the coordinator, not a
    "launched" receipt. The run also sets CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1.
    """
    return {
        "searcher": AgentDefinition(
            description="Finds candidate sources for one research subtopic.",
            prompt=SEARCHER_PROMPT,
            tools=[SEARCH_TOOL],
            mcpServers=[CORPUS_SERVER_CONFIG],
            model=model,
            maxTurns=SEARCHER_MAX_TURNS,
            background=False,
        ),
        "analyst": AgentDefinition(
            description="Reads given source URLs and extracts findings with excerpts and dates.",
            prompt=ANALYST_PROMPT,
            tools=[READ_TOOL],
            mcpServers=[CORPUS_SERVER_CONFIG],
            model=model,
            maxTurns=ANALYST_MAX_TURNS,
            background=False,
        ),
        "synthesizer": AgentDefinition(
            description="Writes the final report from findings JSON. Has no tools.",
            prompt=SYNTHESIZER_PROMPT,
            tools=[],
            model=model,
            maxTurns=SYNTHESIZER_MAX_TURNS,
            background=False,
        ),
    }


COORDINATOR_GOALS = (
    "You coordinate research on how AI is affecting creative industries. Quality criteria:\n"
    "- Cover every sector in your scope: {sectors}. Name any sector you could not cover.\n"
    "- Keep attribution: every claim carries its source URL, title, and publication date.\n"
    "- Show conflicts: when sources disagree, every value appears with its source and date.\n"
    "Subagents inherit nothing. Put everything a subagent needs in its prompt: the searcher gets its "
    "subtopic, the analyst gets the URLs found, and the synthesizer gets the full findings JSON from "
    "every analyst, plus any failure details from searchers.\n"
    "If a subagent returns failed or partial, continue with what you have, and pass the failure to the "
    "synthesizer so the report can explain the gap.\n"
    "Start exactly one searcher per sector in your scope: {n} searchers in total, one per sector, "
    "never one per query.\n"
    "When you call the synthesizer, include these three headings verbatim in its prompt, in order: "
    "'## Well-established findings', '## Contested findings', '## Coverage gaps'.\n"
    "Finish with the synthesizer's report as your final answer, unchanged."
)

MODE_INSTRUCTIONS = {
    "parallel": (
        "Start all searcher subagents together: put every searcher Agent call in one response, "
        "not one per turn."
    ),
    "sequential": (
        "Start exactly one searcher per response. Wait for its result before starting the next."
    ),
}


def coordinator_prompt(mode: str, sectors: tuple[str, ...]) -> str:
    goals = COORDINATOR_GOALS.format(sectors=", ".join(sectors), n=len(sectors))
    return f"{goals}\n\n{MODE_INSTRUCTIONS[mode]}"
