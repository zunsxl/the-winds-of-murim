"""Wave 2 D2 SubZone_D plugin hook (South Canal Produce Strip & Milling Court; ARCH-007)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "d"
OWNED_CONNECTIVES: Tuple[str, ...] = ()
OWNED_LANDMARKS: Tuple[str, ...] = ()

# Seeded Wave 1 baseline recipes for additive SubZone_D stalls & scenes (ARCH-001).
# Wave 2 (ARCH-007) replaces these with full bespoke non-modulo SubZone_D compositions.
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_096": "LotusProduce S10:G31,G32,G35 G37",
    "STL_D2_097": "Hawker S21 G38",
    "STL_D2_098": "MelonBaskets S28 G41 G43",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_41": "PauseBargeHampers N16 F26 G36 D9",
    "SCN_D2_42": "MillSoybeanCurd D14 A17:C18,M9,G42",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """SubZone_D reuses existing connectives read-only; returns False."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for SubZone_D buildings."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return stall, scene, and measured ground-bearing recipes for SubZone_D."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_D lanterns and site dressing during ARCH-009."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_D."""
    return {
        "C6_SubZone_D": {
            "locationCm": (-2200, 8650, 480),
            "targetCm": (-3100, 8350, 360),
            "lensMm": 28,
        },
    }
