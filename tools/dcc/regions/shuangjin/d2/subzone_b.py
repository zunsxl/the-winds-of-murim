"""Wave 2 D2 SubZone_B plugin hook (North Canal Promenade & LM_CanalWarehouse; ARCH-005)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "b"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_Paifang_02",
    "SM_Conn_MarketArcade_02",
    "SM_Conn_CivicFocal_08",
)
OWNED_LANDMARKS: Tuple[str, ...] = (
    "SM_Landmark_CanalWarehouse_Ext",
    "SM_Landmark_CanalWarehouse_Int",
)

# Seeded Wave 1 baseline recipes for additive SubZone_B stalls & scenes (ARCH-001).
# Wave 2 (ARCH-005) replaces these with full bespoke non-modulo SubZone_B compositions.
BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_087": "CooperageRack S15 F6 G19",
    "STL_D2_088": "WarehouseTally S18:O5,G4,I8 F1",
    "STL_D2_089": "BrickTeaSample S22:G1,G2,C3 G9",
    "STL_D2_090": "FodderCart S19 F8 G21",
    "STL_D2_091": "SpiceBooth S26:G49,G51,G53 G11",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_35": "StageHoistBales F14 F22 A5:O6,I4",
    "SCN_D2_36": "CaulkCanalRope N14 A6:I9,O8 F9",
    "SCN_D2_37": "ChockFreightCart F32 A9:G26,O11 D12",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Return True when SubZone_B builds ctx['mesh']; False delegates to baseline builder."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for SubZone_B buildings & LM_CanalWarehouse."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return stall, scene, and measured ground-bearing recipes for SubZone_B."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_B lanterns, hoist lights, and site dressing during ARCH-009."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_B."""
    return {
        "C4_SubZone_B": {
            "locationCm": (-1800, -4900, 480),
            "targetCm": (-400, -5000, 380),
            "lensMm": 28,
        },
        "C8_WarehouseQuay": {
            "locationCm": (-2200, -6800, 450),
            "targetCm": (-2200, -9400, 560),
            "lensMm": 26,
        },
        "C9_WarehouseHoist": {
            "locationCm": (-2200, -10950, 420),
            "targetCm": (-2200, -9800, 520),
            "lensMm": 24,
        },
    }
