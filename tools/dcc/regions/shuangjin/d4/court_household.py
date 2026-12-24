"""Household stock above the workshops on the Lantern Cross."""
from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, BLUE, CLAY, DISK, IRON, JADE, LINEN, WOOD, fold

from .atelier import HANDS, REED, RED, STRAW, bar, bead, blossom, dish, drawer, frame, stud, whole


def rush_bench(m):
    """A seat low enough to brace one's knee against the bending jig."""
    w, d, h = m.size
    for side in HANDS:
        for end in HANDS:
            x, y = side*42, end*11
            bar(m, (x+side*4, y+end*3, 0), (x, y, 39), 6, 6)
            m.block((x+side*4, y+end*3, 0), (7.1, 7.1, 3.6), WOOD)
        m.block((side*44.76, 0, 11), (4.8, 30, 6), WOOD)
        m.block((side*42.5, 0, 31), (5.9, 29, 7.2), WOOD)
        m.block((0, side*11, 31), (91, 5.1, 8.2), WOOD)
        for u in (-42, 42):
            stud(m, u, side*14, 35, 1.04)
    m.block((0, 0, 12), (94, 4.85, 6.24), WOOD)
    m.block((0, 0, 37), (w, d, 5.52))
    m.block((0, 0, 42.32), (101, 30, 2.68), REED)
    for x in (-47, 47):
        m.block((x, 0, 38.6), (3.41, 38.3, 6.8), STRAW)
        m.block((x, 0, 38.4), (1.29, 38.5, 7.16), BRASS, .18)
    whole(m)


def family_table(m):
    """Double stretchers with pierced corner brackets and a faded red skirt."""
    w, d, h = m.size
    frame(m, 7.4)
    for hand in HANDS:
        y = hand*(d/2-7)
        m.block((0, y, 57), (w-12, 5, 12.4))
        m.block((0, y+hand*2.57, 58), (w-22, .73, 8.6), 7, .18)
        m.block((0, y, 16.9), (w-14, 4.8, 5.9))
        for end in HANDS:
            x = end*(w/2-7)
            bar(m, (x, y, 34.8), (x-end*29, y, 58), 6, 5)
            stud(m, x-end*2, y-3.61, 35.84, 1.3, BRASS)
            stud(m, x-end*28, y-2.98, 60.2, 1.6, BRASS)
    for x in (-53, 0, 53):
        blossom(m, x, -(d/2-3.98), 62.5, 4.45, BRASS)
    whole(m)


def supper(m):
    """Two pairs of chopsticks. A pickle bowl sits above a larger vegetable dish."""
    w, d, _ = m.size
    m.block((0, 0, 0), (w, d, 2.8), WOOD)
    for s in HANDS:
        m.block((s*(w/2-1.64), 0, 2.7), (3, d, 3.6))
        m.block((0, s*(d/2-1.57), 2.67), (w-5.8, 2.9, 3.75))
        x = s*25
        dish(m, x, 1, 2.67, 19, 10.9, JADE if s>0 else LINEN)
        m.spin((x, 1, 5.64), (16.2, 16.2, 10), ((.48, 0), (.78, .26), (1, .67),
               (.97, .78), (.68, .94), (.39, 1)), 4, 24)
        m.block((23*s, -14, 2.74), (4, 8, 2.81), JADE)
        for i in (0, 1):
            m.cord([(x+s*u, -15+i*2.23, 5.92+u*.041) for u in (-11, 12)], .59, WOOD, 8)
            m.cord([(x+s*u, -15+i*2.23, 5.92+u*.041) for u in (7, 10)], .72, BRASS, 8)
    dish(m, 0, -7, 2.75, 22, 7)
    # Heap the sliced roots along the curve of the plate. Several
    # pleats share the same bed of leaves to avoid a flat disc of food.
    m.spin((0, -7, 4.62), (17.4, 17.4, 4.9),
           ((.52, 0), (.97, .71), (1, .87), (.63, 1)), 6, 25, .08)
    for i in range(17):
        a, r = 2.4*i, 1.75*i**.5
        x, y = r*cos(a), -7+r*sin(a)
        h = 3.59-.14*r+.71*cos(a*1.61)
        m.spin((x, y, 8.1), (4.91, 3.7, h), ((.85, 0), (1, .45),
               (.92, .83), (.69, 1)), (CLAY, 1, 6)[i%3], 14, .034)
    for n in range(4):
        x = -3.25+n*2.1
        m.cord([(x-1, -10.7, 10), (x, -8, 11.1), (x+2, -4, 11.34),
                (x+.47, -3, 10.12)], .39, 2 if n%2 else LINEN, 8)
    dish(m, 0, 13, 2.72, 14, 9, CLAY)
    m.spin((0, 13, 5), (11, 11, 5.7), DISK, 6, 20)
    for i in range(12):
        a, r = 2.4*i, 1.29*i**.5
        bead(m, (r*cos(a), 13+r*sin(a), 9.6+.41*cos(1.13*i)), 1.2, 6 if i%4 else 5)
    # A little sauce pot with an offset white lid.
    m.spin((29, 15, 2.72), (11.5, 11.5, 18.6), ((.6, 0), (1, .21), (1, .61),
           (.49, .8), (.49, 1)), CLAY, 18)
    m.spin((29, 15, 21.2), (7.5, 7.5, 2.3), DISK, LINEN, 18)
    bead(m, (29, 15, 23.27), 1.43)
    m.hulls.extend([((0, 0, 0), (w, d, 13)), ((29, 15, 11), (12, 12, 14))])


