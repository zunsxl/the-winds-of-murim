"""Wave 2 modular per-sub-zone plugin registry for Shuangjin D6 Harbor Shrine & Signal Tower (DEC-144, DEC-145, DEC-147)."""

from __future__ import annotations

from typing import Tuple

from regions.shuangjin import DistrictRegistry, REQUIRED_ENTRY_POINTS, install_district_api

SUBZONES: Tuple[str, ...] = ("a", "b", "c")

# Protected HUB_D6_02 even ShrineProcession stands (ArtSource/Shuangjin/CITY_PROGRESS.md, DEC-144).
# Odd HUB_D6_01 stands (STL_D6_001..011) are owner-authorized for 6A votive enrichment in ARCH-018.
PROTECTED_D6_IDS = frozenset(
    {f"STL_D6_{n:03d}" for n in range(2, 13, 2)} | {f"STL_D6_{n:03d}_Stock" for n in range(2, 13, 2)}
)

# Frozen read-only D6 ShrineProcession & Harbor Shrine landmark FBXs (DEC-144).
FROZEN_D6_FBXS = frozenset(
    {
        "SM_Conn_Paifang_06", "SM_Conn_MasonryRetain_06",
        "SM_Landmark_HarborShrine_Ext", "SM_Landmark_HarborShrine_Int",
        "SM_Landmark_SignalTower_Ext", "SM_Landmark_SignalTower_Int",
    }
)

_REGISTRY = DistrictRegistry(6, SUBZONES, PROTECTED_D6_IDS, FROZEN_D6_FBXS)
__all__ = ["SUBZONES", "PROTECTED_D6_IDS", "FROZEN_D6_FBXS", "REQUIRED_ENTRY_POINTS"] + install_district_api(
    globals(), _REGISTRY
)
