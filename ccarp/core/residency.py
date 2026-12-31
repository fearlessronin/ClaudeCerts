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
        return _check_us_only(surface)
    return Verdict(False, f"unknown policy {policy.name!r}")


def _check_us_only(surface: Surface) -> Verdict:
    if surface.provider == "bedrock":
        return _check_bedrock_us(surface)
    if surface.provider == "anthropic":
        return _check_anthropic_us(surface)
    return Verdict(False, f"unknown provider {surface.provider!r}")


def _check_bedrock_us(surface: Surface) -> Verdict:
    region = surface.region or ""
    if not region.startswith("us-"):
        return Verdict(False, f"region {region} is outside the US")
    if surface.model_id.startswith("global."):
        return Verdict(False, "global. profile can route requests outside the US")
    if surface.model_id.startswith("us."):
        return Verdict(True, "us. profile routes only to US regions")
    return Verdict(False, "model ID has no us. profile prefix; routing is not pinned to the US")


def _check_anthropic_us(surface: Surface) -> Verdict:
    if surface.inference_geo == "us":
        return Verdict(True, "inference_geo is us")
    if surface.inference_geo is None:
        return Verdict(False, "inference_geo not set; the default routing is global")
    return Verdict(False, f"inference_geo is {surface.inference_geo}, not us")
