"""Z3_SilverExchange — Guildhall Promenade, Silver Exchange (HUB_D3_02) & Guild East Cross (DEC-153).

Owns 22 modular lots (BLD_D3_021..027, 030..036, 038, 042, 043, 045, 046, 056..058) + LM_PortGuildhall,
14 stalls (STL_D3_002..016 even + 020..023, 030, 031), 8 scenes (SCN_D3_18..23, 33, 34),
connectives SM_Conn_Paifang_07, SM_Conn_MasonryRetain_09, SM_Conn_CivicFocal_03,
and landmarks SM_Landmark_PortGuildhall_Ext, SM_Landmark_PortGuildhall_Int.
Wave 5 (ARCH-015): affluent guild upkeep & physical wear — burnished bullion bench center beneath dry
CONN_D3_104, crisp 8A dry-vs-wet shelter contrast against HUB_D3_02 plaza flags, swept LM_PortGuildhall
forecourt vs shaded rear/west court drip-channels, building-history shop wear, and balanced night lanterns
on relocated CONN_D3_103 & Guild East Cross (CONN_D3_105) with 0 daylight orange cast and 0 blanket grime.
Dimensions in local centimetres.
"""

from __future__ import annotations

import math

SUBZONE_ID = "silver_exchange"
OWNED_CONNECTIVES = ("SM_Conn_Paifang_07", "SM_Conn_MasonryRetain_09", "SM_Conn_CivicFocal_03")
OWNED_LANDMARKS = ("SM_Landmark_PortGuildhall_Ext", "SM_Landmark_PortGuildhall_Int")
GUILD = "LM_PortGuildhall"


def _seal_house(m):
    """A miniature archive for the guild tally. The projecting desk bears the seal kit."""
    from build_shuangjin_connectives import BED, PLAIN, SCROLL, BRASS, WOOD, SIDES, series

    m.box(BED, (0, 0, 6), (135, 140, 12), 2.2, solid=True)
    for z, w, d, h, finish in (
        (15, 127, 130, 6, PLAIN), (21, 117, 120, 6, SCROLL),
        (41, 109, 112, 34, BED), (61, 118, 120, 6, SCROLL),
        (66, 124, 126, 4, PLAIN), (72, 130, 132, 8, SCROLL),
    ):
        m.box(finish, (0, 0, z), (w, d, h), 1.1)
    m.block((0, 0, 44), (117, 120, 64))
    for side in SIDES:
        for x in (-45, -15, 15, 45):
            m.box(PLAIN, (x, side * 56, 41), (12, 5, 34), 1)
        for y in (-45, -15, 15, 45):
            m.box(PLAIN, (side * 54, y, 41), (5, 12, 34), 1)
        for u in (-30, 0, 30):
            for a, b in zip(
                ((0, 11), (8, 0), (0, -11), (-8, 0)),
                ((8, 0), (0, -11), (-8, 0), (0, 11)),
            ):
                m.beam(SCROLL, (u + a[0], side * 57, 41 + a[1]), (u + b[0], side * 57, 41 + b[1]), 2.7)
                m.beam(SCROLL, (side * 55, u + a[0], 41 + a[1]), (side * 55, u + b[0], 41 + b[1]), 2.7)

    m.box(WOOD, (0, -3, 79), (118, 120, 6), .9, solid=True)
    for side in SIDES:
        x = side * 46
        for y in (-15, 45):
            m.tube(WOOD, [(x, y, z) for z in (82, 91, 144, 151)], [5, 4.7, 4, 5], 12)
            for z in (85, 90, 143):
                m.tube(BRASS, [(x, y, z), (x, y, z + 2)], 5.1, 12)
            for z, width, depth in ((150, 14, 15), (154, 29, 11), (158, 16, 28)):
                m.box(WOOD, (x, y, z), (width, depth, 4), .55)
        for z in (95, 105, 130, 140):
            m.box(WOOD, (x, 15, z), (4, 57, 3), .45)
        for y in (-4, 5, 15, 25, 34):
            m.box(WOOD, (x, y, 117.5), (3, 2, 44), .25)
        m.block((x, 15, 121), (10, 70, 78))
        m.box(WOOD, (0, 15 + side * 39, 162), (122, 8, 6), .7)

    m.box(WOOD, (0, 45, 121), (85, 6, 78), .9, solid=True)
    for x in range(-36, 37, 9):
        m.box(SCROLL, (x, 41, 119), (8.7, 2, 72), .45)
    for y, sign in ((40, -1), (48, 1)):
        m.tube(PLAIN, [(0, y, 122), (0, y + sign * 3, 122)], 27, 40)
        for radius in (23, 25.5):
            m.tube(
                BRASS,
                [(radius * math.cos(t), y + sign * 3, 122 + radius * math.sin(t)) for t in series(0, math.tau, 48)],
                .95,
            )
        for s in SIDES:
            path = ((-14, 1), (-14, 14), (14, 14), (14, 1), (4, 1), (4, 7), (9, 7))
            for a, b in zip(path, path[1:]):
                m.beam(
                    BRASS,
                    (s * a[0], y + sign * 4, 122 + s * a[1]),
                    (s * b[0], y + sign * 4, 122 + s * b[1]),
                    2.8,
                )
            m.tube(BRASS, [(s * (8 + u), y + sign, 89 + 3 * math.sin(u * .34)) for u in series(-7, 30, 24)], 1.25)

    m.box(WOOD, (0, 15, 166), (118, 87, 5), .6, solid=True)
    for s in SIDES:
        def roof(t, y, s=s):
            return (s * 66 * t, y, 195 - 40 * t + 17 * t * t + 5 * t * (abs(y - 15) / 53) ** 3)

        for y in series(-36, 66, 13):
            m.tube(PLAIN, [roof(t, y) for t in series(0, 1, 10)], 1.45, 8)
            m.tube(SCROLL, [(s * x, y, roof(1, y)[2] - 2) for x in (63, 67)], 3.2, 12)
        for a, b in zip(series(0, 1, 8), series(0, 1, 8)[1:]):
            def profile(y, a=a, b=b):
                u, v = sorted((roof(a, y), roof(b, y)))
                return [u, v, (v[0], y, v[2] - 6), (u[0], y, u[2] - 6)]

            m.loft([profile(y) for y in series(-38, 68, 10)], SCROLL)
    m.tube(PLAIN, [(0, y, 197 + 4 * (abs(y - 15) / 51) ** 4) for y in series(-36, 66, 20)], 4, 12)
    m.eye = ((170, -290, 161), (0, 0, 105))
    m.inside = ((-65, -190, 155), (0, 12, 110))


