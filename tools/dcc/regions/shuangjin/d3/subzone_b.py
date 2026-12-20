"""Silver Exchange and East Guild Quarter. Dimensions in local centimetres."""

from __future__ import annotations

import math

SUBZONE_ID = "b"
OWNED_CONNECTIVES = ("SM_Conn_Paifang_07", "SM_Conn_MasonryRetain_09")
OWNED_LANDMARKS = ("SM_Landmark_PortGuildhall_Ext", "SM_Landmark_PortGuildhall_Int")
GUILD = "LM_PortGuildhall"


def _gatehouse(m, layout):
    import build_shuangjin_landmarks as hall

    # Use the kit's backed half-barrels. The continuous swept tile skin
    # closes their underside, leaving room for the quay-facing stone carving.
    m.headland = True
    door, = (r for r in layout["Doors"] if r["doorId"] == GUILD + "_Door_01")
    m.entrance = layout["DoorsIndex"]["variants"][door["variant"]]
    style = hall.HALLS["PortGuildhall"]
    hall.perimeter(m, 1300, 1100, 1040, style)
    hall.hall_shell(m, 1300, 1100, 1040, style)
    m.headland = False
    wood, stone = hall.WOOD, hall.STONE
    # The H16 bench sits just below the sill. Key the landing and its
    # two raised porter bays into the benchmark instead of the slope.
    m.box(stone, 0, -1143, -24, 330, 62, 24, hit=True)
    for sign in (-1, 1):
        m.box(stone, sign*365, -1137, -31, 286, 74, 31, hit=True)
    # A ship in low relief. The lower rail clears the 310 cm gate leaf.
    m.box(wood, 0, -1150, 316, 272, 10, 59)
    for z in (316, 370):
        m.box(wood, 0, -1157, z, 290, 14, 6)
    for x, height in ((-55, 24), (-8, 34), (40, 28)):
        m.box(wood, x, -1158, 332, 3, 6, height + 3)
        for j in range(4):
            m.box(stone, x + 16, -1158, 333 + j*height/4, 29-j*3, 4, height/4-1)
    for j in range(4):
        m.box(wood, 0, -1159, 323+2.5*j, 141+13*j, 8, 2.5)
    for side in (-1, 1):
        hall.stone_frieze(m, side*951, -1115, 54, 648, 38)
        for x in (207, 521):
            m.turned(stone, side*x, -1133, 0, [(23, 0), (23, 10), (18, 18), (16, 35)])
            m.beam(wood, (side*x, -1133, 289), (side*(x-54), -1133, 352), 10, 10)
        # Bracketed lantern arms on the two outer columns.
        m.box(wood, side*469, -1134, 292, 110, 14, 12)
        m.beam(wood, (side*521, -1134, 235), (side*450, -1134, 294), 9, 9)
        for y in (-885, -585):
            x = side*618
            hall.teahouse_post(m, x, y, 0, 343, 16, wood)
            hall.bracket(m, x, y, 344, 3)
        m.box(wood, side*618, -694, 344, 27, 754, 21)
        for y in range(-1045, -335, 44):
            m.beam(wood, (side*617, y, 365), (side*1190, y, 350), 10, 12)
        for x in (221, 663, 1105):
            m.turned(stone, side*x, -300, 0, [(22, 0), (22, 10), (19, 17), (16, 39)])
            m.beam(wood, (side*x, -300, 328), (side*x, -238, 402), 11, 11)
    for x in range(-1260, 1261, 45):
        m.beam(wood, (x, -210, 818), (x, -264, 799), 8, 11)
    m.box(wood, 0, -323, 389, 2580, 15, 19)
    m.box("wave", 0, -333, 391, 2550, 6, 13)


