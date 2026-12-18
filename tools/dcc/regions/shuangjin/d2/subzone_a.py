"""Wave 2 D2 SubZone_A plugin hook (Grand Canal Bazaar Square Rim & Timber Footbridge; ARCH-004)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "a"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MarketArcade_03",
    "SM_Conn_CivicFocal_02",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

# Seeded Wave 1 baseline recipes for additive SubZone_A stalls & scenes (ARCH-001).
# Wave 2 (ARCH-004) replaces these with full bespoke non-modulo SubZone_A compositions.
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_085": "IndigoSwatch S14:T5,G12,I7 A7",
    "STL_D2_086": "Hawker S13 G34",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_33": "DipIndigoVats D11 A1:T5,T8 G12",
    "SCN_D2_34": "BrewBridgeKettle A2:C3,M3,C5 D6 G18",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Return True when SubZone_A builds ctx['mesh']; False delegates to baseline builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for SubZone_A buildings."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return stall, scene, and measured ground-bearing recipes for SubZone_A."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_A lanterns, motion anchors, and site dressing during ARCH-009."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_A."""
    return {
        "C3_SubZone_A": {
            "locationCm": (-4400, -1400, 460),
            "targetCm": (-3600, 600, 340),
            "lensMm": 28,
        },
    }
