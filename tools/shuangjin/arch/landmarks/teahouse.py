"""D4-01 Grand Teahouse. A stepped three-storey timber house round an 8 x 10 m two-storey void over the cloth stage.

Ground  south entry hall and host's counter, moon gate to the quiet room, stage in the void, three canal booths west,
        tea store and accounts east, kitchen range under its own low roof on the uphill side with a service return.
Second  2.4 m gallery on three sides, the stair to the third floor climbing behind the stage, salon south, booths west, inn rooms east.
Third   18 x 15 m pavilion set back on the frame below: corner room looking over the market roof to the south arch, three inn rooms east.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import kit
from tools.shuangjin.arch.landmarks.base import Landmark

Z2, Z3 = 4.4, 8.8
IN = (.06, .04, 0, 1)
DRY = (.12, .05, 0, 1)
SX = (-11.8, -7.4, -3.4, 1.4, 4.4, 7.4, 11.8)
WY = (-11.8, -6.4, -2.1, 2.1, 6.3)
PX = (-9, -4.5, 0, 4.5, 9)
PY = (-9, -5.1, -1.3, 2.5, 6.3)


class RingRoof(roofs.Skirt):
    """A pent roof 4.35 m deep. Its flying rafters stop just inside the wall: one straight timber the whole way would rise through the tiles."""

    def _eaves(self, m, f, wall_d):
        super()._eaves(m, f, min(wall_d, 1.4))


def build() -> Landmark:
    L = Landmark("D4-01", "GrandTeahouse")
    L.trade = "Teahouse and inn"
    m, n, f = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures")
    g = L.grade

    # -- roofs: main half-hip, ring eave of the second storey, low street eave broken for the tea gallery, kitchen lean-to
    top_plate = Z3 + 3.55
    main = roofs.Roof(-9, 9, -9, 6.4, top_plate, form="halfhip", axis="x", over={"S": 1.6, "W": 1.6, "E": 1.4, "N": 1.2}, pitch=33, curve=.4, lift=.5, sag=.06, tiers=2,
                      ridge_kind="owl", exposed=True, age=.3, moss=.35, seed="D4-01")
    ring = RingRoof(-9, 9, -9, 6.4, Z3 + .34, sides="SEW", depth=4.35, pitch=25, lift=.34, row=.32, course=.4, tiers=2, age=.4, moss=.5, seed="D4-01r")
    lean = roofs.Skirt(-12, 12, -12, 6.4, 5.85, sides="N", depth=6.6, pitch=20, tiers=1, row=.34, course=.42, age=.7, moss=.7, seed="D4-01k", extend={"E": .5, "W": .5})
    eaveA = roofs.Skirt(-12, -4.75, -12, 6.4, Z2 - .1, sides="SW", depth=1.5, pitch=24, lift=.2, row=.33, course=.4, age=.4, moss=.55, seed="D4-01a")
    eaveB = roofs.Skirt(1.75, 12, -12, 6.4, Z2 - .1, sides="SE", depth=1.35, pitch=24, lift=.2, row=.33, course=.4, age=.5, moss=.55, seed="D4-01b")
    top = L.mesh("Roof")
    main.build(top), ring.build(top), lean.build(m), eaveA.build(m), eaveB.build(m)
    kit.close_gables(top, main, "planks", "planks", -.1)
    U = lambda r, x, y: float(r.under(x, y))
    L.roofs += [(main, -10.4, 10.2, -10.4, 7.4), (ring, -13.2, -9.25, -9, 6.3), (ring, 9.25, 13.2, -9, 6.3), (ring, -13, 13, -13.2, -9.35), (lean, -12.3, 12.3, 6.6, 12.8), (eaveA, -13.4, -12.05, -12, 6), (eaveB, 12.05, 13.3, -12, 6)]

    # -- stone base to grade with a pale worn kerb
    lo = {k: min(v, -.12) - .4 for k, v in g.items()}
    for a, b, k in (((-12, -12), (12, -12), "S"), ((12, -12), (12, 12), "E"), ((12, 12), (-12, 12), "N"), ((-12, 12), (-12, -12), "W")):
        kit.stone_run(m, a, b, min(lo[k], L.low), .0, .42, .32, color=(.2, .02, .22, 0), out=.03)
    fall = -g["S"]
    if fall > .1:
        nr = max(1, int(math.ceil(fall / .16)))
        kit.stone_steps(m, (-1.05, -12 - (nr - 1) * .36, g["S"]), (0, 1), 5.4, nr, fall / nr, .36, base=L.low - g["S"] - .2, cheeks=.34 if nr > 2 else 0)
        L.steps = {"side": "S", "rect": [-4.2, 12, 2.1, 12 + (nr - 1) * .36]}

    # -- ground floor surfaces: flags where wet boots come in, boards where people sit
    kit.flags(n, -3.4, 7.4, -11.82, -6.45, 0, "Stone_Paver", color=(.08, .15, 0, 1))
    kit.flags(n, -11.8, 11.8, 6.45, 11.8, 0, "Stone_Paver", color=(.3, .1, 0, 1), size=(.6, .95), row=.55)
    kit.planks(n, -11.8, -3.42, -11.82, -6.45, 0, "x", "Timber_Worn", .26, color=IN)
    kit.planks(n, 7.42, 11.8, -11.82, -6.45, 0, "y", "Timber_Worn", .24, color=IN)
    kit.planks(n, -11.8, 11.8, -6.43, 6.43, 0, "x", "Timber_Worn", .27, color=IN)
    n.box((0, 0, -.16), (23.5, 23.5, .18), "Timber_Dark", 0, 0, (.6, 0, 0, 1))
    n.hull_box((0, 0, -.2), (23.6, 23.6, .4))

    # -- upper floors
    void, well2 = (-5, 5, -4, 4), (7.4, 11.8, -11.8, -6.95)
    kit.storey_floor(n, -11.8, 11.8, -11.8, 6.3, Z2, [void, well2], "x", color=IN)
    well3 = (-3.7, 1.35, 4.15, 6.25)
    kit.storey_floor(n, -9, 9, -9, 6.3, Z3, [well3], "x", color=IN)

    # -- columns that carry through
    inner = [(sx * 7.4, y) for sx in (-1, 1) for y in (-6.4, 0, 6.3)] + [(-3.4, -6.4), (1.4, -6.4)]
    for x, y in inner:
        jn.column(n, x, y, 0, Z2 - .3, r=.2, shoe="drum")
        jn.column(n, x, y, Z2, Z3 - .3, r=.17, shoe=None)
    corners = [(sx * 5, sy * 4) for sx in (-1, 1) for sy in (-1, 1)]
    for x, y in corners:
        jn.column(n, x, y, 0, Z3 - .32, r=.24, shoe="drum", mat="Timber_Lacquer")
    # girders round the void at both floors, with carved braces into it
    for z, h in ((Z2, .46), (Z3, .5)):
        zc = z - .25 - h / 2
        for sy in (-1, 1):
            kit.moonbeam(n, (-5, sy * 4, zc), (5, sy * 4, zc), .3, h, .04, color=DRY)
            for sx in (-1, 1):
                jn.corbel(n, sx * 4.78, sy * 4, zc - h * .42, -90 if sx > 0 else 90, reach=.95, drop=.6)
        for sx in (-1, 1):
            kit.moonbeam(n, (sx * 5, -4, zc), (sx * 5, 4, zc), .3, h, .03, color=DRY)
            for sy in (-1, 1):
                jn.corbel(n, sx * 5, sy * 3.78, zc - h * .42, 0 if sy > 0 else 180, reach=.8, drop=.6)
    for y in (-6.4, 6.3):
        n.beam((-11.8, y, Z2 - .4), (11.8, y, Z2 - .4), .22, .3, "Timber_Dark", .015, DRY)
        n.beam((-8.95, y, Z3 - .4), (8.95, y, Z3 - .4), .22, .3, "Timber_Dark", .015, DRY)
    for x in (-7.4, 7.4):
        for z in (Z2, Z3):
            n.beam((x, -11.8 if z == Z2 else -8.95, z - .4), (x, 6.3, z - .4), .22, .3, "Timber_Dark", .015, DRY)
    # Carry the aisle ties on the outer posts, rising into the ring roof
    # before crossing the occupied bays. Keep the existing eave line.
    tie = Z2 + 3.28
    for x in SX[1:-1]:
        n.beam((x, -11.8, Z2 + 2.6), (x, -11.28, tie), .18, .1, "Timber_Dark", .012, DRY)
        n.beam((x, -11.30, tie), (x, -6.4, tie), .18, .12, "Timber_Dark", .012, DRY)
    for sx in (-1, 1):
        for y in WY[1:-1]:
            n.beam((sx * 11.8, y, Z2 + 2.6), (sx * 11.28, y, tie), .18, .1, "Timber_Dark", .012, DRY)
            n.beam((sx * 11.30, y, tie), (sx * 7.4, y, tie), .18, .12, "Timber_Dark", .012, DRY)
        for y in (-5.1, -1.3, 2.5):
            n.box((sx * 9, y, Z3 - .55), (.3, .3, .7), "Timber_Dark", 0, .015, DRY)
    for a, b in (((-9, -9), (9, -9)), ((9, -9), (9, 6.3)), ((-9, 6.3), (-9, -9))):   # sill ring that carries the pavilion
        n.beam((*a, Z3 - .42), (*b, Z3 - .42), .3, .4, "Timber_Dark", .015, DRY)
    for x in (-2.5, 0, 2.5):   # coffered ceiling over the stage
        n.beam((x, -4, Z3 - .38), (x, 4, Z3 - .38), .2, .28, "Timber_Dark", .015, DRY)
    for y in (-2, 0, 2):
        n.beam((-5, y, Z3 - .4), (5, y, Z3 - .4), .16, .22, "Timber_Dark", .012, DRY)

    # -- outside frame, storey one and two: posts, waist beams, brackets under the ring eave
    ringz = kit.seat(ring, -4, -11.84, "S", 1)
    for x in SX:
        kit.square_post(m, x, -11.82, 0, Z2 - .1, .34, shoe=.24, color=(.15, .1, 0, .4))
    kit.square_post(m, -1.05, -11.82, 0, Z2 - .2, .2, shoe=.16, color=(.15, .3, 0, .6))
    for x in SX:
        kit.square_post(m, x, -11.84, Z2, ringz, .26, shoe=0, color=(.15, .1, 0, .5))
        jn.bracket(m, x, -11.84, ringz, 0, level=1)
    for sx in (-1, 1):
        for y in WY[1:]:
            kit.square_post(m, sx * 11.82, y, 0, Z2 - .1, .34, shoe=.24, color=(.15, .1, 0, .4))
            kit.square_post(m, sx * 11.84, y, Z2, kit.seat(ring, sx * 11.84, min(y, 0), "E" if sx > 0 else "W", 1), .26, shoe=0, color=(.15, .1, 0, .5))
            jn.bracket(m, sx * 11.84, y, kit.seat(ring, sx * 11.84, min(y, 0), "E" if sx > 0 else "W", 1), 90 * sx, level=1)
    ringt = ringz
    for a, b in (((-12, -11.86), (12, -11.86)), ((11.86, -12), (11.86, 6.4)), ((-11.86, 6.4), (-11.86, -12))):
        kit.rail_line(m, a, b, Z2 - .12, .26, .3, color=(.15, 0, 0, .5))
        kit.rail_line(m, a, b, ringt - .14, .22, .28, color=(.15, 0, 0, .7))
        kit.frieze(m, ring, a, b, ringt)

    # -- ground storey walls
    S = lambda i, y=-11.84, r=.17: ((SX[i] + r, y), (SX[i + 1] - r, y))
    kit.screen_bay(m, *S(0), 0, Z2 - .26, 4, .85, 2.65, "steps", opened=(1,), upper="Timber_Dark", shelter=.7)
    kit.screen_bay(m, *S(1), 0, Z2 - .26, 4, .85, 2.65, "steps", opened=(), upper="Timber_Dark", shelter=.7)
    # guest front: two pairs of folding doors, the west pair on the gallery's own centre line. They are 1.6 m wide between broad jambs, so
    # that the west leaf opens fully beside the screen of the quiet room
    for a, b in ((SX[2] + .17, -1.15), (-.95, SX[3] - .17)):
        w = (b - a)
        side = (w - 1.7) / 2
        for u in (a + side / 2, b - side / 2):
            m.box((u, -11.84, 1.27), (max(.06, side), .16, 2.54), "Timber_Dark", 0, .012, (.15, .35, 0, .7))
        m.box(((a + b) / 2, -11.84, 2.64), (w, .2, .2), "Timber_Dark", 0, .014, (.15, .1, 0, .7))
        m.box(((a + b) / 2, -11.84, -.016), (w, .3, .05), "Timber_Dark", 0, .012, (.15, .9, 0, .7))
        for u in (a + side / 2, b - side / 2):
            m.hull_box((u, -11.84, 1.27), (side, .16, 2.54))
        kit.stops(m, lambda u, z, q, c=(a + b) / 2: (c + u, -11.84 - q, z), 1.6, .16, 0, 2.54, color=(.15, .35, 0, .7))
        for q in range(4):
            jn.lattice(m, a + (q + .5) * w / 4, -11.84, 2.76, w / 4 - .03, .55, 0, pattern="diamond", paper=True, sheet_tone=(.4, 0.0))
        kit.wall(m, (a, -11.84), (b, -11.84), 3.33, Z2 - .26, .12, "Timber_Dark", "Timber_Dark", color=(.15, 0, 0, .8))
        m.box(((a + b) / 2, -11.84, 3.34), (w, .18, .1), "Timber_Dark", 0, .01, (.15, 0, 0, .8))
    # carry-out hatch beside the host's counter
    m.box(((SX[3] + SX[4]) / 2, -11.84, .5), (2.66, .09, 1.0), "Timber_Dark", 0, 0, (.2, .1, 0, .5))
    kit.screen_bay(m, *S(3), 0, Z2 - .26, 3, 1.0, 2.6, "bars", False, opened=(-1, -2), upper="Timber_Dark", shelter=.6)
    m.box(((SX[3] + SX[4]) / 2, -12.02, 1.04), (2.5, .5, .07), "Timber_Worn", 0, .015, (.1, .7, 0, .35))
    for x in (1.9, 3.9):
        jn.corbel(m, x, -11.95, 1.0, 0, reach=.32, drop=.35)
    kit.solid_bay(m, *S(4), 0, Z2 - .26, [(.75, 1.95, 1.3, 2.3, "bars")], t=.2, color=(.05, .05, 0, .3), dado=.9)
    kit.solid_bay(m, *S(5), 0, Z2 - .26, [(1.4, 2.6, 1.9, 2.9, "bars")], t=.2, color=(.05, .05, 0, .3), dado=.9)
    E_ = lambda i, r=.17: ((11.86, WY[i] + r), (11.86, WY[i + 1] - r))
    W_ = lambda i, r=.17: ((-11.86, WY[i + 1] - r), (-11.86, WY[i] + r))
    kit.solid_bay(m, *E_(0), 0, Z2 - .26, [(1.6, 3.0, 1.5, 2.6, "bars")], t=.22, color=(.08, .08, 0, .2))
    kit.solid_bay(m, *E_(1), 0, Z2 - .26, [(1.2, 2.4, 1.4, 2.4, "shutter")], t=.22, color=(.08, .1, 0, .2))
    kit.solid_bay(m, *E_(2), 0, Z2 - .26, [], t=.22, color=(.1, .2, 0, .2))
    kit.solid_bay(m, *E_(3), 0, Z2 - .26, [(1.2, 2.6, 1.3, 2.4, "grid")], t=.22, color=(.08, .1, 0, .2))
    for i in range(4):
        opened = {0: (0,), 1: (-2, 0), 2: (2,), 3: (1, -1)}[i]
        kit.screen_bay(m, *W_(i), 0, Z2 - .26, 4 if i == 0 else 3, .75, 2.65, ("grid", "steps", "grid", "lantern")[i], opened=opened, upper="Timber_Dark", shelter=.6)

    # -- second storey walls
    zt = ringt - .28
    kit.screen_bay(m, *S(0, -11.86, .13), Z2, zt, 4, .85, 2.35, "lantern", opened=(0, 3), transom=0, upper="Timber_Dark")
    kit.screen_bay(m, *S(1, -11.86, .13), Z2, zt, 4, .85, 2.35, "lantern", opened=(2,), transom=0, upper="Timber_Dark")
    kit.screen_bay(m, *S(2, -11.86, .13), Z2, zt, 5, 1.0, 2.35, "steps", opened=(), transom=0, upper="Timber_Dark")
    kit.screen_bay(m, *S(3, -11.86, .13), Z2, zt, 3, .85, 2.35, "lantern", opened=(-2,), transom=0, upper="Timber_Dark")
    kit.screen_bay(m, *S(4, -11.86, .13), Z2, zt, 3, .85, 2.35, "lantern", opened=(1,), transom=0, upper="Timber_Dark")
    kit.solid_bay(m, *S(5, -11.86, .13), Z2, zt, [(1.4, 2.8, Z2 + 1.0, Z2 + 2.1, "bars")], t=.18)
    for i in range(4):
        kit.screen_bay(m, *W_(i, .13), Z2, zt, 4 if i == 0 else 3, .7, 2.35, "steps" if i % 2 else "lantern", opened=((1, 2), (-1, 1), (0,), (2,))[i], transom=0, upper="Timber_Dark")
    kit.solid_bay(m, *E_(0, .13), Z2, zt, [(3.0, 4.2, Z2 + 1.0, Z2 + 2.1, "bars")], t=.18)
    kit.solid_bay(m, *E_(1, .13), Z2, zt, [(1.3, 2.9, Z2 + .95, Z2 + 2.2, "shutter")], t=.18)
    kit.solid_bay(m, *E_(2, .13), Z2, zt, [(.4, 1.6, Z2 + .95, Z2 + 2.2, "grid"), (2.6, 3.7, Z2 + .95, Z2 + 2.2, "grid")], t=.18)
    kit.solid_bay(m, *E_(3, .13), Z2, zt, [(1.2, 2.8, Z2 + .95, Z2 + 2.2, "shutter")], t=.18)
    # north wall of the main block above the kitchen, up to the ring eave outside the pavilion and to the main eave inside it
    for a, b, tp, ops in ((12, 9, lambda u: U(ring, 12 - u, 0) - .02, []), (-9, -12, lambda u: U(ring, -9 - u, 0) - .02, [])):
        kit.wall(m, (a, 6.32), (b, 6.32), Z2 - .3, 9, .16, "Plaster_Lime", "Plaster_Lime", ops, top=tp, cell=.5)
    kit.solid_bay(m, (9, 6.32), (-9, 6.32), Z2 - .3, Z3 - .3, [(1.8, 3.2, 6.35, 7.5, "bars"), (6.0, 7.4, 6.35, 7.5, "bars"), (11.0, 12.4, 6.35, 7.5, "bars"), (15.6, 16.8, 6.35, 7.4, "shutter")], t=.16)

    # blinds let down where someone asked for shade
    for a, b, z, d in (((-11.2, -11.98), (-9.8, -11.98), Z2 + 2.3, .55), ((-7.1, -11.98), (-5.3, -11.98), Z2 + 2.3, 1.0), ((2.6, -11.98), (4.1, -11.98), Z2 + 2.3, .4),
                       ((-11.98, 4.0), (-11.98, 2.4), Z2 + 2.3, .8), ((-11.98, -2.4), (-11.98, -4.2), Z2 + 2.3, .45), ((-11.98, 1.7), (-11.98, -1.7), 2.6, .7)):
        kit.blind(m, a, b, z, d, out=.03)

    # -- third storey: the pavilion
    zcs = {"S": kit.seat(main, 0, -9, "S"), "N": kit.seat(main, 0, 6.3, "N"), "E": kit.seat(main, 9, -1.3, "E"), "W": kit.seat(main, -9, -1.3, "W")}
    zc = min(zcs.values())
    for x in PX:
        for y in ((-9, 6.3) if x not in (-9, 9) else PY):
            sd = "S" if y == -9 else "N" if y == 6.3 else ("E" if x > 0 else "W")
            zk = min(zcs[sd], zcs["E" if x > 0 else "W"]) if abs(x) == 9 else zcs[sd]
            jn.column(m, x, y, Z3 - .3, zk, r=.18, shoe=None)
            jn.bracket(m, x, y, zk, {"S": 0, "N": 180, "E": 90, "W": -90}[sd], level=2)
    for x in (-6.75, -2.25, 2.25, 6.75):
        for y, yaw in ((-9, 0), (6.3, 180)):
            jn.bracket(m, x, y, zcs["S" if y < 0 else "N"], yaw, level=2)
    for a, b in (((-9, -9), (9, -9)), ((9, -9), (9, 6.3)), ((9, 6.3), (-9, 6.3)), ((-9, 6.3), (-9, -9))):
        kit.rail_line(m, a, b, zc - .15, .2, .3, color=(.15, 0, 0, .8))
        kit.frieze(m, main, a, b, zc)
    zt3 = zc - .3
    for i in range(4):
        a, b = (PX[i] + .18, -9), (PX[i + 1] - .18, -9)
        kit.screen_bay(m, a, b, Z3, zt3, 4, .72, 1.93, "ice" if i < 3 else "steps", opened=((-2, -3, 0), (-1, 1, -4), (2, 3), ())[i], transom=0, upper="Timber_Dark", shelter=.8)
        a, b = (-9, PY[i + 1] - .18), (-9, PY[i] + .18)
        kit.screen_bay(m, a, b, Z3, zt3, 4, .72, 1.93, "ice", opened=((1, 2), (-2, -3), (0, -3), (1,))[i], transom=0, upper="Timber_Dark", shelter=.8)
        a, b = (9, PY[i] + .18), (9, PY[i + 1] - .18)
        kit.solid_bay(m, a, b, Z3 - .1, zt3, [(1.0, 2.5, Z3 + 1.05, Z3 + 1.95, ("shutter", "grid", "shutter", "grid")[i])], t=.16, color=(.05, 0, 0, .4))
        a, b = (PX[4 - i] - .18, 6.3), (PX[3 - i] + .18, 6.3)
        kit.solid_bay(m, a, b, Z3 - .3, zt3, [(1.3, 2.7, Z3 + 1.0, Z3 + 1.95, "bars")] if i in (0, 2) else [], t=.16, color=(.05, 0, 0, .4))
    for i in range(4):   # bench rail outside the view room
        for (a, b) in (((PX[i] + .2, -9.16), (PX[i + 1] - .2, -9.16)), ((-9.16, PY[i + 1] - .2), (-9.16, PY[i] + .2))):
            if a[1] == -9.16 and i == 3:
                continue
            m.beam((*a, Z3 + 1.12), (*b, Z3 + 1.12), .07, .07, "Timber_Lacquer", .012, (.1, .4, 0, .6))
            for t in np.linspace(.04, .96, 9):
                p = np.array(a) + (np.array(b) - np.array(a)) * t
                q = (p[0] * 1.0, p[1] + .12) if a[1] == -9.16 else (p[0] + .12, p[1])
                m.beam((*q, Z3 + .76), (*p, Z3 + 1.1), .035, .035, "Timber_Lacquer", .006, (.1, .1, 0, .6))

    # -- kitchen walls
    N_low = U(lean, 0, 11.86) - .03
    gn = g["N"]
    sill = max(1.5, gn + .7)
    kit.solid_bay(m, (11.96, 11.88), (-11.96, 11.88), 0, N_low, [(2.1, 3.7, 0, 2.52, "leaf"), (6.2, 7.6, sill, sill + .9, "bars"), (18.3, 19.7, sill, sill + .9, "bars")], t=.24, dado=None, color=(.15, .1, .1, 0))
    for sx in (-1, 1):
        a, b = ((11.88, 6.4), (11.88, 12)) if sx > 0 else ((-11.88, 12), (-11.88, 6.4))
        tp = (lambda u: U(lean, 11.8, 6.42 + u) - .02) if sx > 0 else (lambda u: U(lean, -11.8, 12 - u) - .02)
        kit.solid_bay(m, a, b, 0, 5.5, [(1.7, 3.1, 1.7, 2.7, "bars")], t=.24, top=tp, color=(.12, .1, .05, 0))
    kit.solid_bay(n, (-11.8, 6.4), (11.8, 6.4), 0, Z2 - .3, [(4.8, 6.6, 0, 2.52, "leaf"), (17.1, 18.9, 0, 2.52, "door"), (8.2, 9.6, .95, 2.1, "open")], "Plaster_Lime", "Plaster_Damp", t=.14, color=(.08, .05, 0, 1), in_color=(.45, .1, 0, 1))
    n.box((-2.9, 6.36, .98), (1.6, .5, .06), "Timber_Worn", 0, .012, (.15, .8, 0, 1))
    for x in (-8, -4, 0, 4, 8):     # lean-to frame, exposed and sooted
        za, zb = U(lean, x, 6.6), U(lean, x, 11.7)
        n.beam((x, 6.5, za - .14), (x, 11.8, zb - .12), .16, .2, "Timber_Dark", .012, (.6, 0, 0, 1))
        n.beam((x, 6.5, 3.5), (x, 11.8, 3.5), .2, .26, "Timber_Dark", .015, (.6, 0, 0, 1))
        n.cylinder((x, 9.1, 3.6), (x, 9.1, U(lean, x, 9.1) - .1), .1, .09, 10, "Timber_Dark", False, (.6, 0, 0, 1))
    n.beam((-11.8, 9.1, U(lean, 0, 9.1) - .1), (11.8, 9.1, U(lean, 0, 9.1) - .1), .15, .18, "Timber_Dark", .012, (.6, 0, 0, 1))

    # -- partitions, ground
    kit.moon_gate(n, (-7.2, -6.4), (-3.6, -6.4), 0, Z2 - .56, 1.8, 1.32, 1.12, .16)
    kit.screen_bay(n, (-3.4, -11.6), (-3.4, -6.6), 0, 3.4, 5, .8, 2.5, "ice", transom=.4, upper="Timber_Dark")
    kit.solid_bay(n, (-11.75, -6.4), (-7.6, -6.4), 0, Z2 - .56, [], t=.12)
    for y in (-2.1, 2.1):
        kit.screen_bay(n, (-11.7, y), (-8.6, y), 0, 2.2, 3, .95, 1.95, "steps", transom=0, upper="Timber_Dark")
        n.box((-8.55, y, 1.15), (.12, .14, 2.3), "Timber_Dark", 0, .012, DRY)
    kit.solid_bay(n, (7.4, -4.0), (11.7, -4.0), 0, Z2 - .3, [], "Timber_Worn", "Timber_Worn", t=.1, color=IN)
    kit.solid_bay(n, (7.4, 6.3), (7.4, -4.0), 0, Z2 - .56, [(1.6, 3.2, 0, 2.52, "door"), (6.9, 8.5, 0, 2.52, "door")], "Plaster_Lime", "Plaster_Lime", t=.14, color=IN)
    kit.solid_bay(n, (7.5, 1.0), (11.7, 1.0), 0, Z2 - .3, [], t=.12, color=IN)

    # -- main stair, 2 m wide, two flights of 13 round a landing in the south-east corner, for the first two levels
    rise, going = Z2 / 26, .28
    y0 = -6.95
    jn.stair(n, 8.5, y0, 0, Z2 / 2, 180, w=2.0, going=going, rise=rise)
    run = 12 * going
    ly = y0 - run
    kit.planks(n, 7.42, 11.78, -11.8, ly + .02, Z2 / 2, "x", "Timber_Worn", .24, color=(.06, .35, 0, 1))
    n.box((9.6, (ly - 11.8) / 2, Z2 / 2 - .14), (4.3, ly + 11.8 - .1, .16), "Timber_Dark", 0, .01, DRY)
    jn.stair(n, 10.7, ly, Z2 / 2, Z2, 0, w=2.0, going=going, rise=rise)
    for x in (9.6,):
        n.box((x, ly - .06, 1.7), (.18, .18, 3.4), "Timber_Dark", 0, .014, (.1, .4, 0, 1))
        n.box((x, y0 + .06, 2.7), (.18, .18, 5.6), "Timber_Dark", 0, .014, (.1, .4, 0, 1))
    slope_rail(n, (7.52, y0, 0), (7.52, ly, Z2 / 2 - rise))
    slope_rail(n, (9.62, y0, 0), (9.62, ly, Z2 / 2 - rise))
    slope_rail(n, (9.58, ly, Z2 / 2), (9.58, y0, Z2 - rise))
    jn.balustrade(n, (7.5, ly, Z2 / 2), (7.5, -11.7, Z2 / 2), h=.95)
    jn.balustrade(n, (7.5, y0 + .05, Z2), (9.55, y0 + .05, Z2), h=1.0)
    kit.solid_bay(n, (7.4, -6.9), (7.4, -11.7), Z2, Z3 - .56, [(.7, 3.6, Z2 + .95, Z2 + 2.3, "bars")], "Plaster_Lime", "Plaster_Lime", t=.12, color=IN, top=lambda u: min(Z3 - .56, U(ring, 7.4, -6.9 - u) - .03) if u > 2.1 else Z3 - .56)

    # -- stair to the third floor behind the stage, seen across the void
    r3 = 25
    xe = well3[1]
    going, rise = (xe + 5.2) / (r3 - 1), (Z3 - Z2) / r3
    jn.stair(n, -5.2, 5.2, Z2, Z3, -90, w=2.0, going=going, rise=rise)
    slope_rail(n, (-5.2, 4.16, Z2), (xe, 4.16, Z3 - rise))
    # The closed side of this stair is the wall seen behind the stage. A second panel stood 3 cm behind it, unseen from anywhere.
    jn.balustrade(n, (xe + .02, 4.12, Z3), (-3.72, 4.12, Z3), h=1.0)
    jn.balustrade(n, (-3.72, 4.12, Z3), (-3.72, 6.2, Z3), h=1.0)

    aisleE = lambda u: Z3 - .5 if 7.45 + u < 9 else U(ring, 7.45 + u, 0) - .03
    # -- gallery rails, second level
    for a, b in (((-4.75, -4, Z2), (0, -4, Z2)), ((0, -4, Z2), (4.75, -4, Z2)), ((-5, 3.75, Z2), (-5, -3.75, Z2)), ((5, -3.75, Z2), (5, 3.75, Z2)), ((1.6, 4, Z2), (4.75, 4, Z2))):
        jn.balustrade(n, a, b, h=1.0, pattern="bars")
    kit.screen_bay(n, (-11.6, -6.4), (-3.6, -6.4), Z2, Z3 - .56, 7, .8, 2.45, "ice", walk=(3, 5), transom=0, upper="Timber_Dark", top=lambda u: min(Z3 - .56, U(ring, -11.6 + u, 0) - .03))
    kit.solid_bay(n, (-3.4, -6.5), (-3.4, -11.7), Z2, Z3 - .56, [(1.6, 3.4, Z2, Z2 + 2.4, "open")], "Timber_Worn", "Plaster_Lime", t=.1, color=IN, top=lambda u: min(Z3 - .56, U(ring, -3.4, -6.5 - u) - .03) if u > 2.5 else Z3 - .56)
    for y in (-2.1, 2.1):
        kit.screen_bay(n, (-11.7, y), (-8.4, y), Z2, Z2 + 2.0, 3, .85, 1.8, "grid", transom=0, upper="Timber_Dark")
        n.box((-8.35, y, Z2 + 1.05), (.12, .14, 2.1), "Timber_Dark", 0, .012, DRY)
    kit.solid_bay(n, (7.4, 6.3), (7.4, -4.0), Z2, Z3 - .56, [(1.9, 3.5, Z2, Z2 + 2.52, "door"), (7.1, 8.7, Z2, Z2 + 2.52, "door"), (4.6, 5.7, Z2 + 1.1, Z2 + 2.1, "grid")], t=.14, color=IN)
    kit.solid_bay(n, (7.4, -4.0), (11.7, -4.0), Z2, Z3 - .3, [], t=.12, color=IN, top=aisleE)
    kit.solid_bay(n, (7.5, 1.15), (11.7, 1.15), Z2, Z3 - .3, [], t=.12, color=IN, top=aisleE)

    # -- third floor partitions
    T3 = 3.3
    kit.screen_bay(n, (3.2, -8.8), (3.2, 3.9), Z3, Z3 + T3 + .1, 10, .8, 2.45, "ice", walk=(5, 7), transom=.4, upper="Plaster_Lime")
    kit.solid_bay(n, (5.2, 6.2), (5.2, -8.8), Z3, Z3 + T3 + .1, [(1.7, 3.3, Z3, Z3 + 2.52, "door"), (6.7, 8.3, Z3, Z3 + 2.52, "door"), (11.7, 13.3, Z3, Z3 + 2.52, "door")], t=.14, color=IN)
    for y in (1.2, -3.8):
        kit.solid_bay(n, (5.25, y), (8.9, y), Z3, Z3 + T3 + .1, [], t=.12, color=IN)
    kit.solid_bay(n, (-9 + .1, 4.02), (-3.8, 4.02), Z3, Z3 + T3 + .1, [(2.4, 4.2, Z3, Z3 + 2.4, "open")], t=.12, color=IN)
    kit.planks(n, 3.2, 8.95, -8.95, 6.25, Z3 + T3 + .1, "y", "Timber_Dark", .3, .02, under=True, hull=False, color=(.15, 0, 0, 1))
    kit.joists(n, 3.2, 8.95, -8.95, 6.25, Z3 + T3 + .08, "x", 1.25, .12, .16)
    n.box((6.08, -1.35, Z3 + T3 + .14), (5.7, 15.1, .02), "Timber_Dark", 0, 0, DRY)
    # exposed frame over the view room and stair
    for x in (-9 + .25, -4.5, 0, 3.2):
        kit.truss(n, main, x, -9, 6.3, Z3 + 3.45, "x", .28, .42, .05, centre=-1.3, half=7.6)
    for x in (-4.5, 0):
        for y in (-1.3,):
            jn.column(n, x, y, Z3, Z3 + 3.25, r=.17, shoe=None) if x == -4.5 else None
    for y in (-1.3, -5.6, 3.0):
        z = U(main, -3, y)
        n.beam((-7.3, y, z - (.55 if y == -1.3 else .42)), (3.2, y, z - (.55 if y == -1.3 else .42)), .1, .2, "Timber_Dark", .01, DRY)
    # main roof gable over the partition so the ceiling void is closed from the view room
    kit.wall(n, (3.2, -8.8), (3.2, 6.2), Z3 + T3 + .1, 20, .1, "Timber_Dark", "Timber_Dark", top=lambda u: U(main, 3.2, -8.8 + u) - .03, color=DRY, in_color=DRY, hull=False, peaks=[7.5])

    stage(f)
    counter_and_shelves(L, n, f)
    # -- kitchen range and its flue
    fires = kit.flue_range(f, -2.6, 11.15, 0, 4.2, 1.05, .86, 0, 3, back=1.2)
    smoke = jn.chimney(m, lean, -2.6, 11.0)
    n.box((-2.6, 11.62, 2.7), (1.0, .4, 1.6), "Brick_Grey", 0, .015, (.8, 0, 0, 1))
    for p in fires:
        L.effect("Hearth", *p)
    L.effect("Chimney", *(smoke if smoke is not None else (-2.6, 11, 7)))
    L.effect("Cooking", -2.6, 11.1, 1.2, [150, 40, 60])
    L.light("Hearth", -2.6, 10.3, .6, 900, 650, 1900, False, 20)

    # -- lanterns. The red pair belongs to the guest threshold alone
    for x in (-3.4, 1.4):
        m.beam((x, -11.9, 2.74), (x, -12.55, 2.74), .08, .1, "Timber_Dark", .01, (.12, 0, 0, .7)), jn.corbel(m, x, -11.98, 2.7, 0, reach=.32, drop=.34)
        p = kit.lantern(m, (x, -12.45, 2.7), .2, .44, "Paper_Lantern_Red", 14, .1)
        if x < 0:
            L.light("Threshold", *p, 1100, 800, 2000, True, 16)
        else:                          # no shadow, so its point stands off the wall and its reach ends short of the hall's front beam
            L.light("Threshold", p[0], p[1] - .35, p[2], 1100, 500, 2000, False, 16)
    for k, (x, y, z, s) in enumerate(((.2, -1.2, 7.75, .36), (-2.4, -2.9, 6.9, .25), (2.7, .2, 7.1, .25))):
        kit.lantern(f, (x, y, 8.0), s, s * 1.9, "Paper_Lantern", 16, 8.0 - z)
    L.light("Room", .2, -1.2, 6.3, 2600, 1300, 2350, True, 26)
    L.light("Room", 0, 2.0, 3.3, 900, 400, 2300, False, 12)            # the stage and its curtain, not the rooms behind them
    L.light("Room", 4.2, -9.2, 2.45, 700, 650, 2350, False, 12)
    kit.lantern(f, (4.2, -9.2, 3.55), .19, .4, "Paper_Lantern", 12, .35)
    p = kit.lantern(f, (9.6, -9.0, 7.3), .2, .42, "Paper_Lantern", 12, 1.5)
    L.light("Room", *p, 800, 750, 2300, False, 12)
    L.light("Room", -4.0, -3.5, Z3 + 2.15, 700, 750, 2350, False, 14)
    kit.lantern(f, (-4.0, -3.5, Z3 + 3.3), .2, .42, "Paper_Lantern", 12, .4)
    L.light("Room", -9.6, -4.2, Z2 + 2.1, 380, 550, 2300, False, 10)
    kit.lantern(f, (-9.6, -4.2, Z2 + 3.5), .17, .36, "Paper_Lantern", 12, .7)

    # RW-009 is only 1.2 m behind the kitchen. Both ends of the alley
    # climb to one level landing, with the turn outside the service door.
    if g["N"] < 0:
        for side in (-1, 1):
            foot = (9.06 + side * (.95 + 2 * .32), 12.58, g["N"])
            kit.stone_steps(m, foot, (-side, 0), 1.12, 3, -g["N"] / 3, .32, base=-.4, cheeks=0, landing=.96)

    dry = [(-10.6, 10.4, -10.6, 7.6, top_plate), (-13.3, 13.3, -13.3, 6.6, ring.eave_z), (-12.5, 12.5, 6, 13.1, lean.eave_z), (-13.6, -4.7, -13.6, 6.4, eaveA.eave_z), (1.7, 13.45, -13.45, 6.4, eaveB.eave_z)]
    walk = [([(-1.05, -12, 0), (-1, -8, 0), (-.5, -5, 0), (0, -2, 0)], 2.4), ([(-1, -8, 0), (4, -5.4, 0), (8.5, -5.4, 0), (8.5, -6.9, 0)], 1.8), ([(-1, -7, 0), (-5.4, -5.2, 0), (-6.2, 0, 0), (-6.2, 6.3, 0), (-6.2, 9, 0)], 1.5),
            ([(-5.4, -5.2, 0), (-5.4, -8, 0)], 1.4), ([(6.2, -5, 0), (6.2, 9, 0), (9.1, 11.8, 0)], 1.5), ([(10.7, -6.4, Z2), (9, -5.2, Z2), (-6.2, -5.2, Z2), (-6.2, 5, Z2), (-5.2, 5.2, Z2)], 1.7),
            ([(6.2, -5.2, Z2), (6.2, 5, Z2)], 1.5), ([(1.4, 5.2, Z3), (4.2, 5.2, Z3), (4.2, -8, Z3)], 1.5), ([(4.2, -2.5, Z3), (-4, -4, Z3), (-8.2, -8, Z3)], 1.6)]
    big = [(-20, 20, -20, 20, 30)]
    kit.finish(top, dry, base=-9, seed=3)
    kit.finish(m, dry, base=g["S"], seed=1, loss=.6, traffic=walk[:1], hearth=[(-2.6, 11.4, 4.5, 2.6)])
    kit.finish(n, big, base=-9, seed=4, traffic=walk, hearth=[(-2.6, 11.4, 2.2, 4.2), (0, -1.4, 8.2, 2.0)])
    kit.finish(f, big, base=-9, seed=6, hearth=[(-2.6, 11.2, 1.0, 1.4)])

    records(L, sill)
    return L


def slope_rail(m, a, b, h=.95):
    """Stair rail with square balusters following the flight."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    k = max(2, int(np.linalg.norm(d[:2]) / .27))
    for t in np.linspace(0, 1, k + 1):
        p = a + d * t
        end = t in (0, 1)
        m.beam(p + (0, 0, 0), p + (0, 0, h - .03), .09 if end else .035, .09 if end else .035, "Timber_Dark", .008, (.1, .25, 0, 1))
    m.beam(a + (0, 0, h), b + (0, 0, h), .085, .07, "Timber_Worn", .014, (.08, .7, 0, 1))
    m.beam(a + (0, 0, h * .3), b + (0, 0, h * .3), .05, .06, "Timber_Dark", .008, (.1, .1, 0, 1))
    n = np.array([-d[1], d[0], 0]) / np.linalg.norm(d[:2]) * .04
    m.hull_points([p + s * n + (0, 0, z) for p in (a, b) for s in (-1, 1) for z in (.1, h)])


