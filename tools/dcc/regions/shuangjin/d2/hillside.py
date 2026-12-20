"""Stonework on the lower side of South Hillside Terrace Walk, in UE cm."""

from __future__ import annotations

import math
from itertools import pairwise

ASHLAR = "CanalMasonryWrap"
STONE = "StoneWrap"
CYPRESS = "WharfTimberWrap"


def _pavilion_bearing(m):
    """Carry the projecting benches of CONN_D2_069 down to the market grade."""
    # The pavilion's first block is at 566.9. Its 464 cm base is wider
    # than the 320 cm street. Both projecting faces need a bearing.
    m.box(ASHLAR, (2150, 14650, 498.4), (786, 450, 136.8))
    # Include the outer courses, right out to the pavilion's foot.
    m.block((2150, 14650, 498.4), (796, 464, 136.8))
    for side in (-1, 1):
        for course, (lo, hi) in enumerate(((430, 475), (475, 508), (508, 539), (539, 558))):
            edges = [1752, *range(1803 if course % 2 else 1854, 2510, 102), 2548]
            for left, right in pairwise(edges):
                m.box(ASHLAR, ((left + right)/2, 14650 + side*222, (lo + hi)/2),
                      (right - left - .45, 22, hi - lo), 1.25)
            # Return the bond around the corners as far as the street.
            for end in (-1, 1):
                m.box(ASHLAR, (2150 + end*387, 14650 + side*185, (lo + hi)/2),
                      (22, 52, hi - lo), 1.1)
        m.box(STONE, (2150, 14650 + side*220, 562.4), (798, 30, 8.8), 1.2)


def _newel(m, x, y, z):
    """Stone shoe, tenoned timber upright and a weather cap."""
    m.box(STONE, (x, y, z+8), (20, 23, 16), 1.4)
    m.box(ASHLAR, (x, y, z+17.5), (17, 19, 5), .65)
    m.box(CYPRESS, (x, y, z+55), (12, 12, 70), .75)
    m.box(CYPRESS, (x, y, z+90), (16, 16, 4), .7)
    m.tube(CYPRESS, [(x, y, z+h) for h in (92, 94, 97, 101, 104)],
           (7, 8, 7, 5, 2), 8)


def _rail(m, posts):
    for x, y, z in posts:
        _newel(m, x, y, z)
    for (x, y, z), (u, v, w) in pairwise(posts):
        for h, size in ((34, (6, 7)), (75, (9, 8)), (81, (10.5, 4))):
            m.beam(CYPRESS, (x, y, z+h), (u, v, w+h), size)
        # The two short stiles flank an open diamond. Leave long views
        # through the handrail to the seller's tray and the stone pier.
        def point(t, h):
            return (x+(u-x)*t, y+(v-y)*t, z+(w-z)*t+h)
        for t in (.28, .72):
            m.beam(CYPRESS, point(t, 37), point(t, 72), 4)
        for t in (.32, .68):
            for h, width in ((37, 3.6), (72, 3.3)):
                m.beam(CYPRESS, point(t, 54.5), point(.5, h), (width, 3.6))


def _wash_stone(m, cell):
    """The low face of the pavilion wall feeds a cut-stone wash trough."""
    def rim(w, d, h, cut):
        return [(x, y, h) for x, y in (
            (-w+cut, -d), (w-cut, -d), (w, -d+cut), (w, d-cut),
            (w-cut, d), (-w+cut, d), (-w, d-cut), (-w, -d+cut))]

    # Foot, hollow bowl and the lip polished by hands. Return down the
    # inside of the rim so the real floor of the trough is visible.
    m.loft([rim(71, 32, 0, 9), rim(71, 32, 7, 9), rim(68, 29, 10, 8),
            rim(62, 25, 10, 7), rim(62, 25, 18, 7)], ASHLAR)
    m.loft([rim(64, 27, 18, 7), rim(67, 30, 20, 8), rim(72, 34, 49, 9),
            rim(75, 37, 51, 10), rim(75, 37, 57, 10), rim(73, 35, 59, 9),
            rim(65, 27, 59, 8), rim(63, 25, 57, 8), rim(60, 22, 27, 7),
            rim(57, 19, 24, 6)], STONE, top=cell('ContactClamp', 1, 2))
    m.block((0, 0, 29.5), (144, 68, 59))

    # Short open wooden channel cantilevered from the wall, over the bowl.
    m.box(ASHLAR, (-34, 47, 68), (34, 14, 23), 1.6)
    m.box(STONE, (-34, 46, 80), (38, 18, 4), .7)
    m.box(CYPRESS, (-34, 23, 68), (16, 44, 4), .6)
    for x in (-40, -28):
        m.box(CYPRESS, (x, 23, 73), (4, 43, 6), .55)
    m.box(cell('ContactClamp', 0, 1), (-34, 39.8, 73), (8, 1, 6))

    # Two split canes laid across the rim. A turned scoop rests on both,
    # its handle pointing towards the next person at the wash step.
    cane = cell('ContactClamp', 2, 0)
    cord = cell('ContactClamp', 3, 1)
    for x in (26, 36):
        m.tube(cane, [(x, -41, 61), (x, 41, 61)], 2, 8)
        for y in (-37, 37):
            m.tube(cord, [(x, y-1, 61), (x, y+1, 61)], 2.25, 8)

    def bowl(r, h):
        return [(31+r*math.cos(i*math.tau/16), 9+r*math.sin(i*math.tau/16), h)
                for i in range(16)]
    m.loft([bowl(8, 63), bowl(10, 65), bowl(11, 76), bowl(9.5, 76),
            bowl(8, 66), bowl(7, 65)], CYPRESS)
    m.tube(cane, [(31, 0, 71), (31, -4, 71), (36, -43, 68), (36, -47, 68)],
           (2.5, 2, 1.6, 2.1), 10)
    for y in (-4, -6, -8):
        x = 31+(-4-y)*5/39
        m.tube(cord, [(x, y-1, 71), (x, y+1, 71)], 2.4, 10)