def _chart_table(m, hall):
    """Paired trestles, weighted sea chart, coastal soundings and compass rose."""
    wood = hall.DRY
    for side in (-1, 1):
        x = side*96
        m.box(wood, x, 0, 0, 26, 108, 9)
        m.box(wood, x, 0, 9, 16, 91, 69, hit=True)
        m.box("key", x, -46, 14, 14, 3, 57)
        m.box(wood, x, 0, 78, 32, 115, 6)
    m.box(wood, 0, 0, 23, 210, 10, 11)
    m.box(wood, 0, 0, 84, 256, 126, 10, hit=True)
    m.box("wave", 0, -64, 84, 246, 3, 8)
    m.box(hall.PAPER, 0, 0, 94, 204, 103, 1)
    for x in (-102, 102):
        m.turned(hall.PAPER, x, 55, 100, [(4, 0), (5, 4), (5, 106), (4, 110)], 12, True)
    for course, shift in (("stock", -21), ("wave", 14)):
        points = [(u, shift + 10*math.sin(u/18) + 5*math.sin(u/6), 95.3)
                  for u in range(-95, 96, 5)]
        for a, b in zip(points, points[1:]):
            m.beam(course, a, b, 2, .65)
    for x, y in ((-77, -16), (-28, -27), (21, -15), (66, 7)):
        m.turned("lacquer", x, y, 95, [(3, 0), (3, 2), (2, 5)], 8)
    for angle in range(0, 180, 45):
        with m.at(64, 34, 95, math.radians(angle)):
            m.box("stock", 0, 0, 0, 24, 1.3, .6)
    m.turned("lotus", 64, 34, 95.6, [(6, 0), (4, 3)], 12)


def _archive(m, hall):
    """A counting-house file wall with open pigeonholes and tied ledgers."""
    wood = hall.DRY
    m.box(wood, 0, 23, 0, 520, 6, 282, hit=True)
    for j in range(9):
        m.box(wood, j*64-256, 0, 0, 6, 46, 282)
    for z, gaps in ((0, (2, 5)), (46, (3,)), (92, (1, 4)), (138, (0, 7)),
                    (184, (5, 6)), (230, (1, 3, 6)), (276, tuple(range(8)))):
        m.box(wood, 0, 0, z, 520, 46, 6, hit=True)
        for j in range(8):
            if j in gaps:
                continue
            x = j*64-224
            for level, width in enumerate((46, 48, 43, 40)):
                base = z + 6 + level*7
                m.box(hall.PAPER, x, -2, base, width, 32, 6)
                m.box(hall.CLOTH, x, -2, base+6, width+1, 34, 1)
            m.box("stock", x-10, -20, z+6, 4, 3, 28)
            m.box("lacquer", x+8, -20, z+12, 11, 3, 14)


def _ancestral_offerings(m, hall):
    """Pierced apron below a graduated row of lacquer memorial tablets."""
    wood = hall.DRY
    for sign in (-1, 1):
        for y in (523, 585):
            m.box(wood, sign*115, y, 0, 13, 13, 86, hit=True)
            m.box("stock", sign*115, y, 0, 18, 18, 9)
            m.beam(wood, (sign*115, y, 43), (sign*82, y, 79), 8, 8)
        m.box(wood, 0, 554+sign*31, 19, 220, 7, 10)
        m.box("key", 0, 554+sign*31, 69, 224, 8, 14)
    m.box(wood, 0, 554, 83, 282, 97, 9, hit=True)
    for x, h in ((-72, 55), (-36, 67), (0, 80), (36, 67), (72, 55)):
        m.box("stock", x, 574, 92, 32, 21, 7)
        m.box("lacquer", x, 574, 99, 21, 9, h)
        m.box("lotus", x, 569, 107, 12, 2, h-14)
        m.box("stock", x, 574, 99+h, 24, 12, 5)
    for x in (-108, 108):
        m.turned("stock", x, 546, 92, [(11, 0), (12, 4), (5, 12), (4, 38), (13, 43), (13, 46)])
        m.turned("lacquer", x, 546, 138, [(5, 0), (5, 27), (3, 30)])
    m.turned("lotus", 0, 530, 92, [(12, 0), (12, 5), (18, 12), (16, 18), (19, 20)])
    for x in (-4, 0, 4):
        m.beam("stock", (x, 530, 112), (x*1.8, 530, 145), 1.2, 1.2)


