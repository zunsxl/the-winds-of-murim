"""Wave 1 scaffold for D5 SubZone_A (North Crest Lanes & Re-Graded Northern Moon-Gate Courtyard; ARCH-004).

Y-band partition: Y in [-28000, -15200) (50 lots: 46 existing + BLD_D5_093..096).
Owns connective FBX: SM_Conn_MasonryRetain_05.fbx.
Frozen read-only: SM_Conn_CourtyardWall_05.fbx, SM_Conn_OverheadSpan_05.fbx.
Wave 2 (ARCH-004) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "a"
Y_BAND_CM: Tuple[int, int] = (-28000, -15200)

OWNED_CONNECTIVES: Tuple[str, ...] = ("SM_Conn_MasonryRetain_05",)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_015": "NorthCrestBreakfast S15 G35",
    "STL_D5_016": "NorthCrestHerbSack S16 G41 G14",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_25": "BrewNorthCrestTea P14 A2:C11,M6,H3 P15",
    "SCN_D5_26": "ReelNorthSilkSkeins D12 A5:T12,I9 D19 P16",
    "SCN_D5_27": "GrindUpperInkstone P18 A6:O18,C10,I4 P19",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-004) builds SM_Conn_MasonryRetain_05; Wave 1 falls back to default connective builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-004) supplies bespoke 3-layer interior recipes for all 50 SubZone_A lots."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D5_015..016 & SCN_D5_25..27 so ARCH-003 builds cleanly."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-004) places SubZone_A lanterns, breakfast steam, and laundry sway anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-004) registers SubZone_A Cycles critique cameras (C3_SubZone_A_3A, C7_SubZone_A_North)."""
    return {}
