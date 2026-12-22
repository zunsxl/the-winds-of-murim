"""Z2_CustomsAvenue — Customs Avenue Spine & Protected Weighing Yard Rim (DEC-153).

Owns 19 modular lots (BLD_D3_001..007, 009..017, 037, 044, 050),
2 stalls (STL_D3_019, 029), 4 scenes (SCN_D3_08, 17, 28, 32), and SM_Conn_OverheadSpan_03.
Strictly preserves protected HUB_D3_01 odd stalls, CONN_D3_003/041/057, CustomsScale_*,
and LM_CustomsHouse zero-drift.
"""

from __future__ import annotations

import math

from regions.shuangjin.d3._shared import bay_room as _shared_bay_room, desk_room as _shared_desk_room

SUBZONE_ID = "customs_ave"
OWNED_CONNECTIVES = ("SM_Conn_OverheadSpan_03",)
OWNED_LANDMARKS = ()

Z2_LOT_IDS = (
    "BLD_D3_001", "BLD_D3_002", "BLD_D3_003", "BLD_D3_004", "BLD_D3_005",
    "BLD_D3_006", "BLD_D3_007", "BLD_D3_009", "BLD_D3_010", "BLD_D3_011",
    "BLD_D3_012", "BLD_D3_013", "BLD_D3_014", "BLD_D3_015", "BLD_D3_016",
    "BLD_D3_017", "BLD_D3_037", "BLD_D3_044", "BLD_D3_050",
)
Z2_OPEN_STOREFRONT_IDS = ("BLD_D3_002", "BLD_D3_003", "BLD_D3_007", "BLD_D3_037", "BLD_D3_044")
Z2_STALL_IDS = ("STL_D3_019", "STL_D3_029")
Z2_SCENE_IDS = ("SCN_D3_08", "SCN_D3_17", "SCN_D3_28", "SCN_D3_32")


def _customs_span(m):
    """Split sun sails with a slot of daylight between cuts and two hanging tallies."""
    from build_shuangjin_connectives import CLOTH, SIDES, WOOD, cloth, series

    flax = (CLOTH, (.12, .12, .87, .42))
    for side in SIDES:
        y = side * 396
        rise = 10 if side > 0 else 0
        m.box(WOOD, (0, y, 236 + rise / 2), (18, 19, 472 - rise), 1.3, solid=True)
        for z, w, d, h in (
            (6, 32, 28, 12), (30, 27, 26, 36), (52, 30, 28, 8),
            (60, 24, 23, 8), (420, 27, 26, 12), (463, 31, 25, 12),
        ):
            m.box(WOOD, (0, y, z + rise if z < 65 else z), (w, d, h), 1)
        m.block((0, y, 32 + rise), (30, 28, 64))
        m.box(WOOD, (0, y, 477.5), (285, 24, 17), 1.3, solid=True)
        for s in SIDES:
            m.beam(WOOD, (s * 6, y, 411), (s * 86, y, 472), 11, solid=True)
            m.box(WOOD, (s * 51, y, 457), (95, 14, 8), .9)
            for x in (35, 74, 109):
                m.box(WOOD, (s * x, y, 465), (15, 19, 8), .8)
            for x, z in ((81, 477), (132, 477)):
                m.tube(WOOD, [(s * x, y + off, z) for off in (-13.5, 13.5)], 2.5, 10)
            m.box(WOOD, (s * 92, side * 359, 449), (10, 88, 9), .7, solid=True)
            m.beam(WOOD, (s * 92, side * 384, 471), (s * 92, side * 345, 452), 6)
            for i in range(4):
                x = s * (123 + 3 * i)
                m.tube(
                    flax,
                    [(x, y + dy, z) for dy, z in ((-12, 470), (-12, 484), (12, 484), (12, 470), (-12, 470))],
                    1.4,
                )
        for z in (80, 84, 88, 389, 393, 397):
            m.box(flax, (0, y, z), (21, 22, 3.5), .85)
        for x in (-51, 51):
            def drop(s, t, x=x, side=side):
                return x + 34 * (s - .5), side * (380 - 3 * t * math.cos(10 * s)), 467 - t * (67 + 10 * abs(2 * s - 1))

            m.tube(WOOD, [drop(s, 0) for s in (-.1, 1.1)], 1.8)
            for u in (-14, 14):
                m.tube(flax, [(x + u, side * 396, 471), (x + u, side * 380, 467)], 1.25)
            cloth(m, drop, .31 if x < 0 else .64, False, along_x=True)

    def stay(y):
        return 476 - 32 * (1 - (y / 396) ** 2)

    for side in SIDES:
        m.tube(flax, [(side * 126, y, stay(y)) for y in series(-396, 396, 48)], 1.75)
    for phase, left, right, sag in (
        (.13, (-365, -152), (-361, -110), 45),
        (.46, (-128, 83), (-92, 143), 49),
        (.82, (108, 353), (166, 366), 35),
    ):
        def sail(s, t, phase=phase, left=left, right=right, sag=sag):
            a, b = (u + (v - u) * t for u, v in zip(left, right))
            tension = math.sin(math.pi * t)
            y = a + (b - a) * s + 9 * (1 - 2 * s) * tension
            fold = 3 * math.cos(19 * s + phase) + 2 * math.sin(34 * s + t * 2)
            return 240 * t - 120, y, stay(y) - 2 - tension * (sag + fold - 12 * (2 * s - 1) ** 2)

        cloth(m, sail, phase, False, horizontal=True)
        for edge in (0, 1):
            m.tube(WOOD, [sail(s, edge) for s in series(0, 1, 20)], 1.55)
            for s in (.02, .33, .7, .98):
                x, y, z = sail(s, edge)
                u = 252 * edge - 126
                m.tube(flax, [(x, y - 2, z), (u, y - 2, z + 4), (u, y + 2, z + 4), (x, y + 2, z)], 1)
    m.block((0, 0, 435), (244, 734, 102))
    m.eye = ((-510, 110, 175), (0, 0, 319))
    m.inside = ((200, 5, 162), (0, 0, 440))


def build_meshes(ctx):
    if ctx["stem"] != OWNED_CONNECTIVES[0]:
        return False
    from regions.shuangjin.d3._shared import align_timber_wrap_uvs

    m = ctx["mesh"]
    _customs_span(m)
    align_timber_wrap_uvs(m)
    return True


