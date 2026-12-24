"""East Ridge village, abbot's court and the south watch path (ARCH-020)."""

from math import cos, sin, tau

import shuangjin_common as sj

SUBZONE_ID = "c"
OWNED_CONNECTIVES = ("SM_Conn_CivicFocal_12", "SM_Conn_OverheadSpan_12")
OWNED_LANDMARKS = ()

STONE = ("ConnectiveStoneClamp", (.01, .259, .99, .491))
BED = ("ConnectiveStoneClamp", (.01, .509, .99, .99))
SCROLL = ("ConnectiveStoneClamp", (.01, .009, .99, .241))
WOOD = "TimberWrap"
FLAX = ("BazaarClothClamp", (.08, .14, .91, .41))


def _course(m, material, profile, sides, x=0, y=0):
    """Turn a closed stone or metal section, including the return inside the lip."""
    angles = [tau * i / sides for i in range(sides)]
    m.loft([[(x + r*cos(a), y + r*sin(a), z) for a in angles] for r, z in profile], material)


def _petals(m, count, phase, profile):
    # Closed lenticular cuts. The centre keel catches sun while the two
    # flutes either side fall back into the turned body of the bowl.
    for i in range(count):
        with m.frame((0, 0, 0), phase + i * 360 / count):
            m.loft([[(r + relief*u, w*v, z) for u, v in (
                (1, 0), (.62, .38), (.49, .74), (.22, 1), (-.3, .8),
                (-.5, 0), (-.3, -.8), (.22, -1), (.49, -.74), (.62, -.38)
            )] for z, r, w, relief in profile], STONE)


def _basin(m):
    from build_shuangjin_connectives import BRASS

    # A buried tenon and a broad octagonal water table on the procession
    # flags (2.16 above the protected anchor). No change to the approach.
    _course(m, BED, [(48, 0), (48, 2.16), (74, 2.16), (77, 4),
                     (77, 10), (74, 13), (65, 13)], 8)
    _course(m, SCROLL, [(63, 13), (66, 15), (66, 19), (60, 21)], 16)
    _course(m, STONE, [(57, 21), (54, 25), (46, 30), (39, 39), (39, 42),
                       (44, 43), (44, 46), (40, 48), (40, 52)], 64)
    _petals(m, 16, 11.25, [(21, 56, 1, 2), (24, 54, 7, 4), (29, 47, 10, 6),
                            (35, 41, 8, 5), (39, 39, 4, 4), (41, 39, .8, 2)])
    _course(m, BRASS, [(40, 47), (41, 48), (41, 50), (40, 51)], 48)
    _course(m, BED, [(39, 51), (46, 53), (54, 58), (61, 65), (66, 74),
                     (69, 84), (72, 86), (72, 89), (75, 90), (75, 94),
                     (73, 96), (65, 96), (63, 94), (62, 84), (58, 76),
                     (51, 70), (41, 66), (30, 65)], 96)
    _petals(m, 24, 7.5, [(53, 45, 1, 2), (61, 56, 6, 4), (69, 63, 8.5, 5),
                          (77, 67, 8, 5), (82, 68, 5, 4), (85, 69, .7, 2)])
    _petals(m, 24, 0, [(52, 42, 1, 2), (56, 50, 5, 5), (61, 57, 7.8, 6),
                        (67, 62, 7, 6), (72, 65, 4, 5), (76, 66, .8, 3)])
    # Rosette drain with a central boss and eight worn bronze studs.
    _course(m, SCROLL, [(15, 65), (14, 66.5), (12, 67)], 32)
    for i in range(8):
        _course(m, BRASS, [(1.6, 67), (1.2, 67.55)], 8,
                9*cos(i*tau/8), 9*sin(i*tau/8))
    _course(m, BRASS, [(5, 67), (4, 68), (2, 68.5)], 16)
    for i in range(4):
        with m.frame((0, 0, 0), i*45):
            m.block((0, 0, 7), (141, 53, 10))
            m.block((0, 0, 31), (79, 32, 38))
            m.block((0, 0, 67), (117, 46, 32))
            m.block((0, 67, 90), (54, 10, 12))
            m.block((0, -67, 90), (54, 10, 12))
    m.eye = (190, -158, 166)


def _rail(m, center, size, bevel=1):
    start = len(m.uvs)
    m.box(WOOD, center, size, bevel)
    if size[2] < max(size):
        m.uvs[start:] = [(-v, u) for u, v in m.uvs[start:]]


# The seed straddles the sliding entrance and eaves of BLD_D6_009.
# Slide along the alley to the first level pair of flags beyond its gable.
SPAN_ADVANCE = 431
SPAN_BED = 2517.95
POST_X = -91
POSTS = (-188, 188)


