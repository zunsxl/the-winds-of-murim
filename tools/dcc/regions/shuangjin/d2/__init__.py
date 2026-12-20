"""Wave 2 modular per-sub-zone plugin registry for Shuangjin D2 (DEC-137, DEC-144, DEC-145).

Owner-authorized DEC-144/DEC-145 surgical seam:
- Allows `BLD_D2_065_Sp_01` ground-floor interior enrichment to full 5B commercial depth
  (`ARCH-009` in `d2/subzone_d.py`).
- Strictly preserves `BLD_D2_065_Front` exterior apron and frozen `SM_Conn_MarketArcade_04.fbx`.
"""

from __future__ import annotations

from typing import Dict, Tuple

from regions.shuangjin import DistrictRegistry, REQUIRED_ENTRY_POINTS, install_district_api

SUBZONES: Tuple[str, ...] = ("a", "b", "c", "d", "e")

# Protected D2 stall/scene IDs (ArtSource/Shuangjin/CITY_PROGRESS.md, DEC-134).
PROTECTED_D2_IDS = frozenset(
    {f"STL_D2_{n:03d}" for n in range(1, 54, 4)}
    | {f"STL_D2_{n:03d}_Stock" for n in range(1, 54, 4)}
    | {"SCN_D2_04", "SCN_D2_26"}
)

# Protected exterior apron (never altered; BLD_D2_065_Sp_01 interior is authorized per DEC-144/145).
PROTECTED_D2_EXTERIOR_IDS = frozenset({"BLD_D2_065_Front"})

# Frozen read-only D2 FBXs (DEC-134, DEC-144).
FROZEN_D2_FBXS = frozenset(
    {
        "SM_Conn_MarketArcade_04",
        "SM_Conn_OverheadSpan_02",
        "SM_Conn_OverheadSpan_08",
        "SM_Port_StoneArch_03",
    }
)

# Wave 1 valid baseline recipes for v0.2.14 additive D2 stalls/scenes; overridden by Wave 2 ARCH-008/009/010.
V0214_BASELINE_STALLS: Dict[str, str] = {
    "STL_D2_101": "CeladonBowlStand S15 G31 G12",
    "STL_D2_102": "GingerScallionPitch S18:G49,G37,G51 G2",
    "STL_D2_103": "SilkSashRemnantBooth S16 G33 G9",
    "STL_D2_104": "WontonNoodlePushcart S13 G35",
    "STL_D2_105": "PorcelainVaseBooth S22:G50,G31,G54 G5",
    "STL_D2_106": "StarAniseSpiceBooth S23 G41 G8",
    "STL_D2_107": "WarehouseGrainMeasure S20 G32 G14",
    "STL_D2_108": "LotusRootProduceIsland S27 G34 G11",
    "STL_D2_109": "SweetPotatoSkewerCart S17 G36",
    "STL_D2_110": "PickleCrockSoyStand S30:G52,G37,G55 G16",
    "STL_D2_111": "PilgrimSandalStaffBooth S24 G38 G19",
    "STL_D2_112": "TerraceGingerTeaStall S21 G40",
}

V0214_BASELINE_SCENES: Dict[str, str] = {
    "SCN_D2_45": "D2SortBazaarCeladon G31 A1:C1,C9,G4 P1",
    "SCN_D2_46": "D2SteepCanalTeaTray P2 A2:C3,M1,C12 G7",
    "SCN_D2_47": "D2AirBrocadeBolt D1 A5:T1,I2 D7 P3",
    "SCN_D2_48": "D2WeighSpiceSacks G32 A6:O1,G11,H2 F4",
    "SCN_D2_49": "D2JoinMarketTrestle F5 A9:I3,O2,T4 D8",
    "SCN_D2_50": "D2UnloadCanalCasks F6 A10:O3,G13 F11",
    "SCN_D2_51": "D2StackRadishCreels G33 A13:G14,C4,M2 D9",
    "SCN_D2_52": "D2ServeSouthBankTea P4 A14:C5,M3,C15 G15",
    "SCN_D2_53": "D2PackVinegarJars G34 A17:C6,G16,O4 F12",
    "SCN_D2_54": "D2RinseMarketLinen D10 A18:T4,I5 D13 P5",
    "SCN_D2_55": "D2RestHillsideTea P6 A21:C7,M4,G17 P7",
    "SCN_D2_56": "D2OfferTerraceIncense R1 A22:C8,O5,H3 R2",
    "SCN_D2_57": "D2TransferPorcelainCrates F13 A25:C10,O6 F14",
    "SCN_D2_58": "D2DisplaySilkRibbons G35 A26:T4,I6,C1 D14",
    "SCN_D2_59": "D2PourNorthBankTea P8 A29:C11,M5,G19 P9",
    "SCN_D2_60": "D2HangDyedSashes D15 A30:T6,I7 D16 P10",
    "SCN_D2_61": "D2TallyGrainBales F15 A1:O7,G20,I8 F16",
    "SCN_D2_62": "D2PlaneShopShutter F17 A2:I9,O8,T8 D17",
    "SCN_D2_63": "D2ArrangePlumCrocks G36 A5:C13,G21,M6 P11",
}

_REGISTRY = DistrictRegistry(
    2, SUBZONES, PROTECTED_D2_IDS, FROZEN_D2_FBXS,
    allow_bare_subzone=True, baseline_stalls=V0214_BASELINE_STALLS, baseline_scenes=V0214_BASELINE_SCENES,
)
__all__ = [
    "SUBZONES", "PROTECTED_D2_IDS", "PROTECTED_D2_EXTERIOR_IDS", "FROZEN_D2_FBXS",
    "REQUIRED_ENTRY_POINTS", "V0214_BASELINE_STALLS", "V0214_BASELINE_SCENES",
] + install_district_api(globals(), _REGISTRY)