def _gatehouse(m, layout):
    import build_shuangjin_landmarks as hall

    m.headland = True
    door, = (r for r in layout["Doors"] if r["doorId"] == GUILD + "_Door_01")
    m.entrance = layout["DoorsIndex"]["variants"][door["variant"]]
    style = hall.HALLS["PortGuildhall"]
    hall.perimeter(m, 1300, 1100, 1040, style)
    hall.hall_shell(m, 1300, 1100, 1040, style)
    m.headland = False
    wood, stone = hall.WOOD, hall.STONE
    m.box(stone, 0, -1143, -24, 330, 62, 24, hit=True)
    for sign in (-1, 1):
        m.box(stone, sign * 365, -1137, -31, 286, 74, 31, hit=True)
    m.box(wood, 0, -1150, 316, 272, 10, 59)
    for z in (316, 370):
        m.box(wood, 0, -1157, z, 290, 14, 6)
    for x, height in ((-55, 24), (-8, 34), (40, 28)):
        m.box(wood, x, -1158, 332, 3, 6, height + 3)
        for j in range(4):
            m.box(stone, x + 16, -1158, 333 + j * height / 4, 29 - j * 3, 4, height / 4 - 1)
    for j in range(4):
        m.box(wood, 0, -1159, 323 + 2.5 * j, 141 + 13 * j, 8, 2.5)
    for side in (-1, 1):
        hall.stone_frieze(m, side * 951, -1115, 54, 648, 38)
        for x in (207, 521):
            m.turned(stone, side * x, -1133, 0, [(23, 0), (23, 10), (18, 18), (16, 35)])
            m.beam(wood, (side * x, -1133, 289), (side * (x - 54), -1133, 352), 10, 10)
        m.box(wood, side * 469, -1134, 292, 110, 14, 12)
        m.beam(wood, (side * 521, -1134, 235), (side * 450, -1134, 294), 9, 9)
        for y in (-885, -585):
            x = side * 618
            hall.teahouse_post(m, x, y, 0, 343, 16, wood)
            hall.bracket(m, x, y, 344, 3)
        m.box(wood, side * 618, -694, 344, 27, 754, 21)
        for y in range(-1045, -335, 44):
            m.beam(wood, (side * 617, y, 365), (side * 1190, y, 350), 10, 12)
        for x in (221, 663, 1105):
            m.turned(stone, side * x, -300, 0, [(22, 0), (22, 10), (19, 17), (16, 39)])
            m.beam(wood, (side * x, -300, 328), (side * x, -238, 402), 11, 11)
    for x in range(-1260, 1261, 45):
        m.beam(wood, (x, -210, 818), (x, -264, 799), 8, 11)
    m.box(wood, 0, -323, 389, 2580, 15, 19)
    m.box("wave", 0, -333, 391, 2550, 6, 13)


def _chart_table(m, hall):
    """Paired trestles, weighted sea chart, coastal soundings and compass rose."""
    wood = hall.DRY
    for side in (-1, 1):
        x = side * 96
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
        points = [(u, shift + 10 * math.sin(u / 18) + 5 * math.sin(u / 6), 95.3) for u in range(-95, 96, 5)]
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
        m.box(wood, j * 64 - 256, 0, 0, 6, 46, 282)
    for z, gaps in (
        (0, (2, 5)), (46, (3,)), (92, (1, 4)), (138, (0, 7)),
        (184, (5, 6)), (230, (1, 3, 6)), (276, tuple(range(8))),
    ):
        m.box(wood, 0, 0, z, 520, 46, 6, hit=True)
        for j in range(8):
            if j in gaps:
                continue
            x = j * 64 - 224
            for level, width in enumerate((46, 48, 43, 40)):
                base = z + 6 + level * 7
                m.box(hall.PAPER, x, -2, base, width, 32, 6)
                m.box(hall.CLOTH, x, -2, base + 6, width + 1, 34, 1)
            m.box("stock", x - 10, -20, z + 6, 4, 3, 28)
            m.box("lacquer", x + 8, -20, z + 12, 11, 3, 14)


def _ancestral_offerings(m, hall):
    """Pierced apron below a graduated row of lacquer memorial tablets."""
    wood = hall.DRY
    for sign in (-1, 1):
        for y in (523, 585):
            m.box(wood, sign * 115, y, 0, 13, 13, 86, hit=True)
            m.box("stock", sign * 115, y, 0, 18, 18, 9)
            m.beam(wood, (sign * 115, y, 43), (sign * 82, y, 79), 8, 8)
        m.box(wood, 0, 554 + sign * 31, 19, 220, 7, 10)
        m.box("key", 0, 554 + sign * 31, 69, 224, 8, 14)
    m.box(wood, 0, 554, 83, 282, 97, 9, hit=True)
    for x, h in ((-72, 55), (-36, 67), (0, 80), (36, 67), (72, 55)):
        m.box("stock", x, 574, 92, 32, 21, 7)
        m.box("lacquer", x, 574, 99, 21, 9, h)
        m.box("lotus", x, 569, 107, 12, 2, h - 14)
        m.box("stock", x, 574, 99 + h, 24, 12, 5)
    for x in (-108, 108):
        m.turned("stock", x, 546, 92, [(11, 0), (12, 4), (5, 12), (4, 38), (13, 43), (13, 46)])
        m.turned("lacquer", x, 546, 138, [(5, 0), (5, 27), (3, 30)])
    m.turned("lotus", 0, 530, 92, [(12, 0), (12, 5), (18, 12), (16, 18), (19, 20)])
    for x in (-4, 0, 4):
        m.beam("stock", (x, 530, 112), (x * 1.8, 530, 145), 1.2, 1.2)


def _guild_rooms(m):
    import build_shuangjin_landmarks as hall

    stone, wood = hall.STONE, hall.DRY
    m.box(stone, 0, 0, -40, 2580, 2180, 25, hit=True)
    m.box(stone, 0, -654, -15, 2580, 872, 15, hit=True)
    m.box(stone, 0, -200, -15, 2580, 36, 15, hit=True)
    hall.teahouse_boards(m, -1289, 1289, -182, 1089, 0, 15)
    for side in (-1, 1):
        m.box(stone, side * 1279, 0, -38, 22, 2180, 66)
        m.box(wood, side * 1268, 0, 26, 9, 2180, 12)
        m.box(stone, side * 730, -1078, -38, 1120, 24, 66)
        m.box(wood, side * 730, -1066, 26, 1120, 8, 12)
        for face in (-1, 1):
            m.box(stone, side * 700, -200 + face * 26, -38, 1180, 9, 66)
            m.box(wood, side * 700, -200 + face * 30, 27, 1180, 7, 9)
    m.box(stone, 0, 1078, -38, 2580, 24, 66)
    m.box(wood, 0, 1066, 26, 2580, 8, 12)
    hall.interior_gate(m, 1288, 420, "key")
    for face in (-1, 1):
        m.box(wood, 0, -200 + face * 31, 254, 222, 13, 13)
        hall.lattice(m, 0, 267, 177, 99, 1, y=-200 + face * 30)
        for side in (-1, 1):
            m.box(wood, side * 103, -200 + face * 30, 0, 14, 14, 401)

    for left, right, front, back in (
        (-1288, 1288, -198, 40), (-1288, 1288, 808, 1088),
        (-900, 1288, 40, 398), (-900, -390, 398, 808), (390, 1288, 398, 808),
    ):
        hall.teahouse_boards(m, left, right, front, back, 420)
    with m.at(-1094, 40, 0, math.pi / 2):
        hall.teahouse_grand_stair(m, 768, 420, 232)
    with m.at(-893, 424, 420, math.pi / 2):
        hall.teahouse_rail(m, 0, 0, 0, 768, accent=True)
    hall.teahouse_rail(m, -1094, 33, 420, 384)
    for y in (391, 815):
        hall.teahouse_rail(m, 0, y, 420, 790, accent=True)
        m.box(wood, 0, y, 366, 820, 26, 38)
        m.box("wave", 0, y - 14, 372, 744, 4, 22)
    for side in (-1, 1):
        with m.at(side * 397, 603, 420, math.pi / 2):
            hall.teahouse_rail(m, 0, 0, 0, 418, accent=True)
        for y in (387, 818):
            x = side * 413
            hall.teahouse_post(m, x, y, 0, 404, 17, "lacquer")
            hall.bracket(m, x, y, 403, 3)
            hall.teahouse_post(m, x, y, 420, 358, 14, wood, shoe=False)
            hall.bracket(m, x, y, 778, 2)
        m.box(wood, side * 413, 600, 367, 32, 440, 37)
        m.box(wood, side * 360, 387, 337, 114, 15, 12)
        m.beam(wood, (side * 413, 387, 279), (side * 336, 387, 337), 9, 10)
        for x in (565, 825, 1085):
            hall.teahouse_post(m, side * x, 985, 0, 404)
            hall.bracket(m, side * x, 985, 401, 2)
    for y in (-120, 172, 387, 603, 818, 1020):
        m.box(wood, 0, y, 766, 2572, 30, 34)
        m.box("key", 0, y - 15, 770, 2450, 4, 16)
    for x in range(-1200, 1201, 80):
        m.box(wood, x, 445, 789, 9, 1274, 11)
    hall.dais(m, 0, 694, 0, 286, "pine")
    _ancestral_offerings(m, hall)
    hall.dais(m, 0, 970, 420, 337, "key")
    with m.at(-275, 309, 420):
        _chart_table(m, hall)
    with m.at(850, 90, 420, -math.pi / 2):
        _archive(m, hall)


