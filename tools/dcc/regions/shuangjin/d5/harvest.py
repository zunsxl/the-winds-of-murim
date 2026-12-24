"""South Orchard Cross harvest tools, in cm. Local -Y faces the working aisle."""

from math import cos, pi, sin, tau
from random import Random

from mathutils import Vector

from build_shuangjin_doors_props import (
    BUD, CANE, PLANK, SIDES, STRAW, WOOD, cell, circle,
)
from .persimmon import GOLD, HONEY, LEAF, RIPE, RUSSET, Z, blade, crop, direction, persimmon


WICKER = cell(8, 2)
CORD = crop(759, 928, 192, 114)
BAND = crop(1272, 1279, 302, 288)
INDIGO = crop(1817, 738, 371, 379)
LACQUER = crop(1816, 1741, 211, 208)
GLAZE = cell(1, 2)
BAMBOO = crop(772, 1274, 341, 119)
END_GRAIN = cell(11, 2)
SKIN = crop(244, 1796, 9, 10)
NECTAR = crop(484, 1756, 10, 10)


def hoop(m, stock, p, radius, wire, n=28):
    """A bent hoop without caps or an overlap at the last turn."""
    body = []
    for a, b in circle(n):
        ring = [Vector(p)+Vector((a*(radius+u*wire), b*(radius+u*wire), v*wire))
                for u, v in circle(6)]
        body.append(m.points(ring))
    for i in range(n):
        a, b = body[i-1], body[i]
        for j in range(6):
            m.face(stock, (a[j-1], b[j-1], b[j], a[j]))


def loop(m, mat, path, r=.42):
    m.line(mat, [*path, path[0]], r, 5)


def tie(m, p, radius, *, axis=0, turns=3, cord=CORD):
    """A tight spiral about a mortised rung, yoke end or bamboo tenon."""
    vectors = (Vector((1, 0, 0)), Vector((0, 1, 0)), Z)
    along, u, v = (vectors[(axis+j) % 3] for j in range(3))
    path = []
    for k in range(12*turns+1):
        a = tau*k/12
        path.append(Vector(p)+radius*(u*cos(a)+v*sin(a))+along*(k/12-turns*.5)*.93)
    m.line(cord, path, .52, 4)


def woven(m, xy, floor, radius, height, *, shallow=False, ribs=18):
    """Weave over a tapered bottom with an open lip and a radial base chart."""
    x, y = xy
    h, r = height, radius
    base = r*(.87 if shallow else .72)
    profile = [(0, base-.6), (.6, base+.5), (.18*h, base+1.3),
               (.73*h, r-1.35), (h-1.6, r-.51), (h, r-.32),
               (h, r-1.91), (h-1.6, r-1.95), (.31*h, base+.43), (1.62, base-1.4)]
    first = len(m.faces)
    n = 36
    m.turn(WICKER, (x, y), [(floor+z, size) for z, size in profile], n)
    a, b, c, d = WICKER[1]
    uv = [((a+c)/2+u*(c-a)/2, 1-(b+d)/2+v*(d-b)/2) for u, v in circle(n)]
    m.uvs[first] = uv[::-1]
    m.uvs[first+1] = uv
    # Project a strip of the rim along each of the four quadrants.
    for j in range(len(profile)-1):
        for i in range(n):
            start = first+2+j*n+i
            m.uvs[start] = [(a+(i % 9+du)*(c-a)/9, 1-b-.016-(j+dv)*.009)
                             for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1))]
    hoop(m, BAMBOO, (x, y, floor+h-.32), r-1.1, 1.36, 36)
    hoop(m, LACQUER, (x, y, floor+1.73), base+.48, .83, 36)
    for i, (u, v) in enumerate(circle(ribs)):
        path = [(x+u*size, y+v*size, floor+z) for z, size in (
            (.96, base-.15), (.21*h, base+1.57), (.72*h, r-.81), (h-.6, r+.12),
            (h+.6, r-.6), (h+.44, r-1.87), (h-1.26, r-2.04))]
        m.line(BAND if i % 3 == 0 else CANE, path, .56, 5)
    if not shallow:
        for j in range(6):
            t = (j+.5)/6
            z = (.21+.53*t)*h
            perimeter = []
            for i, (u, v) in enumerate(circle(ribs*2)):
                size = base+1.28+(r-base-1.88)*t+.46*cos(i*pi*.5+pi*j)
                perimeter.append((x+u*size, y+v*size, floor+z))
            loop(m, STRAW if j % 2 else BAMBOO, perimeter, .57)


