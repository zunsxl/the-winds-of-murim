"""Handwork at the south crest. The front of each stand faces local -Y.

Every group is one stationary furnishing. Feet bear on the course datum,
suspension loops on the underside of the cleat. Dimensions in cm.
"""
from __future__ import annotations

import math

from build_shuangjin_doors_props import (
    BLUE, BRASS, CANE, CORD, IRON, PAPER, PLANK, SEAM, SIDES,
    STRAW, TEA, WICKER, WOOD, cell, circle,
)

PI = math.pi
TWO_PI = math.tau
# Short samples of the indigo hem and the darkened edges of a silk fold.
THREAD = (1, (.760, .903, .933, .965))
OCHRE = (1, (.279, .342, .375, .423))


def _hoop(m, mat, center, r, wire, *, upright=False, n=24):
    x, y, z = center
    ring = [(x+r*u, y, z+r*v) if upright else (x+r*u, y+r*v, z) for u, v in circle(n)]
    m.line(mat, [*ring, ring[0]], wire, 6)


def _peg(m, mat, x, y, z, r, t):
    m.line(mat, [(x, y-.2*t, z), (x, y+.6*t, z), (x, y+.9*t, z)], (r, r, .73*r), 10)


def _medallion(m, glyph, z, size, face):
    # UE displays the authored XYZ at the sill. Looking from -Y, screen
    # right is -X. Reverse the chart on both sides, retaining the winding.
    slot, (a, b, c, d) = cell(glyph, 3)
    for t in SIDES:
        m.grid((slot, (c, b, a, d)), (1, 1),
               lambda u, v: (t*(.5-u)*size, t*face, z+(.5-v)*size))


def _loop(m, spread, top):
    """Two lengths of hemp spliced round a single bronze ring."""
    _hoop(m, BRASS, (0, 0, top-3.5), 2.7, .9, upright=True, n=16)
    for s in SIDES:
        m.line(CORD, [(s*.9, 0, top-5.9), (s*spread, 0, top-14),
                      (s*spread, 0, top-20)], 1.18)
        for i in range(3):
            m.turn(CORD, (s*spread, 0), [(top-15+i*.98, 1.86), (top-14.08+i*.98, 1.79)], 9)


def _tassel(m, x, top, length, thread):
    m.turn(BRASS, (x, 0), [(top-5, 1.7), (top-4, 2.3), (top-2, 1.3), (top+1, 1.3)], 10)
    for j, (u, v) in enumerate(circle(9)):
        m.line(thread, [(x+1.1*u, v, top-4.5), (x+1.4*u, 1.1*v, top-9),
                        (x+3.4*u, 2.4*v, top-length+.8*(j*5 % 4))], .72, 5)
    m.turn(CORD, (x, 0), [(top-9, 2.2), (top-6, 2.2)], 10)


def _wish_sign(m):
    _loop(m, 17, 101)
    # A mortised octagon. The four diagonal strips are let into the
    # corners of a second smaller field, clear of the gold character.
    chamfer = [(-23, -33), (23, -33), (35, -21), (35, 21),
               (23, 33), (-23, 33), (-35, 21), (-35, -21)]
    m.loft(WOOD, [[(x*scale, y, 51+z*scale) for x, z in chamfer]
                  for y, scale in ((4, .96), (3, 1), (-3, 1), (-4, .96))])
    _medallion(m, 15, 51, 49, 4.15)
    for t in SIDES:
        for s in SIDES:
            m.box(PLANK, (0, t*4.4, 51+s*26), (51, 1.6, 3.4), .2)
            m.box(PLANK, (s*26, t*4.4, 51), (3.4, 1.6, 51), .2)
            for h in (-17, 0, 17):
                _peg(m, BRASS, 30*s, t*4, 51+h, 1.65 if h else 2.7, t)
        m.box(BRASS, (0, t*4.3, 81), (17, 1.5, 3.6), .4)
    _tassel(m, 0, 19, 19, OCHRE)
    m.block((0, 0, 51), (64, 9, 66))


def _tea_sign(m):
    # Indigo batten and a round tablet echo the foot of a tea bowl.
    _loop(m, 23, 107)
    m.box(WOOD, (0, 0, 89), (82, 9, 8))
    for s in SIDES:
        m.box(BRASS, (s*37, 0, 89), (5, 11, 9))
        m.line(CORD, [(s*15, 0, 89), (s*15, 0, 78)], 2)
        m.line(CORD, [(s*35, 0, 88), (s*36, 0, 37)], .85)
        _tassel(m, s*36, 37, 26, BLUE)
    m.line(WOOD, [(0, -4, 49), (0, 4, 49)], 35, 36)
    _medallion(m, 0, 49, 44, 4.2)
    for t in SIDES:
        _hoop(m, BLUE, (0, t*4, 49), 32, 2.9, upright=True, n=40)
        _hoop(m, BRASS, (0, t*4.3, 49), 28.8, .64, upright=True, n=36)
        for h in SIDES:
            m.box(PLANK, (0, t*4.2, 49+22.3*h), (44.9, 2, 1.4), .22)
            m.box(PLANK, (22.3*h, t*4.2, 49), (1.4, 2, 44.9), .22)
            _peg(m, BRASS, h*25.4, t*4, 49, 1.6, t)
    _tassel(m, 0, 15, 15, BLUE)
    m.block((0, 0, 54), (68, 11, 78))