def shrine_foot(m, course, cell):
    """Join the incense pitch to the east mouth of the pilgrim pavilion."""
    _pavilion_bearing(m)
    course(m, 1972, 2328, 14172, 14238, 469, 1, depth=44)
    course(m, 1972, 2328, 14238, 14416, 481, 2, depth=56)
    with m.frame((2150, 14368, 481), 0):
        _wash_stone(m, cell)
    # The foot lands between SCN_D2_44 and the back stock of STL_D2_100.
    # Run the joints across the climb. The ten 36 cm treads meet the
    # existing 625 cm lip without altering any part of the through walk.
    course(m, 2552, 2808, 14064, 14130, 453, 3, depth=46)
    for i in range(10):
        y = 14130 + 36*i
        top = 465 + 16*i
        course(m, 2572, 2788, y, y+36, top, i, depth=top-417)
        for x in (2562, 2798):
            # One continuous collision cheek includes the open handrail.
            shoe, guard = top+8, top+91
            m.box(ASHLAR, (x, y+18, (shoe+417)/2), (20, 36, shoe-417), 1)
            m.block((x, y+18, (guard+417)/2), (20, 36, guard-417))
    for x in (2562, 2798):
        _rail(m, [(x, 14148+36*i, 473+16*i) for i in (0, 3, 6, 9)])

    # Turn the guard along the high edge. Stop short of the next rise
    # opposite the handcart, keeping the view from inside the pavilion.
    m.box(ASHLAR, (3078, 14502, 629), (528, 24, 8), .8)
    m.block((3078, 14502, 669.5), (528, 24, 93))
    _rail(m, [(x, 14502, 633) for x in (2826, 2952, 3078, 3204, 3330)])


def _garden_flight(m, course, y0, base, tops, posts, *, upper):
    """Axial climb to the moon gate. Leave 224 cm between the stone cheeks."""
    for i, z in enumerate(tops):
        y = y0 + 37*i
        course(m, -7262, -7038, y, y+37, z, i, depth=z-base)
        for x in (-7276, -7024):
            m.box(ASHLAR, (x, y+18.5, (z+base)/2), (28, 37, z-base))
            m.box(STONE, (x, y+18.5, z+6), (28, 37, 12), 1.4)
            m.block((x, y+18.5, (z+96+base)/2), (28, 37, z+96-base))
    for x in (-7276, -7024):
        centres = [(x, y0+18.5+i*37, tops[i]+12) for i in posts]
        if upper:
            _rail(m, centres)
            continue
        # A plain lower rail leaves the round opening legible from the
        # apothecary. Only the upper rail acquires the pierced pattern.
        for _, y, z in centres:
            _newel(m, x, y, z)
        for (_, y, z), (_, v, w) in pairwise(centres):
            for lift, width in ((39, 6), (77, 10)):
                m.beam(CYPRESS, (x, y, z+lift), (x, v, w+lift), width)
            m.beam(CYPRESS, (x, (y+v)/2, (z+w)/2+37), (x, (y+v)/2, (z+w)/2+79), 5)


def _garden_wall(m, left, right, y):
    """Bond the exposed downhill face back into the terrace."""
    for i in range(6):
        z = 366+31*i
        joints = [left, *range(left+(62 if i%2 else 107), right-36, 109), right]
        for a, b in pairwise(joints):
            m.box(ASHLAR, ((a+b)/2, y, z+15.5), (b-a-.45, 21, 31), 1.3)
    m.box(STONE, ((left+right)/2, y-1, 556), (right-left, 24, 8), .8)
    m.block(((left+right)/2, y, 463), (right-left, 22, 194))


