"""Cabinetmaking and tabletop articles for the four houses at the east cross.

Dimensions are in centimetres. The front looks along -Y. The counter tops
are planar stock, sized to take separate boards, tools and wear records.
"""
from __future__ import annotations

from math import cos, sin, tau

from build_shuangjin_details import (
    BLUE, BRASS, CLAY, DISH, DISK, IRON, JADE, JAR, LINEN, WOOD,
    fold,
)

SIDES = (-1, 1)
PAPER, KRAFT, LEDGER, CLOTH, RATTAN, STAVES, HIDE, GRAIN = range(4, 12)


def _pin(m, x, y, z, r=1, tile=BRASS):
    m.cord([(x, y+.3, z), (x, y-.6, z)], r, tile, 8)


def _plate(m, x, y, z, size=1):
    """A drop pull on a brass escutcheon, held by two dark rivets."""
    m.block((x, y-.24, z-3*size), (8*size, .78, 6*size), BRASS, .1)
    for s in SIDES:
        _pin(m, x+s*2.9*size, y-.6, z, .57*size, IRON)
    m.cord([(x, y, z), (x, y-2.25*size, z)], size, BRASS, 9)
    ring = [(x+2.05*size*cos(j*tau/12), y-1.7*size, z+size*(2.1*sin(j*tau/12)-2)) for j in range(13)]
    m.cord(ring, .52*size, BRASS, 6)


def _drawer(m, x, y, z, w, h, mark):
    m.block((x, y+1, z), (w, 4, h), WOOD, .52)
    m.block((x, y-.82, z+2), (w-4, .8, h-4), HIDE if mark else GRAIN, .15)
    _plate(m, x, y-1.21, z+h*.56)
    if mark:
        m.block((x+w*.29, y-1.26, z+h*.58), (w*.17, .31, h*.22), KRAFT, .06)


def _trestle(m, w, d, h, g):
    """A fitted top, end rails, projecting pins and pegged lower stretchers."""
    u, v = w/2-g*.95, d/2-g*.95
    m.block((0, 0, h-5), (w, d, 5), WOOD, .8)
    m.block((0, 0, h-7), (w-4, d-4, 2.4), WOOD, .5)
    for s in SIDES:
        for t in SIDES:
            m.block((u*s, v*t, 0), (g, g, h-5.5), WOOD, .84)
            m.block((u*s, v*t, 1), (g+.84, g+.84, 4.5), IRON, .33)
            m.block((u*s, v*t, h-13), (g+1, g+1, 5.8), WOOD, .66)
        m.block((s*u, 0, 12), (g*.72, 2*v, g*.7))
        m.block((s*u, 0, h-15), (g*.74, 2*v, 9))
        m.block((0, s*v, h-16), (2*u, g*.71, 10))
        for z in (14, h-11):
            _pin(m, s*u, -v-g*.5, z, g*.13, GRAIN)
    m.block((0, 0, 12), (2*u+g*.5, 5, g*.6))
    m.hulls.append(((0, 0, 0), (w-6, d-6, h-5)))
    m.hulls.append(((0, 0, h-5), (w, d, 5)))


def _roll(m, x, y, z, length, radius, side, tile):
    def p(a):
        return (x, y+a, z+radius) if side else (x+a, y, z+radius)
    m.cord([p(-length/2), p(length/2)], radius, tile, 14)
    m.cord([p(-length/2-1.3), p(length/2+1.3)], radius*.43, WOOD, 10)
    for s in SIDES:
        mid = s*length*.32
        m.cord([p(mid-.81), p(mid+.81)], radius+.16, BLUE if side else HIDE, 12)


def _counter(m):
    w, d, h = m.size
    _trestle(m, w, d, h, 9)
    # A flat file and a cradle for rolled stock. The right drawer stands
    # proud of the other two. Keep the back enclosed against salt air.
    m.block((0, 3, 18), (127, 49, 3.3))
    m.block((0, 25, 21), (119, 4, 39))
    m.block((0, 0, 49), (122, 52, 20))
    for j in range(3):
        x = 40*j-40
        _drawer(m, x, -31 if j == 2 else -27, 50, 39, 17.5, j != 1)
        if j == 2:
            m.block((x, -27, 50), (36, 7, 17))
    for x in (-61, 8, 61):
        m.block((x, 1, 19), (4, 46, 30))
    for i, (x,z,length) in enumerate(((-26,21.3,57), (-25,29.4,51), (-29,37.5,47))):
        _roll(m, x, -3, z, length, 4.06, False, KRAFT if i == 1 else PAPER)
    for j in range(4):
        z = 21.3+j*4.2
        m.block((34+j*.54, 2, z), (38-j, 36, 4.2), PAPER if j else KRAFT)
    m.block((34, 0, 38.1), (8.4, 26, 3.4), 11)