def _incense_sign(m):
    # The paper legend is sandwiched between slim crosspieces. Split
    # wooden stops and old metal end caps weight the longer bottom.
    _loop(m, 22, 120)
    m.box(WOOD, (0, 0, 62), (56, 5.5, 83))
    for s in SIDES:
        m.box(PLANK, (s*28, 0, 62), (5.2, 7, 83))
        for z in (66, 81, 96):
            m.box(BRASS, (s*28, 0, z), (6.5, 8, 2.1))
        _tassel(m, s*22, 18, 18, THREAD)
    for z in (20, 102):
        m.line(WOOD, [(-33, 0, z), (33, 0, z)], 5.4, 12)
        for s in SIDES:
            m.line(BRASS, [(s*30, 0, z), (s*33, 0, z), (s*35, 0, z)], (5.9, 6.6, 5.8), 12)
    _medallion(m, 5, 69, 50, 2.92)
    for t in SIDES:
        for z in (42.5, 95.5):
            m.box(PLANK, (0, t*3, z), (52, 2.3, 3), .32)
        m.box(BRASS, (0, t*3, 33), (17, 2.2, 2), .4)
        for s in SIDES:
            _peg(m, BRASS, 12*s, t*2.82, 33, 1.4, t)
    m.block((0, 0, 61), (63, 9, 91))


def _feet(m, half, across, top):
    """Four shoulders under a standing frame, pegs facing the aisle."""
    for s in SIDES:
        for t in SIDES:
            m.box(WOOD, (s*half, t*across, top/2), (6.4, 6.4, top), .72)
            m.box(IRON, (s*half, t*across, 3.6), (6.8, 6.8, 2.3), .21)
        m.box(WOOD, (0, s*across, top-5), (2*half+3, 5, 8))
        m.box(WOOD, (s*half, 0, 12), (5.3, 2*across+1, 5))
        for z in (12, top-5):
            _peg(m, PLANK, s*half, -across-3.2, z, 1.24, -1)


def _lotus(m, x, y, bottom, r):
    """Two overlapping rings of folded petals seated in a shallow cup."""
    m.turn(CANE, (x, y), [(bottom, r*.4), (bottom+r*.22, r*.59),
                         (bottom+r*.22, r*.45), (bottom+r*.13, r*.38)], 12)
    for layer, reach in enumerate((1, .73)):
        for j in range(7):
            a = (j+layer*.49)*TWO_PI/7
            u, v = math.cos(a), math.sin(a)
            # A crisp crease along the midrib. Turn the outer tip down
            # a little so it catches light above the overlapping fold.
            rings = []
            for d, width, z, rise in ((.22,.09,.15,.01), (.57,.30,.36,.09),
                                      (.77,.24,.55,.12), (1,.02,.74,.01)):
                h = bottom+r*(z+layer*d*.22)
                rings.append([(x+r*(u*d*reach-v*k), y+r*(v*d*reach+u*k), h+r*w)
                              for k, w in ((-width, 0), (0, -rise), (width, 0),
                                           (width, .02), (0, .02-rise), (-width, .02))])
            m.loft(PAPER if layer or j % 3 else SEAM, rings)
    m.turn(OCHRE, (x, y), [(bottom+r*.112, r*.2), (bottom+r*.54, r*.18)], 10)
    m.turn(CORD, (x, y), [(bottom+r*.54, .33), (bottom+r*.78, .19)], 6)


