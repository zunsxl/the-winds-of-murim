"""Wave 1 scaffold for D4 SubZone_A (North Lantern Spine & Leveled Teahouse Forecourt HUB_D4_02; ARCH-013).

Owns connective FBXs: SM_Conn_MasonryRetain_04, SM_Conn_OverheadSpan_04.
Frozen read-only: SM_Landmark_GrandTeahouse_{Ext,Int}, protected Lantern-Fork pitches STL_D4_002..026, 032 & SCN_D4_12..15.
Wave 2 (ARCH-013) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "a"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_MasonryRetain_04",
    "SM_Conn_OverheadSpan_04",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D4_043": "SilkFanUmbrellaBooth S15 G31 G27",
    "STL_D4_044": "CandiedLotusAlmondCart S18:C1,M1,C8,M6 A1",
    "STL_D4_045": "OperaLibrettoMelonStall S1 G33 G28",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D4_25": "D4RoastNorthRidgeTea P14 A21:C12,M8,G19 P15",
    "SCN_D4_26": "D4PaintSilkFoldingFans G20 A22:O18,I15,T12 D8",
    "SCN_D4_27": "D4PlateOsmanthusSweets P16 A25:C13,M9,C14 P17",
    "SCN_D4_28": "D4AirOperaStageSilks D9 A26:T10,I16 D10 P18",
    "SCN_D4_29": "D4TunePipaForecourtBench G21 A29:I17,O19,C15 D11",
    "SCN_D4_30": "D4LightNorthLanternShrine R5 A30:C16,O20,H4 R6",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-013) builds owned D4_SubZone_A connectives; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-013) supplies bespoke 3-layer interior recipes for D4_SubZone_A."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D4_043..045 & SCN_D4_25..30."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-013) places D4_SubZone_A lanterns, Teahouse forecourt dressing, and motion anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-013) registers D4_SubZone_A Cycles critique cameras."""
    return {}