def _trestle(m, y):
    x = POST_X
    _rail(m, (x, y, 9), (28, 30, 18), 1.7)
    _course(m, WOOD, [(13, 18), (14, 22), (11, 28),
                      (10, 366), (12, 370), (12, 378)], 12, x, y)
    m.block((x, y, 189), (24, 24, 378))
    for z in (31, 343, 368):
        _rail(m, (x, y, z), (25, 25, 5))
        for dz in (-4, 4):
            _course(m, FLAX, [(11.5, z+dz-1), (11.5, z+dz+1)], 12, x, y)
    for z, length, width, dx in ((382, 39, 36, 0), (391, 80, 21, 9),
                                 (402, 111, 17, 29), (414, 250, 14, 91)):
        _rail(m, (x+dx, y, z), (length, width, 12 if z >= 402 else 10))
    m.beam(WOOD, (x, y, 303), (33, y, 412), (10, 12))
    m.beam(WOOD, (x, y, 350), (x, y + (82 if y > 0 else -82), 426), 9)
    for u in (-102, -64, -26, 12):
        _rail(m, (u, y, 423), (13, 23, 6))
    for u in (76, 83, 109, 116):
        _rail(m, (u, y, 414), (3, 16, 14), .5)
    _rail(m, (95, y, 404), (17, 16, 8))
    _rail(m, (x, y, 443), (18, 19, 16))


def _span(m):
    from build_shuangjin_connectives import cloth, series

    for y in POSTS:
        _trestle(m, y)
    _rail(m, (POST_X, 0, 430), (14, 620, 18))
    m.block((POST_X, 0, 430), (14, 620, 18))

    def stay(y):
        return 418 - 14*(1-(y/188)**2)

    m.tube(FLAX, [(72, y, stay(y)) for y in series(*POSTS, 36)], 1.65)
    # Vary tail length around the long centre votive. Keep the sewn heads
    # immobile on their individual bamboo rods.
    for a, b, drop, phase in ((-158, -105, 78, .12), (-96, -43, 62, .31),
                              (-34, 34, 101, .48), (44, 99, 73, .69),
                              (109, 158, 86, .87)):
        def banner(s, t):
            pleat = 4*sin(17*s+phase*6+t*2) + 2*sin(29*s-t)
            y = a + (b-a)*s + t*(3*sin(phase*9) + 4*(.5-s))
            tail = 1 - .17*(1-abs(2*s-1))**4
            return POST_X + t*(pleat + 6*t), y, 413 - drop*t*tail

        cloth(m, banner, phase, False)
        m.tube(WOOD, [(POST_X, a-3, 413), (POST_X, b+3, 413)], 1.65)
        for v in (a+4, b-4):
            m.tube(FLAX, [(POST_X, v, 413), (POST_X, v, 422)], 1.2)
        m.block((POST_X, (a+b)/2, 413-drop/2), (12, b-a, drop))

    # Two staggered rain shades leave an open strip of sky over the road.
    for a, b, slack, phase in ((-169, -33, 22, .28), (7, 171, 16, .79)):
        def canopy(s, t):
            y = a + (b-a)*s + sin(t*tau/2)*(6-12*s)
            z = (1-t)*430 + t*stay(y) - sin(t*tau/2)*(slack+3*cos(28*s))
            return POST_X+163*t, y, z

        cloth(m, canopy, phase, False, horizontal=True)
    m.eye = (-560, -92, 170)


def build_meshes(ctx):
    builders = {"SM_Conn_CivicFocal_12": _basin, "SM_Conn_OverheadSpan_12": _span}
    builder = builders.get(ctx["stem"])
    if builder is None:
        return False
    builder(ctx["mesh"])
    return True


# Each floor has its own work in progress, companion piece and wear mark.
# The first four households stand on the repaired east flight.
HOUSEHOLDS = {
    2: (("B5", "C25", 9), ("E3", "C2", 17), ("B8", "P1", 3)),
    3: (("B13", "C13", 11), ("B14", "M4", 2)),
    7: (("P4", "C9", 12),),
    8: (("P2", "B4", 14),),
    23: (("P6", "B12", 4), ("B3", "P16", 16)),
    24: (("E5", "C14", 23), ("B10", "M3", 25)),
    25: (("E7", "M8", 1), ("P10", "B16", 1)),
    26: (("B6", "P3", 18), ("P5", "M6", 8)),
    27: (("E9", "C18", 26), ("E11", "C10", 24)),
    28: (("B15", "P8", 2), ("B18", "C17", 31)),
    29: (("B11", "M17", 32),),
    30: (("P14", "C26", 13), ("B17", "P20", 10)),
    31: (("E18", "C5", 16), ("B20", "P11", 4)),
    32: (("M15", "C22", 23), ("B23", "M19", 3)),
    33: (("P22", "C29", 20),),
}
ROOMS = {f"BLD_D6_{lot:03}_Sp_{n:02}": setting for lot, floors in HOUSEHOLDS.items()
         for n, setting in enumerate(floors, 1)}