def _tree_pit(m):
    import build_shuangjin_connectives as c

    m.box("SoilWrap", (0, 0, 20.5), (242, 242, 41))
    for quarter in range(4):
        with m.frame((0, 0, 0), quarter * 90):
            m.block((10, 130, 27), (260, 20, 54))
            for z, height, depth, count, finish in (
                (0, 13, 20, 4, c.BED), (13, 23, 16, 5, c.PLAIN),
                (36, 6, 18, 4, c.SCROLL), (42, 12, 20, 6, c.FLAG),
            ):
                step = 260 / count
                for j in range(count):
                    x = -120 + (j + .5) * step
                    m.box(finish, (x, 130, z + height / 2), (step - .25, depth, height), .8)
                    if z == 13:
                        m.box(c.SCROLL, (x, 138.4, 24), (step - 6, 1.2, 16), .4)
                        for sign in (-1, 1):
                            m.beam(c.PLAIN, (x + sign * 16, 139, 24), (x, 139, 29), 1.4)
                            m.beam(c.PLAIN, (x + sign * 16, 139, 24), (x, 139, 19), 1.4)
            for x in (-66, -18, 51, 105):
                m.tube(c.BED, [(x, 112, 40), (x + 2, 111, 43), (x + 2, 111, 44)], [6, 5, 3])


def _paifang(m):
    import build_shuangjin_connectives as c

    for side in (-1, 1):
        y = side * 110
        for x in (-206, 206):
            m.block((x, y, 190), (36, 19, 460))
            for bottom, height, width, depth, mat in (
                (-40, 64, 76, 20, c.BED), (24, 9, 67, 20, c.PLAIN),
                (33, 53, 54, 17, c.SCROLL), (86, 10, 64, 20, c.PLAIN),
                (96, 301, 31, 16, c.WOOD), (397, 23, 48, 19, c.WOOD),
            ):
                m.box(mat, (x, y, bottom + height / 2), (width, depth, height), 1.2)
            for z in (105, 122, 364, 384):
                m.box(c.COPING, (x, y, z), (34, 19, 6), .6)
            for sign in (-1, 1):
                m.beam(c.WOOD, (x, y, 330), (x + sign * 69, y, 410), (11, 14))
                for j in range(3):
                    m.box(c.WOOD, (x + sign * (20 + 12 * j), y, 389 + 12 * j), (42 + 10 * j, 17, 12), .8)
        m.box(c.WOOD, (0, y, 412), (554, 18, 16), 1)
        m.box(c.SCROLL, (0, y, 377), (382, 12, 34), 1)
        for x in range(-174, 175, 29):
            m.box(c.WOOD, (x, y, 377), (5, 17, 37), .4)
        m.box(c.WOOD, (0, y, 355), (389, 17, 10), .8)
        x = side * 206
        m.box(c.WOOD, (x, 0, 432), (43, 240, 24), 1.2, solid=True)
        m.box(c.LIME, (x, 0, 465), (20, 206, 42), 1)
        for z in (446, 485):
            m.box(c.WOOD, (x, 0, z), (35, 232, 7), .7)
        for hand in (-1, 1):
            u = x + hand * 12
            for j in range(4):
                m.box(c.WOOD, (u, 0, 452 + j * 2), (5, 72 + j * 8, 2))
            for mast, height in ((-25, 15), (-4, 22), (18, 18)):
                m.box(c.WOOD, (u, mast, 459 + height / 2), (4, 2, height))
                for j in range(4):
                    m.box(c.SCROLL, (u, mast + 8, 461 + j * height / 4), (4, 14 - j, height / 4 - 1))
            for center in (-73, 73):
                for sign in (-1, 1):
                    m.beam(c.WOOD, (u, center + sign * 16, 452), (u, center - sign * 16, 480), 3)
        for y in (-91, -48, 0, 48, 91):
            for j in range(3):
                m.box(c.WOOD, (x, y, 494 + j * 9), (44 + j * 27, 14, 9), .8)
                m.box(c.WOOD, (x, y, 499 + j * 9), (19, 25 + j * 6, 5), .4)

    m.box(c.WOOD, (0, 0, 510), (480, 162, 16), solid=True)
    for y in (-91, -44, 44, 91):
        m.box(c.WOOD, (0, y, 497), (512, 14, 17), .8)

    def slope(x, y):
        return 517 + 34 * (1 - abs(y) / 114) ** 1.7 + 15 * (abs(x) / 300) ** 6

    for side in (-1, 1):
        for j in range(20):
            a, b = j * 30 - 300, j * 30 - 270
            for k in range(4):
                y, v = side * k * 28.5, side * (k + 1) * 28.5
                corners = [(a, y), (b, y), (b, v), (a, v)][::side]
                m.loft([[(u, w, slope(u, w) + z) for u, w in corners] for z in (-9, 0)], c.TILE)
            left, right = max(-298, a), min(298, b)
            m.beam(
                c.WOOD,
                (left, side * 109, slope(left, 109) - 14),
                (right, side * 109, slope(right, 109) - 14),
                (12, 11),
            )
        for x in range(-288, 289, 16):
            path = [(x, side * y, slope(x, y)) for y in (0, 28, 57, 85, 114)]
            m.tube(c.TILE, path, 5)
            m.tube(c.SCROLL, [(x, side * 112, path[-1][2]), (x, side * 119, path[-1][2])], 6)
    m.tube(c.TILE, [(x, 0, slope(x, 0) + 5) for x in range(-295, 296, 59)], 8)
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
    elif stem == OWNED_CONNECTIVES[2]:
        from regions.shuangjin.d3._shared import align_timber_wrap_uvs

        _seal_house(m)
        align_timber_wrap_uvs(m)
    else:
        return False
    return True


_DESKS = {
    21: ("guest",),
    22: ("watch", "stock", "clerk"),
    23: ("tea",),
    24: ("supper", "tally"),
    25: ("tea", "freight"),
    26: ("supper", "weigh"),
    27: ("scrolls", "chart"),
    38: ("clerk", "chart"),
}

_BAYS = {
    30: ((20, 7), (4, 10)),
    31: ((16, 8), (6, 28), (12, 19)),
    32: ((11, 9), (18, 31)),
    33: ((21, 12), (23, 21)),
    34: ((22, 14), (5, 32)),
    35: ((19, 26),),
    36: ((15, 24),),
    42: ((11, 28), (8, 18)),
    43: ((10, 9), (17, 4)),
    45: ((22, 24), (3, 8)),
    46: ((16, 22), (13, 10)),
    56: ((12, 5), (19, 14)),
    57: ((16, 8), (7, 21)),
    58: ((14, 12), (20, 18)),
}