def _guild_rooms(m):
    import build_shuangjin_landmarks as hall

    stone, wood = hall.STONE, hall.DRY
    # Finish bed and perimeter skirts overlap from -38 to +28. Stop both
    # returns outside the gate pocket. Keep both finished thresholds at zero.
    m.box(stone, 0, 0, -40, 2580, 2180, 25, hit=True)
    m.box(stone, 0, -654, -15, 2580, 872, 15, hit=True)
    m.box(stone, 0, -200, -15, 2580, 36, 15, hit=True)
    hall.teahouse_boards(m, -1289, 1289, -182, 1089, 0, 15)
    for side in (-1, 1):
        m.box(stone, side*1279, 0, -38, 22, 2180, 66)
        m.box(wood, side*1268, 0, 26, 9, 2180, 12)
        m.box(stone, side*730, -1078, -38, 1120, 24, 66)
        m.box(wood, side*730, -1066, 26, 1120, 8, 12)
        for face in (-1, 1):
            m.box(stone, side*700, -200+face*26, -38, 1180, 9, 66)
            m.box(wood, side*700, -200+face*30, 27, 1180, 7, 9)
    m.box(stone, 0, 1078, -38, 2580, 24, 66)
    m.box(wood, 0, 1066, 26, 2580, 8, 12)
    hall.interior_gate(m, 1288, 420, "key")
    for face in (-1, 1):
        m.box(wood, 0, -200+face*31, 254, 222, 13, 13)
        hall.lattice(m, 0, 267, 177, 99, 1, y=-200+face*30)
        for side in (-1, 1):
            m.box(wood, side*103, -200+face*30, 0, 14, 14, 401)

    # A continuous balcony landing, then two independent voids. The
    # ancestral screen sits in the tall well visible from the council rail.
    for left, right, front, back in (
        (-1288, 1288, -198, 40), (-1288, 1288, 808, 1088),
        (-900, 1288, 40, 398), (-900, -390, 398, 808), (390, 1288, 398, 808),
    ):
        hall.teahouse_boards(m, left, right, front, back, 420)
    with m.at(-1094, 40, 0, math.pi/2):
        hall.teahouse_grand_stair(m, 768, 420, 232)
    with m.at(-893, 424, 420, math.pi/2):
        hall.teahouse_rail(m, 0, 0, 0, 768, accent=True)
    hall.teahouse_rail(m, -1094, 33, 420, 384)
    for y in (391, 815):
        hall.teahouse_rail(m, 0, y, 420, 790, accent=True)
        m.box(wood, 0, y, 366, 820, 26, 38)
        m.box("wave", 0, y-14, 372, 744, 4, 22)
    for side in (-1, 1):
        with m.at(side*397, 603, 420, math.pi/2):
            hall.teahouse_rail(m, 0, 0, 0, 418, accent=True)
        for y in (387, 818):
            x = side*413
            hall.teahouse_post(m, x, y, 0, 404, 17, "lacquer")
            hall.bracket(m, x, y, 403, 3)
            hall.teahouse_post(m, x, y, 420, 358, 14, wood, shoe=False)
            hall.bracket(m, x, y, 778, 2)
        m.box(wood, side*413, 600, 367, 32, 440, 37)
        # Paired side lamps on pegged brackets leave the stair and aisle clear.
        m.box(wood, side*360, 387, 337, 114, 15, 12)
        m.beam(wood, (side*413, 387, 279), (side*336, 387, 337), 9, 10)
        for x in (565, 825, 1085):
            hall.teahouse_post(m, side*x, 985, 0, 404)
            hall.bracket(m, side*x, 985, 401, 2)
    for y in (-120, 172, 387, 603, 818, 1020):
        m.box(wood, 0, y, 766, 2572, 30, 34)
        m.box("key", 0, y-15, 770, 2450, 4, 16)
    for x in range(-1200, 1201, 80):
        m.box(wood, x, 445, 789, 9, 1274, 11)
    hall.dais(m, 0, 694, 0, 286, "pine")
    _ancestral_offerings(m, hall)
    hall.dais(m, 0, 970, 420, 337, "key")
    with m.at(-275, 309, 420):
        _chart_table(m, hall)
    with m.at(850, 90, 420, -math.pi/2):
        _archive(m, hall)