def _wishes(m):
    # A frame of plain votive slips above three freshly folded lotus
    # cups. A spare length of braid is wound out on the low stretcher.
    _feet(m, 40, 15, 42)
    m.box(WOOD, (0, 0, 45), (96, 44, 6), 1.3)
    m.box(PLANK, (0, 0, 14), (83, 21, 2))
    for j in range(2):
        m.box(PAPER, (-15+36*j, -1, 18.6), (23, 16, 7.2))
        m.box(BLUE, (-15+36*j, -1, 18.6), (4, 16.3, 7.7), .33)
    for s in SIDES:
        m.box(WOOD, (40*s, 12, 81), (6, 6, 70), .6)
        for z in (57, 105):
            m.box(WICKER, (40*s, 12, z), (6.5, 6.6, 6), .45)
        m.line(CANE, [(40*s, -7, 48), (40*s, 12, 72)], 2.5)
        m.line(CORD, [(38*s, 4, 109), (40*s, 15, 105), (42*s, 4, 108)], .65)
    m.line(WOOD, [(-47, 9, 110), (47, 9, 110)], 3.3, 12)
    m.line(PLANK, [(-43, 9, 78), (43, 9, 78)], 1.8, 10)
    for j, x in enumerate((-31, -22, -13, -2, 13, 23, 32)):
        bottom = (79, 85, 81, 77, 84, 78, 86)[j]
        length = 101-bottom
        thread = (OCHRE, CORD, BLUE)[j % 3]
        m.line(thread, [(x-.5, 3, 98), (x-1.4, 5.5, 111), (x, 9, 113.5),
                        (x+1.3, 12, 112), (x+1.4, 12, 108), (x+.6, 3.5, 98)], .59, 6)
        m.box((PAPER, SEAM, PLANK)[j % 3], (x, 4, 101-length/2), (7.1, 1.2, length), .38)
        _peg(m, thread, x, 3.4, 98, .92, -1)
        # A single seal on each slip leaves the field blank.
        m.box(OCHRE, (x+.9, 3.29, bottom+3), (2.6, .31, 2.6), .07)
    for x, y, r in ((-27,-4,11),(-1,-8,10),(19,1,8)):
        _lotus(m, x, y, 48, r)
    m.block((0, 0, 24), (95, 42, 48))
    m.block((0, 10, 82), (87, 16, 68))


def _bowl(m, x, y, z):
    """Tea, foot ring and a few short plum twigs painted on pale glaze."""
    m.turn(PAPER, (x, y), [(z, 3), (z+.84, 3.15), (z+1.2, 4.4), (z+2.7, 5.5),
                          (z+7.5, 7.1), (z+7.5, 6.64), (z+2.9, 4.96), (z+1.7, 3.18)], 24)
    brew = (1, (.033, .211, .043, .221))
    m.turn(brew, (x, y), [(z+5.99, 5.95), (z+6.17, 6.25),
                          (z+6.22, 6.19), (z+6.14, 5.9)], 24)
    for dx, dy in ((2.7, -1), (1, -2.4)):
        m.line(TEA, [(x+dx, y+dy, z+6.12), (x+dx+.28, y+dy+.8, z+6.18),
                     (x+dx+.22, y+dy+1.56, z+6.13)], (.05, .22, .08), 5)
    _hoop(m, OCHRE, (x, y, z+7.32), 7.03, .14)
    _hoop(m, BLUE, (x, y, z+1.33), 4.54, .13)
    for j in range(3):
        def point(t, h):
            a = j*TWO_PI/3+t
            r = 5.59+(h-2.7)/3
            return x+math.sin(a)*r, y-math.cos(a)*r, z+h

        m.line(BLUE, [point(-.38, 2.7), point(.08, 4.6), point(.26, 4.9), point(.46, 6.3)], .12, 5)
        for a, h in ((.07, 4.7), (.48, 6.24), (-.22, 3.3)):
            u, v, w = point(a, h)
            m.turn(OCHRE, (u,v), [(w-.45,.25), (w,.5), (w+.41,.3)], 7)


def _seat(m):
    # Worn facing rail and mortises. Leave the larger end free to sit.
    _feet(m, 51, 17, 39)
    m.box(WOOD, (0, 0, 13), (116, 7, 8))
    for s in SIDES:
        if s < 0:
            # A scarf repair in the exposed end of the worn seat plank.
            m.box(WOOD, (-11, -11.5, 43), (101, 22.6, 8), 1.6)
            m.box(PLANK, (50.5, -11.5, 43), (22, 22.6, 8), 1.3)
            m.box(WOOD, (39, -11.5, 39), (33, 9, 3))
            m.box(IRON, (39.5, -22, 43), (14, 2.3, 3), .38)
            for x in (35, 44):
                _peg(m, BRASS, x, -23, 43, .74, -1)
        else:
            m.box(WOOD, (0, 11.5, 43), (123, 22.6, 8), 1.6)
        m.box(WOOD, (s*51, 18, 50), (7, 6.4, 54), .75)
        for x in (-51, 51):
            m.turn(WOOD, (x, s*15.4), [(46.6, 1.6), (47.3, 1.52)], 10)
        _peg(m, IRON, s*51, 13.6, 70, 1.5, -1)
    m.box(WOOD, (0, 17, 70), (113, 7.6, 11))
    _bowl(m, -40, -7, 47)
    # A travel staff leans into the end of the back rail. Keep the
    # whole staff clear of the sitting surface and the door sweep.
    m.box(WOOD, (58.5, 7.6, 64), (21, 6.4, 5.2), .7)
    m.box(WOOD, (51.5, 11, 64), (6, 8, 6))
    m.box(BRASS, (68, 4, 64), (2.5, 9, 5.4), .3)
    path = [(66, -16, 2.2), (65, -10, 42), (64, 12, 78), (62, 27, 122), (61, 29, 129)]
    m.line(WOOD, path, (2.25, 2.16, 2.08, 2.6, 2.5), 11)
    m.turn(IRON, (66, -16), [(0, 2.26), (.52, 2.51), (5, 2.5)], 10)
    m.turn(BRASS, (61, 29), [(128, 2.6), (130, 3.36), (132.5, 2.7), (133, 1.9)], 10)
    for z in (101, 103, 105, 107, 113, 115):
        m.line(CORD, [(64-(h-78)/22, 12+(h-78)*15/44, h) for h in (z, z+1.64)], 2.8, 10)
    m.line(CORD, [(62, 23, 114), (57, 23, 103), (57, 21, 94), (61, 21, 90),
                  (64, 22, 92), (65, 24, 98), (64, 23, 114)], .78)
    m.block((0, 0, 23.5), (121, 44, 47))
    m.block((0, 17, 62), (112, 7, 30))
    m.block((63, 7, 64), (8, 22, 128))


