"""Offline tests for the client factory. No network calls: only client objects are built."""

from anthropic import Anthropic, AnthropicBedrock

from ccarp.core.client import make_client, request_extras
from ccarp.core.config import Surface


def test_bedrock_surface_builds_bedrock_client() -> None:
    surface = Surface("b", "bedrock", "us-east-2", "us.x", None, None, "default")
    client = make_client(surface)
    assert isinstance(client, AnthropicBedrock)


def test_anthropic_surface_builds_anthropic_client() -> None:
    surface = Surface("a", "anthropic", None, "claude-haiku-5-5", "us", None, None)
    client = make_client(surface)
    assert isinstance(client, Anthropic)


def test_inference_geo_is_sent_only_when_set() -> None:
    with_geo = Surface("a", "anthropic", None, "m", "us", None, None)
    without_geo = Surface("a", "anthropic", None, "m", None, None, None)
    assert request_extras(with_geo) == {"extra_body": {"inference_geo": "us"}}
    assert request_extras(without_geo) == {}


def test_bedrock_surface_sends_no_inference_geo() -> None:
    surface = Surface("b", "bedrock", "us-east-2", "us.x", None, None, "default")
    assert request_extras(surface) == {}