def _paper_tooling(m):
    """A cut lotus stencil, folded sheets, bone folder and handled seal."""
    m.block((0, 0, 0), (94, 46, 4), WOOD, .78)
    for u in (-40, 40):
        m.block((u, 0, 3.7), (4, 45, .93), GRAIN, .19)
    for j in range(5):
        m.block((-11+.29*j, 1-.32*j, 4+.39*j), (51-j, 32+j*.56, .41), PAPER, .064)
    # A small relief block for the paper worker. Cut pairs of tapered
    # leaves either side of the stem, following the turn of the petal.
    m.block((-16, 2, 5.96), (29, 26, 3.3), 15, .5)
    m.block((-16, 2, 9.24), (27, 24, .3), HIDE, .07)
    for i in range(10):
        a = i*tau/10
        u, v = cos(a), sin(a)
        points = [(-16+u*t-v*q, 2+v*t+u*q, 9.52+h)
                  for h in (0, .65) for t,q in ((2.1,0), (6,-1.59), (11,0), (6,1.59))]
        m.loft([points[:4], points[4:]], GRAIN)
        m.cord([(-16+u*t, 2+v*t, 10.17) for t in (3,8.1)], .14, BRASS, 5)
    m.spin((-16, 2, 9.53), (4.81, 4.81, 1.23), DISK, CLAY, 10)
    # Tamp pad, stopper and pigment basin at the far end of the board.
    m.block((28, 9, 4), (13, 13, 5), CLAY)
    m.block((28, 9, 9), (11, 11, 1.8), BRASS)
    m.spin((28, 9, 10.8), (10, 10, 20.2), [(.82,0), (.59,.14), (.49,.57),
           (.93,.69), (1,.83), (.81,.98), (.62,1)], JADE, 18, .04)
    m.spin((27, -9, 4), (16, 16, 4.2), DISH, CLAY, 18)
    m.spin((27, -9, 6.26), (12, 12, 1.14), DISK, 3, 16)
    m.cord([(7,-11,6.63), (6,5,6.67), (5,16,6.58)], .77, 2, 9)
    m.cord([(-36,-19,5.13), (-12,-19,5.21)], 1.2, WOOD, 9)
    m.cord([(-17,-19,5.22), (-13,-19,5.22)], 1.37, BRASS, 10)
    m.cord([(-13,-19,5.21), (-6,-19,5.06)], .58, IRON, 8)
    m.hulls.extend([((0, 0, 0), (94, 46, 11)), ((28, 9, 11), (12, 12, 20))])


def _teapot(m, x, y, z):
    # A dark thrown kettle on a brass foot. The folded handle arcs
    # between riveted cheeks on opposite sides of the belly.
    m.spin((x, y, z), (28, 28, 21), [(.58,0), (.65,.07), (.94,.16), (1,.34),
           (.91,.69), (.73,.89), (.64,.92), (.64,1)], IRON, 24, .015)
    for h, r in ((1,9), (16,12), (20,9.1)):
        m.hoop((x,y,z+h), (r,r), .6, BRASS)
    m.spin((x,y,z+21), (20,20,4.2), [(1,0), (1,.28), (.66,.72), (.29,1)], CLAY, 20)
    m.spin((x,y,z+25), (6.1,6.1,4), [(.59,0), (1,.62), (.75,1)], GRAIN, 12)
    for s in SIDES:
        m.cord([(x, y+10*s, z+15), (x, y+15*s, z+15)], 2.62, BRASS, 12)
    path = [(x, y+15*cos(t*.5*tau/24), z+15+24*sin(t*.5*tau/24)) for t in range(25)]
    m.cord(path, 1.28, IRON, 9)
    m.cord(path[7:18], 1.96, RATTAN, 11)
    m.cord([(x-10,y,z+6), (x-16,y,z+8), (x-19,y,z+14), (x-20,y,z+19),
            (x-23,y,z+22), (x-27,y,z+23)], 2.69, IRON, 12)
    m.cord([(x-25,y,z+22.5), (x-27.5,y,z+23.1)], 3.21, BRASS, 14)
    m.cord([(x-27.45,y,z+23.13), (x-27.65,y,z+23.19)], 2.37, IRON, 12)


