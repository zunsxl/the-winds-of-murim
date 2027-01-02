"""D3-01 Customs House. Seven 4 m bays: the middle three rise as one open weighing hall round a monumental balance, the returns stay
two storeys high and dry for ledgers (west) and waiting (east). Main floor 0.6 m over the inspection court, steps recessed in the front.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import freight, kit
from tools.shuangjin.arch.landmarks.base import Landmark
from tools.shuangjin.arch.landmarks.teahouse import slope_rail

IN = (.06, .05, 0, 1)
DRY = (.1, .04, 0, 1)
Z2, PLATE = 4.2, 8.05
BX = (-13.8, -10, -6, -2, 2, 6, 10, 13.8)
# The stair is 2 m wide and turns once. Seven risers climb north to a landing in the corner, then seventeen run east along the wall
# and end where the archive and the bridge meet, 1.4 m short of the bridge column. A straight flight has no room for a landing at both ends.
RISERS, LOW_RISERS, GOING = 24, 7, .25
HEAD, RISE = -7.64, Z2 / RISERS
TURN = HEAD - (RISERS - LOW_RISERS - 1) * GOING      # east edge of the landing
EDGE = 5.03      # south side of the upper flight, 2 m from the bay post on the north wall
LANDING_Z, FOOT_Y = LOW_RISERS * RISE, EDGE - (LOW_RISERS - 1) * GOING
STAIR = (-13.6, HEAD, EDGE - .15, 7.2)
STAIR_LOW = (-13.7, TURN + .1, FOOT_Y + .86, EDGE - .14)       # the floor stops short of the upper treads of the lower flight


def _plinth(L, m, g):
    """Plinth with a moulded cap. The three open bays are cut by a flight recessed inside the front line."""
    low = min(g, L.low) - .4
    for a, b, k in (((-14, -7.5), (14, -7.5), [(12.0, 16.0, 9)]), ((14, -7.5), (14, 7.5), []), ((14, 7.5), (-14, 7.5), []), ((-14, 7.5), (-14, -7.5), [])):
        kit.stone_run(m, a, b, low, -.17, .5, .3, color=(.15, .02, .18, 0), out=.03, skip=k, lengths=(.8, 1.4))
        kit.stone_run(m, a, b, -.17, 0.0, .62, .17, "Stone_Pale", color=(.2, .15, .1, .2), out=.09, skip=k, lengths=(1.1, 1.9), core=False, bevel=.025)
    kit.stone_steps(m, (0, -7.42, g), (0, 1), 3.6, 4, -g / 4, .36, base=low - g, cheeks=.0, color=(.12, .3, .08, .2))
    for sx in (-1, 1):
        m.box((sx * 1.9, -6.9, (low) / 2), (.2, 1.24, -low), "Stone_Ashlar", 0, .02, (.2, .1, .15, .3))
    L.steps = {"side": "S", "rect": [-2, 6.3, 2, 7.5]}


def _floors(n):
    """Flags in the hall, boards in the returns and upstairs, trimmed round the stair."""
    kit.flags(n, -6.2, 6.2, -6.35, 7.2, 0, "Stone_Paver", color=(.08, .15, 0, 1), size=(.9, 1.4), row=.8)
    kit.flags(n, -6.2, -2.0, -7.4, -6.35, 0, "Stone_Paver", color=(.12, .15, 0, .6), size=(.9, 1.4), row=.5), kit.flags(n, 2.0, 6.2, -7.4, -6.35, 0, "Stone_Paver", color=(.12, .15, 0, .6), size=(.9, 1.4), row=.5)
    kit.planks(n, -13.7, -6.25, -7.2, 7.2, 0, "y", "Timber_Worn", .27, color=IN), kit.planks(n, 6.25, 13.7, -7.2, 7.2, 0, "y", "Timber_Worn", .27, color=IN)
    n.box((0, .6, -.2), (27.2, 13.4, .2), "Earth", 0, 0, (.5, 0, 0, 1))
    kit.storey_floor(n, -13.7, -6, -7.2, 7.2, Z2, [STAIR, STAIR_LOW], "y", color=IN)
    n.beam((-13.7, FOOT_Y + .8, Z2 - .145), (-10, FOOT_Y + .8, Z2 - .145), .1, .19, "Timber_Dark", .008, DRY), n.beam((TURN + .15, FOOT_Y + .8, Z2 - .145), (TURN + .15, EDGE - .2, Z2 - .145), .1, .19, "Timber_Dark", .008, DRY), kit.storey_floor(n, 6, 13.7, -7.2, 7.2, Z2, [], "y", color=IN)
    kit.storey_floor(n, -6, 6, 4.9, 7.2, Z2, [], "x", color=IN)


def _outer_columns(m, zs, zn, ze):
    """Tall lacquered shafts in front of the weighing hall, squared posts along the returns."""
    for x in BX:
        tall = abs(x) <= 6
        for y, zt, yaw in ((-7.2, zs, 0), (7.2, zn, 180)):
            zt = min(zt, ze) if abs(x) > 13 else zt
            if tall and y < 0:
                jn.column(m, x, y, 0, zt, r=.27, shoe="drum")
            else:
                kit.square_post(m, x, y, 0, zt, .34, shoe=.26, color=(.12, .08, 0, .5))
            jn.bracket(m, x, y, zt, yaw, level=2)
            if x < 13:
                xm = x + 1.9 if abs(x) > 13 else x + 2
                if x == -10 and y > 0:
                    xm -= .35       # its arm would hang 3.19 m over a tread near the head of the stair
                jn.bracket(m, xm, y, zs if y < 0 else zn, yaw, level=2)


def _side_frames(m, n, roof, ze):
    """Posts and girders between the hall and its two returns."""
    U = lambda x, y: float(roof.under(x, y))
    for sx in (-1, 1):
        for y in (-3.6, 0, 3.6):
            kit.square_post(m, sx * 13.82, y, 0, ze, .32, shoe=.26, color=(.12, .08, 0, .4))
            jn.bracket(m, sx * 13.82, y, ze, 90 * sx, level=2)
        for y in (-4.9, 4.9):
            jn.column(n, sx * 6, y, 0, U(6, y) - .1, r=.25, shoe="drum")
        kit.moonbeam(n, (sx * 6, -4.9, Z2 - .3), (sx * 6, 4.9, Z2 - .3), .3, .5, .03, color=DRY)
        for y in (-4.65, 4.65):
            jn.corbel(n, sx * 6, y, Z2 - .55, 180 if y < 0 else 0, reach=.8, drop=.6)
        kit.square_post(n, sx * 10, 0, 0, Z2 - .3, .28, shoe=.22, color=IN), kit.square_post(n, sx * 10, 0, Z2, U(10, 0) - .1, .24, shoe=0, color=IN)
        n.beam((sx * 6, 0, Z2 - .42), (sx * 13.7, 0, Z2 - .42), .26, .34, "Timber_Dark", .02, DRY)
        # The west girder stops at the stair opening. Its trimmer runs from the wall plate to the hall girder, further south, over
        # the first tread, so that 3.2 m stay clear above every step.
        end_y, trim_y = STAIR[2] - .15 if sx < 0 else 7.2, 3.6
        n.beam((sx * 10, -7.2, Z2 - .4), (sx * 10, end_y, Z2 - .4), .24, .32, "Timber_Dark", .02, DRY)
        if sx < 0:
            n.beam((-13.82, 3.6, Z2 - .43), (-13.82, 7.2, Z2 - .43), .28, .4, "Timber_Dark", .02, DRY)
            n.beam((-13.82, trim_y, Z2 - .43), (-6, trim_y, Z2 - .43), .3, .44, "Timber_Dark", .02, DRY)


def _wall_plates(m, roof, zs, zn, ze):
    """Plates and friezes on all four sides, with the long camber beam over the open bays."""
    for a, b, z in (((-14, -7.22), (14, -7.22), zs), ((14, -7.5), (14, 7.5), ze), ((14, 7.22), (-14, 7.22), zn), ((-14, 7.5), (-14, -7.5), ze)):
        aa, bb = [((13.84 if v[0] > 0 else -13.84) if abs(a[0] - b[0]) < 1 else v[0] * .99, v[1]) for v in (a, b)]
        kit.rail_line(m, aa, bb, z - .18, .24, .34, color=(.12, .03, 0, .8))
        kit.frieze(m, roof, aa, bb, z)
    kit.moonbeam(m, (-6, -7.2, zs - .75), (6, -7.2, zs - .75), .26, .42, .0, color=(.12, .02, 0, .7), n=12)
    for x in (-6, -2, 2, 6):
        for sg in (-1, 1):
            if abs(x + sg) < 6.5:
                jn.corbel(m, x + sg * .24, -7.2, zs - .96, 90 * sg, reach=.85, drop=.7)


def _hall_front(m, n, roof, zs):
    """Front of the weighing hall, set 2.6 m back under the high eave."""
    U = lambda x, y: float(roof.under(x, y))
    y = -4.9
    kit.rail_line(n, (-6, y), (6, y), Z2 - .1, .26, .4, color=(.1, .05, 0, .9))
    for a, b in ((-5.75, -2.14), (2.14, 5.75)):
        kit.screen_bay(n, (a, y), (b, y), 0, Z2 - .3, 4, .85, 2.75, "lantern", transom=.55, upper="Timber_Dark", shelter=.95)
    for x in (-2, 2):
        jn.column(n, x, y, 0, U(x, y) - .1, r=.22, shoe="drum")
    for sx in (-1, 1):
        n.box((sx * 1.385, y, 1.42), (.27, .2, 2.84), "Timber_Dark", 0, .014, (.12, .35, 0, .95)), n.hull_box((sx * 1.56, y, 1.42), (.64, .16, 2.84))
        n.box((sx * 1.7, y, 1.42), (.36, .1, 2.84), "Timber_Dark", 0, .01, (.12, .2, 0, .95))
    n.box((0, y, 2.66), (3.8, .24, .24), "Timber_Dark", 0, .016, (.1, .1, 0, .95)), n.box((0, y, -.027), (2.5, .32, .07), "Timber_Dark", 0, .014, (.1, .9, 0, .95))
    kit.stops(n, lambda u, z, q: (u, y - q, z), 2.4, .2, 0, 2.54, color=(.12, .35, 0, .95))
    n.hull_box((0, y, Z2 + 1.0), (11.6, .16, 1.9))
    for i in range(4):
        jn.lattice(n, -1.35 + i * .9, y, 2.8, .895, .82, 0, "lantern", True, sheet_tone=(.4, 0.0))
    for i in range(12):   # high light over the lintel, sky straight on to the scale beam
        x = -5.5 + i * 1.0
        jn.lattice(n, x, y, Z2 + .12, .995, 1.5, 0, "bars", False)
    n.beam((-6, y, Z2 + 1.72), (6, y, Z2 + 1.72), .22, .2, "Timber_Dark", .014, DRY)
    kit.wall(n, (-5.9, y), (5.9, y), Z2 + 1.8, 12, .1, "Timber_Dark", "Timber_Dark", top=lambda u: U(-5.9 + u, y) - .03, color=DRY, in_color=DRY, hull=False)
    for sx in (-1, 1):   # inner cheeks of the porch
        a, b = ((-6.0, -7.0), (-6.0, -5.1)) if sx < 0 else ((6.0, -5.1), (6.0, -7.0))
        kit.solid_bay(m, a, b, 0, zs - .4, [], t=.2, color=(.08, .05, 0, .85), dado=.9)
        jn.balustrade(m, (sx * 2.25, -7.2, 0), (sx * 5.72, -7.2, 0), h=.9, pattern="bars")


def _street_bays(m):
    """Ground storey of the two returns towards the street."""
    kit.screen_bay(m, (-13.72, -7.22), (-10.12, -7.22), 0, Z2 - .3, 4, .9, 2.7, "steps", opened=(2,), transom=.4, shelter=.6, upper="Timber_Dark")
    kit.solid_bay(m, (-9.88, -7.22), (-6.2, -7.22), 0, Z2 - .3, [(.9, 2.8, 1.0, 2.5, "bars")], t=.22, color=(.08, .08, .03, .4), dado=.85)
    kit.solid_bay(m, (6.2, -7.22), (9.88, -7.22), 0, Z2 - .3, [(1.0, 2.7, 0, 2.52, "leaf")], t=.22, color=(.08, .08, .03, .4), dado=.85)
    kit.screen_bay(m, (10.12, -7.22), (13.72, -7.22), 0, Z2 - .3, 4, .9, 2.7, "steps", opened=(-2, 0), transom=.4, shelter=.6, upper="Timber_Dark")


def _outer_walls(m, zs, zn, ze):
    """Pale end walls and the north and south bays on both storeys."""
    W, E = -13.84, 13.84
    ys = (-7.2, -3.6, 0, 3.6, 7.2)
    for i, (a, b) in enumerate(zip(ys, ys[1:])):   # pale end walls
        ops = [[], [(1.0, 2.3, 1.5, 2.6, "bars")], [], [(1.0, 2.3, 1.5, 2.6, "bars")]][i]
        kit.solid_bay(m, (E, a + .08), (E, b - .08), 0, Z2 + .1, ops, t=.24, color=(.04, .06, .03, .1))
        kit.solid_bay(m, (W, b - .08), (W, a + .08), 0, Z2 + .1, ops, t=.24, color=(.04, .06, .03, .1))
        ops = [(1.0, 2.3, Z2 + 1.0, Z2 + 2.2, ("bars", "shutter", "bars", "bars")[i])] if i != 3 else []
        kit.solid_bay(m, (E, a + .08), (E, b - .08), Z2 + .1, ze - .3, ops, t=.2, color=(.04, .06, 0, .3))
        kit.solid_bay(m, (W, b - .08), (W, a + .08), Z2 + .1, ze - .3, ops if i != 1 else [], t=.2, color=(.04, .06, 0, .3))
    for i, (a, b) in enumerate(zip(BX, BX[1:])):
        w = b - a - .2
        ops = [(w / 2 - .7, w / 2 + .7, 1.7, 2.7, "bars")] if i in (2, 4, 5) else [(w / 2 - .8, w / 2 + .8, 0, 2.52, "leaf")] if i == 6 else []
        kit.solid_bay(m, (b - .1, 7.24), (a + .1, 7.24), 0, Z2 + .1, ops, t=.24, color=(.06, .06, .05, .2))
        ops = [(w / 2 - .7, w / 2 + .7, Z2 + 1.0, Z2 + 2.1, "bars")] if i in (1, 3, 5) else []
        kit.solid_bay(m, (b - .1, 7.24), (a + .1, 7.24), Z2 + .1, zn - .3, ops, t=.2, color=(.05, .06, 0, .4))
        if i in (0, 1, 5, 6):
            kit.screen_bay(m, (a + .1, -7.24), (b - .1, -7.24), Z2 + .1, zs - .3, 4, .85, 2.35, "grid" if i % 2 else "steps", opened=((1,), (), (-3,), (0,))[(0, 1, 5, 6).index(i)], transom=0, upper="Timber_Dark", shelter=.75)


def _hall_sides(m, n):
    """Counters and grilles below, galleries looking in above."""
    kit.rail_line(m, (13.9, 7.3), (-13.9, 7.3), Z2 + .08, .22, .28, color=(.12, .04, 0, .3))
    # -- hall side walls: counters and grilles below, galleries looking in above
    kit.solid_bay(n, (-6, 4.7), (-6, -4.7), 0, Z2 - .55, [(.7, 2.4, 0, 2.52, "leafback"), (3.4, 5.6, 1.05, 2.4, "open"), (6.4, 8.6, 1.05, 2.4, "open")], t=.18, color=IN, dado=.9)
    n.box((-5.92, .2, 1.05), (.62, 2.5, .07), "Timber_Worn", 0, .014, (.08, .8, 0, 1)), n.box((-5.92, -2.8, 1.05), (.62, 2.5, .07), "Timber_Worn", 0, .014, (.08, .8, 0, 1))
    for y in (.2, -2.8):
        n.hull_box((-5.92, y, 1.05), (.62, 2.5, .08))
    kit.solid_bay(n, (6, -4.7), (6, 4.7), 0, Z2 - .55, [(1.0, 3.0, 0, 2.52, "open"), (5.8, 8.2, .95, 2.4, "bars")], t=.18, color=IN, dado=.9)
    for sx in (-1, 1):
        jn.balustrade(n, (sx * 6, -4.6, Z2), (sx * 6, -.1, Z2), h=1.0), jn.balustrade(n, (sx * 6, .1, Z2), (sx * 6, 4.6, Z2), h=1.0)
    jn.balustrade(n, (-5.7, 4.95, Z2), (0, 4.95, Z2), h=1.0), jn.balustrade(n, (0, 4.95, Z2), (5.7, 4.95, Z2), h=1.0)
    n.beam((-6, 4.9, Z2 - .35), (6, 4.9, Z2 - .35), .28, .5, "Timber_Dark", .02, DRY)
    for x in (-2, 2):
        kit.square_post(n, x, 4.9, 0, Z2 - .58, .26, shoe=.2, color=IN)


def _stair(n):
    """Stair in the ledger return, along the north wall. Returns its joints."""
    stair_joints = []
    jn.stair(n, (TURN - 13.64) / 2, FOOT_Y, 0, LANDING_Z, 0, w=TURN + 13.64, going=GOING, rise=RISE, joints=stair_joints)
    kit.planks(n, -13.7, TURN, EDGE - .02, 7.12, LANDING_Z, "x", "Timber_Worn", .24, color=(.06, .4, 0, 1))
    jn.stair(n, TURN, (EDGE + 7.12) / 2, LANDING_Z, Z2, -90, w=7.12 - EDGE, going=GOING, rise=RISE, joints=stair_joints)
    n.box(((TURN + HEAD) / 2, EDGE + .05, LANDING_Z / 2), (HEAD - TURN - .1, .04, LANDING_Z), "Timber_Dark", 0, 0, (.25, .1, 0, 1))      # boarded in below the string
    n.box((TURN + .02, (EDGE + 7.12) / 2, LANDING_Z / 2 - .03), (.04, 7.08 - EDGE, LANDING_Z - .06), "Timber_Dark", 0, 0, (.35, .1, 0, 1))
    n.hull_box(((TURN + HEAD) / 2, EDGE + .05, LANDING_Z / 2), (HEAD - TURN, .06, LANDING_Z))
    # newel and rails stand outside the 2 m between the walls and the strings
    n.box((TURN + .07, EDGE - .07, (LANDING_Z + 1.05) / 2), (.13, .13, LANDING_Z + 1.05), "Timber_Dark", 0, .014, (.08, .45, 0, 1))
    slope_rail(n, (TURN + .046, FOOT_Y, 0), (TURN + .046, EDGE - .07, LANDING_Z - RISE))
    slope_rail(n, (TURN + .07, EDGE - .046, LANDING_Z), (HEAD, EDGE - .046, Z2 - RISE))
    jn.balustrade(n, (HEAD, EDGE - .19, Z2), (TURN + .15, EDGE - .19, Z2), h=1.0)
    jn.balustrade(n, (TURN + .15, EDGE - .19, Z2), (TURN + .15, FOOT_Y + .8, Z2), h=1.0), jn.balustrade(n, (TURN + .15, FOOT_Y + .8, Z2), (-13.6, FOOT_Y + .8, Z2), h=1.0)
    return stair_joints


def _partitions(n):
    """Ledger and strong rooms, waiting room with its fixed bench, archive and assessor's room."""
    # ledger room split: public desk side, strong room, and the way from the weighing hall to the stair behind it
    kit.solid_bay(n, (-13.6, -.45), (-10.2, -.45), 0, Z2 - .6, [(1.4, 3.1, 0, 2.52, "leaf")], t=.14, color=IN)
    kit.solid_bay(n, (-10.0, -.45), (-10.0, 4.8), 0, Z2 - .56, [(2.0, 4.9, 0, 2.9, "open")], t=.14, color=IN)
    kit.solid_bay(n, (-13.6, 1.45), (-10.07, 1.45), 0, Z2 - .3, [], t=.14, color=IN)
    # waiting room: long benches along the wall are fixed
    for y0, y1 in ((-2.8, 2.6),):
        n.box((13.4, (y0 + y1) / 2, .45), (.46, y1 - y0, .07), "Timber_Worn", 0, .015, (.06, .75, 0, 1)), n.hull_box((13.4, (y0 + y1) / 2, .24), (.46, y1 - y0, .48))
        for yy in np.linspace(y0 + .2, y1 - .2, 4):
            n.box((13.42, yy, .21), (.38, .09, .42), "Timber_Dark", 0, .012, IN)
    kit.solid_bay(n, (6.2, 3.4), (13.6, 3.4), 0, Z2 - .56, [(4.9, 6.6, 0, 2.52, "leaf")], t=.14, color=IN)
    # upstairs: archive closed with grilles, assessor's room east
    kit.solid_bay(n, (6.1, .0 + 1.2), (13.6, 1.2), Z2, PLATE - .1, [(1.2, 2.9, Z2, Z2 + 2.52, "leafback")], t=.12, color=IN)