def _sandal(m, x, y, z, hand, direction):
    """A single woven sole. The toes point in towards the wall."""
    c, s = math.cos(direction), math.sin(direction)

    def p(u, v, w):
        return x+c*u-s*v, y+s*u+c*v, z+w

    toe = [(-3.5,-13), (2,-13), (4.7,-11), (4.4,-4), (5.8,3),
           (5.7,10), (4.2,13), (-1,14), (-5,13), (-6,10), (-5,2), (-4,-6), (-5,-10)]
    edge = [(a+hand*b*.049, b) for a, b in toe]
    m.loft(STRAW, [[p(a*scale, b*scale, h) for a,b in edge]
                   for h, scale in ((0,.96), (.66,1), (1.6,1), (1.96,.93))])
    m.line(CORD, [p(a, b, 1.58) for a,b in edge+edge[:1]], .39, 5)
    for j in range(-5, 6):
        v = j*2
        u = 3.65+.1*v
        m.line(CANE, [p(-u, v, 1.87), p(.2*hand, v+.42, 1.96), p(u, v, 1.87)], .23, 5)
    for t in SIDES:
        m.line(BLUE, [p(hand, 8.6, 1.92), p(hand, 7, 5), p(2.5*t, 3, 7.4),
                      p(4.8*t, -.5, 4.6), p(4*t, -3, 1.6)], (.77, .86, .97, .82, .61), 7)
    m.line(CORD, [p(-4.1, -3, 2), p(-4.9, -5, 5.2), p(-3.9, -10, 5.8),
                  p(0, -13, 5), p(4.2, -11, 5.4), p(4.7, -5, 5), p(4, -3, 2)], .48, 6)


def _shoe_rack(m):
    # Two open draining shelves. The smaller pair sits toe in, the next
    # guest has just kicked a single sandal free of the heel strap.
    _feet(m, 34, 17, 39)
    for z in (16, 41):
        for j in range(5):
            m.box(PLANK, (0, (j-2)*8.4, z+1), (80, 7.6, 2.4), .47)
        for s in SIDES:
            m.box(WOOD, (s*34, 0, z-1.4), (6.1, 44, 3.1), .6)
    for u, v, a in ((-19, 1, -.07), (-4, 1, .065), (13, -1, .18), (27, -5, -.23)):
        _sandal(m, u, v, 43.2, -1 if u < 0 else 1, a)
    for s in SIDES:
        _sandal(m, s*8, 0, 18.2, s, s*.081)
        m.box(WOOD, (s*34, 19, 66), (6, 6, 54))
        m.box(IRON, (s*34, 19, 91), (6.6, 6.7, 2.5), .4)
    m.box(WOOD, (0, 19, 84), (77, 5, 7))
    # A forked walking staff, long and short staffs nested in a pierced
    # outrigger at the end, ferrules seated below on a copper drip shoe.
    m.box(WOOD, (-39, 0, 3), (14, 39, 6))
    for v in (-11, 11):
        m.turn(BRASS, (-41, v), [(5.8,3.65), (7.3,3.9), (7.3,3.1), (6.2,3.1)], 12)
        m.line(CORD, [(-33, v-6, 41), (-42, v-5, 41), (-46, v, 41),
                      (-43, v+5, 41), (-33, v+6, 41)], 1.24)
    m.line(WOOD, [(-41, 11, 6), (-42, 11, 54), (-43, 13, 109),
                  (-41, 16, 142), (-37, 15, 158)], (2.4, 2.12, 1.86, 2.54, 2.1), 10)
    m.line(PLANK, [(-41, 16, 142), (-45, 14, 149), (-48, 15, 160)], (2.3,2.08,1.79), 9)
    for x, z in ((-37, 158), (-48, 160)):
        m.turn(IRON, (x, 15), [(z-1.2,2.34), (z+1.73,2.47), (z+3,1.72)], 9)
    m.line(PLANK, [(-41,-11,6), (-42,-11,62), (-40,-7,108),
                   (-42,-9,121)], (2.44,1.9,2.2,3.05), 10)
    for z in range(105, 116, 2):
        m.line(CORD, [(-40-(v-108)*.15,-7-(v-108)*.15,v) for v in (z,z+1.68)], 2.83, 10)
    m.turn(BRASS, (-42,-9), [(120,3), (121.7,3.34), (123.8,1.1)], 10)
    # A traveller's bead strand looped over the end of the rail.
    m.line(WOOD, [(14, 19, 84), (14, 6, 84)], 2.5, 9)
    m.line(BRASS, [(14, 8, 84), (14, 6, 84)], 2.92, 10)
    strand = []
    for j in range(36):
        a = j*TWO_PI/36
        u, v, h = 14+6*math.cos(a), 11+1.8*math.cos(a), 71+16*math.sin(a)
        strand.append((u,v,h))
        m.turn(BRASS if not j % 9 else WOOD, (u,v),
               [(h-1.33,.65), (h-.2,1.53), (h+.66,1.42), (h+1.37,.67)], 7)
    m.line(CORD, [*strand, strand[0]], .32, 6)
    _tassel_bead(m, 14, 11, 55)
    m.block((0, 0, 25), (81, 43, 50))
    m.block((0, 19, 66), (75, 6, 50))
    m.block((-41, 2, 80), (12, 35, 160))