def _kettle_shelf(m):
    for x in (-52, 48):
        for s in SIDES:
            m.block((x, 19*s, 0), (8, 8, 46))
            m.block((x, 19*s, 3), (9, 9, 4), GRAIN)
        m.block((x, 0, 8), (6, 40, 6))
    m.block((0, 0, 12), (103, 40, 4))
    m.block((0, 18, 16), (102, 6, 30))
    m.block((0, 0, 45), (124, 61, 5), WOOD, 1)
    m.block((0, -23, 37), (116, 4, 9), WOOD)
    for j in range(6):
        _pin(m, -47+19*j, -25, 41, 1.1, GRAIN)
    # A deep stack of saucers and a tied bin for spent leaves.
    for i in range(4):
        m.spin((-23, 0, 16+i*3.7), (30,30,7), DISH, 2 if not i % 2 else JADE, 16)
    m.spin((20, 0, 16), (31, 31, 21), [(.8,0), (1,.77), (.96,.96), (.75,1)], RATTAN, 16)
    m.spin((20, 0, 37), (32,32,2.6), DISK, RATTAN, 16)
    m.hoop((20,0,34), (15.57,15.57), .8, HIDE)
    m.spin((-28, 2, 50), (40, 40, 3.3), DISK, IRON, 23)
    _teapot(m, -28, 2, 53.3)
    m.block((26, -3, 50), (51, 43, 2.7), HIDE)
    for s in SIDES:
        m.block((26, -3+s*21, 52), (51, 2, 3.1))
        m.block((26+s*24, -3, 52), (2, 41, 3.1))
    for x, y in ((12,5), (28,6), (42,6), (33,-11), (16,-10)):
        m.spin((x,y,52.7), (12,12,7.8), DISH, 0 if x==42 else JADE, 17)
        m.hoop((x,y,60.2), (5.92,5.92), .2, 2)
    m.hulls.extend([((0,0,0), (119,54,51)), ((-29,0,51), (54,37,43)), ((26,-3,51), (50,42,10))])


def _travel_bench(m):
    w, d, _ = m.size
    _trestle(m, w, d, 44, 7)
    for s in SIDES:
        m.block((s*63, 23, 32), (7, 7, 55))
        m.block((s*63, -23, 42), (6, 6, 18))
        m.block((s*63, 0, 59), (7, 54, 5))
        _pin(m, 63*s, -26, 60, 1.2, GRAIN)
    for j in range(-4,5):
        m.block((j*13, 22, 43), (7 if not j % 2 else 4, 5, 39))
    m.block((0, 22, 79), (141, 9, 8), WOOD, 1.2)
    m.block((0, 22, 52), (127, 5.8, 6), WOOD, .8)
    # A cloth-wrapped travel bundle just inside the right arm. Two feet
    # of empty woven seating remain beside it and the rolled reed mat.
    m.block((0, -3, 44), (116, 44, 3), RATTAN, .77)
    fold(m, (30, 0, 47), (45, 35, 13), BLUE, 1)
    fold(m, (31, 1, 58.6), (38, 31, 11), LINEN, 2)
    for x in (21, 40):
        m.cord([(x,-16,47), (x,-17,55), (x,-14,65), (x,-8,69), (x, 8,69),
                (x, 14,66), (x,16,58), (x,16,47)], .97, HIDE, 7)
    _roll(m, 29, -1, 68, 40, 5.5, False, STAVES)
    m.hulls.extend([((0,22,44), (139, 10, 43)), ((29, 0, 44), (47,37,35))])


def _folio(m, x, y, z, w, d, h, tile):
    # A stitched booklet with a distinct cover above and below the page
    # block. The binding crosses the outer margin in four places.
    m.block((x,y,z), (w,d,.49), tile, .08)
    m.block((x+.18,y,z+.48), (w-.9,d-1,h-1), PAPER, .16)
    m.block((x,y,z+h-.53), (w,d,.53), tile, .09)
    m.block((x-w*.46,y,z), (w*.093,d,h), tile, .34)
    for v in (-.38,-.16,.16,.38):
        a = x-w*.5
        m.cord([(a+2.1, y+d*v, z+.18), (a-.2, y+d*v, z+.18),
                (a-.2, y+d*v, z+h-.1), (a+1.9, y+d*v, z+h-.1)], .23, LINEN, 5)


def _press(m):
    """A copyist's screw press, two bed rails, a quire between boards."""
    _trestle(m, 123, 66, 77, 9)
    m.block((0, 1, 16), (95, 45, 5))
    for x in (-23, 24):
        for j in range(4):
            m.block((x-.73*j, -2, 21+j*5), (39, 35, 5), KRAFT if j % 2 else LEDGER)
        m.block((x, -2, 41), (42, 38, 4), WOOD, .81)
    for s in SIDES:
        x = 43*s
        m.block((x, 1, 77), (14, 50, 6))
        m.block((x, 1, 81), (11, 14, 46))
        m.block((x, 1, 119), (12.6, 16, 6), IRON, .6)
        _pin(m, x, -7, 122.5, 1.47)
        for t in SIDES:
            m.cord([(x, 22*t, 81), (x, 4*t, 103)], 3.3, WOOD, 9)
    m.block((0, 1, 113), (101, 17, 12))
    m.block((0, 1, 77), (71, 49, 5.5), HIDE)
    for j in range(4):
        m.block((.62*cos(j), 1+.35*sin(j), 82.5+3.5*j), (52, 39, 3.53),
                LEDGER if j==3 else PAPER, .47)
    m.block((0, 1, 96.49), (66, 45, 4.51))
    m.block((0, 1, 101), (61, 13, 5))
    m.spin((0,1,106), (14,14,3), DISK, IRON, 17)
    m.spin((0,1,109), (6,6,31), DISK, WOOD, 15)
    for z, turns in ((109,1.6), (125,5.1)):
        count = round(turns*16)
        thread = [(3.32*cos(a), 1+3.32*sin(a), z+2.6*i/16) for i in range(count+1)
                  for a in (i*tau/16,)]
        m.cord(thread, .87, GRAIN, 6)
    m.spin((0,1,138), (11,11,11), DISK, IRON, 14)
    m.cord([(-29,-10,143), (28,11,143)], 1.94, WOOD, 10)
    for s in SIDES:
        m.cord([(s*26, 1+s*9.6, 143), (s*30, 1+s*11, 143)], 2.34, BRASS, 9)
    m.hulls.extend([((0,1,77), (93,49,48)), ((0,1,125), (60,21,24))])


