"""Wave 1 scaffold for D3 SubZone_A (Customs Rim Lanes & West Guild Cross-Avenue; ARCH-011).

Owns connective FBXs: SM_Conn_CivicFocal_03, SM_Conn_OverheadSpan_03.
Frozen read-only: SM_Conn_Paifang_03, SM_Conn_MasonryRetain_03, SM_Landmark_CustomsHouse_{Ext,Int},
HUB_D3_01 odd stalls STL_D3_001..015.
Wave 2 (ARCH-011) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "a"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_CivicFocal_03",
    "SM_Conn_OverheadSpan_03",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D3_017": "WaxSealCustomsScribe S34:G49,G31,G55 G11",
    "STL_D3_018": "CourierSatchelScrollStall S35 G33 G15",
    "STL_D3_019": "BondedTeaBrickSample S28 G35 G17",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D3_15": "D3StampWestCustomsFolio F10 A25:O7,I8,G12 F11",
    "SCN_D3_16": "D3WeighBondedTeaCrates F12 A26:O8,G13 F13",
    "SCN_D3_17": "D3ServeCourierRelayTea P5 A29:C6,M4,O9 P6",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-011) builds owned D3_SubZone_A connectives; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-011) supplies bespoke 3-layer interior recipes for D3_SubZone_A."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D3_017..019 & SCN_D3_15..17."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-011) places D3_SubZone_A lanterns and guild-west street dressing."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-011) registers D3_SubZone_A Cycles critique cameras."""
    return {}
