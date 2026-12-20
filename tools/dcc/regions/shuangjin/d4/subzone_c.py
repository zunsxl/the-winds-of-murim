"""Wave 1 scaffold for D4 SubZone_C (Martial Hall Forecourt HUB_D4_03, South Lantern Cross & Rebuilt LM_MartialHall; ARCH-015).

Owns connective FBX: SM_Conn_OverheadSpan_10.
Owns landmark FBXs: SM_Landmark_MartialHall_Ext, SM_Landmark_MartialHall_Int.
Wave 2 (ARCH-015) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "c"
OWNED_CONNECTIVES: Tuple[str, ...] = ("SM_Conn_OverheadSpan_10",)
OWNED_LANDMARKS: Tuple[str, ...] = (
    "SM_Landmark_MartialHall_Ext",
    "SM_Landmark_MartialHall_Int",
)

BASELINE_STALLS: Dict[str, str] = {
    "STL_D4_050": "WhetstoneTrainingSword S27 G43 G32",
    "STL_D4_051": "MuttonSkewerLanternCart S33 G44",
    "STL_D4_052": "PlumWinePeanutTavern S30:C3,M3,C10,M8 A9",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D4_37": "D4FitJianScabbardBench F22 A13:I20,O24,T13 D16",
    "SCN_D4_38": "D4ServeLateDumplingSoup P24 A14:C22,M12,C1 P25",
    "SCN_D4_39": "D4LayStorytellerTeaTable G25 A17:C23,O1,M13 D17",
    "SCN_D4_40": "D4SteepMartialCourtTea P26 A18:C24,M14,H7 P27",
    "SCN_D4_41": "D4BurnMartialHonorIncense R9 A21:C25,O2,H8 R10",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-015) builds LM_MartialHall & SM_Conn_OverheadSpan_10; Wave 1 falls back to defaults."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-015) supplies bespoke 3-layer interior recipes for D4_SubZone_C & LM_MartialHall."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D4_050..052 & SCN_D4_37..41."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-015) places D4_SubZone_C lanterns, Martial Hall forecourt props, and motion anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-015) registers D4_SubZone_C Cycles critique cameras."""
    return {}
