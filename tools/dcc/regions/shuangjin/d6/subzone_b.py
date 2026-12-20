"""Wave 1 scaffold for D6 SubZone_B (West Sea-Cliff Lookout Loop & Incense Kiln Courtyard; ARCH-019).

Owns no new connective/landmark FBXs (reuses SM_Conn_MasonryRetain_12, SM_Conn_Paifang_07, SM_Conn_CivicFocal_13 read-only).
Wave 2 (ARCH-019) replaces baseline stall/scene recipes and adds bespoke interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "b"
OWNED_CONNECTIVES: Tuple[str, ...] = ()
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D6_015": "SeaCliffPineNeedleTeaCart S9 G45",
    "STL_D6_016": "BeeswaxCandleWindLantern S3 R5",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D6_15": "D6LoadWestKilnIncense R13 A26:C28,O4,H10 R14",
    "SCN_D6_16": "D6TuneFogBellTimber F23 A29:I21,O5,T14 D18",
    "SCN_D6_17": "D6ServeSeaCliffTeaTray P30 A30:C29,M16,G27 P1",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-019) owns no standalone FBXs; returns False."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-019) supplies bespoke 3-layer interior recipes for D6_SubZone_B."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D6_015..016 & SCN_D6_15..17."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-019) places D6_SubZone_B sea-cliff lanterns and lookout dressing."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-019) registers D6_SubZone_B Cycles critique cameras."""
    return {}
