"""Wave 2 D2 SubZone_E plugin hook (North Border Cartway & Shrine-Foot Terraces; ARCH-008)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "e"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MarketArcade_09",
    "SM_Conn_MasonryRetain_08",
    "SM_Conn_CourtyardWall_08",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

# Seeded Wave 1 baseline recipes for additive SubZone_E stalls & scenes (ARCH-001).
# Wave 2 (ARCH-008) replaces these with full bespoke non-modulo SubZone_E compositions.
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_099": "CourierProvisions S31 G44 D4",
    "STL_D2_100": "ShrineIncense S35 R4 G14",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_43": "SealCourierCart F28 A18:O16,O19,I14",
    "SCN_D2_44": "RestPilgrimBrazier R6 A22:C21,M14,T4",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Return True when SubZone_E builds ctx['mesh']; False delegates to baseline builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for SubZone_E buildings."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return stall, scene, and measured ground-bearing recipes for SubZone_E."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_E lanterns, Shrine-Foot incense anchor, and site dressing during ARCH-009."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_E."""
    return {
        "C10_ShrineFoot": {
            "locationCm": (1100, 14200, 740),
            "targetCm": (2150, 14650, 760),
            "lensMm": 28,
        },
    }