def _carcase(m, width, depth, height):
    """Inset back, raised foot, two long cheeks and a single continuous cap."""
    w, d, h = width, depth, height
    for s in SIDES:
        for t in SIDES:
            x, y = s*(w/2-9), t*(d/2-9)
            m.block((x, y, 0), (10, 10, 12))
            m.block((x, y, 2), (11, 11, 2.6), BRASS, .43)
        m.block((s*(w/2-6), 1, 8), (6.5, d-8, h-14))
        m.block((s*(w/2-6), 3-d/2, 12), (7.1, 4, h-17), WOOD, .82)
        for z in (16, h-11):
            _pin(m, s*(w/2-6), 1-d/2, z, 1.02, BRASS)
    m.block((0, d/2-5, 9), (w-15, 4, h-16))
    m.block((0, 0, 8), (w-4, d-3, 6))
    m.block((0, 0, h-9), (w-3, d-4, 5))
    m.block((0, 0, h-5), (w, d, 5), WOOD, .94)
    m.hulls.append(((0, 0, 0), (w-4, d-4, h)))


def _scriptures(m):
    """Bound folios in the dry lower case, sutra rolls in the pigeonholes."""
    _carcase(m, *m.size)
    for j in range(3):
        x = (j-1)*38
        m.block((x, 1, 14), (36, 40, 30))
        _drawer(m, x, -21, 14, 36.7, 30, True)
    for h in (44, 81, 118, 155):
        m.block((0, -1, h), (118, 43, 4))
        m.block((0, -22, h+2.8), (117, 2.4, 1.5), HIDE, .25)
    for x in (-20, 20):
        m.block((x, 0, 47), (4, 42, 140))
    # Long rolls sit end-out on two different shelves. The reading bay
    # has a rolled guide and room for the bundle now under the press.
    for row in range(4):
        for col in range(3):
            x, z = (col-1)*39, 48+37*row
            k = col+3*row
            if k in (3, 5, 7, 10, 11):
                for j in range(3):
                    _roll(m, x+(j-1)*10.5, -1, z-.12, 33-j, 5.2, True, KRAFT if (j+k) % 3 else LEDGER)
                if k in (3, 7, 11):
                    for s in SIDES:
                        _roll(m, x+s*5.25, -3, z+8.61, 30, 5.22, True, PAPER)
            elif k in (2, 8):
                m.block((x, -1, z), (32, 34, 20), HIDE)
                m.block((x, -1, z+18), (33, 35, 4))
                _plate(m, x, -18.08, z+13, .9)
                m.block((x-8, -18.16, z+8), (5, .61, 8), LEDGER, .1)
            else:
                for j in range(3+k % 2):
                    _folio(m, x+sin(k+j), -2.5+cos(j), z+j*5.32,
                           30-j, 31, 5.32, (CLOTH, HIDE, STAVES)[(j+k) % 3])


def _powder(m, x, y, z, r, seed):
    # Low conical pile with a small displaced crest and a broken lip.
    rings = []
    for scale, h in ((1,0),(.89,.13),(.62,.24),(.23,.36)):
        ring = []
        for j in range(13):
            a = tau*j/13
            reach = r*scale*(1+.06*cos(a*3+seed))
            ring.append((x+cos(a)*reach+h, y+sin(a)*reach-h*.43,
                         z+r*h*(1+.17*sin(a*2.43+seed))))
        rings.append(ring)
    m.loft(rings, 15 if seed else KRAFT)