def tool_ladder(m):
    """Spreading stiles, tenoned rungs and a single pivoting rear prop."""
    def stile(side, z):
        return (side*(37-.079*z), -45+.243*z, z)

    for side in SIDES:
        x, y, _ = stile(side, 0)
        m.turn(WOOD, (x, y), [(0, 3.82), (2, 3.95), (7, 3.7)], 9)
        top = 234+side*3
        m.line(WOOD, [stile(side, z) for z in (3, 82, 171, 226, top)],
               (3.89, 3.7, 3.3, 3.08, 2.7), 11)
        for z in (13, 121, 228):
            tie(m, stile(side, z), 3.92-z*.0027, axis=2, turns=3)
        for j in range(5):
            m.block(stile(side, 22+j*44), (9, 15, 44))

    for i in range(8):
        z = 23+i*26.5
        half, y, _ = stile(1, z)
        m.line(PLANK, [(x, y, z) for x in (-half-5, -half-3, 0, half+3, half+5)],
               (2.3, 2.85, 2.95, 2.85, 2.3), 10)
        m.block((0, y, z), (half*2, 6.3, 5.9))
        for side in SIDES:
            x = side*(half+4.85)
            m.line(END_GRAIN, ((x, y, z), (x+side*.36, y, z)), 2.05, 9)
            tie(m, (side*(half-4.82), y, z), 2.98, turns=2)
            for offset in SIDES:
                loop(m, CORD, [(side*(half+offset*1.8+3.3*u), y+4.43*v, z+3.73*u)
                               for u, v in circle(10)], .44)

    # The hind leg shares the pivot at the head, with a low spreader
    # cord to each foot. A shoulder bag hangs from the outside of the stile.
    x, y, z = stile(1, 218)
    m.line(WOOD, ((-x-4, y, z), (x+4, y, z)), 3.51)
    m.line(PLANK, [(0, 52, 4), (0, 34, 104), (0, y, z), (0, y-2, 225)],
           (4.68, 4.18, 4.02, 3.5), 10)
    m.turn(WOOD, (0, 52), [(0, 4.85), (3, 4.85), (7, 4.36)], 9)
    for side in SIDES:
        tie(m, (side*5, y, z), 3.65, turns=3, cord=BAND)
        m.line(CORD, (stile(side, 61), (side*16, 6, 55), (0, 42, 61)), .73, 6)
    for j in range(5):
        m.block((0, 48-8.9*j, 22+j*44), (9, 15, 44))
    tie(m, (0, 42, 61), 4.79, axis=2, turns=4)
    picking_bag(m, stile(-1, 129))


def picking_bag(m, pin):
    x, y, z = pin
    base = Vector((x-10, y+4, z-49))
    m.loft(INDIGO, [[base+Vector((w*u, d*v, h+sin(2*u+v)*.93))
                     for u, v in circle(16)] for w, d, h in (
                         (7, 5, 0), (11, 7, 3), (12, 8, 10), (9, 6, 24),
                         (9.5, 6.5, 26), (7.9, 5.3, 26), (6.5, 4.3, 16))])
    for h in (23, 26):
        loop(m, CORD, [base+Vector((9.32*u, 6.21*v, h+sin(2*u+v)*.93)) for u, v in circle(16)], .52)
    for side in SIDES:
        m.line(BAND, [base+Vector((-6, side*4, 24)), base+Vector((-2, side*3, 39)),
                      (x-1, y+2, z), base+Vector((7, side*3, 25))], .86, 6)
    m.block(tuple(base+Z*12), (18, 13, 24))


