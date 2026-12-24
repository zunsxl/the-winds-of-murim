"""The two sides of Shrine East Cross and the south crest, in UE centimetres."""

from __future__ import annotations


# The narrower gable ends face into the slope. Keep the two eaves on the
# built side of the crest and the long opening to the sea opposite the cart.
V0218C_D6_BUILDINGS = (
    {
        "id": "BLD_D6_034",
        "d_idx": 11,
        "type": {"typology": "1StoryWork", "half": (310, 265), "floors": 1, "height": 424},
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [11310, 23267, 2598],
        "yawDeg": 89,
        "streetLinkId": "LNK_D6_ShrineEastCross",
        "use": "VotiveWorkshop",
        "groundPurpose": "Workshop",
    },
    {
        "id": "BLD_D6_035",
        "d_idx": 12,
        "type": {"typology": "1StoryWork", "half": (315, 285), "floors": 1, "height": 438},
        "apertureKind": "WorkingDoor",
        "centerCm": [11575, 24510, 2570],
        "yawDeg": 178,
        "streetLinkId": "LNK_D6_SouthHeadlandCrestWalk",
        "use": "PilgrimRest",
        "groundPurpose": "TeaParlor",
    },
    {
        "id": "BLD_D6_036",
        "d_idx": 13,
        "type": {"typology": "1StoryWork", "half": (302, 258), "floors": 1, "height": 449},
        "apertureKind": "WorkingDoor",
        "centerCm": [12575, 23562, 2612],
        "yawDeg": 269,
        "streetLinkId": "LNK_D6_ShrineEastCross",
        "use": "ScriptureRoom",
        "groundPurpose": "Archive",
    },
    {
        "id": "BLD_D6_037",
        "d_idx": 14,
        "type": {"typology": "1StoryWork", "half": (372, 293), "floors": 1, "height": 428},
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [13210, 24500, 2654],
        "yawDeg": 182,
        "streetLinkId": "LNK_D6_SouthHeadlandCrestWalk",
        "use": "IncenseShop",
        "groundPurpose": "MerchantShop",
    },
)
