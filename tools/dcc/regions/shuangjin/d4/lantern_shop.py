"""Fish and flower shades on Lantern Cross, D4 A.

The two sides of a carp share a bamboo skeleton. Narrow, raised half
circles follow the paper skin. Each shade hangs from a two-point bridle.
"""
from math import cos, pi, sin, tau

from build_shuangjin_details import BRASS, CLAY, DISK, IRON, JADE, LINEN, WOOD

from .atelier import HANDS, REED, STRAW, bar, bead, frame, paper_stack, plinth, stud, whole
from .paper_trades import _casing

CINNABAR, IVORY, LEAF, SEA, SLATE = 3, 5, 6, 10, 12


def _carp(m, x, y, z, width, hand, pitch, beam, silk, fins):
    """Lay out the fish along X from the lip to the points of the split tail."""
    k = width/85

    def xyz(u, v, h):
        return (x+hand*k*(u*cos(pitch)-h*sin(pitch)), y+hand*k*v,
                z+k*(u*sin(pitch)+h*cos(pitch)))

    def section(u, v, h, a, b, n=16):
        return [xyz(u, v+a*cos(tau*j/n), h+b*sin(tau*j/n)) for j in range(n)]

    def line(path, r, tone, n=7):
        m.cord([xyz(*p) for p in path], k*r, tone, n)

    # Offset the last three hoops so that the tail flicks up and away.
    body = [(-36, 0, 0, 5, 6), (-31, 0, 1, 9, 11), (-23, 0, 2, 12, 15),
            (-13, 0, 2, 13, 17), (-2, 0, 2, 12.5, 16), (9, 1, 2, 10, 13),
            (19, 2, 2, 6, 8), (25, 2, 3, 3.5, 5), (29, 2.4, 4, 3.1, 5)]
    m.loft([section(*s) for s in body], silk)
    for i in (3, 4, 5, 6, 7):
        hoop = section(*body[i])
        m.cord(hoop+[hoop[0]], k*(.86 if i in (3, 7) else .54), BRASS, 6)
    line([(u, v, h-b) for u, v, h, _, b in body], .91, IVORY)
    line([(u, v, h+b) for u, v, h, _, b in body], .67, WOOD)

    # Fluted lips, a dark centre and a pair of curled barbels.
    for u, radius, tone in ((-36, 5, BRASS), (-37.1, 4.25, CLAY)):
        ring = section(u, 0, 0, radius, radius*1.18)
        m.cord(ring+[ring[0]], k*1.17, tone, 8)
    line([(-35, 0, 0), (-37.39, 0, 0)], 3.48, IRON, 14)
    for sign in HANDS:
        line([(-35, 4*sign, -3), (-38, 7*sign, -6), (-39, 10*sign, -9),
              (-36, 12*sign, -11), (-32, 12*sign, -11.2)], .59, BRASS)
        for a, b, r, tone in ((9.5, 12.42, 5.83, BRASS), (12.3, 12.99, 4.78, LINEN),
                              (12.85, 13.66, 3.09, IRON)):
            line([(-24, sign*a, 5.1), (-24, sign*b, 5.1)], r, tone, 16)
        line([(-24.94, sign*13.3, 6.03), (-24.94, sign*13.88, 6.03)], .96, IVORY)
        line([(-19, sign*8.2, 13.2), (-16, sign*11.68, 8.5), (-15, sign*12.9, 2),
              (-16.3, sign*11.9, -4), (-19.4, sign*9, -9)], .85, fins)
        # Arched scale seams land on the bamboo hoops.
        for j in (3, 4, 5):
            u, v, h, a, b = body[j]
            U, V, H, A, B = body[j+1]
            for i in (-1, 0, 1):
                stitch = []
                for t in (0, .25, .5, .75, 1):
                    theta = (i+t-.5)*.51
                    f = .72-.4*(2*t-1)**2
                    r = a+f*(A-a)
                    stitch.append((u+f*(U-u), v+f*(V-v)+sign*r*cos(theta), h+(b+f*(B-b))*sin(theta)))
                line(stitch, .44, IVORY if i==0 else fins, 6)

        # Layered pectoral fins reach out toward a passing customer.
        m.loft([section(u, sign*v, h, a, b, 8) for u, v, h, a, b in
                ((-14, 10, -3, 1.0, 1.8), (-8, 14, -5, 1.8, 4.6),
                 (0, 18, -8, 1.4, 5.2), (6, 19, -12, .46, .58))], fins)
        line([(-14, sign*10, -3), (-8, sign*15.6, -5), (0, sign*19.3, -8),
              (5.8, sign*19.2, -12)], .48, BRASS)

    # Separate tail lobes and a high pennant-shaped dorsal fin.
    for sign in HANDS:
        m.loft([section(u, v, 4+sign*h, a, b, 8) for u, v, h, a, b in
                ((25, 2, 1, 2.3, 3.8), (32, 3, 3.5, 2.2, 6),
                 (38, 5, 8, 1.5, 6.5), (43, 7, 13, .94, 4.72), (46, 9, 18, .41, .75))], fins)
        for face in HANDS:
            line([(25, 2+face*2, 4+sign), (32, 3+face*2, 4+3.5*sign),
                  (38, 5+face*1.5, 4+8*sign), (43, 7+face, 4+13*sign),
                  (46, 9, 4+18*sign)], .57, BRASS)
    m.loft([section(u, v, h, a, b, 8) for u, v, h, a, b in
            ((-12, 0, 18, .84, 1.5), (-4, 0, 19, 1.82, 5.6),
             (6, 1, 18, 1.4, 6.6), (15, 2, 13, 1.1, 5.15), (21, 2, 11, .42, .56))], fins)
    line([(-12, 0, 19), (-4, 0, 24.5), (6, 1, 24.54), (15, 2, 18), (21, 2, 11)], .53, BRASS)
    ring = (x, y, beam-5)
    for u, v, h in ((-14, 0, 18), (17, 2, 10)):
        m.cord([xyz(u, v, h), ring], .49, WOOD)
    m.cord([ring, (x, y, beam+.17)], .72, IRON)
    bead(m, (x, y, beam-6), 1.63, BRASS)