def _tree_pit(m):
    import build_shuangjin_connectives as c

    # The root flare uses the inherited 41 cm soil datum. Only the four
    # dressed curbs block movement. Stagger their bed and coping joints.
    m.box("SoilWrap", (0, 0, 20.5), (242, 242, 41))
    for quarter in range(4):
        with m.frame((0, 0, 0), quarter*90):
            m.block((10, 130, 27), (260, 20, 54))
            for z, height, depth, count, finish in (
                (0, 13, 20, 4, c.BED), (13, 23, 16, 5, c.PLAIN),
                (36, 6, 18, 4, c.SCROLL), (42, 12, 20, 6, c.FLAG),
            ):
                step = 260/count
                for j in range(count):
                    x = -120 + (j+.5)*step
                    m.box(finish, (x, 130, z+height/2), (step-.25, depth, height), .8)
                    if z == 13:
                        m.box(c.SCROLL, (x, 138.4, 24), (step-6, 1.2, 16), .4)
                        for sign in (-1, 1):
                            m.beam(c.PLAIN, (x+sign*16, 139, 24), (x, 139, 29), 1.4)
                            m.beam(c.PLAIN, (x+sign*16, 139, 24), (x, 139, 19), 1.4)
            for x in (-66, -18, 51, 105):
                m.tube(c.BED, [(x, 112, 40), (x+2, 111, 43), (x+2, 111, 44)], [6, 5, 3])


