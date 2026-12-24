"""Z1_GuildWest — Guild West Cross & North Terminus Showcase (4-stage hero street, DEC-153).

Owns 11 modular lots (BLD_D3_008, 028, 029, 039..041, 051..055),
4 stalls (STL_D3_017, 018, 027, 028), and 5 scenes (SCN_D3_15, 16, 29..31),
plus sheltered dry receiving bay items inside CONN_D3_109 and BLD_D3_040 north return.
Wave 4 (ARCH-009): 0.5-3 m hand-scale material honesty, organic micro-angles, knotted
hemp cordage, oil-paper tea parcels, crooked courier slip over former rice banner,
contact wear marks, zero identical rigid box stacks, and inward upper-cabinet fix (D3-C-009).
Wave 5: local curb deposits, swept thresholds, handling wear and task lighting.
The lapped windward tiles and three ridge repairs on 039 live in the D3 kit FBXs.
Dimensions in cm, placement in support space; zero modulo dressing.
"""

from __future__ import annotations

import math

SUBZONE_ID = "guild_west"
OWNED_CONNECTIVES = ()
OWNED_LANDMARKS = ()

OWNED_LOT_IDS = (
    "BLD_D3_008",
    "BLD_D3_028",
    "BLD_D3_029",
    "BLD_D3_039",
    "BLD_D3_040",
    "BLD_D3_041",
    "BLD_D3_051",
    "BLD_D3_052",
    "BLD_D3_053",
    "BLD_D3_054",
    "BLD_D3_055",
)
OWNED_STALL_IDS = ("STL_D3_017", "STL_D3_018", "STL_D3_027", "STL_D3_028")
OWNED_SCENE_IDS = ("SCN_D3_15", "SCN_D3_16", "SCN_D3_29", "SCN_D3_30", "SCN_D3_31")


def build_meshes(ctx):
    return False