def carp_arch(m):
    w, d, h = m.size
    plinth(m, 0, w, d, h=5.9)
    for s in HANDS:
        x = s*47
        m.block((x, 0, 5.6), (7, 26, 6), WOOD)
        m.block((x, 0, 11.3), (4.56, 4.57, 49), CINNABAR)
        for z in (10.4, 17, 52, 58):
            m.block((x, 0, z), (5.5, 5.5, 1.66), BRASS, .23)
        for z in (0, 5.8):
            m.cord([(s*u, 0, v+z) for u, v in ((47, 54), (46.2, 61), (41, 66),
                    (28, 70.5), (12, 73), (0, 73.5))], 2.22, WOOD, 10)
        for a, b in ((27, 69), (36, 66)):
            m.block((s*a, 0, b), (2.85, 3, 9), CINNABAR, .34)
    m.block((0, 0, 70), (10, 6, 12), WOOD)
    stud(m, 0, -3, 76, 3, BRASS)
    _carp(m, -3, 0, 31.5, 81, 1, .088, 70.6, CINNABAR, CLAY)
    m.hulls.extend([((0, 0, 0), (w, d, 10)), ((0, 0, 10), (99, 22, 51)),
                    ((0, 0, 61), (79, 7, 17))])


def river(m):
    w, d, h = m.size
    frame(m, 7.48)
    for z in (10, 46, 112):
        m.block((0, 0, z), (w-9, d-10, 4))
        m.block((0, -d/2+4.8, z+.44), (w-14, 2, 2.83), SEA)
    for s in HANDS:
        m.block((s*(w/2-7), 0, 10), (3.6, d-12, h-20))
        for z in (113, 184):
            bar(m, (s*(w/2-8), -12, z-13), (s*(w/2-21), -12, z), 3.6, 3.6)
        for i, tone in enumerate((IVORY, SEA, CINNABAR)):
            paper_stack(m, s*26, 0, 13.89+10.5*i, 48, 38, 10.55, (tone, LINEN))
    _carp(m, -4, 0, 146, 94, 1, .095, 189.5, CINNABAR, CLAY)
    _carp(m, 5, 0, 74.5, 91, -1, -.12, 112.4, IVORY, SEA)
    whole(m)