def pannier(m, x, rng):
    """The paired split-bamboo baskets share a yoke, but are filled separately."""
    woven(m, (x, 0), 0, 27, 35, ribs=16)
    m.block((x, 0, 17), (39, 39, 34))
    m.block((x, 0, 36), (34, 34, 6))

    # A layer of straw under the visible crown of fruit.
    m.turn(STRAW, (x, 0), [(1, 18), (21, 23), (29.9, 24.2)], 24)
    for radius, count, height in ((0, 1, 37.15), (9.19, 6, 37.1), (18.92, 12, 36.75)):
        for i in range(count):
            angle = tau*i/count+.12*x+.09+rng.uniform(-.025, .025)
            point = Vector((x, 0, height+rng.uniform(-.16, .16)))+direction(angle)*radius
            persimmon(m, point, rng.uniform(4.56, 4.78), rng.choice((RIPE, RIPE, RUSSET)))
    for j in range(6 if x < 0 else 4):
        d = direction(tau*j/6+.12*x+pi/6+.09)
        p = Vector((x, 0, 42.67))+d*8.9
        persimmon(m, p, 4.56, RIPE if j % 4 else GOLD)
    if x < 0:
        persimmon(m, (x, .46, 43), 4.67, RUSSET)
    for theta in ((-1.14, -1.67, 2.07) if x < 0 else (.68, 1.36)):
        d = direction(theta)
        p = Vector((x, 0, 35.9))+d*14
        m.line(BUD, (p-Z*1.75, p+d*12+Z*3.3), .37, 6)
        blade(m, LEAF, p, p+d*16+Z, direction(theta+pi/2)*4.2, 4.2, 0)

    # Four ropes pass under the heel ring and bind to the yoke.
    for u, v in circle(4):
        q = Vector((x, 0, 0))
        d = Vector((.71*(u+v), .71*(u-v), 0))
        path = [q+Z*z+d*r for r, z in ((16, 1.8), (20, 2.4), (27.44, 34), (26.71, 36.7),
                                      (3.1, 75.5), (.35, 80.4))]
        m.line(CORD, path, .91, 7)
        m.line(BAND, (path[2]-d*5.2-Z*2.3, path[2]+Z, path[3]+d*1.2,
                      path[2]-Z*3), 1.16, 7)
    tie(m, (x, 0, 80), 2.92, turns=5)
    m.line(BAND, [(x-4, 0, 77), (x-3, .6, 72), (x+3, .5, 71),
                  (x+4, 0, 78)], 1.15, 6)


def carry(m):
    """Bowed shoulder pole with a padded grip and raised stops at the knots."""
    rng = Random(6105)
    for side in SIDES:
        pannier(m, 61*side, rng)
        x = 66*side
        m.line(WOOD, [(x, 0, 77), (x, .26, 85)], (1.51, .92))
        tie(m, (71*side, 0, 78.5), 2.47, turns=3, cord=LACQUER)
        m.block((51*side, 0, 81), (45, 5.5, 6.7))
    m.line(PLANK, [(x, 0, h) for x, h in ((-78, 78), (-64, 79.7), (-30, 84.5), (-7, 86),
                                           (7, 86), (30, 84.5), (64, 79.7), (78, 78))],
           (2.13, 2.94, 3.06, 3.22, 3.25, 3.05, 2.85, 2.18), 12)
    m.line(INDIGO, ((-14, 0, 85.31), (0, 0, 86.07), (14, 0, 85.31)), 3.8, 12)
    for side in SIDES:
        tie(m, (10.5*side, 0, 85.61), 3.97, turns=3)
    m.block((0, 0, 85), (57, 6, 7))


def stool_leg(m, mat, start, end, width, depth):
    """Tapered square timber with arrises and small flats at each end."""
    a, b = Vector(start), Vector(end)
    rings = []
    for t, inset in ((0, 1.15), (.067, .15), (.68, -.45), (.97, 0), (1, 1)):
        w, d = width/2-inset, depth/2-inset
        q = a.lerp(b, t)
        r = .67
        rings.append([q+Vector((x, y, 0)) for x, y in (
            (-w+r, -d), (w-r, -d), (w, -d+r), (w, d-r),
            (w-r, d), (-w+r, d), (-w, d-r), (-w, -d+r))])
    m.loft(mat, rings)
    m.block(tuple((a+b)*.5), (width+.76*abs(a.x-b.x), depth+.76*abs(a.y-b.y), b.z-a.z))