def stage(f):
    """Cloth stage at the north end of the void: joined timber platform, posts, valance, backdrop and wings."""
    x0, x1, y0, y1, z = -2.9, 2.9, .5, 3.9, .75
    kit.planks(f, x0, x1, y0, y1, z, "x", "Timber_Worn", .23, .05, color=(.04, .3, 0, 1), hull=False)
    f.hull_box((0, (y0 + y1) / 2, z / 2), (x1 - x0, y1 - y0, z))
    f.box((0, (y0 + y1) / 2, z / 2 - .05), (x1 - x0 - .3, y1 - y0 - .3, z - .12), "Ink_Black", 0, 0, (.8, 0, 0, 1))
    f.box((0, y0 + .03, z - .09), (x1 - x0 + .1, .1, .16), "Timber_Lacquer", 0, .015, (.05, .35, 0, 1))
    f.box((0, y0 + .03, .08), (x1 - x0 + .1, .12, .16), "Timber_Lacquer", 0, .015, (.25, .2, 0, 1))
    for k in range(7):   # framed panels with a raised lozenge
        w = (x1 - x0) / 7
        cx = x0 + (k + .5) * w
        f.box((cx - w / 2 if k else x0 + .04, y0 + .03, z / 2), (.08, .11, z - .1), "Timber_Lacquer", 0, .01, (.1, .15, 0, 1))
        f.box((cx, y0 + .07, z / 2), (w - .06, .04, z - .26), "Timber_Worn", 0, 0, (.12, .1, 0, 1))
        f.box((cx, y0 + .045, z / 2), (.2, .04, .2), "Timber_Lacquer", np.array([[math.cos(.785), 0, math.sin(.785)], [0, 1, 0], [-math.sin(.785), 0, math.cos(.785)]]), .012, (.05, .35, 0, 1))
    f.box((x1 - .04, y0 + .03, z / 2), (.08, .11, z - .1), "Timber_Lacquer", 0, .01, (.1, .15, 0, 1))
    for sx in (-1, 1):
        for y in (y0 + .16, y1 - .1):
            f.cylinder((sx * (x1 - .14), y, 0), (sx * (x1 - .14), y, 3.72), .085, .075, 14, "Timber_Lacquer", True, (.08, .2, 0, 1), rings=3)
            f.hull_box((sx * (x1 - .14), y, 1.8), (.17, .17, 3.6))
        for z_ in (3.62,):
            f.beam((sx * (x1 - .14), y0, z_), (sx * (x1 - .14), y1, z_), .1, .14, "Timber_Lacquer", .012, DRY)
        kit.curtain(f, (sx * (x1 - .16), y0 + 1.5), (sx * (x1 - .16), y1 - .1), .8, 3.55, "Cloth_Indigo", 5, .07)
        kit.platform_steps(f, (sx * x1, 2.0, z), sx, 1.7, z, going=.28)
    f.beam((x0 - .1, y0 + .16, 3.62), (x1 + .1, y0 + .16, 3.62), .12, .2, "Timber_Lacquer", .015, DRY)
    f.beam((x0, y1 - .1, 3.62), (x1, y1 - .1, 3.62), .1, .14, "Timber_Lacquer", .012, DRY)
    kit.curtain(f, (x0 + .2, y0 + .1), (x1 - .2, y0 + .1), 2.98, 3.5, "Cloth_Ochre", 15, .05)
    kit.curtain(f, (x0 + .2, y1 - .2), (-.55, y1 - .2), .78, 3.5, "Cloth_Flax", 8, .06)
    kit.curtain(f, (.55, y1 - .2), (x1 - .2, y1 - .2), .78, 3.5, "Cloth_Flax", 8, .06)
    kit.curtain(f, (-.6, y1 - .12), (.6, y1 - .12), .78, 3.5, "Cloth_Indigo", 6, .06, gather=.1)
    for x in (-3.9, 3.9):   # long cloths falling the full height of the void
        kit.banner(f, x, 3.72, 7.6, .9, 4.6, 0, "Cloth_Ochre" if x < 0 else "Cloth_Flax")
    kit.rope(f, [(x0 - .1, y0 + .1, 3.72), (-4.85, -.4, 5.15)], .014, sag=.15)
    kit.rope(f, [(x1 + .1, y0 + .1, 3.72), (4.85, -.4, 5.15)], .014, sag=.22)