def _furnish(space, lot, catalog):
    import build_shuangjin_interiors as bi

    work, companion, mark = ROOMS[space["id"]]
    if space["hasOpenFrontCounter"]:
        items = bi.storefront(space, lot, catalog, mark)
        by_id = {obj["id"]: obj for obj in items}
        bench = by_id["WorkBench"]
        by_id["Work"]["variant"] = bi.model(work)
        by_id["Wear"]["variant"] = bi.model(f"W{mark}")
        items.append(bi.on_top(bench, "Offcut", bi.model(companion), (0, -17)))
        bi.trade_lamp(lot, items)
        return items

    preset = bi.template(space["purpose"], space["layout"])
    table = preset["items"][0]
    for item in preset["items"]:
        if item["id"] == "Work":
            item["variant"] = bi.model(work)
    extra = [bi.contact_mark(preset, table, mark)]
    berths = bi.fit_bay(preset, space, lot, extra, catalog, mark)
    return bi.apply_task(preset, dict(useVariant=bi.model(companion), additional=extra, berths=berths))


def build_room_specs(layout, bounds_probe=None):
    from .crest_rooms import SETTINGS, furnish

    result = {s["id"]: _furnish for s in layout["Spaces"] if s["id"] in ROOMS}
    for s in layout["Spaces"]:
        if s["id"] in SETTINGS:
            result[s["id"]] = furnish
    return result


def build_stall_and_scene_specs(layout, terrain_probe=None):
    # Retain the surveyed work beds and cart axles. The covered hawker
    # meshes already carry their loaded baskets, pans and steamer tiers.
    stalls = {
        "STL_D6_017": dict(recipe="RidgeAmuletOrders S6 R7", back_stock="P1",
                           place_settings={"S6": (("G4", -52, 14, -6), ("G7", 8, 15, 9),
                                                  ("O6", 53, -12, -7), ("I2", -12, -20, 12),
                                                  ("H3", -58, -22, 5))}),
        "STL_D6_018": dict(recipe="AbbotsPlumWater S17 R9", pitch=(20757, 17949, 141), back_stock="G35"),
        "STL_D6_019": dict(recipe="SouthWatchVegetarianBuns S13 G46", back_stock="G41"),
        "STL_D6_020": dict(recipe="CrestChestnutPorridge S17 G47", back_stock="G9"),
    }
    scenes = {
        "SCN_D6_10": dict(recipe="RestHouseTeaRefill R19 A21 R22 D4",
                          place_settings={"A21": (("C18", -49, 6, 8), ("M20", -10, -2, 2),
                                                   ("C5", 28, -8, -9), ("H1", 49, 8, 0))}),
        "SCN_D6_18": dict(recipe="CutLotusVotiveBlocks G28 A1 R15",
                          place_settings={"A1": (("O7", -42, 4, -4), ("I22", 3, -9, 12),
                                                  ("H11", 41, 7, 3), ("O8", 9, 10, -5))}),
        "SCN_D6_19": dict(recipe="AirAbbotsRobes D20 A2 D19", pitch=(18385, 19437, 164),
                          place_settings={"A2": (("T16", -20, -4, 6), ("I23", 24, 14, -9),
                                                  ("O4", 24, -11, 11))}),
        "SCN_D6_20": dict(recipe="SteepPlumBlossomTea P11 P22 R4", pitch=(21163, 17648, 141)),
        "SCN_D6_21": dict(recipe="TrimWatchLampWicks R16 A6 R17", pitch=(21094, 22580, 93),
                          place_settings={"A6": (("C31", -28, 8, 4), ("O8", -4, -12, 7),
                                                  ("H13", 19, 14, 9), ("I2", 29, -10, -6))}),
        "SCN_D6_22": dict(recipe="CrestNoodleTeaBreak P5 A9 P6", pitch=(8193, 25325, 178),
                          place_settings={"A9": (("C32", -50, 4, 0), ("M18", -13, -3, 6),
                                                  ("G29", 31, 3, -9))}),
        "SCN_D6_23": dict(recipe="InkSteleRubbingBench F24 A10 D21",
                          place_settings={"A10": (("I24", -29, -11, 7), ("O9", 6, 11, -8),
                                                   ("C4", 32, -9, 0), ("H5", -32, 14, 0))}),
        "SCN_D6_24": dict(recipe="LeaveEastCrossPrayers R18 A13 R19",
                          place_settings={"A13": (("C1", -52, 3, 0), ("O10", -14, -7, -6),
                                                   ("H14", 25, 8, 4), ("I3", 49, -5, -4))}),
    }
    return dict(stalls=stalls, scenes=scenes, ground_bearings={
        "STL_D6_018_Stock": 2649.22, "STL_D6_019_Stock": 2159.5,
        "STL_D6_020_Stock": 2789.41,
    })