def _roof_frame(n, roof, zs, zn, tie):
    """Extended bearing blocks take the ties above the bridge and the upper offices without lifting the eaves or the ridge."""
    U = lambda x, y: float(roof.under(x, y))
    for x in (-10, -6, -2, 2, 6, 10):
        for y, seat in ((-7.2, zs), (7.2, zn)):
            n.beam((x, y, seat - .03), (x, y, tie - .15), .23, .26, "Timber_Dark", .014, DRY, up=(0, 1, 0))
        kit.truss(n, roof, x, -7.2, 7.2, tie, "x", .3, .44, .07, levels=(.64, .32), half=7.3)
    for y in (-4.6, -2.3, 0, 2.3, 4.6):
        z = U(0, y)
        n.beam((-9.9, y, z - .45), (9.9, y, z - .45), .12, .2, "Timber_Dark", .01, DRY)


def _lamps(L, m, n, f, tie):
    """Lanterns with the pegs and crossbar they hang from."""
    p = kit.lantern(m, (-2.0, -5.35, 3.6), .22, .46, "Paper_Lantern", 12, .35)
    L.light("Threshold", *p, 900, 800, 2350, True, 14)
    p = kit.lantern(m, (2.0, -5.35, 3.6), .22, .46, "Paper_Lantern", 12, .35)
    L.light("Threshold", *p, 600, 700, 2350, False, 14)
    # Lamp pegs land in the office floor above and the crossbar between
    # the two middle weighing-hall ties. Retain the original light positions.
    n.beam((-8, -1.4, 3.5), (-8, -1.4, Z2 - .04), .06, .06, "Timber_Dark", .006, DRY, up=(0, 1, 0))
    n.beam((-2, -2.6, tie - .06), (2, -2.6, tie - .06), .12, .15, "Timber_Dark", .01, DRY)
    n.beam((0, -2.6, 6.2), (0, -2.6, tie - .1), .065, .065, "Timber_Dark", .006, DRY, up=(0, 1, 0))
    p = kit.lantern(f, (-8.0, -1.4, 3.5), .19, .4, "Paper_Lantern", 12, .43)       # the tassel clears a 2.4 m load
    L.light("Room", *p[:2], p[2] - .07, 650, 700, 2400, False, 12)
    p = kit.lantern(f, (0, -2.6, 6.2), .27, .52, "Paper_Lantern", 14, 1.7)
    L.light("Room", *p, 1100, 950, 2400, False, 18)
    L.effect("Dust", 0, 0, 4.5, [350, 300, 300])


