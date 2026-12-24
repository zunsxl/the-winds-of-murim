"""Battened silk samples for the two eaves at the middle well.

Each silk is pulled between solid rollers and pegged at the sides. The
shuttle and the plum knot can be recognised from across the lane.
"""
from math import cos, pi, sin, tau

from build_shuangjin_doors_props import CANE, SIDES, STRAW, WOOD, cell, circle

INDIGO, LINEN, MADDER, CLOUD, PEONY = (cell(i, 2) for i in (4, 5, 7, 10, 11))
BROCADE = (2, (.012, .788, .488, .963))


def _stretched(m, x, width, top, hem, cloth, folds):
    def surface(u, j, side):
        t = j/12
        ripple = sin(pi*t)*(.46*sin(tau*(u*folds+.11*t))+.28*cos(tau*u))
        return x+width*(u-.5), ripple-side*.54, top+(hem-top)*t

    first = len(m.faces)
    m.shell(cloth, max(4, folds*6), [i/12 for i in range(13)], surface)
    if cloth != BROCADE:
        # Shell maps the long axis along the ribbon for a border. Turn
        # the square field back so the clouds match the loom and rack.
        a, b, c, d = cloth[1]
        for i in range(first, len(m.faces)):
            if m.uvs[i]:
                m.uvs[i] = [(a+(1-b-v)*(c-a)/(d-b), 1-b-(u-a)*(d-b)/(c-a))
                            for u, v in m.uvs[i]]
                m.smooth.add(i)


def _end(m, x, y, z, radius, tile):
    m.line(tile, [(x, y+.6, z), (x, y-1.3, z), (x, y-1.7, z)],
           (radius, radius, radius*.72), 14)


def _hanger(m, x):
    # A pair of short tackles. The top faces seat against the purlin.
    m.box(WOOD, (x, 0, -1.22), (10, 8, 2.44), .42)
    m.box(CANE, (x, 0, -2.52), (7.24, 5.5, 2.5), .38)
    for s in SIDES:
        m.line(STRAW, [(x+s*1.28, 0, -3), (x+s*2.4, -.4, -10.9),
                       (x+s*2.6, -2, -15.6), (x+s*.9, -2.6, -17.7)], .91, 8)
    for j in range(3):
        m.turn(INDIGO, (x, 0), [(-8.9+j*.9, 2.87), (-7.86+j*.9, 2.99)], 12)
    m.box(CANE, (x, 0, -17.63), (5.4, 8, 5.6), .7)
    _end(m, x, -4, -17.64, 1.46, WOOD)


def _fringe(m, x, z, length, tile):
    m.line(STRAW, [(x, 0, z+1), (x, 0, z-6)], .89)
    m.turn(CANE, (x, 0), [(z-6, 1.46), (z-5, 2.38), (z-2.7, 1.4)], 10)
    for j, (u, v) in enumerate(circle(12)):
        lean = .6 if x > 0 else -.6
        m.line(tile, [(x+u, v, z-5.48), (x+u*1.67, v*1.51, z-8.42),
                      (x+2.61*u+lean, v*2.21, z-length+1.9*(j%4)/3)], .56, 6)
    m.turn(LINEN, (x, 0), [(z-9.1, 2.21), (z-7.6, 2.28)], 12)


def _shuttle(m):
    # A wood relief across the pinned sample. Wrap on either side of the quill.
    def point(u, v, y=-3.76):
        a = .4
        return u*cos(a)-v*sin(a), y, -52+u*sin(a)+v*cos(a)

    for s in SIDES:
        profile = [(-28, 0), (-18, s*5), (-14, s*6.3),
                   (14, s*6.3), (18, s*5), (28, 0)]
        m.line(WOOD, [point(u, v) for u, v in profile], 2.19, 10)
        m.line(CANE, [point(s*17, -4.4), point(s*17, 4.4)], 1.84, 10)
        x, y, z = point(s*21, 0)
        m.line(WOOD, [(x, 0, z), (x, -5.6, z)], 2.46, 10)
        _end(m, x, y-1.15, z, 1.36, CANE)
    m.line(WOOD, [point(-24, 0), point(24, 0)], 1.23)
    m.line(MADDER, [point(u, 0) for u in (-14, -11, 9, 14)], (2.6, 3.48, 3.28, 2.7), 16)
    for s in SIDES:
        m.line(STRAW, [point(s*12.1, 0), point(s*13.35, 0)], 3.43, 13)
    # Fine warp cords sit behind the shuttle and disappear into the rails.
    for s in SIDES:
        for j in range(3):
            x = s*(16+4*j)
            m.line(LINEN, [(x, -1.66, -18), (x, -1.8, -87)], .51, 7)


def _knot(m):
    """Five teardrop loops. Match the sewn plum branch on the counter."""
    for s in SIDES:
        m.line(WOOD, [(s*28, .1, -57), (s*26, -3.8, -57),
                      (s*16, -3.8, -57)], 2.42, 10)
    ring = [(18.87*u, -3.61, -57+18.87*v) for u, v in circle(44)]
    m.line(WOOD, [*ring, ring[0]], 1.83, 10)
    for i in range(5):
        a = pi/2+i*tau/5
        loop = []
        for j in range(21):
            t = tau*j/20
            u, v = 9.6+7.8*cos(t), 4.93*sin(t)*(1+.26*cos(t))
            loop.append((u*cos(a)-v*sin(a), -3.78+.71*sin(t), -57+u*sin(a)+v*cos(a)))
        m.line(CANE, loop, 1.62, 8)
    m.line(WOOD, [(0, 0, -57), (0, -5.82, -57)], 4.68, 18)
    _end(m, 0, -5.66, -57, 3.61, LINEN)
    _end(m, 0, -6.92, -57, 1.86, MADDER)


def craft(m):
    merchant = m.shape == 1
    w, _, h = m.row['spanCm']
    hem = 18-h
    span = .5*w-10
    for s in SIDES:
        _hanger(m, s*22)
        m.box(WOOD, (s*span, 0, (hem-18)/2), (3.7, 4.76, -hem-17), .46)
        m.box(CANE, (s*span, 0, hem+3), (4.36, 5.19, 3.43), .74)
        _fringe(m, s*(span-2), hem, 18, MADDER if merchant else INDIGO)
    for z, radius in ((-18, 3.65), (hem, 2.91)):
        m.line(WOOD, [(-w/2, 0, z), (w/2, 0, z)], radius, 16)
        for s in SIDES:
            m.line(CANE, [(s*(w/2-5), 0, z), (s*(w/2-2.2), 0, z)], radius+.61, 16)
            _end(m, s*span, -radius+.45, z, 1.36, CANE)
    _stretched(m, 0, 2*span-13.73, -18, hem, PEONY if merchant else CLOUD, 4)
    for s in SIDES:
        _stretched(m, s*(span-3.77), 6.38, -18, hem, BROCADE, 0)
    if merchant:
        _knot(m)
        _fringe(m, 0, hem, 17, CANE)
    else:
        _shuttle(m)
    m.block((0, 0, -18), (w, 7.3, 7.3))
    m.block((0, -1.1, (hem-18)/2), (2*span+3, 6, -hem-18))
    m.block((0, 0, hem), (w, 6, 6))