# ---------------------------------------------------------------------------
# Bespoke non-modulo per-room craft & Wave 4 micro-detail plans (all 22 Z1 spaces).
# Ground entries: (id, code, x, y, yaw, layer)
# Surface entries: (parent_id, id, code, dx, dy, layer[, rel_yaw]) in parent local XY.
# Every ground-floor shop keeps X in [-100, +100] clear (>= 200 cm aisle),
# respects kit stair/door exclusions and Plan.floor_fixture() bays, uses zero
# Bedroom/bed furniture (F3/F15/F21/F45) on ground floors, carries trade-specific
# contact wear and organic hand-placed micro-angles, eliminates identical rigid
# box stacks, and aligns hero counters and interrupted work into entrance sightlines.
# ---------------------------------------------------------------------------
_ROOM_PLANS = {
    # --- BLD_D3_008: 3F South-Terminus Inter-Port Courier Clearinghouse ---
    "BLD_D3_008_Sp_01": {
        "ground": (
            ("Counter", "F29", 182, -268, 0, "Primary"),
            ("ScaleReturn", "F35", 130, -138, -90, "Primary"),
            ("ClearingChest", "F27", 288, -138, -90, "Primary"),
            ("Shelves", "F22", 176, 316, 0, "Primary"),
            ("ParcelWall", "F34", 316, 110, -90, "Primary"),
            ("WorkBench", "F19", -212, 268, 0, "Primary"),
            ("FloorWear", "W06", 205, 85, 0, "Incidental"),
        ),
        "surface": (
            ("Counter", "Kettle", "D13", 40, 0, "Functional"),
            ("Counter", "DispatchChest", "D30", -34, 2, "Functional"),
            ("Counter", "PortPackets", "B04", 2, 10, "Incidental", 9),
            ("Counter", "TwineSpool", "P11", -5, -11, "Incidental", -12),
            ("Counter", "StewardCup", "C01", 14, -10, "Incidental", 11),
            ("ScaleReturn", "BrassScale", "D28", 22, 0, "Functional"),
            ("ScaleReturn", "SeaChart", "B19", -36, 0, "Incidental"),
            ("ClearingChest", "CargoBasket", "D26", -48, 0, "Functional"),
            ("ClearingChest", "SilkWrap", "T04", 48, 0, "Incidental", -7),
            ("WorkBench", "WatchLamp", "D01", -48, 16, "Functional"),
            ("WorkBench", "ScrollRack", "D22", 34, 18, "Functional"),
            ("WorkBench", "PortRegister", "B03", -20, -16, "Incidental"),
            ("WorkBench", "PacketRub", "W13", 42, -18, "Incidental"),
        ),
    },
    "BLD_D3_008_Sp_02": {
        "ground": (
            ("F0", "F37", 232, -88, -90, "Primary"),
            ("F1", "F08", 142, -88, 90, "Primary"),
            ("F3", "F10", 268, 316, 0, "Primary"),
            ("Stock", "D08", 155, 312, 0, "Functional"),
            ("Contact", "W01", 220, 40, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "TeaTray", "D17", 36, 14, "Functional"),
            ("F0", "SupperDish", "E06", -36, 0, "Incidental"),
            ("F0", "TeaBowlA", "C09", -36, 22, "Incidental"),
            ("F0", "TeaBowlB", "C15", 34, -20, "Incidental"),
        ),
    },
    "BLD_D3_008_Sp_03": {
        "ground": (
            ("F0", "F31", 236, -72, -90, "Primary"),
            ("F1", "F32", 142, -72, 90, "Primary"),
            ("F2", "F33", 226, 248, 0, "Primary"),
            ("F3", "F34", -216, 314, 0, "Primary"),
            ("Stock", "D31", 312, 55, 0, "Functional"),
            ("Contact", "W12", 215, 115, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "CargoJar", "D37", -44, 14, "Functional"),
            ("F0", "FreightCask", "D31", 42, 12, "Functional"),
            ("F0", "Manifest", "B12", -34, -18, "Incidental"),
            ("F0", "CordSpool", "P07", 26, -18, "Incidental"),
        ),
    },
    # --- BLD_D3_028: NW Corner Bonded Vault Lockup ---
    "BLD_D3_028_Sp_01": {
        "ground": (
            ("TallyCounter", "F29", 128, -112, -90, "Primary"),
            ("VaultBench", "F25", 156, 86, -90, "Primary"),
            ("WatchStool", "F26", 156, 212, 0, "Primary"),
            ("VaultShelves", "F28", 168, 336, 0, "Primary"),
            ("VaultChest", "F27", -186, 224, 90, "Primary"),
            ("FloorCask", "D31", -174, 342, 0, "Functional"),
            ("StoolDrag", "W07", 216, 216, 90, "Incidental"),
        ),
        "surface": (
            ("TallyCounter", "HornLantern", "D01", -36, 0, "Functional"),
            ("TallyCounter", "CrateRegister", "B03", 8, 2, "Incidental"),
            ("TallyCounter", "CrateTag", "B04", 42, 10, "Incidental", -8),
            ("TallyCounter", "Cup", "C01", 44, -10, "Incidental", 12),
            ("VaultBench", "SealBox", "D30", -44, 16, "Functional"),
            ("VaultBench", "CargoBasket", "D26", 34, 14, "Functional"),
            ("VaultBench", "Manifest", "B12", -42, -18, "Incidental", 7),
            ("VaultBench", "DeskWear", "W04", 26, -18, "Incidental"),
            ("VaultChest", "SilkBale", "T08", -48, 0, "Incidental", 6),
            ("VaultChest", "SpiceCrock", "D37", 48, 0, "Functional"),
        ),
    },
    "BLD_D3_028_Sp_02": {
        "ground": (
            ("F0", "F19", 146, -68, -90, "Primary"),
            ("F1", "F20", 146, 44, 0, "Primary"),
            ("F3", "F22", 168, 336, 0, "Primary"),
            ("Stock", "D24", -175, 336, 0, "Functional"),
            ("Contact", "W02", 215, -68, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "Inkstone", "D23", -40, 12, "Functional"),
            ("F0", "OpenLedger", "B15", 28, -10, "Incidental"),
            ("F0", "ScrollTube", "B14", 34, 18, "Incidental"),
            ("F0", "ClerkCup", "C01", -44, -18, "Incidental"),
        ),
    },
    # --- BLD_D3_029: NE Corner Bonded Warehouse & Overflow Archive ---
    "BLD_D3_029_Sp_01": {
        "ground": (
            ("ManifestDesk", "F25", 152, -32, -90, "Primary"),
            ("PorterStool", "F26", 242, -32, -90, "Primary"),
            ("BondedRackA", "F28", 178, 276, 0, "Primary"),
            ("BondedRackB", "F34", 336, 276, 0, "Primary"),
            ("BulkChest", "F27", 356, 52, -90, "Primary"),
            ("WestCargoRack", "F30", -128, -18, 90, "Primary"),
            ("RearVaultChest", "F33", -212, 254, 0, "Primary"),
            ("HandcartScore", "W19", 259, 132, 90, "Incidental"),
        ),
        "surface": (
            ("ManifestDesk", "ParcelBasket", "D26", -42, 16, "Functional"),
            ("ManifestDesk", "TeaJar", "D25", 46, 14, "Functional", 11),
            ("ManifestDesk", "OpenManifest", "B11", -36, -18, "Incidental"),
            ("ManifestDesk", "TwineSpool", "P11", 4, -20, "Incidental", -13),
            ("ManifestDesk", "DeskWear", "W01", 44, -20, "Incidental"),
            ("BulkChest", "CargoCask", "D31", -48, 0, "Functional"),
            ("BulkChest", "TiedGoods", "D38", 48, 0, "Functional"),
            ("RearVaultChest", "IronCask", "D31", -62, 0, "Functional"),
            ("RearVaultChest", "Strongbox", "D30", 62, 0, "Functional"),
        ),
    },
    "BLD_D3_029_Sp_02": {
        "ground": (
            ("F0", "F37", 256, -80, -90, "Primary"),
            ("F1", "F38", 150, -80, 90, "Primary"),
            ("F3", "F40", 332, 276, 0, "Primary"),
            ("F2", "F39", -210, 254, 0, "Primary"),
            ("Stock", "D42", 184, 276, 0, "Functional"),
            ("Contact", "W03", 235, 30, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "ScrollStand", "D22", -34, 14, "Functional"),
            ("F0", "BoundLedger", "B01", 34, -12, "Incidental"),
            ("F0", "ScrollTube", "B02", 34, 14, "Incidental"),
            ("F0", "TeaCup", "C09", -44, -18, "Incidental"),
            ("F2", "ArchiveBox", "D42", -70, 0, "Functional"),
            ("F2", "ManifestStack", "B17", 70, 0, "Incidental"),
        ),
    },
    # --- BLD_D3_039: Former Rice Shop -> Courier & Tea-Sample Post (C04 + Z1 Study) ---
    "BLD_D3_039_Sp_01": {
        "ground": (
            ("Counter", "F29", 182, -196, 0, "Primary"),
            ("Return", "F35", 130, -68, -90, "Primary"),
            ("Shelves", "F34", 182, 284, 0, "Primary"),
            ("ScrollRack", "F40", 346, 284, 0, "Primary"),
            ("TeaChestRack", "F28", 404, 48, -90, "Primary"),
            ("WorkBench", "F25", -154, -78, 90, "Primary"),
            ("ClerkStool", "F26", -154, 52, 90, "Primary"),
            ("CargoChest", "F27", -212, 260, 0, "Primary"),
            ("FloorCask", "D31", 322, -162, 0, "Functional"),
            ("DispatchBox", "D30", 292, 130, 0, "Functional"),
            ("HeelRub", "W06", 158, 111, 90, "Incidental"),
            ("CordClippings", "W26", 261, 233, 180, "Incidental"),
        ),
        "surface": (
            # Hero 0.5-3 m interrupted wrapping tableau on Counter (119x44 cm):
            # crinkled folded oil-paper brick-tea packets, leather shears/tool roll,
            # open tea-seal dispatch manifest and a woven-hemp twine spool.
            # Clear the old kettle station for wrapping. The near edge is rubbed
            # honey-light by wrists, with pale wax caught at the right end only.
            ("CargoChest", "Kettle", "D13", 0, 0, "Functional"),
            ("Counter", "WristRub", "W03", -24, -13, "Incidental"),
            ("Counter", "SealWax", "W04", 44, -10, "Incidental"),
            ("Counter", "TeaPackets", "M07", -43, 14, "Incidental"),
            ("Counter", "BrassShears", "P14", -41, 1, "Incidental"),
            ("Counter", "InkManifest", "B03", -6, 8, "Incidental"),
            ("Counter", "TwineSpool", "P11", 21, 10, "Incidental", -14),
            ("Counter", "CourierPacket", "B04", 20, -11, "Incidental"),
            ("Counter", "SampleCup", "C09", 46, 12, "Incidental", 12),
            # Adjacent Return (120x44 cm): inkstone + wet reed brushes, soft cinched
            # cloth/oil-paper parcel bundle, and wicker twine dish with trailing cord.
            ("Return", "Inkstone", "D23", -32, 0, "Functional"),
            ("Return", "ParcelBundle", "T08", 16, 0, "Incidental"),
            ("Return", "TwineDish", "P04", 49, 0, "Incidental", 86),
            # Right-flank packing WorkBench (154x82 cm): wicker spool basket, courier
            # satchel, loose cord dish, open manifest, guild packet & former rice grains.
            ("WorkBench", "TwineBasket", "D32", -42, 16, "Functional"),
            ("WorkBench", "CourierSatchel", "P05", 48, 18, "Incidental", 11),
            ("WorkBench", "TwineDishB", "P08", 14, 18, "Incidental", -9),
            ("WorkBench", "DispatchManifest", "B11", 34, -16, "Incidental"),
            ("WorkBench", "GuildPacket", "B16", -8, -18, "Incidental", -11),
            ("WorkBench", "DeskWear", "W04", -44, -20, "Incidental"),
            ("CargoChest", "ReadyParcels", "D26", -48, 0, "Functional"),
            ("CargoChest", "BoundSatchel", "T04", 48, 0, "Incidental", -7),
        ),
    },
    "BLD_D3_039_Sp_02": {
        "ground": (
            ("F0", "F13", 242, -88, -90, "Primary"),
            ("F1", "F14", 148, -122, 90, "Primary"),
            ("GuestStool", "F14", 148, -54, 90, "Primary"),
            # D3-C-009 fix: front-wall cabinet F3 rotated to yaw=180 facing inward (+Y).
            ("F3", "F16", 358, -228, 180, "Primary"),
            ("F5", "F18", 358, 294, 0, "Primary"),
            ("Stock", "D08", 256, 268, 0, "Functional"),
            ("Contact", "W01", 225, 36, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "TeaTray", "D17", 38, 12, "Functional"),
            ("F0", "CupA", "C01", 34, -20, "Incidental", -12),
            ("F0", "TeaCakes", "E04", -38, 0, "Incidental"),
            ("F0", "CupB", "C09", -38, 22, "Incidental", 14),
        ),
    },
    # --- BLD_D3_040: AUDITED MUNDANE INTERIOR Maritime Shipping Brokerage (C03) ---
    "BLD_D3_040_Sp_01": {
        "ground": (
            ("LedgerCounter", "F29", 130, -110, -90, "Primary"),
            ("LedgerDesk", "F19", 148, 72, -90, "Primary"),
            ("BrokerSeat", "F20", 218, 72, -90, "Primary"),
            ("ShipperBench", "F26", 146, 212, 0, "Primary"),
            ("LedgerShelves", "F22", 174, 344, 0, "Primary"),
            ("ScrollArchive", "F40", -174, 344, 0, "Primary"),
            ("BrokerTrunk", "F27", -196, 212, 90, "Primary"),
            ("WaitingSatchel", "D24", 216, 232, 0, "Functional"),
            ("BrokerHeel", "W21", 209, -42, 90, "Incidental"),
            ("PaperLint", "W04", -126, 284, 180, "Incidental"),
        ),
        "surface": (
            # Reception LedgerCounter (119x44 cm): worn brass/iron abacus, open manifest,
            # shipping-stamped bill-of-lading packet, stoppered cinnabar wax vessel & teacup.
            ("LedgerCounter", "Abacus", "D29", -31, 0, "Functional"),
            ("LedgerCounter", "BillOfLading", "B11", 16, 6, "Incidental"),
            ("LedgerCounter", "LadingPacket", "B04", 14, -14, "Incidental"),
            ("LedgerCounter", "CinnabarWax", "M05", 43, 11, "Incidental", 14),
            ("LedgerCounter", "Cup", "C01", 48, -11, "Incidental", -11),
            # Broker LedgerDesk (153x81 cm): inkstone + wet reed brushes, paired brush rest,
            # ink spatters, brass-clasped strongbox, maritime river chart & guild packet.
            ("LedgerDesk", "Inkstone", "D23", -46, 18, "Functional"),
            ("LedgerDesk", "WetBrushRest", "C22", 1, 22, "Incidental"),
            ("LedgerDesk", "DeskWear", "W02", 2, 2, "Incidental"),
            ("LedgerDesk", "Strongbox", "D30", 46, 18, "Functional"),
            ("LedgerDesk", "MaritimeChart", "B19", -36, -20, "Incidental"),
            ("LedgerDesk", "GuildPacket", "B16", 8, -22, "Incidental"),
            ("LedgerDesk", "DeskLamp", "D01", 52, -18, "Functional"),
            ("BrokerTrunk", "CargoBasket", "D26", -48, 0, "Functional"),
            ("BrokerTrunk", "BoundLedgers", "B09", 48, 0, "Incidental", 8),
        ),
    },
    "BLD_D3_040_Sp_02": {
        "ground": (
            ("F0", "F07", 162, -92, -90, "Primary"),
            ("F1", "F08", 162, 18, 0, "Primary"),
            ("F3", "F10", 174, 344, 0, "Primary"),
            ("F4", "F04", -174, 344, 0, "Primary"),
            ("Stock", "D08", 205, 255, 0, "Functional"),
            ("Contact", "W10", 160, 260, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "KitchenPail", "D07", -48, 16, "Functional"),
            ("F0", "PrepTray", "D11", 34, 14, "Functional"),
            ("F0", "RiceBowl", "C02", -34, -18, "Incidental"),
            ("F0", "MealDish", "E02", 32, -18, "Incidental"),
        ),
    },
    # --- BLD_D3_041: North Express Dispatch Kiosk (0 Bedroom props) ---
    "BLD_D3_041_Sp_01": {
        "ground": (
            ("Counter", "R28", 182, -146, 0, "Primary"),
            ("Shelves", "F34", 174, 204, 0, "Primary"),
            ("WingMat", "W49", 5, 38, 0, "Incidental"),
            ("ScrollRack", "R34", -174, 204, 0, "Primary"),
            ("DispatchReturn", "F41", 258, 12, -90, "Primary"),
            ("WorkBench", "F25", -154, -32, 90, "Primary"),
            ("RunnerStool", "F26", -238, -32, 90, "Primary"),
            ("FloorWear", "W14", 156, -54, 0, "Incidental"),
        ),
        "surface": (
            ("Counter", "Kettle", "D13", 41, 0, "Functional"),
            ("Counter", "RunnerSatchel", "P09", -44, 10, "Incidental", -8),
            ("Counter", "TwineDish", "P04", -42, -11, "Incidental"),
            ("Counter", "WaybillRegister", "B03", -5, 7, "Incidental"),
            ("Counter", "ExpressPacket", "B04", -8, -14, "Incidental"),
            ("Counter", "TeaMug", "C09", 17, -13, "Incidental", 13),
            ("DispatchReturn", "TokenBox", "D24", -34, 0, "Functional"),
            ("DispatchReturn", "BrassCandle", "D45", 34, 0, "Functional"),
            ("WorkBench", "ParcelBasket", "D20", -38, 14, "Functional"),
            ("WorkBench", "RainPouchFold", "T12", 40, 14, "Incidental", -6),
            ("WorkBench", "RouteSlips", "B23", 10, -18, "Incidental"),
            ("WorkBench", "TwineSpool", "P07", 48, -18, "Incidental", 14),
            ("WorkBench", "StrapRub", "W13", -45, -20, "Incidental"),
        ),
    },
    # --- BLD_D3_051: Bonded Tea-Weighing & Crate-Dispatch House ---
    "BLD_D3_051_Sp_01": {
        "ground": (
            ("Counter", "F29", 182, -234, 0, "Primary"),
            ("WeighTable", "F25", 152, -46, -90, "Primary"),
            ("Shelves", "F28", 178, 274, 0, "Primary"),
            ("CaddyShelves", "F16", 336, 274, 0, "Primary"),
            ("CrateRack", "F30", 392, 46, -90, "Primary"),
            ("WorkBench", "F31", -150, -64, 90, "Primary"),
            ("TeaChest", "F27", -210, 250, 0, "Primary"),
            ("TeaJarFloor", "D37", 320, -178, 0, "Functional"),
            ("ChestDrag", "W27", 282, 110, 90, "Incidental"),
        ),
        "surface": (
            ("Counter", "Kettle", "D13", 41, 0, "Functional"),
            ("Counter", "GradingTray", "D17", -30, 0, "Functional"),
            ("Counter", "TeaOrder", "B04", 12, 11, "Incidental"),
            ("Counter", "TwineSpoolFront", "P07", 3, -11, "Incidental", -12),
            ("Counter", "SampleCup", "C17", 18, -11, "Incidental", 11),
            ("WeighTable", "BeamScale", "D28", -34, 20, "Functional"),
            ("WeighTable", "TastingSpoon", "C06", 28, 24, "Incidental"),
            ("WeighTable", "TeaGradeLedger", "B03", 36, -12, "Incidental"),
            ("WeighTable", "SamplePackets", "M11", 36, 10, "Incidental"),
            ("WeighTable", "ScaleWear", "W03", -34, -18, "Incidental"),
            ("WorkBench", "Strongbox", "D30", -42, 16, "Functional"),
            ("WorkBench", "TeaBasket", "D26", 34, 14, "Functional"),
            ("WorkBench", "DispatchSlips", "B04", -34, -18, "Incidental", 8),
            ("WorkBench", "TwineSpool", "P11", 28, -18, "Incidental", -11),
            ("TeaChest", "TeaCask", "D31", -48, 0, "Functional"),
            ("TeaChest", "WrappedTea", "T08", 48, 0, "Incidental", 6),
        ),
    },
    "BLD_D3_051_Sp_02": {
        "ground": (
            ("F0", "F19", 262, -84, -90, "Primary"),
            ("F1", "F20", 154, -84, 90, "Primary"),
            ("F3", "F22", 332, 274, 0, "Primary"),
            ("F2", "F27", -210, 252, 0, "Primary"),
            ("Stock", "D24", 184, 274, 0, "Functional"),
            ("Contact", "W03", 240, 32, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "Abacus", "D29", -42, 16, "Functional"),
            ("F0", "Inkstone", "D23", 38, 16, "Functional"),
            ("F0", "Manifest", "B11", -34, -20, "Incidental"),
            ("F0", "TeaCup", "C09", 40, -20, "Incidental"),
            ("F2", "VaultBox", "D30", -48, 0, "Functional"),
            ("F2", "ArchivePackets", "B12", 48, 0, "Incidental"),
        ),
    },
    # --- BLD_D3_052: SE Mouth Customs Tally & Pass-Slip Kiosk ---
    "BLD_D3_052_Sp_01": {
        "ground": (
            ("Counter", "R29", 182, -146, 0, "Primary"),
            ("PermitMat", "W50", -6, 33, 0, "Incidental"),
            ("Shelves", "R35", 174, 204, 0, "Primary"),
            ("ScrollShelves", "F40", -174, 204, 0, "Primary"),
            ("TallyConsole", "F23", 258, 16, -90, "Primary"),
            ("WorkBench", "F19", -154, -28, 90, "Primary"),
            ("ClerkStool", "F20", -238, -28, 90, "Primary"),
            ("FloorWear", "W08", 158, -52, 0, "Incidental"),
        ),
        "surface": (
            ("Counter", "Kettle", "D13", 41, 0, "Functional"),
            ("Counter", "Inkstone", "D23", -26, 0, "Functional"),
            ("Counter", "PassPacket", "B16", 12, 10, "Incidental"),
            ("Counter", "TeaBowl", "C09", 14, -10, "Incidental", -11),
            ("TallyConsole", "ScrollStand", "D22", -18, 0, "Functional"),
            ("TallyConsole", "TallyPackets", "B04", 36, 0, "Incidental", 8),
            ("WorkBench", "Abacus", "D29", -40, 16, "Functional"),
            ("WorkBench", "CinnabarCrock", "M05", 4, 18, "Incidental", 12),
            ("WorkBench", "StampBox", "D30", 42, 16, "Functional"),
            ("WorkBench", "OpenTally", "B03", -38, -18, "Incidental"),
            ("WorkBench", "StampSpill", "W16", 0, -22, "Incidental"),
            ("WorkBench", "PassSlips", "B23", 40, -18, "Incidental"),
        ),
    },
    # --- BLD_D3_053: Guild Freight Manifest Archive House ---
    "BLD_D3_053_Sp_01": {
        "ground": (
            ("PressDesk", "F37", 152, -32, -90, "Primary"),
            ("ArchivistSeat", "F38", 242, -32, -90, "Primary"),
            ("ArchiveShelvesA", "F40", 178, 274, 0, "Primary"),
            ("ArchiveShelvesB", "F22", 336, 274, 0, "Primary"),
            ("CedarChests", "F39", 356, 54, -90, "Primary"),
            ("WestArchiveBench", "F41", -138, -12, 90, "Primary"),
            ("RearArchiveChest", "F39", -210, 250, 0, "Primary"),
            ("BrushCrock", "D21", 342, -96, 0, "Functional"),
            ("FloorWear", "W06", 242, 134, 0, "Incidental"),
        ),
        "surface": (
            ("PressDesk", "Inkstone", "D23", -44, 18, "Functional"),
            ("PressDesk", "BrushRest", "C22", 2, 22, "Incidental"),
            ("PressDesk", "BoundLedgers", "B09", 44, 18, "Incidental", -7),
            ("PressDesk", "PressWear", "W06", 2, 2, "Incidental"),
            ("PressDesk", "OpenRegister", "B15", -38, -20, "Incidental"),
            ("PressDesk", "TwineSpool", "P15", 16, -20, "Incidental", 13),
            ("PressDesk", "ScrollTube", "B10", 46, -20, "Incidental"),
            ("CedarChests", "ArchiveBoxA", "D42", -70, 0, "Functional"),
            ("CedarChests", "ArchiveStack", "B17", 70, 0, "Incidental", 6),
            ("WestArchiveBench", "ScrollStand", "D22", -18, 0, "Functional"),
            ("WestArchiveBench", "SealBundle", "B16", 36, 0, "Incidental", -9),
            # Distinct rear chest dressing (zero identical D42+B17 box repetition).
            ("RearArchiveChest", "ArchiveBasket", "D20", -62, 0, "Functional"),
            ("RearArchiveChest", "ScrollBundle", "B14", 66, 0, "Incidental", -6),
        ),
    },
    "BLD_D3_053_Sp_02": {
        "ground": (
            ("F0", "F43", 256, -74, -90, "Primary"),
            ("F1", "F44", 150, -74, 90, "Primary"),
            ("F3", "F46", 336, 274, 0, "Primary"),
            ("F5", "F48", -210, 274, 0, "Primary"),
            ("Stock", "D44", 184, 274, 0, "Functional"),
            ("Contact", "W01", 232, 34, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "Tools", "D43", 0, 12, "Functional"),
            ("F0", "Candle", "D45", -50, 14, "Functional"),
            ("F0", "Tablets", "D46", 36, -18, "Functional"),
            ("F0", "OfferingCup", "C25", -44, -18, "Incidental"),
        ),
    },
    # --- BLD_D3_054: Artisan Shipping Crate-Making & Wax-Sealing Workshop ---
    "BLD_D3_054_Sp_01": {
        "ground": (
            ("Counter", "F29", 182, -196, 0, "Primary"),
            ("WorkBench", "F31", 154, -24, -90, "Primary"),
            ("Shelves", "F28", 182, 284, 0, "Primary"),
            ("SlatRack", "F12", 344, 284, 0, "Primary"),
            ("EastWorkshopChest", "F33", 384, 48, -90, "Primary"),
            ("WaxHearth", "F07", -154, -64, 90, "Primary"),
            ("RearCrateChest", "F33", -212, 260, 0, "Primary"),
            ("FloorBarrel", "D31", 322, -158, 0, "Functional"),
            ("CrateScuffs", "W14", 268, 120, 90, "Incidental"),
            ("PineShavings", "W17", 222, -76, 90, "Incidental"),
        ),
        "surface": (
            ("Counter", "Kettle", "D13", 41, 0, "Functional"),
            ("Counter", "GuildOrder", "B16", -42, 10, "Incidental"),
            ("Counter", "RopeSpool", "P19", -8, -11, "Incidental", 13),
            ("Counter", "ToolRoll", "P14", -41, -11, "Incidental"),
            ("Counter", "WaxCrockFront", "M05", 13, 10, "Incidental", -10),
            # Single CrateBox D36 on WorkBench; zero duplicated rigid boxes on flanking chests.
            ("WorkBench", "ToolRack", "D34", -34, 22, "Functional"),
            ("WorkBench", "CrateBox", "D36", 44, 18, "Functional"),
            ("WorkBench", "RopeBasket", "D32", -42, -16, "Functional"),
            ("WorkBench", "ChiselRoll", "P18", 6, -24, "Incidental"),
            ("WorkBench", "HempDish", "P12", 46, -20, "Incidental"),
            ("WorkBench", "BenchCuts", "W03", 28, -2, "Incidental"),
            ("EastWorkshopChest", "ResinJar", "D37", -62, 0, "Functional", 8),
            ("EastWorkshopChest", "HempBind", "T16", 62, 0, "Incidental", -7),
            ("WaxHearth", "WaxPail", "D07", -44, 14, "Functional"),
            ("WaxHearth", "TimberCask", "D31", 40, 14, "Functional"),
            ("WaxHearth", "WaxCrock", "M02", -36, -18, "Incidental", 9),
            ("WaxHearth", "HeatWear", "W13", 30, -18, "Incidental"),
            ("RearCrateChest", "ToolChest", "D30", -62, 0, "Functional"),
            ("RearCrateChest", "StrappedBox", "D24", 62, 0, "Functional"),
        ),
    },
    "BLD_D3_054_Sp_02": {
        "ground": (
            ("F0", "F01", 256, -88, -90, "Primary"),
            ("F1", "F02", 152, -88, 90, "Primary"),
            ("F2", "F03", 336, 260, 0, "Primary"),
            ("F4", "F05", -174, 282, 0, "Primary"),
            ("Stock", "D02", 174, 272, 0, "Functional"),
            ("Contact", "W01", 235, 28, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "LoftLamp", "D01", -44, 14, "Functional"),
            ("F0", "Book", "B01", 34, -10, "Incidental"),
            ("F0", "Cup", "C01", 36, 16, "Incidental"),
            ("F4", "CombRoll", "P02", -28, 0, "Incidental"),
            ("F4", "FoldedCloth", "T04", 26, 0, "Incidental"),
        ),
    },
    # --- BLD_D3_055: 3F North-Terminus Guild Dispatch Counting-House ---
    "BLD_D3_055_Sp_01": {
        "ground": (
            ("Counter", "F29", 182, -268, 0, "Primary"),
            ("DispatchConsole", "F41", 316, -165, -90, "Primary"),
            ("CountingDesk", "F37", 152, -74, -90, "Primary"),
            ("ClerkSeat", "F38", 248, -74, -90, "Primary"),
            ("Shelves", "F40", 176, 316, 0, "Primary"),
            ("LedgerWall", "F22", 316, 118, -90, "Primary"),
            ("WorkBench", "F25", -212, 268, 0, "Primary"),
            ("FloorWear", "W08", 205, 86, 0, "Incidental"),
        ),
        "surface": (
            ("Counter", "Kettle", "D13", 41, 0, "Functional"),
            ("Counter", "BalanceScale", "D28", -22, 9, "Functional"),
            ("Counter", "CourierSatchel", "P01", -36, -10, "Incidental", -8),
            ("Counter", "TwineSpool", "P07", -12, -10, "Incidental", 12),
            ("Counter", "ParcelTag", "B16", 11, -10, "Incidental"),
            # Distinct DispatchConsole tools (replaces duplicate DeskLampB D01).
            ("DispatchConsole", "ConsoleInkstone", "D23", -26, 0, "Functional"),
            ("DispatchConsole", "RouteLedger", "B19", 26, 0, "Incidental"),
            ("CountingDesk", "Abacus", "D29", -44, 18, "Functional"),
            ("CountingDesk", "DeskLampA", "D01", 46, 18, "Functional"),
            ("CountingDesk", "ExpressManifest", "B11", -40, -20, "Incidental"),
            ("CountingDesk", "SealRub", "W30", 0, -20, "Incidental"),
            ("CountingDesk", "ExpressPacket", "B04", 2, 18, "Incidental", -10),
            ("CountingDesk", "StampBox", "D30", 42, -18, "Functional"),
            ("WorkBench", "ParcelStack", "D20", -36, 14, "Functional"),
            ("WorkBench", "SealedSatchel", "P05", 44, 14, "Incidental", 9),
            ("WorkBench", "MailRegister", "B03", -28, -18, "Incidental"),
            ("WorkBench", "WrapCloth", "T08", 34, -18, "Incidental", -7),
        ),
    },
    "BLD_D3_055_Sp_02": {
        "ground": (
            ("F0", "F19", 224, -80, -90, "Primary"),
            ("F1", "F20", 136, -80, 90, "Primary"),
            ("F3", "F22", 268, 316, 0, "Primary"),
            ("F5", "F24", 316, -80, -90, "Primary"),
            ("Stock", "D24", 164, 312, 0, "Functional"),
            ("Contact", "W02", 220, 42, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "Inkstone", "D23", -40, 14, "Functional"),
            ("F0", "Abacus", "D29", 36, 14, "Functional"),
            ("F0", "SeaChart", "B19", -30, -18, "Incidental"),
            ("F0", "TeaCup", "C09", 40, -18, "Incidental"),
        ),
    },
    "BLD_D3_055_Sp_03": {
        "ground": (
            ("F0", "F37", 232, -80, -90, "Primary"),
            ("F1", "F38", 142, -80, 90, "Primary"),
            ("F2", "F39", 224, 248, 0, "Primary"),
            ("F3", "F40", -216, 314, 0, "Primary"),
            ("Stock", "D42", 312, 24, 0, "Functional"),
            ("Contact", "W06", 218, 118, 0, "Incidental"),
        ),
        "surface": (
            ("F0", "ScrollStand", "D22", -34, 14, "Functional"),
            ("F0", "BoundBooks", "B17", 36, -12, "Incidental"),
            ("F0", "ScrollTube", "B02", 36, 14, "Incidental"),
            ("F2", "ArchiveBox", "D42", -70, 0, "Functional"),
            ("F2", "TaxLedger", "B13", 70, 0, "Incidental"),
        ),
    },
}