def _herb_sieve(m, cell, *, hanging):
    """Split cane over two hoops. Return the rim down to the woven base."""
    cane = cell('ContactClamp', 2, 0)
    cord = cell('ContactClamp', 3, 1)
    r = 22 if hanging else 31

    def point(u, v, h):
        if hanging:
            return -7321+u, 14974-h, 683+v
        return -7015+u, 14936+v, 627+h

    def ring(radius, h):
        return [point(radius*math.cos(a), radius*math.sin(a), h)
                for a in (i*math.tau/28 for i in range(28))]

    m.loft([ring(r-5, 0), ring(r-4, 1.5), ring(r, 8), ring(r, 10),
            ring(r-1.6, 10), ring(r-1.6, 8.5), ring(r-4.5, 2.5)],
           cane, top=cell('ContactClamp', 1, 0))
    for radius, z in ((r-.2, 9.5), (r-2.8, 3.5)):
        rim = ring(radius, z)
        m.tube(cord, rim+rim[:1], .68, 6)
    for v in range(7-r, r-6, 3):
        half = math.sqrt((r-4)**2-v**2)
        m.tube(cane, [point(-half, v, 2.7), point(half, v, 2.7)], .48, 5)
    for u in range(8-r, r-7, 4):
        half = math.sqrt((r-4)**2-u**2)
        m.tube(cane, [point(u, -half, 2.65), point(u, half, 2.65)], .38, 5)
    if hanging:
        m.tube(CYPRESS, [(-7321, 14979, 718), (-7321, 14959, 718)], 1.9, 8)
        m.tube(cord, [point(x, y, 9) for x, y in
                      ((-8, 20), (-2, 36), (0, 37), (2, 36), (8, 20))], .75, 6)
        m.block((-7321, 14969, 683), (42, 10, 42))
        return
    # Keep the forked roots apart, with a few fresh slices spread over
    # the back of the sieve. Rest both on the crossed splints.
    root = cell('ContactClamp', 0, 0)
    for u, v, length, drift in ((-17, -11, 14, -3), (-11, -15, 19, -1),
                                 (-5, -18, 17, 0), (1, -14, 21, 1),
                                 (8, -16, 15, 2), (15, -12, 17, 4)):
        fork = point(u+drift*.6, v+length*.55, 4.1)
        m.tube(root, [point(u, v, 4.2), point(u-.6, v+4, 5), fork,
                      point(u+drift, v+length, 3.4)], (1.45, 2.1, 1.2, .28), 8, cap=cane)
        m.tube(root, [fork, point(u+drift*.6+2.1, v+length*.73, 3.7),
                      point(u+drift+2, v+length-2, 3.35)], (.95, .68, .23), 6)
    for i, (u, v) in enumerate(((-13, 10), (-8, 14), (-3, 10), (1, 17),
                                (6, 12), (11, 16), (13, 9), (-4, 20))):
        radius = 1.9+.25*(i%3)
        m.tube(root, [point(u, v, 2.9), point(u, v, 3.9)], radius, 9,
               cap=cell('ContactClamp', 2, 3))
    m.block((-7015, 14936, 632), (58, 58, 10))


def _hill_screen(m, cell):
    """A split-bamboo windbreak behind the two pots on the uphill shelf."""
    cane = cell('ContactClamp', 2, 0)
    cord = cell('ContactClamp', 3, 1)
    # Start the screen behind the two planting rims. The shelf turns
    # into the rising hill rather than ending in an exposed back wall.
    m.box(ASHLAR, (-7160, 14940, 552), (416, 96, 134), 1.4, solid=True)
    m.box(STONE, (-7160, 14940, 623), (422, 100, 8), 1.2, solid=True)
    for x in (-7344, -7198, -7052):
        m.box(STONE, (x, 14979, 633), (15, 16, 12), .9)
        m.box(CYPRESS, (x, 14979, 688), (8, 8, 100), .5)
        m.box(CYPRESS, (x, 14979, 739), (11, 11, 4), .65)
    for z in (655, 715):
        m.tube(cane, [(-7359, 14983, z), (-7037, 14983, z)], 3.3, 10)
    for i in range(26):
        x = -7332 + 11*i
        if abs(x+7198) < 8:
            continue
        m.tube(cane, [(x, 14978, 637), (x, 14978, 732+(i*7)%9)], (2.75, 2.1), 8)
        for z in (655, 715):
            # A short lashing crosses the weather face over each rail.
            m.tube(cord, [(x-3, 14985, z-2), (x-3, 14976, z-2),
                          (x, 14975, z), (x+3, 14976, z+2), (x+3, 14985, z+2)], .78, 6)
    m.block((-7198, 14980, 683), (307, 15, 112))
    _herb_sieve(m, cell, hanging=True)
    _herb_sieve(m, cell, hanging=False)


def west_garden(m, course, cell):
    """North Market Alley to the outer stair and CONN_D2_070, facing +Y."""
    # The west end of the apothecary alley meets a shallow square of
    # paving. Keep the open court either side of the route as earth.
    course(m, -7290, -6770, 12974, 13186, 263, 4, depth=42)
    course(m, -7290, -7010, 13186, 13480, 262, 1, depth=44, along_x=False)
    _garden_flight(m, course, 13480, 213, [275+15*i for i in range(9)],
                   (0, 4, 8), upper=False)
    # A 201 cm landing breaks the climb where the lower bank crests.
    course(m, -7346, -6954, 13813, 14014, 399, 3, depth=118)
    for x in (-7327, -6973):
        m.box(ASHLAR, (x, 13913.5, 418), (35, 196, 38), 1.6)
        m.box(STONE, (x, 13913.5, 439), (42, 201, 8), 1.5)
        m.block((x, 13913.5, 421), (40, 201, 44))
    _garden_flight(m, course, 14014, 322, [413+15.5*i for i in range(10)],
                   (0, 3, 6, 9), upper=True)

    # Use a continuous sill bearing under the pier feet and curved stone
    # ring. Separate raised flags support the existing pots and broom at
    # 567 without burying the bottom 7 cm of the wall in the old road.
    course(m, -7530, -6660, 14384, 14498, 560, 5, depth=238)
    m.box(ASHLAR, (-7095, 14550, 434), (870, 104, 224), solid=True)
    for x in (-7385, -7095, -6805):
        m.box(STONE, (x, 14550, 553), (290, 104, 14), .7)
    m.block((-7095, 14550, 553), (870, 104.08, 14))
    course(m, -7530, -6660, 14602, 14892, 560, 6, depth=234)
    course(m, -6660, -6380, 14670, 14892, 560, 7, depth=236)
    for y, length in ((14458, 80), (14640, 76)):
        m.box(STONE, (-6906, y, 561), (242, length, 12), .85, solid=True)
    # Stop the inside guards at the stair cheeks. The garden tender can
    # cross in front of the gate and return behind the lantern hooks.
    for left, right in ((-7540, -7290), (-7010, -6660)):
        _garden_wall(m, left, right, 14382)
        m.box(STONE, ((left+right)/2, 14397, 564), (right-left, 26, 8), .85)
        m.block(((left+right)/2, 14397, 611), (right-left, 26, 102))
        count = round((right-left)/120)
        _rail(m, [(left+14+(right-left-28)*i/count, 14397, 568) for i in range(count+1)])
    # Return the dressed face round the exposed end of the sill, closing
    # the notch between the capping stone and the back of the outer pier.
    for i in range(6):
        joints = [14392, *range(14442 if i%2 else 14494, 14852, 101), 14892]
        for a, b in pairwise(joints):
            m.box(ASHLAR, (-7529, (a+b)/2, 381.5+31*i), (22, b-a-.4, 31), 1.1)
    m.box(STONE, (-7529, 14643, 556), (26, 500, 8), .9)
    m.block((-7529, 14642, 463), (22, 502, 194))
    # A low parapet on the outside turn, beyond the west pier. Its
    # downhill face meets the return stones instead of a thin end cap.
    m.box(ASHLAR, (-7516, 14642, 589), (28, 468, 58), 1.1, solid=True)
    m.box(STONE, (-7516, 14642, 621), (36, 474, 10), 1.5, solid=True)
    m.box(ASHLAR, (-6397, 14814, 591), (34, 156, 62), 1.1, solid=True)
    m.box(STONE, (-6397, 14814, 625), (40, 158, 9), 1.2, solid=True)
    _hill_screen(m, cell)


