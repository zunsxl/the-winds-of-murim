"""Wave 2 modular per-sub-zone plugin registry for Shuangjin D4 Lantern & Grand Teahouse Street (DEC-144, DEC-145, DEC-147)."""

from __future__ import annotations

from typing import Tuple

from regions.shuangjin import DistrictRegistry, REQUIRED_ENTRY_POINTS, install_district_api

SUBZONES: Tuple[str, ...] = ("a", "b", "c")

# Protected D4 Lantern Street west strip & Lantern Fork dining pitches (CITY_PROGRESS.md, DEC-145).
_PROTECTED_D4_STALL_NUMS = (2, 5, 8, 11, 14, 17, 20, 23, 26, 32)
PROTECTED_D4_IDS = frozenset(
    {f"STL_D4_{n:03d}" for n in _PROTECTED_D4_STALL_NUMS}
    | {f"STL_D4_{n:03d}_Stock" for n in _PROTECTED_D4_STALL_NUMS}
    | {"SCN_D4_12", "SCN_D4_13", "SCN_D4_14", "SCN_D4_15"}
)

# Frozen read-only D4 Grand Teahouse landmark FBXs (DEC-144).
FROZEN_D4_FBXS = frozenset({"SM_Landmark_GrandTeahouse_Ext", "SM_Landmark_GrandTeahouse_Int"})

_REGISTRY = DistrictRegistry(4, SUBZONES, PROTECTED_D4_IDS, FROZEN_D4_FBXS)
__all__ = ["SUBZONES", "PROTECTED_D4_IDS", "FROZEN_D4_FBXS", "REQUIRED_ENTRY_POINTS"] + install_district_api(
    globals(), _REGISTRY
)
