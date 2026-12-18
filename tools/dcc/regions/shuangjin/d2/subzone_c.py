"""Wave 2 D2 SubZone_C plugin hook (Cross-Canal Tea Arcade & East Terrace Alley; ARCH-006)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "c"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MasonryRetain_02",
    "SM_Conn_CourtyardWall_02",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

# Seeded Wave 1 baseline recipes for additive SubZone_C stalls & scenes (ARCH-001).
# Wave 2 (ARCH-006) replaces these with full bespoke non-modulo SubZone_C compositions.
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_092": "CeladonTasting S6:C2,C4,M4 G33",
    "STL_D2_093": "PorcelainGrading S27 F16 G15",
    "STL_D2_094": "OolongRoast S30:G3,G5,C5 G20",
    "STL_D2_095": "BrocadeTrim S34:T3,T6,I4 G24",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_38": "SimmerCeladonTea A10:C10,C11,M6 P5",
    "SCN_D2_39": "PaintCobaltGlaze A13:C14,C15,I11 D16",
    "SCN_D2_40": "StretchBrocadeSieve D18 A14:T1,H3 P11",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Return True when SubZone_C builds ctx['mesh']; False delegates to baseline builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for SubZone_C buildings."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return stall, scene, and measured ground-bearing recipes for SubZone_C."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_C garlands, celadon steam anchors, and site dressing during ARCH-009."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_C."""
    return {
        "C5_SubZone_C": {
            "locationCm": (-350, -250, 480),
            "targetCm": (-250, 2200, 420),
            "lensMm": 28,
        },
        "C7_LargestVoid": {
            "locationCm": (4350, -900, 620),
            "targetCm": (5050, 3200, 520),
            "lensMm": 26,
        },
    }