def _stone_guard(m, posts):
    """Pierced stone rail. Echo the bud finials on the long ridge parapet."""
    for x, y, z in posts:
        m.box(ASHLAR, (x, y, z+7), (24, 24, 14), 1.25)
        m.box(STONE, (x, y, z+50), (16, 16, 72), 1.1)
        m.box(STONE, (x, y, z+87), (22, 22, 6), .9)
        m.tube(STONE, [(x, y, z+h) for h in (90, 93, 96, 102, 108, 111)],
               (9, 7, 5, 8, 5, 1.7), 10)
    for a, b in pairwise(posts):
        def at(t, lift):
            return (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t,
                    a[2]+(b[2]-a[2])*t+lift)
        for h, w in ((20, 11), (29, 8), (73, 9), (79, 12)):
            m.beam(STONE, at(0, h), at(1, h), (w, 7))
        for t in (.25, .75):
            m.beam(ASHLAR, at(t, 31), at(t, 71), (7, 7))
            for h in (32, 70):
                m.beam(STONE, at(t, 51), at(.5, h), (6, 6))


def _pilgrim_stand(m, cell):
    """The pocket beside the pilgrim booth doubles as a cobbler's stall."""
    cane, cord = cell('ContactClamp', 2, 0), cell('ContactClamp', 3, 1)
    # A sloping shoe board on two trestles. The staff rack sits behind it.
    for x in (-63, 63):
        for y, height in ((-19, 43), (19, 55)):
            m.box(CYPRESS, (x, y, height/2), (7, 7, height), .5)
        m.box(CYPRESS, (x, 0, 15), (6, 48, 6), .45)
        m.beam(CYPRESS, (x, -26, 41), (x, 26, 57), (7, 5))
    m.box(CYPRESS, (0, 0, 15), (134, 6, 5), .5)
    m.block((0, 0, 30), (150, 52, 60))
    slope = 16/52

    def on_board(x, y, h):
        return (x, y, 54+slope*y+h)

    # Cut the slats and soles on the same incline, with no steps between
    # slats. Each sole bears across all four boards.
    for y in (-18, -6, 6, 18):
        m.loft([[on_board(x, y+d*half, h)
                 for x, d in ((-76, -1), (76, -1), (76, 1), (-76, 1))]
                for h, half in ((-5, 6), (-.5, 6), (0, 5.6))], CYPRESS)
    m.box(CYPRESS, (0, -24, 48), (155, 4, 9), .65)
    # Three pairs of woven soles, each with a plaited waist and toe loop.
    for pair, centre in enumerate((-46, 0, 46)):
        for side in (-1, 1):
            x = centre+side*8
            def sole(d, h):
                return [on_board(x+u*d, y, h) for u, y in (
                    (-4, -20), (4, -20), (7, -16), (6, -7), (5, 3),
                    (6, 10), (4, 14), (-4, 14), (-6, 10), (-5, 3), (-6, -7), (-7, -16))]
            m.loft([sole(.94, 0), sole(1, 1.7), sole(.95, 3)], cane)
            for y in (-13, -10, -7, -4, 0, 4, 7, 10):
                half = 5.8 if y < -6 else 4.8
                m.tube(cord, [on_board(x-half, y, 3.2), on_board(x+half, y, 3.2)], .6, 5)
            strap = CYPRESS if pair == 1 else cord
            m.tube(strap, [on_board(x+u, y, h) for u, y, h in
                           ((-6, 3, 2), (-4, 1, 8), (0, -6, 9), (4, 1, 8), (6, 3, 2))], 1.25, 7)
            m.tube(strap, [on_board(x, -6, 9), on_board(x, -9, 2)], 1.1, 7)
    for x in (-60, 60):
        m.box(CYPRESS, (x, 51, 59), (7, 7, 118), .6)
    for z in (6, 86):
        for y in (46, 57):
            m.box(CYPRESS, (0, y, z), (139, 5, 7), .5)
    m.block((0, 52, 79), (127, 15, 158))
    for i, x in enumerate((-48, -31, -12, 5, 34, 49)):
        high = (158, 149, 170, 163, 147, 160)[i]
        def grip(h):
            return (x+(x/9)*h/high, 51, h)
        m.tube(cane if i%3 else CYPRESS, [grip(z) for z in (0, high-16, high)], (1.8, 2.4, 2.7), 9)
        m.tube(cord, [grip(high-25), grip(high-5)], 2.8, 9)
        for d in (5, 12, 19, 25):
            m.tube(CYPRESS, [grip(high-d-1), grip(high-d+1)], 3, 8)
        if i in (0, 3, 5):
            u, y, z = grip(high)
            sign = 1 if i == 5 else -1
            m.tube(CYPRESS, [(u+sign*dx, y, z+dz) for dx, dz in
                             ((0, -1), (1, 4), (6, 7), (12, 5), (14, 0))], 2.55, 9)


