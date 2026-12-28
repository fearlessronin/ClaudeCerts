"""Offline tests for the review poster: diff line mapping, findings parsing, fingerprints, and the post plan.
No network: the API calls are not made by these functions."""

from __future__ import annotations

import pytest

from post_review import (
    comment_body,
    fingerprint,
    marker_of,
    parse_diff_lines,
    parse_findings,
    plan_posts,
    posted_markers,
    previous_entry,
)

DIFF = """diff --git a/util.py b/util.py
index 1111111..2222222 100644
--- a/util.py
+++ b/util.py
@@ -1,3 +1,4 @@
 def average(values):
-    return 0
+    total = sum(values)
+    return total / len(values)

diff --git a/other.py b/other.py
--- /dev/null
+++ b/other.py
@@ -0,0 +1,2 @@
+X = 1
+Y = 2
"""


def test_added_and_context_lines_map_to_new_line_numbers() -> None:
    lines = parse_diff_lines(DIFF)
    # util.py: line 1 context, the removed line is skipped, lines 2-3 added, line 4 unchanged context
    assert lines["util.py"] == {1, 2, 3, 4}
    assert lines["other.py"] == {1, 2}


def test_file_header_after_a_hunk_does_not_shift_line_numbers() -> None:
    lines = parse_diff_lines(DIFF)
    assert 6 not in lines["util.py"]


def test_fingerprint_ignores_whitespace_and_line_number() -> None:
    a = fingerprint("util.py", "division_by_zero", "    return total / len(values)")
    b = fingerprint("util.py", "division_by_zero", "return   total / len(values)")
    assert a == b
    assert a != fingerprint("util.py", "unhandled_none", "    return total / len(values)")


def test_marker_round_trips_through_the_comment_body() -> None:
    finding = {"file": "util.py", "line": 3, "severity": "high", "issue": "crash",
               "suggested_fix": "check empty", "detected_pattern": "division_by_zero"}
    body = comment_body(finding, "abcdef0123456789")
    assert marker_of(body) == "abcdef0123456789"
    assert marker_of("no marker here") is None


def test_parse_accepts_structured_output_and_json_text() -> None:
    assert parse_findings({"structured_output": {"findings": [{"a": 1}]}}) == [{"a": 1}]
    assert parse_findings({"result": '```json\n{"findings": [{"b": 2}]}\n```'}) == [{"b": 2}]
    assert parse_findings({"findings": []}) == []


def test_parse_rejects_output_without_findings() -> None:
    with pytest.raises(ValueError):
        parse_findings({"result": "I looked at the diff and found nothing."})


GOOD = {"file": "util.py", "line": 3, "severity": "high", "issue": "crash on empty list",
        "suggested_fix": "return 0 when values is empty", "detected_pattern": "division_by_zero"}


def _reader(_file: str, _line: int) -> str:
    return "    return total / len(values)"


def test_flagged_bug_on_a_diff_line_is_posted_inline() -> None:
    plan = plan_posts([GOOD], set(), parse_diff_lines(DIFF), _reader)
    assert [a for a, _, _ in plan] == ["inline"]


def test_finding_outside_the_diff_goes_to_the_summary() -> None:
    far = dict(GOOD, line=99)
    plan = plan_posts([far], set(), parse_diff_lines(DIFF), _reader)
    assert [a for a, _, _ in plan] == ["summary"]


def test_already_posted_fingerprint_is_skipped() -> None:
    fp = fingerprint(GOOD["file"], GOOD["detected_pattern"], _reader(GOOD["file"], GOOD["line"]))
    plan = plan_posts([GOOD], {fp}, parse_diff_lines(DIFF), _reader)
    assert [a for a, _, _ in plan] == ["skip"]


def test_same_finding_twice_in_one_review_is_posted_once() -> None:
    plan = plan_posts([GOOD, dict(GOOD)], set(), parse_diff_lines(DIFF), _reader)
    assert [a for a, _, _ in plan] == ["inline", "skip"]


def test_malformed_finding_is_dropped() -> None:
    bad = {"file": "util.py", "line": "three", "severity": "critical"}
    assert plan_posts([bad], set(), parse_diff_lines(DIFF), _reader) == []


def test_same_pattern_on_identical_lines_in_one_review_are_two_findings() -> None:
    # Two lines with the same text (e.g. the same division in two functions) are two findings.
    second = dict(GOOD, line=2)
    plan = plan_posts([GOOD, second], set(), parse_diff_lines(DIFF), _reader)
    assert [a for a, _, _ in plan] == ["inline", "inline"]


def test_changed_line_that_looks_like_a_file_header_is_still_a_line() -> None:
    # Added line "++ b/fake.py" appears as "+++ b/fake.py"; removed line "-- note" as "--- note".
    diff = """diff --git a/notes.py b/notes.py
--- a/notes.py
+++ b/notes.py
@@ -1,2 +1,2 @@
--- note
+++ b/fake.py
 x = 1
"""
    lines = parse_diff_lines(diff)
    assert lines["notes.py"] == {1, 2}
    assert "fake.py" not in lines


def test_summary_comment_marker_counts_as_posted() -> None:
    # A finding outside the diff is posted as a PR-level comment. Its marker must still block a repost.
    fp = fingerprint(GOOD["file"], GOOD["detected_pattern"], _reader(GOOD["file"], GOOD["line"]))
    summary_comment = {"body": f"`util.py` line 99 (not in this diff's lines):\n\nbody\n\n<!-- claude-review:fp={fp} -->"}
    posted = posted_markers([summary_comment])
    plan = plan_posts([dict(GOOD, line=99)], posted, parse_diff_lines(DIFF), _reader)
    assert [a for a, _, _ in plan] == ["skip"]


def test_previous_entry_reads_file_and_line_from_summary_comment() -> None:
    fp = "abcdef0123456789"
    comment = {"body": f"`util.py` line 99 (not in this diff's lines):\n\nbody\n\n<!-- claude-review:fp={fp} -->"}
    entry = previous_entry(comment)
    assert entry is not None
    assert (entry["file"], entry["line"], entry["fingerprint"]) == ("util.py", 99, fp)