def bending(m):
    """Steam-bent bamboo held against the same stop at three different spans."""
    w, d, h = m.size
    m.block((0, 0, 0), (w, d, 3.64), WOOD)
    for sign in HANDS:
        m.block((sign*34, 0, 3.51), (6, d-3, 4.33), REED)
        m.block((sign*23, 11, 3.6), (5, 7, 12.84), WOOD)
    m.cord([(-30, 11, 15), (30, 11, 15)], 1.68, STRAW, 12)
    for i, radius in enumerate((19.3, 15.2, 11.8)):
        y = 7+4*i
        # The narrow strap goes right through each opening.
        m.block((-8, y, 3.55), (29, 3.75, 3.32), WOOD, .32)
        m.hoop((-8, y, 6.7+radius), (radius, radius), 1.17, REED, True)
        for s in HANDS:
            m.spin((-8+13*s, y, 5), (2.54, 2.54, 9), DISK, BRASS, 10)
    # A sheaf of splints, wrapped at both ends and lying across the board.
    for row in range(3):
        for j in range(7-row):
            m.cord([(-32.4, j*1.94-16+row, 4.55+row*1.62),
                    (32.4, j*1.94-16+row, 4.55+row*1.62)], 1, STRAW if j%3 else REED)
    for x in (-21, 22):
        m.cord([(x, v, z) for v, z in ((-19, 3.45), (-17, 6.3), (-14, 8.8),
                (-8, 8.8), (-5, 6.7), (-3, 3.45))], .97, 13, 10)
    m.hulls.extend([((0, 0, 0), (w, d, 10)), ((-3, 11, 10), (55, 13, 32))])


def lotus(m):
    """An open pink flower lantern around a cream paper bud."""
    m.spin((0, 0, 0), (31, 30, 23),
           ((.94, 0), (1, .08), (.86, .17), (.78, .18), (.71, .32),
            (.28, .47), (.25, .83), (.57, .94), (.52, 1)), WOOD, 32, .08)
    for z, d in ((2.65, 28), (7, 21), (12, 9.15), (19, 10.5), (22, 18.5)):
        m.spin((0, 0, z), (d, d, 1.34), DISK, BRASS, 24)
    _casing(m, 0, 0, 22.61, 18.8, 32, (IVORY, LINEN),
            ((.53, 0), (.93, .28), (1, .62), (.61, .96), (.44, 1)), 8)
    for layer, (count, flare, rise, tones) in enumerate((
            (8, 1, 16.9, (SEA, LEAF)), (9, .94, 28.3, (CINNABAR, CLAY)), (7, .69, 36, (7, IVORY)))):
        for i in range(count):
            theta = tau*(i+.39*layer)/count
            rings, mid = [], []
            for radius, half, thickness, z in ((5.78, 1.8, 1, 0), (12.7, 5, 1.65, .16),
                                              (19, 7.27, 1.68, .51), (21.8, 5.3, 1.24, .78),
                                              (22.8, 2.18, .79, .94), (24.4, .51, .47, 1)):
                r = radius*flare
                h = 22.38+z*rise
                rings.append([((r+u*thickness)*cos(theta)-v*half*sin(theta),
                               (r+u*thickness)*sin(theta)+v*half*cos(theta), h)
                              for u, v in ((1, 0), (0, 1), (-1, 0), (0, -1))])
                mid.append(rings[-1][0])
            m.loft(rings, tones[i % 2])
            m.cord(mid, .42, BRASS, 6)
    m.cord([(0, 0, 54), (0, 0, 58)], .85, WOOD)
    m.hoop((0, 0, 61), (4, 3.75), .77, BRASS, True)
    m.hulls.extend([((0, 0, 0), (28, 24, 9)), ((0, 0, 9), (13, 13, 14)),
                    ((0, 0, 23), (42, 38, 29))])