def _tea_seat(m):
    """A continuous bench backs the exposed side of the tea landing."""
    for left, right in ((990, 1126), (1126, 1308), (1308, 1490)):
        x, length = (left+right)/2, right-left
        m.box(ASHLAR, (x, 13971, 398), (length, 66, 138), 1.25)
        m.box(STONE, (x, 13971, 480), (length, 66, 26), 1.25)
        m.box(STONE, (x, 13971, 496), (length, 69, 8), 1.1)
        for y in (13954, 13974, 13994):
            m.box(CYPRESS, (x, y, 503), (length, 19.7, 6), .75)
        m.block((x, 13971, 417.5), (length, 66, 177))
    for x in (1001, 1126, 1308, 1479):
        m.box(CYPRESS, (x, 13951, 533), (10, 10, 57), .8)
        m.box(CYPRESS, (x, 13951, 561), (14, 14, 5), .6)
    for z in (524, 550):
        m.box(CYPRESS, (1240, 13951, z), (484, 7, 10), .8)
    m.block((1240, 13951, 533), (490, 12, 54))


def tea_steps(m, course, cell):
    """From the ridge to the tea table, across to the booth and wash step."""
    # The lower run turns through a right angle. A straight stair would
    # have ended against the corner of 054. Keep the old pitch stones.
    for i, z in enumerate((365, 379)):
        y = 13912+46*i
        course(m, 362, 768, y, y+46, z, i, depth=z-322)
    course(m, 362, 768, 14004, 14284, 394, 3, depth=72)
    course(m, 432, 760, 14284, 14308, 393, 4, depth=60)
    for i in range(5):
        x, z = 768+44*i, 406+12*i
        course(m, x, x+44, 14004, 14238, z, i, along_x=False, depth=z-330)
        foot, lip = 330, z+14
        for y in (13992, 14250):
            m.box(ASHLAR, (x+22, y, (foot+lip)/2), (44, 24, lip-foot), 1.35, solid=True)

    # Give the guest a full-width turn to each side of the stair. The
    # table faces the wash step on this level, 144 cm below the upper lip.
    course(m, 988, 1744, 14004, 14238, 467, 5, depth=135)
    course(m, 1238, 1744, 14238, 14352, 467, 6, depth=124)
    course(m, 1373, 1725, 14352, 14374, 466, 7, depth=70)
    course(m, 1238, 1373, 14352, 14490, 467, 5, depth=108)
    course(m, 1744, 1972, 14004, 14238, 465, 8, depth=73)
    course(m, 1972, 2328, 14004, 14172, 465, 9, depth=72)
    course(m, 768, 962, 14262, 14490, 409, 3, depth=79)
    with m.frame((862, 14358, 409), 0):
        _pilgrim_stand(m, cell)
    _tea_seat(m)
    course(m, 1490, 1738, 13962, 14004, 454, 4, depth=62)
    course(m, 1490, 1610, 13922, 13962, 441, 5, depth=51)
    for i in range(8):
        y, z = 14238+31.5*i, 483+16*i
        course(m, 988, 1212, y, y+31.5, z, i, depth=z-341)
        foot, lip, rail = 341, z+10, z+95
        for x in (975, 1225):
            m.box(ASHLAR, (x, y+15.75, (foot+lip)/2), (26, 31.5, lip-foot), .85)
            m.block((x, y+15.75, (foot+rail)/2), (26, 31.5, rail-foot))
    for x in (975, 1225):
        _stone_guard(m, [(x, 14253.75+i*31.5, 493+16*i) for i in (0, 3, 7)])
    # Each length follows the kerb height. Hide the first change of
    # grade under a foot block and leave the entire through route clear.
    for left, right, top, bays in ((342, 693, 597, 3), (693, 988, 611, 2),
                                    (1212, 1653, 611, 3)):
        mid = (left+right)/2
        m.box(ASHLAR, (mid, 14503, top+4), (right-left, 26, 10), 1.25)
        m.block((mid, 14503, top+47), (right-left, 26, 100))
        _stone_guard(m, [(left+15+(right-left-30)*i/bays, 14503, top+9)
                         for i in range(bays+1)])


