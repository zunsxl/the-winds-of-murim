"""Wave 1 scaffold for D5 SubZone_C (Terraced Weaver & Scholar Garden Court & Second Moon Gate; ARCH-006).

Y-band partition: Y in [-3200, +6200) (21 lots: 16 existing + BLD_D5_101..105).
Owns connective FBXs: SM_Conn_MarketArcade_10.fbx (new SJ0213), SM_Conn_CivicFocal_05.fbx, SM_Conn_CourtyardWall_11.fbx.
Wave 2 (ARCH-006) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "c"
Y_BAND_CM: Tuple[int, int] = (-3200, 6200)

OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MarketArcade_10",
    "SM_Conn_CivicFocal_05",
    "SM_Conn_CourtyardWall_11",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_020": "LowerBasketryStall S20 G44 G29",
    "STL_D5_021": "UpperScholarBonsai S21 G46 G32",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_32": "WeaveReedBaskets D18 A22:T20,I15 P26",
    "SCN_D5_33": "SetCloisterWeiqiTea P27 A25:C20,M14,O19",
    "SCN_D5_34": "RinseCourtWellLinen D23 P28 A26:T16,I16",
    "SCN_D5_35": "HangIndigoSkeins D25 A29:T12,I17 D21 P29",
    "SCN_D5_36": "TendSouthMoonAltar R14 P30 A1:C22,M15",
    "SCN_D5_37": "TrimUpperStoneBonsai P13 A5:I18,G39 D17",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-006) builds MarketArcade_10, rebuilt CivicFocal_05, and CourtyardWall_11."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-006) supplies bespoke 3-layer interior recipes for all 21 SubZone_C lots."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D5_020..021 & SCN_D5_32..37 so ARCH-003 builds cleanly."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-006) places CloisterCourt_* under-rafter props, lanterns, and bamboo-garden incense."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-006) registers SubZone_C Cycles critique cameras (C5_SubZone_C_Court, C6_SubZone_C_Gate2)."""
    return {}
