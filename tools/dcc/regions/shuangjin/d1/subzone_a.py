"""Wave 1 scaffold for D1 SubZone_A (South Shipyard, Net-Drying Quay & Northern Freight Infill; ARCH-005).

Owns connective FBXs: SM_Conn_CivicFocal_01, SM_Conn_MasonryRetain_01, SM_Conn_OverheadSpan_01.
Wave 2 (ARCH-005) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "a"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_CivicFocal_01",
    "SM_Conn_MasonryRetain_01",
    "SM_Conn_OverheadSpan_01",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D1_037": "ShipyardOakumPitch S4 N1 G12",
    "STL_D1_038": "OysterGingerBrothCart S1 G31",
    "STL_D1_039": "HempHawserPulleyBench S3 N5 G19",
    "STL_D1_040": "SmokedHerringKelpStall S6:G49,G31,G53 G4",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D1_25": "D1CaulkShipRibFrame F1 A1:I1,O1,T1 N2",
    "SCN_D1_26": "D1RollCaskCooperage F2 A2:O2,C2,I2 F3",
    "SCN_D1_27": "D1MendShipyardSeine N3 A5:T2,I3 N4",
    "SCN_D1_28": "D1SortKelpSaltRacks G3 A6:G4,C1,M1 N6",
    "SCN_D1_29": "D1PourShipwrightTea P1 A9:C2,M2,G5 P2",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-005) builds owned D1_SubZone_A connectives; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-005) supplies bespoke 3-layer interior recipes for D1_SubZone_A."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D1_037..040 & SCN_D1_25..29."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-005) places D1_SubZone_A quay lanterns, curb skirts, and motion anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-005) registers D1_SubZone_A Cycles critique cameras."""
    return {}