def _weighing(m):
    """A steelyard held out from the back upright, the pan partly full."""
    _trestle(m, 142, 73, 76, 8.5)
    # Tare weights are kept in the shallow flat case underneath.
    m.block((0, 0, 15), (126, 43, 4))
    m.block((0, 0, 19), (78, 40, 24), HIDE, 1.22)
    m.block((0, 0, 42), (81, 42, 4))
    _plate(m, 0, -20, 37, 1.5)
    for s in SIDES:
        m.block((s*31, 0, 19), (4, 40.8, 27.3), BRASS, .4)
    # The fulcrum is above the hook. The graduations start at it and
    # run along the long end of the beam towards the sliding weight.
    m.block((-16, 12, 76), (31, 32, 6))
    m.block((-16, 21, 80), (7, 7, 58), WOOD, .88)
    m.block((-16, 6, 129), (6, 44, 6), WOOD, .63)
    m.cord([(-16,21,104), (-16,1,130)], 2.48, WOOD, 10)
    m.block((-16, -10, 128), (7, 4, 8), BRASS, .5)
    _pin(m, -16, -12, 131, 1.5, IRON)

    def height(x):
        return 118+(x+16)*.043

    a, b = -58, 55
    m.cord([(a, -10, height(a)), (b, -10, height(b))], 1.89, WOOD, 13)
    for u in (a, -17, 52):
        m.cord([(v, -10, height(v)) for v in (u,u+3.6)], 2.26, BRASS, 12)
    for j in range(21):
        x = -10+2.8*j
        m.cord([(v, -10, height(v)) for v in (x,x+(.86 if not j % 4 else .4))], 1.95, GRAIN, 9)
    m.hoop((-16, -10, 123), (2.63,6.1), .79, BRASS, True)
    for x in (-45, 19):
        m.hoop((x,-10,height(x)-1), (3,4.1), .63, BRASS, True)
    m.cord([(19,-10,height(19)-4.2), (19,-10,102)], .73, HIDE, 7)
    m.spin((19,-10,89), (13,13,14), [(.9,0),(1,.17),(.61,.85),(.35,1)], BRASS, 12)
    m.hoop((19,-10,92.4), (5.91,5.91), .37, IRON)
    for j in range(3):
        a = tau*j/3
        m.cord([(-45,-10,height(-45)-4.5), (-45+13*cos(a),-10+13*sin(a),89)],
               .46, LINEN, 6)
    m.spin((-45,-10,84), (27,27,5.4), [(.35,0),(.83,.34),(1,.89),(1,1),
           (.91,.92),(.79,.44),(.34,.16)], BRASS, 18)
    _powder(m, -45, -10, 85.88, 10.3, 1)
    for j in range(4):
        x = 27+j*10
        m.spin((x, 17, 76), (9,9,13-j*1.46), [(.97,0),(1,.24),(.51,.76),(.44,.96),(.39,1)],
               IRON if j else BRASS, 12)
    for j in range(2):
        m.block((46+j, -11, 76+j*3.1), (23, 29, 3.1), LEDGER, .68)
    m.hulls.extend([((-16,18,76), (14,13,62)), ((0,-10,84), (114,19,39))])


def _sticks(m, x, y, z, h, tile):
    """Closely packed incense sticks, two bands and a paper sleeve."""
    m.spin((x,y,z), (13.7,13.7,h), [(1, 0), (1,1)], RATTAN, 10)
    m.spin((x,y,z+h*.26), (14.4,14.4,h*.4), DISK, tile, 14)
    for a in (.31, .61):
        m.spin((x,y,z+h*a), (14.9,14.9,1), [(1,0), (1,1)], HIDE, 12)
    for j in range(13):
        a = j*tau/13
        u, v = cos(a), sin(a)
        m.cord([(x+6.24*u,y+6.24*v,z+h*.53), (x+6.66*u,y+6.66*v,z+h+1.7+.94*cos(j))],
               .76, WOOD if j % 3 else 15, 5)


def _stock_case(m):
    _carcase(m, *m.size)
    # Two tiers of shallow lidded boxes and three bays of jar stock.
    # A thin runner shelf in the 10 mm gap carries the upper drawer row.
    # Its ends enter the side cheeks behind the projecting drawer fronts.
    m.block((0, 0, 33), (169, 37, 1.1))
    # Slide pulls and small paper labels are visible from the doorway.
    for row in range(2):
        for j in range(4):
            x = (j-1.5)*41
            z = 14+row*20
            m.block((x, 0, z), (39, 35, 19))
            _drawer(m, x, -18, z, 39, 19, j != row)
    for z in (54, 102, 156):
        m.block((0, -1, z), (169, 40, 5))
        m.block((0, -20, z+.4), (169, 3, 4.1))
    for s in SIDES:
        m.block((s*28, -1, 59), (4, 36, 149))
        m.block((s*28, -19, 59), (5, 2, 148))
    for row, z in enumerate((59,107,161)):
        for j in range(3):
            x = (j-1)*55
            key = j+row*3
            if key in (0, 2, 4, 7):
                for i in range(3):
                    _sticks(m, x+(i-1)*16, -6+2*cos(i), z, 28+4*((key+i) % 3),
                            (PAPER, CLOTH, KRAFT)[(i+row) % 3])
            elif key in (1, 8):
                for i in range(3):
                    m.block((x+sin(i), -3, z+10*i), (39+i, 29, 9.3), RATTAN, 1.26)
                    m.block((x+sin(i), -3, z+10*i+7.3), (40+i, 31, 2.7), WOOD)
                    m.block((x+sin(i), -3, z+10*i), (7, 31.5, 10.1), CLOTH, .56)
            else:
                for s in SIDES:
                    h = 27+6*((j+s+row) % 3)
                    u = x+s*12
                    m.spin((u, -1, z), (23,23,h), JAR, CLAY if s>0 else JADE, 13)
                    m.spin((u, -1, z+h-.36), (15,15,3), DISK, WOOD, 11)
                    m.block((u, -12.4, z+.44*h), (7.5, .55, h*.21), KRAFT, .1)


