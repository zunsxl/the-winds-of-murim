"""Wave 1 scaffold for D1 SubZone_C (North Pier Yard & Rebuilt LM_BlackMarketDen; ARCH-007).

Owns connective FBXs: SM_Conn_CivicFocal_07, SM_Conn_MasonryRetain_07.
Owns landmark FBXs: SM_Landmark_BlackMarketDen_Ext, SM_Landmark_BlackMarketDen_Int.
Wave 2 (ARCH-007) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "c"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_CivicFocal_07",
    "SM_Conn_MasonryRetain_07",
)
OWNED_LANDMARKS: Tuple[str, ...] = (
    "SM_Landmark_BlackMarketDen_Ext",
    "SM_Landmark_BlackMarketDen_Int",
)

BASELINE_STALLS: Dict[str, str] = {
    "STL_D1_044": "CurioJadeTrinketStall S11 N10 G22",
    "STL_D1_045": "SpicedWineBraisedDuck S9 G35",
    "STL_D1_046": "BoltSilkDyePacketStall S12 N12 G24",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D1_33": "D1StageUnmarkedTrunks F8 A17:O5,I6 F9",
    "SCN_D1_34": "D1ServeNightWharfTea P3 A18:C3,M3,G9 P4",
    "SCN_D1_35": "D1DisplayPawnJadeTray G10 A21:I7,C4,T4 D2",
    "SCN_D1_36": "D1TendHarborWayShrine R1 A22:C5,O6,H1 R2",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-007) builds LM_BlackMarketDen & D1_SubZone_C connectives; Wave 1 falls back to defaults."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-007) supplies bespoke 3-layer interior recipes for D1_SubZone_C & LM_BlackMarketDen."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D1_044..046 & SCN_D1_33..36."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-007) places D1_SubZone_C lanterns, smuggler trunks, and shrine dressing."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-007) registers D1_SubZone_C Cycles critique cameras."""
    return {}