# Bespoke ground-floor Wave 3/4 Craft & Micro-Detail interiors for the 6 open/changed Z3 shops:
# (id, code, x, y, yaw, layer, ((child_id, child_code, u, v, child_layer), ...))
# Every layout preserves the >=200 cm central aisle (X not in (-100, 100)),
# door/stair exclusions, inward-facing cabinetry on all 4 walls (D3-C-007 & D3-C-008),
# dark-walnut-matched wear, TradeLamp soffit bearing, and floor_fixture clearance.
_CRAFT_GROUND_ROOMS = {
    # BLD_D3_038 (WorkingDoor, DockWorkroom, CourierPost — converted from Bedroom; 0 Bedroom props).
    # yaw=92: local +X = South (spare courier boxes), local -X = North (open front corner toward Promenade).
    "BLD_D3_038_Sp_01": (
        ("F0", "F31", 186, -98, -90, "Primary", (
            ("MailPouchA", "T4", -42, -8, "Incidental"),
            ("MailPouchB", "T8", 40, -10, "Incidental"),
            ("RouteLedger", "B19", -2, 8, "Incidental"),
            ("TwineDish", "P16", -48, 22, "Incidental"),
            ("DeskLamp", "D1", 46, 20, "Functional"),
            ("DeskWear", "W6", -2, -22, "Incidental"),
        )),
        ("F1", "F32", 136, 18, 90, "Primary", ()),
        ("F3", "F28", 210, 102, -90, "Primary", ()),
        ("F2", "F33", 188, 272, -90, "Primary", (
            ("CourierDocket", "B16", -54, 4, "Incidental"),
            ("SealClasp", "P9", -4, -14, "Incidental"),
            ("ParcelBasket", "D26", 46, 0, "Functional"),
        )),
        ("F4", "F35", -214, 182, 90, "Primary", (
            ("RouteScrolls", "D22", -22, 0, "Functional"),
            ("WrappedMail", "T12", 36, 0, "Incidental"),
        )),
        ("F5", "F12", -154, 294, 90, "Primary", ()),
        ("Stock", "D31", -146, 152, 0, "Functional", ()),
        ("FloorWear", "W21", 136, 150, 0, "Incidental", ()),
    ),
    # BLD_D3_042 (OpenStorefront, AdminOffice, BrokerOffice — converted from Kitchen).
    # Maritime shipping broker: abacus, spread freight manifests, ceramic sample bowls, ledger wall.
    "BLD_D3_042_Sp_01": (
        ("Counter", "F29", 186, -238, 0, "Primary", (
            ("Abacus", "D29", -28, 0, "Functional"),
            ("Manifest", "B11", 24, -4, "Incidental"),
            ("SampleBowlA", "C1", 48, 12, "Incidental"),
            ("SampleBowlB", "C9", 48, -12, "Incidental"),
        )),
        ("Shelves", "F16", 342, -234, 180, "Primary", ()),
        ("Return", "F35", 132, -138, -90, "Primary", (
            ("ScrollRack", "D22", -20, 0, "Functional"),
            ("CharterRollA", "B2", 32, -8, "Incidental"),
            ("CharterRollB", "B22", 34, 9, "Incidental"),
        )),
        ("BrokerDesk", "F19", 274, 52, 0, "Primary", (
            ("DeskAbacus", "D29", -44, -14, "Functional"),
            ("FreightSheet", "B15", -6, 18, "Incidental"),
            ("BrokerInk", "D23", 44, -14, "Functional"),
            ("BrokerSeal", "P5", 46, 20, "Incidental"),
            ("DeskCup", "C17", -52, 22, "Incidental"),
            ("DeskWear", "W28", 0, -24, "Incidental"),
        )),
        ("Stool0", "F20", 224, -26, 0, "Primary", ()),
        ("Stool1", "F20", 324, -26, 0, "Primary", ()),
        ("LedgerWall", "F22", 224, 278, 0, "Primary", ()),
        ("SampleChest", "F33", 368, 198, -90, "Primary", (
            ("SampleBasket", "D26", -50, 0, "Functional"),
            ("TariffBook", "B4", 54, 4, "Incidental"),
        )),
        ("WorkBench", "F37", -158, 22, 90, "Primary", (
            ("TradeTools", "D23", -42, -14, "Functional"),
            ("Work", "B19", 34, 20, "Incidental"),
            ("TeaTray", "D17", 42, -18, "Functional"),
            ("Wear", "W14", -34, 22, "Incidental"),
        )),
        ("WestArchive", "F40", -284, 278, 0, "Primary", ()),
        ("CargoBarrel", "D31", -154, 266, 0, "Functional", ()),
        ("FloorWear", "W6", 296, 198, 0, "Incidental", ()),
    ),
    # BLD_D3_046 (OpenStorefront, AdminOffice, BrokerOffice — converted from FamilyLiving).
    # Narrow PartyShophouse brokerage: stocked front-to-rear along east & rear-west bays.
    "BLD_D3_046_Sp_01": (
        ("Counter", "R27", 186, -304, 0, "Primary", (
            ("Abacus", "D29", -28, 0, "Functional"),
            ("Manifest", "B19", 21, -4, "Incidental"),
            ("SampleBowl", "C9", 50, 8, "Incidental"),
        )),
        ("Shelves", "F22", 220, -196, -90, "Primary", ()),
        ("Return", "F23", 224, -44, -90, "Primary", (
            ("ScrollRack", "D22", -20, 0, "Functional"),
            ("CharterRoll", "B22", 34, -7, "Incidental"),
            ("SealBox", "P1", 34, 10, "Incidental"),
        )),
        ("BrokerDesk", "F19", 206, 102, -90, "Primary", (
            ("InkSet", "D23", -42, -14, "Functional"),
            ("OpenLedger", "B15", 8, 12, "Incidental"),
            ("DeskScale", "D28", 38, -22, "Functional"),
            ("DeskCup", "C1", -48, 22, "Incidental"),
            ("DeskWear", "W28", 50, 22, "Incidental"),
        )),
        ("Stool0", "F20", 132, 102, 90, "Primary", ()),
        ("ArchiveChest", "F39", 198, 282, -90, "Primary", (
            ("BoundLedgerA", "B16", -68, 0, "Incidental"),
            ("SampleWrap", "T4", 23, 0, "Incidental"),
            ("BoundLedgerB", "B12", 68, 0, "Incidental"),
        )),
        ("WorkBench", "F31", -206, -198, 90, "Primary", (
            ("TradeTools", "D29", -40, 12, "Functional"),
            ("Work", "B11", 40, -20, "Incidental"),
            ("SampleCloth", "T4", 40, 18, "Incidental"),
            ("Wear", "W8", -34, -22, "Incidental"),
        )),
        ("PackingSeat", "A5", -135, -197, 90, "Primary", ()),
        ("LoomBands", "W48", 30, 33, 0, "Incidental", ()),
        ("RearShelf", "R33", -178, 348, 0, "Primary", ()),
        ("FloorWear", "W6", 132, 272, 0, "Incidental", ()),
    ),
    # BLD_D3_056 (OpenStorefront, MerchantShop, AssayRoom — Guild East Cross west infill).
    # yaw=90: local +X = South (open daylight display counter), local -X = North (iron-bound bullion strongbox alcove).
    "BLD_D3_056_Sp_01": (
        ("Counter", "F29", 188, -238, 0, "Primary", (
            ("AssayScale", "D28", -22, 0, "Functional"),
            ("PurityLedger", "B23", 36, -6, "Incidental"),
            ("TouchBowl", "C9", 36, 14, "Incidental"),
        )),
        ("TellerScreen", "F30", 342, -236, 0, "Primary", ()),
        ("Return", "F23", 132, -142, -90, "Primary", (
            ("AssayInk", "D23", -24, 0, "Functional"),
            ("PurityBook", "B4", 26, -8, "Incidental"),
            ("WeightCase", "P1", 28, 10, "Incidental"),
        )),
        ("Shelves", "F22", 388, -110, -90, "Primary", ()),
        ("VaultRack", "F28", 388, 60, -90, "Primary", ()),
        ("AssayTable", "F25", 232, 168, 0, "Primary", (
            ("MainBalance", "D28", -36, 18, "Functional"),
            ("StrongCoffer", "D30", 46, 14, "Functional"),
            ("AssayRegister", "B15", -14, -16, "Incidental"),
            ("AssayWeightBox", "P9", -56, -16, "Incidental"),
            ("CrucibleBowl", "C1", 56, -22, "Incidental"),
            ("DeskWear", "W28", 24, -20, "Incidental"),
        )),
        ("Stool0", "F26", 184, 86, 0, "Primary", ()),
        ("Stool1", "F26", 282, 86, 0, "Primary", ()),
        ("RearConsole", "F41", 240, 282, 0, "Primary", (
            ("AssayScrolls", "D22", -20, 0, "Functional"),
            ("BoundRegisterA", "B1", 30, -8, "Incidental"),
            ("BoundRegisterB", "B16", 32, 10, "Incidental"),
        )),
        ("Strongbox", "F27", -322, 258, 0, "Primary", (
            ("VaultCoffer", "D30", -48, 0, "Functional"),
            ("VaultDocket", "B12", 48, 0, "Incidental"),
        )),
        ("WorkBench", "F31", -158, 72, 90, "Primary", (
            ("TradeTools", "D23", -42, -14, "Functional"),
            ("Work", "B19", 34, 18, "Incidental"),
            ("Abacus", "D29", 38, -18, "Functional"),
            ("Wear", "W30", -34, 22, "Incidental"),
        )),
        ("NorthRack", "F40", -134, 238, -90, "Primary", ()),
        ("FloorWear", "W14", 218, -142, 0, "Incidental", ()),
    ),
    # BLD_D3_057 (WorkingDoor, Archive, Notary — Guild East Cross east infill opposite BLD_D3_056).
    # yaw=270: local +X = North (lattice reading bench), local -X = South (archive console & filing desk).
    "BLD_D3_057_Sp_01": (
        ("F0", "F37", 190, -44, 0, "Primary", (
            ("CharterScrollA", "B2", -48, 22, "Incidental"),
            ("CharterScrollB", "B22", -48, 6, "Incidental"),
            ("NotaryInk", "D23", 44, 14, "Functional"),
            ("DeedRegister", "B15", -4, 16, "Incidental"),
            ("WaxTaper", "D45", 50, -18, "Functional"),
            ("NotarySealBox", "P9", 18, -22, "Incidental"),
            ("WitnessBook", "B4", -54, -22, "Incidental"),
            ("DeskWear", "W28", -18, -22, "Incidental"),
        )),
        ("F1", "F38", 190, 44, 180, "Primary", ()),
        ("WitnessSeat", "F20", 308, -44, -90, "Primary", ()),
        ("NorthBench", "F41", 412, -24, -90, "Primary", (
            ("NorthScrolls", "D22", -20, 0, "Functional"),
            ("CharterDossier", "B16", 32, 0, "Incidental"),
        )),
        ("F3", "F40", 224, 286, 0, "Primary", ()),
        ("WitnessShelf", "F22", 368, 286, 0, "Primary", ()),
        ("F2", "F39", 386, 134, -90, "Primary", (
            ("Reserve", "B16", -68, 4, "Incidental"),
            ("DeedWrap", "T8", -23, 0, "Incidental"),
            ("Pending", "B12", 68, -4, "Incidental"),
        )),
        ("SouthConsole", "F23", -168, -24, 90, "Primary", (
            ("SouthScrolls", "D22", -20, 0, "Functional"),
            ("WitnessLedger", "B8", 32, -7, "Incidental"),
            ("SealCase", "P1", 32, 10, "Incidental"),
        )),
        ("SouthDesk", "F19", -168, 162, 90, "Primary", (
            ("CopyLedger", "B11", -34, 12, "Incidental"),
            ("NotaryTea", "D17", 40, -14, "Functional"),
            ("WaxCandle", "D45", -46, -18, "Functional"),
            ("TeaRing", "W1", 36, 20, "Incidental"),
        )),
        ("SouthShelf", "F40", -322, 286, 0, "Primary", ()),
        ("Stock", "D42", -136, 286, 0, "Functional", ()),
        ("FloorWear", "W6", 286, 152, 0, "Incidental", ()),
    ),
    # BLD_D3_058 (OpenStorefront, AdminOffice, BrokerOffice — south Guild East Cross east infill).
    # Coastal freight & silk-sample brokerage: stocked silk-bolt shelves, coastal route ledger, tally desk.
    "BLD_D3_058_Sp_01": (
        ("Counter", "F29", 186, -238, 0, "Primary", (
            ("RouteLedger", "B19", -20, -4, "Incidental"),
            ("Abacus", "D29", 28, 0, "Functional"),
            ("BrokerCup", "C1", -50, 12, "Incidental"),
        )),
        ("Shelves", "F34", 342, -234, 180, "Primary", ()),
        ("Return", "F41", 132, -138, -90, "Primary", (
            ("SilkSample", "T4", -32, 0, "Incidental"),
            ("FreightSlip", "B23", 14, 2, "Incidental"),
            ("TallyCase", "P5", 48, -6, "Incidental"),
        )),
        ("RouteDesk", "F37", 324, 96, -90, "Primary", (
            ("DeskAbacus", "D29", -44, -14, "Functional"),
            ("RouteBook", "B15", -6, 18, "Incidental"),
            ("InkSet", "D23", 44, -14, "Functional"),
            ("CordDish", "P12", 46, 20, "Incidental"),
            ("TeaCup", "C9", -50, 22, "Incidental"),
            ("DeskWear", "W6", 2, -22, "Incidental"),
        )),
        ("Stool0", "F38", 224, 96, 90, "Primary", ()),
        ("CargoRack", "F28", 388, -80, -90, "Primary", ()),
        ("SampleChest", "F33", 258, 260, 0, "Primary", (
            ("SilkWrap", "T12", -63, 0, "Incidental"),
            ("StrongCoffer", "D30", 63, 0, "Functional"),
        )),
        ("WorkBench", "F25", -158, 128, 90, "Primary", (
            ("TradeTools", "D26", -44, 0, "Functional"),
            ("Work", "B12", 48, -22, "Incidental"),
            ("LinenSample", "T2", 40, 18, "Incidental"),
            ("Wear", "W28", 8, -22, "Incidental"),
        )),
        ("WestRack", "F22", -316, 278, 0, "Primary", ()),
        ("FloorWear", "W21", 246, -78, 0, "Incidental", ()),
    ),
}