def daybed(m):
    """A small tester with open lattice ends and a folded summer quilt."""
    w, d, h = m.size
    for s in HANDS:
        x, y = s*92, s*45
        for side in HANDS:
            m.block((x, 45*side, 0), (7, 7, h-2))
            m.block((x, 45*side, 0), (8.5, 8.5, 6), WOOD)
            m.block((x, 45*side, 6), (8, 8, 2), BRASS)
        m.block((0, y, 26), (184, 5, 13), WOOD)
        m.block((0, y, 142), (185, 6, 10), WOOD)
        m.block((0, y+s*3.17, 143), (177, 1, 8.1), 12, .27)
        for level in (22, 74, 139):
            m.block((x, 0, level), (6, 91, 6.5), WOOD)
        for k in (-2, -1, 0, 1, 2):
            y0 = 15*k
            m.block((x, y0, 38), (3.1, 3.1, 37.4))
            for dy in HANDS:
                for dz in HANDS:
                    bar(m, (x, y0+dy*7.5, 110), (x, y0, 110+dz*30),
                        1.8, 2.6, WOOD, (1, 0, 0))
    m.block((0, 0, 151), (w, d, 5))
    m.block((0, 0, 155.67), (w-4, d-4, 2.33), WOOD)
    m.block((0, 0, 37), (188, 94, 6))
    m.block((0, 38, 42), (187, 9, 32), WOOD)
    # Three cloth panels stretched across the rear, where dust collects.
    for x in (-58, 0, 58):
        m.block((x, 44, 55), (59.4, 3.1, 90), 10, .81)
        m.block((x+29, 42, 55), (3.1, 4.2, 90), WOOD)
    for i in range(3):
        m.block((0, -1, 42.79+i*2.97), (175, 77, 3.16), (5, LINEN, 6)[i], .68)
    fold(m, (-64, 0, 51.13), (33, 60, 12), LINEN, 2)
    fold(m, (20, -.5, 50.93), (104, 66, 14), BLUE, 0)
    fold(m, (43, -.5, 62.23), (53, 63, 14), 8, 1)
    m.hulls.extend([((0, 0, 0), (w, d, 64)), ((0, 42, 60), (w, 12, 95)),
                    ((0, 0, 141), (w, d, 17))])
    for s in HANDS:
        m.hulls.append(((s*92, 0, 62), (9, 96, 83)))


def dressing_box(m):
    """Bronze hand mirror on a pivot and a bone comb on the lifting tray."""
    w, d, h = m.size
    m.block((0, 0, 0), (w, d, 3.2))
    m.block((0, 0, 3), (71, 33, 11.5))
    for x in (-17, 17):
        drawer(m, x, -16, 3.3, 33.4, 10.92, RED)
    m.block((0, 0, 14.2), (w, d, 2.5))
    for s in HANDS:
        m.block((s*22, 8, 16.4), (4.52, 5, 31.4), WOOD)
        stud(m, s*22, 5.24, 41.15, 1.65, BRASS)
    m.cord([(-23, 8, 41), (23, 8, 41)], 1.67, WOOD, 12)
    m.cord([(0, 5.6, 41), (0, 10, 41)], 19.8, WOOD, 40)
    m.cord([(0, 5, 41), (0, 6, 41)], 18.74, BRASS, 40)
    m.cord([(0, 9.6, 41), (0, 10.94, 41)], 18, 7, 36)
    m.hoop((0, 5.2, 41), (18.45, 18.45), .84, IRON, True)
    m.block((7, -10, 16.5), (23, 4, 2.11), LINEN, .39)
    for i in range(19):
        m.block((i*1.12-3.07, -5.55, 16.64), (.72, 7.1, 1.66), LINEN, .18)
    jar_x = -24
    m.spin((jar_x, -6, 16.6), (12, 12, 4.27), DISK, JADE, 22)
    m.spin((jar_x, -6, 20.56), (12.6, 12.6, 1.45), DISK, BRASS, 22)
    m.hulls.extend([((0, 0, 0), (w, d, 18)), ((0, 8, 18), (49, 10, 42))])


def pallet(m):
    """Built-in narrow berth at the painter's stair, with linen drawers underneath."""
    w, d, h = m.size
    m.block((0, 0, 2.5), (w-7, d-8, 33), WOOD)
    for x in (-90, -31, 31, 90):
        for y in HANDS:
            m.block((x, y*31, 0), (6.3, 7, 36), WOOD)
            m.block((x, y*31, 1.7), (6.7, 7.4, 3.35), BRASS)
    for i in range(3):
        drawer(m, (i-1)*59, -33.48, 7.8, 55.2, 22, WOOD)
    m.block((0, 0, 34), (w, d, 5.6), WOOD)
    m.block((0, 0, 39.5), (w-12, d-5, 5.8), LINEN, .89)
    m.block((0, 0, 45.14), (w-13, d-6, 5.7), 6, .71)
    m.block((0, 33, 37), (w-3, 6, 24), WOOD)
    for hand in HANDS:
        x = hand*(w/2-3.65)
        for y in (-31, 31):
            m.block((x, y, 37), (5.85, 6.21, h-37), WOOD)
            m.block((x, y, h-3), (6.36, 6.62, 2.3), BRASS)
        for y in (-23, -12, 0, 12, 23):
            m.block((x, y, 39), (3, 4.4, 26), WOOD)
        m.block((x, 0, 63), (5, 67, 5.5), WOOD)
    fold(m, (-66, -.7, 50.03), (32, 55, 12), LINEN, 3)
    fold(m, (25, -1.6, 50.12), (107, 53, 9), 10, 1)
    fold(m, (38, -1.6, 57.9), (73, 52, 8), 8, 2)
    whole(m)


PIECES = {5: rush_bench, 6: family_table, 7: supper, 13: daybed, 14: dressing_box, 31: pallet}