def build_site_items(plan):
    if "CONN_D6_038" in plan.rows:
        span = plan.rows["CONN_D6_038"]
        # Match Plan.infrastructure's shade-bed convention, keeping the
        # published center, orientation and connector IDs intact.
        anchor = next(row for row in plan.layout["Connectives"] if row["id"] == span["id"])
        span["offsetCm"] = [SPAN_ADVANCE, 0, SPAN_BED - anchor["centerCm"][2]]
        span["locationCm"] = sj.transform_cm(span["offsetCm"], anchor["centerCm"], span["yawDeg"])
        place = plan.site_items(6, "EastRidge", span["id"], "Conn_OverheadSpan_12")
        place("LowerLamp", "Light_StreetLantern_01", (95, POSTS[0], 400))
        place("UpperLamp", "Light_StreetLantern_05", (95, POSTS[1], 400))

    # Low tea service on the upper tread. The garden urn, clipped shrub
    # and brazier each bear on a separate course below the rest house.
    if "SCN_D6_20_Item_2" in plan.rows:
        rest = plan.site_items(6, "PlumTea", "SCN_D6_20_Item_2", "Trade_Ritual_04", "Street_D6")
        stand = rest("Stool", "Int_Furniture_08", (82, -10, 0))
        rest("Flask", "Trace_Ceramic_04", (-15, 5, 46), -8, stand)
        rest("Cup", "Trace_Ceramic_09", (13, -10, 46), 12, stand)
        rest("Herbs", "Trace_Medicine_03", (10, 11, 46), 5, stand)

    for key in ("SCN_D6_18_Item_6", "SCN_D6_20_Item_2", "SCN_D6_24_Item_6"):
        if key in plan.rows:
            bowl = plan.rows[key]
            if "M12" not in bowl["motionIds"]:
                bowl["motionIds"].append("M12")
            bowl["sourceId"] = key

    # Pair the existing east lantern with a second drum under the west
    # beam or portal lintel, clear of corner posts, folding screens and
    # working door sweeps.
    for key, variant, name, hanger, lamp in (
        ("BLD_D6_023", "Kit_D6_05", "Carver", (-318, -376, 321), "01"),
        ("BLD_D6_025", "Kit_D6_06", "RestHouse", (-350, -386, 321), "05"),
        ("BLD_D6_028", "Kit_D6_05", "CandleShop", (-318, -376, 321), "01"),
        ("BLD_D6_029", "Kit_D6_02", "Watch", (-130, -300, 314), "06"),
        ("BLD_D6_031", "Kit_D6_06", "Noodle", (-325, -386, 321), "05"),
        ("BLD_D6_032", "Kit_D6_03", "Stele", (-140, -430, 314), "03"),
    ):
        if key in plan.rows:
            place = plan.site_items(6, "Headland", key, variant)
            place(name, "Light_StreetLantern_" + lamp, hanger)


def get_cycles_cameras():
    def camera(eye, target, lens, time="11:00"):
        return dict(locationCm=eye, targetCm=target, lensMm=lens, time=time)

    return {
        "D6C_Headland": camera((14800, 22600, 8800), (14790, 22600, 2520), 15),
        "D6C_Ridge": camera((10455, 20654, 2665), (10971, 20856, 2775), 26),
        "D6C_Reverse": camera((11461, 21120, 2727), (10930, 20800, 2775), 25),
        "D6C_Lotus": camera((-4690, 23936, 2570), (-4500, 23780, 2459), 44),
        "D6C_Carving": camera((13146, 21040, 2761), (12945, 20888, 2650), 32),
        "D6C_Threshold": camera((11935, 20945, 2747), (12123, 20552, 2692), 27),
        "D6C_Dusk": camera((10538, 20691, 2665), (10989, 20856, 2785), 23, "18:30"),
        "D6C_Watch": camera((21325, 25567, 2725), (21400, 26000, 2725), 25, "23:00"),
    }