# ---------------------------------------------------------------------------
# Z2_CustomsAvenue Bespoke Trade Interiors (19 lots, 37 rooms)
# ---------------------------------------------------------------------------
# Ground floors (floor == 0) are authored explicitly per building history with
# full 5B street-readable depth, >= 200 cm clear aisles, zero domestic bedroom
# or kitchen clutter, and a clear floor_fixture bay for UE5 interior lights.
# Upper floors (floor >= 1) use the established per-lot service/bay tables.

_DESKS = {
    1: ("weigh",),
    2: ("scrolls", "chart", "supper"),
    3: ("tally", "guest"),
    4: ("customs", "tea"),
    5: ("stock",),
    6: ("chart", "scrolls"),
    7: ("clerk", "guest"),
    9: ("tally", "customs"),
    37: ("weigh", "tea"),
}

_BAYS = {
    10: ((7, 2), (14, 9), (4, 18)),
    11: ((12, 11), (23, 26)),
    12: ((18, 3), (7, 16)),
    13: ((9, 14), (11, 6), (22, 10)),
    14: ((21, 18), (8, 30)),
    15: ((3, 1), (6, 29)),
    16: ((15, 4), (24, 27)),
    17: ((19, 13),),
    44: ((6, 11), (12, 20)),
    50: ((1, 25),),
}

