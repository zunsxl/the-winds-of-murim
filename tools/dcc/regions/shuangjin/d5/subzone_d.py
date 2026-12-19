"""Wave 1 scaffold for D5 SubZone_D (Southern Orchard Terraces & Harbor-View Crest Overlook; ARCH-007).

Y-band partition: Y in [+6200, +16000] (17 lots: 12 existing + BLD_D5_106..110).
Owns connective FBX: SM_Conn_MasonryRetain_11.fbx (new SJ0213).
Wave 2 (ARCH-007) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "d"
Y_BAND_CM: Tuple[int, int] = (6200, 16001)

OWNED_CONNECTIVES: Tuple[str, ...] = ("SM_Conn_MasonryRetain_11",)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_022": "OrchardOsmanthusTea S22:G52,G31,G55 G34",
    "STL_D5_023": "OrchardPersimmonDry S23 G45 G36",
    "STL_D5_024": "CrestChestnutKettle S24 G48",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_38": "PackOrchardPickleJars D22 A9:G43,C24,M16 P17",
    "SCN_D5_39": "AirClanLoomShuttle D26 A13:T22,I19 D27",
    "SCN_D5_40": "PourMidOrchardTea P24 A17:C25,M18,G44",
    "SCN_D5_41": "PressBambooPaperSheets D28 A21:O21,T16,I20",
    "SCN_D5_42": "MendLanternWoodblocks D14 A25:I21,O22,G27",
    "SCN_D5_43": "OfferCrestCloisterIncense R16 P18 A29:C27,M19",
    "SCN_D5_44": "SteepHarborCrestTea P19 A30:C29,M20,O24 P20",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-007) builds SM_Conn_MasonryRetain_11."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-007) supplies bespoke 3-layer interior recipes for all 17 SubZone_D lots."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D5_022..024 & SCN_D5_38..44 so ARCH-003 builds cleanly."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-007) places overlook newel lanterns, tea steam, and crest cloister brazier props."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-007) registers SubZone_D Cycles critique cameras (C8_SubZone_D_Orchard, C9_SubZone_D_Crest)."""
    return {}
