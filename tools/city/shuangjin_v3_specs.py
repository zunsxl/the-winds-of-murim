"""Shuangjin v3 city specifications, district inventories and organic street splines."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import shuangjin_census as census
from shuangjin_wharves import RECEIVING_BAYS, WHARF_LOTS, WHARF_ROADS

SEED = 108022
REVISION = 20261221

# The v0.2.16 minimums remain independent of this build's exact census.
# Counts are listed by district ID (D1–D6). Lots include the five
# boat sheds. Air links, canals and hubs are separate from ground links.

def district_counts(table):
    return {"Ground" if k == "GroundLinks" else k: v for k, v in table.items()}


DISTRICT_MINIMUMS = district_counts(census.MINIMUM)
DISTRICT_CENSUS = district_counts(census.EXPECTED)
CITY_CENSUS = {key: sum(counts) for key, counts in DISTRICT_CENSUS.items()}

MAX_FILE_BYTES = 65536
TARGET_PAGE_BYTES = 54000
MAX_ROWS_PER_PAGE = 256
MAX_TOTAL_PAGES = 384
MIN_BERTHS = 84
MAX_COVER_BOXES = 4096
MAX_COVER_PER_CELL = 32
SHELTER_MIN_X = -26400
SHELTER_MAX_X = 24800
SHELTER_MIN_Y = -28800
SHELTER_MAX_Y = 28800
SHELTER_CELL_CM = 800
SHELTER_COLS = 64
SHELTER_ROWS = 72

COAST_LAND_MARGIN_CM = 600
CANAL_LAND_MARGIN_CM = 350
CLEAR_CHANNEL_HALF_CM = 200
MAX_ASSIGNED_LOT_GAP_CM = 3500  # Historical generator spacing, not visual clearance.
HOME_POSE_CM = (-17200, -1800, 390)
OVERHEAD_LANE_Z_CM = 6500

ART023_REQUIRED_DESIGNS: Tuple[str, ...] = (
    "SM_Port_StoneArch_01", "SM_Port_StoneArch_02", "SM_Port_StoneArch_03", "SM_Port_StoneArch_04",
    "SM_Port_TimberBridge_01", "SM_Port_TimberBridge_02", "SM_Port_TimberBridge_03",
    "SM_Port_FreightPier_01", "SM_Port_FreightPier_02", "SM_Port_FreightPier_03", "SM_Port_FreightPier_04",
    "SM_Port_Landing_01", "SM_Port_Landing_02", "SM_Port_Landing_03", "SM_Port_Landing_04",
    "SM_Port_Embankment_01", "SM_Port_Embankment_02", "SM_Port_Embankment_03", "SM_Port_Embankment_04",
    "SM_Port_WaterStair_01", "SM_Port_WaterStair_02", "SM_Port_WaterStair_03",
    "SM_Port_BoatShed_01", "SM_Port_BoatShed_02", "SM_Port_BoatShed_03",
)

ART033_SUBFAMILIES: Tuple[Tuple[str, int], ...] = (
    ("Paifang", 7),
    ("CourtyardWall", 12),
    ("MarketArcade", 12),
    ("OverheadSpan", 13),
    ("MasonryRetain", 12),
    ("CivicFocal", 13),
)

WATER_SETTINGS: Tuple[str, ...] = (
    "OpenEstuary", "ShelteredHarbor", "MainCanal",
    "NarrowResidentialCanal", "BridgeCrossing", "ShallowShore",
)

STOREFRONT_FRAMES: Tuple[str, str] = (
    "SM_Storefront_ArcadeBay_01",
    "SM_Storefront_FoldedShutter_01",
)

DISTRICTS: Tuple[Dict[str, Any], ...] = (
    {
        "num": 1,
        "id": "D1_TwinFordWharves",
        "minX": -25000, "maxX": -8100, "minY": -27800, "maxY": 15800,
        "modular": 53, "additiveModular": 85, "landmarks": 1,
        "openStorefronts": 85, "additiveOpenStorefronts": 63,
        "stalls": 46, "additiveStalls": 10,
        "scenes": 36, "additiveScenes": 12,
        "hubs": 3, "boatSheds": 3,
        "uses": ("FreightDepot", "NetMending", "Shipwright", "CargoClerk", "WharfStore", "RopeMaker", "FishCuring", "SailLoft"),
        "commercialUses": ("WharfStore", "FishCuring", "FreightDepot", "RopeMaker", "Shipwright"),
    },
    {
        "num": 2,
        "id": "D2_CanalMarket",
        "minX": -7900, "maxX": 6400, "minY": -14300, "maxY": 15800,
        "modular": 81, "additiveModular": 23, "landmarks": 1,
        "openStorefronts": 62, "additiveOpenStorefronts": 14,
        "stalls": 112, "additiveStalls": 28,
        "scenes": 63, "additiveScenes": 31,
        "hubs": 4, "boatSheds": 2,
        "uses": ("SilkShop", "SpiceMerchant", "GrainDealer", "CeramicShop", "TeaMerchant", "Tailor", "Bookbinder", "Apothecary"),
        "commercialUses": ("SilkShop", "SpiceMerchant", "GrainDealer", "CeramicShop", "TeaMerchant", "Apothecary"),
    },
    {
        "num": 3,
        "id": "D3_GuildCustoms",
        "minX": -7900, "maxX": 14800, "minY": -27800, "maxY": -14700,
        "modular": 36, "additiveModular": 27, "landmarks": 2,
        "openStorefronts": 20, "additiveOpenStorefronts": 16,
        "stalls": 32, "additiveStalls": 16,
        "scenes": 36, "additiveScenes": 22,
        "hubs": 2, "boatSheds": 0,
        "uses": ("BrokerOffice", "ManifestClerk", "AssayRoom", "GuildChamber", "Notary", "BondedVault", "CourierPost", "CustomsAnnex"),
        "commercialUses": ("BrokerOffice", "CourierPost"),
    },
    {
        "num": 4,
        "id": "D4_LanternTeahouse",
        "minX": 6600, "maxX": 14800, "minY": -14300, "maxY": 15800,
        "modular": 52, "additiveModular": 18, "landmarks": 2,
        "openStorefronts": 41, "additiveOpenStorefronts": 11,
        "stalls": 52, "additiveStalls": 10,
        "scenes": 41, "additiveScenes": 17,
        "hubs": 3, "boatSheds": 0,
        "uses": ("TeaParlor", "NoodleHouse", "WineTavern", "LanternCraft", "GuestInn", "MusicSalon", "SweetShop", "CalligraphyShop"),
        "commercialUses": ("TeaParlor", "NoodleHouse", "WineTavern", "SweetShop", "LanternCraft"),
    },
    {
        "num": 5,
        "id": "D5_TerracedResidential",
        "minX": 15200, "maxX": 23300, "minY": -27800, "maxY": 15800,
        "modular": 92, "additiveModular": 20, "landmarks": 0,
        "openStorefronts": 15, "additiveOpenStorefronts": 11,
        "stalls": 28, "additiveStalls": 14,
        "scenes": 50, "additiveScenes": 26,
        "hubs": 2, "boatSheds": 0,
        "uses": ("FamilyHouse", "WeaverHome", "ScholarStudy", "ElderCourt", "TailorHome", "GardenHouse", "ArtisanHome", "CourtyardDwelling"),
        "commercialUses": ("TailorHome", "ArtisanHome"),
    },
    {
        "num": 6,
        "id": "D6_HarborShrine",
        "minX": -18000, "maxX": 22800, "minY": 16300, "maxY": 27400,
        "modular": 19, "additiveModular": 18, "landmarks": 1,
        "openStorefronts": 14, "additiveOpenStorefronts": 8,
        "stalls": 20, "additiveStalls": 8,
        "scenes": 24, "additiveScenes": 12,
        "hubs": 2, "boatSheds": 0,
        "uses": ("IncenseShop", "PilgrimRest", "VotiveWorkshop", "ShrineKitchen", "BellKeeper", "ScriptureRoom", "FlowerStallHouse", "WatchQuarters"),
        "commercialUses": ("IncenseShop", "VotiveWorkshop", "FlowerStallHouse"),
    },
)

TYPOLOGY_BY_DESIGN_INDEX: Dict[int, Dict[str, Any]] = {
    1: {"typology": "1StoryWork", "half": (310, 270), "floors": 1, "height": 420},
    2: {"typology": "1StoryWork", "half": (330, 280), "floors": 1, "height": 430},
    3: {"typology": "PartyShophouse", "half": (280, 410), "floors": 2, "height": 760},
    4: {"typology": "PartyShophouse", "half": (290, 420), "floors": 2, "height": 780},
    5: {"typology": "WideMerchant", "half": (460, 350), "floors": 2, "height": 780},
    6: {"typology": "WideMerchant", "half": (480, 360), "floors": 2, "height": 800},
    7: {"typology": "TallBalcony3F", "half": (390, 390), "floors": 3, "height": 1120},
    8: {"typology": "CourtyardLU", "half": (450, 430), "floors": 2, "height": 740},
    9: {"typology": "CourtyardLU", "half": (460, 440), "floors": 2, "height": 750},
    10: {"typology": "CornerHillside", "half": (370, 350), "floors": 2, "height": 760},
    # Deeper lot for a clear stair turn at both ends of the ceramics gallery.
    11: {"typology": "PartyShophouse", "half": (271, 475), "floors": 2, "height": 804},
    # Shallow street bays fit the working strip below the customs embankment.
    12: {"typology": "1StoryWork", "half": (344, 207), "floors": 1, "height": 414},
    13: {"typology": "1StoryWork", "half": (302, 238), "floors": 1, "height": 440},
    # Wharf workshops with a taller sail loft overlooking the graving stools.
    14: {"typology": "1StoryWork", "half": (317, 278), "floors": 1, "height": 472},
    15: {"typology": "1StoryWork", "half": (379, 339), "floors": 1, "height": 501},
    16: {"typology": "PartyShophouse", "half": (295, 475), "floors": 2, "height": 866},
    17: {"typology": "1StoryWork", "half": (350, 294), "floors": 1, "height": 454},
    18: {"typology": "1StoryWork", "half": (369, 282), "floors": 1, "height": 480},
}

ROOM_PURPOSES: Tuple[str, ...] = (
    "Bedroom", "Kitchen", "FamilyLiving", "PrivateStudy",
    "MerchantShop", "TeaParlor", "InnGuestroom", "Dining",
    "Warehouse", "Workshop", "StorageLoft", "DockWorkroom",
    "AdminOffice", "Archive", "AncestralHall", "ShrineChamber",
)
LAYOUT_LETTERS: Tuple[str, ...] = ("A", "B", "C", "D")

DOOR_VARIANTS: Dict[str, Dict[str, float]] = {
    "SingleHinged": {"durationSec": 0.55, "openAngleDeg": 105.0, "slideDistanceCm": 0.0, "clearWidthCm": 170.0, "clearHeightCm": 255.0},
    "DoubleHinged": {"durationSec": 0.55, "openAngleDeg": 105.0, "slideDistanceCm": 0.0, "clearWidthCm": 240.0, "clearHeightCm": 290.0},
    "SlidingLattice": {"durationSec": 0.45, "openAngleDeg": 0.0, "slideDistanceCm": 165.0, "clearWidthCm": 175.0, "clearHeightCm": 250.0},
    "CourtyardGate": {"durationSec": 0.75, "openAngleDeg": 100.0, "slideDistanceCm": 0.0, "clearWidthCm": 280.0, "clearHeightCm": 310.0},
}
DOOR_VARIANT_NAMES: Tuple[str, ...] = ("SingleHinged", "DoubleHinged", "SlidingLattice", "CourtyardGate")

LANDMARK_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LM_BlackMarketDen", "district": 1, "design": "SM_Landmark_BlackMarketDen",
        "center": [-11800, 10500, 180], "yaw": 180, "half": (900, 750), "height": 680, "use": "SmugglerTrade",
        "spaces": [
            ("DockApproach", "DockWorkroom", 0, (0, -520, 0), (400, 360, 340)),
            ("TradeChamber", "MerchantShop", 0, (0, 0, 0), (800, 560, 360)),
            ("FreightAlcoves", "Warehouse", 0, (-480, 300, 0), (440, 380, 340)),
            ("PrivateRoom", "PrivateStudy", 1, (320, 180, 340), (440, 380, 340)),
        ],
    },
    {
        "id": "LM_CanalWarehouse", "district": 2, "design": "SM_Landmark_CanalWarehouse",
        "center": [-2200, -9800, 260], "yaw": 0, "half": (1100, 900), "height": 1050, "use": "BulkFreight",
        "spaces": [
            ("LoadingPlatform", "DockWorkroom", 0, (0, -640, 0), (700, 380, 360)),
            ("StorageBays", "Warehouse", 0, (0, 0, 0), (1000, 680, 400)),
            ("HoistArea", "Workshop", 0, (520, 260, 0), (440, 420, 400)),
            ("UpperStore", "StorageLoft", 1, (0, 100, 400), (960, 600, 360)),
        ],
    },
    {
        "id": "LM_PortGuildhall", "district": 3, "design": "SM_Landmark_PortGuildhall",
        "center": [1800, -21200, 600], "yaw": 0, "half": (1300, 1100), "height": 1200, "use": "MerchantGuild",
        "spaces": [
            ("EntranceCourt", "AdminOffice", 0, (0, -760, 0), (760, 440, 360)),
            ("ReceptionHall", "AncestralHall", 0, (0, -80, 0), (920, 620, 420)),
            ("CouncilChamber", "AdminOffice", 1, (0, 180, 420), (820, 540, 380)),
            ("AdminOffices", "Archive", 1, (560, -80, 420), (440, 420, 340)),
        ],
    },
    {
        "id": "LM_CustomsHouse", "district": 3, "design": "SM_Landmark_CustomsHouse",
        "center": [-4200, -20500, 480], "yaw": 180, "half": (1100, 950), "height": 1100, "use": "MaritimeCustoms",
        "spaces": [
            ("InspectionYard", "DockWorkroom", 0, (0, -680, 0), (760, 420, 360)),
            ("DeclarationCounters", "AdminOffice", 0, (0, -80, 0), (840, 500, 380)),
            ("WeighingScales", "Warehouse", 0, (-480, 300, 0), (440, 400, 360)),
            ("RecordsArchive", "Archive", 1, (180, 180, 380), (720, 480, 360)),
        ],
    },
    {
        "id": "LM_GrandTeahouse", "district": 4, "design": "SM_Landmark_GrandTeahouse",
        "center": [10800, -2800, 800], "yaw": 270, "half": (1250, 1050), "height": 1650, "use": "GrandTeahouseInn",
        "spaces": [
            ("Atrium", "TeaParlor", 0, (0, 0, 0), (900, 700, 720)),
            ("ClothStage", "Dining", 0, (0, 420, 0), (500, 340, 420)),
            ("DiningGalleries", "Dining", 1, (0, -160, 380), (840, 520, 340)),
            ("Kitchen", "Kitchen", 0, (-580, -320, 0), (440, 400, 340)),
            ("Guestrooms", "InnGuestroom", 2, (0, 80, 740), (800, 500, 340)),
        ],
    },
    {
        "id": "LM_MartialHall", "district": 4, "design": "SM_Landmark_MartialHall",
        "center": [11200, 9200, 950], "yaw": 270, "half": (1350, 1150), "height": 1150, "use": "MartialAcademy",
        "spaces": [
            ("TrainingCourt", "Workshop", 0, (0, -720, 0), (820, 440, 360)),
            ("MainHall", "AncestralHall", 0, (0, 0, 0), (940, 660, 440)),
            ("ChangingRooms", "Bedroom", 0, (-620, 180, 0), (420, 380, 340)),
            ("AncestralChamber", "ShrineChamber", 1, (0, 260, 440), (600, 460, 360)),
        ],
    },
    {
        "id": "LM_HarborShrine", "district": 6, "design": "SM_Landmark_HarborShrine",
        "center": [-5200, 22500, 2400], "yaw": 180, "half": (1200, 1000), "height": 1800, "use": "HarborShrineBeacon",
        "spaces": [
            ("ProcessionalApproach", "ShrineChamber", 0, (0, -740, 0), (560, 480, 380)),
            ("OfferingCourt", "ShrineChamber", 0, (0, -200, 0), (800, 520, 400)),
            ("Sanctuary", "ShrineChamber", 0, (0, 340, 0), (720, 520, 460)),
            ("TowerStairs", "StorageLoft", 1, (560, 340, 460), (340, 340, 1540)),
            ("BeaconDeck", "ShrineChamber", 2, (560, 340, 2000), (460, 460, 400)),
        ],
    },
)

# Vessel half-extents (length_half_cm along local X, beam_half_cm along local Y) + quotas
VESSEL_CLASS_QUOTAS: Tuple[Tuple[str, int, int, int, int], ...] = (
    ("Junk", 4, 12, 1300, 420),
    ("Merchant", 4, 16, 980, 340),
    ("Fishing", 4, 20, 680, 240),
    ("Sampan", 4, 24, 520, 190),
    ("Utility", 2, 12, 390, 170),
)

MOTION_CONFIG: Dict[str, Any] = {
    "schemaVersion": 1,
    "cycleSec": 120.0,
    "wavePeriodsSec": [4.0, 2.5],
    "waveWeights": [0.7, 0.3],
    "speedCmSec": [65.0, 28.0, 45.0, 18.0, 35.0, 12.0],
    "amplitudeCm": [12.0, 4.0, 3.0, 1.5, 3.0, 2.0],
    "gustLagSec": [0.0, 0.15, 0.30],
    "ropeSagCm": 18.0,
    "runoffDecaySec": 30.0,
}

SCENE_ACTIVITIES: Tuple[str, ...] = (
    "FreightUnloading", "NetRepair", "MarketStall", "TeaService",
    "CustomsInspection", "LaundryDrying", "ShrineOffering", "TimberCarpentry",
)

SCENE_VARIANTS: Tuple[str, ...] = (
    "SM_Trade_Freight_01", "SM_Trade_Goods_01", "SM_Trade_Stall_01", "SM_Trade_Fishing_01",
    "SM_Trade_Amenity_01", "SM_Trade_Domestic_01", "SM_Trade_Garden_01", "SM_Trade_Ritual_01",
    "SM_Trace_Ceramic_01", "SM_Trace_Document_01", "SM_Trace_Textile_01", "SM_Trace_Meal_01",
)

HUB_SPECS: Tuple[Dict[str, Any], ...] = (
    {"id": "HUB_D1_01", "district": 1, "name": "Twin-Ford Arrival Fish & Cargo Market", "center": (-15400, -1800), "half": (1400, 2200), "link": "LNK_D1_WharfQuayCenter"},
    {"id": "HUB_D1_02", "district": 1, "name": "North Pier Freight Yard", "center": (-12800, 12200), "half": (1400, 1800), "link": "LNK_D1_WharfQuayNorth"},
    {"id": "HUB_D1_03", "district": 1, "name": "South Shipyard & Net-Drying Quay", "center": (-13800, -16200), "half": (1500, 2000), "link": "LNK_D1_WharfQuaySouth"},
    {"id": "HUB_D2_01", "district": 2, "name": "Grand Canal Bazaar Square", "center": (-4200, 400), "half": (1800, 2200), "link": "LNK_D2_BazaarWestLoop"},
    {"id": "HUB_D2_02", "district": 2, "name": "North Canal Silk & Spice Promenade", "center": (1200, -4900), "half": (2600, 1200), "link": "LNK_D2_NorthCanalNorthBank"},
    {"id": "HUB_D2_03", "district": 2, "name": "Cross-Canal Tea & Porcelain Arcade", "center": (-400, 1200), "half": (1600, 2400), "link": "LNK_D2_CrossCanalEast"},
    {"id": "HUB_D2_04", "district": 2, "name": "South Canal Produce & Hawker Strip", "center": (1200, 8800), "half": (2600, 1200), "link": "LNK_D2_SouthCanalNorthBank"},
    {"id": "HUB_D3_01", "district": 3, "name": "Customs Weighing Yard & Manifest Plaza", "center": (-4200, -17600), "half": (1800, 1400), "link": "LNK_D3_CustomsAvenue"},
    {"id": "HUB_D3_02", "district": 3, "name": "Silver Exchange & Guild Forecourt", "center": (2600, -24200), "half": (2000, 1400), "link": "LNK_D3_GuildhallPromenade"},
    {"id": "HUB_D4_01", "district": 4, "name": "Lantern Dining & Night-Market Strip", "center": (8000, -1400), "half": (1100, 3600), "link": "LNK_D4_LanternStreetWest"},
    {"id": "HUB_D4_02", "district": 4, "name": "Teahouse Courtyard Pavilion & Performance Front", "center": (9200, -2800), "half": (1000, 1600), "link": "LNK_D4_TeahouseCrossSouth"},
    {"id": "HUB_D4_03", "district": 4, "name": "Martial Hall Forecourt", "center": (9400, 9200), "half": (1100, 1600), "link": "LNK_D4_LanternStreetWest"},
    {"id": "HUB_D5_01", "district": 5, "name": "Lower Alley Well Square", "center": (16600, -10800), "half": (1000, 1600), "link": "LNK_D5_LowerHutong"},
    {"id": "HUB_D5_02", "district": 5, "name": "Terraced Weaver & Scholar Garden Court", "center": (19500, 1200), "half": (1100, 1800), "link": "LNK_D5_MidTerraceHutong"},
    {"id": "HUB_D6_01", "district": 6, "name": "Pilgrim Stairway & Offering Market", "center": (-3400, 18800), "half": (1200, 1400), "link": "LNK_D6_PilgrimStairway"},
    {"id": "HUB_D6_02", "district": 6, "name": "Sanctuary Forecourt & Signal Tower Terrace", "center": (-5200, 20900), "half": (1600, 1100), "link": "LNK_D6_WestHeadlandTerrace"},
)

# Organic curved street, quay, alley, and stair-street corridors (every corridor has non-90-deg segments).
STREET_CORRIDOR_SPECS: Tuple[Dict[str, Any], ...] = (
    # D1
    {
        "id": "LNK_D1_WharfQuaySouth", "district": 1, "kind": "quay", "widthCm": 640, "headroomMinCm": 360, "gradePct": 0.0,
        "xy": [(-15100, -25200), (-15400, -20800), (-14800, -16200), (-14300, -12000), (-14100, -8400)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D1_WharfQuayCenter", "district": 1, "kind": "quay", "widthCm": 680, "headroomMinCm": 360, "gradePct": 0.0,
        "xy": [(-15100, -4500), (-15500, -2100), (-15200, 600), (-14600, 3200), (-14200, 5600)],
        "sides": (1, -1),
    },
    {
        "id": "LNK_D1_WharfQuayNorth", "district": 1, "kind": "quay", "widthCm": 600, "headroomMinCm": 340, "gradePct": 0.0,
        "xy": [(-13600, 9200), (-12600, 11600), (-13100, 14400)],
        "sides": (1, -1),
    },
    {
        "id": "LNK_D1_InlandMarketLane", "district": 1, "kind": "street", "widthCm": 520, "headroomMinCm": 320, "gradePct": 1.5,
        "xy": [(-10600, -25000), (-10100, -19000), (-10900, -13500), (-10400, -8400)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D1_CenterMarketLane", "district": 1, "kind": "street", "widthCm": 540, "headroomMinCm": 320, "gradePct": 1.0,
        "xy": [(-10200, -4400), (-9800, -1200), (-10500, 2400), (-9900, 5400)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D1_NorthCanalPromenade", "district": 1, "kind": "alley", "widthCm": 440, "headroomMinCm": 280, "gradePct": 0.5,
        "xy": [(-14600, -4600), (-12200, -4800), (-9200, -4900)],
        "sides": (1,),
    },
    # D2
    {
        "id": "LNK_D2_NorthCanalSouthBank", "district": 2, "kind": "street", "widthCm": 600, "headroomMinCm": 340, "gradePct": 0.5,
        "xy": [(-7200, -7900), (-3600, -7800), (400, -7700), (3600, -7100), (5900, -6900)],
        "sides": (-1,),
    },
    {
        "id": "LNK_D2_NorthCanalNorthBank", "district": 2, "kind": "street", "widthCm": 620, "headroomMinCm": 340, "gradePct": 0.5,
        "xy": [(-7200, -4900), (-3400, -5000), (600, -4900), (3400, -4300), (5900, -4200)],
        "sides": (1,),
    },
    {
        "id": "LNK_D2_BazaarWestLoop", "district": 2, "kind": "street", "widthCm": 560, "headroomMinCm": 320, "gradePct": 1.0,
        "xy": [(-5500, -3400), (-5900, -800), (-5200, 2200), (-5700, 4600)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_CrossCanalEast", "district": 2, "kind": "alley", "widthCm": 460, "headroomMinCm": 280, "gradePct": 0.5,
        "xy": [(-200, -3400), (-500, -600), (-100, 2400), (-300, 4600)],
        "sides": (-1,),
    },
    {
        "id": "LNK_D2_BazaarEastAvenue", "district": 2, "kind": "street", "widthCm": 580, "headroomMinCm": 320, "gradePct": 1.2,
        "xy": [(2900, -3400), (3400, -400), (2700, 2400), (3200, 4800)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_SouthCanalNorthBank", "district": 2, "kind": "street", "widthCm": 620, "headroomMinCm": 340, "gradePct": 0.5,
        "xy": [(-7200, 8800), (-3400, 8700), (800, 8700), (3400, 7700), (5900, 7500)],
        "sides": (1,),
    },
    {
        "id": "LNK_D2_SouthMarketAlley", "district": 2, "kind": "alley", "widthCm": 440, "headroomMinCm": 280, "gradePct": 0.5,
        "xy": [(-7200, -12000), (-3200, -12400), (1400, -11800), (5800, -12200)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_NorthMarketAlley", "district": 2, "kind": "alley", "widthCm": 440, "headroomMinCm": 280, "gradePct": 0.5,
        "xy": [(-7200, 12800), (-2600, 13200), (1800, 12500), (5800, 12900)],
        "sides": (-1, 1),
    },
    # D3
    {
        "id": "LNK_D3_CustomsAvenue", "district": 3, "kind": "street", "widthCm": 660, "headroomMinCm": 360, "gradePct": 1.0,
        "xy": [(-7100, -16800), (-2200, -16300), (3200, -17100), (8600, -16500), (13800, -16900)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D3_GuildhallPromenade", "district": 3, "kind": "street", "widthCm": 680, "headroomMinCm": 360, "gradePct": 1.5,
        "xy": [(-7100, -25200), (-1800, -24600), (3400, -25400), (8800, -24700), (13800, -25100)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D3_EasternCivicLane", "district": 3, "kind": "alley", "widthCm": 480, "headroomMinCm": 300, "gradePct": 1.0,
        "xy": [(8400, -22800), (9100, -20600), (8600, -18600)],
        "sides": (-1, 1),
    },
    # D4
    {
        "id": "LNK_D4_LanternStreetWest", "district": 4, "kind": "street", "widthCm": 620, "headroomMinCm": 340, "gradePct": 1.5,
        "xy": [(7800, -13200), (8300, -7600), (7700, -1800), (8200, 4200), (7700, 9600), (8100, 14400)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D4_TeahouseRidgeLane", "district": 4, "kind": "street", "widthCm": 540, "headroomMinCm": 320, "gradePct": 2.0,
        "xy": [(13500, -13200), (13100, -7400), (13700, -1400), (13200, 4600), (13600, 14400)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D4_TeahouseCrossSouth", "district": 4, "kind": "alley", "widthCm": 460, "headroomMinCm": 280, "gradePct": 2.5,
        "xy": [(8600, -6800), (10800, -6200), (12800, -6700)],
        "sides": (-1, 1),
    },
    # D5
    {
        "id": "LNK_D5_LowerHutong", "district": 5, "kind": "alley", "widthCm": 420, "headroomMinCm": 270, "gradePct": 2.0,
        "xy": [(16300, -26400), (16800, -18800), (16100, -11200), (16700, -3400), (16200, 4400), (16600, 14200)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_MidTerraceHutong", "district": 5, "kind": "alley", "widthCm": 400, "headroomMinCm": 265, "gradePct": 2.5,
        "xy": [(19300, -26400), (18900, -18400), (19600, -10600), (19000, -2800), (19500, 5200), (19100, 14200)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_UpperRidgeHutong", "district": 5, "kind": "stair_street", "widthCm": 380, "headroomMinCm": 265, "gradePct": 6.5,
        "xy": [(22200, -26400), (21800, -17600), (22300, -9600), (21900, -1800), (22300, 6200), (22000, 14200)],
        "sides": (-1, 1),
    },
    # D6
    {
        "id": "LNK_D6_PilgrimStairway", "district": 6, "kind": "stair_street", "widthCm": 520, "headroomMinCm": 320, "gradePct": 11.0,
        "xy": [(-2200, 17400), (-3400, 18800), (-4600, 20200), (-5200, 21100)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D6_WestHeadlandTerrace", "district": 6, "kind": "street", "widthCm": 540, "headroomMinCm": 320, "gradePct": 4.0,
        "xy": [(-13200, 18800), (-11200, 20600), (-9200, 22400), (-7400, 24400)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D6_EastRidgeVillage", "district": 6, "kind": "alley", "widthCm": 460, "headroomMinCm": 280, "gradePct": 5.0,
        "xy": [(600, 18800), (4200, 20600), (8200, 19800), (12400, 21400), (16800, 20200)],
        "sides": (-1, 1),
    },
)

# Additive v0.2.12 D2 expansion tables (DEC-135, DEC-136).
# Kept outside STREET_CORRIDOR_SPECS and _emit_modular_district() so BLD_D2_001..081
# and all D1/D3-D6 rows remain bit-identical.
D2_V0212_CORRIDORS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LNK_D2_WarehouseFreightLane", "district": 2, "kind": "street",
        "widthCm": 360, "headroomMinCm": 340, "gradePct": 0.8,
        "xy": [
            (-7000, -9350), (-3750, -9350), (-3750, -10980), (-2200, -10980),
            (-1100, -10940), (-820, -10850), (-600, -10450), (-600, -9350), (5600, -9350),
        ],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_EastTerraceLane", "district": 2, "kind": "alley",
        "widthCm": 380, "headroomMinCm": 280, "gradePct": 1.0,
        "xy": [(3400, -1400), (4450, -1400), (4450, -550), (4450, 900), (4450, 3450), (4450, 4850)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_SouthProduceCrossLane", "district": 2, "kind": "alley",
        "widthCm": 380, "headroomMinCm": 280, "gradePct": 0.8,
        "xy": [(4550, 7600), (4550, 9050), (3950, 9600), (3950, 11450), (4050, 12700)],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_SouthHillsideTerraceWalk", "district": 2, "kind": "stair_street",
        "widthCm": 320, "headroomMinCm": 320, "gradePct": 4.0,
        "xy": [(-7200, 14550), (-3600, 14650), (0, 14650), (2200, 14650), (5600, 14650)],
        "pointsCm": [[-7200, 14550, 560], [-3600, 14650, 560], [0, 14650, 590], [2200, 14650, 620], [5600, 14650, 640]],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D2_NorthBorderCartway", "district": 2, "kind": "alley",
        "widthCm": 380, "headroomMinCm": 280, "gradePct": 0.8,
        "xy": [
            (-950, -12300), (-250, -12850), (500, -12850), (600, -13300),
            (2250, -13300), (2400, -12850), (3400, -12850), (4450, -12200),
        ],
        "sides": (-1, 1),
    },
)

D2_V0212_WATER_STAIR: Dict[str, Any] = {
    "id": "LNK_D2_WarehouseWaterStair",
    "kind": "stair",
    "pointsCm": [[-2200, -7465, 318], [-2200, -7050, 40]],
    "widthCm": 240,
    "heightCm": 340,
    "from": "PUB_D2_Junction_01",
    "to": "PUB_D2_WaterEdge_03",
    "design": "None",
    "ownerId": "D2",
}

D2_V0212_BUILDINGS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "BLD_D2_082", "d_idx": 5, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-5250, -10050, 275], "yawDeg": 180,
        "streetLinkId": "LNK_D2_WarehouseFreightLane", "use": "GrainDealer",
    },
    {
        "id": "BLD_D2_083", "d_idx": 8, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [-6650, -10150, 256], "yawDeg": 180,
        "streetLinkId": "LNK_D2_WarehouseFreightLane", "use": "GrainDealer",
    },
    {
        "id": "BLD_D2_084", "d_idx": 6, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [650, -10050, 354], "yawDeg": 180,
        "streetLinkId": "LNK_D2_WarehouseFreightLane", "use": "TeaMerchant",
    },
    {
        "id": "BLD_D2_085", "d_idx": 9, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [2450, -10050, 407], "yawDeg": 180,
        "streetLinkId": "LNK_D2_WarehouseFreightLane", "use": "SilkShop",
    },
    {
        "id": "BLD_D2_086", "d_idx": 8, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [5150, -10100, 473], "yawDeg": 180,
        "streetLinkId": "LNK_D2_WarehouseFreightLane", "use": "SpiceMerchant",
    },
    {
        "id": "BLD_D2_087", "d_idx": 2, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-2920, -3150, 306], "yawDeg": 90,
        "streetLinkId": "LNK_D2_NorthCanalNorthBank", "use": "SpiceMerchant",
    },
    {
        "id": "BLD_D2_088", "d_idx": 3, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [-3700, -2550, 288], "yawDeg": 180,
        "streetLinkId": "LNK_D2_BazaarCenterLane", "use": "SilkShop",
    },
    {
        "id": "BLD_D2_089", "d_idx": 4, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-3750, 3150, 288], "yawDeg": 0,
        "streetLinkId": "LNK_D2_BazaarCenterLane", "use": "TeaMerchant",
    },
    {
        "id": "BLD_D2_090", "d_idx": 3, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [5150, -550, 479], "yawDeg": 270,
        "streetLinkId": "LNK_D2_EastTerraceLane", "use": "TeaMerchant",
    },
    {
        "id": "BLD_D2_091", "d_idx": 10, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [5200, 850, 475], "yawDeg": 270,
        "streetLinkId": "LNK_D2_EastTerraceLane", "use": "CeramicShop",
    },
    {
        "id": "BLD_D2_092", "d_idx": 7, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [5200, 3450, 474], "yawDeg": 270,
        "streetLinkId": "LNK_D2_EastTerraceLane", "use": "SilkShop",
    },
    {
        "id": "BLD_D2_093", "d_idx": 1, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [5200, 4650, 473], "yawDeg": 270,
        "streetLinkId": "LNK_D2_EastTerraceLane", "use": "Apothecary",
    },
    {
        "id": "BLD_D2_094", "d_idx": 5, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [3250, 11100, 420], "yawDeg": 90,
        "streetLinkId": "LNK_D2_SouthProduceCrossLane", "use": "GrainDealer",
    },
    {
        "id": "BLD_D2_095", "d_idx": 10, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [4550, 10300, 381], "yawDeg": 270,
        "streetLinkId": "LNK_D2_SouthProduceCrossLane", "use": "Tailor",
    },
    {
        "id": "BLD_D2_096", "d_idx": 9, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [-250, -13550, 346], "yawDeg": 180,
        "streetLinkId": "LNK_D2_NorthBorderCartway", "use": "Bookbinder",
    },
    {
        "id": "BLD_D2_097", "d_idx": 2, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [3400, -13500, 431], "yawDeg": 180,
        "streetLinkId": "LNK_D2_NorthBorderCartway", "use": "SpiceMerchant",
    },
)

# The two lanes share a level crossing. Keel Lane ends on the top stone of
# the existing south bridge approach. Keep the southwest corner free for loads.
D1_SHIPYARD_ROADS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LNK_D1_KeelLane", "district": 1, "kind": "alley",
        "widthCm": 360, "headroomMinCm": 320, "gradePct": 2.2,
        "pointsCm": [(-12970, 316, 206), (-12970, 3400, 210), (-13177, 4900, 212), (-13177, 6550, 236)],
    },
    {
        "id": "LNK_D1_LoftCross", "district": 1, "kind": "street",
        "widthCm": 420, "headroomMinCm": 340, "gradePct": 1.2,
        "pointsCm": [(-14317, 4900, 199), (-13177, 4900, 212), (-10000, 4900, 226)],
    },
)

D1_SHIPYARD_LOTS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "BLD_D1_066", "d_idx": 14, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [-13571, 1445, 208], "yawDeg": 92,
        "streetLinkId": "LNK_D1_KeelLane", "use": "RopeMaker", "groundPurpose": "Workshop",
    },
    {
        "id": "BLD_D1_067", "d_idx": 15, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-12278, 2870, 215], "yawDeg": 269,
        "streetLinkId": "LNK_D1_KeelLane", "use": "Shipwright", "groundPurpose": "DockWorkroom",
    },
    {
        "id": "BLD_D1_068", "d_idx": 16, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [-11590, 4074, 224], "yawDeg": 178,
        "streetLinkId": "LNK_D1_LoftCross", "use": "SailLoft", "groundPurpose": "Workshop",
        "upperPurpose": "Bedroom", "upperScreen": (45, 221, 360),
    },
    {
        "id": "BLD_D1_069", "d_idx": 17, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [-10860, 5646, 226], "yawDeg": 358,
        "streetLinkId": "LNK_D1_LoftCross", "use": "NetMending", "groundPurpose": "DockWorkroom",
    },
    {
        "id": "BLD_D1_070", "d_idx": 18, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [-11150, 1662, 224], "yawDeg": 101,
        "streetLinkId": "LNK_D1_CenterMarketLane", "use": "WharfStore", "groundPurpose": "MerchantShop",
    },
)

# North Border Cartway. Keep the central unloading space opposite stall 099.
# The eastern party house has a west-running screen beyond the stairwell.
D2_CARTWAY_LOTS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "BLD_D2_102", "d_idx": 13, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [2530, -13828, 416], "yawDeg": 185,
        "streetLinkId": "LNK_D2_NorthBorderCartway", "use": "GrainDealer",
        "groundPurpose": "MerchantShop",
    },
    {
        "id": "BLD_D2_103", "d_idx": 11, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [4215, -13516, 450], "yawDeg": 179,
        "streetLinkId": "LNK_D2_NorthBorderCartway", "use": "CeramicShop",
        "groundPurpose": "MerchantShop", "upperPurpose": "PrivateStudy",
        "upperScreen": (45, 221, 360),
    },
    {
        "id": "BLD_D2_104", "d_idx": 12, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [950, -13790, 371], "yawDeg": 181,
        "streetLinkId": "LNK_D2_NorthBorderCartway", "use": "Tailor",
        "groundPurpose": "Workshop",
    },
)

# (id, subfamily, var_idx, link_id, center_xy_or_xyz, yaw_deg, headroom_cm)
D2_V0212_CONNECTIVES: Tuple[Tuple[str, str, int, str, Tuple[int, ...], int, int], ...] = (
    ("CONN_D2_061", "Paifang", 2, "LNK_D2_WarehouseFreightLane", (-4500, -9350), 0, 420),
    ("CONN_D2_062", "MarketArcade", 2, "LNK_D2_NorthCanalNorthBank", (-550, -5000), 0, 360),
    ("CONN_D2_063", "OverheadSpan", 2, "LNK_D2_CrossCanalEast", (-350, 750), 82, 295),
    ("CONN_D2_064", "OverheadSpan", 8, "LNK_D2_CrossCanalEast", (-200, 2350), 82, 295),
    ("CONN_D2_065", "MasonryRetain", 2, "LNK_D2_EastTerraceLane", (5850, 650, 520), 90, 0),
    ("CONN_D2_066", "CourtyardWall", 2, "LNK_D2_EastTerraceLane", (5800, 4050, 505), 90, 300),
    ("CONN_D2_067", "MarketArcade", 3, "LNK_D2_SouthCanalNorthBank", (-2800, 8450), 0, 360),
    ("CONN_D2_068", "CivicFocal", 8, "LNK_D2_SouthProduceCrossLane", (4400, 11350), 0, 0),
    ("CONN_D2_069", "MarketArcade", 9, "LNK_D2_SouthHillsideTerraceWalk", (2150, 14650, 620), 0, 360),
    ("CONN_D2_070", "CourtyardWall", 8, "LNK_D2_SouthHillsideTerraceWalk", (-7150, 14550, 560), 0, 300),
)

# (id, hub_id, link_id, design_num, center_xyz, yaw_deg, steam_source, walk_lane_clear_cm)
D2_V0212_STALLS: Tuple[Tuple[str, str, str, int, Tuple[int, int, int], int, bool, int], ...] = (
    ("STL_D2_085", "HUB_D2_01", "LNK_D2_BazaarCenterLane", 14, (-3950, -1850, 280), 180, False, 240),
    ("STL_D2_086", "HUB_D2_01", "LNK_D2_BazaarCenterLane", 13, (-3450, 2650, 284), 0, True, 240),
    ("STL_D2_087", "HUB_D2_02", "LNK_D2_WarehouseFreightLane", 15, (-5050, -9450, 276), 180, False, 220),
    ("STL_D2_088", "HUB_D2_02", "LNK_D2_WarehouseFreightLane", 18, (-1650, -11050, 270), 0, False, 220),
    ("STL_D2_089", "HUB_D2_02", "LNK_D2_WarehouseFreightLane", 22, (150, -9450, 345), 180, False, 220),
    ("STL_D2_090", "HUB_D2_02", "LNK_D2_WarehouseFreightLane", 19, (3650, -9750, 434), 180, False, 220),
    ("STL_D2_091", "HUB_D2_02", "LNK_D2_NorthCanalNorthBank", 26, (-550, -4950, 343), 0, False, 240),
    ("STL_D2_092", "HUB_D2_03", "LNK_D2_CrossCanalEast", 6, (-520, -150, 355), 270, True, 220),
    ("STL_D2_093", "HUB_D2_03", "LNK_D2_CrossCanalEast", 27, (-380, 1650, 348), 270, False, 220),
    ("STL_D2_094", "HUB_D2_03", "LNK_D2_EastTerraceLane", 30, (4650, 150, 454), 270, False, 220),
    ("STL_D2_095", "HUB_D2_03", "LNK_D2_EastTerraceLane", 34, (4650, 4050, 456), 270, False, 220),
    ("STL_D2_096", "HUB_D2_04", "LNK_D2_SouthCanalNorthBank", 10, (-2850, 8650, 303), 0, False, 240),
    ("STL_D2_097", "HUB_D2_04", "LNK_D2_SouthProduceCrossLane", 21, (3450, 10450, 382), 90, True, 220),
    ("STL_D2_098", "HUB_D2_04", "LNK_D2_SouthProduceCrossLane", 28, (4950, 9450, 414), 270, False, 220),
    ("STL_D2_099", "HUB_D2_02", "LNK_D2_NorthBorderCartway", 31, (1350, -13450, 380), 180, False, 220),
    ("STL_D2_100", "HUB_D2_04", "LNK_D2_SouthHillsideTerraceWalk", 35, (2550, 14250, 477), 0, False, 220),
)

# (id, lot_or_conn_id, link_id, center_xyz, yaw_deg, activity)
D2_V0212_SCENES: Tuple[Tuple[str, str, str, Tuple[int, int, int], int, str], ...] = (
    ("SCN_D2_33", "BLD_D2_088", "LNK_D2_BazaarCenterLane", (-3450, -2100, 286), 180, "LaundryDrying"),
    ("SCN_D2_34", "BLD_D2_089", "LNK_D2_BazaarCenterLane", (-2850, 3650, 312), 0, "TeaService"),
    ("SCN_D2_35", "LM_CanalWarehouse", "LNK_D2_NorthCanalSouthBank", (-2500, -7550, 313), 0, "FreightUnloading"),
    ("SCN_D2_36", "BLD_D2_083", "LNK_D2_WarehouseFreightLane", (-6150, -9550, 264), 180, "NetRepair"),
    ("SCN_D2_37", "BLD_D2_086", "LNK_D2_WarehouseFreightLane", (4550, -9600, 458), 180, "FreightUnloading"),
    ("SCN_D2_38", "BLD_D2_019", "LNK_D2_CrossCanalEast", (-620, 850, 345), 270, "TeaService"),
    ("SCN_D2_39", "BLD_D2_091", "LNK_D2_EastTerraceLane", (4750, 1250, 448), 270, "TimberCarpentry"),
    ("SCN_D2_40", "BLD_D2_092", "LNK_D2_EastTerraceLane", (4750, 3950, 460), 270, "MarketStall"),
    ("SCN_D2_41", "BLD_D2_061", "LNK_D2_SouthCanalNorthBank", (-3200, 8300, 279), 0, "FreightUnloading"),
    ("SCN_D2_42", "BLD_D2_094", "LNK_D2_SouthProduceCrossLane", (4250, 11600, 425), 90, "MarketStall"),
    ("SCN_D2_43", "BLD_D2_096", "LNK_D2_NorthBorderCartway", (-250, -12650, 345), 180, "CustomsInspection"),
    ("SCN_D2_44", "CONN_D2_069", "LNK_D2_SouthHillsideTerraceWalk", (1950, 14450, 628), 0, "ShrineOffering"),
)

# Additive v0.2.13 D5 expansion & repair tables (DEC-139, DEC-140, DEC-141).
# Kept outside STREET_CORRIDOR_SPECS and _emit_modular_district() so BLD_D5_001..092,
# protected HUB_D5_01 odd stalls, and all D1-D4/D6 rows remain bit-identical.
D5_V0213_CORRIDORS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LNK_D5_NorthCrestCross", "district": 5, "kind": "stair_street",
        "widthCm": 340, "headroomMinCm": 280, "gradePct": 10.7,
        "xy": [
            (15650, -26450), (16300, -26400), (18050, -26450),
            (19300, -26400), (21400, -26450), (22200, -26400),
        ],
        "pointsCm": [
            [15650, -26450, 1300], [16300, -26400, 1300], [18050, -26450, 1439],
            [19300, -26400, 1622], [21400, -26450, 2000], [22200, -26400, 2000],
        ],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_WellSquareClimb", "district": 5, "kind": "stair_street",
        "widthCm": 320, "headroomMinCm": 280, "gradePct": 12.0,
        "xy": [
            (16600, -10400), (17950, -10400), (19600, -10400),
            (20800, -10400), (22300, -10400),
        ],
        "pointsCm": [
            [16600, -10400, 1458], [17950, -10400, 1515], [19600, -10400, 1773],
            [20800, -10400, 1958], [22300, -10400, 2143],
        ],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_WestRimLookoutStep", "district": 5, "kind": "stair_street",
        "widthCm": 280, "headroomMinCm": 280, "gradePct": 0.0,
        "xy": [(15150, -10400), (16100, -10400)],
        "pointsCm": [[15150, -10400, 1458], [16100, -10400, 1458]],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_CentralLoomSteps", "district": 5, "kind": "stair_street",
        "widthCm": 320, "headroomMinCm": 280, "gradePct": 12.4,
        "xy": [
            (16450, -6100), (18000, -6100), (19250, -6100),
            (20750, -6100), (22150, -6100),
        ],
        "pointsCm": [
            [16450, -6100, 1511], [18000, -6100, 1609], [19250, -6100, 1835],
            [20750, -6100, 1969], [22150, -6100, 2215],
        ],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_ScholarCourtClimb", "district": 5, "kind": "stair_street",
        "widthCm": 340, "headroomMinCm": 280, "gradePct": 11.8,
        "xy": [(16380, 1150), (17900, 1150), (19250, 1150)],
        "pointsCm": [[16380, 1150, 1602], [17900, 1150, 1631], [19250, 1150, 1940]],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_SouthMoonGateSteps", "district": 5, "kind": "stair_street",
        "widthCm": 240, "headroomMinCm": 265, "gradePct": 11.5,
        "xy": [
            (19420, 4450), (19850, 4450), (19850, 3800),
            (21180, 3800), (22200, 3950),
        ],
        "pointsCm": [
            [19420, 4450, 1987], [19850, 4450, 1987], [19850, 3800, 1978],
            [21180, 3800, 2380], [22200, 3950, 2383],
        ],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_SouthOrchardCross", "district": 5, "kind": "stair_street",
        "widthCm": 320, "headroomMinCm": 280, "gradePct": 13.0,
        "xy": [
            (16360, 8450), (17950, 8450), (19360, 8450),
            (20750, 8450), (22220, 8450),
        ],
        "pointsCm": [
            [16360, 8450, 1693], [17950, 8450, 1757], [19360, 8450, 2045],
            [20750, 8450, 2190], [22220, 8450, 2458],
        ],
        "sides": (-1, 1),
    },
    {
        "id": "LNK_D5_SouthTerraceCrest", "district": 5, "kind": "stair_street",
        "widthCm": 340, "headroomMinCm": 280, "gradePct": 13.2,
        "xy": [
            (16600, 14200), (17950, 14350), (19100, 14200),
            (20750, 14350), (22000, 14200), (22650, 14200),
        ],
        "pointsCm": [
            [16600, 14200, 1750], [17950, 14350, 1817], [19100, 14200, 2118],
            [20750, 14350, 2270], [22000, 14200, 2550], [22650, 14200, 2550],
        ],
        "sides": (-1, 1),
    },
)

D5_V0213_RESEAT_Z: Dict[str, int] = {
    "BLD_D5_032": 1622,
    "BLD_D5_033": 1622,
    "BLD_D5_037": 1625,
    "BLD_D5_038": 1631,
    "BLD_D5_039": 1636,
    "BLD_D5_045": 1760,
    "BLD_D5_048": 1729,
    "BLD_D5_050": 1791,
    "BLD_D5_052": 1851,
    "BLD_D5_054": 1909,
    "BLD_D5_055": 1939,
    "BLD_D5_056": 1969,
    "BLD_D5_059": 2030,
    "BLD_D5_061": 2090,
    "BLD_D5_063": 2000,
    "BLD_D5_064": 2000,
    "BLD_D5_079": 2093,
    "BLD_D5_081": 2163,
    "BLD_D5_087": 2370,
    "BLD_D5_089": 2441,
}

D5_V0213_BLD_057_RELOC: Dict[str, Any] = {
    "id": "BLD_D5_057",
    "centerCm": [20520, 4450, 1987],
    "yawDeg": 270,
    "streetLinkId": "LNK_D5_SouthMoonGateSteps",
}

D5_V0213_MID_TERRACE_NODE_Z: Dict[int, int] = {2: 1770, 4: 2000}
D5_V0213_HUB_02_Z: int = 1940

# (stall_id, center_xyz, yaw_deg) for 7 relocated HUB_D5_02 even stalls (zero overlap with CONN_D5_079).
D5_V0213_RELOCATED_STALLS: Dict[str, Tuple[Tuple[int, int, int], int]] = {
    "STL_D5_002": ((19060, -480, 1918), 92),
    "STL_D5_004": ((19260, 860, 1936), 260),
    "STL_D5_006": ((18620, 840, 1935), 74),
    "STL_D5_008": ((19360, 1740, 1948), 282),
    "STL_D5_010": ((18880, 1780, 1949), 102),
    "STL_D5_012": ((19400, 2260, 1956), 258),
    "STL_D5_014": ((19120, 2720, 1962), 14),
}

D5_V0213_RETHEMED_SCENES: Dict[str, str] = {
    "SCN_D5_01": "MarketStall",
    "SCN_D5_02": "LaundryDrying",
    "SCN_D5_05": "TeaService",
    "SCN_D5_09": "TimberCarpentry",
    "SCN_D5_10": "LaundryDrying",
    "SCN_D5_13": "ShrineOffering",
    "SCN_D5_17": "MarketStall",
    "SCN_D5_18": "LaundryDrying",
    "SCN_D5_21": "TeaService",
}

D5_V0213_SCENE_RESEAT_Z: Dict[str, int] = {
    "SCN_D5_05": 1622,
    "SCN_D5_06": 1622,
    "SCN_D5_10": 1625,
    "SCN_D5_11": 1631,
    "SCN_D5_12": 1636,
    "SCN_D5_18": 1760,
    "SCN_D5_21": 1729,
    "SCN_D5_23": 1791,
}

D5_V0213_BUILDINGS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "BLD_D5_093", "d_idx": 2, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [15650, -27150, 1300], "yawDeg": 180,
        "streetLinkId": "LNK_D5_NorthCrestCross", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_094", "d_idx": 5, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [18050, -27150, 1439], "yawDeg": 180,
        "streetLinkId": "LNK_D5_NorthCrestCross", "use": "TailorHome",
    },
    {
        "id": "BLD_D5_095", "d_idx": 8, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [21400, -27150, 2000], "yawDeg": 180,
        "streetLinkId": "LNK_D5_NorthCrestCross", "use": "ElderCourt",
    },
    {
        "id": "BLD_D5_096", "d_idx": 3, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [22780, -19050, 2000], "yawDeg": 270,
        "streetLinkId": "LNK_D5_UpperRidgeHutong", "use": "ScholarStudy",
    },
    {
        "id": "BLD_D5_097", "d_idx": 4, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [18580, -12400, 1744], "yawDeg": 88,
        "streetLinkId": "LNK_D5_MidTerraceHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_098", "d_idx": 5, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [15680, -4750, 1528], "yawDeg": 88,
        "streetLinkId": "LNK_D5_LowerHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_099", "d_idx": 10, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [22750, -3350, 2261], "yawDeg": 270,
        "streetLinkId": "LNK_D5_UpperRidgeHutong", "use": "GardenHouse",
    },
    {
        "id": "BLD_D5_100", "d_idx": 3, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [18620, -9350, 1788], "yawDeg": 88,
        "streetLinkId": "LNK_D5_MidTerraceHutong", "use": "TailorHome",
    },
    {
        "id": "BLD_D5_101", "d_idx": 3, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [15680, -1050, 1574], "yawDeg": 88,
        "streetLinkId": "LNK_D5_LowerHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_102", "d_idx": 5, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [15580, 2750, 1622], "yawDeg": 88,
        "streetLinkId": "LNK_D5_LowerHutong", "use": "TailorHome",
    },
    {
        "id": "BLD_D5_103", "d_idx": 7, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [18350, -550, 1915], "yawDeg": 88,
        "streetLinkId": "LNK_D5_MidTerraceHutong", "use": "WeaverHome",
    },
    {
        "id": "BLD_D5_104", "d_idx": 5, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [18380, 2450, 1958], "yawDeg": 88,
        "streetLinkId": "LNK_D5_MidTerraceHutong", "use": "ScholarStudy",
    },
    {
        "id": "BLD_D5_105", "d_idx": 1, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [21450, 2750, 2363], "yawDeg": 88,
        "streetLinkId": "LNK_D5_UpperRidgeHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_106", "d_idx": 6, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_ArcadeBay_01",
        "centerCm": [15620, 7450, 1681], "yawDeg": 88,
        "streetLinkId": "LNK_D5_LowerHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_107", "d_idx": 1, "apertureKind": "OpenStorefront",
        "storefrontFrame": "SM_Storefront_FoldedShutter_01",
        "centerCm": [15680, 12150, 1739], "yawDeg": 88,
        "streetLinkId": "LNK_D5_LowerHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_108", "d_idx": 7, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [21420, 7450, 2441], "yawDeg": 88,
        "streetLinkId": "LNK_D5_UpperRidgeHutong", "use": "WeaverHome",
    },
    {
        "id": "BLD_D5_109", "d_idx": 8, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [21420, 11550, 2509], "yawDeg": 88,
        "streetLinkId": "LNK_D5_UpperRidgeHutong", "use": "ArtisanHome",
    },
    {
        "id": "BLD_D5_110", "d_idx": 1, "apertureKind": "WorkingDoor",
        "storefrontFrame": None,
        "centerCm": [22650, 14850, 2550], "yawDeg": 0,
        "streetLinkId": "LNK_D5_SouthTerraceCrest", "use": "GardenHouse",
    },
)

# (id, subfamily, var_idx, link_id, center_xyz, yaw_deg, headroom_cm)
D5_V0213_CONNECTIVES: Tuple[Tuple[str, str, int, str, Tuple[int, int, int], int, int], ...] = (
    ("CONN_D5_071", "CourtyardWall", 5, "LNK_D5_NorthCrestCross", (19950, -26950, 1622), 0, 300),
    ("CONN_D5_072", "MasonryRetain", 5, "LNK_D5_NorthCrestCross", (20680, -26450, 1685), 0, 0),
    ("CONN_D5_073", "OverheadSpan", 5, "LNK_D5_LowerHutong", (16590, -23650, 1300), 86, 285),
    ("CONN_D5_074", "MasonryRetain", 5, "LNK_D5_WellSquareClimb", (17950, -10400, 1515), 0, 0),
    ("CONN_D5_075", "MasonryRetain", 5, "LNK_D5_CentralLoomSteps", (20750, -6100, 1969), 0, 0),
    ("CONN_D5_076", "OverheadSpan", 11, "LNK_D5_MidTerraceHutong", (19380, -8200, 1805), 94, 285),
    ("CONN_D5_077", "CivicFocal", 11, "LNK_D5_WellSquareClimb", (21950, -10400, 2143), 90, 0),
    ("CONN_D5_078", "OverheadSpan", 11, "LNK_D5_MidTerraceHutong", (19220, -1450, 1902), 86, 285),
    ("CONN_D5_079", "MarketArcade", 10, "LNK_D5_MidTerraceHutong", (19320, 200, 1926), 88, 360),
    ("CONN_D5_080", "CourtyardWall", 11, "LNK_D5_ScholarCourtClimb", (17880, 1780, 1629), 0, 300),
    ("CONN_D5_081", "Paifang", 5, "LNK_D5_MidTerraceHutong", (19220, 12650, 2105), 93, 420),
    ("CONN_D5_082", "CourtyardWall", 11, "LNK_D5_SouthOrchardCross", (20680, 8950, 2121), 0, 300),
    ("CONN_D5_083", "MarketArcade", 10, "LNK_D5_SouthTerraceCrest", (20650, 14350, 2364), 0, 360),
    ("CONN_D5_084", "MasonryRetain", 11, "LNK_D5_SouthTerraceCrest", (17950, 14590, 1817), 0, 0),
)

# (id, hub_id, link_id, design_num, center_xyz, yaw_deg, steam_source, walk_lane_clear_cm)
D5_V0213_STALLS: Tuple[Tuple[str, str, str, int, Tuple[int, int, int], int, bool, int], ...] = (
    ("STL_D5_015", "HUB_D5_01", "LNK_D5_NorthCrestCross", 15, (17180, -26620, 1300), 176, True, 220),
    ("STL_D5_016", "HUB_D5_01", "LNK_D5_NorthCrestCross", 16, (19400, -26700, 1622), 176, False, 220),
    ("STL_D5_017", "HUB_D5_01", "LNK_D5_MidTerraceHutong", 17, (19150, -10120, 1777), 184, False, 220),
    ("STL_D5_018", "HUB_D5_01", "LNK_D5_CentralLoomSteps", 18, (17150, -5920, 1514), 175, True, 220),
    ("STL_D5_019", "HUB_D5_01", "LNK_D5_UpperRidgeHutong", 19, (21920, -5850, 2219), 92, False, 220),
    ("STL_D5_020", "HUB_D5_02", "LNK_D5_LowerHutong", 20, (16320, 480, 1594), 86, False, 220),
    ("STL_D5_021", "HUB_D5_02", "LNK_D5_UpperRidgeHutong", 21, (21850, 2120, 2352), 88, False, 220),
    ("STL_D5_022", "HUB_D5_02", "LNK_D5_SouthOrchardCross", 22, (17050, 8280, 1691), 182, True, 220),
    ("STL_D5_023", "HUB_D5_02", "LNK_D5_SouthOrchardCross", 23, (20020, 8620, 2047), 4, False, 220),
    ("STL_D5_024", "HUB_D5_02", "LNK_D5_SouthTerraceCrest", 24, (21380, 14180, 2550), 178, True, 220),
)

# (id, lot_or_conn_id, link_id, center_xyz, yaw_deg, activity)
D5_V0213_SCENES: Tuple[Tuple[str, str, str, Tuple[int, int, int], int, str], ...] = (
    ("SCN_D5_25", "BLD_D5_093", "LNK_D5_NorthCrestCross", (15950, -26480, 1300), 180, "TeaService"),
    ("SCN_D5_26", "BLD_D5_094", "LNK_D5_NorthCrestCross", (18520, -26450, 1622), 180, "LaundryDrying"),
    ("SCN_D5_27", "BLD_D5_096", "LNK_D5_UpperRidgeHutong", (22260, -19050, 2000), 270, "TeaService"),
    ("SCN_D5_28", "BLD_D5_097", "LNK_D5_MidTerraceHutong", (19150, -12400, 1744), 88, "MarketStall"),
    ("SCN_D5_29", "CONN_D5_077", "LNK_D5_WellSquareClimb", (21620, -10420, 2143), 90, "ShrineOffering"),
    ("SCN_D5_30", "BLD_D5_098", "LNK_D5_LowerHutong", (16320, -4750, 1528), 88, "TeaService"),
    ("SCN_D5_31", "BLD_D5_099", "LNK_D5_UpperRidgeHutong", (22180, -3350, 2261), 270, "LaundryDrying"),
    ("SCN_D5_32", "BLD_D5_101", "LNK_D5_LowerHutong", (16260, -1050, 1574), 88, "TimberCarpentry"),
    ("SCN_D5_33", "CONN_D5_079", "LNK_D5_MidTerraceHutong", (18840, 320, 1928), 90, "TeaService"),
    ("SCN_D5_34", "CONN_D5_053", "LNK_D5_MidTerraceHutong", (18720, 1440, 1941), 90, "LaundryDrying"),
    ("SCN_D5_35", "BLD_D5_102", "LNK_D5_LowerHutong", (16150, 2750, 1622), 88, "LaundryDrying"),
    ("SCN_D5_36", "BLD_D5_057", "LNK_D5_SouthMoonGateSteps", (19880, 4450, 1987), 270, "ShrineOffering"),
    ("SCN_D5_37", "BLD_D5_105", "LNK_D5_UpperRidgeHutong", (21920, 2750, 2363), 88, "TimberCarpentry"),
    ("SCN_D5_38", "BLD_D5_106", "LNK_D5_LowerHutong", (16240, 7450, 1681), 88, "MarketStall"),
    ("SCN_D5_39", "BLD_D5_108", "LNK_D5_UpperRidgeHutong", (21960, 7450, 2441), 88, "LaundryDrying"),
    ("SCN_D5_40", "BLD_D5_060", "LNK_D5_MidTerraceHutong", (19380, 9465, 2059), 93, "TeaService"),
    ("SCN_D5_41", "BLD_D5_109", "LNK_D5_UpperRidgeHutong", (21960, 11550, 2509), 88, "TimberCarpentry"),
    ("SCN_D5_42", "BLD_D5_107", "LNK_D5_LowerHutong", (16260, 12150, 1739), 88, "TimberCarpentry"),
    ("SCN_D5_43", "CONN_D5_083", "LNK_D5_SouthTerraceCrest", (20020, 14020, 2118), 180, "ShrineOffering"),
    ("SCN_D5_44", "BLD_D5_110", "LNK_D5_SouthTerraceCrest", (22450, 14250, 2550), 0, "TeaService"),
)

# Additive v0.2.14 city-wide D1-D6 expansion & repair tables (DEC-144..146).
from shuangjin_v0214_tables import (  # noqa: E402, F401
    V0214_BUILDINGS_BY_DISTRICT,
    V0214_CONN_RELOC,
    V0214_CONNECTIVES_BY_DISTRICT,
    V0214_CORRIDORS,
    V0214_RELOCATED_STALLS,
    V0214_RESEAT_Z,
    V0214_RETHEMED_SCENES,
    V0214_SCENES_BY_DISTRICT,
    V0214_STALLS_BY_DISTRICT,
)

# Additive v0.2.16 D3 Guild & Maritime Customs expansion & repair tables (DEC-152, DEC-153).
from shuangjin_v0216_d3_tables import (  # noqa: E402, F401
    V0216_D3_BUILDINGS,
    V0216_D3_CONN_RELOC,
    V0216_D3_CONNECTIVES,
    V0216_D3_GROUND_PURPOSE_OVERRIDES,
    V0216_D3_SCENES,
    V0216_D3_STALLS,
)

from shuangjin_v0218c_d6_tables import V0218C_D6_BUILDINGS  # noqa: E402, F401