_HALLS = {
    "LM_EntranceCourt": (
        (25, -278, 70, 90, "weigh"), (26, -171, 92, -90, None),
        (41, 278, 22, -90, "scrolls"), (24, 349, 40, -90, None),
    ),
    "LM_ReceptionHall": (
        (43, -332, 200, 0, "tribute"), (44, -265, 107, 0, None),
        (24, -321, 287, 0, None), (17, 312, 215, 0, "hospitality"),
        (14, 385, 124, 0, None), (14, 265, 124, 0, None),
    ),
    "LM_CouncilChamber": (
        (19, -243, -89, 90, "council"), (20, -148, -89, -90, None),
        (24, -377, -86, 90, None), (19, 248, 77, -90, "chart"),
        (20, 149, 78, 90, None),
    ),
    "LM_AdminOffices": (
        (40, 158, 95, -90, None), (23, -159, 66, 90, "scrolls"),
        (20, -154, -45, 0, None), (41, 156, -36, -90, "lamp"),
    ),
}


from regions.shuangjin.d3._shared import bay_room as _shared_bay_room, desk_room as _shared_desk_room


def _desk_room(space, lot, catalog):
    return _shared_desk_room(_DESKS, space, lot, catalog)


def _bay_room(space, lot, catalog):
    return _shared_bay_room(_BAYS, space, lot, catalog)


