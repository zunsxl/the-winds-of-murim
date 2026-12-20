"""Wave 1 scaffold for D1 SubZone_B (Arrival Quay Rim, Central Cross-Alley & NEW SM_Conn_MarketArcade_11; ARCH-006).

Owns connective FBX: SM_Conn_MarketArcade_11.
Frozen read-only: SM_Conn_MarketArcade_01, HUB_D1_01 (STL_D1_001..SCN_D1_01), SCN_D1_02.
Wave 2 (ARCH-006) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "b"
OWNED_CONNECTIVES: Tuple[str, ...] = ("SM_Conn_MarketArcade_11",)
OWNED_LANDMARKS: Tuple[str, ...] = ()

BASELINE_STALLS: Dict[str, str] = {
    "STL_D1_041": "ClamPorridgePorterStall S5 G33",
    "STL_D1_042": "OiledCloakRainHatStall S8 N8 G14",
    "STL_D1_043": "TeaBrickSteelyardStall S10:G50,G37,G54 G7",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D1_30": "D1TallyCentralTeaChests F4 A10:O3,G6 F5",
    "SCN_D1_31": "D1InspectSilkCrateDesk F6 A13:O4,I4,G8 F7",
    "SCN_D1_32": "D1CoilArrivalHawsers N7 A14:T4,I5 N9",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-006) builds SM_Conn_MarketArcade_11; Wave 1 falls back to default builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-006) supplies bespoke 3-layer interior recipes for D1_SubZone_B."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D1_041..043 & SCN_D1_30..32."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-006) places D1_SubZone_B lanterns and central cross-alley dressing."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-006) registers D1_SubZone_B Cycles critique cameras."""
    return {}