def stud(m, p, face, r=1.35, mat=END_GRAIN):
    p, face = Vector(p), Vector(face)
    m.line(mat, (p-face*.62, p+face*.35, p+face*.52), (r, r, r*.79), 9)


def cut_fruit(m, p, r, thickness, angle, skin=SKIN, flesh=RIPE):
    """Cut across the core. An uneven rind and a few lanes of pith."""
    x, y, z = p
    t = z+thickness
    m.turn(skin, (x, y), [(z, r*.93), (z+.25, r), (t-.2, r*1.015), (t, r*.96)], 14)
    m.turn(flesh, (x, y), [(t-.23, .91*r), (t+.06, .90*r), (t+.21, .26*r)], 14)
    m.turn(HONEY, (x, y), [(t+.14, .26*r), (t+.29, .19*r)], 7)
    q = Vector((x, y, t+.24))
    for i in range(6):
        a = angle+i*tau/6
        d = direction(a)
        seam = HONEY if i % 3 else SKIN
        m.line(seam, (q+.09*r*d, q+.37*r*d-Z*.044, q+(.63+.061*cos(a))*r*d-Z*.12),
               (.066, .227 if i % 3 == 0 else .115, .064), 5)


def half_slice(m, p, angle, r, mat=RIPE):
    """Cut end of a smaller fruit, tipped just off the grain of the tray."""
    p = Vector(p)
    arc = [direction(angle+pi*j/9) for j in range(10)]
    for stock, sections in ((SKIN, ((0, .95), (.86, 1), (1.54, .976))),
                            (mat, ((1.45, .88), (1.67, .87)))):
        m.loft(stock, [[p+Z*z+r*w*d for d in arc] for z, w in sections])
    for j in (1, 4, 6, 8):
        m.line(HONEY if j != 4 else RUSSET, (p+Z*1.58, p+Z*1.74+arc[j]*r*.34,
                                             p+Z*1.62+arc[j]*r*.64), (.19, .31, .081), 6)


def stand(m):
    """Portable low stand supporting the woven drying surface at four points."""
    for side in SIDES:
        for flank in SIDES:
            stool_leg(m, WOOD, (36*side, 34*flank, 0), (32*side, 24*flank, 36.7), 6.1, 6.5)
            stud(m, (36.4*side, 28*flank, 16), (side, 0, 0), 1.15)
            stud(m, (32*side, 27.6*flank, 33), (0, flank, 0), 1.04)
        m.box(PLANK, (side*34, 0, 16), (5, 68, 5.7), .62)
        m.box(WOOD, (0, side*24, 33.5), (112, 7, 7.5))
        m.box(WOOD, (side*32, 0, 29.2), (5, 58, 5.7), .9)
        for flank in SIDES:
            tie(m, (side*43, 24*flank, 33.5), 4.56, turns=3, cord=BAND)
    m.box(PLANK, (0, 0, 16.1), (78, 5, 5), .66)
    m.block((0, 0, 31), (84, 65, 12))
    m.block((0, 0, 42), (78, 78, 10))
    woven(m, (0, 0), 37, 53, 10, shallow=True, ribs=24)
    rng = Random(315)
    for distance, count, phase in ((0, 1, .4), (11.3, 6, 0), (22.9, 13, .08), (34.9, 19, .22)):
        for j in range(count):
            if (count, j) in ((13, 9), (19, 11), (19, 13), (19, 14)):
                continue
            d = direction(phase+j*tau/count+rng.uniform(-.009, .009))
            p = d*(distance+rng.uniform(-.41, .41))+Z*38.55
            cut_fruit(m, p, rng.uniform(4.23, 4.91), rng.uniform(1.12, 1.93),
                      rng.uniform(0, pi), SKIN, rng.choice((NECTAR, RIPE, RIPE, RUSSET)))
    half_slice(m, (-8.6, -35.4, 38.55), .59, 4.72)
    half_slice(m, (2, -33, 38.55), 3.25, 4.1, RUSSET)