def _paifang(m):
    import build_shuangjin_connectives as c

    # X follows the street. Paired trestles carry a swept canopy with
    # longitudinal ridges. Below the lintel even the foot mouldings
    # stay in the two outer 20 cm strips of the catalog envelope.
    for side in (-1, 1):
        y = side*110
        for x in (-206, 206):
            m.block((x, y, 190), (36, 19, 460))
            for bottom, height, width, depth, mat in (
                (-40, 64, 76, 20, c.BED), (24, 9, 67, 20, c.PLAIN),
                (33, 53, 54, 17, c.SCROLL), (86, 10, 64, 20, c.PLAIN),
                (96, 301, 31, 16, c.WOOD), (397, 23, 48, 19, c.WOOD),
            ):
                m.box(mat, (x, y, bottom+height/2), (width, depth, height), 1.2)
            for z in (105, 122, 364, 384):
                m.box(c.COPING, (x, y, z), (34, 19, 6), .6)
            for sign in (-1, 1):
                m.beam(c.WOOD, (x, y, 330), (x+sign*69, y, 410), (11, 14))
                for j in range(3):
                    m.box(c.WOOD, (x+sign*(20+12*j), y, 389+12*j), (42+10*j, 17, 12), .8)
        m.box(c.WOOD, (0, y, 412), (554, 18, 16), 1)
        m.box(c.SCROLL, (0, y, 377), (382, 12, 34), 1)
        for x in range(-174, 175, 29):
            m.box(c.WOOD, (x, y, 377), (5, 17, 37), .4)
        m.box(c.WOOD, (0, y, 355), (389, 17, 10), .8)
        # Raised lattice crest: a battened junk with crossed oars.
        x = side*206
        m.box(c.WOOD, (x, 0, 432), (43, 240, 24), 1.2, solid=True)
        m.box(c.LIME, (x, 0, 465), (20, 206, 42), 1)
        for z in (446, 485):
            m.box(c.WOOD, (x, 0, z), (35, 232, 7), .7)
        for hand in (-1, 1):
            u = x+hand*12
            for j in range(4):
                m.box(c.WOOD, (u, 0, 452+j*2), (5, 72+j*8, 2))
            for mast, height in ((-25, 15), (-4, 22), (18, 18)):
                m.box(c.WOOD, (u, mast, 459+height/2), (4, 2, height))
                for j in range(4):
                    m.box(c.SCROLL, (u, mast+8, 461+j*height/4), (4, 14-j, height/4-1))
            for center in (-73, 73):
                for sign in (-1, 1):
                    m.beam(c.WOOD, (u, center+sign*16, 452), (u, center-sign*16, 480), 3)
        for y in (-91, -48, 0, 48, 91):
            for j in range(3):
                m.box(c.WOOD, (x, y, 494+j*9), (44+j*27, 14, 9), .8)
                m.box(c.WOOD, (x, y, 499+j*9), (19, 25+j*6, 5), .4)

    m.box(c.WOOD, (0, 0, 510), (480, 162, 16), solid=True)
    for y in (-91, -44, 44, 91):
        m.box(c.WOOD, (0, y, 497), (512, 14, 17), .8)

    def slope(x, y):
        return 517 + 34*(1-abs(y)/114)**1.7 + 15*(abs(x)/300)**6

    for side in (-1, 1):
        for j in range(20):
            a, b = j*30-300, j*30-270
            for k in range(4):
                y, v = side*k*28.5, side*(k+1)*28.5
                corners = [(a, y), (b, y), (b, v), (a, v)][::side]
                m.loft([[(u, w, slope(u, w)+z) for u, w in corners] for z in (-9, 0)], c.TILE)
            # Inset the sloping fascia ends to contain their tilted section.
            left, right = max(-298, a), min(298, b)
            m.beam(c.WOOD, (left, side*109, slope(left, 109)-14),
                   (right, side*109, slope(right, 109)-14), (12, 11))
        for x in range(-288, 289, 16):
            path = [(x, side*y, slope(x, y)) for y in (0, 28, 57, 85, 114)]
            m.tube(c.TILE, path, 5)
            m.tube(c.SCROLL, [(x, side*112, path[-1][2]), (x, side*119, path[-1][2])], 6)
    m.tube(c.TILE, [(x, 0, slope(x, 0)+5) for x in range(-295, 296, 59)], 8)
    for x in (-286, 286):
        m.tube(c.TILE, [(x, 0, 561), (x, 0, 571), (x, 0, 580)], [12, 9, 3], 12)


def build_meshes(ctx):
    m, stem = ctx["mesh"], ctx["stem"]
    if stem == OWNED_LANDMARKS[0]:
        _gatehouse(m, ctx["layout"])
    elif stem == OWNED_LANDMARKS[1]:
        _guild_rooms(m)
    elif stem == OWNED_CONNECTIVES[0]:
        _paifang(m)
    elif stem == OWNED_CONNECTIVES[1]:
        _tree_pit(m)
    else:
        return False
    return True


# Work left out on each floor, in street order. Document or personal
# effect index, then the corresponding ink, cup or floor wear plate.
_BAYS = {
    10: ((7, 2), (14, 9), (4, 18)), 11: ((12, 11), (23, 26)),
    12: ((18, 3), (7, 16)), 13: ((9, 14), (11, 6), (22, 10)),
    14: ((21, 18), (8, 30)), 15: ((3, 1), (6, 29)),
    16: ((15, 4), (24, 27)), 17: ((19, 13),), 18: ((2, 23), (13, 17)),
    19: ((17, 22), (9, 24)), 20: ((2, 20), (16, 3)),
    30: ((20, 7), (4, 10)), 31: ((16, 8), (6, 28), (12, 19)),
    32: ((11, 9), (18, 31)), 33: ((21, 12), (23, 21)),
    34: ((22, 14), (5, 25)), 35: ((19, 26),), 36: ((15, 24),),
    42: ((11, 2), (8, 16)), 43: ((10, 9), (17, 4)),
    44: ((6, 11), (12, 20)), 45: ((22, 24), (3, 8)),
    46: ((16, 22), (13, 10)), 47: ((14, 19), (6, 26), (4, 32)),
    48: ((21, 3), (8, 7)), 49: ((10, 27), (2, 17)), 50: ((1, 25),),
}