# Ground-floor furniture blueprints per lot number.
# Format:
#   ground: tuple of (item_id, code, x, y, yaw, layer)
#   on_top: tuple of (parent_id, item_id, code, u, v, layer)
#   lamp:   bool — append TradeLamp on storefront soffit
_GROUND_PLANS = {
    # --- 5 Open Storefronts (full 5B street-readable depth) ---
    # BLD_D3_002: 3F TallBalcony3F CourierPost (clear [-350,-350..350,350], stair x∈[-390,-143], y∈[-236,208])
    2: {
        "lamp": True,
        "ground": (
            ("Counter", "F29", 185, -274, 0, "Primary"),
            ("Shelves", "F34", 316, -218, -90, "Primary"),
            ("Return", "F29", -258, -274, 180, "Primary"),
            ("SortDesk", "F25", 300, -48, -90, "Primary"),
            ("ClerkSeat", "F26", 204, -48, 90, "Primary"),
            ("CargoRack", "F28", 316, 138, -90, "Primary"),
            ("ParcelChest", "F27", 216, 294, 0, "Primary"),
            ("DispatchCask", "D31", 158, 138, 0, "Functional"),
            ("ParcelBasket", "D25", 142, 198, 0, "Functional"),
            ("WorkBench", "F01", -258, 278, 0, "Primary"),
            ("WestCask", "D37", -142, 296, 0, "Functional"),
        ),
        "on_top": (
            ("Counter", "Kettle", "D13", 40, 0, "Functional"),
            ("Counter", "ParcelWrap", "T4", -36, 0, "Incidental"),
            ("Counter", "TwineSpool", "P3", 2, -10, "Incidental"),
            ("Counter", "RouteSlip", "B4", 6, 8, "Incidental"),
            ("Return", "ScrollRack", "D22", -18, 4, "Functional"),
            ("Return", "RouteChart", "B2", 34, -8, "Incidental"),
            ("Return", "RouteTokens", "B1", 34, 9, "Incidental"),
            ("SortDesk", "Scale", "D28", -36, 18, "Functional"),
            ("SortDesk", "ParcelStack", "T8", 36, 10, "Incidental"),
            ("SortDesk", "TwineRoll", "P7", 36, -22, "Incidental"),
            ("SortDesk", "DispatchLog", "B7", -36, -18, "Incidental"),
            ("ParcelChest", "ReadyChest", "D30", -48, 4, "Functional"),
            ("ParcelChest", "SatchelFold", "T12", 48, -4, "Incidental"),
            ("WorkBench", "Abacus", "D29", -38, 18, "Functional"),
            ("WorkBench", "Manifest", "B11", 30, 14, "Incidental"),
            ("WorkBench", "ShearsTray", "P15", 34, -18, "Incidental"),
            ("WorkBench", "TiedBundle", "T16", -38, -20, "Incidental"),
        ),
    },
    # BLD_D3_003: PartyShophouse BrokerOffice (clear [-250,-380..250,380], stair x∈[-290,-43], y∈[-286,114])
    3: {
        "lamp": True,
        "ground": (
            ("Counter", "F29", 144, -262, -90, "Primary"),
            ("Shelves", "F28", 196, -252, -90, "Primary"),
            ("BrokerTable", "F25", 202, -52, -90, "Primary"),
            ("BrokerSeat", "F26", 134, -162, 0, "Primary"),
            ("ArchiveShelf", "F22", 214, 128, -90, "Primary"),
            ("RearConsole", "F17", 218, 286, -90, "Primary"),
            ("FloorChest", "D30", 142, 282, 0, "Functional"),
            ("StockJar", "D37", 142, 338, 0, "Functional"),
            ("WorkBench", "F19", -202, 232, 90, "Primary"),
            ("WestBarrel", "D31", -158, 344, 0, "Functional"),
        ),
        "on_top": (
            ("Counter", "Kettle", "D13", -40, 0, "Functional"),
            ("Counter", "Abacus", "D29", 6, 0, "Functional"),
            ("Counter", "SampleBowlA", "C9", 44, -9, "Incidental"),
            ("Counter", "SampleBowlB", "C17", 44, 9, "Incidental"),
            ("BrokerTable", "Inkstone", "D23", -38, 16, "Functional"),
            ("BrokerTable", "FreightBill", "B15", 30, 14, "Incidental"),
            ("BrokerTable", "ScrollCase", "B2", -34, -20, "Incidental"),
            ("BrokerTable", "TeaSample", "C2", 36, -18, "Incidental"),
            ("RearConsole", "ScrollStand", "D22", -18, 2, "Functional"),
            ("RearConsole", "TallyLedger", "B6", 34, -8, "Incidental"),
            ("RearConsole", "SealPacket", "B4", 34, 9, "Incidental"),
            ("WorkBench", "BrassScale", "D28", -36, 16, "Functional"),
            ("WorkBench", "SealBox", "D1", 36, 16, "Functional"),
            ("WorkBench", "ManifestA", "B7", -30, -18, "Incidental"),
            ("WorkBench", "ManifestB", "B14", 30, -18, "Incidental"),
        ),
    },
    # BLD_D3_007: Hero Corner Tariff Appraisal Brokerage (Z2 4-distance study, clear [-240,-370..240,370])
    7: {
        "lamp": True,
        "ground": (
            ("Counter", "F29", 144, -254, -90, "Primary"),
            ("Shelves", "F16", 195, -244, -90, "Primary"),
            ("AppraisalRail", "F23", 210, -104, -90, "Primary"),
            ("AppraisalSeat", "F14", 136, -124, -90, "Primary"),
            ("TeaCargoRack", "F28", 206, 98, -90, "Primary"),
            ("TariffDesk", "F19", 192, 266, -90, "Primary"),
            ("StockChest", "D30", 132, 108, 0, "Functional"),
            ("FloorCask", "D31", 134, 24, 0, "Functional"),
            ("WorkBench", "F25", -192, 224, 90, "Primary"),
            ("WestSampleJar", "D37", -158, 336, 0, "Functional"),
        ),
        "on_top": (
            # Street-readable corner counter: stoneware tea-sample bowls, open tariff ledger, brass stamp, kettle
            ("Counter", "Kettle", "D13", -40, 0, "Functional"),
            ("Counter", "TariffLedger", "B7", -2, 0, "Incidental"),
            ("Counter", "SampleBowlA", "C1", 24, -10, "Incidental"),
            ("Counter", "SampleBowlB", "C9", 24, 10, "Incidental"),
            ("Counter", "CashStamp", "B4", 44, 0, "Incidental"),
            # Mid-wall appraisal console: brass balance scale, stoneware tasting dish, rate slips
            ("AppraisalRail", "BrassScale", "D28", -22, 8, "Functional"),
            ("AppraisalRail", "RateSlip", "B3", 34, -4, "Incidental"),
            ("AppraisalRail", "SampleDish", "C1", -2, -11, "Incidental"),
            # Rear-east tariff desk: inkstone, abacus, spread rate chart, celadon cup
            ("TariffDesk", "Abacus", "D29", -38, 14, "Functional"),
            ("TariffDesk", "Inkstone", "D23", 36, 14, "Functional"),
            ("TariffDesk", "RateRegister", "B11", -30, -18, "Incidental"),
            ("TariffDesk", "SampleCup", "C25", 38, -18, "Incidental"),
            # Rear-west workbench behind stair: scroll rack, tariff bundles, ink brush
            ("WorkBench", "ScrollRack", "D22", -36, 18, "Functional"),
            ("WorkBench", "BrushHolder", "D21", 38, 16, "Functional"),
            ("WorkBench", "TariffBundle", "B1", -30, -18, "Incidental"),
            ("WorkBench", "ClearanceRoll", "B6", 32, -18, "Incidental"),
        ),
    },
    # BLD_D3_037: WideMerchant West-Bank CourierPost (clear [-420,-310..420,310], stair x∈[-460,-213], y∈[-232,168])
    37: {
        "lamp": True,
        "ground": (
            ("Counter", "F29", 184, -236, 0, "Primary"),
            ("Shelves", "F28", 322, -230, 180, "Primary"),
            ("Return", "F29", 128, -124, -90, "Primary"),
            ("PackingTable", "F25", 366, -94, -90, "Primary"),
            ("PackingSeat", "F26", 270, -94, 90, "Primary"),
            ("ParcelRack", "F34", 386, 114, -90, "Primary"),
            ("DispatchPlatform", "F27", 216, 254, 0, "Primary"),
            ("StockBarrel", "D31", 374, 256, 0, "Functional"),
            ("CourierBasket", "D25", 156, 118, 0, "Functional"),
            ("WorkBench", "F19", -276, 244, 0, "Primary"),
            ("WestCask", "D37", -144, 252, 0, "Functional"),
        ),
        "on_top": (
            ("Counter", "Kettle", "D13", 40, 0, "Functional"),
            ("Counter", "OilParcel", "T4", -34, 0, "Incidental"),
            ("Counter", "TwineSpool", "P11", 2, -10, "Incidental"),
            ("Counter", "RouteTag", "B8", 4, 9, "Incidental"),
            ("Return", "Abacus", "D29", -28, 0, "Functional"),
            ("Return", "ParcelLog", "B15", 18, 0, "Incidental"),
            ("Return", "SealCase", "B4", 48, 0, "Incidental"),
            ("PackingTable", "BrassScale", "D28", -36, 16, "Functional"),
            ("PackingTable", "FoldedCloth", "T10", 36, 12, "Incidental"),
            ("PackingTable", "CordTray", "P15", 36, -20, "Incidental"),
            ("PackingTable", "Waybill", "B14", -34, -18, "Incidental"),
            ("DispatchPlatform", "SealedChest", "D30", -48, 4, "Functional"),
            ("DispatchPlatform", "ParcelStack", "T4", 48, -4, "Incidental"),
            ("WorkBench", "Inkstone", "D23", -38, 14, "Functional"),
            ("WorkBench", "ScrollRack", "D22", 34, 18, "Functional"),
            ("WorkBench", "RouteChart", "B19", -28, -18, "Incidental"),
            ("WorkBench", "TwinePin", "P19", 36, -18, "Incidental"),
        ),
    },
    # BLD_D3_044: PartyShophouse BrokerOffice behind STL_D3_029 (clear [-240,-370..240,370])
    44: {
        "lamp": True,
        "ground": (
            ("Counter", "F29", 144, -254, -90, "Primary"),
            ("Shelves", "F40", 195, -244, -90, "Primary"),
            ("CharterRail", "F17", 210, -102, -90, "Primary"),
            ("BrokerSeat", "F20", 136, -122, -90, "Primary"),
            ("TeaCargoRack", "F28", 206, 96, -90, "Primary"),
            ("BrokerDesk", "F31", 192, 266, -90, "Primary"),
            ("CrateStock", "D25", 134, 106, 0, "Functional"),
            ("FloorChest", "D30", 134, 24, 0, "Functional"),
            ("WorkBench", "F01", -192, 224, 90, "Primary"),
            ("WestCask", "D31", -158, 336, 0, "Functional"),
        ),
        "on_top": (
            ("Counter", "Kettle", "D13", -40, 0, "Functional"),
            ("Counter", "OpenManifest", "B19", 4, 0, "Incidental"),
            ("Counter", "SampleCup", "C1", 38, -10, "Incidental"),
            ("Counter", "SampleBowl", "C9", 38, 10, "Incidental"),
            ("CharterRail", "BrassScale", "D28", -22, 8, "Functional"),
            ("CharterRail", "SampleDish", "C2", 38, 6, "Incidental"),
            ("CharterRail", "TallySlip", "B4", -2, -10, "Incidental"),
            ("BrokerDesk", "Inkstone", "D23", -38, 16, "Functional"),
            ("BrokerDesk", "SealBox", "D1", 38, 16, "Functional"),
            ("BrokerDesk", "WaxPacketA", "B8", -32, -18, "Incidental"),
            ("BrokerDesk", "WaxPacketB", "B12", 30, -18, "Incidental"),
            ("WorkBench", "ScrollRack", "D22", -34, 16, "Functional"),
            ("WorkBench", "LedgerBook", "B5", 32, 12, "Incidental"),
            ("WorkBench", "TeaSampleCup", "C16", 34, -18, "Incidental"),
            ("WorkBench", "BenchWear", "W2", -34, -18, "Incidental"),
        ),
    },
    # --- 14 Working-Door Ground-Floor Trade Shops (both flanks dressed, zero fireboxes/beds) ---
    # BLD_D3_001: 1StoryWork AssayRoom (clear [-270,-230..270,230], no stair, front excl y<=-50)
    1: {
        "lamp": False,
        "ground": (
            ("F0", "F19", 218, 40, -90, "Primary"),
            ("F1", "F20", 138, 40, 90, "Primary"),
            ("F3", "F28", 196, 194, 0, "Primary"),
            ("StockChest", "D30", 136, 134, 0, "Functional"),
            ("WestConsole", "F29", -238, 42, 90, "Primary"),
            ("WestScreen", "F24", -176, 200, 0, "Primary"),
            ("WestCask", "D31", -226, 150, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "AssayScale", "D28", -34, 16, "Functional"),
            ("F0", "Touchstone", "D23", 36, 14, "Functional"),
            ("F0", "AssayLedger", "B3", -28, -18, "Incidental"),
            ("F0", "ReagentVial", "M3", 38, -18, "Incidental"),
            ("WestConsole", "Abacus", "D29", -24, 0, "Functional"),
            ("WestConsole", "IngotTray", "B7", 30, 0, "Incidental"),
        ),
    },
    # BLD_D3_004: CourtyardLU BondedVault (clear [-420,-400..420,400], stair x∈[-460,-213], y∈[-322,258], front y<=-220)
    4: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 342, 60, -90, "Primary"),
            ("F1", "F26", 246, 60, 90, "Primary"),
            ("F3", "F28", 382, -134, -90, "Primary"),
            ("VaultRack", "F34", 382, 232, -90, "Primary"),
            ("CargoDeck", "F27", 218, 344, 0, "Primary"),
            ("StockBarrel", "D31", 156, 166, 0, "Functional"),
            ("SealChest", "D30", 156, 236, 0, "Functional"),
            ("WestBench", "F19", -274, 338, 0, "Primary"),
            ("WestJar", "D37", -142, 344, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "BrassScale", "D28", -36, 16, "Functional"),
            ("F0", "WaxBrazier", "D1", 36, 16, "Functional"),
            ("F0", "VaultLedger", "B7", -32, -18, "Incidental"),
            ("F0", "InventorySlip", "B12", 32, -18, "Incidental"),
            ("CargoDeck", "LacquerChest", "D30", -48, 4, "Functional"),
            ("CargoDeck", "BaleWrap", "T4", 48, -4, "Incidental"),
            ("WestBench", "ScrollRack", "D22", -34, 16, "Functional"),
            ("WestBench", "SealBook", "B14", 30, 12, "Incidental"),
            ("WestBench", "TwineRoll", "P3", 34, -18, "Incidental"),
        ),
    },
    # BLD_D3_005: 1StoryWork BondedVault (clear [-290,-240..290,240], no stair, front excl y<=-60)
    5: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 236, 42, -90, "Primary"),
            ("F1", "F26", 148, 42, 90, "Primary"),
            ("F3", "F28", 210, 204, 0, "Primary"),
            ("VaultCask", "D31", 142, 134, 0, "Functional"),
            ("WestConsole", "F29", -254, 46, 90, "Primary"),
            ("WestChest", "D30", -240, 174, 0, "Functional"),
            ("WestJar", "D37", -158, 198, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "LacquerChest", "D30", -38, 14, "Functional"),
            ("F0", "WaxLamp", "D1", 38, 14, "Functional"),
            ("F0", "InventoryLog", "B12", -30, -18, "Incidental"),
            ("F0", "TwineRoll", "P3", 34, -18, "Incidental"),
            ("WestConsole", "ScrollRack", "D22", -18, 4, "Functional"),
            ("WestConsole", "VaultScroll", "B6", 34, -6, "Incidental"),
        ),
    },
    # BLD_D3_006: CourtyardLU CourierPost (clear [-410,-390..410,390], stair x∈[-450,-203], y∈[-312,248], front y<=-210)
    6: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 336, 56, -90, "Primary"),
            ("F1", "F26", 240, 56, 90, "Primary"),
            ("F3", "F34", 374, -128, -90, "Primary"),
            ("ParcelRack", "F28", 374, 224, -90, "Primary"),
            ("DispatchDeck", "F27", 214, 334, 0, "Primary"),
            ("ParcelCask", "D31", 152, 166, 0, "Functional"),
            ("CourierBasket", "D25", 152, 232, 0, "Functional"),
            ("WestDesk", "F19", -268, 328, 0, "Primary"),
            ("WestJar", "D37", -142, 336, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "BrassScale", "D28", -36, 16, "Functional"),
            ("F0", "ParcelStack", "T8", 36, 12, "Incidental"),
            ("F0", "TwineSpool", "P7", 36, -20, "Incidental"),
            ("F0", "RouteLedger", "B10", -32, -18, "Incidental"),
            ("DispatchDeck", "ReadyBasket", "D25", -48, 4, "Functional"),
            ("DispatchDeck", "OilPaperWrap", "T4", 48, -4, "Incidental"),
            ("WestDesk", "ScrollRack", "D22", -34, 16, "Functional"),
            ("WestDesk", "Abacus", "D29", 36, 14, "Functional"),
            ("WestDesk", "Waybill", "B19", -28, -18, "Incidental"),
        ),
    },
    # BLD_D3_009: PartyShophouse ManifestClerk (clear [-250,-380..250,380], stair x∈[-290,-43], y∈[-286,114], front y<=-200)
    9: {
        "lamp": False,
        "ground": (
            ("F0", "F19", 200, -48, -90, "Primary"),
            ("F1", "F20", 142, -162, 0, "Primary"),
            ("F3", "F22", 214, 134, -90, "Primary"),
            ("LedgerShelf", "F40", 214, 294, -90, "Primary"),
            ("ArchiveBox", "D24", 142, 294, 0, "Functional"),
            ("WorkBench", "F25", -198, 234, 90, "Primary"),
            ("WestChest", "D30", -156, 344, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Inkstone", "D23", -38, 16, "Functional"),
            ("F0", "Abacus", "D29", 36, 14, "Functional"),
            ("F0", "ManifestSheet", "B7", -30, -18, "Incidental"),
            ("F0", "SealBlock", "B4", 36, -18, "Incidental"),
            ("WorkBench", "ScrollRack", "D22", -34, 16, "Functional"),
            ("WorkBench", "BrushCup", "D21", 38, 16, "Functional"),
            ("WorkBench", "BoundLedger", "B11", -28, -18, "Incidental"),
            ("WorkBench", "HarborClearance", "B15", 32, -18, "Incidental"),
        ),
    },
    # BLD_D3_010: TallBalcony3F ManifestClerk (clear [-350,-350..350,350], stair x∈[-390,-143], y∈[-236,208], front y<=-170)
    10: {
        "lamp": False,
        "ground": (
            ("F0", "F19", 296, -32, -90, "Primary"),
            ("F1", "F20", 202, -32, 90, "Primary"),
            ("F3", "F40", 314, 142, -90, "Primary"),
            ("LedgerPlatform", "F27", 216, 294, 0, "Primary"),
            ("ArchiveChest", "D24", 148, 148, 0, "Functional"),
            ("WestBench", "F25", -258, 282, 0, "Primary"),
            ("WestBox", "D30", -142, 296, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Inkstone", "D23", -38, 16, "Functional"),
            ("F0", "ScrollRack", "D22", 34, 18, "Functional"),
            ("F0", "ManifestA", "B3", -30, -18, "Incidental"),
            ("F0", "ManifestB", "B11", 32, -18, "Incidental"),
            ("LedgerPlatform", "LedgerStack", "B17", -48, 4, "Functional"),
            ("LedgerPlatform", "SealCase", "D1", 48, -4, "Functional"),
            ("WestBench", "Abacus", "D29", -38, 14, "Functional"),
            ("WestBench", "BoundFolio", "B15", 32, 12, "Incidental"),
            ("WestBench", "TeaCup", "C9", 36, -18, "Incidental"),
        ),
    },
    # BLD_D3_011: WideMerchant GuildChamber (clear [-420,-310..420,310], stair x∈[-460,-213], y∈[-232,168], front y<=-130)
    11: {
        "lamp": False,
        "ground": (
            ("F0", "F19", 358, -16, -90, "Primary"),
            ("F1", "F20", 262, -16, 90, "Primary"),
            ("GuestSeat", "F20", 262, 62, 90, "Primary"),
            ("F3", "F22", 384, 152, -90, "Primary"),
            ("GuildScreen", "F24", 220, 282, 0, "Primary"),
            ("CharterChest", "D30", 366, 266, 0, "Functional"),
            ("WestDesk", "F25", -274, 244, 0, "Primary"),
            ("WestCask", "D24", -144, 252, 0, "Functional"),
        ),
        "on_top": (
            # History: unrolled port charter weighted by stone scrolls, celadon teacups, brass incense burner
            ("F0", "IncenseBurner", "D43", -38, 14, "Functional"),
            ("F0", "TeaService", "D17", 36, 14, "Functional"),
            ("F0", "PortCharter", "B15", -30, -18, "Incidental"),
            ("F0", "CeladonCup", "C1", 34, -18, "Incidental"),
            ("WestDesk", "Inkstone", "D23", -38, 14, "Functional"),
            ("WestDesk", "ScrollRack", "D22", 34, 18, "Functional"),
            ("WestDesk", "CharterRoll", "B14", -30, -18, "Incidental"),
            ("WestDesk", "TeaCupB", "C9", 36, -18, "Incidental"),
        ),
    },
    # BLD_D3_012: WideMerchant BondedVault (clear [-440,-320..440,320], stair x∈[-480,-233], y∈[-242,178], front y<=-140)
    12: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 376, -24, -90, "Primary"),
            ("F1", "F26", 280, -24, 90, "Primary"),
            ("F3", "F28", 404, 150, -90, "Primary"),
            ("VaultPlatform", "F27", 224, 264, 0, "Primary"),
            ("CargoBarrel", "D31", 386, 268, 0, "Functional"),
            ("CargoBasket", "D25", 156, 134, 0, "Functional"),
            ("WestBench", "F19", -292, 254, 0, "Primary"),
            ("WestJar", "D37", -148, 260, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "BrassScale", "D28", -36, 16, "Functional"),
            ("F0", "SealChest", "D30", 38, 14, "Functional"),
            ("F0", "TallyBook", "B18", -32, -18, "Incidental"),
            ("F0", "TallySlip", "B6", 32, -18, "Incidental"),
            ("VaultPlatform", "StockChest", "D30", -48, 4, "Functional"),
            ("VaultPlatform", "CargoWrap", "T12", 48, -4, "Incidental"),
            ("WestBench", "WaxLamp", "D1", -36, 16, "Functional"),
            ("WestBench", "Abacus", "D29", 34, 14, "Functional"),
            ("WestBench", "CargoFolio", "B12", -30, -18, "Incidental"),
        ),
    },
    # BLD_D3_013: TallBalcony3F CourierPost (clear [-350,-350..350,350], stair x∈[-390,-143], y∈[-236,208], front y<=-170)
    13: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 296, -32, -90, "Primary"),
            ("F1", "F26", 202, -32, 90, "Primary"),
            ("F3", "F34", 314, 142, -90, "Primary"),
            ("ParcelPlatform", "F27", 216, 294, 0, "Primary"),
            ("ParcelBarrel", "D31", 150, 146, 0, "Functional"),
            ("WestBench", "F19", -258, 282, 0, "Primary"),
            ("WestBasket", "D25", -142, 296, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Abacus", "D29", -38, 14, "Functional"),
            ("F0", "ParcelBundle", "T8", 36, 12, "Incidental"),
            ("F0", "TwineRoll", "P11", 36, -20, "Incidental"),
            ("F0", "RouteLog", "B13", -30, -18, "Incidental"),
            ("ParcelPlatform", "DispatchChest", "D30", -48, 4, "Functional"),
            ("ParcelPlatform", "SatchelWrap", "T16", 48, -4, "Incidental"),
            ("WestBench", "BrassScale", "D28", -36, 16, "Functional"),
            ("WestBench", "ScrollRack", "D22", 34, 18, "Functional"),
            ("WestBench", "DispatchSheet", "B19", -30, -18, "Incidental"),
        ),
    },
    # BLD_D3_014: CourtyardLU BondedVault (clear [-410,-390..410,390], stair x∈[-450,-203], y∈[-312,248], front y<=-210)
    14: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 336, 54, -90, "Primary"),
            ("F1", "F26", 240, 54, 90, "Primary"),
            ("F3", "F28", 374, -126, -90, "Primary"),
            ("VaultShelfB", "F22", 374, 224, -90, "Primary"),
            ("CrateDeck", "F27", 214, 334, 0, "Primary"),
            ("VaultChest", "D30", 152, 166, 0, "Functional"),
            ("VaultCask", "D37", 152, 232, 0, "Functional"),
            ("WestBench", "F19", -268, 328, 0, "Primary"),
            ("WestBarrel", "D31", -142, 336, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Abacus", "D29", -38, 14, "Functional"),
            ("F0", "WaxLamp", "D1", 38, 16, "Functional"),
            ("F0", "VaultManifest", "B8", -30, -18, "Incidental"),
            ("F0", "LedgerBook", "B21", 32, -18, "Incidental"),
            ("CrateDeck", "BondedChest", "D30", -48, 4, "Functional"),
            ("CrateDeck", "BaleCloth", "T2", 48, -4, "Incidental"),
            ("WestBench", "BrassScale", "D28", -36, 16, "Functional"),
            ("WestBench", "Inkstone", "D23", 36, 14, "Functional"),
            ("WestBench", "CrateTally", "B12", -30, -18, "Incidental"),
        ),
    },
    # BLD_D3_015: CourtyardLU BrokerOffice (clear [-420,-400..420,400], stair x∈[-460,-213], y∈[-322,258], front y<=-220)
    15: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 342, 60, -90, "Primary"),
            ("F1", "F26", 246, 60, 90, "Primary"),
            ("F3", "F16", 382, -134, -90, "Primary"),
            ("CargoShelf", "F28", 382, 232, -90, "Primary"),
            ("BrokerConsole", "F29", 216, 368, 0, "Primary"),
            ("SampleCrate", "D25", 156, 174, 0, "Functional"),
            ("BrokerChest", "D30", 156, 242, 0, "Functional"),
            ("WestDesk", "F19", -274, 338, 0, "Primary"),
            ("WestCask", "D31", -142, 344, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Abacus", "D29", -38, 14, "Functional"),
            ("F0", "BrassScale", "D28", 34, 16, "Functional"),
            ("F0", "FreightCharter", "B7", -30, -18, "Incidental"),
            ("F0", "SampleBowlA", "C2", 34, -18, "Incidental"),
            ("BrokerConsole", "TeaSamples", "D17", -22, 0, "Functional"),
            ("BrokerConsole", "SampleCup", "C1", 34, -8, "Incidental"),
            ("BrokerConsole", "RateSlip", "B4", 34, 9, "Incidental"),
            ("WestDesk", "Inkstone", "D23", -38, 14, "Functional"),
            ("WestDesk", "ScrollRack", "D22", 34, 18, "Functional"),
            ("WestDesk", "BillOfLading", "B19", -30, -18, "Incidental"),
        ),
    },
    # BLD_D3_016: CornerHillside ManifestClerk (clear [-330,-310..330,310], stair x∈[-370,-123], y∈[-172,228], corner cutout x>=125,y<=-73)
    16: {
        "lamp": False,
        "ground": (
            ("F0", "F19", 276, 56, -90, "Primary"),
            ("F1", "F20", 184, 56, 90, "Primary"),
            ("F3", "F40", 294, 218, -90, "Primary"),
            ("LedgerConsole", "F23", 180, 276, 0, "Primary"),
            ("ArchiveBox", "D24", 136, 152, 0, "Functional"),
            ("WestConsole", "F29", -240, 274, 0, "Primary"),
            ("WestChest", "D30", -144, 274, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Inkstone", "D23", -38, 16, "Functional"),
            ("F0", "Abacus", "D29", 36, 14, "Functional"),
            ("F0", "ManifestSheet", "B15", -30, -18, "Incidental"),
            ("F0", "ClearanceSeal", "B4", 36, -18, "Incidental"),
            ("LedgerConsole", "ScrollRack", "D22", -18, 4, "Functional"),
            ("LedgerConsole", "SeasonLedger", "B10", 34, -6, "Incidental"),
            ("WestConsole", "BrushCup", "D21", -28, 2, "Functional"),
            ("WestConsole", "BoundFolio", "B5", 26, 0, "Incidental"),
        ),
    },
    # BLD_D3_017: 1StoryWork BrokerOffice (clear [-270,-230..270,230], no stair, front excl y<=-50)
    17: {
        "lamp": False,
        "ground": (
            ("F0", "F19", 218, 40, -90, "Primary"),
            ("F1", "F20", 138, 40, 90, "Primary"),
            ("F3", "F16", 196, 194, 0, "Primary"),
            ("SampleCrate", "D25", 136, 134, 0, "Functional"),
            ("WestConsole", "F29", -238, 42, 90, "Primary"),
            ("WestScreen", "F24", -176, 200, 0, "Primary"),
            ("WestChest", "D30", -226, 150, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "Abacus", "D29", -38, 14, "Functional"),
            ("F0", "Inkstone", "D23", 36, 14, "Functional"),
            ("F0", "FreightLedger", "B15", -30, -18, "Incidental"),
            ("F0", "SampleBowl", "C1", 38, -18, "Incidental"),
            ("WestConsole", "ScrollRack", "D22", -18, 4, "Functional"),
            ("WestConsole", "WaxPacket", "B8", 34, -8, "Incidental"),
            ("WestConsole", "TeaBowl", "C17", 34, 9, "Incidental"),
        ),
    },
    # BLD_D3_050: 1StoryWork AssayRoom (clear [-290,-240..290,240], no stair, front excl y<=-60)
    50: {
        "lamp": False,
        "ground": (
            ("F0", "F25", 236, 42, -90, "Primary"),
            ("F1", "F26", 148, 42, 90, "Primary"),
            ("F3", "F22", 210, 204, 0, "Primary"),
            ("AssayChest", "D30", 142, 134, 0, "Functional"),
            ("WestConsole", "F23", -254, 46, 90, "Primary"),
            ("WestScreen", "F30", -186, 208, 0, "Primary"),
            ("WestJar", "D37", -240, 156, 0, "Functional"),
        ),
        "on_top": (
            ("F0", "BrassScale", "D28", -36, 16, "Functional"),
            ("F0", "Touchstone", "D23", 36, 14, "Functional"),
            ("F0", "AssayRegister", "B11", -30, -18, "Incidental"),
            ("F0", "ReagentBottle", "M7", 38, -18, "Incidental"),
            ("WestConsole", "Abacus", "D29", -24, 0, "Functional"),
            ("WestConsole", "StampPad", "B4", 32, -8, "Incidental"),
            ("WestConsole", "CupSample", "C1", 32, 9, "Incidental"),
        ),
    },
}