def _tassel_bead(m, x, y, z):
    for i in range(6):
        a = i*PI/3
        m.line(OCHRE, [(x, y, z), (x+math.cos(a), y+math.sin(a), z-6),
                       (x+1.5*math.cos(a), y+math.sin(a), z-10)], .52, 5)


def _weight(m, x, y, z, r, k):
    """A rounded triangular stream cobble with an honest flat bearing."""
    rings = []
    for level, scale, shift in ((0,.66,0), (.25,1,.07), (.74,.89,.19), (1,.55,.22)):
        ring = []
        for i, (a, b) in enumerate(circle(9)):
            size = scale*r*(.89+.11*math.sin(3.6*i+3*k))
            ring.append((x+size*a+shift*r, y+size*b*.87, z+level*r*(.87+.13*math.sin(i+k))))
        rings.append(ring)
    # Cut one patch of granite within a course, without the mortar.
    u = (.26, .59, .79, .81, .46, .54)[k]
    v = (.1, .19, .28, .76, .57, .39)[k]
    # Centre each cobble on its own stone, with one scale for the broad
    # top and the narrow facets. Fitting the full tile to each face would
    # compress the grain across the small facets along the edge.
    start = len(m.faces)
    m.loft((3, None), rings)
    center = (x, y, z+r*.5)
    for j in range(start, len(m.faces)):
        points = [m.vertices[i] for i in m.faces[j]]
        a, b, c = points[:3]
        normal = (b-a).cross(c-a)
        axis = max(range(3), key=lambda i: abs(normal[i]))
        h, t = ((1, 2), (0, 2), (0, 1))[axis]
        m.uvs[j] = [(u+(p[h]-center[h])*.00335, 1-v+(p[t]-center[t])*.00335)
                    for p in points]


def _peel(m, x, y, z, a, scale, twist, mat):
    """A fine shaving that lifts, curls and comes back towards the cut."""
    u, v = math.cos(a), math.sin(a)
    sections = []
    for i, (l, h, w, beta) in enumerate((
            (-.58, .12, .15, -.16), (-.27, .02, .69, -.12), (0, 0, 1, 0),
            (.26, .06, .93, .35), (.41, .21, .85, 1.46),
            (.34, .39, .68, 2.44), (.19, .41, .47, 3.18), (.15, .3, .17, 4.11))):
        edge = []
        for side, lift in ((-1,0), (1,0), (1,.13), (-1,.13)):
            bend = lift+side*twist*w*math.sin(i*.73)
            forward = l*scale-math.sin(beta)*bend
            across = side*w*scale*.104+twist*(l*l-.08)*7
            edge.append((x+u*forward-v*across, y+v*forward+u*across, z+h*scale+math.cos(beta)*bend))
        sections.append(edge)
    m.loft(mat, sections)


def _tray(m, x, y, z, r, count, seed):
    # A shallow split-reed basket with a double rim. The round repeated
    # bindings follow the actual incline between the two canes.
    m.turn(CANE, (x, y), [(z, r-5), (z+.7, r-2.4), (z+5.5, r),
                          (z+6.8, r), (z+6.8, r-1.66), (z+1.8, r-4.15)], 36)
    for w, h in ((r-2.9,.87), (r-.75,6.5)):
        _hoop(m, WICKER, (x, y, z+h), w, .94, n=36)
    for j, (u, v) in enumerate(circle(18)):
        for shift in (-.8,.8) if not j % 3 else (0,):
            m.line(CORD, [(x+u*w-v*shift, y+v*w+u*shift, z+h) for w, h in
                          ((r-5.9,1.73), (r-1.8,7.1), (r+.39,7),
                           (r+.42,5.2), (r-2.1,.48), (r-4.5,.18))], .43, 5)
    # A spare margin all around for the weather stones. Turn neighbouring
    # cuts across one another, leaving glimpses of weave between them.
    for i in range(count):
        a = i*2.39996323+seed
        rest = (r-12)*math.sqrt((i+.5)/count)
        u, v = x+math.cos(a)*rest, y+math.sin(a)*rest
        size = (10+((i*13+seed) % 7))*(.87 if rest>r-17 else 1)
        _peel(m, u, v, z+1.76, a*.26+1.1*math.sin(i*4.7), size,
              .22*math.sin(i*1.8), (PLANK, SEAM, PAPER, STRAW, PAPER)[i % 5])
    for i in range(3 if seed else 2):
        a = seed*.45+1.8+i*2.43
        _weight(m, x+math.cos(a)*(r-10), y+math.sin(a)*(r-10), z+1.73, 6+i*.93, seed+i)