def bench(m):
    """Two trestles with housed rails, a shelf and a three-board top."""
    for side in SIDES:
        x = side*58
        for flank in SIDES:
            stool_leg(m, WOOD, (x+side*5, flank*27, 0), (x, flank*24, 82), 8.4, 8)
            stud(m, (x, 28.55*flank, 72), (0, flank, 0), 1.3)
            stud(m, (66.22*side, 26*flank, 17), (side, 0, 0))
            m.line(WOOD, ((42*side, 23*flank, 69), (x, 24*flank, 46)), 3.38, 7)
        m.box(WOOD, (x, 0, 75.7), (6.6, 61, 9))
        m.box(WOOD, (62*side, 0, 17), (7.5, 63, 7.4))
        m.box(WOOD, (0, side*24, 74.2), (129, 6.5, 12.3))
        m.box(PLANK, (0, side*11.4, 22.2), (139, 22.5, 3.5), .58)
    for j in range(3):
        m.box(PLANK if j != 1 else WOOD, (0, (j-1)*23, 83), (153-j, 22.8, 6), .67)
    m.block((0, 0, 22.2), (136, 44, 3.5))
    m.block((0, 0, 73), (125, 50, 14))
    m.block((0, 0, 83), (152, 68, 6))

    # The pan sits on the shelf. A raised handle clears the lip and
    # two spare rolls fit next to it instead of filling in the frame.
    woven(m, (29, 0), 23.92, 21, 25, ribs=13)
    m.line(BAMBOO, ((10, 0, 44), (10, 0, 51), (17, 0, 60), (29, 0, 64),
                    (41, 0, 60), (48, 0, 51), (48, 0, 44)), 1.16, 8)
    for side in SIDES:
        tie(m, (29+18.8*side, 0, 51), 1.42, axis=2, turns=3)
    m.block((29, 0, 36), (33, 34, 24))
    for offset in (-9, 8):
        m.line(STRAW, ((-47, offset, 30.7), (-22, offset, 31.01), (-2, offset, 30.7)),
               (6.99, 7.65, 7.2), 15)
        for x in (-41, -11):
            tie(m, (x, offset, 30.77), 7.48, turns=2, cord=BAND)
        for d, end in ((-1, -47), (1, -2)):
            spiral = [(end+d*.24, offset+t*.29*cos(1.5*t), 30.7+t*.29*sin(1.5*t))
                      for t in (j*.41 for j in range(54))]
            m.line(CANE, spiral, .42, 5)
    m.block((-24, 0, 31), (45, 30, 14))


def towel(m):
    """The dry end lies across the top. The outer edge hangs off the apron."""
    contour = [(-14, 86.27), (-21, 86.39), (-31, 86.68), (-33.8, 86.74),
               (-35.1, 85.7), (-35.6, 83), (-35.9, 73), (-35.2, 64), (-36, 57)]
    def fold(t, j, face):
        x = -57+t*19
        y, z = contour[j]
        k = max(0., min(1., (j-3)/2))
        ripple = (.15+.81*k)*cos(t*13+j*.24)
        return x+j*.34, y-k*(face*.24+ripple), z+(1-k)*(face*.24+ripple)+k*t*1.7

    m.shell(INDIGO, 14, [i/8 for i in range(9)], fold)
    for t in (.1, .9):
        m.line(CORD, [fold(t, j, 1.07) for j in range(9)], .18, 5)
    for j in range(11):
        p = Vector(fold(j/11+.04, 8, 0))
        m.line(INDIGO, (p+Z*.44, p, p-Z*(1.6+.72*cos(j))), .25, 5)


def crock(m, xy, top, radius):
    contour = [(0, .46), (.04, .55), (.14, .56), (.17, .64), (.49, .88),
               (.77, .955), (.88, 1), (.91, .985), (.92, .93),
               (.8, .88), (.52, .8), (.22, .52), (.19, .44)]
    index = len(m.faces)
    m.turn(GLAZE, xy, [(top+z*radius, r*radius) for z, r in contour], 32)
    m.smooth.update(range(index+2, len(m.faces)))
    for z, r in ((.72, .946), (.87, .99)):
        hoop(m, INDIGO, (*xy, top+z*radius), r*radius, .39, 32)
    hoop(m, LACQUER, (*xy, top+.076*radius), radius*.545, .45, 32)


