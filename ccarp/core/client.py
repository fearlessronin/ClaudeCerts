"""Client factory: build the right SDK client for a configured surface."""

from __future__ import annotations

from typing import Any

from anthropic import Anthropic, AnthropicBedrock

from ccarp.core.config import Surface


def make_client(surface: Surface) -> Any:
    """Return an Anthropic or AnthropicBedrock client. Keys come from the environment."""
    if surface.provider == "bedrock":
        return AnthropicBedrock(aws_region=surface.region, aws_profile=surface.aws_profile)
    if surface.provider == "anthropic":
        return Anthropic()
    raise ValueError(f"unknown provider {surface.provider!r}")


def request_extras(surface: Surface) -> dict[str, Any]:
    """Extra request fields for a surface. inference_geo is only sent when it is set."""
    if surface.provider == "anthropic" and surface.inference_geo:
        return {"extra_body": {"inference_geo": surface.inference_geo}}
    return {}