def _shavings(m):
    # Open trestles keep the two mats off the warm paving. The shorter
    # trestle slips below the end of the other when the trays are in.
    for i, (x, y, r, z, count) in enumerate(((-27, -41, 45, 20, 66), (34, 46, 39, 54, 55))):
        dx, dy = r*.58, r*.46
        for s in SIDES:
            for t in SIDES:
                m.box(WOOD, (x+s*dx, y+t*dy, (z-4)/2), (5, 5, z-4), .81)
            m.box(WOOD, (x+s*dx, y, z-5.5), (5, dy*2+11, 4.2), .65)
            m.box(PLANK, (x, y+s*dy, z-2.1), (dx*2+13, 7, 4.2), .7)
            m.box(WOOD, (x, y+s*dy, 8), (dx*2+5, 4, 5), .7)
            if i:
                m.line(CANE, [(x+s*dx, y+dy, 10), (x+s*dx, y-dy, z-8)], 2.3)
        _tray(m, x, y, z, r, count, i*3)
        m.block((x, y, (z+7)/2), (r*1.78, r*1.78, z+7))


def _log(m, x, y, z, length, r, k):
    """A branch runs through the cradle, with axed cuts on both ends."""
    centers = [(-.5,0,0), (-.31,.7,-.34), (.08,-.81,.63), (.33,.6,.27), (.5,-.21,0)]
    rings = []
    for step, (t, u, v) in enumerate(centers):
        ring = []
        for j, (a,b) in enumerate(circle(9)):
            edge = r*(1-.05*t+.06*math.sin(j*2+3*k))
            overhang = .8*math.cos(j+k) if step in (0,4) else 0
            ring.append((x+t*length+overhang, y+u+edge*a, z+v+edge*b))
        rings.append(ring)
    m.loft(WOOD if k % 4 else PLANK, rings)
    for s in SIDES:
        end = x+s*length/2
        m.line(PLANK, [(end-s*1.6, y, z), (end+s*1.1,y,z)], (r*.75,r*.83), 10)
        m.line(CANE, [(end+s, y-.6, z+.2), (end+s*1.24,y-.6,z+.2)], r*.45, 9)
        m.line(WOOD, [(end+s*1.3, y-.5, z+.5), (end+s*1.22, y-1.8, z-.7),
                      (end+s*1.2, y-r*.71, z-1.2)], .26, 5)


def _stock(m):
    # Slotted cradles hold peeled and unpeeled wood beneath a lashed
    # rush mat. Only the thin sawn ends face down the damp wall.
    for s in SIDES:
        x = 62*s
        m.box(WOOD, (x, 0, 8), (17, 90, 16), 2.2)
        for t in SIDES:
            m.box(WOOD, (x, 39*t, 39), (11, 10, 76), 1.1)
            m.box(IRON, (x, 39*t, 17), (11.5, 11, 4.2), .6)
            _peg(m, BRASS, x, 44*t, 17, 1.21, t)
        m.box(WOOD, (0, 39*s, 32), (151, 7, 9))
    for layer, (n, height) in enumerate(((5, 22.7), (4, 34.2), (5, 45.7), (4, 57.2),
                                           (3,68.7), (2,80.2), (1,91.7))):
        for j in range(n):
            k = j+layer*7
            y = (j-(n-1)/2)*13.5
            _log(m, (k*7 % 11)-4.5, y, height, 198-(k*3 % 19), 6.83, k)
    # Blunt fibre ends turn over the outer logs. The two lift ropes
    # cross the top ridge and cinch underneath both forked cradles.
    arch = [(-40,66),(-31,76),(-16,91),(-7,99),(1,101),(8,99),
            (17,91),(31,76),(41,63)]
    for i in range(33):
        x = -76+i*4.75
        strand = []
        for j, (y, z) in enumerate(arch):
            tuck = ((i*13 % 9)-4)*.86 if j in (0, len(arch)-1) else 0
            if i in (7, 8, 23) and j == 0:
                tuck += 6
            strand.append((x+.36*math.sin(i+j), y, z+.54*math.cos(i)+tuck))
        m.line(CANE if i in (1, 5, 20, 25, 31) else STRAW, strand, 2.51, 7)
        if i in (7, 8, 14, 15, 18, 24):
            for h in range(3):
                a, b, c = strand[0]
                m.line(STRAW, [(a+h-1, b, c), (a+h-1.2, b-1.4, c-3),
                               (a+2*h-2, b-2, c-5-i % 5-h)], (.51,.34,.11), 5)
    for dx in (-47, 1, 45):
        m.line(CORD, [(dx, y, z+2.77) for y, z in arch], .88)
    for start in (-64, 64):
        for dx in (-2.1, 2.1):
            x = start+dx
            m.line(CORD, [(x, -44, 17), (x, -46, 63), (x, -35, 76), (x, -20, 93),
                          (x, -8, 103), (x, 0, 105), (x, 10, 102), (x, 33, 78),
                          (x, 46, 67), (x, 44, 17)], 1.87)
        for z in (31, 34, 37, 40):
            m.line(CORD, [(start-6, -44, z), (start-4, -48, z), (start+4, -48, z),
                          (start+6,-44,z)], 1.58, 7)
    m.block((0, 0, 38), (199, 88, 76))
    m.block((0, 0, 91), (176, 39, 30))


