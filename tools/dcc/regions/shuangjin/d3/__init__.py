"""Four-zone disjoint Wave 2-5 plugin registry for Shuangjin D3 Guild & Maritime Customs (DEC-153)."""

from __future__ import annotations

from typing import Tuple

from regions.shuangjin import DistrictRegistry, REQUIRED_ENTRY_POINTS, install_district_api

SUBZONES: Tuple[str, ...] = ("guild_west", "customs_ave", "silver_exchange", "east_quarter")

# Protected HUB_D3_01 odd stalls (ArtSource/Shuangjin/CITY_PROGRESS.md, DEC-144, DEC-151).
PROTECTED_D3_IDS = frozenset(
    {f"STL_D3_{n:03d}" for n in range(1, 16, 2)} | {f"STL_D3_{n:03d}_Stock" for n in range(1, 16, 2)}
)

# Frozen read-only D3 Customs Weighing Yard & Customs House FBXs (DEC-144, DEC-151).
FROZEN_D3_FBXS = frozenset(
    {"SM_Conn_Paifang_03", "SM_Conn_MasonryRetain_03", "SM_Landmark_CustomsHouse_Ext", "SM_Landmark_CustomsHouse_Int"}
)

_REGISTRY = DistrictRegistry(3, SUBZONES, PROTECTED_D3_IDS, FROZEN_D3_FBXS)
__all__ = ["SUBZONES", "PROTECTED_D3_IDS", "FROZEN_D3_FBXS", "REQUIRED_ENTRY_POINTS"] + install_district_api(
    globals(), _REGISTRY
)
