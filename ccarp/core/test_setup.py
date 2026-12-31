"""Offline checks that the Bedrock client dependency is installed correctly."""

from importlib.metadata import version


def test_anthropic_is_below_v2() -> None:
    # Version 2 of the SDK can return a 400 error with Haiku 4.5 on Bedrock.
    major = int(version("anthropic").split(".")[0])
    assert major < 2, "anthropic must stay below 2 for Bedrock use"


def test_anthropic_bedrock_client_imports() -> None:
    from anthropic import AnthropicBedrock

    assert AnthropicBedrock is not None
