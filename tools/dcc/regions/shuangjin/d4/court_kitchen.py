"""Workshop and tableware for the fragrant rice shop and tea parlour.

The steamers, serving tray and shaped cakes use the same woven goods
as the market stalls. Keep the tops of counters flat for separate stock.
"""
from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD

from .atelier import (
    HANDS, INDIGO, PAPER, PLANK, REED, STRAW, bar, bead, dish, drawer,
    frame, jar, plinth, stud, whole,
)


def _tray(m, height=3.2):
    w, d, _ = m.size
    m.block((0, 0, 0), (w-3.2, d-3.2, 1.83), WOOD, .36)
    m.block((0, 0, 1.74), (w-1.32, d-1.32, height-1.74), REED, .46)
    for t in HANDS:
        m.block((0, t*(d/2-1.1), 1), (w-1.8, 2.19, height+.4), WOOD, .32)
        m.block((t*(w/2-1.1), 0, 1), (2.19, d-1.39, height+.4), WOOD, .36)
        for s in HANDS:
            stud(m, t*(w/2-3.5), s*(d/2-.36), 2.9, .78)


def _cake(m, x, y, z, flavour, wide=1):
    # The press leaves a fluted edge and a blossom of five seeds.
    shade = (4, LINEN, 1)[flavour]
    profile = [(.83, 0), (.99, .13), (1, .68), (.96, .86), (.85, .97), (.74, 1)]
    w = 13.1*wide
    m.spin((x, y, z), (w, w, 8.5), profile, shade, 32, .11)
    m.spin((x, y, z+8.2), (6.06, 6.06, .89), DISK, CLAY if flavour==1 else 5, 16)
    for i in range(5):
        a = tau*i/5
        m.spin((x+2.5*cos(a), y+2.5*sin(a), z+8.82), (2.2, 2.2, .82),
               ((.77, 0), (1, .57), (.68, 1)), LINEN if flavour!=1 else 4, 9)
    m.spin((x, y, z+8.99), (2, 2, .83), DISK, 6, 9)


def pastries(m):
    _tray(m)
    for j, y in enumerate((-14, 0, 14)):
        for i, x in enumerate((-27, -9, 9, 27)):
            # Keep the fluted edges clear of the handles and adjoining cakes.
            _cake(m, x, y, 3.15, (i+2*j) % 3)
    _cake(m, 9, 14, 12.5, 1, .91)
    for s in HANDS:
        m.cord([(s*37, v, z) for v, z in ((-10, 3), (-9, 8), (-6, 11),
                (6, 11), (9, 8), (10, 3))], 1.1, REED, 10)
        for y in (-9, 9):
            m.spin((s*37, y, 4), (3.34, 3.34, 2.7), DISK, BRASS, 12)
    m.hulls.extend([((0, 0, 0), (77, 47, 12)), ((9, 14, 12), (12, 12, 10))])


def steamers(m):
    """Steam rises from the ember bed beside this pair of baskets."""
    m.block((0, 0, 0), (66, 52, 4), WOOD)
    for k, tone in enumerate((PLANK, REED)):
        x = -11
        z = 3.8+19*k
        m.spin((x, 0, z), (41, 41, 20), ((.92, 0), (.95, .05), (.95, .14),
               (1, .19), (1, .96), (.99, 1), (.91, 1), (.89, .34)), tone, 36)
        for dz in (4.8, 16.8):
            m.hoop((x, 0, z+dz), (20.39, 20.39), .85, STRAW)
        for side in HANDS:
            m.block((x, side*20.5, z+5.33), (4, 1.2, 11.41), WOOD, .22)
            stud(m, x, side*20.84, z+12.7, .92)
    for i, (x, y) in enumerate(((-21, -5), (-10, -9), (-1, -3), (-17, 7), (-5, 8))):
        m.spin((x, y, 29.46), (10.56, 10.56, 12.49), ((.77, 0), (1, .53), (.9, .79), (.43, 1)),
               LINEN if i%2 else 4, 16, .06)
    # Rest the lid to the right to reveal the buns at the open edge.
    m.spin((9, 3.6, 42.55), (43, 43, 6.3), ((1, 0), (1, .51), (.88, .78), (.59, 1)), REED, 32)
    m.hoop((9, 3.6, 43.88), (21.4, 21.4), .74, PLANK)
    m.cord([(2, 3.6, 48), (3, 3.6, 53), (5, 3.6, 54),
            (13, 3.6, 54), (15, 3.6, 53), (16, 3.6, 48)],
           1.3, WOOD, 10)
    for y in (-14, 12):
        jar(m, 21, y, 3.91, 17.4, 23.9)
    m.hulls.extend([((0, 0, 0), (66, 52, 28)), ((-11, 0, 27), (41, 42, 16)),
                    ((9, 3.6, 42), (41, 41, 7))])