def coil(m, p, r, spin):
    # Curl of trimmed rind, changing radius and pitch as it leaves the bowl.
    rings = []
    for j in range(44):
        t = j/43
        d = direction(spin+t*9.5)
        q = Vector(p)+d*r*(1-.27*t)+Z*(1.3+t*5.9)
        rings.append([q+d*w+Z*h for h, w in ((-1.3, -.3), (1.3, -.3), (1.3, .3), (-1.3, .3))])
    m.loft(RIPE, rings)


def sorter(m):
    """Sorting bench between the fork and the high drying rack."""
    bench(m)
    towel(m)
    # Quarter-sawn block with a pressed hoop around the bark.
    m.turn(WOOD, (-8, -4), [(85.9, 20), (87.5, 22.1), (93, 22.35),
                            (94.8, 21.63), (95, 21)], 29)
    hoop(m, BAND, (-8, -4, 89), 22.04, .85, 29)
    m.turn(END_GRAIN, (-8, -4), [(94.23, 21), (95.22, 21.02), (95.46, 20.31)], 29)
    m.block((-8, -4, 90), (36, 36, 9))
    # Blossom ends and strips of rind in the crock, not on the floor.
    crock(m, (-51, 9), 85.94, 17.4)
    m.block((-51, 9, 93.5), (27, 27, 15))
    for i in range(5):
        a = tau*i/5
        coil(m, (-51+5.91*cos(a), 9+5.9*sin(a), 88.5), 3.8+.37*cos(4*a), a)
        persimmon(m, (-51+7.27*cos(a), 9+7.21*sin(a), 98+i*.77),
                  4.1, RUSSET if i % 2 else RIPE)
    coil(m, (-50.5, 9, 95.4), 4.15, 1)
    coil(m, (-62, 12, 96.1), 4.15, 3)
    coil(m, (-15.8, 3, 95.18), 4.22, 5.67)
    cut_fruit(m, (-20, -10, 95.38), 4.19, 1.63, .4)
    cut_fruit(m, (-10.4, -12, 95.39), 4.6, 1.85, .8, SKIN, NECTAR)
    half_slice(m, (1.5, -11.3, 95.38), .28, 4.65)
    persimmon(m, (-2, 4, 102.8), 4.77)
    # A short wooden scoop set along the rear of the board.
    m.line(WOOD, ((-16, 24, 87.52), (-14, 23.8, 87.54),
                  (7, 23.87, 88), (17, 24, 89.54)), (1.64, 1.88, 1.31, 1.57))
    m.turn(CANE, (21, 24), [(85.97, 3.85), (87.5, 4.8), (90, 6.1), (90.6, 5.33),
                             (88, 4.26), (86.81, 3.4)], 18)

    # Second basket still in use with a tall bent handle.
    woven(m, (46, 0), 85.92, 22.45, 14.1, shallow=True, ribs=17)
    m.turn(STRAW, (46, 0), [(87.41, 18), (92, 19.25)], 21)
    for radius, number, h in ((0., 1, 98.61), (8.44, 6, 98.36), (16.11, 11, 98.32),
                               (7.02, 5, 103.3)):
        for j in range(number):
            a = j*tau/number+radius*.31
            persimmon(m, (46+cos(a)*radius, sin(a)*radius, h), 4.38,
                      RUSSET if j % 4 == 1 else RIPE)
    m.line(BAMBOO, [(46, v, h) for v, h in (
        (-21, 96), (-21, 103), (-18, 111), (-10, 116), (0, 118),
        (10, 116), (18, 111), (21, 103), (21, 96))], 1.34, 10)
    for side in SIDES:
        tie(m, (46, side*21, 101.46), 1.55, axis=2, turns=4)
    m.block((46, 0, 94.5), (37, 37, 18))
    # Spare pair in front, below the tray's sight line.
    persimmon(m, (19, -21, 93.51), 4.84)
    persimmon(m, (30, -25, 92.79), 4.46, RUSSET)