def _packing_bench(m):
    w, d, h = m.size
    _trestle(m, w, d, h, 10)
    # Slatted screens keep the airy space below the paper counter dark.
    # Leave the right side open for the low basket and spare lengths.
    m.block((0, 0, 16), (164, 63, 5.5))
    m.block((0, 27, 21), (156, 7, 59))
    for x in (-78, 19, 78):
        m.block((x, 0, 21.5), (5, 56, 60))
    m.block((-29, -23, 21), (94, 5.1, 58), STAVES, .83)
    m.block((-29, -28, 30), (96, 6, 6))
    m.block((-29, -28, 72), (96, 6, 8))
    for i in range(13):
        m.block((-71+7*i, -27.2, 34), (4.1, 5.1, 40), WOOD, .58)
    for s in SIDES:
        m.block((-29+44*s, -29, 22), (7, 6, 58))
        _pin(m,-29+44*s,-32,76,1.4)
        _pin(m,-29+44*s,-32,33,1.4)
    m.spin((48, -3, 21.5), (47,44,35), [(.84,0), (.98,.23),(1,.86),
           (.96,.96),(.81,1),(.73,.42)], RATTAN, 15)
    # Leave the ends clear of the inward curve below the basket rim.
    for j in range(3):
        _roll(m, 40+j*8, -3, 36.2, 19, 4, True, PAPER)
    for j in range(2):
        _roll(m, 44+j*8, -3, 43, 21, 4, True, KRAFT)
    m.hoop((48, -3, 49), (23.32,21.82), .93, HIDE)


def _mixing_set(m):
    # A low rimmed board, a working mortar with a turned pestle,
    # a measuring spoon, three small cones and a polygonal clay dish.
    m.block((0, 0, 0), (84, 45, 3), WOOD, .86)
    for s in SIDES:
        m.block((s*40, 0, 2.8), (4, 44.3, 3), HIDE, .4)
    m.spin((-20, 3, 3), (26,26,15), [(.71,0), (.79,.07), (.94,.38),
           (1,.89), (.98,1), (.78,1), (.74,.88), (.62,.37), (.41,.24)], JADE, 22)
    m.hoop((-20, 3, 5.1), (10.7,10.7), .43, IRON)
    _powder(m, -20, 3, 7.4, 7.94, 1)
    m.cord([(-19,2,7),(-21,3,13),(-27,5,26),(-30,6,31)], 2.11, WOOD, 12)
    m.cord([(-27,5,26),(-30,6,31)], 2.74, GRAIN, 12)
    m.spin((13, -3, 3), (23, 23, 3.9), DISH, CLAY, 16)
    _powder(m, 13, -3, 4.5, 8.4, 0)
    for x, y, z in ((31, 1,9), (28,10,11), (35,8,10)):
        m.spin((x,y,3), (6,6,z), [(.84,0), (1,.04), (.34,.63), (.11,1)], 15, 11)
    m.cord([(-25,-15,3.78), (-3,-16,3.77), (2,-15,4)], .84, HIDE, 7)
    m.spin((4, -15, 3), (7, 4, 1.8), DISH, BRASS, 12)
    m.block((6, 14, 3), (29, 10, 2), LEDGER)
    m.hulls.extend([((0,0,0), (84,45,8)), ((-20,3,8), (26,26,15))])


