"""Offline tests for surface_check: which surfaces satisfy a policy, and why."""

from pathlib import Path

from ccarp.apps.surface_check.check import (
    Requirements,
    Row,
    evaluate,
    load_and_evaluate,
    load_requirements,
)
from ccarp.core.config import load_config

SAMPLE = Path(__file__).resolve().parent / "samples" / "policy_us_only.yaml"


def rows_by_name(requirements: Requirements) -> dict[str, Row]:
    return {row.surface: row for row in evaluate(load_config(), requirements)}


def test_sample_policy_loads_name_residency_and_features() -> None:
    requirements = load_requirements(SAMPLE)
    assert requirements.name == "contract-analysis-us"
    assert requirements.residency == "us-only"
    assert requirements.requires == ("tool_use", "prompt_caching")


def test_only_us_pinned_surfaces_pass_us_only_residency() -> None:
    _, rows = load_and_evaluate(SAMPLE)
    by_name = {row.surface: row for row in rows}
    assert by_name["bedrock_us"].residency == "PASS"
    assert by_name["anthropic_us"].residency == "PASS"
    assert by_name["anthropic_api"].residency == "VIOLATION"


def test_a_surface_satisfying_residency_but_missing_a_feature_fails() -> None:
    requirements = Requirements("x", "us-only", ("files",))
    by_name = rows_by_name(requirements)
    # files is unsupported on Bedrock, so bedrock_us fails even though it passes residency.
    assert by_name["bedrock_us"].residency == "PASS"
    assert by_name["bedrock_us"].satisfies is False


def test_anthropic_api_with_supported_features_still_fails_residency() -> None:
    requirements = Requirements("x", "us-only", ("tool_use",))
    by_name = rows_by_name(requirements)
    assert by_name["anthropic_api"].satisfies is False


def test_unknown_feature_is_reported_as_unknown_not_supported() -> None:
    requirements = Requirements("x", "none", ("time_travel",))
    by_name = rows_by_name(requirements)
    assert by_name["bedrock_us"].features == {"time_travel": "unknown"}
    assert by_name["bedrock_us"].satisfies is False