# Suspension sockets above the working edge, out of the doorway and away
# from shelf lamps. The two single-storey kiosks need the lower narrow joists.
# ART-028 paper uses MPC_MurimWorldState.UrbanLightWeight via LanternEmissiveClamp.
_TASK_LAMPS = {
    "BLD_D3_008": (202, -237, 344),
    "BLD_D3_039": (165, -172, 344),
    "BLD_D3_040": (149, -94, 344),
    "BLD_D3_041": (249, -134, 337),
    "BLD_D3_051": (182, -183, 344),
    "BLD_D3_052": (125, -111, 337),
    "BLD_D3_054": (203, -113, 344),
    "BLD_D3_055": (213, -249, 344),
}


def _build_bespoke_room(space, lot, catalog):
    """Instantiate an explicit, non-modulo craft plan for a Z1_GuildWest room."""
    import build_shuangjin_interiors as rooms

    plan = _ROOM_PLANS[space["id"]]
    items = []
    by_id = {}
    for item_id, code, x, y, yaw, layer in plan["ground"]:
        variant = rooms.model(code)
        obj = rooms.item(item_id, variant, (x, y, 0), yaw, layer)
        if code.startswith(("F", "R")):
            obj["topCm"] = catalog[variant]["spanCm"][2]
        items.append(obj)
        by_id[item_id] = obj

    for entry in plan["surface"]:
        parent_id, item_id, code, dx, dy, layer = entry[:6]
        rel_yaw = entry[6] if len(entry) > 6 else 0
        parent = by_id[parent_id]
        obj = rooms.on_top(parent, item_id, rooms.model(code), (dx, dy), layer)
        if rel_yaw:
            yaw = obj["yawDeg"] + rel_yaw
            while yaw >= 360:
                yaw -= 360
            while yaw < 0:
                yaw += 360
            obj["yawDeg"] = yaw
        items.append(obj)

    if space["floor"] == 0 and lot["id"] in _TASK_LAMPS:
        mount = _TASK_LAMPS[lot["id"]]
        items.append(rooms.item("TradeLamp", "SM_Light_StreetLantern_05", mount, 0, "Fixture"))
    return items


