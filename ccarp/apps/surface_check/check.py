"""Check which configured surface satisfies a policy: residency first, then required features."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ccarp.core.config import load_config, load_policy, load_surface
from ccarp.core.residency import check_residency


@dataclass(frozen=True)
class Requirements:
    name: str
    residency: str
    requires: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Row:
    surface: str
    residency: str
    residency_reason: str
    features: dict[str, str]
    satisfies: bool


def load_requirements(path: Path) -> Requirements:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return Requirements(
        name=str(data["name"]),
        residency=str(data.get("residency", "none")),
        requires=tuple(data.get("requires", [])),
    )


def evaluate(config: dict[str, Any], requirements: Requirements) -> list[Row]:
    policy = load_policy(config, requirements.residency)
    rows: list[Row] = []
    for name in config["surfaces"]:
        surface = load_surface(config, name)
        verdict = check_residency(surface, policy)
        features = {feature: _feature_status(config, feature, surface.provider) for feature in requirements.requires}
        satisfies = verdict.ok and all(status == "supported" for status in features.values())
        rows.append(Row(name, verdict.label, verdict.reason, features, satisfies))
    return rows


def _feature_status(config: dict[str, Any], feature: str, provider: str) -> str:
    entry = config.get("features", {}).get(feature)
    if entry is None:
        return "unknown"
    return str(entry.get(provider, "unknown"))


def load_and_evaluate(policy_path: Path, config_path: Path | None = None) -> tuple[Requirements, list[Row]]:
    config = load_config(config_path) if config_path else load_config()
    requirements = load_requirements(policy_path)
    return requirements, evaluate(config, requirements)
