"""Wave 1 scaffold for D4 SubZone_B (Mid Lantern Cross-Alleys, NEW SM_Conn_CivicFocal_13 & Rebuilt Lantern-Fork/Civic Stubs; ARCH-014).

Owns connective FBXs: SM_Conn_CivicFocal_13, SM_Conn_CivicFocal_10, SM_Conn_MasonryRetain_10
(SM_Conn_MasonryRetain_10 must preserve CONN_D4_048 FORK_CURB stair-tread/curb heights <= 0.5 cm per DEC-145).
Wave 2 (ARCH-014) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "b"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_CivicFocal_13",
    "SM_Conn_CivicFocal_10",
    "SM_Conn_MasonryRetain_10",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D4_046": "OiledPaperLotusLantern S22:C2,M2,C9,M7 A5",
    "STL_D4_047": "BambooShootBaoziCart S29 G36",
    "STL_D4_048": "HerbalLinimentSalveStall S23 G38 G29",
    "STL_D4_049": "LeatherBracerSwordTassel S5 G41 G30",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D4_31": "D4PourOperaSalonWine P19 A1:C17,M10,C18 P20",
    "SCN_D4_32": "D4FramePaintedLanterns F21 A2:I18,O21,C12 D12",
    "SCN_D4_33": "D4DryBrocadeCourtyard D13 A5:T12,I19 D14 P21",
    "SCN_D4_34": "D4GrindMartialSalveHerbs G22 A6:H5,C19,O22 D15",
    "SCN_D4_35": "D4ServeMidAlleyOolong P22 A9:C20,M11,G23 P23",
    "SCN_D4_36": "D4TendWaysideLanternPlinth R7 A10:C21,O23,H6 R8",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-014) builds owned D4_SubZone_B connectives; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-014) supplies bespoke 3-layer interior recipes for D4_SubZone_B."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D4_046..049 & SCN_D4_31..36."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-014) places D4_SubZone_B lanterns and mid-alley dressing."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-014) registers D4_SubZone_B Cycles critique cameras."""
    return {}
