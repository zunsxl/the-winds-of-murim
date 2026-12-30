"""D3-02 Port Guildhall. Two pale stepped gables hold a low gate range. Behind it a cinnabar inner gate controls the second court,
and the taller hall across the court carries the council room upstairs. Roofs step gate, wings, hall.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import kit
from tools.shuangjin.arch.landmarks.base import Landmark
from tools.shuangjin.arch.landmarks.teahouse import slope_rail

IN = (.05, .05, 0, 1)
DRY = (.09, .04, 0, 1)
Z2, HALL, WING, GATE = 4.6, 8.75, 4.95, 3.28
CY0, CY1 = -4.2, 1.2          # the court, south and north edge
NX = (-14.8, -10.2, -6, -2, 2, 6, 10.2, 14.8)


def build() -> Landmark:
    L = Landmark("D3-02", "PortGuildhall")
    L.trade = "Guild council"
    m, n, f, t = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures"), L.mesh("Roof")
    g = L.grade["S"]
    hall = roofs.Roof(-15, 15, CY1, 9, HALL, form="halfhip", axis="x", over={"S": 1.35, "N": 1.2, "E": 1.0, "W": 1.35}, pitch=32, curve=.4, lift=.4, sag=.05, tiers=2, ridge_kind="owl", ridge_h=.5,
                      exposed=True, age=.25, moss=.35, seed="D3-02h")
    gate = roofs.Roof(-5.8, 5.8, -9, CY0, GATE, form="gable", axis="x", over={"S": 1.1, "N": .75, "E": 0, "W": 0}, pitch=24, curve=.3, lift=.0, sag=.03, row=.32, course=.4, tiers=2, ridge_kind="cap",
                      ridge_h=.22, exposed=True, age=.35, moss=.45, seed="D3-02g", verge={"E": "flush", "W": "flush"})
    ww = roofs.Roof(-15, -5.8, -8.7, CY1, WING, form="gable", axis="y", over={"W": 1.15, "E": .5, "S": 0, "N": 0}, pitch=26, curve=.3, lift=.03, sag=.05, row=.32, course=.4, ridge_kind="cap", exposed=True, age=.4, moss=.5, seed="D3-02w",
                    verge={"S": "flush", "N": "flush"})
    we = roofs.Roof(5.8, 15, -8.7, CY1, WING, form="gable", axis="y", over={"E": .9, "W": .5, "S": 0, "N": 0}, pitch=26, curve=.3, lift=.03, sag=.05, row=.32, course=.4, ridge_kind="cap", exposed=True, age=.5, moss=.5, seed="D3-02e",
                    verge={"S": "flush", "N": "flush"})
    waist = roofs.Skirt(-5.8, 5.8, CY1, 9, Z2 + .1, sides="S", depth=1.15, pitch=24, tiers=2, row=.32, course=.4, age=.3, moss=.4, seed="D3-02s")
    hall.build(t), gate.build(m), ww.build(m), we.build(m), waist.build(m)
    kit.close_gables(t, hall, "planks", "planks", -.1)
    U = lambda r_, x, y: float(r_.under(x, y))
    L.roofs += [(hall, -16.2, 15.9, 0, 10.1), (gate, -5.6, 5.6, -10, -3.6), (ww, -16, -5.4, -8.4, -.3), (we, 5.4, 15.8, -8.4, -.3), (waist, -5.6, 5.6, .1, 1.0)]

    # -- plinth and steps
    low = min(g, L.low) - .4
    for a, b, sk in (((-15, -9), (15, -9), [(12.6, 17.4, 9)]), ((15, -9), (15, 9), []), ((15, 9), (-15, 9), []), ((-15, 9), (-15, -9), [])):
        kit.stone_run(m, a, b, low, -.18, .5, .3, color=(.12, .02, .15, 0), skip=sk, lengths=(.9, 1.5))
        kit.stone_run(m, a, b, -.18, 0, .62, .18, "Stone_Pale", color=(.15, .15, .1, .1), skip=sk, lengths=(1.3, 2.1), out=.09, core=False, bevel=.03)
    kit.stone_steps(m, (0, -8.98 - 3 * .36, g), (0, 1), 4.4, 4, -g / 4, .36, base=low - g, cheeks=.4, color=(.1, .3, .08, 0))
    L.steps = {"side": "S", "rect": [-2.6, 9, 2.6, 10.1]}

    # -- floors: stone where the public walks, boards in the rooms, court sunk one step with a gutter round it
    court = (-4.7, 4.7, CY0 + 1.0, CY1 - 1.2)
    kit.flags(n, -5.7, 5.7, -8.85, CY1 - .0, 0, "Stone_Paver", color=(.08, .15, 0, .9), size=(.8, 1.3), row=.72, holes=[court])
    kit.flags(n, *court, -.16, "Stone_Ashlar", color=(.15, .1, .15, 0), size=(.9, 1.5), row=.8)
    for a, b in (((court[0], court[2]), (court[0], court[3])), ((court[1], court[3]), (court[1], court[2])), ((court[0], court[3]), (court[1], court[3])), ((court[1], court[2]), (court[0], court[2]))):
        kit.stone_run(n, a, b, -.3, .01, .34, .32, "Stone_Pale", out=0, core=False, hull=False, color=(.15, .35, .1, .2), lengths=(1.0, 1.6), bevel=.03)
    kit.planks(n, -14.75, -5.75, -8.7, CY1, 0, "y", "Timber_Worn", .27, color=IN), kit.planks(n, 5.75, 14.75, -8.7, CY1, 0, "y", "Timber_Worn", .27, color=IN)
    kit.planks(n, -14.75, 14.75, CY1, 8.75, 0, "x", "Timber_Worn", .29, color=IN)
    n.box((0, 0, -.42), (29.2, 17.4, .24), "Earth", 0, 0, (.5, 0, 0, 1))
    well = (10.35, 14.75, 3.2, 8.75)
    kit.storey_floor(n, -14.75, 14.75, CY1 + .1, 8.75, Z2, [well], "x", color=IN, jh=.24)

    # -- the two pale street gables with stepped, tiled parapets
    for sx, rf in ((-1, ww), (1, we)):
        cx = sx * 10.4
        top = lambda u, rf=rf, cx=cx: U(rf, cx - 4.55 + u, -8.6) + .25
        ops = [(3.7, 5.4, 1.5, 2.9, "steps")] if sx < 0 else [(2.2, 3.4, 1.6, 2.8, "bars"), (5.7, 6.9, 1.6, 2.8, "bars")]
        kit.solid_bay(m, (cx - 4.55, -8.84), (cx + 4.55, -8.84), 0, 9, ops, t=.32, top=top, peaks=(4.55,), color=(.05, .08, .05, 0), cell=.4, dado=None)
        stepped(m, rf, cx)
        m.box((cx, -9.02, .42), (9.04, .06, .84), "Brick_Grey", 0, .01, (.25, .1, .15, 0), (0, 0, 1))
        m.box((cx, -9.03, .87), (9.1, .1, .07), "Stone_Pale", 0, .015, (.2, .1, .15, 0))

    # -- gate range: outer line of dark timber, a deep threshold, lodge and clerk either side
    gz = kit.seat(gate, 0, -8.7, "S", 1)
    for x in (-5.6, -1.75, 1.75, 5.6):
        jn.column(m, x, -8.7, 0, gz, r=.21, shoe="drum"), jn.bracket(m, x, -8.7, gz, 0, level=1)
        jn.column(m, x, CY0, 0, kit.seat(gate, x, CY0, "N", 1), r=.2, shoe="drum") if abs(x) > 2 else None
    kit.rail_line(m, (-5.7, -8.7), (5.7, -8.7), gz - .14, .2, .28, color=(.12, .04, 0, .8)), kit.frieze(m, gate, (-5.7, -8.7), (5.7, -8.7), gz)
    kit.screen_bay(m, (-5.4, -8.7), (-1.96, -8.7), 0, gz - .28, 4, .95, 2.5, "steps", transom=0, shelter=.7, upper="Timber_Dark"), kit.screen_bay(m, (1.96, -8.7), (5.4, -8.7), 0, gz - .28, 4, .95, 2.5, "steps", opened=(-2,), transom=0, shelter=.7, upper="Timber_Dark")
    for sx in (-1, 1):
        m.box((sx * 1.42, -8.7, 1.28), (.34, .22, 2.56), "Timber_Dark", 0, .015, (.12, .4, 0, .7)), m.hull_box((sx * 1.44, -8.7, 1.28), (.38, .22, 2.56))
        m.lathe([(.3, 0), (.32, .08), (.24, .14), (.27, .2), (.3, .42), (.24, .62), (.12, .68), (0, .69)], (sx * 1.62, -9.0, 0), "Stone_Pale", 20, (.12, .3, .1, .2)), m.hull_box((sx * 1.62, -9.0, .35), (.55, .55, .7))
    m.box((0, -8.7, 2.66), (3.4, .26, .2), "Timber_Dark", 0, .016, (.1, .05, 0, .7)), m.box((0, -8.7, -.06), (2.5, .2, .14), "Timber_Dark", 0, .02, (.1, .95, 0, .7))
    kit.stops(m, lambda u, z, q: (u, -8.7 - q, z), 2.4, .22, 0, 2.56, color=(.12, .4, 0, .7))
    for sx in (-1, 1):
        a, b = ((-2.0, -8.5), (-2.0, CY0 - .2)) if sx < 0 else ((2.0, CY0 - .2), (2.0, -8.5))
        kit.solid_bay(n, b if sx > 0 else a, a if sx > 0 else b, 0, 9, [(1.0, 2.7, 0, 2.52, "open"), (3.1, 3.9, 1.05, 2.2, "open")], t=.14, color=IN, dado=.8, top=lambda u, s=sx: U(gate, 2.0, (-8.5 + u)) - .03, peaks=(1.9,), in_color=IN)
        kit.solid_bay(n, (sx * 5.7, -8.5) if sx < 0 else (sx * 5.7, CY0), (sx * 5.7, CY0) if sx < 0 else (sx * 5.7, -8.5), 0, WING - .2, [(1.6, 3.3, 0, 2.52, "leaf")], t=.18, color=IN)
        # lodge walls toward the court
        a, b = (5.4, 2.25) if sx > 0 else (-2.25, -5.4)
        kit.solid_bay(n, (a, CY0), (b, CY0), 0, gz - .15, [(1.0, 2.2, 1.1, 2.2, "grid")], t=.16, color=(.06, .06, 0, .8))
    for x in (-2.0, 2.0):
        n.beam((x, -8.7, gz - .16), (x, CY0, gz - .16), .22, .28, "Timber_Dark", .016, DRY)
    kit.rail_line(m, (5.7, CY0), (-5.7, CY0), gz - .14, .2, .28, color=(.1, .04, 0, .8)), kit.frieze(m, gate, (5.7, CY0), (-5.7, CY0), gz)
    inner_gate(m, f)

    # -- hall across the court
    zS, zN, zE = kit.seat(hall, 0, CY1 + .12, "S"), kit.seat(hall, 0, 8.84, "N"), kit.seat(hall, 14.8, 5, "E")
    yS = CY1 + .12
    for x in NX:
        c = min(zS, zE) if abs(x) > 14 else zS
        jn.column(m, x, yS, 0, c, r=.23, shoe="drum"), jn.bracket(m, x, yS, c, 0, level=2)
        c = min(zN, zE) if abs(x) > 14 else zN
        kit.square_post(m, x, 8.84, 0, c, .32, shoe=.24, color=(.12, .06, 0, .4)), jn.bracket(m, x, 8.84, c, 180, level=2)
        if x < 14:
            q = (x + NX[NX.index(x) + 1]) / 2
            jn.bracket(m, q, yS, zS, 0, level=2), jn.bracket(m, q, 8.84, zN, 180, level=2)
    for sx in (-1, 1):
        kit.square_post(m, sx * 14.82, 5.0, 0, zE, .32, shoe=.24, color=(.12, .06, 0, .3)), jn.bracket(m, sx * 14.82, 5.0, zE, 90 * sx, level=2)
    for a, b, z in (((-14.9, yS), (14.9, yS), zS), ((14.84, CY1 + .1), (14.84, 8.9), zE), ((14.9, 8.86), (-14.9, 8.86), zN), ((-14.84, 8.9), (-14.84, CY1 + .1), zE)):
        kit.rail_line(m, a, b, z - .17, .24, .34, color=(.1, .03, 0, .8)), kit.frieze(m, hall, a, b, z)
    for i, (a, b) in enumerate(zip(NX, NX[1:])):
        a_, b_ = a + .22, b - .22
        w = b_ - a_
        if i in (2, 4):     # open to the court on folding screens
            kit.screen_bay(m, (a_, yS), (b_, yS), 0, Z2 - .3, 4, 0, 2.75, "lantern", opened=(-2, -3) if i == 2 else (-2, -3, -4), transom=.6, upper="Timber_Dark", shelter=.9)
        elif i == 3:
            m.box((0, yS, 2.85), (w, .22, .24), "Timber_Dark", 0, .016, (.1, .1, 0, .9))
            for q in range(4):
                jn.lattice(m, a_ + (q + .5) * w / 4, yS, 2.98, w / 4 - .004, .9, 0, "lantern", True, sheet_tone=(.4, 0.0))
            kit.wall(m, (a_, yS), (b_, yS), 3.88, Z2 - .3, .1, "Timber_Dark", "Timber_Dark", color=DRY, in_color=DRY, hull=False)
        else:
            kit.solid_bay(m, (a_, yS), (b_, yS), 0, Z2, [(1.0, 2.7, 0, 2.52, "open")] if i in (0, 6) else [(1.0, 2.7, 0, 2.52, "open")], t=.2, color=(.05, .05, 0, .9), in_color=IN)
        if 2 <= i <= 4:
            kit.screen_bay(m, (a_, yS), (b_, yS), Z2, zS - .32, 4, .85, 2.7, "ice", opened=((0,), (1, 2), (-4,))[i - 2], transom=.4, upper="Timber_Dark", shelter=.7)
        else:
            kit.solid_bay(m, (a_, yS), (b_, yS), Z2, zS - .32, [(w / 2 - .7, w / 2 + .7, Z2 + 2.05, Z2 + 2.95, "bars")] if i in (1, 5) else [], t=.18, color=(.05, .05, 0, .5))
        ops = [(w / 2 - .6, w / 2 + .8, 1.6, 2.7, "bars")] if i in (1, 3, 5) else [(w / 2 - .7, w / 2 + .9, 0, 2.52, "leaf")] if i == 0 else []
        kit.solid_bay(m, (b_ + .1, 8.86), (a_ - .1, 8.86), 0, Z2, ops, t=.24, color=(.05, .06, .05, .15), dado=None)
        ops = [(.5, 1.7, Z2 + 1.0, Z2 + 2.4, "grid"), (w - 1.7, w - .5, Z2 + 1.0, Z2 + 2.4, "grid")] if i in (2, 3, 4) else [(w / 2 - .6, w / 2 + .6, Z2 + 1.0, Z2 + 2.2, "shutter")] if i in (0, 1, 5) else []
        kit.solid_bay(m, (b_ + .1, 8.86), (a_ - .1, 8.86), Z2, zN - .32, ops, t=.2, color=(.05, .05, 0, .3))
    kit.rail_line(m, (14.9, 8.88), (-14.9, 8.88), Z2 - .1, .28, .3, color=(.12, .05, 0, .3))
    for sx in (-1, 1):
        for i, (y0, y1) in enumerate(((CY1 + .12, 4.92), (5.08, 8.76))):
            a, b = ((sx * 14.84, y0), (sx * 14.84, y1)) if sx > 0 else ((sx * 14.84, y1), (sx * 14.84, y0))
            kit.solid_bay(m, a, b, 0, Z2, [(1.1, 2.3, 1.6, 2.7, "bars")] if (i == 1) == (sx > 0) else [], t=.24, color=(.05, .08, .05, .1))
            kit.solid_bay(m, a, b, Z2, zE - .32, [(1.1, 2.3, Z2 + 1.0, Z2 + 2.2, "shutter")] if i == 1 or sx < 0 else [], t=.2, color=(.05, .06, 0, .3))
        kit.rail_line(m, (sx * 14.86, CY1) if sx > 0 else (sx * 14.86, 9), (sx * 14.86, 9) if sx > 0 else (sx * 14.86, CY1), Z2 - .1, .28, .3, color=(.12, .05, 0, .3))
    # Seat the upper ties on the column heads. They also carry the
    # suspended coffer above the council table.
    tie = Z2 + 3.48
    for x in (-10.2, -6, -2, 2, 6, 10.2):
        n.beam((x, yS, Z2 - .5), (x, 8.8, Z2 - .5), .28, .42, "Timber_Dark", .02, DRY)
        for y, yw in ((yS + .22, 180), (8.68, 0)):
            jn.corbel(n, x, y, Z2 - .71, yw, reach=.7, drop=.5)
        for y, seat in ((yS, zS), (8.84, zN)):
            n.beam((x, y, seat - .03), (x, y, tie - .13), .22, .26, "Timber_Dark", .014, DRY, up=(0, 1, 0))
        kit.truss(n, hall, x, yS, 8.8, tie, "x", .28, .4, .06, levels=(.55,), half=3.85, centre=5.1)
    for y in (3.1, 5.1, 7.1):
        n.beam((-10.2, y, U(hall, 0, y) - .4), (10.2, y, U(hall, 0, y) - .4), .11, .2, "Timber_Dark", .01, DRY)

    # -- wings: side walls, court galleries
    for sx, rf in ((-1, ww), (1, we)):
        X = sx * 14.86
        a, b = ((X, -8.7), (X, CY1)) if sx > 0 else ((X, CY1), (X, -8.7))
        kit.solid_bay(m, a, b, 0, U(rf, X, -4) - .02, [(1.8, 3.0, 1.5, 2.7, "bars"), (6.2, 7.4, 1.5, 2.7, "shutter")], t=.26, color=(.05, .08, .05, .1), dado=None)
        for y in (-5.4, -2.1):
            kit.square_post(m, X, y, 0, U(rf, X, y) - .03, .3, shoe=.24, color=(.14, .06, 0, .2))
        xi = sx * 5.72
        zi = U(rf, xi, -1.5)
        for y in (-3.9, -1.5):
            jn.column(m, xi, y, 0, zi - .42, r=.19, shoe="drum"), jn.bracket(m, xi, y, zi - .42, -90 * sx, level=1)
        a, b = ((xi, CY1 - .1), (xi, -3.7)) if sx > 0 else ((xi, -3.7), (xi, CY1 - .1))
        kit.screen_bay(m, a, b, 0, zi - .02, 6, 0, 2.7, "steps", opened=(-3, -4) if sx < 0 else (-4, -5), transom=.7, upper="Timber_Dark", shelter=.9)
        for y in (-5.0, -1.7):
            kit.truss(n, rf, y, sx * 5.8 if sx > 0 else -14.8, 14.8 if sx > 0 else -5.8, WING - .55, "y", .24, .34, .05, levels=(.5,), half=4.4, centre=sx * 10.4)
        # north end of each wing closes against the hall wall above the hall's ground storey
    kit.solid_bay(n, (-14.7, -3.4), (-5.9, -3.4), 0, 9, [(6.4, 8.1, 0, 2.52, "leaf")], t=.14, color=IN, top=lambda u: U(ww, -14.7 + u, -3.4) - .03, peaks=(4.3,))
    kit.solid_bay(n, (5.9, -3.4), (14.7, -3.4), 0, 9, [(.8, 2.5, 0, 2.52, "leaf")], t=.14, color=IN, top=lambda u: U(we, 5.9 + u, -3.4) - .03, peaks=(4.5,))

    # -- hall partitions and stair
    kit.solid_bay(n, (-6, 8.7), (-6, yS + .2), 0, Z2 - .7, [(3.6, 5.3, 0, 2.52, "leafback")], t=.14, color=IN, dado=.85)
    kit.solid_bay(n, (6, yS + .2), (6, 8.7), 0, Z2 - .7, [(.2, 2.0, 0, 2.52, "open")], t=.14, color=IN, dado=.85)
    kit.solid_bay(n, (10.2, 3.2), (10.2, 8.7), 0, Z2 - .3, [], t=.14, color=IN)
    rise, going = Z2 / 26, .27
    jn.stair(n, 11.42, 3.25, 0, Z2 / 2, 0, w=2.0, going=going, rise=rise)
    yl = 3.25 + 12 * going
    kit.planks(n, 10.35, 14.7, yl - .02, 8.72, Z2 / 2, "x", "Timber_Worn", .26, color=(.05, .4, 0, 1)), n.box((12.5, (yl + 8.72) / 2, Z2 / 2 - .14), (4.3, 8.6 - yl, .16), "Timber_Dark", 0, .01, DRY)
    jn.stair(n, 13.65, yl, Z2 / 2, Z2, 180, w=2.0, going=(yl - well[2]) / 12, rise=rise)
    for y, z1 in ((3.2, Z2 + 1.05), (yl + .05, Z2 / 2 + 1.05)):
        n.box((12.54, y, z1 / 2), (.17, .17, z1), "Timber_Dark", 0, .014, (.08, .45, 0, 1))
    slope_rail(n, (12.5, 3.25, 0), (12.5, yl, Z2 / 2 - rise)), slope_rail(n, (12.58, yl, Z2 / 2), (12.58, well[2], Z2 - rise))
    jn.balustrade(n, (10.4, 3.15, Z2), (12.5, 3.15, Z2), h=1.0)
    # council room: cinnabar stays out. Quiet boards, a coffer over the table, dais at the west end
    kit.solid_bay(n, (-6, 8.7), (-6, yS + .2), Z2, 20, [(3.0, 4.7, Z2, Z2 + 2.52, "leafback")], t=.14, color=IN, top=lambda u: U(hall, -6, 8.7 - u) - .03, peaks=(3.6,), hull=True)
    kit.screen_bay(n, (6, yS + .3), (6, 8.6), Z2, 20, 8, .85, 2.75, "ice", True, walk=(3, 5), transom=.45, upper="Plaster_Lime", top=lambda u: U(hall, 6, yS + .3 + u) - .03)
    kit.solid_bay(n, (10.2, 3.2), (10.2, 8.7), Z2, 20, [], t=.14, color=IN, top=lambda u: U(hall, 10.2, 3.2 + u) - .03, peaks=(1.9,))
    # The dais stands 1.1 m off the west wall and short of the side walls, so that a carrier can pass behind the screen from the master's door
    f.box((-3.8, 5.0, Z2 + .1), (1.9, 4.4, .2), "Timber_Dark", 0, .02, IN)
    f.hull_box((-3.8, 5.0, Z2 + .1175), (1.9, 4.4, .235))
    kit.planks(f, -4.72, -2.88, 2.85, 7.15, Z2 + .235, "y", "Timber_Worn", .26, .035, color=(.04, .35, 0, 1), hull=False)
    kit.platform_steps(f, (-2.85, 5.0, Z2 + .235), 1, 4.4, .235)
    coffer(n, hall)
    n.beam((1, 5, Z2 + 3.4), (1, 5, Z2 + 3.82), .055, .055, "Timber_Dark", .006, DRY, up=(0, 1, 0))
    council_screen(f)

    # -- lamps
    for x in (-2.55, 2.55):
        m.beam((x, -8.75, 2.98), (x, -9.5, 2.98), .08, .11, "Timber_Dark", .01, (.12, 0, 0, .5))
        p = kit.lantern(m, (x, -9.38, 2.93), .2, .42, "Paper_Lantern", 12, .14)
        L.light("Threshold", *p, 700 if x < 0 else 500, 700, 2350, False, 14)
    p = kit.lantern(f, (0, CY0 - .9, 3.6), .2, .42, "Paper_Lantern", 12, .44)
    L.light("Threshold", *p, 850, 700, 2250, True, 14)
    p = kit.lantern(f, (1.0, 5.0, Z2 + 3.4), .28, .56, "Paper_Lantern", 14, .5)
    L.light("Room", *p, 1100, 900, 2400, False, 18)

    # The rear service door meets the north lane at the lip of the pale cap.
    north = L.grade["N"]
    kit.stone_steps(m, (-12.5, 9.09 + 3 * .34, north), (0, -1), 2.2, 4, -north / 4, .34, base=-.4, cheeks=0)

    dry = [(-16.3, 16.0, -.2, 10.2, hall.eave_z), (-5.8, 5.8, -10.1, -3.5, gate.eave_z), (-16.1, -5.3, -8.8, 1.3, ww.eave_z), (5.3, 15.9, -8.8, 1.3, we.eave_z), (-5.8, 5.8, .05, 1.4, waist.eave_z)]
    ways = [([(0, -9, 0), (0, -4.2, 0), (0, 5, 0)], 2.4), ([(0, 2.6, 0), (8, 2.4, 0), (11.4, 3.2, 0)], 1.8), ([(13.6, 3.2, Z2), (8, 2.6, Z2), (4, 5, Z2), (-3, 5, Z2)], 1.7), ([(-5, -3.6, 0), (-5, .8, 0)], 1.2), ([(5, -3.6, 0), (5, .8, 0)], 1.2)]
    kit.finish(m, dry, base=g, seed=41, damp=.4, moss=.45, age=1.0, loss=.5, traffic=ways[:1])
    kit.finish(t, dry, base=-9, seed=42)
    kit.finish(n, dry + [(-14.9, -5.7, -8.9, 9, 9), (5.7, 14.9, -8.9, 9, 9), (-6, 6, 1.0, 9, 12), (-6, 6, -9, -4.0, 9)], base=-.2, seed=43, traffic=ways, age=.7)
    kit.finish(f, [(-20, 20, 1, 20, 20), (-6, 6, -9.5, -3.6, 6)], base=-6, seed=44)

    W = "window"
    dN = lambda x, y, side, w=1.7, kind="door": {"kind": kind, "side": side, "x": x, "y": y, "width": w}
    L.room("Gate", 0, 0, 3.2, (-1.9, 1.9, -8.5, -4.4), "hall", [dN(0, -8.5, "S", 2.4), dN(0, -4.4, "N", 2.4), dN(-1.9, -6.65, "W", 1.7, "open"), dN(1.9, -6.65, "E", 1.7, "open")], True, keep=[(-1.9, 1.9, -8.5, -4.4)])
    L.room("Lodge", 0, 0, 3.2, (-5.6, -2.1, -8.5, -4.4), "watch", [dN(-2.1, -6.65, "E", 1.7, "open"), dN(-5.6, -6.05, "W"), {"kind": W, "side": "S", "x": -3.7, "y": -8.5, "width": 3.3, "sill": .95, "paper": True}, {"kind": W, "side": "N", "x": -3.85, "y": -4.4, "width": 1.2, "sill": 1.1}], True)
    L.room("Clerk", 0, 0, 3.2, (2.1, 5.6, -8.5, -4.4), "office", [dN(2.1, -6.65, "W", 1.7, "open"), dN(5.6, -6.65, "E"), {"kind": W, "side": "S", "x": 3.7, "y": -8.5, "width": 3.3, "sill": .95, "paper": True}, {"kind": W, "side": "N", "x": 3.8, "y": -4.4, "width": 1.2, "sill": 1.1}], True)
    L.room("Court", 0, -.16, 9.0, (-4.7, 4.7, -3.2, 0), "porch", [dN(0, -3.2, "S", 2.4, "open"), dN(0, 0, "N", 11, "open")], True, keep=[(-1.4, 1.4, -4.2, 1.2)], note="Second court, open to the sky")
    L.room("Exchange", 0, 0, 3.85, (-5.9, 5.9, 1.5, 8.7), "hall", [dN(0, 1.5, "S", 8, "open"), dN(-5.9, 4.25, "W"), dN(5.9, 2.5, "E", 1.8, "open"), {"kind": W, "side": "N", "x": 0, "y": 8.7, "width": 1.4, "sill": 1.6}], True, keep=[(-1.3, 5.9, 1.5, 3.6)])
    L.room("StairFoot", 0, 0, 3.85, (6.1, 14.7, 1.5, 3.1), "stair", [dN(6.1, 2.5, "W", 1.8, "open"), dN(11.4, 3.1, "N", 2, "stair")], keep=[(6.1, 14.7, 1.5, 3.2)])
    L.room("Seals", 0, 0, 3.85, (6.1, 10.1, 3.3, 8.7), "office", [{"kind": W, "side": "N", "x": 8.1, "y": 8.7, "width": 1.4, "sill": 1.6}, dN(8, 3.3, "S", 3.6, "open")])
    L.room("Records", 0, 0, 3.85, (-14.7, -6.1, 1.5, 8.7), "office", [dN(-6.1, 4.25, "E"), dN(-12.5, 8.7, "N", 1.6), {"kind": W, "side": "N", "x": -8.1, "y": 8.7, "width": 1.4, "sill": 1.6}, dN(-12.8, 1.5, "S", 1.7, "open"), {"kind": W, "side": "W", "x": -14.7, "y": 3.1, "width": 1.2, "sill": 1.6}], True)
    L.room("Agents", 0, 0, 3.6, (-14.7, -5.9, -3.3, 1.2), "office", [dN(-5.9, -1.3, "E", 1.6), dN(-7.45, -3.3, "S"), dN(-12.8, 1.2, "N", 1.7, "open"), {"kind": W, "side": "W", "x": -14.7, "y": -1.2, "width": 1.2, "sill": 1.5}], True)
    L.room("Guests", 0, 0, 3.6, (-14.7, -5.9, -8.6, -3.5), "tea", [dN(-7.45, -3.5, "N"), dN(-5.9, -6.05, "E"), {"kind": W, "side": "S", "x": -10.4, "y": -8.6, "width": 1.7, "sill": 1.5, "paper": True}, {"kind": W, "side": "W", "x": -14.7, "y": -5.6, "width": 1.2, "sill": 1.5}], True)
    L.room("Pilots", 0, 0, 3.6, (5.9, 14.7, -3.3, 1.2), "office", [dN(5.9, -1.3, "W", 1.6), dN(7.55, -3.3, "S"), dN(12.0, 1.2, "N", 1.7, "open"), {"kind": W, "side": "E", "x": 14.7, "y": -1.9, "width": 1.2, "sill": 1.5}], True)
    L.room("Stewards", 0, 0, 3.6, (5.9, 14.7, -8.6, -3.5), "kitchen", [dN(7.55, -3.5, "N"), dN(5.9, -6.65, "W"), {"kind": W, "side": "S", "x": 8.65, "y": -8.6, "width": 1.2, "sill": 1.6}, {"kind": W, "side": "S", "x": 12.15, "y": -8.6, "width": 1.2, "sill": 1.6}, {"kind": W, "side": "E", "x": 14.7, "y": -6.3, "width": 1.2, "sill": 1.5}], True)
    L.room("Council", 1, Z2, 3.3, (-5.9, 5.9, 1.5, 8.7), "hall", [{"kind": W, "side": "S", "x": 0, "y": 1.5, "width": 11.4, "sill": .85, "paper": True}, {"kind": W, "side": "N", "x": 0, "y": 8.7, "width": 11.0, "sill": 1.0, "paper": True}, dN(5.9, 5.1, "E", 1.8), dN(-5.9, 4.85, "W")], True, keep=[(3.6, 5.9, 3.8, 6.2), (-5.9, -4.75, 1.5, 8.7), (-4.75, -2.5, 1.5, 2.75), (-4.75, -2.5, 7.25, 8.7)], dais=[-4.75, -7.2, -2.85, -2.8, .235])
    L.room("Ante", 1, Z2, 3.3, (6.1, 14.7, 1.5, 3.0), "gallery", [dN(13.6, 3.0, "N", 2, "stair"), dN(8, 3.0, "N", 3.8, "open")], True, keep=[(6.1, 14.7, 1.5, 3.0)])
    L.room("Cloaks", 1, Z2, 3.3, (6.1, 10.1, 3.2, 8.7), "store", [dN(6.1, 5.1, "W", 1.8), {"kind": W, "side": "N", "x": 8.1, "y": 8.7, "width": 1.2, "sill": 1.0}], keep=[(6.1, 8.2, 3.2, 6.2)])
    L.room("Master", 1, Z2, 3.3, (-14.7, -6.1, 1.5, 8.7), "office", [dN(-6.1, 4.85, "E"), {"kind": W, "side": "N", "x": -12.5, "y": 8.7, "width": 1.2, "sill": 1.0}, {"kind": W, "side": "N", "x": -8.1, "y": 8.7, "width": 1.2, "sill": 1.0}, {"kind": W, "side": "W", "x": -14.7, "y": 3.1, "width": 1.2, "sill": 1.0}, {"kind": W, "side": "W", "x": -14.7, "y": 7.0, "width": 1.2, "sill": 1.0}], True)
    L.door("Door", "SM_Door_Gate_120", 0, -8.7, .0, "S", 240, "DoubleHinged", wall=.15)
    L.door("InteriorDoor", "SM_Door_Gate_120", 0, CY0, 0, "S", 240, "CourtyardGate", wall=.13)
    L.door("BackDoor", "SM_Door_Plank_80", -12.5, 8.86, 0, "N", 160, "DoubleHinged", wall=.24)
    for x, y, s, t_ in ((-5.7, -6.05, "E", .18), (5.7, -6.65, "W", .18), (-6, 4.25, "E", .14), (-7.45, -3.4, "S", .14), (7.55, -3.4, "S", .14)):
        L.door("InteriorDoor", "SM_Door_Plank_80", x, y, 0, s, 160, "DoubleHinged", wall=t_)
    L.door("UpperDoor", "SM_Door_Lattice_80", -6, 4.85, Z2, "E", 160, "DoubleHinged", wall=.14)
    L.hook("sign", 0, -9.0, 3.05, "S")
    L.view("approach", (-9, -25, g + 1.6), (.5, -4, 4.4), 68)
    L.view("threshold", (-.9, -11.2, g + 1.75), (.2, -2, 1.9), 72)
    L.view("gatehall", (-1.2, -8.2, 1.6), (.4, 0, 1.9), 82)
    L.view("court", (-4.9, -3.6, 1.6), (2.0, 2.5, 3.0), 88, inside=False)
    L.view("back", (3.4, 3.6, 1.6), (-1.2, -5, 2.4), 84, inside=True)
    L.view("council", (5.0, 2.6, Z2 + 1.65), (-4.5, 5.6, Z2 + 1.6), 80)
    L.view("oblique", (-27, -29, 18), (0, -1, 3.6), 52)
    L.view("side", (30, 17, 12), (0, 1, 3.6), 52)
    return L


def stepped(m, rf, cx):
    """Three-tier parapet over a street gable, each tier a wall with its own tiled coping and upturned ends."""
    y, th = -8.84, .32
    under = lambda x: float(rf.top(x, -8.6))
    tiers = [(0.0, 1.35, under(cx) + .62), (1.35, 2.95, under(cx + 1.35) + .55), (2.95, 4.72, under(cx + 2.95) + .5)]
    for a, b, z in tiers:
        for sg in ((1,) if a == 0 else (-1, 1)):
            x0, x1 = (cx - b, cx + b) if a == 0 else sorted((cx + sg * a, cx + sg * b))
            lowz = min(under(min(max(x0, cx - 4.5), cx + 4.5)), under(min(max(x1, cx - 4.5), cx + 4.5))) - .1
            kit.wall(m, (x0, y), (x1, y), lowz, z, th, "Plaster_Lime", "Plaster_Lime", cell=.5, drip=-.5, color=(.1, .1, .08, 0), in_color=(.2, .1, .1, 0))
            m.box(((x0 + x1) / 2, y, z + .03), (x1 - x0 + .1, th + .14, .08), "Brick_Grey", 0, .012, (.2, .1, .1, 0)), m.box(((x0 + x1) / 2, y, z + .1), (x1 - x0 + .16, th + .24, .07), "Brick_Grey", 0, .012, (.2, .1, .1, 0))
            roofs.Roof(x0, x1, y - th / 2, y + th / 2, z + .2, form="gable", axis="x", over={"N": .24, "S": .24, "E": .13, "W": .13}, pitch=30, curve=.1, lift=.09, sag=0, row=.22, course=.24, tiers=1, ridge_kind="curl", ridge_h=.17,
                       exposed=False, age=.4, moss=.6, seed=f"cop{cx}{a}{sg}", verge={s: "plaster" for s in "EW"}).build(m)


def inner_gate(m, f):
    """The one cinnabar thing in the quarter: lacquered posts, brackets and grille, with a bar the porter can drop."""
    y, c = CY0, (.08, .15, 0, .9)
    for sx in (-1, 1):
        jn.column(m, sx * 1.75, y, 0, 3.0, r=.2, shoe="drum", mat="Lacquer_Cinnabar")
        m.box((sx * 1.39, y, 1.28), (.28, .2, 2.56), "Lacquer_Cinnabar", 0, .016, (.1, .4, 0, .9)), m.hull_box((sx * 1.43, y, 1.28), (.36, .2, 2.56))
        for dy in (-.32, .32):   # drum stones clamp the posts
            m.cylinder((sx * 1.75 - .12, y + dy * 1.3, .36), (sx * 1.75 + .12, y + dy * 1.3, .36), .3, None, 22, "Stone_Pale", True, (.12, .3, .05, .9))
            m.box((sx * 1.75, y + dy * 1.3, .07), (.34, .62, .16), "Stone_Pale", 0, .025, (.15, .2, .05, .9))
        m.hull_box((sx * 1.75, y, .35), (.34, 1.4, .7))
        jn.corbel(m, sx * 1.55, y, 2.95, -90 * sx, reach=.5, drop=.26)
        m.box((sx * 1.36, y - .16, 1.3), (.16, .14, .26), "Iron", 0, .012, (.3, .4, 0, 1))
    m.box((0, y, 2.66), (3.3, .22, .2), "Lacquer_Cinnabar", 0, .016, c), m.box((0, y, 3.02), (3.9, .24, .22), "Lacquer_Cinnabar", 0, .016, c)
    for q in range(6):
        jn.lattice(m, -1.32 + q * .528, y, 2.76, .52, .16, 0, "bars", False, mat="Lacquer_Cinnabar")
    m.box((0, y, -.056), (2.5, .18, .13), "Timber_Dark", 0, .02, (.1, .95, 0, 1))
    kit.stops(m, lambda u, z, q: (u, y - q, z), 2.4, .2, 0, 2.56, "Lacquer_Cinnabar", color=(.1, .4, 0, .9))
    for x in (-1.0, 0, 1.0):
        jn.bracket(m, x, y, 3.13, 0, level=1, scale=.62, cinnabar=True)
    f.beam((1.62, y - .95, .04), (1.72, y - .24, 2.4), .1, .12, "Timber_Dark", .012, (.1, .7, 0, 1))


def coffer(m, hall):
    """Suspended lattice ceiling over the council table, open round its edge so the trusses still read."""
    x0, x1, y0, y1, z = -3.4, 3.4, 2.9, 7.1, Z2 + 3.72
    for i in range(9):
        x = x0 + (x1 - x0) * i / 8
        m.beam((x, y0, z), (x, y1, z), .07, .16, "Timber_Dark", .01, DRY)
    for j in range(6):
        y = y0 + (y1 - y0) * j / 5
        m.beam((x0, y, z), (x1, y, z), .07, .16, "Timber_Dark", .01, DRY)
    m.box(((x0 + x1) / 2, (y0 + y1) / 2, z + .1), (x1 - x0, y1 - y0, .03), "Timber_Worn", 0, 0, (.1, 0, 0, 1))


def council_screen(m):
    """Chart screen behind the dais: a framed inlay of the two crossings, seen from above."""
    x, z0 = -4.62, Z2 + .24
    m.hull_box((x, 5.0, z0 + 1.18), (.1, 4.1, 2.32))
    for y in (3.0, 4.35, 5.65, 7.0):
        m.box((x, y, z0 + 1.15), (.09, .1, 2.3), "Timber_Lacquer", 0, .012, DRY)
    for z in (.08, 2.28):
        m.beam((x, 2.95, z0 + z), (x, 7.05, z0 + z), .1, .12, "Timber_Lacquer", .012, DRY)
    m.box((x - .02, 5.0, z0 + 1.18), (.03, 3.95, 2.1), "Paper_Plain", 0, 0, (.15, .1, 0, 1))
    line = lambda pts, w: m.sweep([(-w, -.003), (w, -.003), (w, .003), (-w, .003)], [(x + .004, y, z0 + z) for y, z in pts], "Ink_Black", up=(1, 0, 0), color=DRY)
    line([(3.1, 1.75), (3.7, 1.8), (4.4, 1.62), (5.0, 1.7), (5.7, 1.5), (6.1, 1.1), (6.0, .75), (5.4, .55), (4.6, .62), (3.8, .5), (3.1, .55)], .016)
    line([(3.5, 1.25), (3.9, 1.48), (4.6, 1.42), (5.2, 1.4), (5.6, 1.15), (5.3, .85), (4.6, .85), (3.9, .82), (3.5, 1.02), (3.5, 1.25)], .013)
    line([(4.9, 1.4), (5.05, 1.72)], .02), line([(4.75, .85), (4.72, .6)], .02)