def _drying_frame(m):
    """Move a whole slatted tray from the packing rail to a ventilated stand."""
    for s in SIDES:
        for t in SIDES:
            x, y = 77*s, 26*t
            m.block((x, y, 0), (7, 7, 111))
            m.block((x, y, 1), (8, 8, 6), IRON)
        m.block((0, 26*s, 14), (155, 6, 8))
        m.block((0, 26*s, 99), (155, 6, 9))
        m.cord([(s*77, -25, 26), (s*77, 24, 97)], 2.1, WOOD, 8)
        m.block((s*77, 1, 108), (9, 65, 5))
        for z in (13, 48, 82):
            m.block((s*71, 0, z), (7, 59, 5))
            _pin(m, s*71, -29.6, z+2, 1.18)
    # Three successive batches. Leave room on the upper tray for
    # the fresh stock still being tied on the other worktop.
    for j, z in enumerate((18, 53, 87)):
        v = (-2, -10, 0)[j]
        m.block((0, v, z), (140, 54, 2.5), RATTAN, .34)
        for t in SIDES:
            m.block((0, v+25*t, z+2), (142, 4, 6.5), WOOD, .47)
            m.block((t*69, v, z+2), (4, 50, 6.5))
        _plate(m, 0, v-27, z+5.3, .81)
        for i in range(38-j*7):
            x = -62+i*3.21
            y = v-21+(i*37 % 11)*.35
            length = 29+(i*71 % 13)*.59
            m.cord([(x,y,z+3.68), (x+.54,y+length,z+3.68)], 1.3, GRAIN if j else 15, 6)
            m.cord([(x,y,z+3.68), (x-.17,y-1.56,z+3.68)], 1.14, CLAY, 6)
    m.block((0, 1, 108), (153, 59, 4), WOOD, .72)
    # Two clay jars hold fanned examples. Shorter bundles already
    # have a paper sleeve in the colour of the corresponding batch.
    for j in range(4):
        _sticks(m, 5+17*j, -8, 112, (25,31,29,27)[j], (CLOTH,PAPER,KRAFT,LINEN)[j])
    for j, x in enumerate((-53, -23)):
        m.spin((x, -8, 112), (24,22,16), [(.65,0), (.78,.09), (1,.64),
               (.82,.92), (.85,1), (.68,1), (.7,.48)], CLAY if j else 1, 14)
        for k in range(13):
            a = k*tau/13
            dx = 6*cos(a)
            dy = 5.4*sin(a)
            tip = 147+2*cos(k*1.32)
            end = (x+dx*2.1, -8+dy*2, tip)
            m.cord([(x+dx*.36, -8+dy*.37, 119), end], .58, 15 if j else KRAFT, 6)
            m.cord([end, (end[0]+dx*.13, end[1]+dy*.13, tip+2.21)], .61, IRON, 6)
    m.hulls.extend([((0,0,0), (160,60,112)), ((0,-5,112), (134,29,35))])


def _offering(m, x, y, z, r, seed):
    """Folded, sharp creases echo the lantern cups left on the street."""
    m.spin((x,y,z), (r,r,3.5), [(.72,0), (1,.8), (.85,1)], HIDE, 10)
    m.spin((x,y,z+2.8), (r*.46,r*.46,r*.54), DISK, BRASS, 9)
    for layer, reach in ((0, 1), (1, .63)):
        for j in range(7):
            a = tau*(j+layer*.44+seed*.31)/7
            u, v = cos(a), sin(a)
            sections = []
            for d,q,h,t in ((.22,.11,.16,.04), (.61,.31,.44,.13), (1,.04,.68,.025)):
                k = d*reach
                points = ((-q,0), (0,-t), (q,0), (q,.025), (0,.025-t), (-q,.025))
                sections.append([(x+r*(u*k-v*b), y+r*(v*k+u*b), z+r*(h+layer*k*.46+c))
                                 for b,c in points])
            m.loft(sections, PAPER if layer else (KRAFT, CLOTH, LINEN)[seed % 3])


def _paper_case(m):
    """A flat-file base, open drying shelves and a batten for cut patterns."""
    _carcase(m, *m.size)
    for j in range(2):
        x = 27*(2*j-1)
        m.block((x, 3, 14), (53, 38, 41))
        for i in range(3):
            _drawer(m, x, -18.5, 14+i*13.62, 53, 13.4, (i+j) % 2)
    for h in (55, 89, 121, 157):
        m.block((0, -1, h), (117, 43, 4))
        m.block((0, -22, h+2.5), (119, 3, 1.8), HIDE, .3)
    for j in range(4):
        x = -40+j*26.5
        _offering(m, x, -8, 93, 12.4, j)
        if j != 1:
            _offering(m, x, -9, 125, 11.5, j+6)
    # Folded packets with two linen tapes. Upper proof cards hang
    # from the projecting lip, with a partly used stack behind.
    for j in range(2):
        x = 26*(2*j-1)
        for i in range(4):
            m.block((x+sin(i+j), i-3, 59+5.5*i), (46, 33, 5.5),
                    KRAFT if (i+j) % 3 == 0 else PAPER, .41)
        for t in SIDES:
            m.block((x+14*t, -2, 58.8), (3, 36, 22.43), BLUE if j else HIDE, .41)
    _roll(m, 28, 2, 160.9, 40, 7.2, False, KRAFT)
    _roll(m, 26, -5.53, 172.77, 39, 6.1, False, PAPER)
    _roll(m, 29, -11.5, 160.9, 42, 6.2, False, PAPER)
    for i in range(4):
        x = -47+i*12
        m.block((x, 1, 161), (10.7, 32, 21-i*.67), (KRAFT, LINEN, LEDGER, CLOTH)[i])
        m.block((x, -15.24, 169), (6.62, 1, 8), PAPER, .1)


