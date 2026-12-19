"""Declarative v0.2.12 (SJ0212 v3) Shuangjin Proper city specifications and organic street splines."""

from __future__ import annotations

from typing import Any, Dict, Tuple

SEED = 108022
REVISION = 20261218

MAX_FILE_BYTES = 65536
TARGET_PAGE_BYTES = 54000
MAX_ROWS_PER_PAGE = 256
MAX_TOTAL_PAGES = 384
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
MAX_CORRIDOR_GAP_CM = 3500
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
    ("Paifang", 6),
    ("CourtyardWall", 12),
    ("MarketArcade", 9),
    ("OverheadSpan", 12),
    ("MasonryRetain", 10),
    ("CivicFocal", 12),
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
        "modular": 53, "landmarks": 1, "openStorefronts": 22,
        "stalls": 36, "scenes": 24, "hubs": 3, "boatSheds": 3,
        "uses": ("FreightDepot", "NetMending", "Shipwright", "CargoClerk", "WharfStore", "RopeMaker", "FishCuring", "SailLoft"),
        "commercialUses": ("WharfStore", "FishCuring", "FreightDepot", "RopeMaker", "Shipwright"),
    },
    {
        "num": 2,
        "id": "D2_CanalMarket",
        "minX": -7900, "maxX": 6400, "minY": -14300, "maxY": 15800,
        "modular": 81, "additiveModular": 16, "landmarks": 1,
        "openStorefronts": 57, "additiveOpenStorefronts": 9,
        "stalls": 100, "additiveStalls": 16,
        "scenes": 44, "additiveScenes": 12,
        "hubs": 4, "boatSheds": 2,
        "uses": ("SilkShop", "SpiceMerchant", "GrainDealer", "CeramicShop", "TeaMerchant", "Tailor", "Bookbinder", "Apothecary"),
        "commercialUses": ("SilkShop", "SpiceMerchant", "GrainDealer", "CeramicShop", "TeaMerchant", "Apothecary"),
    },
    {
        "num": 3,
        "id": "D3_GuildCustoms",
        "minX": -7900, "maxX": 14800, "minY": -27800, "maxY": -14700,
        "modular": 36, "landmarks": 2, "openStorefronts": 4,
        "stalls": 16, "scenes": 14, "hubs": 2, "boatSheds": 0,
        "uses": ("BrokerOffice", "ManifestClerk", "AssayRoom", "GuildChamber", "Notary", "BondedVault", "CourierPost", "CustomsAnnex"),
        "commercialUses": ("BrokerOffice", "CourierPost"),
    },
    {
        "num": 4,
        "id": "D4_LanternTeahouse",
        "minX": 6600, "maxX": 14800, "minY": -14300, "maxY": 15800,
        "modular": 52, "landmarks": 2, "openStorefronts": 30,
        "stalls": 42, "scenes": 24, "hubs": 3, "boatSheds": 0,
        "uses": ("TeaParlor", "NoodleHouse", "WineTavern", "LanternCraft", "GuestInn", "MusicSalon", "SweetShop", "CalligraphyShop"),
        "commercialUses": ("TeaParlor", "NoodleHouse", "WineTavern", "SweetShop", "LanternCraft"),
    },
    {
        "num": 5,
        "id": "D5_TerracedResidential",
        "minX": 15200, "maxX": 23300, "minY": -27800, "maxY": 15800,
        "modular": 92, "landmarks": 0, "openStorefronts": 4,
        "stalls": 14, "scenes": 24, "hubs": 2, "boatSheds": 0,
        "uses": ("FamilyHouse", "WeaverHome", "ScholarStudy", "ElderCourt", "TailorHome", "GardenHouse", "ArtisanHome", "CourtyardDwelling"),
        "commercialUses": ("TailorHome", "ArtisanHome"),
    },
    {
        "num": 6,
        "id": "D6_HarborShrine",
        "minX": -18000, "maxX": 22800, "minY": 16300, "maxY": 27400,
        "modular": 19, "landmarks": 1, "openStorefronts": 6,
        "stalls": 12, "scenes": 12, "hubs": 2, "boatSheds": 0,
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