def counter_and_shelves(L, n, f):
    jn.counter(f, (3.2, -10.9), (3.2, -7.9), 0, .98)
    L.counters.append({"room": "D4-01_Entry", "from": [3.2, 10.9], "to": [3.2, 7.9], "top": .98, "faces": "W"})
    # a wall of tea drawers behind the host
    x = 7.05
    f.box((x + .16, -9.2, 1.5), (.05, 4.2, 3.0), "Timber_Dark", 0, 0, DRY)
    for yy in np.linspace(-11.3, -7.1, 8):
        f.box((x, yy, 1.5), (.36, .045, 3.0), "Timber_Dark", 0, .006, DRY)
    for k, z in enumerate((.06, .42, .78, 1.14, 1.5, 2.0, 2.5, 2.98)):
        f.box((x, -9.2, z), (.38, 4.24, .04), "Timber_Dark", 0, .006, (.1, .2, 0, 1))
    for i in range(7):
        for k in range(4):
            yy, z = -11.0 + i * .6, .24 + k * .36
            out = f.rng.random() < .06
            f.box((x - .17 - (.09 if out else 0), yy, z), (.04 if not out else .2, .53, .3), "Timber_Worn", 0, .008, (.08, .35 + f.rng.uniform(0, .3), 0, 1))
            f.cylinder((x - .19 - (.18 if out else 0), yy, z), (x - .225 - (.18 if out else 0), yy, z), .016, .02, 8, "Bronze", True, (.1, .4, 0, 1))
    for z in (1.54, 2.04, 2.54):
        for i in range(7):
            for q in range(3):
                if f.rng.random() < .8:
                    r_ = f.rng.uniform(.055, .08)
                    h_ = f.rng.uniform(.16, .27)
                    f.lathe([(r_ * .7, z), (r_, z + h_ * .35), (r_ * .95, z + h_ * .7), (r_ * .5, z + h_ * .85), (r_ * .62, z + h_), (0.0, z + h_ + .01)], (x - .02, -11.2 + i * .6 + q * .17 + .03, 0), f.rng.choice(("Ceramic_Brown", "Ceramic_Celadon", "Ceramic_Brown")), 10, (.1, .1, 0, 1))
    f.hull_box((x, -9.2, 1.5), (.4, 4.2, 3.0))


