"""Additive v0.2.16 (SJ0216 v3) Shuangjin D3 Guild & Maritime Customs tables (DEC-152, DEC-153)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

# Additive D3 standing modular infill buildings (+8 -> 60 D3 standing / 440 city standing / 445 total lots).
# Yields +6 open storefronts (18 D3 / 173 city), +16 rooms (122 D3 / 844 city), and +7 working doors (60 D3 / 426 city).
V0216_D3_BUILDINGS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "BLD_D3_051",
        "d_idx": 5,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-460, -19350, 565],
        "yawDeg": 270,
        "streetLinkId": "LNK_D3_GuildWestCross",
        "use": "BondedVault",
        "groundPurpose": "Warehouse",
    },
    {
        "id": "BLD_D3_052",
        "d_idx": 2,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [-420, -17950, 565],
        "yawDeg": 270,
        "streetLinkId": "LNK_D3_GuildWestCross",
        "use": "ManifestClerk",
        "groundPurpose": "AdminOffice",
    },
    {
        "id": "BLD_D3_053",
        "d_idx": 5,
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [-460, -22700, 562],
        "yawDeg": 270,
        "streetLinkId": "LNK_D3_GuildWestCross",
        "use": "ManifestClerk",
        "groundPurpose": "Archive",
    },
    {
        "id": "BLD_D3_054",
        "d_idx": 6,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [-2240, -23350, 528],
        "yawDeg": 90,
        "streetLinkId": "LNK_D3_GuildWestCross",
        "use": "BondedVault",
        "groundPurpose": "Workshop",
    },
    {
        "id": "BLD_D3_055",
        "d_idx": 7,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-1140, -26350, 545],
        "yawDeg": 180,
        "streetLinkId": "LNK_D3_GuildhallPromenade",
        "use": "CourierPost",
        "groundPurpose": "AdminOffice",
    },
    {
        "id": "BLD_D3_056",
        "d_idx": 5,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [4500, -23150, 632],
        "yawDeg": 90,
        "streetLinkId": "LNK_D3_GuildEastCross",
        "use": "AssayRoom",
        "groundPurpose": "MerchantShop",
    },
    {
        "id": "BLD_D3_057",
        "d_idx": 6,
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [6280, -22950, 661],
        "yawDeg": 270,
        "streetLinkId": "LNK_D3_GuildEastCross",
        "use": "Notary",
        "groundPurpose": "Archive",
    },
    {
        "id": "BLD_D3_058",
        "d_idx": 5,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [6350, -19550, 662],
        "yawDeg": 270,
        "streetLinkId": "LNK_D3_GuildEastCross",
        "use": "BrokerOffice",
        "groundPurpose": "AdminOffice",
    },
)

# Ground-floor (floor == 0) purpose overhaul across 13 existing D3 trade lots (DEC-152):
# removes all 4 Bedroom trade floors (038-041), 6 generic domestic trade floors (042/044/046-049),
# and 3 open storefront generic floors (002/003/037).
V0216_D3_GROUND_PURPOSE_OVERRIDES: Dict[str, str] = {
    "BLD_D3_002": "MerchantShop",
    "BLD_D3_003": "AdminOffice",
    "BLD_D3_037": "MerchantShop",
    "BLD_D3_038": "DockWorkroom",
    "BLD_D3_039": "MerchantShop",
    "BLD_D3_040": "AdminOffice",
    "BLD_D3_041": "MerchantShop",
    "BLD_D3_042": "AdminOffice",
    "BLD_D3_044": "AdminOffice",
    "BLD_D3_046": "AdminOffice",
    "BLD_D3_047": "Archive",
    "BLD_D3_048": "AdminOffice",
    "BLD_D3_049": "MerchantShop",
}

# Relocated CONN_D3_103 (SM_Conn_Paifang_07) 16 m east resolving PROBE2-03 wall clip (20.76 m clear of CONN_D3_015).
V0216_D3_CONN_RELOC: Dict[str, Tuple[int, int, int]] = {
    "CONN_D3_103": (4200, -25100, 630),
}

# Additive D3 connectives (+4 -> 21 D3 / 131 city; CONN_D3_109 emits COV_CONN_D3_109 -> 488 total cover boxes).
# CONN_D3_111 shifted 75 cm west to X=-895 per DEC-152 (>= 29.5 cm clear of BLD_D3_040 and BLD_D3_053).
V0216_D3_CONNECTIVES: Tuple[Tuple[str, str, int, str, Tuple[int, int, int], int, int], ...] = (
    ("CONN_D3_109", "MarketArcade", 11, "LNK_D3_GuildWestCross", (-2080, -19850, 526), 90, 360),
    ("CONN_D3_110", "CourtyardWall", 3, "LNK_D3_GuildWestCross", (-2320, -18400, 522), 90, 300),
    ("CONN_D3_111", "CourtyardWall", 3, "LNK_D3_GuildWestCross", (-895, -21970, 560), 90, 300),
    ("CONN_D3_112", "MasonryRetain", 12, "LNK_D3_EastGuildQuarterLane", (14350, -17400, 910), 270, 0),
)

# Additive D3 stalls (+6 -> 32 D3 / 290 city; explicit designs & steamSource yield exact (64, 140) city totals).
# STL_D3_030 offset north to [5020, -22840, 641] per DEC-152 (383 cm clear of SCN_D3_21).
V0216_D3_STALLS: Tuple[Tuple[str, str, str, int, Tuple[int, int, int], int, bool, int], ...] = (
    ("STL_D3_027", "HUB_D3_01", "LNK_D3_GuildWestCross", 29, (-1010, -19350, 551), 270, True, 220),
    ("STL_D3_028", "HUB_D3_01", "LNK_D3_GuildWestCross", 34, (-1740, -23350, 535), 90, False, 220),
    ("STL_D3_029", "HUB_D3_01", "LNK_D3_CustomsAvenue", 25, (3800, -17850, 622), 180, True, 220),
    ("STL_D3_030", "HUB_D3_02", "LNK_D3_GuildEastCross", 30, (5020, -22840, 641), 88, False, 220),
    ("STL_D3_031", "HUB_D3_02", "LNK_D3_GuildEastCross", 31, (5850, -19550, 654), 270, False, 220),
    ("STL_D3_032", "HUB_D3_02", "LNK_D3_NorthGuildRimWalk", 35, (12650, -23550, 756), 270, False, 220),
)

# Additive D3 outdoor scenes (+8 -> 36 D3 / 250 city; canonical SCENE_ACTIVITIES & collision-free DEC-152 coordinates).
V0216_D3_SCENES: Tuple[Tuple[str, str, str, Tuple[int, int, int], int, str], ...] = (
    ("SCN_D3_29", "CONN_D3_109", "LNK_D3_GuildWestCross", (-1720, -19340, 535), 90, "FreightUnloading"),
    ("SCN_D3_30", "BLD_D3_052", "LNK_D3_GuildWestCross", (-980, -17950, 553), 270, "CustomsInspection"),
    ("SCN_D3_31", "BLD_D3_055", "LNK_D3_GuildhallPromenade", (-1140, -25720, 543), 180, "MarketStall"),
    ("SCN_D3_32", "BLD_D3_037", "LNK_D3_CustomsAvenue", (-6580, -21400, 330), 90, "FreightUnloading"),
    ("SCN_D3_33", "CONN_D3_103", "LNK_D3_GuildhallPromenade", (4200, -24650, 628), 90, "CustomsInspection"),
    ("SCN_D3_34", "BLD_D3_057", "LNK_D3_GuildEastCross", (5740, -23220, 652), 270, "CustomsInspection"),
    ("SCN_D3_35", "BLD_D3_047", "LNK_D3_EastGuildQuarterLane", (11380, -19600, 728), 90, "CustomsInspection"),
    ("SCN_D3_36", "CONN_D3_112", "LNK_D3_EastGuildQuarterLane", (13850, -17400, 795), 270, "TimberCarpentry"),
)
