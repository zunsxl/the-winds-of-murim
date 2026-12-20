"""Wave 2 modular per-sub-zone plugin registry for Shuangjin D1 Twin-Ford Wharves (DEC-144, DEC-147)."""

from __future__ import annotations

from typing import Tuple

from regions.shuangjin import DistrictRegistry, REQUIRED_ENTRY_POINTS, install_district_api

SUBZONES: Tuple[str, ...] = ("a", "b", "c")

# Protected D1 arrival quay & freight pier IDs (ArtSource/Shuangjin/CITY_PROGRESS.md, DEC-144).
PROTECTED_D1_IDS = frozenset({"STL_D1_001", "STL_D1_001_Stock", "SCN_D1_01", "SCN_D1_02"})

# Frozen read-only D1 arrival arcade mesh (DEC-144).
FROZEN_D1_FBXS = frozenset({"SM_Conn_MarketArcade_01"})

_REGISTRY = DistrictRegistry(1, SUBZONES, PROTECTED_D1_IDS, FROZEN_D1_FBXS)
__all__ = ["SUBZONES", "PROTECTED_D1_IDS", "FROZEN_D1_FBXS", "REQUIRED_ENTRY_POINTS"] + install_district_api(
    globals(), _REGISTRY
)