def _palace(m, x, z, trim, silk, rail):
    """Gilded corners and three tassels below a flared six-panel crown."""
    _casing(m, x, 0, z, 41, 48, (silk, IVORY), ((.79, 0), (1, .18), (1, .92), (.88, 1)), 6)
    for sign in HANDS:
        for y in (-17.92, 17.92):
            m.block((x+sign*10.24, y, z+6), (2.11, 2.14, 40), trim, .25)
            for h in (12, 38):
                m.block((x+sign*8.2, y, z+h), (5.49, 1.93, 2.36), BRASS, .26)
    for off, d, tone in ((-5, 37, WOOD), (-2, 41, BRASS), (44, 44, WOOD), (46, 47, trim)):
        m.spin((x, 0, z+off), (d, d, 3.65), DISK, tone, 6)
    m.spin((x, 0, z+49), (45.5, 45.5, 14.68),
           ((1, 0), (.94, .12), (.57, .37), (.32, .78), (.17, 1)), trim, 6)
    for i in range(6):
        a = i*tau/6
        m.cord([(x+u*cos(a), u*sin(a), z+h) for u, h in
                ((23.5, 48), (20.9, 51), (13.1, 55), (7.2, 60), (3.4, 63))], .74, BRASS)
        if i%2==0:
            u, v = x+17*cos(a), 17*sin(a)
            m.cord([(u, v, z-2.7), (u, v, z-13.6)], .68, WOOD)
            bead(m, (u, v, z-10), 2.5, BRASS)
            m.spin((u, v, z-29), (6.68, 6.68, 16.6),
                   ((1, 0), (.9, .49), (.46, .93), (.54, 1)), trim, 16, .23)
    m.cord([(x, 0, z+62), (x, 0, rail)], 1.08, IRON, 10)
    bead(m, (x, 0, z+62.2), 3.85, BRASS)


def palace_stand(m):
    w, d, h = m.size
    frame(m, 7.1)
    for z in (10, 48, 171):
        m.block((0, 0, z), (w-8, d-11, 3.7), SEA)
        m.block((0, -d/2+5.3, z+.92), (w-17, 1.98, 1.47), BRASS, .23)
    m.block((0, 0, 172), (w-17, d-13, 16.21), WOOD)
    for i in range(9):
        m.block(((i-4)*12, -20.5, 175.5), (10.6, .93, 10.68), SEA, .35)
        stud(m, (i-4)*12, -21, 180.94, 1.58)
    for s in HANDS:
        _palace(m, s*28, 94+s*7, SEA if s<0 else CINNABAR, LEAF if s<0 else 7, 171.4)
        # Keep each colourway in a three-two-one stack between stops.
        # Faceted rolls nest on both rolls below, with their cores visible.
        for j, u in enumerate((14, 42)):
            for row in range(3):
                z = 17.6+row*7
                for i in range(3-row):
                    x = s*(u+(i-1+row*.5)*8.24)
                    m.cord([(x, -17.4, z), (x, 18, z)], 4.28,
                           (CINNABAR, IVORY, SEA, LINEN)[(row+j)%4], 16)
                    m.cord([(x, -18.45, z), (x, -16.4, z)], 1.76, WOOD)
    for x in (-55, -28, 0, 28, 55):
        m.block((x, 0, 13.4), (2.84, d-16, 34.75), WOOD)
    m.block((0, -19, 13.3), (w-17, 1.6, 3.5), WOOD, .29)
    whole(m)


PIECES = {38: carp_arch, 39: river, 40: bending, 41: lotus, 42: palace_stand}
