"""Lab-only faults. The core library never reads these; the lab applies them before calling core."""

from __future__ import annotations

from dataclasses import replace

from ccarp.core.config import Surface

FAULTS = ("global_profile", "feature_on_bedrock")


def apply_global_profile(surface: Surface) -> Surface:
    """Swap the us. profile for the global. one on a Bedrock surface. The residency guard should log VIOLATION."""
    if surface.provider != "bedrock" or not surface.model_id.startswith("us."):
        return surface
    return replace(surface, model_id="global." + surface.model_id.removeprefix("us."))


def apply_fault(name: str | None, surface: Surface) -> Surface:
    if name == "global_profile":
        return apply_global_profile(surface)
    return surface