def _sun_hat(m, x, y, z):
    """Straw travelling hat on a peg. Course rings narrow towards the crown."""
    def ring(radius, offset):
        return [(x+radius*cos(i*tau/36), y-offset, z+radius*sin(i*tau/36)) for i in range(36)]
    courses = ((2,17.4), (5,17.1), (20,6.8), (26.9,.03),
               (27.7,.2), (28,1.6), (20,8.6), (5,19), (2,19.3))
    m.loft([ring(r,d) for r,d in courses], RATTAN)
    # The inside is hollow. A second loop behind the crown, independent
    # of the chin strap, bears on the peg through the upper rail.
    m.cord([(x-22,y-3.8,z-5), (x-12,y+5,z+7), (x-3,y+5,z+10.83),
            (x,y+5,z+11.4), (x+3,y+5,z+10.83), (x+12,y+5,z+7), (x+22,y-3.8,z-5)],
           .79, STAVES, 7)
    for r,d in ((27.7,2), (26.2,3.4), (21.2,7.7), (14.4,12.5), (5.2,19.1)):
        m.hoop((x, y-d, z), (r,r), .61 if r>25 else .41, HIDE, True)
    for j in range(14):
        a = tau*j/14
        m.cord([(x+r*cos(a), y-d, z+r*sin(a)) for r,d in ((5,19.1), (20,8.67), (27.4,2.12))],
               .31, STAVES, 6)
    m.cord([(x-19, y-3.3, z-13), (x-12, y-4, z-39), (x+1, y-6, z-49),
            (x+11, y-4, z-42), (x+19, y-3.3, z-13)], .69, HIDE, 7)


def _travel_rack(m):
    """A tea-room guest has left a hat, field pack and staff by the bench."""
    for s in SIDES:
        m.block((s*39, 0, 0), (11, 52, 6))
        m.block((s*39, 12, 5.6), (7, 8, 172))
        for z in (7, 156, 171):
            _pin(m, s*39, 8, z, 1.45, BRASS)
        m.cord([(s*39,-20,5), (s*39,10,48)], 3.43, WOOD, 8)
    for z in (43, 83, 151, 165):
        m.block((0, 12, z), (91, 7, 7))
    m.block((0, -3, 22), (81, 42, 5))
    m.block((0, -3, 27), (78, 41, 2.5), RATTAN)
    for x in (-16, 25):
        m.cord([(x,11,155), (x,-7,159)], 2.45, WOOD, 9)
        m.cord([(x,-6,159), (x,-8.5,159)], 3.1, BRASS, 11)
    _sun_hat(m, -16, -5, 149)
    # Two broad woven straps and a half-filled day pack.
    for s in SIDES:
        u = -6+13*s
        m.cord([(u,-7,61), (u,4,77), (u,7.6,89), (u,10,91), (u,15,91),
                (u,18,88), (u,18,74), (u,7,60)], 1.25, HIDE, 8)
    fold(m, (-6, -5, 29.5), (44, 33, 29), BLUE, 0)
    fold(m, (-6, -5, 56.5), (45, 31, 9), CLOTH, 4)
    _roll(m, -6, -6, 64, 49, 6.3, False, STAVES)
    for x in (-19, 7):
        m.cord([(x,7,30), (x,7,62), (x,-1,76), (x,-11,76), (x,-21,59),
                (x,-22,32), (x,-17,30), (x,7,30)], 1.13, HIDE, 8)
        m.block((x,-21,45), (4, 3, 6), BRASS, .38)
    # The shoe of the upright staff rests on the cross plinth.
    m.block((29, -3, 28), (13, 18, 5))
    m.cord([(28,-9,32), (26,-6,67), (24,-6,149), (25,-6,173)], 2.04, WOOD, 12)
    m.cord([(28,-9,32), (27.7,-8.5,38)], 2.63, IRON, 11)
    m.cord([(25,-6,170), (25,-6,175)], 3.4, BRASS, 12)
    for i in range(9):
        h = 118+i*2
        m.cord([(24.75,-6,h), (24.75,-6,h+1.9)], 2.48, STAVES, 10)
    m.hulls.extend([((0,0,0), (88,50,29)), ((0,11,29), (83,13,148)),
                    ((-7,-6,29), (57,35,51)), ((-16,-9,119), (55,32,58)),
                    ((25,-8,29), (7,7,146))])


def make_article(m):
    makers = (_counter, _paper_tooling, _kettle_shelf, _travel_bench, _press,
              _scriptures, _weighing, _stock_case, _packing_bench, _mixing_set,
              _drying_frame, _paper_case, _travel_rack)
    makers[int(m.row['id'][-2:])-1](m)