def _east_room(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    number = int(lot["id"][-3:])
    sample, wear = _BAYS[number][space["floor"]]
    if space["hasOpenFrontCounter"]:
        items = rooms.storefront(space, lot, catalog, sample-1)
        rooms.trade_lamp(lot, items)
        return items

    preset = rooms.template(space["purpose"], space["layout"])
    family = rooms.task_family(lot, space["purpose"])
    contact = rooms.contact_mark(preset, preset["items"][0], wear)
    berths = rooms.fit_bay(preset, space, lot, [contact], catalog, sample)
    return rooms.apply_task(preset, {"useVariant": rooms.stem(family, sample),
                                     "berths": berths, "additional": [contact]})


# Room-relative. The west council desk faces the chart. The east lectern
# ends before the filing wall, leaving the office approach open.
_HALLS = {
    "LM_EntranceCourt": (
        (25, -278, 70, 90, "weigh"), (26, -171, 92, -90, None),
        (41, 278, 22, -90, "scrolls"), (24, 349, 40, -90, None)),
    "LM_ReceptionHall": (
        (43, -332, 200, 0, "tribute"), (44, -265, 107, 0, None),
        (24, -321, 287, 0, None), (17, 312, 215, 0, "hospitality"),
        (14, 385, 124, 0, None), (14, 265, 124, 0, None)),
    "LM_CouncilChamber": (
        (19, -243, -89, 90, "council"), (20, -148, -89, -90, None),
        (24, -377, -86, 90, None), (19, 248, 77, -90, "chart"),
        (20, 149, 78, 90, None)),
    "LM_AdminOffices": (
        (40, 158, 95, -90, None), (23, -159, 66, 90, "scrolls"),
        (20, -154, -45, 0, None), (41, 156, -36, -90, "lamp")),
}


def _hall_room(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    items = []
    for index, (number, x, y, yaw, service) in enumerate(_HALLS[space["layout"]]):
        desk = rooms.item(f"Bay{index}", rooms.model(f"F{number}"), (x, y, 0), yaw, "Primary")
        desk["topCm"] = catalog[desk["variant"]]["spanCm"][2]
        items.append(desk)
        for j, (part, u, v) in enumerate(rooms.SERVICE.get(service, ())):
            name = "Tools" if part == "D43" else f"Service{index}_{j}"
            layer = "Functional" if part.startswith("D") else "Incidental"
            items.append(rooms.on_top(desk, name, rooms.model(part), (u, v), layer))
    return items


def build_room_specs(layout, bounds_probe=None):
    east = {f"BLD_D3_{n:03}" for n in _BAYS}
    return {s["id"]: _hall_room if s["buildingId"] == GUILD else _east_room
            for s in layout["Spaces"] if s["buildingId"] in east or s["buildingId"] == GUILD}


# Keep the original footprints on surveyed paving. The hooded counters
# already contain tiered merchandise. Their returns face the clerk.
_STALLS = {
    2: ("StampSilverReceipts S2 G2", "A2:O4,I2,C1"),
    4: ("TieVotiveContracts S4 G34 G4", "A1:O5,G5,I4"),
    6: ("CountBondedBolts S6 G6", "F2"),
    8: ("CheckCouriersPurses S8 G38 G8", "A6:O7,I8,C4"),
    10: ("GradeGuildSamples S10 G10", "A9:G6,O3,I3"),
    12: ("ParcelSeaCharts S12 G42 G4", "A13:O12,O11,G5"),
    14: ("WeighTeaCollateral S14 G14", "A18:O2,I1,C1"),
    16: ("BindExchangeLedgers S16 G34 G8", "A21:G4,I10,O3"),
    20: ("SilverSyceeBalance S3 G37 G18", "A22:O4,I11,G5"),
    21: ("SilkTariffTally S6 G20", "F12"),
    22: ("SteamClerksDumplings S25 G39", "A25:C9,M1,C1,M5"),
    23: ("CopyMaritimeCharts S32 G40 G21", "A29:O3,I4,O6"),
    24: ("NestPorcelainInStraw S10 G23", "F16"),
    25: ("MeasureCaravanSpice S11 G42 G25", "A5:G5,H4,O8"),
    26: ("CarveJadeSeals S36 G43 G26", "A10:O4,I3,I10"),
}

_SCENES = {
    18: "D3AssayGuildSyceeTray F14 A30 F15",
    19: "D3HostSilverExchangeTea P7 A1:C8,M5,O11,C1 P8",
    20: "D3DisplayMarineCharts G14 A2:O12,I10,T8 D3",
    21: "D3StrapPorcelainBales F16 A5:O13,C1,G15,C9 F17",
    22: "D3BrewEastGuildOolong P9 A6:C9,M6,C12 P10",
    23: "D3RepairCaravanChest F18 A9:I11,O14,T6,I1 D4",
    24: "D3GradeSilkTariffBolts G17 A10:C10,O15,I12 D5",
    25: "D3LogEastRimManifest F19 A13 F20",
    26: "D3SteepRimCourierTea P11 A14:C10,M7,H2 P12",
    27: "D3AirGuildClerkSashes D6 A17:T8,I14,O6 D7 P13",
    28: "D3OfferGuildShrineInk R3 A18:C11,O17,H3 R4",
}


# Uncapped seals and brushes alongside skewed paper and open parcels.
# All offsets are on the local worktop, before fitting to the street.
_COUNTERS = {
    2: (("G4", -56, 8, -6), ("O3", -5, -11, 12), ("I11", 11, 17, 0), ("G53", 53, 5, -8)),
    6: (("G54", -54, -7, 8), ("O6", -4, 18, -17), ("I7", 3, -12, 9), ("G49", 55, 4, 4)),
    10: (("G50", -46, 9, -5), ("G37", 42, 19, 12), ("O9", 29, -22, 7), ("C1", 64, -9, 0)),
    14: (("G54", 55, 8, -4), ("G37", -54, -7, 14), ("I5", 8, 20, 11), ("O1", -5, -20, -8)),
    21: (("G51", 54, 7, 13), ("G37", -55, 12, -7), ("O8", -16, -16, 4), ("I3", 8, -6, -11)),
    24: (("G52", -51, 3, 6), ("C1", 4, 16, 0), ("C9", -3, -16, 17), ("G49", 52, -12, -8)),
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    stalls = {f"STL_D3_{n:03}": {"recipe": recipe, "back_stock": stock}
              for n, (recipe, stock) in _STALLS.items()}
    for n, settings in _COUNTERS.items():
        row = stalls[f"STL_D3_{n:03}"]
        row["place_settings"] = {row["recipe"].split()[1]: settings}
    scenes = {f"SCN_D3_{n:02}": {"recipe": recipe} for n, recipe in _SCENES.items()}
    scenes["SCN_D3_18"]["place_settings"] = {
        "A30": (("O10", -25, 12, 13), ("I9", -31, -13, -8), ("C7", 26, 11, 5), ("I11", 13, -15, 0))}
    scenes["SCN_D3_25"]["place_settings"] = {
        "A13": (("O16", -50, 5, 7), ("I13", -26, -7, 6), ("G18", 9, 0, 0), ("O2", 51, 2, -13))}
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": {}}


def build_site_items(plan):
    """Suspend from the actual bracket soffits. Plan.add assigns M04."""
    exterior, interior = OWNED_LANDMARKS
    # The plaza paving has a cutout here. The survey anchor is 622 cm,
    # but the entire exposed H16 bed is on sample 32768+772. Seat only
    # the compiled instance. Assembly derives its tree root from this row.
    pit = plan.rows.get("CONN_D3_047")
    if pit is not None:
        if pit["variant"] != OWNED_CONNECTIVES[1]:
            raise ValueError("Silver Exchange tree bed requires the 09 curb")
        bed = 772 * 100 / 128
        pit["offsetCm"][2] += bed - pit["locationCm"][2]
        pit["locationCm"][2] = bed
    if exterior in plan.rows:
        court = plan.site_items(3, "GuildCourt", exterior, exterior[3:])
        for name, sign in (("West", -1), ("East", 1)):
            court(name, "Light_StreetLantern_05", (sign*428, -1134, 292))
            court(name+"Gallery", "Light_StreetLantern_02", (sign*618, -735, 344))
            court(name+"Portal", "Light_StreetLantern_01", (sign*167, -323, 389))
        bench = court("PortersBench", "Trade_Amenity_01", (-349, -1140, 0))
        court("Manifest", "Trade_Goods_04", (-37, 0, 50), 3, bench)
        court("Seal", "Trace_Personal_11", (4, -6, 50), -11, bench)
        court("Cup", "Trace_Ceramic_01", (25, 7, 50), 4, bench)
        court("PorterCrock", "Trade_Goods_09", (-467, -1140, 0))
        court("Bamboo", "Trade_Garden_06", (417, -1139, 0))
        court("Dispatch", "Trade_Freight_02", (294, -1139, 0))
    if interior in plan.rows:
        halls = plan.site_items(3, "GuildHall", interior, interior[3:], dry=True)
        halls("Ancestors", "Light_StreetLantern_01", (-321, 387, 337))
        halls("Offering", "Light_StreetLantern_05", (321, 387, 337))
        halls("Chart", "Light_StreetLantern_02", (-276, 172, 766))
        halls("Records", "Light_StreetLantern_05", (582, -120, 766))
        halls("ReceiptJars", "Trade_Goods_09", (-812, -622, 0))
        halls("TeaBales", "Trade_Freight_16", (-923, -611, 0), -8)
        halls("CourierBasket", "Trade_Goods_37", (-781, -672, 0), 21)
        halls("InkGarden", "Trade_Garden_02", (-338, -385, 0), -6)
        halls("ScrollGarden", "Trade_Garden_07", (308, -416, 0), 12)
        halls("Cinnabar", "Trade_Goods_03", (364, -405, 0))
    if "CONN_D3_103" in plan.rows:
        arch = plan.site_items(3, "ExchangeGate", "CONN_D3_103", "Conn_Paifang_07")
        arch("Port", "Light_StreetLantern_01", (-149, 91, 488.5))
        arch("Starboard", "Light_StreetLantern_05", (149, -91, 488.5))


def get_cycles_cameras():
    poses = {
        "D3_C4_SubZone_B": ((1200, -25100, 988), (2600, -24200, 828), 18/math.tan(math.radians(37.5))),
        "GuildFront": ((1240, -23100, 778), (1820, -22230, 908), 23),
        "EntranceCourt": ((1450, -22146, 770), (1715, -21606, 759), 20),
        "ReceptionHall": ((1790, -21181, 770), (1800, -20600, 866), 18),
        "CouncilChamber": ((1820, -21165, 1190), (1510, -20890, 1116), 23),
        "AdminOffices": ((2230, -20827, 1190), (2480, -21220, 1138), 22),
        "MaritimeGate": ((2560, -25820, 779), (2600, -25100, 872), 25),
        "TreeCourt": ((3890, -24385, 790), (3580, -24100, 697), 29),
    }
    return {name: dict(locationCm=eye, targetCm=target, lensMm=lens)
            for name, (eye, target, lens) in poses.items()}