def mould(m):
    """A fragrant rice mould with opposed blossom cuts and a turned rolling pin."""
    m.block((0, 0, 0), (85, 49, 3.7), WOOD)
    for x in (-32, 32):
        m.block((x, 17, 3.5), (7, 12, 6.7), PLANK)
    for hand in HANDS:
        m.cord([(hand*22, 17, 12.3), (hand*40, 17, 12.3)], 2.25, WOOD, 12)
        m.cord([(hand*37, 17, 12.3), (hand*39, 17, 12.3)], 2.46, BRASS, 12)
    m.cord([(-23, 17, 12.3), (23, 17, 12.3)], 5.43, REED, 24)
    m.block((-17, -6, 3.58), (41, 22, 6.15), PLANK)
    for x in (-27, -7):
        m.spin((x, -6, 9.41), (16, 16, 2.1), ((1, 0), (1, .91), (.96, 1),
               (.82, .94), (.76, .26)), WOOD, 40, .08)
        for i in range(5):
            a = i*tau/5
            m.spin((x+3.5*cos(a), -6+3.5*sin(a), 9.68), (3.5, 3.5, 1.3), DISK, BRASS, 12)
    _cake(m, 13, -11, 3.64, 0)
    dish(m, 30, -6, 3.53, 18, 9.2, JADE)
    m.spin((30, -6, 9.6), (14.67, 14.67, 3.42), DISK, 4)
    m.cord([(27, -5, 10), (31, -4, 15), (36, 0, 23.5)], 1.6, WOOD, 12)
    m.hulls.extend([((0, 0, 0), (85, 49, 12)), ((0, 16, 11), (69, 12, 6.6)),
                    ((32, -3, 12), (10, 10, 10))])


def bins(m):
    """Two slope-front bins. The left lid is propped open to reach the grain."""
    w, d, _ = m.size
    plinth(m, 0, w, d, h=11)
    for index, x in enumerate((-32, 32)):
        m.block((x, 0, 10.6), (63, 68, 46), WOOD)
        for s in HANDS:
            m.block((x+s*28.66, 0, 56.38), (5.48, 68, 29), WOOD)
            m.block((x, s*31.24, 56.42), (54, 5.54, 29), PLANK)
        for z in (16, 51, 77):
            m.block((x, -34.27, z), (63, 1.83, 5.3), IRON)
            for offset in (-26, 26):
                stud(m, x+offset, -35.1, z+2.84)
        m.block((x, -34.25, 30), (19, 2, 13), PAPER, .28)
        m.block((x+5, -35.41, 32), (4, .42, 4), CLAY, .16)
        if index:
            m.block((x, 0, 85.2), (64, 71, 5))
            m.cord([(x+u, -11, z) for u, z in ((-10, 89), (-8, 95), (8, 95), (10, 89))],
                   1.76, BRASS, 10)
        else:
            m.block((x, 0, 56.3), (52.57, 57.3, 20), 4)
            bar(m, (x, 30, 83), (x, 1, 123), 5.4, 58, WOOD, (1, 0, 0))
            for hand in HANDS:
                bar(m, (x+hand*25, -8, 82), (x+hand*25, 7, 114), 3, 2.7, IRON, (1, 0, 0))
            m.spin((x, -14, 74), (20, 20, 12), ((.7, 0), (.94, .22), (1, .91),
                   (1, 1), (.87, 1), (.76, .12)), REED, 20)
            m.cord([(x+8, -12, 82), (x+19, -7, 96)], 1.83, WOOD, 12)
    m.hulls.extend([((0, 0, 0), (w-1, d-1, 91)), ((-32, 9, 88), (60, 35, 35))])


def counter(m):
    """Tilted caddies and square brass catches beneath a narrow serving lip."""
    w, d, h = m.size
    frame(m, 8, BRASS)
    for z in (12, 52):
        m.block((0, 0, z), (w-16, d-13, 4))
    for x in (-79, -26, 26, 79):
        m.block((x, 0, 14), (4, d-18, 78), WOOD)
    for x in (-51, 0, 51):
        drawer(m, x, -28, 15.8, 50, 34.8, PLANK if x else INDIGO)
        for j, finish in enumerate((JADE, CLAY)):
            u = x+12*(2*j-1)
            # Each canister has an independent lid and hanging ticket.
            m.spin((u, -6, 55.86), (20.4, 20.4, 26), DISK, finish, 12)
            m.spin((u, -6, 81.66), (21.12, 21.12, 4), DISK, WOOD, 12)
            m.spin((u, -6, 85.41), (6.2, 6.2, 2), DISK, BRASS, 12)
            m.block((u, -16.09, 63.2), (7.6, .71, 14), PAPER, .1)
            m.block((u, -16.49, 65), (2.6, .24, 2.6), CLAY, .1)
    for y in (-26, 26):
        m.block((0, y, 55), (w-16, 4.2, 5.63))
        m.block((0, y, 84.8), (w-16, 4, 6.4), PLANK, .42)
    whole(m)


