"""Wave 2 modular per-sub-zone plugin registry for Shuangjin D5 (DEC-142, DEC-144)."""

from __future__ import annotations

from typing import Dict, Tuple

from regions.shuangjin import DistrictRegistry, REQUIRED_ENTRY_POINTS, install_district_api

SUBZONES: Tuple[str, ...] = ("a", "b", "c", "d")

# Protected HUB_D5_01 odd stalls (ArtSource/Shuangjin/CITY_PROGRESS.md, DEC-139).
PROTECTED_D5_IDS = frozenset(
    {f"STL_D5_{n:03d}" for n in range(1, 14, 2)} | {f"STL_D5_{n:03d}_Stock" for n in range(1, 14, 2)}
)

# Frozen read-only 3A anchor FBX silhouettes (never edited in Wave 1-3, DEC-139).
FROZEN_D5_FBXS = frozenset({"SM_Conn_CourtyardWall_05", "SM_Conn_OverheadSpan_05"})

# Wave 1 valid baseline recipes for v0.2.14 additive D5 stalls/scenes; overridden by Wave 2 ARCH-016/017.
V0214_BASELINE_STALLS: Dict[str, str] = {
    "STL_D5_025": "MountainHoneyTeaStall S1 G35",
    "STL_D5_026": "BambooShuttleYarnCart S9 G41 G14",
    "STL_D5_027": "OrchardPersimmonBasket S34:G50,G31,G52 G18",
    "STL_D5_028": "CrestChrysanthemumCart S5 G37",
}

V0214_BASELINE_SCENES: Dict[str, str] = {
    "SCN_D5_45": "D5AirFoothillIndigo D18 A6:T8,I10 D19 P12",
    "SCN_D5_46": "D5SteepNorthTerraceTea P13 A9:C14,M7,H4 P14",
    "SCN_D5_47": "D5CarveLoomShuttle F18 A10:I11,O9,T9 D20",
    "SCN_D5_48": "D5PourScholarWellTea P15 A13:C16,M8,O10 P16",
    "SCN_D5_49": "D5DryOrchardRobes D21 A14:T10,I12 D22 P17",
    "SCN_D5_50": "D5LightCrestWayShrine R3 A17:C17,O11,H5 R4",
}

_REGISTRY = DistrictRegistry(
    5, SUBZONES, PROTECTED_D5_IDS, FROZEN_D5_FBXS,
    baseline_stalls=V0214_BASELINE_STALLS, baseline_scenes=V0214_BASELINE_SCENES,
)
__all__ = [
    "SUBZONES", "PROTECTED_D5_IDS", "FROZEN_D5_FBXS", "REQUIRED_ENTRY_POINTS",
    "V0214_BASELINE_STALLS", "V0214_BASELINE_SCENES",
] + install_district_api(globals(), _REGISTRY)