def _sheet(m, x, width, height, bottom, index):
    """Hand-laid paper on an inclined drying board, with a deckle edge."""
    def station(u, w):
        return x+u, -16+.36*w, bottom+w

    # Tongued boards leave a sliver of daylight between sections.
    n = round(width/13)
    for i in range(n):
        u = (i+.5-n/2)*width/n
        m.loft(PLANK if (i+index) % 4 else WOOD,
               [[(px, py+v, pz) for du, v in ((-1,-2), (1,-2), (1,2), (-1,2))
                 for px, py, pz in [station(u+du*(width/n-.55)/2, h)]] for h in (0,height)])
    for h in (8, height-5):
        px, py, pz = station(0, h)
        m.box(WOOD, (px, py+4, pz), (width-4, 5, 8))
    # A separate tapered skin sits on the timber. One narrow strip of
    # the board still shows where the ragged sheet has been picked up.
    low, high = (13, height-14) if index==1 else (7, height-11)
    for sheet in range(2 if index == 1 else 1):
        span = width*.38 if index==1 else width-11
        mid = (sheet-.5)*width*.45 if index==1 else 0
        rows = []
        for j in range(15):
            u = mid+span*(j/14-.5)
            d = .56*math.sin(1.67*j+index)
            lift = (max(0, j-10)*.88 if index==0 else 0)
            rows.append([(px, py-2.3+offset, pz)
                         for h, offset in ((low+d,-lift), (low+16,-.18), (high-d,-.18),
                                           (high-d,0), (low+16,0), (low+d,.19-lift))
                         for px,py,pz in [station(u,h)]])
        # One continuous paper chart across the edge cuts. Mapping each
        # narrow section in isolation would repeat the pulp every 2 cm.
        start = len(m.faces)
        m.loft(PAPER, [ring[::-1] for ring in rows])
        for j in range(start, len(m.faces)):
            face = m.faces[j]
            if max(m.vertices[i].x for i in face)-min(m.vertices[i].x for i in face) < .01:
                continue
            if max(m.vertices[i].z for i in face)-min(m.vertices[i].z for i in face) < 3:
                continue
            u = (.081, .16+sheet*.045, .165)[index]
            start_v, rise = ((.271,.161), (.481,-.156), (.309,.162))[index]
            m.uvs[j] = [(u+(m.vertices[i].x-x-mid)*.00239,
                         start_v+(m.vertices[i].z-bottom-low)*rise/(high-low)) for i in face]
    for s in SIDES:
        px,py,pz = station(s*width*.31, high+1)
        m.box(CANE, (px, py-3.2, pz), (5.1, 3, 11), .6)
        _peg(m, IRON, px, py-4.6, pz+1.9, 1.09, -1)