def _potter_wheel(m, cell):
    """Kick wheel with a foot disk, a separate head and an unfinished jar."""
    clay, slip = cell('ContactClamp', 2, 0), cell('ContactClamp', 2, 2)
    m.box(ASHLAR, (0, 0, 5), (44, 44, 10), 1.75)
    m.tube(CYPRESS, [(0, 0, 9), (0, 0, 73)], 5, 12)
    for z, r in ((16, 42), (69, 27)):
        m.tube(CYPRESS, [(0, 0, z+h) for h in (-4, -3, 2, 4)],
               (r-1.5, r, r, r-1.5), 32)
        m.tube(ASHLAR, [(0, 0, z-.6), (0, 0, z+.8)], r+.3, 32)
    # A mortised bearer sits over the flywheel, below the turning head.
    for side in (-1, 1):
        y = side*50
        m.box(CYPRESS, (0, y, 29), (13, 12, 58), .7)
        m.box(CYPRESS, (0, y, 4), (42, 14, 8), .9)
    m.box(CYPRESS, (0, 0, 58), (15, 116, 9), .85)
    m.block((0, 0, 36), (83, 87, 72))

    def loop(r, z):
        return [(r*math.cos(k*math.tau/24), r*math.sin(k*math.tau/24), z) for k in range(24)]

    # Return the lip down the inside. The opening remains visible when
    # descending from the ridge above the wheel.
    m.loft([loop(r, z) for r, z in ((12, 73), (13, 76), (14, 81), (18, 89),
                                    (18.5, 94), (17, 99), (12, 105), (9, 107),
                                    (9, 111), (10, 112), (10, 114), (8, 114),
                                    (7, 110), (7, 106), (15, 98), (16, 93),
                                    (12, 81), (8, 77))], clay)
    for z, r in ((89, 18.05), (94, 18.55), (98, 17.4)):
        rim = loop(r, z)
        m.tube(slip, rim+rim[:1], .44, 6)
    m.block((0, 0, 93), (30, 30, 41))

    # A low stool within reach of the foot disk. Splay each leg from
    # the underside of the seat to a flat foot on the paving.
    for side in (-1, 1):
        for end in (-1, 1):
            m.loft([[(-93+side*d+i, end*d+j, h) for i, j in
                     ((-2, -2), (2, -2), (2, 2), (-2, 2))]
                    for d, h in ((16, 0), (11, 36))], CYPRESS)
        m.box(CYPRESS, (-93+side*14, 0, 15), (3.5, 29, 4), .4)
    m.box(CYPRESS, (-93, 0, 15), (28, 3.5, 4), .4)
    m.tube(CYPRESS, [(-93, 0, z) for z in (36, 37, 41, 42)], (23, 24, 24, 22), 24)
    m.block((-93, 0, 21), (41, 41, 42))


def _drying_bench(m):
    """Open trestle shelf alongside the wheel, for the shop's glazed wares."""
    for x in (-1894, -1850):
        for y in (13502, 13658):
            m.box(CYPRESS, (x, y, 374), (8, 9, 78), .55)
        m.box(CYPRESS, (x, 13580, 356), (6, 168, 6), .4)
    for y in (13502, 13658):
        m.box(CYPRESS, (-1872, y, 406), (61, 10, 12), .7)
    m.box(CYPRESS, (-1872, 13580, 416), (64, 186, 6), .65)
    m.box(CYPRESS, (-1844, 13580, 422), (4, 185, 7), .5)
    m.block((-1872, 13580, 377), (64, 186, 84))


def _offering_frame(m, cell):
    """A tied prayer rack against the wall with a light at the open corner."""
    cane, cord = cell('ContactClamp', 2, 0), cell('ContactClamp', 3, 1)
    for side, x in ((1, -2172), (-1, -1798)):
        m.box(STONE, (x, 14430, 388), (40, 42, 18), 1.75)
        m.box(ASHLAR, (x, 14430, 399), (36, 36, 6), .85)
        m.box(CYPRESS, (x, 14430, 500), (18, 18, 196), .8)
        m.block((x, 14430, 488), (28, 30, 218))
        m.box(CYPRESS, (x, 14430, 598), (32, 32, 9), 1.2)
        m.beam(CYPRESS, (x, 14431, 521), (x+side*59, 14431, 580), (11, 10))
        m.box(CYPRESS, (x, 14430, 611), (47, 34, 10), 1.2)
    m.box(CYPRESS, (-1985, 14430, 582), (413, 19, 12), 1.25)
    m.box(CYPRESS, (-1985, 14430, 607), (406, 20, 10), .9)
    m.box(CYPRESS, (-1985, 14430, 619), (443, 28, 8), 1.1)
    m.block((-1985, 14430, 600), (438, 23, 46))
    m.box(CYPRESS, (-1798, 14369, 592), (17, 154, 14), .7, solid=True)
    m.beam(CYPRESS, (-1798, 14430, 533), (-1798, 14369, 590), 10)
    # The lamp's central hook seats against the arm at 585. The loose
    # plaques hang well behind the offering bowls and the open register.
    m.tube(cane, [(-2176, 14438, 563), (-1792, 14438, 563)], 2, 10)
    for i, x in enumerate((-2110, -2074, -2048, -2007, -1983, -1949, -1922, -1889)):
        length = (13, 21, 9, 19, 13, 9, 23, 12)[i]
        m.tube(cord, [(x-2, 14438, 565), (x, 14438, 563-length),
                      (x+2, 14438, 565)], .85, 6)
        z = 563-length-14
        m.box(cane, (x, 14438, z), (13, 2.5, 30), .65)
        m.box(CYPRESS, (x, 14436.5, z+7), (8, 1, 3), .32)


