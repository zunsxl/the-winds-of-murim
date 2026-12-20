"""Wave 1 scaffold for D6 SubZone_A (Pilgrim Stairway HUB_D6_01 Odd Stands & Shrine-Approach Stubs; ARCH-018).

Owns connective FBXs: SM_Conn_CivicFocal_06, SM_Conn_OverheadSpan_06
(SM_Conn_CivicFocal_06 must remain inside its existing (62, 62, 137) cm catalog span per DEC-145).
Frozen read-only: SM_Conn_Paifang_06, SM_Conn_MasonryRetain_06, SM_Landmark_HarborShrine_{Ext,Int},
SM_Landmark_SignalTower_{Ext,Int}, and HUB_D6_02 even stands STL_D6_002..012.
Wave 2 (ARCH-018) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "a"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_CivicFocal_06",
    "SM_Conn_OverheadSpan_06",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D6_013": "SandalwoodPrayerCalligraphy S35 R1",
    "STL_D6_014": "RedSilkBlessingBellStand S13 R3",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D6_13": "D6TiePilgrimVotiveSlips R11 A22:O3,C26,H9 R12",
    "SCN_D6_14": "D6PourStairwayRestTea P28 A25:C27,M15,G26 P29",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-018) builds owned D6_SubZone_A connectives; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-018) supplies bespoke 3-layer interior recipes for D6_SubZone_A."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D6_013..014 & SCN_D6_13..14."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-018) places D6_SubZone_A votive lanterns and pilgrim stairway dressing."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-018) registers D6_SubZone_A Cycles critique cameras."""
    return {}