def _finish(L, m, n, f, t, roof, wl, er, g, stair_joints):
    """Weathering, with wear along the ways people take."""
    dry = [(-15.3, 15.3, -8.75, 8.4, roof.eave_z), (-15.1, -6.2, -8.6, 7.5, wl.eave_z), (6.2, 15.1, -8.6, 7.5, er.eave_z)]
    ways = [([(0, -7.5, 0), (0, -2.6, 0), (3.6, -2.6, 0), (9, -2.6, 0)], 2.4), ([(0, -3, 0), (-4.6, -1, 0), (-4.8, 3.2, 0), (-8, 3.0, 0), (-12.2, 2.7, 0), (-12.65, 3.7, 0)], 1.6), ([(-12.65, 5.2, LANDING_Z), (-12.6, 6.1, LANDING_Z), (-11.6, 6.1, LANDING_Z)], 1.6), ([(-7, 6.1, Z2), (6, 6.1, Z2), (8, 3, Z2)], 1.6)]
    kit.finish(m, dry, base=g, seed=31, damp=.4, moss=.45, age=1.1, loss=.7, traffic=ways[:1])
    kit.finish(t, dry, base=-9, seed=32)
    kit.finish(n, [(-30, 30, -30, 30, 30)], base=-6, seed=33, traffic=ways, age=.8)
    freight.finish(n, stair_joints)
    kit.finish(f, [(-30, 30, -30, 30, 30)], base=-6, seed=34)