def potter_turn(m, course, cell):
    """Join North Market Alley to the ridge between 099 and the offering."""
    # Keep the alley edge, both shop sills and the stock of STL_D2_110.
    course(m, -2504, -2130, 13360, 13516, 323, 1, depth=59)
    course(m, -2130, -1820, 13360, 13516, 335, 2, depth=61)
    course(m, -2504, -1820, 13516, 13748, 335, 3, depth=73)
    course(m, -2504, -1820, 13748, 13972, 350, 4, depth=88)
    course(m, -2216, -1820, 13972, 14108, 359, 5, depth=74)
    course(m, -2216, -1820, 14108, 14348, 370, 6, depth=82)
    course(m, -2138, -1836, 14348, 14372, 369, 7, depth=64)
    for x in (-2172, -1798):
        course(m, x-36, x+36, 14348, 14478, 379, 8, depth=72)
    _offering_frame(m, cell)
    _drying_bench(m)
    with m.frame((-2000, 13586, 335), 0):
        _potter_wheel(m, cell)

    # The final tread meets two adjacent kerb levels. It sits flush with
    # the lower one and 16 cm below the raised edge of the next stone.
    for i in range(14):
        y, top = 13972+37*i, 365.5+15.5*i
        course(m, -2484, -2240, y, y+37, top, i, depth=top-269)
        for x in (-2496, -2228):
            foot, lip, guard = 269, top+28, top+91
            m.box(ASHLAR, (x, y+18.5, (foot+lip)/2), (24, 37, lip-foot), 1.2)
            m.block((x, y+18.5, (foot+guard)/2), (24, 37, guard-foot))
    for x in (-2496, -2228):
        posts = [(x, 13990.5+i*37, 393.5+i*15.5) for i in (0, 3, 6, 10, 13)]
        for _, y, z in posts:
            m.box(STONE, (x, y, z+5), (22, 20, 10), .9)
            m.box(CYPRESS, (x, y, z+38), (11, 11, 56), .7)
            m.box(CYPRESS, (x, y, z+66), (15, 15, 5), .55)
        for (_, y, z), (_, v, w) in pairwise(posts):
            for h in (18, 57):
                m.beam(CYPRESS, (x, y, z+h), (x, v, w+h), (10, 8))
            for t in (.42, .58):
                b, c = y+t*(v-y), z+t*(w-z)
                m.box(CYPRESS, (x, b, c+37.5), (5, 6, 39))
    for left, right, top in ((-3050, -2484, 569), (-2240, -1710, 583)):
        m.box(STONE, ((left+right)/2, 14503, top+4), (right-left, 26, 10), .8)
        m.block(((left+right)/2, 14503, top+47), (right-left, 26, 100))
        _rail(m, [(left+13+i*(right-left-26)/4, 14503, top+9) for i in range(5)])


def _ginger_board(m, cell):
    """Preparation table between the pavilion stair and the ginger cart."""
    cane = cell('ContactClamp', 2, 0)
    dark = cell('ContactClamp', 0, 1)
    cord = cell('ContactClamp', 3, 1)
    for x in (-122, 0, 122):
        for y in (-28, 28):
            m.box(CYPRESS, (x, y, 40), (9, 9, 80), .7)
            m.box(STONE, (x, y, 4), (13, 13, 8), .75)
        m.box(CYPRESS, (x, 0, 20), (7, 66, 6), .6)
    for y in (-28, 28):
        m.box(CYPRESS, (0, y, 72), (259, 7, 12), .85)
    m.box(CYPRESS, (0, 0, 83), (276, 81, 6), 1)
    m.block((0, 0, 43), (269, 78, 86))
    # Deep round tea tubs beneath the boards. Leave a dark gap between
    # them so the open legs and low stretchers are clear from the alley.
    for x in (-61, 62):
        m.tube(cane, [(x, 0, h) for h in (0, 6, 47, 50)], (23, 25, 28, 27), 16)
        for h in (9, 39):
            m.tube(CYPRESS, [(x, 0, h-2), (x, 0, h+2)], 25.9+(h-9)*.078, 16)
        m.tube(CYPRESS, [(x, 0, h) for h in (50, 53, 55)], (29, 29, 26), 16)
        m.box(CYPRESS, (x, 0, 57), (19, 6, 5), .7)
    # A small hand mill. The upper face has a handle and an open
    # feed hole through the rotating stone into the lower bed.
    x = -84
    m.tube(STONE, [(x, 0, z) for z in (86, 91, 100, 102)], (29, 32, 32, 30), 24)
    def rim(cx, r, z):
        return [(cx+r*math.cos(i*math.tau/24), r*math.sin(i*math.tau/24), z)
                for i in range(24)]
    m.loft([rim(x, 27, 102), rim(x, 29, 104), rim(x, 29, 119),
            rim(x, 27, 121), rim(x+7, 6, 121), rim(x+7, 5, 118),
            rim(x+7, 5, 102.2)], ASHLAR, top=dark)
    m.tube(CYPRESS, [(x-18, 0, h) for h in (119, 126, 143, 146)], (4, 3, 3, 4), 12)
    m.block((x, 0, 103), (57, 57, 34))
    # The vendor has cut part of one root. The flat slices lie next
    # to the uncut rhizomes on a thick end-grain chopping block.
    m.box(CYPRESS, (26, -4, 90), (96, 54, 8), 1.15)
    for i in range(7):
        u, v = 41+i*3, -19+(i%3)*11
        m.tube(cane, [(u, v, 94), (u, v, 95+i%2)], 4.7, 10)
    for x, y in ((-10, -15), (-8, 2), (9, 13)):
        m.tube(cane, [(x+dx, y+dy, z) for dx, dy, z in
                      ((0, 0, 97), (6, 1, 99), (14, -1, 99), (23, 3, 98), (27, 3, 98))],
               (2.2, 5, 4.5, 5, 2.2), 9)
        m.tube(cane, [(x+12, y, 99), (x+16, y-4, 103), (x+20, y-5, 106)], (4, 4, 2), 8)
    # A stack of sieves. Bind each rim and darken the woven base.
    for i in range(3):
        z = 86+10*i
        m.loft([rim(103, 21, z), rim(103, 24, z+8), rim(103, 24, z+10),
                rim(103, 22, z+10), rim(103, 21, z+5)], cane, top=cord)
        band = rim(103, 24, z+8)
        m.tube(CYPRESS, band+band[:1], .64, 6)