def _build_ground_trade_room(plan, lot, catalog):
    """Instantiate an authored Z2 ground-floor trade room with exact top-Z bearings."""
    import build_shuangjin_interiors as rooms

    items = []
    parents = {}
    for key, code, x, y, yaw, layer in plan["ground"]:
        variant = rooms.model(code)
        obj = rooms.item(key, variant, (x, y, 0), yaw, layer)
        obj["topCm"] = catalog[variant]["spanCm"][2]
        items.append(obj)
        parents[key] = obj
    for parent_id, key, code, u, v, layer in plan["on_top"]:
        items.append(rooms.on_top(parents[parent_id], key, rooms.model(code), (u, v), layer))
    if plan["lamp"]:
        rooms.trade_lamp(lot, items)
    return items


def _desk_room(space, lot, catalog):
    number = int(lot["id"][-3:])
    if space["floor"] == 0 and number in _GROUND_PLANS:
        return _build_ground_trade_room(_GROUND_PLANS[number], lot, catalog)
    return _shared_desk_room(_DESKS, space, lot, catalog)


def _bay_room(space, lot, catalog):
    number = int(lot["id"][-3:])
    if space["floor"] == 0 and number in _GROUND_PLANS:
        return _build_ground_trade_room(_GROUND_PLANS[number], lot, catalog)
    return _shared_bay_room(_BAYS, space, lot, catalog)