def _rooms(L):
    """Rooms, their openings and what must stay clear."""
    WD = "window"
    L.room("Porch", 0, 0, 5.4, (-5.8, 5.8, -7.0, -5.1), "porch", [{"kind": "open", "side": "S", "x": 0, "y": -7.0, "width": 11.4, "head": 5}, {"kind": "door", "side": "N", "x": 0, "y": -5.1, "width": 2.4}], True, keep=[(-2.2, 2.2, -7.5, -5)])
    L.room("Weighing", 0, 0, 6.9, (-5.7, 5.7, -4.7, 7.1), "hall", [{"kind": "door", "side": "S", "x": 0, "y": -4.7, "width": 2.4}, {"kind": "door", "side": "W", "x": -5.7, "y": 3.15, "width": 1.7}, {"kind": "counter", "side": "W", "x": -5.7, "y": .2, "width": 2.2, "sill": 1.05}, {"kind": "counter", "side": "W", "x": -5.7, "y": -2.8, "width": 2.2, "sill": 1.05},
           {"kind": "open", "side": "E", "x": 5.7, "y": -2.7, "width": 2.0}, {"kind": WD, "side": "N", "x": 0, "y": 7.1, "width": 1.4, "sill": 1.7}], True, keep=[(-3.6, 3.6, -4.7, 3.4)], scale=[0, -.9])
    L.room("Ledgers", 0, 0, 3.5, (-13.6, -6.2, -7.0, -.55), "office", [{"kind": "counter", "side": "E", "x": -6.2, "y": -2.8, "width": 2.2, "sill": 1.05}, {"kind": WD, "side": "S", "x": -11.9, "y": -7.0, "width": 3.3, "sill": .9, "paper": True}, {"kind": WD, "side": "S", "x": -8.05, "y": -7.0, "width": 1.9, "sill": 1.0}, {"kind": WD, "side": "W", "x": -13.6, "y": -1.8, "width": 1.3, "sill": 1.5}, {"kind": "open", "side": "N", "x": -8.1, "y": -.55, "width": 3.6}], True)
    L.room("Strong", 0, 0, 3.4, (-13.6, -10.1, -.35, 1.35), "store", [{"kind": "door", "side": "S", "x": -11.35, "y": -.35, "width": 1.7, "depth": .85}])
    L.room("Passage", 0, 0, 3.4, (-13.6, -10.1, 1.55, 5.0), "stair", [{"kind": "open", "side": "E", "x": -10.1, "y": 3.0, "width": 2.8, "head": 2.9}, {"kind": "stair", "side": "N", "x": -12.64, "y": 3.53, "width": 2.0}],
           keep=[(-13.6, -10.1, 1.55, 5.0)], note="Way to the archive stair. Leave clear: nothing on the floor")
    L.room("Waiting", 0, 0, 3.5, (6.2, 13.1, -7.0, 3.3), "living", [{"kind": "open", "side": "W", "x": 6.2, "y": -2.7, "width": 2.0}, {"kind": "door", "side": "S", "x": 8.05, "y": -7.0, "width": 1.7}, {"kind": WD, "side": "S", "x": 11.9, "y": -7.0, "width": 3.3, "sill": .9, "paper": True}, {"kind": WD, "side": "W", "x": 6.2, "y": 2.3, "width": 2.4, "sill": .95}, {"kind": "door", "side": "N", "x": 11.95, "y": 3.3, "width": 1.7}, {"kind": WD, "side": "E", "x": 13.6, "y": -1.8, "width": 1.3, "sill": 1.5}], True, note="Wall bench on the east side is fixed")
    L.room("Porters", 0, 0, 3.5, (6.2, 13.6, 3.5, 7.1), "store", [{"kind": "door", "side": "S", "x": 11.95, "y": 3.5, "width": 1.7}, {"kind": "door", "side": "N", "x": 11.9, "y": 7.1, "width": 1.6}, {"kind": WD, "side": "N", "x": 8, "y": 7.1, "width": 1.4, "sill": 1.7}])
    L.room("Archive", 1, Z2, 3.2, (-13.6, -6.2, -7.0, 4.25), "office", [{"kind": WD, "side": "S", "x": -10, "y": -7.0, "width": 7, "sill": .9, "paper": True}, {"kind": WD, "side": "W", "x": -13.6, "y": 1.8, "width": 1.3, "sill": 1.0}, {"kind": "stair", "side": "N", "x": -10, "y": 4.25, "width": 6.6}, {"kind": "open", "side": "E", "x": -6.2, "y": 0, "width": 9, "sill": 1.0}], True)
    L.room("Bridge", 1, Z2, 3.2, (-5.7, 5.7, 5.05, 7.1), "gallery", [{"kind": "open", "side": "W", "x": -5.7, "y": 6, "width": 2}, {"kind": "open", "side": "E", "x": 5.7, "y": 6, "width": 2}, {"kind": WD, "side": "N", "x": 0, "y": 7.1, "width": 1.4, "sill": 1.0}], True, keep=[(-5.7, 5.7, 5.05, 7.1)])
    L.room("Assessor", 1, Z2, 3.2, (6.2, 13.6, -7.0, 1.1), "office", [{"kind": "door", "side": "N", "x": 8.15, "y": 1.1, "width": 1.7}, {"kind": WD, "side": "S", "x": 10, "y": -7.0, "width": 7, "sill": .9, "paper": True}, {"kind": WD, "side": "E", "x": 13.6, "y": -1.8, "width": 1.3, "sill": 1.0}, {"kind": "open", "side": "W", "x": 6.2, "y": -2.4, "width": 4.4, "sill": 1.0}], True)
    L.room("Tide", 1, Z2, 3.2, (6.2, 13.6, 1.3, 7.1), "office", [{"kind": "door", "side": "S", "x": 8.15, "y": 1.3, "width": 1.7}, {"kind": "open", "side": "W", "x": 6.2, "y": 6, "width": 2}, {"kind": WD, "side": "N", "x": 8, "y": 7.1, "width": 1.4, "sill": 1.0}], True)


