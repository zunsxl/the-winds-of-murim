"""Wave 1 scaffold for D6 SubZone_C (East Ridge Village, East Headland Extension & South Crest Walk; ARCH-020).

Owns connective FBXs: SM_Conn_CivicFocal_12, SM_Conn_OverheadSpan_12
(SM_Conn_CivicFocal_12 must remain inside its existing (154, 154, 96) cm catalog span per DEC-145).
Wave 2 (ARCH-020) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "c"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_CivicFocal_12",
    "SM_Conn_OverheadSpan_12",
)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D6_017": "EastRidgeWoodenAmulet S6:G4,G7,O6 R7",
    "STL_D6_018": "PlateauPlumPilgrimCanteen S17 R9",
    "STL_D6_019": "SouthCliffSteamedBunCart S13 G46",
    "STL_D6_020": "HeadlandChestnutIncense S17 G47",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D6_18": "D6CarveEastRidgeVotives G28 A1:O7,I22,H11 R15",
    "SCN_D6_19": "D6DryAbbotCourtyardRobes D19 A2:T16,I23 D20 P2",
    "SCN_D6_20": "D6SteepHeadlandHerbTea P3 A5:C30,M17,H12 P4",
    "SCN_D6_21": "D6DipCliffBeeswaxCandles R16 A6:C31,O8,H13 R17",
    "SCN_D6_22": "D6ServeCrestNoodleBowls P5 A9:C32,M18,G29 P6",
    "SCN_D6_23": "D6ChiselCliffSteleStone F24 A10:I24,O9,C4 D21",
    "SCN_D6_24": "D6OfferEastCrossWayShrine R18 A13:C1,O10,H14 R19",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-020) builds owned D6_SubZone_C connectives; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-020) supplies bespoke 3-layer interior recipes for D6_SubZone_C."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D6_017..020 & SCN_D6_18..24."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-020) places D6_SubZone_C lanterns, headland dressing, and motion anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-020) registers D6_SubZone_C Cycles critique cameras."""
    return {}
