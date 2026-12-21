"""Z1_GuildWest — Guild West Cross & North Terminus Showcase (4-stage hero street, DEC-153).

Owns 11 modular lots (BLD_D3_008, 028, 029, 039..041, 051..055),
4 stalls (STL_D3_017, 018, 027, 028), and 5 scenes (SCN_D3_15, 16, 29..31).
Dimensions in cm, placement in support space.
"""

from __future__ import annotations

import math

SUBZONE_ID = "guild_west"
OWNED_CONNECTIVES = ()
OWNED_LANDMARKS = ()


def build_meshes(ctx):
    return False


# One desk setting per floor for Z1_GuildWest modular lots.
_DESKS = {
    8: ("watch", "tea", "freight"),
    28: ("customs", "council"),
    29: ("stock", "scrolls"),
    39: ("chart", "council"),
    40: ("tally", "scrolls"),
    41: ("hospitality",),
    51: ("weigh", "stock"),
    52: ("tally",),
    53: ("scrolls", "chart"),
    54: ("stock", "freight"),
    55: ("clerk", "chart", "scrolls"),
}


from regions.shuangjin.d3._shared import desk_room as _shared_desk_room


def _room(space, lot, catalog):
    return _shared_desk_room(_DESKS, space, lot, catalog)


def build_room_specs(layout, bounds_probe=None):
    lots = {f"BLD_D3_{n:03}" for n in _DESKS}
    return {s["id"]: _room for s in layout["Spaces"] if s["buildingId"] in lots}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z1_GuildWest stall and outdoor scene recipes (4 stalls, 5 scenes)."""
    return {
        "stalls": {
            "STL_D3_017": {
                "recipe": "WaxSealCustomsScribe S34 G11",
                "place_settings": {
                    "S34": (
                        ("O7", -57, -17, 7),
                        ("I5", -18, -25, -12),
                        ("O2", -49, 18, -6),
                        ("G31", 49, 18, 8),
                        ("O4", 14, -9, 13),
                        ("C1", 65, -23, 0),
                    )
                },
                "back_stock": "A2:O3,O4",
            },
            "STL_D3_018": {"recipe": "CourierSatchelScrollStall S35 G33 G15", "back_stock": "A2:O6,I8,C1"},
            "STL_D3_027": {"recipe": "SteepBondedTeaSamples S29 G35 G17", "back_stock": "A2:C9,M4,O4"},
            "STL_D3_028": {"recipe": "PackCrateSealWax S34 G11", "back_stock": "A2:O3,O4"},
        },
        "scenes": {
            "SCN_D3_15": {
                "pitch": (-1805, -17720, 90),
                "recipe": "D3StampWestCustomsFolio F10 A25 F11",
                "place_settings": {
                    "A25": (
                        ("O7", -49, -3, -8),
                        ("I8", -11, 7, 4),
                        ("G12", 44, -2, 7),
                        ("C1", 10, -11, 0),
                    )
                },
            },
            "SCN_D3_16": {
                "recipe": "D3WeighBondedTeaCrates F12 A26 F13",
                "place_settings": {
                    "A26": (
                        ("O8", -30, -14, 9),
                        ("G13", 22, 9, -6),
                        ("M3", -27, 13, 0),
                    )
                },
            },
            "SCN_D3_29": {"recipe": "D3StageCoveredTeaFreight F12 A26 F13"},
            "SCN_D3_30": {"recipe": "D3TallySouthGatePasses F10 A25 F11"},
            "SCN_D3_31": {"recipe": "D3SortNorthDispatchMail G14 A2:O12,I10,T8 D3"},
        },
        "ground_bearings": {"STL_D3_017_Stock": 534, "SCN_D3_15": 526},
    }


def build_site_items(plan):
    # Curb stock on exterior aprons, clear of serving and door axes.
    if "BLD_D3_039" in plan.rows:
        bay = plan.site_items(3, "BrokerApron", "BLD_D3_039", "Kit_D3_06", "Street_D3")
        bay("Bamboo", "Trade_Garden_01", (-270, -445, -2))
        bay("Sample", "Trade_Goods_17", (-210, -445, -2))
        bay("Hamper", "Trade_Goods_15", (310, -550, 14))
    if "BLD_D3_040" in plan.rows:
        # Projecting north timber pent-roof return, eave brackets, side lantern
        # bracket, and guild plaque framing CONN_D3_111 ([-895, -21970, 560],
        # >= 29.5 cm clear of 040/053) while shared SM_Kit_D3_04 stays 0.0 cm
        # proud on 0.0 cm party lots BLD_D3_003/009/027 (DEC-152).
        north = plan.site_items(3, "BrokerNorth", "BLD_D3_040", "Kit_D3_04", "Street_D3")
        pent = north("PentReturn", "Storefront_ArcadeBay_01", (326.5, -205, -1.6), 90)
        north("SideLantern", "Light_StreetLantern_01", (-85, 8, 311), 0, pent)
        north("GuildPlaque", "Trade_Sign_12", (42, 8, 311), 0, pent)
    if "BLD_D3_041" in plan.rows:
        relay = plan.site_items(3, "CourierApron", "BLD_D3_041", "Kit_D3_02", "Street_D3")
        relay("Urn", "Trade_Garden_01", (260, -430, -9))
        relay("Pack", "Trade_Goods_15", (-240, -430, 6))
        relay("Parcel", "Trade_Goods_17", (-180, -430, 4))


def get_cycles_cameras():
    def view(role, eye, target, lens=24):
        return dict(role=role, locationCm=eye, targetCm=target, lensMm=lens)

    return {
        "D3_C1_OverviewNW": view(
            "baseline_overview",
            (-4014.8, -28278.8, 5194.9),
            (3357.5, -20906.5, 787.2),
            18 / math.tan(math.radians(34)),
        ),
        "WestCross": view("approach", (-1350, -22000, 717), (-1350, -21300, 710)),
        "Return": view("reverse", (-1350, -20700, 711), (-1380, -21500, 750)),
        "Folio": view("detail_2_3m", (-1570, -17740, 690), (-1820, -17695, 586), 31),
        "Scribe": view("detail_2_3m", (-1375, -20110, 710), (-1650, -20010, 640), 31),
        "Broker": view("threshold", (-1870, -21460, 685), (-2100, -21220, 623), 19),
    }