def build_room_specs(layout, bounds_probe=None):
    lots = set(OWNED_LOT_IDS)
    return {s["id"]: _build_bespoke_room for s in layout["Spaces"] if s["buildingId"] in lots}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z1_GuildWest stall and outdoor scene recipes (4 stalls, 5 scenes; zero bare surfaces)."""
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
                "back_stock": "G15",
            },
            "STL_D3_018": {
                "pitch": (-1053, -23206, 268),
                "recipe": "CourierSatchelScrollStall S35 G33 G15",
                "back_stock": "A2",
                "place_settings": {"A2": (("O6", -20, -10, -6), ("I8", 10, 10, 5), ("C1", 32, -9, 0))},
            },
            "STL_D3_027": {
                "recipe": "SteepBondedTeaSamples S29 G35 G17",
                "back_stock": "G09",
            },
            "STL_D3_028": {
                "recipe": "PackCrateSealWax S34 G17",
                "place_settings": {
                    "S34": (
                        ("G13", -54, 14, -6),
                        ("O8", -44, -20, 11),
                        ("I11", -12, -18, 8),
                        ("O11", 18, -10, -9),
                        ("T8", 62, 12, 5),
                        ("C9", 66, -22, 0),
                    )
                },
            },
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
                        ("O4", -32, -14, 9),
                        ("G13", 22, 9, -6),
                        ("H11", -28, 13, -7),
                        ("I15", 26, -15, 12),
                    )
                },
            },
            "SCN_D3_29": {
                "recipe": "D3StageCoveredTeaFreight F14 A22 F09",
                "place_settings": {
                    "A22": (
                        ("O15", -24, -10, -7),
                        ("I09", -26, 15, 9),
                        ("H07", 24, 10, 6),
                        ("C17", 28, -14, 0),
                    )
                },
            },
            "SCN_D3_30": {
                "recipe": "D3TallySouthGatePasses F06 A21 F15",
                "place_settings": {
                    "A21": (
                        ("O19", -48, 2, -6),
                        ("O16", -8, -8, 11),
                        ("I05", 13, 11, 7),
                        ("G07", 51, 1, -5),
                    )
                },
            },
            "SCN_D3_31": {
                "recipe": "D3SortNorthDispatchMail G14 A2 D3",
                "place_settings": {
                    "A2": (
                        ("O15", -26, 10, -6),
                        ("I11", -28, -14, 14),
                        ("O4", 6, -15, -9),
                        ("T8", 25, 11, 5),
                        ("C9", 36, -14, 11),
                    )
                },
            },
        },
        "ground_bearings": {
            "STL_D3_017_Stock": 534,
            "STL_D3_018_Stock": 558,
            "STL_D3_027_Stock": 562,
            "SCN_D3_15": 526,
        },
    }


# Local offsets from each actual support, including the H16 / paved
# shoulder height. Keep deposits off the cart track, sill and porter lanes.
# Contact atlas: worn stone (09/22) and damp joints (10/24). The light
# limewash streaks on 12/20 turn chalk-white against this paving.
_CURB_WEAR = (
    ("BLD_D3_008", "WestJambJoint", "10", (-330, -474, -2.09), 13),
    ("BLD_D3_028", "EastGableSplash", "24", (-312, 320, -2.06), 83),
    ("BLD_D3_028", "VaultGrit", "09", (-314, -302, -2.19), 94),
    ("BLD_D3_029", "AxleChip", "22", (-496, 251, -2.19), 78),
    ("BLD_D3_039", "RiceShopRunoff", "24", (-396, -472, 12.18), -14),
    ("BLD_D3_040", "NorthReturnJoint", "10", (258, -500, -2.06), 12),
    ("BLD_D3_040", "BrokerDust", "09", (-221, -495, -2.70), 7),
    ("BLD_D3_041", "KioskGutter", "24", (-240, -406, 5.59), -9),
    ("BLD_D3_051", "TeaChestScuff", "22", (-402, -428, -1.72), 6),
    ("BLD_D3_052", "SouthSplash", "10", (-273, -355, -1.72), -6),
    ("BLD_D3_052", "TallyDrain", "24", (-242, -370, -1.72), 8),
    ("BLD_D3_053", "ArchiveMortar", "10", (-393, -423, -1.84), -8),
    ("BLD_D3_054", "TimberDrag", "09", (-340, -434, -1.59), 16),
    ("BLD_D3_055", "ApronJoint", "10", (-329, -462, -1.38), -12),
    ("CONN_D3_109", "OuterDrip", "24", (290, 306, -32.73), 9),
    ("CONN_D3_110", "GateRunoff", "24", (184, -115, -13.10), 4),
    ("CONN_D3_111", "YardSplash", "10", (-114, 161, -20.92), 0),
)


def build_site_items(plan):
    for frame, cause, variant, offset, yaw in _CURB_WEAR:
        if frame in plan.rows:
            design = plan.rows[frame]["variant"].removeprefix("SM_")
            shoulder = plan.site_items(3, "WestCurb", frame, design, "Street_D3")
            shoulder(cause, "Trace_Wear_" + variant, offset, yaw)

    # 1. Sheltered dry receiving bay inside CONN_D3_109 (SM_Conn_MarketArcade_11):
    # twin tea-chest sled on dry flagstones (clear of |y| < 100 cm transfer aisle),
    # tally slate, shipping pass slips, tied oil-paper tea parcel tray, hemp twine spool,
    # folded tea packets & ink contact wear on west counter (Z=91), tea chest, oilcloth
    # & spare wicker twine dish on east bench (Z=48), stone return goods (Z=26), and soffit lanterns.
    if "CONN_D3_109" in plan.rows:
        dry_bay = plan.site_items(3, "ReceivingArcade", "CONN_D3_109", "Conn_MarketArcade_11", dry=True)
        dry_bay("EastLantern", "Light_StreetLantern_01", (-179, -199, 350))
        dry_bay("WestLantern", "Light_StreetLantern_05", (-189, 199, 350))
        dry_bay("TallySlate", "Trace_Document_11", (-222, 184, 91), -7)
        dry_bay("PassSlips", "Trace_Document_04", (-178, 214, 91), 11)
        dry_bay("SealCase", "Trace_Personal_05", (-178, 180, 91), 6)
        dry_bay("TeaPackets", "Trace_Medicine_07", (-144, 178, 91), -9)
        dry_bay("TwineSpool", "Trace_Personal_11", (-144, 214, 91), 14)
        dry_bay("CounterWear", "Trace_Wear_03", (-249, 227, 91), 0)
        dry_bay("TeaChestScrape", "Trace_Wear_19", (-113, -230, 48), 0)
        dry_bay("TeaSamples", "Trade_Goods_07", (-102, 198, 91), -5)
        dry_bay("Cup", "Trace_Ceramic_09", (-68, 210, 91), 14)
        dry_bay("TeaChest", "Trade_Freight_01", (-210, -200, 48), 2)
        dry_bay("OilCloth", "Trace_Textile_08", (-118, -198, 48), -9)
        dry_bay("SpareTwine", "Trace_Personal_08", (-74, -194, 48), 11)
        dry_bay("WestJar", "Trade_Goods_33", (274, 208, 26), 12)
        dry_bay("EastBasket", "Trade_Goods_35", (268, -198, 26), -8)
        dry_floor = plan.site_items(
            3, "ReceivingArcade", "CONN_D3_109", "Conn_MarketArcade_11", "Street_D3", dry=True
        )
        dry_floor("TeaSled", "Trade_Freight_24", (85, 192, -0.5), 0)

    # 2. Curb stock, weathered former-rice-shop banner & crooked indigo courier slip on BLD_D3_039 (C04).
    if "BLD_D3_039" in plan.rows:
        bay = plan.site_items(3, "BrokerApron", "BLD_D3_039", "Kit_D3_06", "Street_D3")
        bay("Bamboo", "Trade_Garden_01", (-270, -445, -2))
        bay("Sample", "Trade_Goods_17", (-210, -445, -2))
        bay("Hamper", "Trade_Goods_15", (310, -550, 14))
        eave = plan.site_items(3, "CourierPost", "BLD_D3_039", "Kit_D3_06")
        eave("RiceBanner", "Trade_Sign_11", (270, -380, 321), 0)
        eave("CourierSlip", "Trade_Sign_03", (284, -402, 321), 14)
    if "BLD_D3_039_Front" in plan.rows:
        front39 = plan.site_items(3, "CourierPost", "BLD_D3_039_Front", "Storefront_ArcadeBay_01", dry=True)
        front39("EaveLamp", "Light_StreetLantern_05", (-75, 8, 311), 0)

    # 3. Preserved Wave 2 BLD_D3_040 north pent-roof return, lantern & guild plaque (T-TOOL-36).
    if "BLD_D3_040" in plan.rows:
        north = plan.site_items(3, "BrokerNorth", "BLD_D3_040", "Kit_D3_04", "Street_D3")
        pent = north("PentReturn", "Storefront_ArcadeBay_01", (326.5, -205, -1.6), 90)
        north("SideLantern", "Light_StreetLantern_01", (-85, 8, 311), 0, pent)
        north("GuildPlaque", "Trade_Sign_12", (42, 8, 311), 0, pent)

    # 4. North dispatch kiosk curb stock (BLD_D3_041).
    if "BLD_D3_041" in plan.rows:
        relay = plan.site_items(3, "CourierApron", "BLD_D3_041", "Kit_D3_02", "Street_D3")
        relay("Urn", "Trade_Garden_01", (260, -430, -9))
        relay("Pack", "Trade_Goods_15", (-240, -430, 6))
        relay("Parcel", "Trade_Goods_17", (-180, -430, 4))

    # 5. Tea-weighing plaque on BLD_D3_051 and north-terminus guild plaque/lamp on BLD_D3_055.
    if "BLD_D3_051_Front" in plan.rows:
        front51 = plan.site_items(3, "TeaHouse", "BLD_D3_051_Front", "Storefront_ArcadeBay_01", dry=True)
        front51("TeaPlaque", "Trade_Sign_15", (28, 8, 311), 0)
        front51("EaveLamp", "Light_StreetLantern_01", (-96, 8, 311), 0)
    if "BLD_D3_055_Front" in plan.rows:
        front55 = plan.site_items(3, "NorthTerminus", "BLD_D3_055_Front", "Storefront_ArcadeBay_01", dry=True)
        front55("GuildPlaque", "Trade_Sign_17", (50, 8, 311), 0)
        front55("Lamp", "Light_StreetLantern_05", (-85, 8, 311), 0)

    # 6. Active flank freight anchors on NW/NE corners (BLD_D3_028 east flank & BLD_D3_029 west flank),
    # strictly clear of 440 cm Guild West cart lane and 520 cm north promenade apron.
    if "BLD_D3_028" in plan.rows:
        nw = plan.site_items(3, "WestVaultCorner", "BLD_D3_028", "Kit_D3_03", "Street_D3")
        nw("Hamper", "Trade_Goods_15", (-315, -220, -2.58), 16)
        nw("Basket", "Trade_Goods_35", (-315, 40, -2.34), 14)
    if "BLD_D3_029" in plan.rows:
        ne = plan.site_items(3, "EastVaultCorner", "BLD_D3_029", "Kit_D3_05", "Street_D3")
        ne("Cask", "Trade_Freight_03", (-515, -240, -2.74), 12)
        ne("Jar", "Trade_Goods_33", (-495, 120, -2.19), -11)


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
        "C01_GuildWest_Northbound": view("approach", (-1350, -18200, 705), (-1350, -23200, 680)),
        "C02_GuildWest_Southbound": view("reverse", (-1350, -23800, 710), (-1350, -18800, 675)),
        "C03_BLD040_MundaneDoorway": view("threshold", (-1180, -21415, 725), (-400, -21415, 615)),
        "C04_BLD039_CourierCounter": view("threshold", (-1520, -21400, 690), (-2250, -21400, 600)),
        "C05_CustomsTransferTransition": view("approach", (-1580, -18800, 700), (-2080, -19850, 620)),
        "ENV_GuildWest_ReceivingArcade": view("detail_2_3m", (-1820, -19850, 685), (-2220, -19850, 615), 22),
        "WestCross": view("approach", (-1350, -22000, 717), (-1350, -21300, 710)),
        "Return": view("reverse", (-1350, -20700, 711), (-1380, -21500, 750)),
        "Folio": view("detail_2_3m", (-1570, -17740, 690), (-1820, -17695, 586), 31),
        "Scribe": view("detail_2_3m", (-1375, -20110, 710), (-1650, -20010, 640), 31),
        "Broker": view("threshold", (-1870, -21460, 685), (-2100, -21220, 623), 19),
        "Study_050cm": view("detail_0_5m", (-2005.4, -21266.7, 647.0), (-2048.3, -21240.9, 624.0), 34),
        "Study_100cm": view("detail_1m", (-1962.6, -21292.4, 663.0), (-2048.3, -21240.9, 624.0), 32),
        "Study_200cm": view("detail_2_3m", (-1897.8, -21372.4, 688.0), (-2048.3, -21240.9, 624.0), 28),
        "Study_300cm": view("detail_2_3m", (-1822.6, -21438.1, 703.0), (-2048.3, -21240.9, 624.0), 26),
        "BLD039_Banner_Close": view("detail_2_3m", (-1633.2, -21228.6, 718.0), (-1861.2, -21153.4, 771.0), 32),
        "BLD040_Study_050cm": view("detail_0_5m", (-529.8, -21492.5, 688.0), (-501.4, -21533.6, 668.0), 34),
        "BLD040_Desk_075cm": view("detail_1m", (-371.6, -21483.9, 684.0), (-328.9, -21545.6, 652.0), 32),
        "CONN109_Micro_100cm": view("detail_1m", (-2155.0, -19925.0, 671.0), (-2276.0, -20000.0, 624.0), 30),
        "GuildWest_Dusk": view("dusk_1830", (-1350, -19600, 710), (-1350, -22800, 675)),
        "ENV_GuildWest_NightLanterns": view("night_2300", (-1350, -20600, 710), (-1350, -24200, 680)),
    }
