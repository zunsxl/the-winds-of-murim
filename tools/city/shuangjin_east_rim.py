"""Five premises on the east guild walk. Dimensions and world positions in cm."""

from __future__ import annotations

from typing import Any, Dict, Tuple

_RIM = "LNK_D3_NorthGuildRimWalk"
_LANE = "LNK_D3_EastGuildQuarterLane"

# Only these sites use the deeper spans. They leave a full turn beyond
# both ends of the stairs without changing any earlier merchant house.
EAST_RIM_TYPES: Dict[int, Dict[str, Any]] = {
    11: {"typology": "WideMerchant", "half": (480, 518), "floors": 2, "height": 800},
    12: {"typology": "WideMerchant", "half": (460, 510), "floors": 2, "height": 780},
    13: {"typology": "WideMerchant", "half": (420, 505), "floors": 2, "height": 790},
}

# The shorter paper shop faces the bonded store. Leave the junction open for
# porters between the courier's door and the annex. Keep the cliff outlook
# beyond the weighing room and the side walk beside the clerk's balcony.
EAST_RIM_BUILDINGS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "BLD_D3_059",
        "groundLayout": "B",
        "d_idx": 2,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [13060, -22410, 758],
        "yawDeg": 269,
        "streetLinkId": _RIM,
        "use": "ManifestClerk",
        "groundPurpose": "Workshop",
    },
    {
        "id": "BLD_D3_060",
        "groundLayout": "C",
        "d_idx": 11,
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [10670, -22600, 720],
        "yawDeg": 92,
        "streetLinkId": _RIM,
        "use": "BondedVault",
        "groundPurpose": "Warehouse",
        "upperPurpose": "PrivateStudy",
    },
    {
        "id": "BLD_D3_061",
        "groundLayout": "D",
        "d_idx": 12,
        "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [12855, -19500, 755],
        "yawDeg": 273,
        "streetLinkId": _RIM,
        "use": "AssayRoom",
        "groundPurpose": "MerchantShop",
        "upperPurpose": "Archive",
    },
    {
        "id": "BLD_D3_062",
        "groundLayout": "A",
        "d_idx": 1,
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [10800, -21480, 723],
        "yawDeg": 179,
        "streetLinkId": _LANE,
        "use": "CourierPost",
        "groundPurpose": "AdminOffice",
    },
    {
        "id": "BLD_D3_063",
        "groundLayout": "B",
        "d_idx": 13,
        "entryHingeSign": 1,  # open into the hall on the rising street
        "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [10740, -18265, 722],
        "yawDeg": 86,
        "streetLinkId": _RIM,
        "use": "GuildChamber",
        "groundPurpose": "AdminOffice",
        "upperPurpose": "FamilyLiving",
    },
)

EAST_RIM_IDS = frozenset(row["id"] for row in EAST_RIM_BUILDINGS)