def _doors_and_views(L, g):
    """Door leaves, the sign hook and the review cameras."""
    L.door("Door", "SM_Door_Lattice_120", 0, -4.9, 0, "S", 240, "DoubleHinged", wall=.13)
    L.door("Door", "SM_Door_Lattice_80", 8.05, -7.22, 0, "S", 160, "DoubleHinged", wall=.22)
    L.door("BackDoor", "SM_Door_Plank_80", 11.9, 7.24, 0, "N", 160, "DoubleHinged", wall=.24)
    L.door("InteriorDoor", "SM_Door_Plank_80", -6, 3.15, 0, "E", 160, "DoubleHinged", wall=.18)
    L.door("InteriorDoor", "SM_Door_Plank_80", -11.35, -.45, 0, "S", 160, "DoubleHinged", wall=.14)
    L.door("InteriorDoor", "SM_Door_Plank_80", 11.95, 3.4, 0, "S", 160, "DoubleHinged", wall=.14)
    L.door("UpperDoor", "SM_Door_Lattice_80", 8.15, 1.2, Z2, "N", 160, "DoubleHinged", wall=.12)
    L.hook("sign", 0, -5.1, 3.95, "S")
    L.view("approach", (-10, -22, g + 1.6), (.5, -4, 4.6), 68)
    L.view("threshold", (-1.0, -9.4, g + 1.65), (.5, 0, 2.7), 78)
    L.view("scale", (-4.6, -3.9, 1.6), (1.2, 2.2, 2.7), 84)
    L.view("gallery", (5.0, 6.0, Z2 + 1.6), (-2.5, -2.5, Z2 - .2), 82)
    L.view("attic", (-8.0, 1.0, Z2 + 1.6), (-14, 0, Z2 + 5.4), 84)
    L.view("ledgers", (-6.9, .4, 1.6), (-12.5, -5.8, 1.5), 78)
    L.view("waiting", (6.9, 2.6, 1.6), (12.5, -5.5, 1.4), 78)
    L.view("oblique", (-27, -24, 15), (0, 0, 3.4), 52)
    L.view("back", (24, 22, 12), (0, 0, 3.4), 52)


