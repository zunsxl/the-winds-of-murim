"""Wave 1 scaffold for D5 SubZone_B (Lower Alley Well Square & Central Cross-Terrace Steps; ARCH-005).

Y-band partition: Y in [-15200, -3200) (22 lots: 18 existing + BLD_D5_097..100).
Owns connective FBXs: SM_Conn_Paifang_05.fbx, SM_Conn_OverheadSpan_11.fbx, SM_Conn_CivicFocal_11.fbx.
Protected zero-drift: STL_D5_001, 003, 005, 007, 009, 011, 013 (+ their _Stock keys).
Wave 2 (ARCH-005) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "b"
Y_BAND_CM: Tuple[int, int] = (-15200, -3200)

OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_Paifang_05",
    "SM_Conn_OverheadSpan_11",
    "SM_Conn_CivicFocal_11",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_017": "MidTerraceTeaLeaf S17 G36 G18",
    "STL_D5_018": "LoomStepsTofuSteam S18:G50,G37,G53 G22",
    "STL_D5_019": "UpperHerbBundles S19 G42 G26",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_28": "SortMidTerraceLeaves P21 A10:G38,H6 D15",
    "SCN_D5_29": "LightWellCisternIncense R10 P22 A14:C16,I11",
    "SCN_D5_30": "PressMorningSoyCurd D16 A18:M13,C19 D4",
    "SCN_D5_31": "AirUpperHerbBundles D24 A21:H8,T16,I14 P25",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-005) builds Paifang_05, OverheadSpan_11, and CivicFocal_11."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-005) supplies bespoke 3-layer interior recipes for all 22 SubZone_B lots."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D5_017..019 & SCN_D5_28..31 so ARCH-003 builds cleanly."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-005) places SubZone_B lanterns, tofu steam, and cistern incense anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-005) registers SubZone_B Cycles critique cameras (C4_SubZone_B_Well)."""
    return {}