def _paper_frames(m):
    # The trestle is open underneath for draining. Three sizes of drying
    # board are braced separately. Split draw pegs hold the upper rail.
    for s in SIDES:
        m.box(WOOD, (s*86, 0, 4), (10, 84, 8))
        for t in SIDES:
            m.box(WOOD, (s*86, t*28, 19), (8, 8, 29))
        m.box(WOOD, (s*86, 26, 76), (8, 8, 134))
        m.line(WOOD, [(s*86, -28, 9), (s*86, 25, 103)], 3.7)
        m.box(WOOD, (0, s*28, 29), (194, 7, 8))
        # Front-to-back bearers under all five removable slats.
        m.box(WOOD, (s*73, 0, 30.2), (6, 56, 6))
        m.box(PLANK, (0, s*27, 35), (201, 16, 4))
        m.box(IRON, (s*86, 25, 138), (8.6, 11, 4), .55)
    for j in (-1, 0, 1):
        m.box(PLANK, (0, j*12.7, 35), (201, 12.4, 4))
    m.box(WOOD, (0, 23, 129), (201, 10, 9))
    m.box(WOOD, (0, -20.7, 39.7), (190, 6, 7))
    for j, (u, span, h) in enumerate(((-56, 48, 103), (-4, 48, 112), (51, 56, 99))):
        _sheet(m, u, span, h, 37, j)
        for s in SIDES:
            m.line(CORD, [(u+s*span*.39, 14, 122), (u+s*span*.39, 18, 135),
                          (u+s*span*.39, 29, 134), (u+s*span*.39, 29, 124),
                          (u+s*span*.39, 21, 122)], 1.08, 6)
    for s in SIDES:
        _peg(m, IRON, s*86, 18, 132, 1.1, -1)
    # A roll of sized paper waits under the bottom lip.
    m.line(SEAM, [(-71, -29, 42), (7, -29, 42)], 5, 18)
    for x in (-61, -3):
        m.line(CORD, [(x, -29, 42), (x+2.5, -29, 42)], 5.36, 16)
    m.block((0, 0, 19), (193, 71, 38))
    m.block((0, 2, 92), (184, 39, 108))


def _wash_tub(m, x, y, z):
    """Coopered rinse tub with two long ears and split bamboo hoops."""
    m.turn(WOOD, (x, y), [(z, 19.6), (z+2.2,19.9), (z+25,24),
                         (z+25,22), (z+3,17.9)], 24)
    for j in range(20):
        theta = TWO_PI*j/20
        height = 33 if j in (0,10) else 25+.47*math.sin(j*3)
        rings = []
        for t, r in ((0,20.3), (height,24.5)):
            rings.append([(x+(r+d)*math.cos(theta+a), y+(r+d)*math.sin(theta+a), z+t)
                          for a,d in ((-.15,.31),(.15,.31),(.15,-1),(-.15,-1))])
        m.loft(PLANK if j % 3 else WOOD, rings)
    for h, r in ((4,21.4), (20,24.2)):
        m.turn(IRON, (x, y), [(z+h-.5,r-.1), (z+h,r+.39), (z+h+2.6,r+.7),
                              (z+h+2.7,r-.3), (z+h-.5,r-1)], 24)
        for j in range(5):
            u, v = math.sin(j*TWO_PI/5), math.cos(j*TWO_PI/5)
            m.line(BRASS, [(x+u*r, y+v*r, z+h+1), (x+u*(r+1), y+v*(r+1), z+h+1)], 1.13, 8)
    m.turn(IRON, (x, y), [(z+15, 20), (z+16, 20.37)], 24)
    # A small scoop balances on the rim. Keep the mouth open.
    m.box(WOOD, (x, y-11, z+26.8), (51, 10, 3.6), .6)
    m.turn(CANE, (x-2, y-9), [(z+28.6, 7), (z+36, 8), (z+36.4, 7),
                             (z+29.6, 6.2)], 14)
    m.line(PLANK, [(x-1, y-15, z+32), (x+15, y-20, z+31.5), (x+40, y-22, z+32)],
           (1.9, 1.6, 2.15), 10)


def _rinsing(m):
    _feet(m, 66, 20, 50)
    m.box(WOOD, (0, 0, 13), (138, 7, 6))
    for j in (-1, 0, 1):
        m.box(PLANK if j < 1 else WOOD, (0, 18*j, 53), (154, 17.5, 6), 1.1)
    _wash_tub(m, -44, 0, 56)
    # Sink slats carry the rack over a drip trough. Four inverted cups
    # leave one clear slot for the cup that is still out on the bench.
    m.box(WOOD, (28, 4, 57), (71, 38, 2))
    for s in SIDES:
        m.box(CANE, (28, 4+s*18, 60), (72, 2.5, 5))
        m.box(CANE, (28+s*35, 4, 60), (2.5, 37, 5))
    for j in range(11):
        m.box(WOOD, (j*6-2, 4, 60), (4, 35, 4), .52)
    for x, y in ((49, 12), (28, 12), (7, 12), (47, -4)):
        m.turn(PAPER, (x, y), [(62, 7), (67, 5.5), (68.5, 4.5),
                              (69, 3), (70, 3), (70, 2.45), (69, 2.4)], 16)
        for z, radius in ((62.4,7), (68.5,4.37)):
            _hoop(m, BLUE, (x, y, z), radius, .17, n=16)
    for j in range(4):
        m.box(BLUE if j==2 else SEAM, (16, -5, 63.4+2.8*j), (27-j, 13, 3.1), 1.1)
    m.block((0, 0, 28), (153, 52, 56))
    m.block((-44, 0, 70), (48, 48, 28))
    m.block((28, 4, 63), (71, 38, 14))


def craft(m):
    if m.row['category'] == 'CrestSign':
        (_wish_sign, _tea_sign, _incense_sign)[m.shape](m)
    else:
        (_wishes, _seat, _shoe_rack, _shavings, _stock, _paper_frames, _rinsing)[m.shape](m)