def tea_set(m):
    _tray(m, 3.6)
    x, y = -12, 2
    # Glazed shoulder rolls into a low lid and a swept cane handle.
    m.spin((x, y, 3.51), (26, 25, 19.7),
           ((.52, 0), (.54, .05), (.59, .13), (.81, .21), (.98, .45),
            (1, .57), (.91, .78), (.65, .93), (.53, 1)), JADE, 28)
    m.spin((x, y, 23), (15, 15, 2.6), ((1, 0), (1, .36), (.62, 1)), JADE, 24)
    bead(m, (x, y, 25.4), 1.8)
    handle = [(x, y+13.1*cos(i*pi/24), 16.4+18.5*sin(i*pi/24)) for i in range(25)]
    m.cord(handle, 1.04, REED, 10)
    for side in HANDS:
        stud(m, x, y+side*12.74, 16, 2.2, BRASS)
    # Tapering spout with a visible dark mouth.
    lip = [(-21, 14, 4.4), (-25, 14.6, 3.3), (-28, 17.3, 2.65),
           (-30, 20.2, 2.1), (-32, 22, 2.1), (-32.8, 22.35, 2.49)]
    m.loft([[(u, y+r*cos(i*tau/14), z-r*sin(i*tau/14)) for i in range(14)]
            for u, z, r in lip], JADE)
    m.cord([(-32.7, y, 22.35), (-33, y, 22.35)], 1.82, IRON, 20)
    for cx, cy in ((7, -9), (23, -8), (18, 9)):
        dish(m, cx, cy, 3.56, 14.2, 2.7, LINEN)
        dish(m, cx, cy, 4.27, 10.5, 7.85)
        # Let the tea wet the inside of each cup right down to the bed.
        m.spin((cx, cy, 6.38), (8.97, 8.97, 3.92),
               ((.46, 0), (.68, .19), (.91, .65), (1, 1)), 0, 24)
    m.hulls.extend([((0, 0, 0), (70, 42, 12)), ((-13, 2, 11), (32, 29, 21))])


def tea_chair(m):
    """Swept crest mortised into the rear legs. Three curved back splats."""
    w, d, h = m.size
    m.block((0, 0, 39), (w, d, 4.7), WOOD, .79)
    m.block((0, -.81, 43.48), (43, 38, 2.6), REED, 1)
    for side in HANDS:
        x, y = 20*side, 18*side
        m.block((x, -18, 0), (5, 5, 40))
        m.block((x, 18, 0), (5, 5, 81))
        m.block((0, y, 33), (41, 5.1, 6.5))
        m.block((0, y, 12), (40, 3.2, 4))
        m.block((x, 0, 34), (4.5, 36, 5.5))
        m.block((x, 0, 16), (3.4, 36, 4.2))
        for off in (-18, 18):
            m.block((x, off, 3), (5.72, 5.72, 1.9), BRASS)
            stud(m, x, off-2.55, 36.2)
    for u in (-11, 0, 11):
        path = [(u, 16+3*cos(.3+i*.281), 44+i*2.25) for i in range(17)]
        m.cord(path, 1.9 if u else 2.5, WOOD, 10)
    m.cord([(i, 19-.005*i*i, 79+.0041*i*i) for i in range(-24, 25, 2)], 3.3, WOOD, 16)
    m.hulls.extend([((0, 0, 0), (w, d, 46)), ((0, 17, 46), (49, 11, 37))])


def shelf(m):
    """Two rows of leaf canisters, a shelf of glazed jars and a measuring ledge."""
    w, d, h = m.size
    for x in (-65, 65):
        for y in (-18, 18):
            m.block((x, y, 0), (7, 7, 161))
            m.block((x, y, 2.5), (7.67, 7.67, 5.21), IRON)
        m.block((x, 0, 50), (4.5, 37, 107), WOOD)
    for z in (16, 53, 88, 122, 161):
        m.block((0, 0, z), (w, d, 5), WOOD)
    m.block((0, 18, 20), (125, 4, 141))
    for x in (-30.6, 30.6):
        drawer(m, x, -19, 20.94, 60, 31.68, PLANK)
    # Different harvests in square, foil-capped and ceramic vessels.
    for i in range(5):
        x = (i-2)*24
        jar(m, x, -3, 57.92, 22, 26-2*(i%3), JADE if i%2 else CLAY)
        m.block((x, -2, 92.77), (19, 24, 24), INDIGO if i%2 else WOOD)
        m.block((x, -2, 115), (20, 25, 4), BRASS, .62)
        m.block((x, -14.2, 98), (9, .8, 13), PAPER, .18)
        m.block((x, -14.69, 100), (4, .23, 4), CLAY, .08)
    for i in range(6):
        x = 19*(i-2.5)
        m.spin((x, -2, 126.85), (15.4, 15.4, 23), DISK, REED, 14)
        for k in (129, 146):
            m.spin((x, -2, k), (16, 16, 2.3), DISK, WOOD, 14)
    for x in range(-50, 60, 20):
        m.cord([(x+j, -19, 157+3*cos(j*pi/10)) for j in range(-10, 11, 2)], 1.8, BRASS, 8)
    whole(m)


PIECES = {19: pastries, 20: steamers, 21: mould, 22: bins, 23: counter,
          24: tea_set, 25: tea_chair, 26: shelf}