def trestle(m):
    """Long through-tenons and daubs of dark finish at the ends of the rack."""
    for side in SIDES:
        x = 83*side
        m.box(WOOD, (x, 0, 4.6), (12, 76, 9.2), 1.36)
        m.box(WOOD, (x, 0, 103.7), (8.9, 9, 200.7), 1.12)
        m.box(WOOD, (x, 0, 197.2), (11.6, 59, 6.5))
        m.box(LACQUER, (x, 0, 201.2), (10.4, 12, 3))
        m.block((x, 0, 4.5), (12, 75, 9))
        m.block((x, 0, 102), (9, 9, 197))
        for flank in SIDES:
            stool_leg(m, WOOD, (x, flank*30, 7.35), (x, flank*2.86, 48), 6.3, 7.76)
            stool_leg(m, WOOD, (x, flank*2.5, 167), (x, flank*23, 196), 5.7, 6.4)
            stud(m, (87.67*side, 29*flank, 8), (side, 0, 0))
            m.box(LACQUER, (x, flank*36, 5.7), (12.13, 2, 6))
            m.box(WOOD, (x, 17*flank, 185.7), (11, 4.56, 6), .58)
            tie(m, (x, 12*flank, 197), 6.3, axis=1, turns=3)
        stud(m, (87.58*side, 0, 47), (side, 0, 0))
        for z in (19, 22, 174):
            loop(m, BAND, [(x+k, v, z) for k, v in (
                (-4.56, -4.73), (4.63, -4.73), (4.63, 4.73), (-4.56, 4.73))], .94)
        tie(m, (x, 0, 191.4), 4.96, axis=2, turns=3)
        m.box(END_GRAIN, (side*90.5, 0, 30), (2.3, 7, 9), .53)
    m.box(WOOD, (0, 0, 30), (187, 5.7, 7.4))
    m.block((0, 0, 30), (186, 6, 7.4))
    for flank in SIDES:
        m.line(CANE, [(-97, 11*flank, 187.7), (-83, 11*flank, 187.9),
                      (0, 11*flank, 186), (83, 11*flank, 187.9), (97, 11*flank, 187.7)],
               (2.56, 2.92, 2.88, 2.92, 2.56), 10)
        for x in (-92, -78, 78, 92):
            tie(m, (x, 11*flank, 187.86), 3.03, cord=BAND)
        for side in SIDES:
            x = 83*side
            loop(m, BAND, [(x-3.6, 0, 198), (x-4.8, 13*flank, 194.3),
                            (x-3, 13.3*flank, 185), (x+3, 13.5*flank, 184.85),
                            (x+4.8, 13*flank, 194), (x+3.2, 0, 198)], .97)
    m.block((0, 0, 187), (191, 26, 6))


def shutter(m):
    """A short rain ledge with a reed mat rolled back on top."""
    for j in range(11):
        y = j*4.16-20.8
        z = 201.6+sin(j*1.6)*.19
        m.line(BAMBOO if j % 3 else CANE, ((-99.42, y, z), (0, y, z-.93), (99, y, z)),
               (2.25, 2.45, 2.28), 8)
    for t in (-63, 0, 63):
        for j in SIDES:
            m.line(CORD, [(t+j*.5, i*4.16-20.8, 200.98+cos(i*pi)*j*2.59)
                          for i in range(11)], .47, 5)
    m.line(STRAW, ((-94, 16, 209), (0, 16, 208), (94, 16, 209)), 6.24, 19)
    for j in range(14):
        d = tau*j/14
        v = 16+6.27*cos(d)
        z = 209+6.27*sin(d)
        m.line(BAMBOO if j % 4 else LACQUER, ((-94, v, z), (0, v, z-1), (94, v, z)), .7, 6)
    for x in (-85, -49, 48, 85):
        tie(m, (x, 16, 208+abs(x)/94), 6.86, turns=4, cord=BAND)
        loop(m, CORD, [(x, 6, 201), (x, 14, 215), (x, 19, 215), (x, 24, 201), (x, 18, 198)], .77)
    m.block((0, 1, 201), (196, 47, 6))