def build() -> Landmark:
    L = Landmark("D3-01", "CustomsHouse")
    L.trade = "Customs weighing hall"
    m, n, f, t = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures"), L.mesh("Roof")
    g = L.grade["S"]
    roof = roofs.Roof(-14, 14, -7.5, 7.5, PLATE, form="halfhip", axis="x", over={"S": 1.35, "N": 1.0, "E": 1.4, "W": 1.4}, pitch=32, curve=.36, lift=.34, sag=.05, tiers=2, ridge_kind="owl",
                      ridge_h=.5, exposed=True, age=.35, moss=.4, seed="D3-01")
    roof.build(t)
    kit.close_gables(t, roof, "plaster", "planks", -.1)
    wl = roofs.Skirt(-14, -6.25, -7.5, 7.5, Z2 + .12, sides="SW", depth=1.2, pitch=24, lift=.2, row=.32, course=.4, tiers=1, age=.4, moss=.45, seed="D3-01w")
    er = roofs.Skirt(6.25, 14, -7.5, 7.5, Z2 + .12, sides="SE", depth=1.2, pitch=24, lift=.2, row=.32, course=.4, tiers=1, age=.5, moss=.45, seed="D3-01e")
    wl.build(m), er.build(m)
    L.roofs += [(roof, -15.2, 15.2, -8.7, 8.3), (wl, -15, -14.05, -7.4, 7.4), (er, 14.05, 15, -7.4, 7.4), (wl, -14, -6.4, -8.5, -7.6), (er, 6.4, 14, -8.5, -7.6)]

    _plinth(L, m, g)
    _floors(n)
    zs, zn = kit.seat(roof, 0, -7.2, "S"), kit.seat(roof, 0, 7.2, "N")
    ze = kit.seat(roof, 13.8, 0, "E")
    _outer_columns(m, zs, zn, ze)
    _side_frames(m, n, roof, ze)
    _wall_plates(m, roof, zs, zn, ze)
    _hall_front(m, n, roof, zs)
    _street_bays(m)
    _outer_walls(m, zs, zn, ze)
    _hall_sides(m, n)
    stair_joints = _stair(n)
    _partitions(n)
    tie = Z2 + 3.48
    _roof_frame(n, roof, zs, zn, tie)
    scale(L, f)
    _lamps(L, m, n, f, tie)

    # The waiting room opens above the projecting cap of the plinth.
    kit.stone_steps(m, (8.05, -7.59 - 3 * .34, g), (0, 1), 2.2, 4, -g / 4, .34, base=-.4, cheeks=0)
    # Behind the hall, RW-200 leaves just 1.2 m. Climb along the wall
    # from either end of the alley and turn on the 1.9 m landing.
    north = L.grade["N"]
    for side in (-1, 1):
        foot = (11.9 + side * (.95 + 3 * .32), 8.09, north)
        kit.stone_steps(m, foot, (-side, 0), 1.10, 4, -north / 4, .32, base=-.4, cheeks=0, landing=.96)
    _finish(L, m, n, f, t, roof, wl, er, g, stair_joints)
    _rooms(L)
    _doors_and_views(L, g)
    return L


