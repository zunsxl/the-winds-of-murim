"""Six premises on the D4 lantern cross. Positions and dimensions in centimetres."""

from __future__ import annotations

# The lamp court needs deep wings over the west stair. The three-floor
# writer's house needs level turns at BOTH ends of the stacked flights.
# Give the single-storey press room and kitchen their own work depths.
COURT_TYPES = {
    11: {"typology": "CourtyardLU", "half": (450, 440), "floors": 2, "height": 740},
    12: {"typology": "TallBalcony3F", "half": (390, 416), "floors": 3, "height": 1120},
    13: {"typology": "1StoryWork", "half": (318, 264), "floors": 1, "height": 420},
    14: {"typology": "1StoryWork", "half": (330, 306), "floors": 1, "height": 430},
    15: {"typology": "CornerHillside", "half": (370, 350), "floors": 2, "height": 760},
    16: {"typology": "PartyShophouse", "half": (280, 410), "floors": 2, "height": 760},
}

_CROSS = "LNK_D4_NorthLanternCross"

# Set the three north fronts back from the posts and the serving turn
# beside 053. The press room faces across the work yard. Opposite,
# leave a gap between the tea veranda and 054's west gable for daylight.
COURT_BUILDINGS = (
    {
        "id": "BLD_D4_065",
        "groundLayout": "D",
        "d_idx": 11,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [9412, -13630, 656],
        "yawDeg": 178,
        "streetLinkId": _CROSS,
        "use": "LanternCraft",
        "groundPurpose": "Workshop",
        "upperPurpose": "FamilyLiving",
    },
    {
        "id": "BLD_D4_066",
        "groundLayout": "B",
        "d_idx": 12,
        # A hinged leaf cuts across the lower turn of the stacked stair.
        "entryVariant": "SlidingLattice",
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [10510, -13493, 735],
        "yawDeg": 181,
        "streetLinkId": _CROSS,
        "use": "CalligraphyShop",
        "groundPurpose": "MerchantShop",
        "upperPurpose": "PrivateStudy",
        "thirdPurpose": "Bedroom",
    },
    {
        "id": "BLD_D4_067",
        "groundLayout": "A",
        "d_idx": 13,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [9652, -12308, 666],
        "yawDeg": 86,
        "streetLinkId": _CROSS,
        "use": "LanternCraft",
        "groundPurpose": "Workshop",
    },
    {
        "id": "BLD_D4_068",
        "groundLayout": "C",
        "d_idx": 14,
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [12586, -13482, 894],
        "yawDeg": 185,
        "streetLinkId": _CROSS,
        "use": "SweetShop",
        "groundPurpose": "Kitchen",
    },
    {
        "id": "BLD_D4_069",
        "groundLayout": "B",
        "d_idx": 15,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [9874, -10244, 692],
        "yawDeg": 6,
        "streetLinkId": _CROSS,
        "use": "TeaParlor",
        "groundPurpose": "TeaParlor",
        "upperPurpose": "Bedroom",
    },
    {
        "id": "BLD_D4_070",
        "groundLayout": "A",
        "d_idx": 16,
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [11545, -10105, 851],
        "yawDeg": 352,
        "streetLinkId": _CROSS,
        "use": "CalligraphyShop",
        "groundPurpose": "Workshop",
        "upperPurpose": "Bedroom",
    },
)

COURT_IDS = frozenset(row["id"] for row in COURT_BUILDINGS)
