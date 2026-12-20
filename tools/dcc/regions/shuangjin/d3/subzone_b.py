"""Wave 1 scaffold for D3 SubZone_B (Silver Exchange, East Guild Quarter, Rebuilt LM_PortGuildhall & NEW SM_Conn_Paifang_07; ARCH-012).

Owns connective FBXs: SM_Conn_Paifang_07, SM_Conn_MasonryRetain_09.
Owns landmark FBXs: SM_Landmark_PortGuildhall_Ext, SM_Landmark_PortGuildhall_Int.
Wave 2 (ARCH-012) replaces baseline stall/scene recipes and adds bespoke meshes, interiors, site items, and cameras.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SUBZONE_ID = "b"
OWNED_CONNECTIVES: Tuple[str, ...] = (
    "SM_Conn_Paifang_07",
    "SM_Conn_MasonryRetain_09",
)
OWNED_LANDMARKS: Tuple[str, ...] = (
    "SM_Landmark_PortGuildhall_Ext",
    "SM_Landmark_PortGuildhall_Int",
)

BASELINE_STALLS: Dict[str, str] = {
    "STL_D3_020": "SilverSyceeAbacusTable S3 G37 G18",
    "STL_D3_021": "SilkTariffTallyBooth S6:G51,G37,G56 G20",
    "STL_D3_022": "GuildClerkSoupDumpling S25 G39",
    "STL_D3_023": "MaritimeSeaChartVendor S32 G40 G21",
    "STL_D3_024": "PorcelainStrawCrateStand S10:G52,G31,G49 G23",
    "STL_D3_025": "CaravanWalnutSpiceStall S11 G42 G25",
    "STL_D3_026": "InkStickJadeSealStall S36 G43 G26",
}

BASELINE_SCENES: Dict[str, str] = {
    "SCN_D3_18": "D3AssayGuildSyceeTray F14 A30:O10,I9,C7 F15",
    "SCN_D3_19": "D3HostSilverExchangeTea P7 A1:C8,M5,O11 P8",
    "SCN_D3_20": "D3DisplayMarineCharts G14 A2:O12,I10,T8 D3",
    "SCN_D3_21": "D3StrapPorcelainBales F16 A5:O13,G15 F17",
    "SCN_D3_22": "D3BrewEastGuildOolong P9 A6:C9,M6,C12 P10",
    "SCN_D3_23": "D3RepairCaravanChest F18 A9:I11,O14,T6 D4",
    "SCN_D3_24": "D3GradeSilkTariffBolts G17 A10:C10,O15,I12 D5",
    "SCN_D3_25": "D3LogEastRimManifest F19 A13:O16,I13,G18 F20",
    "SCN_D3_26": "D3SteepRimCourierTea P11 A14:C10,M7,H2 P12",
    "SCN_D3_27": "D3AirGuildClerkSashes D6 A17:T8,I14 D7 P13",
    "SCN_D3_28": "D3OfferGuildShrineInk R3 A18:C11,O17,H3 R4",
}


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """Wave 2 (ARCH-012) builds LM_PortGuildhall & owned D3_SubZone_B connectives; Wave 1 falls back to defaults."""
    _ = ctx
    return False


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Wave 2 (ARCH-012) supplies bespoke 3-layer interior recipes for D3_SubZone_B & LM_PortGuildhall."""
    _ = (layout, bounds_probe)
    return {}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Dict[str, Any]]:
    """Wave 1 valid baseline recipes for STL_D3_020..026 & SCN_D3_18..28."""
    _ = (layout, terrain_probe)
    return {
        "stalls": dict(BASELINE_STALLS),
        "scenes": dict(BASELINE_SCENES),
        "ground_bearings": {},
    }


def build_site_items(plan: Any) -> None:
    """Wave 2 (ARCH-012) places D3_SubZone_B lanterns, Silver Exchange dressing, and motion anchors."""
    _ = plan


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Wave 2 (ARCH-012) registers D3_SubZone_B Cycles critique cameras."""
    return {}
