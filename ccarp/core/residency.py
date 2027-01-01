"""Residency guard: check a surface against a policy and log the verdict. It never blocks a call."""

from __future__ import annotations

from dataclasses import dataclass

from ccarp.core.config import Policy, Surface


@dataclass(frozen=True)
class Verdict:
    ok: bool
    reason: str

    @property
    def label(self) -> str:
        return "PASS" if self.ok else "VIOLATION"


def check_residency(surface: Surface, policy: Policy) -> Verdict:
    if policy.name == "none":
        return Verdict(True, "no residency policy")
    if policy.name == "us-only":
        return _check_geo(surface, geo="us")
    if policy.name == "eu-only":
        return _check_geo(surface, geo="eu")
    return Verdict(False, f"unknown policy {policy.name!r}")


def _check_geo(surface: Surface, geo: str) -> Verdict:
    """Check a surface routes only within one geography: "us" or "eu"."""
    if surface.provider == "bedrock":
        return _check_bedrock_geo(surface, geo)
    if surface.provider == "anthropic":
        return _check_anthropic_geo(surface, geo)
    return Verdict(False, f"unknown provider {surface.provider!r}")


def _check_bedrock_geo(surface: Surface, geo: str) -> Verdict:
    region = surface.region or ""
    if not region.startswith(f"{geo}-"):
        return Verdict(False, f"region {region} is outside the {geo.upper()}")
    if surface.model_id.startswith("global."):
        return Verdict(False, "global. profile can route requests outside the " + geo.upper())
    if surface.model_id.startswith(f"{geo}."):
        return Verdict(True, f"{geo}. profile routes only to {geo.upper()} regions")
    return Verdict(False, f"model ID has no {geo}. profile prefix; routing is not pinned to the {geo.upper()}")


def _check_anthropic_geo(surface: Surface, geo: str) -> Verdict:
    if geo == "eu":
        # inference_geo accepts only "us" and "global" on the Anthropic API.
        return Verdict(False, "the Anthropic API has no EU inference_geo")
    if surface.inference_geo == geo:
        return Verdict(True, f"inference_geo is {geo}")
    if surface.inference_geo is None:
        return Verdict(False, "inference_geo not set; the default routing is global")
    return Verdict(False, f"inference_geo is {surface.inference_geo}, not {geo}")


