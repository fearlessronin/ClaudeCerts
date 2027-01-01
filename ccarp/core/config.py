"""Load the lab config and turn it into small typed settings objects."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"


def load_env(path: Path = REPO_ROOT / ".env") -> None:
    """Load .env into the environment, if it exists. Values are never printed."""
    load_dotenv(path, override=False)


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_write: float = 0.0  # 5-minute cache write, per million tokens
    cache_read: float = 0.0  # cache read, per million tokens


@dataclass(frozen=True)
class Surface:
    name: str
    provider: str  # "bedrock" or "anthropic"
    region: str | None
    model_id: str
    inference_geo: str | None
    price: Price | None
    aws_profile: str | None = None
    price_multiplier: float = 1.0  # for example 1.1 for inference_geo "us"


@dataclass(frozen=True)
class Policy:
    name: str


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"{path} must hold a mapping at the top level")
    return data


def load_surface(config: dict[str, Any], name: str) -> Surface:
    raw = config["surfaces"].get(name)
    if raw is None:
        known = ", ".join(sorted(config["surfaces"]))
        raise KeyError(f"unknown surface {name!r}; configured: {known}")
    price = raw.get("price")
    # AWS_PROFILE is read from the environment, never stored in the config.
    profile = os.environ.get("AWS_PROFILE") if raw["provider"] == "bedrock" else None
    return Surface(
        name=name,
        provider=raw["provider"],
        region=raw.get("region"),
        model_id=raw["model_id"],
        inference_geo=raw.get("inference_geo"),
        price=_read_price(price) if price else None,
        aws_profile=profile or ("default" if raw["provider"] == "bedrock" else None),
        price_multiplier=float(raw.get("price_multiplier", 1.0)),
    )


def _read_price(raw: dict[str, Any]) -> Price:
    return Price(
        input=float(raw["input"]),
        output=float(raw["output"]),
        cache_write=float(raw.get("cache_write", 0.0)),
        cache_read=float(raw.get("cache_read", 0.0)),
    )


@dataclass(frozen=True)
class Model:
    name: str
    model_id: str
    price: Price
    min_cache_tokens: int  # a shorter prefix is never cached
    effort: str | None  # sent as output_config.effort; None means not sent

    def as_surface(self) -> Surface:
        """The same model as an Anthropic API surface with global routing, for the shared client."""
        return Surface(name=self.name, provider="anthropic", region=None, model_id=self.model_id,
                       inference_geo=None, price=self.price)


def load_model(config: dict[str, Any], name: str) -> Model:
    raw = config.get("models", {}).get(name)
    if raw is None:
        known = ", ".join(sorted(config.get("models", {})))
        raise KeyError(f"unknown model {name!r}; configured: {known}")
    return Model(name=name, model_id=raw["model_id"], price=_read_price(raw["price"]),
                 min_cache_tokens=int(raw["min_cache_tokens"]), effort=raw.get("effort"))


def load_policy(config: dict[str, Any], name: str) -> Policy:
    if name not in config["policies"]:
        known = ", ".join(sorted(config["policies"]))
        raise KeyError(f"unknown residency policy {name!r}; configured: {known}")
    return Policy(name=name)
