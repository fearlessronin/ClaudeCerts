"""Offline tests for the config loader. Uses the real config.yaml and no .env."""

import pytest

from ccarp.core.config import load_config, load_policy, load_surface


def test_config_lists_the_three_surfaces() -> None:
    config = load_config()
    assert set(config["surfaces"]) == {"bedrock_us", "anthropic_api", "anthropic_us"}


def test_bedrock_surface_reads_region_and_profile_prefix() -> None:
    surface = load_surface(load_config(), "bedrock_us")
    assert surface.provider == "bedrock"
    assert surface.region == "us-east-2"
    assert surface.model_id.startswith("us.")


def test_surface_with_null_price_has_no_price() -> None:
    config = {
        "surfaces": {
            "unpriced": {"provider": "anthropic", "model_id": "x", "inference_geo": "us", "price": None}
        }
    }
    assert load_surface(config, "unpriced").price is None


def test_surface_with_price_reads_input_and_output() -> None:
    price = load_surface(load_config(), "anthropic_api").price
    assert price is not None
    assert price.input == 1.00 and price.output == 5.00


def test_unknown_surface_names_the_configured_ones() -> None:
    with pytest.raises(KeyError, match="bedrock_us"):
        load_surface(load_config(), "nowhere")


def test_unknown_policy_is_rejected() -> None:
    with pytest.raises(KeyError, match="us-only"):
        load_policy(load_config(), "apac-only")


def test_aws_profile_comes_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_PROFILE", "lab-profile")
    assert load_surface(load_config(), "bedrock_us").aws_profile == "lab-profile"