def ginger_court(m, course, cell):
    """A market loop from the pavilion stair to a second flight by the cart."""
    # Work round the existing incense and brazier beds. A single high
    # plane would bury the small stock basket on its own 455 cm stone.
    course(m, 2560, 2840, 13417, 13633, 425, 0, depth=60)
    for i, (y, v, z) in enumerate(((13884, 13985, 439), (13985, 14064, 446),
                                    (14064, 14184, 453), (14184, 14298, 465),
                                    (14298, 14490, 477))):
        course(m, 2808, 3440 if i >= 3 else 3360, y, v, z, i, depth=z-393)
    course(m, 3360, 3716, 13884, 13954, 441, 2, depth=56)
    course(m, 3360, 3716, 13954, 14184, 455, 3, depth=68)
    course(m, 3440, 3590, 14184, 14243, 458, 4, depth=68)
    course(m, 3590, 3644, 14184, 14196, 454.5, 5, depth=68)
    course(m, 3644, 3716, 14184, 14254, 463, 6, depth=68)
    with m.frame((3100, 14403, 477), 0):
        _ginger_board(m, cell)

    # The bank climbs to the east. Turn the joints as the path rises
    # across the front of the cart and then again up the final flight.
    for i, z in enumerate((463, 472, 481)):
        x = 3716+42*i
        course(m, x, x+42, 13954, 14184, z, i, along_x=False, depth=62)
    course(m, 3842, 4100, 13954, 14184, 489, 4, depth=87)
    # Return three short courses around the unguarded outside edge.
    # The uphill end of each course dies into the slope one flag earlier.
    for i, stones in enumerate((
            ((3716, 3758, 450), (3758, 3800, 458), (3800, 3842, 467),
             (3842, 3990, 476), (3990, 4100, 480)),
            ((3758, 3800, 446), (3800, 3842, 454), (3842, 3960, 463),
             (3960, 4030, 471), (4030, 4100, 476)),
            ((3800, 3842, 445), (3842, 3920, 453), (3920, 4000, 462), (4000, 4086, 471)),
    )):
        y = 13916-38*i
        for left, right, z in stones:
            course(m, left, right, y, y+38, z, i, depth=54)
    for i in range(9):
        y, top = 14184+34*i, 504+15*i
        course(m, 3842, 4078, y, y+34, top, i, depth=top-425)
        for x in (3831, 4089):
            foot, lip, guard = 425, top+12, top+98
            m.box(ASHLAR, (x, y+17, (foot+lip)/2), (22, 34, lip-foot), .95)
            m.block((x, y+17, (foot+guard)/2), (22, 34, guard-foot))
    for x in (3831, 4089):
        _rail(m, [(x, 14201+34*i, 516+15*i) for i in (0, 3, 6, 8)])
    for left, right in ((3360, 3842), (4078, 4560)):
        m.box(STONE, ((left+right)/2, 14503, 641), (right-left, 26, 6), .8)
        m.block(((left+right)/2, 14503, 684), (right-left, 26, 96))
        _rail(m, [(left+13+i*(right-left-26)/4, 14503, 644) for i in range(5)])


def east_brow(m, course):
    """Return the last street flags into the rising bank above the tailor."""
    # The crossfall at the toe is 54 cm. Break successive courses into
    # shorter stones uphill so the last riser never spans that whole fall.
    rows = (
        ((14810, 624),),
        ((14810, 613),),
        ((14723, 602), (14810, 618)),
        ((14665, 590), (14746, 606), (14810, 622.5)),
        ((14570, 578), (14629, 584), (14683, 592), (14721, 602),
         (14752, 611), (14782, 619), (14810, 627)),
    )
    for i, stones in enumerate(rows):
        x, start = 5600+40*i, 14490
        for j, (end, level) in enumerate(stones):
            course(m, x, x+40, start, end, level, i+j, along_x=False, depth=level-487)
            start = end
        # Close the high flank facing the alley, with a grip that runs
        # out at the foot of the stairs. Keep the uphill side open.
        top = stones[0][1]+9
        m.box(ASHLAR, (x+20, 14479, (487+top)/2), (40, 22, top-487), 1.1)
        m.block((x+20, 14479, (487+top+87)/2), (40, 22, top+87-487))
    _rail(m, [(5620+40*i, 14479, rows[i][0][1]+9) for i in (0, 2, 4)])