def hanging(m):
    """Leave daylight between two staggered lines of fruit and a short last string."""
    trestle(m)
    shutter(m)
    rng = Random(949)
    for j, count in enumerate((5, 7, 6, 6, 7, 5, 6, 6, 4)):
        x = (j-4)*16.15
        y = -11 if j % 2 else 11
        top = 186.1+1.81*abs(x)/83
        tie(m, (x, y, top), 3.08, turns=2, cord=CORD)
        h = top-rng.uniform(10, 15)
        route = [(x, y-2.9, top), (x, y-1.4, top-4.1)]
        for i in range(count):
            q = Vector((x+rng.uniform(-.97, .97), y+rng.uniform(-1.31, 1.23), h))
            route.append(q)
            r = rng.uniform(4.27, 5.67)
            persimmon(m, q, r, rng.choice((SKIN, RUSSET, NECTAR, RIPE, RIPE)), dried=True)
            # Tie each stem to the long hanging line.
            m.line(BUD, (q-Z*.69, q+Z*1.8, q+Z*3.15), (.64, .75, .41), 6)
            loop(m, CORD, [q+Vector((u*.93, v*.86, 1.61+.22*u)) for u, v in circle(6)], .38)
            h -= r*1.94+rng.uniform(7.4, 9)
        route.append(q-Z*(1.94*r+3.55)+direction(j)*1.03)
        m.line(CORD, route, .36, 5)
        m.block((x, y, (top+h)/2), (8.4, 9.7, top-h-4))


def cover(m, z):
    """A tied, indigo square hangs in folds over the edge of the basket."""
    n = 44
    rings = []
    hem = []
    # Run underneath first and return up the outside. The shell is closed
    # even beneath the shorter side where the knot pulls the corner up.
    for distance, h, drop in ((32, -.68, 0), (37.03, -1, 0),
                              (38.52, -1.75, .17), (39, -3, 1),
                              (39.6, -3.1, 1), (39.17, -1.53, .17),
                              (38.41, -.26, 0), (35, .54, 0)):
        ring = []
        for j, (u, v) in enumerate(circle(n)):
            a = tau*j/n
            depth = (5.3+3.27*cos(3*a)+7.15*sin(2*a+.14)**6)*drop
            r = distance+drop*(2.16*sin(11*a)+.7*cos(4*a))
            ring.append((u*r, v*r, z+h-depth))
        rings.append(ring)
        if distance == 39.6:
            hem = ring
    m.loft(INDIGO, rings)
    loop(m, CORD, hem, .43)
    m.turn(WICKER, (0, 0), [(z-2.6, 34.84), (z-.56, 37.19)], 32)
    hoop(m, BAND, (0, 0, z-3.23), 39.97, .96, 35)


def spares(m):
    woven(m, (0, 0), 0, 37.43, 68, ribs=22)
    cover(m, 70)
    # Nested shallow trays bear on one another's rolled rim.
    for i, (x, y, radius) in enumerate(((0, .7, 43.52), (.76, -.85, 42.91), (0, .17, 43.39))):
        woven(m, (x, y), 70.21+6.1*i, radius, 10.49, shallow=True, ribs=18)
    for side in SIDES:
        # An ear on each side receives both ends of a bent cane bail.
        path = [(side*r, y, z) for r, y, z in (
            (34, -12, 52), (39, -12, 55), (47, -9, 60), (49, -3, 61),
            (49, 4, 61), (47, 9, 60), (39, 12, 55), (34, 12, 52))]
        m.line(BAMBOO, path, 1.82, 8)
        m.line(WOOD, [(side*r, -.66, z) for r, z in (
            (47.9, 59), (48, 83), (46, 96), (39, 105), (26, 112), (12, 116), (0, 117))],
               (1.27, 1.46, 1.44, 1.43, 1.36, 1.23, 1.19), 8)
        tie(m, (side*48.66, 0, 61.1), 2.05, axis=1, turns=4)
        tie(m, (side*47.86, -.66, 65.3), 1.67, axis=2, turns=3)
    m.line(BAND, ((-13, -.66, 115.84), (0, -.66, 117), (13, -.66, 115.84)), 2.31, 8)
    m.block((0, 0, 12), (50, 50, 24))
    m.block((0, 0, 45), (60, 60, 42))
    m.block((0, 0, 79), (71, 71, 26))


def harvest(m):
    (tool_ladder, carry, stand, sorter, hanging, spares,)[m.shape](m)
