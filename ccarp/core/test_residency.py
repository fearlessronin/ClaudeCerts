"""Offline tests for the residency guard: each rule, both providers, and the faults it must catch."""

from ccarp.core.config import Policy, Surface
from ccarp.core.residency import check_residency

US_ONLY = Policy(name="us-only")
NONE = Policy(name="none")


def bedrock(model_id: str, region: str = "us-east-2") -> Surface:
    return Surface("b", "bedrock", region, model_id, None, None, "default")


def anthropic(inference_geo: str | None, model_id: str = "claude-haiku-5-5") -> Surface:
    return Surface("a", "anthropic", None, model_id, inference_geo, None, None)


def test_no_policy_always_passes() -> None:
    verdict = check_residency(bedrock("global.anthropic.x"), NONE)
    assert verdict.ok and verdict.label == "PASS"


def test_us_profile_in_us_region_passes_under_us_only() -> None:
    verdict = check_residency(bedrock("us.anthropic.claude-haiku-4-5-20251001-v1:0"), US_ONLY)
    assert verdict.ok


def test_global_profile_is_a_violation_under_us_only() -> None:
    verdict = check_residency(bedrock("global.anthropic.claude-haiku-4-5-20251001-v1:0"), US_ONLY)
    assert not verdict.ok
    assert verdict.label == "VIOLATION"
    assert "global" in verdict.reason


def test_non_us_region_is_a_violation() -> None:
    verdict = check_residency(bedrock("us.anthropic.x", region="eu-west-1"), US_ONLY)
    assert not verdict.ok
    assert "outside the US" in verdict.reason


def test_bare_model_id_without_profile_is_a_violation() -> None:
    verdict = check_residency(bedrock("anthropic.claude-haiku-4-5-20251001-v1:0"), US_ONLY)
    assert not verdict.ok


def test_anthropic_inference_geo_us_passes() -> None:
    assert check_residency(anthropic("us"), US_ONLY).ok


def test_anthropic_unset_inference_geo_is_a_violation() -> None:
    verdict = check_residency(anthropic(None, model_id="claude-haiku-4-5-20251001"), US_ONLY)
    assert not verdict.ok
    assert "global" in verdict.reason


def test_anthropic_non_us_inference_geo_is_a_violation() -> None:
    assert not check_residency(anthropic("eu"), US_ONLY).ok


EU_ONLY = Policy(name="eu-only")


def test_eu_profile_in_eu_region_passes_under_eu_only() -> None:
    verdict = check_residency(bedrock("eu.anthropic.x", region="eu-west-1"), EU_ONLY)
    assert verdict.ok


def test_us_profile_is_a_violation_under_eu_only() -> None:
    verdict = check_residency(bedrock("us.anthropic.x", region="us-east-2"), EU_ONLY)
    assert not verdict.ok
    assert "outside the EU" in verdict.reason


def test_global_profile_is_a_violation_under_eu_only() -> None:
    assert not check_residency(bedrock("global.anthropic.x", region="eu-west-1"), EU_ONLY).ok


def test_anthropic_api_has_no_eu_route_even_with_inference_geo_eu() -> None:
    verdict = check_residency(anthropic("eu"), EU_ONLY)
    assert not verdict.ok
    assert verdict.reason == "the Anthropic API has no EU inference_geo"


def test_anthropic_api_unset_inference_geo_is_a_violation_under_eu_only() -> None:
    verdict = check_residency(anthropic(None, model_id="claude-haiku-4-5-20251001"), EU_ONLY)
    assert not verdict.ok
    assert verdict.reason == "the Anthropic API has no EU inference_geo"


def test_anthropic_inference_geo_us_is_a_violation_under_eu_only() -> None:
    assert not check_residency(anthropic("us"), EU_ONLY).ok