def records(L, sill):
    W, S_ = "window", "door"
    dS = [{"kind": S_, "side": "S", "x": x, "y": -11.7, "width": 1.6} for x in (.14, -2.19)]
    L.room("Entry", 0, 0, 3.6, (-3.3, 6.8, -11.7, -6.5), "hall", dS + [{"kind": "open", "side": "N", "x": 0, "y": -6.5, "width": 6.4}, {"kind": "counter", "side": "S", "x": 2.9, "y": -11.7, "width": 2.4, "sill": 1.0}], True, keep=[(-3.3, 2.6, -11.7, -6.5)])
    L.room("Quiet", 0, 0, 3.6, (-11.7, -3.5, -11.7, -6.5), "tea", [{"kind": S_, "side": "N", "x": -5.4, "y": -6.5, "width": 2.4}, {"kind": W, "side": "S", "x": -7.6, "y": -11.7, "width": 7.6, "sill": .9, "paper": True}, {"kind": W, "side": "W", "x": -11.7, "y": -9, "width": 5, "sill": .8, "paper": True}])
    L.room("Pit", 0, 0, 7.9, (-7.3, 7.3, -6.3, .4), "tea", [{"kind": "open", "side": "S", "x": 0, "y": -6.3, "width": 10.5}, {"kind": "stair", "side": "E", "x": 7.3, "y": -5.2, "width": 2.2}], True, keep=[(-1.3, 1.3, -6.3, -.2), (-7.2, -5.2, -6.3, 6.3), (5.2, 7.2, -6.3, 6.3)], stage=[-2.9, -3.9, 2.9, -.5, .75])
    for i, (a, b) in enumerate(((-6.3, -2.2), (-2.0, 2.0), (2.2, 6.3))):
        L.room(f"Booth{i + 1}", 0, 0, 3.6, (-11.7, -7.6, a, b), "tea", [{"kind": W, "side": "W", "x": -11.7, "y": (a + b) / 2, "width": 3.8, "sill": .8, "paper": True}, {"kind": "open", "side": "E", "x": -7.6, "y": (a + b) / 2, "width": 3.4}], True)
    L.room("Wings", 0, 0, 3.6, (-5, 5, 4.1, 6.3), "store", [{"kind": "counter", "side": "N", "x": -2.9, "y": 6.3, "width": 1.6, "sill": .98}, {"kind": "open", "side": "W", "x": -5, "y": 5.2, "width": 1.8}, {"kind": "open", "side": "E", "x": 5, "y": 5.2, "width": 1.8}], note="Performers dress here behind the backdrop")
    L.room("TeaStore", 0, 0, 3.8, (7.5, 11.7, -3.9, .9), "store", [{"kind": S_, "side": "W", "x": 7.5, "y": -1.4, "width": 1.6}, {"kind": W, "side": "E", "x": 11.7, "y": 0, "width": 1.2, "sill": 1.4}])
    L.room("Accounts", 0, 0, 3.8, (7.5, 11.7, 1.1, 6.2), "office", [{"kind": S_, "side": "W", "x": 7.5, "y": 3.9, "width": 1.6}, {"kind": W, "side": "E", "x": 11.7, "y": 4.2, "width": 1.4, "sill": 1.3, "paper": True}])
    L.room("Kitchen", 0, 0, 3.3, (-11.7, 11.7, 6.5, 11.7), "kitchen", [{"kind": S_, "side": "N", "x": 9.1, "y": 11.7, "width": 1.6}, {"kind": S_, "side": "S", "x": -6.2, "y": 6.5, "width": 1.8}, {"kind": S_, "side": "S", "x": 6.2, "y": 6.5, "width": 1.8}, {"kind": "counter", "side": "S", "x": -2.9, "y": 6.5, "width": 1.6, "sill": .98}, {"kind": W, "side": "N", "x": 5.1, "y": 11.7, "width": 1.4, "sill": sill}, {"kind": W, "side": "N", "x": -7, "y": 11.7, "width": 1.4, "sill": sill}], True, keep=[(-4.8, -.4, 9.5, 11.7), (5.2, 9.9, 6.5, 11.7)], hearth=[-2.6, -11.15])
    L.room("Salon", 1, Z2, 3.2, (-3.3, 7.3, -11.6, -6.3), "tea", [{"kind": "open", "side": "N", "x": 2, "y": -6.3, "width": 10}, {"kind": W, "side": "S", "x": 2, "y": -11.6, "width": 10, "sill": .9, "paper": True}], True)
    L.room("PrivateSW", 1, Z2, 3.2, (-11.6, -3.5, -11.6, -6.5), "tea", [{"kind": "open", "side": "N", "x": -7.6, "y": -6.5, "width": 2.2}, {"kind": W, "side": "S", "x": -7.6, "y": -11.6, "width": 8, "sill": .9, "paper": True}, {"kind": W, "side": "W", "x": -11.6, "y": -9, "width": 5, "sill": .75, "paper": True}, {"kind": "open", "side": "E", "x": -3.5, "y": -9.0, "width": 1.8}], True)
    L.room("Gallery", 1, Z2, 3.6, (-7.2, 7.2, -6.3, 6.2), "gallery", [{"kind": "stair", "side": "E", "x": 7.2, "y": -5.2, "width": 2.2}], True, keep=[(-7.2, 7.2, -6.3, 6.2)], void=[-5, -4, 5, 4])
    for i, (a, b) in enumerate(((-6.3, -2.2), (-2.0, 2.0), (2.2, 6.2))):
        L.room(f"Water{i + 1}", 1, Z2, 3.2, (-11.6, -7.6, a, b), "tea", [{"kind": W, "side": "W", "x": -11.6, "y": (a + b) / 2, "width": 3.8, "sill": .75, "paper": True}, {"kind": "open", "side": "E", "x": -7.6, "y": (a + b) / 2, "width": 3.4}], True)
    L.room("Inn1", 1, Z2, 3.2, (7.5, 11.6, -3.9, 1.0), "sleep", [{"kind": S_, "side": "W", "x": 7.5, "y": -1.6, "width": 1.6}, {"kind": W, "side": "E", "x": 11.6, "y": 0, "width": 3, "sill": .95, "paper": True}])
    L.room("Inn2", 1, Z2, 3.2, (7.5, 11.6, 1.3, 6.2), "sleep", [{"kind": S_, "side": "W", "x": 7.5, "y": 3.6, "width": 1.6}, {"kind": W, "side": "E", "x": 11.6, "y": 4.2, "width": 1.6, "sill": .95}])
    L.room("View", 2, Z3, 3.2, (-8.8, 3.1, -8.8, 3.9), "tea", [{"kind": W, "side": "S", "x": -3, "y": -8.8, "width": 11.5, "sill": .72}, {"kind": W, "side": "W", "x": -8.8, "y": -2.5, "width": 12.4, "sill": .72}, {"kind": S_, "side": "E", "x": 3.1, "y": -1.1, "width": 2.4}, {"kind": S_, "side": "N", "x": -5.6, "y": 3.9, "width": 1.8}], True, note="Market roof and south arch to the south-west")
    L.room("Linen", 2, Z3, 3.2, (-8.8, -3.8, 4.1, 6.2), "store", [{"kind": S_, "side": "S", "x": -5.6, "y": 4.1, "width": 1.8}])
    L.room("Landing", 2, Z3, 3.2, (3.3, 5.1, -8.8, 6.2), "stair", [{"kind": S_, "side": "W", "x": 3.3, "y": -1.1, "width": 2.4}], keep=[(1.4, 5.1, -8.8, 6.2)])
    for i, (a, b) in enumerate(((-8.8, -3.9), (-3.7, 1.1), (1.3, 6.2))):
        L.room(f"Inn{i + 3}", 2, Z3, 3.2, (5.3, 8.9, a, b), "sleep", [{"kind": S_, "side": "W", "x": 5.3, "y": 6.2 - (12.5, 7.5, 2.5)[i], "width": 1.6}, {"kind": W, "side": "E", "x": 8.9, "y": (a + b) / 2, "width": 1.5, "sill": 1.05, "paper": i == 1}])
    L.door("Door", "SM_Door_Lattice_80", .14, -11.84, 0, "S", 160, "DoubleHinged", wall=.09)
    L.door("Door", "SM_Door_Lattice_80", -2.19, -11.84, 0, "S", 160, "DoubleHinged", wall=.09)
    L.door("BackDoor", "SM_Door_Plank_80", 9.06, 11.88, 0, "N", 160, "DoubleHinged", wall=.24)
    L.door("InteriorDoor", "SM_Door_Plank_90", -6.1, 6.4, 0, "S", 180, "DoubleHinged", wall=.14)
    # Sliding leaves run 16 cm in front of the wall's middle plane, 1 cm clear of the door heads. Slide 1 parks south, -1 north.
    # Inn1 parks south because a gallery post stands on the wall line at y = 0.
    for y in (-1.4, 3.9):
        L.door("InteriorDoor", "SM_Door_Slide_160", 7.24, y, 0, "W", 160, "Sliding", 1)
    for y, s in ((3.6, -1), (-1.6, 1)):
        L.door("UpperDoor", "SM_Door_Slide_160", 7.24, y, Z2, "W", 160, "Sliding", s)
    for u in (2.5, 7.5, 12.5):
        L.door("UpperDoor", "SM_Door_Slide_160", 5.04, 6.2 - u, Z3, "W", 160, "Sliding", -1)
    L.hook("sign", 2.9, -12.3, 3.2, "S")
    gs = L.grade["S"]
    L.view("approach", (-9.5, -26, gs + 1.6), (.5, -8, 5.6), 68)
    L.view("threshold", (-2.6, -14.6, max(gs, -.6) + 1.6), (.2, -4, 2.0), 72)
    L.view("entry", (-2.4, -11.0, 1.6), (.6, 0, 2.6), 76)
    L.view("pit", (6.6, -5.6, 1.6), (-2.2, 2.4, 3.0), 82)
    L.view("gallery", (3.4, -5.6, Z2 + 1.65), (-3.6, 3.6, Z2 - .5), 84)
    L.view("upper", (2.4, 3.2, Z3 + 1.6), (-6.5, -7.6, Z3 + 1.5), 80)
    L.view("attic", (-2.0, -1.0, Z3 + 1.6), (-9, -1.3, Z3 + 4.8), 84)
    L.view("kitchen", (6.8, 7.2, 1.6), (-4, 11, 1.4), 78)
    L.view("stair", (11.2, -4.6, 1.6), (8.4, -10.0, 2.0), 80)
    L.view("oblique", (-29, -25, 17), (0, -1, 6.2), 52)
    L.view("back", (24, 22, 15), (0, 2, 5), 55)