def scale(L, f):
    """Monumental balance: stone base, twin posts, 5.6 m bronze-shod beam, iron tongue, chain-hung timber pans that carry a crate."""
    x0, y0 = 0.0, .9
    f.box((x0, y0, .13), (3.0, 1.7, .26), "Stone_Pale", 0, .03, (.1, .35, 0, 1)), f.box((x0, y0, .36), (2.3, 1.15, .22), "Stone_Ashlar", 0, .03, (.1, .3, 0, 1))
    f.hull_box((x0, y0, .13), (3.0, 1.7, .26)), f.hull_box((x0, y0, .24), (2.3, 1.15, .48))
    top = 5.05
    for sx in (-1, 1):
        f.beam((x0 + sx * .5, y0, .45), (x0 + sx * .3, y0, top), .3, .3, "Timber_Lacquer", .03, (.08, .2, 0, 1), up=(0, 1, 0))
        f.beam((x0 + sx * 1.35, y0, .3), (x0 + sx * .42, y0, 2.35), .16, .2, "Timber_Lacquer", .02, (.08, .2, 0, 1), up=(0, 1, 0))
        f.hull_points([(x0 + sx * a, y0 + b, z) for a, z in ((1.45, .3), (1.25, .3), (.5, 2.35), (.34, 2.35)) for b in (-.1, .1)])
        for z in (.62, 2.5, 4.55):
            f.box((x0 + sx * (.5 - .2 * (z - .45) / 4.6), y0, z), (.35, .35, .09), "Bronze", 0, .012, (.25, .35, 0, 1))
    f.hull_points([(x0 + sx * .7, y0 + sy * .2, .4) for sx in (-1, 1) for sy in (-1, 1)] + [(x0 + sx * .5, y0 + sy * .2, top) for sx in (-1, 1) for sy in (-1, 1)])
    f.box((x0, y0, top + .1), (1.5, .4, .24), "Timber_Lacquer", 0, .03, (.08, .1, 0, 1))
    for sx in (-1, 1):   # cloud-cut ends on the cap
        f.lathe([(0, 0), (.1, .02), (.16, .1), (.13, .2), (.05, .3), (0, .34)], (x0 + sx * .62, y0, top + .22), "Bronze", 12, (.2, .3, 0, 1))
    zb = 4.35
    tilt = .035
    R = np.array([[math.cos(tilt), 0, math.sin(tilt)], [0, 1, 0], [-math.sin(tilt), 0, math.cos(tilt)]])
    half = 2.85
    prof = [(-.09, -.12), (.09, -.12), (.11, 0), (.09, .13), (-.09, .13), (-.11, 0)]
    path = [np.array([x0, y0 - .0, zb]) + R @ np.array([u, 0, .1 * (1 - (u / half) ** 2)]) for u in np.linspace(-half, half, 13)]
    f.sweep(prof, path, "Timber_Dark", color=(.08, .15, 0, 1), scale=lambda q: .72 + .55 * (1 - abs(2 * q - 1)))
    f.cylinder((x0, y0 - .34, zb + .1), (x0, y0 + .34, zb + .1), .06, None, 12, "Bronze", True, (.15, .6, 0, 1))
    f.beam((x0, y0 - .22, zb + .1), (x0 + .02, y0 - .22, zb + .62), .035, .03, "Iron", .006, (.2, .4, 0, 1), up=(0, 1, 0))
    f.box((x0, y0 - .2, zb + .62), (.5, .03, .06), "Bronze", 0, .006, (.15, .4, 0, 1))
    for k in range(9):
        f.box((x0 - .2 + k * .05, y0 - .222, zb + .62), (.007, .015, .045 if k != 4 else .09), "Ink_Black", 0, 0, DRY)
    for sx in (-1, 1):
        e = np.array([x0, y0, zb]) + R @ np.array([sx * (half - .08), 0, 0])
        f.box(e, (.16, .24, .3), "Bronze", 0, .015, (.2, .4, 0, 1))
        ring = [e + np.array([.1 * math.sin(q), 0, -.24 + .1 * math.cos(q)]) for q in np.linspace(0, 2 * math.pi, 13)]
        kit.rope(f, ring, .018, "Iron", 6)
        pz = .62 + (.1 if sx < 0 else -.1)
        hub = e + np.array([0, 0, -.42])
        f.lathe([(0, -.08), (.07, -.05), (.09, 0), (.05, .07), (0, .09)], hub, "Bronze", 12, (.2, .4, 0, 1))
        r_ = .82
        for q in range(4):
            a = q * math.pi / 2 + math.pi / 4
            foot = np.array([hub[0] + r_ * math.cos(a), hub[1] + r_ * math.sin(a), pz + .06])
            chain(f, hub, foot)
        kit.planks(f, hub[0] - .72, hub[0] + .72, hub[1] - .72, hub[1] + .72, pz, "x", "Timber_Worn", .24, .06, color=(.12, .6, 0, 1), hull=False, segs=1)
        for d in (-.55, .55):
            f.box((hub[0] + d, hub[1], pz - .1), (.1, 1.5, .1), "Timber_Dark", 0, .012, (.12, .3, 0, 1))
        for a, b in (((-.75, -.75), (.75, -.75)), ((.75, -.75), (.75, .75)), ((.75, .75), (-.75, .75)), ((-.75, .75), (-.75, -.75))):
            f.beam((hub[0] + a[0], hub[1] + a[1], pz + .01), (hub[0] + b[0], hub[1] + b[1], pz + .01), .07, .12, "Bronze", .01, (.2, .5, 0, 1))
        f.hull_box((hub[0], hub[1], pz - .05), (1.5, 1.5, .16))
        if sx > 0:   # standard weights, stacked on the lighter pan
            for i, (dx, dy, rr, hh) in enumerate(((-.3, -.2, .17, .2), (.1, -.25, .15, .17), (.38, .1, .13, .15), (-.15, .22, .16, .19), (-.3, -.2, .13, .14))):
                zz = pz + (.2 if i == 4 else 0)
                f.lathe([(rr * .92, zz), (rr, zz + .02), (rr, zz + hh * .8), (rr * .8, zz + hh), (rr * .3, zz + hh), (rr * .22, zz + hh * 1.25), (0, zz + hh * 1.3)], (hub[0] + dx, hub[1] + dy, 0), "Bronze", 16, (.2, .45, 0, 1))
        else:
            bx = (hub[0], hub[1], pz + .33)
            f.box(bx, (.92, .72, .64), "Timber_Pale", 6, .02, (.15, .3, 0, 1))
            for d in (-.33, .33):
                f.box((bx[0] + d * math.cos(.1), bx[1] + d * math.sin(.1), bx[2]), (.07, .745, .665), "Timber_Worn", 6, .01, (.15, .3, 0, 1))
            for d in (-.18, .2):
                kit.rope(f, [(bx[0] + d - .04, bx[1] - .39, pz + .02), (bx[0] + d - .04, bx[1] - .39, pz + .67), (bx[0] + d + .04, bx[1] + .39, pz + .67), (bx[0] + d + .04, bx[1] + .39, pz + .02)], .013)
    for i, (x, y, s) in enumerate(((2.9, 3.4, .5), (3.6, 3.5, .42), (2.9, 4.0, .36))):   # weights kept by the wall
        f.lathe([(s * .42, 0), (s * .46, .04), (s * .46, s * .7), (s * .34, s * .82), (s * .12, s * .84), (s * .1, s * 1.0), (0, s * 1.02)], (x, y, 0), "Bronze", 18, (.2, .4, 0, 1))
        f.hull_box((x, y, s / 2), (s * .85, s * .85, s))


def chain(m, a, b, link=.11):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    k = int(np.linalg.norm(d) / link)
    e = kit.unit(d)
    s = kit.unit(np.cross(e, (0, 0, 1)) if abs(e[2]) < .99 else np.array([1.0, 0, 0]))
    w = np.cross(e, s)
    for i in range(k):
        c = a + d * (i + .5) / k
        q = s if i % 2 else w
        pts = [c + e * link * .62 * math.cos(t) + q * .028 * math.sin(t) for t in np.linspace(0, 2 * math.pi, 9)]
        m.sweep([(-.007, -.007), (.007, -.007), (.007, .007), (-.007, .007)], pts, "Iron", color=(.25, .35, 0, 1), up=np.cross(e, q))