def build_room_specs(layout, bounds_probe=None):
    desk_lots = {f"BLD_D3_{n:03}" for n in _DESKS}
    bay_lots = {f"BLD_D3_{n:03}" for n in _BAYS}
    specs = {}
    for s in layout["Spaces"]:
        bid = s["buildingId"]
        if bid in desk_lots:
            specs[s["id"]] = _desk_room
        elif bid in bay_lots:
            specs[s["id"]] = _bay_room
    return specs


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z2_CustomsAvenue stall and outdoor scene recipes (2 stalls, 4 scenes)."""
    return {
        "stalls": {
            "STL_D3_019": {
                "recipe": "BondedTeaBrickSample S28 G35 G17",
                "back_stock": "A2",
                "place_settings": {
                    "A2": (
                        ("M4", -28, -10, -7),
                        ("C9", 8, 12, 0),
                        ("O4", 31, -8, 11),
                        ("I5", -14, 15, 6),
                    )
                },
            },
            "STL_D3_029": {
                "recipe": "BrewArrivalPorterTea S25 G39",
                "back_stock": "A2",
                "place_settings": {
                    "A2": (
                        ("M1", -30, -9, 6),
                        ("C9", -10, 14, 0),
                        ("C1", 10, -14, 0),
                        ("M5", 28, 10, -9),
                        ("O4", 32, -16, 12),
                    )
                },
            },
        },
        "scenes": {
            "SCN_D3_08": {
                "recipe": "VerifyCustomsSeal F2 S2 P1 A16",
                "place_settings": {
                    "S2": (
                        ("O11", -54, -12, -8),
                        ("I5", -13, -20, 12),
                        ("O14", -36, 22, 5),
                        ("O4", 19, -2, -14),
                        ("C9", 48, -23, 0),
                        ("G31", 55, 19, -4),
                    )
                },
            },
            "SCN_D3_17": {
                "recipe": "D3ServeCourierRelayTea P5 A29 P6",
                "place_settings": {
                    "A29": (
                        ("C6", -52, -12, 5),
                        ("M4", -5, 4, -9),
                        ("O9", 51, -3, 11),
                        ("C1", -43, 11, 0),
                        ("C9", 24, -9, 0),
                    )
                },
            },
            "SCN_D3_28": {
                "recipe": "D3OfferGuildShrineInk R3 A18 R4",
                "place_settings": {
                    "A18": (
                        ("C11", -30, -8, -6),
                        ("O17", 8, 4, 9),
                        ("H3", 35, -10, -11),
                        ("I5", -32, 16, 5),
                        ("C9", 36, 15, 0),
                    )
                },
            },
            # Synchronized to ARCH-003 WestBank freight bed (-6460, -21400, 90, Z=382, D3-F-032).
            "SCN_D3_32": {
                "pitch": (-6460, -21400, 90),
                "recipe": "D3UnloadWestBankCargo F16 A5 F17",
                "place_settings": {
                    "A5": (
                        ("O13", -50, -3, -8),
                        ("C1", -14, 11, 0),
                        ("G17", 16, -2, 7),
                        ("C9", 54, 10, 0),
                        ("I8", 48, -6, -6),
                    )
                },
            },
        },
        # Compact A2 back-stock for STL_D3_029 seated solidly onto H16 at Z=622.5 (<= 1.0 cm all corners).
        "ground_bearings": {"STL_D3_029_Stock": 622.5},
    }


def build_site_items(plan):
    # Preserved CONN_D3_029 Customs Avenue OverheadSpan seating & lanterns (T-TOOL-24 locked).
    if "CONN_D3_029" in plan.rows:
        row = plan.rows["CONN_D3_029"]
        delta = 652 - row["locationCm"][2]
        row["locationCm"] = [*row["locationCm"][:2], 652]
        row["offsetCm"][2] += delta
        hang = plan.site_items(3, "CustomsSpan", "CONN_D3_029", "Conn_OverheadSpan_03")
        hang("Approach", "Light_StreetLantern_01", (-92, -337, 444.5), 90)
        hang("Return", "Light_StreetLantern_05", (92, 326, 444.5))

    # BLD_D3_007 corner tariff brokerage: angled 茶行 tariff plaque facing HUB_D3_01 + sheltered porch/flank stock.
    if "BLD_D3_007_Front" in plan.rows:
        front07 = plan.site_items(3, "BrokerCorner", "BLD_D3_007_Front", "Storefront_ArcadeBay_01", dry=True)
        front07("TariffBoard", "Trade_Sign_22", (60, 8, 311), 8)
    if "BLD_D3_007" in plan.rows:
        porch07 = plan.site_items(3, "BrokerCorner", "BLD_D3_007", "Kit_D3_03", dry=True)
        porch07("SampleBasket", "Trade_Goods_17", (220, -405, 0), 8)
        flank07 = plan.site_items(3, "BrokerCorner", "BLD_D3_007", "Kit_D3_03", "Street_D3")
        flank07("TeaCrate", "Trade_Goods_02", (-330, -320, -2.22), -8)

    # BLD_D3_002 west Customs Ave courier post: 南北 dispatch plaque + sheltered porch parcel stock.
    if "BLD_D3_002_Front" in plan.rows:
        front02 = plan.site_items(3, "CourierWest", "BLD_D3_002_Front", "Storefront_FoldedShutter_01", dry=True)
        front02("DispatchSign", "Trade_Sign_17", (-40, 8, 311), 0)
    if "BLD_D3_002" in plan.rows:
        porch02 = plan.site_items(3, "CourierWest", "BLD_D3_002", "Kit_D3_07", dry=True)
        porch02("ParcelCrate", "Trade_Goods_02", (-310, -385, 0), 8)
        porch02("SampleBasket", "Trade_Goods_17", (250, -395, 0), 8)

    # BLD_D3_003 weathered shipping broker: 舟行 guild plaque + sheltered porch sample basket + side-flank tea bale.
    if "BLD_D3_003_Front" in plan.rows:
        front03 = plan.site_items(3, "BrokerSouth", "BLD_D3_003_Front", "Storefront_ArcadeBay_01", dry=True)
        front03("GuildSign", "Trade_Sign_12", (45, 8, 311), 0)
    if "BLD_D3_003" in plan.rows:
        porch03 = plan.site_items(3, "BrokerSouth", "BLD_D3_003", "Kit_D3_04", dry=True)
        porch03("SampleBasket", "Trade_Goods_17", (220, -420, 0), 8)
        flank03 = plan.site_items(3, "BrokerSouth", "BLD_D3_003", "Kit_D3_04", "Street_D3")
        flank03("TeaBale", "Trade_Goods_15", (-335, -380, -2.22), -8)

    # BLD_D3_037 west-bank courier post: 南北 dispatch plaque + threshold parcel hamper.
    if "BLD_D3_037_Front" in plan.rows:
        front37 = plan.site_items(3, "WestBank", "BLD_D3_037_Front", "Storefront_FoldedShutter_01", dry=True)
        front37("CourierSign", "Trade_Sign_17", (40, 8, 311), 0)
    if "BLD_D3_037" in plan.rows:
        curb37 = plan.site_items(3, "WestBank", "BLD_D3_037", "Kit_D3_05", "Street_D3")
        curb37("ParcelHamper", "Trade_Goods_15", (390, -420, -2.09), 8)

    # BLD_D3_044 east-central broker behind STL_D3_029: 舟行 guild plaque + threshold goods.
    if "BLD_D3_044_Front" in plan.rows:
        front44 = plan.site_items(3, "BrokerEast", "BLD_D3_044_Front", "Storefront_FoldedShutter_01", dry=True)
        front44("GuildSign", "Trade_Sign_12", (-40, 8, 311), 0)
    if "BLD_D3_044" in plan.rows:
        curb44 = plan.site_items(3, "BrokerEast", "BLD_D3_044", "Kit_D3_03", "Street_D3")
        curb44("TeaHamper", "Trade_Goods_15", (-235, -485, -2.25), 8)
        curb44("SampleBasket", "Trade_Goods_17", (235, -485, -2.25), -8)


def get_cycles_cameras():
    def view(role, eye, target, lens=24):
        return dict(role=role, locationCm=eye, targetCm=target, lensMm=lens)

    return {
        "Canopy": view("dusk_1830", (5710, -16780, 829), (6258, -16760, 961), 19),
        "Lantern": view("night_2300", (6690, -16612, 835), (6260, -16565, 997), 20),
        "CustomsAve_West": view("approach", (-6850, -16750, 645), (-4171, -16501, 640), 24),
        "CustomsAve_Central": view("reverse", (-1500, -16320, 710), (-4171, -16501, 650), 24),
        "BLD007_Approach": view("threshold", (-2588, -16347, 696), (-2516, -17033, 643), 22),
        "BLD007_Study_050cm": view("detail_0_5m", (-2658, -16800, 652), (-2606, -16847, 634), 30),
        "BLD007_Study_100cm": view("detail_1m", (-2664, -16751, 660), (-2606, -16847, 634), 30),
        "BLD007_Study_200cm": view("detail_2m", (-2675, -16652, 684), (-2606, -16847, 634), 26),
        "BLD007_Study_300cm": view("detail_3m", (-2685, -16552, 709), (-2606, -16847, 634), 26),
        "SCN32_WestBank": view("detail_2_3m", (-6120, -21750, 560), (-6650, -21400, 415), 24),
    }