def _craft_ground_room(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    items = []
    for name, code, x, y, yaw, layer, children in _CRAFT_GROUND_ROOMS[space["id"]]:
        variant = rooms.model(code)
        obj = rooms.item(name, variant, (x, y, 0), yaw, layer)
        if children:
            obj["topCm"] = catalog[variant]["spanCm"][2]
        items.append(obj)
        for child_name, child_code, u, v, child_layer in children:
            items.append(rooms.on_top(obj, child_name, rooms.model(child_code), (u, v), child_layer))
    if space["hasOpenFrontCounter"]:
        rooms.trade_lamp(lot, items)
    return items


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
    desk_lots = {f"BLD_D3_{n:03}" for n in _DESKS}
    bay_lots = {f"BLD_D3_{n:03}" for n in _BAYS}
    specs = {}
    for s in layout["Spaces"]:
        bid = s["buildingId"]
        if s["id"] in _CRAFT_GROUND_ROOMS:
            specs[s["id"]] = _craft_ground_room
        elif bid == GUILD:
            specs[s["id"]] = _hall_room
        elif bid in desk_lots:
            specs[s["id"]] = _desk_room
        elif bid in bay_lots:
            specs[s["id"]] = _bay_room
    return specs


_STALLS = {
    2: ("StampSilverReceipts S2 G2", "A2:O4,I1,C1"),
    4: ("TieVotiveContracts S4 G34 G4", "A1:O5,G5,I4"),
    6: ("CountBondedBolts S6 G6", "F2"),
    8: ("CheckCouriersPurses S8 G38 G8", "A6:O19,I8,C4"),
    10: ("GradeGuildSamples S10 G10", "A9:G6,O3,I5"),
    12: ("ParcelSeaCharts S12 G42 G4", "A13:O12,O19,G5"),
    14: ("WeighTeaCollateral S14 G14", "A18:O2,I1,C1"),
    16: ("BindExchangeLedgers S16 G34 G8", "A21:G4,I12,O3"),
    20: ("SilverSyceeBalance S3 G37 G18", "A22:O4,I9,G5"),
    21: ("SilkTariffTally S6 G20", "F12"),
    22: ("SteamClerksDumplings S25 G39", "A25:C9,M1,C1,M5"),
    23: ("CopyMaritimeCharts S32 G40 G21", "A29:O3,I4,O22"),
    30: ("WeighAssaySilverLots S30 G20", "A25:O10,I9,C9"),
    31: ("BindFreightBrokerManifests S31 G34 G18", "A25:O12,I16,T4"),
}

_COUNTERS = {
    2: (("G4", -56, 8, -6), ("O3", -5, -11, 12), ("I9", 14, 17, -7), ("G17", 54, 5, -8)),
    6: (("G13", -54, -7, 8), ("O22", -4, 18, -17), ("I5", 3, -12, 9), ("G24", 55, 4, 4)),
    10: (("G18", -46, 9, -5), ("G37", 42, 19, 12), ("O9", 29, -22, 7), ("C1", 64, -9, 0)),
    14: (("G7", 55, 8, -4), ("G37", -54, -7, 14), ("I5", 8, 20, 11), ("O1", -5, -20, -8)),
    21: (("G18", 54, 7, 13), ("G37", -55, 12, -7), ("O8", -16, -16, 4), ("I12", 8, -6, -11)),
    30: (("G4", -52, 6, -7), ("O10", -4, -14, 11), ("I9", 14, 16, -6), ("G17", 54, 8, -5), ("C1", 52, -16, 0)),
}

_SCENES = {
    18: "D3AssayGuildSyceeTray F14 A30 F15",
    19: "D3HostSilverExchangeTea P7 A1:C8,M5,O11,C1 P8",
    20: "D3DisplayMarineCharts G14 A2:O12,I12,T8 D3",
    21: "D3StrapPorcelainBales F16 A5:O13,C1,G15,C9 F17",
    22: "D3BrewEastGuildOolong P9 A6:C9,M6,C12 P10",
    23: "D3RepairCaravanChest F18 A9:I9,O14,T6,I1 D4",
    33: "D3InspectExchangeGateBills F18 A26 F15",
    34: "D3SealEastCrossCharters F19 A13 F18",
}

_SCENE_SETTINGS = {
    "SCN_D3_18": {"A30": (("O10", -25, 12, 13), ("I9", -31, -13, -8), ("C7", 26, 11, 5), ("I16", 13, -15, 7))},
    "SCN_D3_33": {"A26": (("G4", -16, 10, -6), ("O3", 26, -10, 9), ("I5", 28, 14, -4), ("C4", -36, -20, 0))},
    "SCN_D3_34": {"A13": (("O22", -50, 2, -8), ("O19", -6, 0, 6), ("I1", 26, 4, -5), ("O4", 52, -4, 10), ("C1", 32, -12, 0))},
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z3_SilverExchange stall and outdoor scene recipes (14 stalls, 8 scenes)."""
    stalls = {
        f"STL_D3_{n:03}": {"recipe": recipe, "back_stock": stock}
        for n, (recipe, stock) in _STALLS.items()
    }
    for n, settings in _COUNTERS.items():
        row = stalls[f"STL_D3_{n:03}"]
        row["place_settings"] = {row["recipe"].split()[1]: settings}
    scenes = {f"SCN_D3_{n:02}": {"recipe": recipe} for n, recipe in _SCENES.items()}
    for sid, settings in _SCENE_SETTINGS.items():
        scenes[sid]["place_settings"] = settings
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": {}}


def apply_guild_seal_site_items(plan):
    if "CONN_D3_051" in plan.rows:
        row = plan.rows["CONN_D3_051"]
        delta = 603 - row["locationCm"][2]
        row["locationCm"] = [*row["locationCm"][:2], 603]
        row["offsetCm"][2] += delta
        desk = plan.site_items(3, "GuildSeal", "CONN_D3_051", "Conn_CivicFocal_03")
        desk("Deed", "Trace_Document_03", (-21, -34, 82), -7)
        desk("Stamp", "Trace_Document_04", (15, -28, 82), 12)
        desk("Cup", "Trace_Ceramic_01", (36, -44, 82))
        desk("Roll", "Trace_Document_02", (-6, 12, 82), 6)


def apply_exchange_site_items(plan):
    exterior, interior = OWNED_LANDMARKS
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
            court(name, "Light_StreetLantern_05", (sign * 428, -1134, 292))
            court(name + "Gallery", "Light_StreetLantern_02", (sign * 618, -735, 344))
            court(name + "Portal", "Light_StreetLantern_01", (sign * 167, -323, 389))
        bench = court("PortersBench", "Trade_Amenity_01", (-349, -1140, 0))
        court("Manifest", "Trade_Goods_04", (-37, 0, 50), 3, bench)
        court("Seal", "Trace_Personal_09", (4, -6, 50), -11, bench)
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


def apply_silver_exchange_craft_site_items(plan):
    """Wave 3/4 Craft & Micro-Detail hooks: CONN_D3_103 lanterns, CONN_D3_104 bullion study,
    LM_PortGuildhall forecourt & GuildSeal micro-detail, and East Cross storefront plaques."""
    if "CONN_D3_103" in plan.rows:
        arch = plan.site_items(3, "ExchangeGate", "CONN_D3_103", "Conn_Paifang_07")
        arch("PortSouth", "Light_StreetLantern_05", (149, 91, 488.5))
        arch("StarboardNorth", "Light_StreetLantern_01", (-149, -91, 488.5))

    if "CONN_D3_104" in plan.rows:
        # Paving beneath CONN_D3_104 center [3400, -23200, 602] sits at world Z=606.84 cm (dZ=+4.84 cm).
        # Int_Furniture_25 (height 78 cm) puts the dry bullion-weighing tabletop at world Z=684.84 cm (~685 cm study target).
        dry_floor = plan.site_items(3, "BullionArcade", "CONN_D3_104", "Conn_MarketArcade_11", "Street_D3", dry=True)
        table = dry_floor("Table", "Int_Furniture_25", (0, 0, 4.84), -90)
        dry_floor("Scale", "Int_Decor_28", (-4, 16, 78), 4, table)
        dry_floor("Touchstone", "Int_Decor_23", (-48, -14, 78), -8, table)
        dry_floor("DeedScroll", "Trace_Document_19", (34, -15, 78), 7, table)
        dry_floor("WeightTray", "Trace_Personal_18", (-2, -10, 78), -3, table)
        dry_floor("CharterRoll", "Trace_Document_22", (49, 23, 78), -12, table)
        dry_floor("CashStringsA", "Trace_Personal_16", (-56, 24, 78), 12, table)
        dry_floor("CashStringsB", "Trace_Personal_09", (64, -18, 78), -14, table)
        # Wave 5: rubbed dark-timber bench center patina (ContactClamp tile 4) beneath brass scale & hand zone.
        dry_floor("DeskWear", "Trace_Wear_28", (-2, -28, 78), 0, table)

        # Assayer's stool offset slightly north; heavier iron-banded bullion strongbox + wicker hamper
        # wedged by north column shoe while keeping the entire south bay (+Y) unobstructed for walking brokers.
        dry_floor("Stool", "Int_Furniture_26", (86, -18, 4.84), -82)
        strongbox = dry_floor("Strongbox", "Trade_Freight_18", (162, -196, 4.84), 11)
        dry_floor("StrongboxLedger", "Trace_Document_04", (-18, 4, 55), -9, strongbox)
        dry_floor("StrongboxSeal", "Trace_Personal_05", (22, -6, 55), -16, strongbox)
        dry_floor("SampleHamper", "Trade_Goods_17", (94, -196, 4.84), -14)

        # Built-in arcade counter (+Y, Z=91), bench (-Y, Z=48), and balanced sheltered overhead lanterns (Z=350 soffit).
        arcade = plan.site_items(3, "BullionArcade", "CONN_D3_104", "Conn_MarketArcade_11", dry=True)
        arcade("LedgerTray", "Trade_Goods_04", (-145, 200, 91.0), -6)
        arcade("TeaCup", "Trace_Ceramic_01", (-98, 194, 91.0), 0)
        arcade("CashRolls", "Trade_Goods_18", (-215, 200, 91.0), 5)
        arcade("CourierWrap", "Trace_Textile_08", (-172, -200, 48.0), 8)
        arcade("BenchLedger", "Trace_Document_16", (-120, -198, 48.0), -11)
        arcade("NorthLantern", "Light_StreetLantern_05", (0, -200, 350.0))
        arcade("SouthLantern", "Light_StreetLantern_01", (0, 200, 350.0))

    # LM_PortGuildhall forecourt micro-detail (interrupted charter roll on PortersBench & manifest/wrap atop Dispatch chest).
    if OWNED_LANDMARKS[0] in plan.rows:
        court = plan.site_items(3, "GuildCourt", OWNED_LANDMARKS[0], OWNED_LANDMARKS[0][3:])
        if "GuildCourt_PortersBench" in plan.rows:
            court("CharterRoll", "Trace_Document_22", (52, -2, 50), -8, plan.rows["GuildCourt_PortersBench"])
        if "GuildCourt_Dispatch" in plan.rows:
            dispatch = plan.rows["GuildCourt_Dispatch"]
            court("DispatchLedger", "Trace_Document_04", (-18, -4, 55), 7, dispatch)
            court("DispatchWrap", "Trace_Textile_04", (18, 2, 55), -9, dispatch)

    # GuildSeal (CONN_D3_051) brass-clasped seal case beside deed & stamp.
    if "CONN_D3_051" in plan.rows:
        desk = plan.site_items(3, "GuildSeal", "CONN_D3_051", "Conn_CivicFocal_03")
        desk("SealCase", "Trace_Personal_05", (26, 8, 82), -14)

    # Guild East Cross & Promenade open-storefront eave plaques & warm threshold lanterns (z=311 soffit bearing).
    for front_id, sf_variant, prefix, sign_model, lamp_model in (
        ("BLD_D3_042_Front", "Storefront_ArcadeBay_01", "BrokerEast", "Trade_Sign_12", "Light_StreetLantern_01"),
        ("BLD_D3_046_Front", "Storefront_ArcadeBay_01", "BrokerPromenade", "Trade_Sign_12", "Light_StreetLantern_05"),
        ("BLD_D3_056_Front", "Storefront_FoldedShutter_01", "AssayHouse", "Trade_Sign_17", "Light_StreetLantern_05"),
        ("BLD_D3_058_Front", "Storefront_ArcadeBay_01", "SilkBroker", "Trade_Sign_07", "Light_StreetLantern_01"),
    ):
        if front_id in plan.rows:
            front = plan.site_items(3, prefix, front_id, sf_variant, dry=True)
            front("Sign", sign_model, (42, 8, 311.0), 0)
            front("EaveLamp", lamp_model, (-85, 8, 311.0), 0)


def apply_silver_exchange_weathering_site_items(plan):
    """Wave 5 Weathering (ARCH-015): affluent guild upkeep, rubbed dark-timber bullion bench & counter
    patina beneath dry CONN_D3_104, crisp 8A dry-vs-wet shelter contrast against HUB_D3_02 plaza flags,
    swept LM_PortGuildhall forecourt polish vs shaded rear/west court drip-channels, shop threshold wear,
    and balanced Guild East Cross overhead span lanterns (CONN_D3_105, 0 daylight orange cast)."""
    if "CONN_D3_104" in plan.rows:
        # 1. Dry interior CONN_D3_104 contact polish (shelteredInterior=True, T_Shuangjin_Mask_InteriorDry R=255):
        #    rubbed dark-timber counter/bench polish, celadon teacup ring beside TeaCup, and dry assayer stool tread
        #    while the remaining covered paving and south walking bay (+Y) stay impeccably dry and swept.
        arcade = plan.site_items(3, "BullionArcade", "CONN_D3_104", "Conn_MarketArcade_11", dry=True)
        arcade("TeaRing", "Trace_Wear_18", (-78, 198, 91.0), 90)
        arcade("CounterRub", "Trace_Wear_06", (-262, 200, 91.0), 0)
        arcade("BenchRub", "Trace_Wear_30", (-76, -200, 48.0), 90)
        dry_floor = plan.site_items(3, "BullionArcade", "CONN_D3_104", "Conn_MarketArcade_11", "Street_D3", dry=True)
        dry_floor("AssayerTread", "Trace_Wear_14", (-72, -32, 4.844), 12)

        # 2. Crisp 8A dry-vs-wet eave drip-edge strictly OUTSIDE COV_CONN_D3_104 (dry=False, R=0 in InteriorDry mask):
        #    physical eave runoff & damp stone joints right past the west/north/east drip perimeter against HUB_D3_02.
        wet_edge = plan.site_items(3, "BullionEdge", "CONN_D3_104", "Conn_MarketArcade_11", "Street_D3", dry=False)
        wet_edge("WestDripN", "Trace_Wear_24", (-446, -110, 4.844), 90)
        wet_edge("WestDripS", "Trace_Wear_08", (-446, 135, 3.281), 90)
        wet_edge("NorthDrip", "Trace_Wear_10", (-140, -282, 4.844), 0)
        wet_edge("EastDrip", "Trace_Wear_14", (446, -95, 4.844), 90)

    # 3. Swept LM_PortGuildhall forecourt polish vs shaded west/north rear court & inner gallery drip-channels.
    ext_id, int_id = OWNED_LANDMARKS
    if ext_id in plan.rows:
        # Forecourt stays impeccably swept: only honest foot-worn threshold polish & rubbed porters' bench timber.
        court = plan.site_items(3, "GuildCourt", ext_id, ext_id[3:])
        court("StepTread", "Trace_Wear_08", (0, -1143, 0.0), 0)
        if "GuildCourt_PortersBench" in plan.rows:
            court("BenchRub", "Trace_Wear_06", (4, 12, 50), 0, plan.rows["GuildCourt_PortersBench"])
        # Shaded exterior west court wall (X=-1336) & north rear wall (Y=+1134) damp/mossy drip-channels on H16 ground.
        drip_ext = plan.site_items(3, "GuildDrip", ext_id, ext_id[3:], "Street_D3", dry=False)
        drip_ext("WestSouth", "Trace_Wear_24", (-1336, -640, -2.344), 90)
        drip_ext("WestMid", "Trace_Wear_10", (-1336, 40, -2.344), 90)
        drip_ext("WestNorth", "Trace_Wear_24", (-1336, 680, -2.344), 90)
        drip_ext("NorthWest", "Trace_Wear_10", (-520, 1134, -2.344), 0)
        drip_ext("NorthEast", "Trace_Wear_24", (520, 1134, -2.344), 0)
    if int_id in plan.rows:
        # Inner open courtyard gallery drip-lines (X=+-582) while central ceremonial court & council tables stay clean.
        drip_in = plan.site_items(3, "GuildDrip", int_id, int_id[3:], dry=False)
        drip_in("InnerWestS", "Trace_Wear_24", (-582, -740, 0.0), 90)
        drip_in("InnerWestN", "Trace_Wear_10", (-582, -430, 0.0), 90)
        drip_in("InnerEast", "Trace_Wear_08", (582, -590, 0.0), 90)

    # 4. GuildSeal (CONN_D3_051) bench patina & TreeCourt (CONN_D3_047) curb foot-tread.
    if "CONN_D3_051" in plan.rows:
        seal = plan.site_items(3, "GuildSeal", "CONN_D3_051", "Conn_CivicFocal_03")
        seal("DeskPatina", "Trace_Wear_28", (-14, -8, 82), 0)
    if "CONN_D3_047" in plan.rows:
        pit_edge = plan.site_items(3, "TreeCourt", "CONN_D3_047", OWNED_CONNECTIVES[1][3:], "Street_D3", dry=False)
        pit_edge("CurbTread", "Trace_Wear_14", (0, -185, 0.0), 0)

    # 5. Balanced Guild East Cross overhead span lanterns (CONN_D3_105, SM_Conn_OverheadSpan_13) pairing with
    #    relocated CONN_D3_103 (4 soffit lanterns) for even Dusk/Night illumination without daylight cast or blowout.
    if "CONN_D3_105" in plan.rows:
        span = plan.site_items(3, "EastCrossSpan", "CONN_D3_105", "Conn_OverheadSpan_13", dry=False)
        span("WestNorth", "Light_StreetLantern_01", (-230, -100, 397.0), 0)
        span("EastSouth", "Light_StreetLantern_05", (230, 100, 397.0), 0)

    # 6. Building-history exterior threshold treads & curb runoff along changed Z3 shops (no blanket grime).
    for bid, kit, tag, model_name, xyz in (
        ("BLD_D3_038", "Kit_D3_03", "BLD038Curb", "Trace_Wear_14", (0, -490, 16.0)),
        ("BLD_D3_042", "Kit_D3_05", "BLD042Sill", "Trace_Wear_08", (0, -418, 10.969)),
        ("BLD_D3_046", "Kit_D3_04", "BLD046Curb", "Trace_Wear_06", (0, -490, 0.75)),
        ("BLD_D3_056", "Kit_D3_05", "BLD056Sill", "Trace_Wear_14", (0, -424, -6.0)),
        ("BLD_D3_057", "Kit_D3_06", "BLD057Step", "Trace_Wear_08", (0, -432, -2.0)),
        ("BLD_D3_058", "Kit_D3_05", "BLD058Curb", "Trace_Wear_30", (0, -424, -1.0)),
    ):
        if bid in plan.rows:
            apron = plan.site_items(3, "ExchangeWear", bid, kit, "Street_D3", dry=False)
            apron(tag, model_name, xyz, 0)


def build_site_items(plan):
    apply_guild_seal_site_items(plan)
    apply_exchange_site_items(plan)
    apply_silver_exchange_craft_site_items(plan)
    apply_silver_exchange_weathering_site_items(plan)


def get_cycles_cameras():
    poses = {
        "D3_C4_SubZone_B": ((1200, -25100, 988), (2600, -24200, 828), 18 / math.tan(math.radians(37.5))),
        "GuildFront": ((1240, -23100, 778), (1820, -22230, 908), 23),
        "EntranceCourt": ((1450, -22146, 770), (1715, -21606, 759), 20),
        "ReceptionHall": ((1790, -21181, 770), (1800, -20600, 866), 18),
        "CouncilChamber": ((1820, -21165, 1190), (1510, -20890, 1116), 23),
        "AdminOffices": ((2230, -20827, 1190), (2480, -21220, 1138), 22),
        "MaritimeGate": ((3100, -25100, 775), (4200, -25100, 820), 26),
        "TreeCourt": ((3890, -24385, 790), (3580, -24100, 697), 29),
        "C07_Probe203_PaifangResolved": ((3100, -25100, 775), (4200, -25100, 700), 26),
        "C08_SilverExchange_GuildhallForecourt": ((2200, -24500, 780), (2060, -23510, 745), 24),
        "C09_GuildEastCross_GapClosed": ((5400, -24400, 810), (5400, -23400, 740), 24),
        "GuildEastCross_Northbound": ((5400, -18700, 810), (5400, -20600, 755), 24),
        "ENV_SilverExchange_Arcade": ((3150, -23200, 765), (3400, -23200, 685), 26),
    }
    cams = {name: dict(locationCm=eye, targetCm=target, lensMm=lens) for name, (eye, target, lens) in poses.items()}
    cams["Seal"] = dict(role="detail_2_3m", locationCm=(1180, -23900, 745), targetCm=(1050, -23650, 687), lensMm=36)
    # Canonical 4-distance Z3_SilverExchange detail study (district_routes.detail_views at [3400,-23200,685], yaw=0, pitch=-9).
    tgt = (3400.0, -23200.0, 685.0)
    axis = (math.cos(math.radians(-9.0)), 0.0, math.sin(math.radians(-9.0)))
    for dist_cm, role, lens in (
        (50, "detail_0_5m", 30),
        (100, "detail_1m", 28),
        (200, "detail_2_3m", 26),
        (300, "detail_2_3m", 24),
    ):
        eye = tuple(round(t - dist_cm * u, 2) for t, u in zip(tgt, axis))
        cams[f"Study_CONN104_{dist_cm:03d}cm"] = dict(role=role, locationCm=eye, targetCm=tgt, lensMm=lens)
    cams["Study_CONN104_050cm_Oblique"] = dict(
        role="detail_0_5m", locationCm=(3332.0, -23168.0, 742.0), targetCm=(3400.0, -23204.0, 686.0), lensMm=34
    )
    cams["Study_CONN104_Fulcrum_050cm"] = dict(
        role="detail_0_5m", locationCm=(3338.0, -23162.0, 742.0), targetCm=(3406.0, -23202.0, 704.0), lensMm=32
    )
    cams["Study_CONN104_Strongbox_100cm"] = dict(
        role="detail_1m", locationCm=(3462.0, -23318.0, 695.0), targetCm=(3558.0, -23396.0, 642.0), lensMm=32
    )
    cams["CONN104_EaveEdge_8A"] = dict(
        role="weathering_8a", locationCm=(2810.0, -22995.0, 755.0), targetCm=(3130.0, -23265.0, 616.0), lensMm=26
    )
    cams["GuildCourt_StepThreshold"] = dict(
        role="weathering_forecourt", locationCm=(1560.0, -22660.0, 725.0), targetCm=(1640.0, -22340.0, 622.0), lensMm=26
    )
    cams["GuildDrip_WestCourt"] = dict(
        role="weathering_drip", locationCm=(260.0, -22150.0, 720.0), targetCm=(480.0, -21420.0, 612.0), lensMm=26
    )
    cams["GuildDrip_InnerCourt"] = dict(
        role="weathering_drip", locationCm=(1450.0, -22140.0, 745.0), targetCm=(1220.0, -21720.0, 610.0), lensMm=24
    )
    cams["GuildSeal_Detail"] = dict(
        role="detail_1_5m", locationCm=(1160.0, -23830.0, 740.0), targetCm=(1055.0, -23655.0, 686.0), lensMm=34
    )
    return cams
