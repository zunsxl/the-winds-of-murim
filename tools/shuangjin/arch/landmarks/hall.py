"""D4-02 Martial Hall. Six 4 m bays facing west, 2 m veranda inside the depth, 12 x 16 m training room, two 4 m end strips.

The middle veranda column is carried as a hanging post on a deep double architrave, so the 2.4 m opening, the steps and the
walk along S259 stay clear while the roof keeps all six bays.
"""
from __future__ import annotations

import math
from functools import partial

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import hall_craft, kit
from tools.shuangjin.arch.landmarks.base import Landmark

DRY = (.1, .05, 0, 1)
PLATE = 4.12
CLEAR = 3.4
HIGH = 2.12     # sill of the clerestory under the east eave
X = -6.72       # line of the veranda posts


def build() -> Landmark:
    L = Landmark("D4-02", "MartialHall")
    L.trade = "Martial school"
    m, n, f = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures")
    g = L.grade
    foot = {"W": min(-.9, g["W"]), "E": g["E"] - .35, "N": min(g["N"], -.2) - .35, "S": min(g["S"], -.2) - .35}
    roof = roofs.Roof(-7, 7, -12, 12, PLATE, form="halfhip", axis="y", over={"W": 1.5, "E": 1.1, "N": 1.2, "S": 1.2}, pitch=31, curve=.38, lift=.42, sag=.05,
                      tiers=2, ridge_kind="owl", exposed=True, age=.35, moss=.45, seed="D4-02")
    roof.build(m)
    kit.vent_gables(m, roof)

    L.roofs.append((roof, -8.3, 7.9, -13, 13))
    _plinth(L, m, foot)
    _floors(n)
    top = kit.seat(roof, X, 0, "W")
    _veranda(m, roof, top)
    _west_wall(n, roof)
    _outer_walls(m, n, roof)
    _end_strips(n)
    _roof_frame(n, roof)
    _fixtures(L, f)
    _dress(m, n, f, top, foot)
    _records(L)
    return L


def _plinth(L, m, foot):
    """Kerbs, drip stones and the front flight."""
    kit.stone_run(m, (-7, 12), (-7, -12), foot["W"] - .3, -.14, .45, .3, skip=[(8.05, 15.95, 9)], color=(.15, .05, .2, 0))
    kit.stone_run(m, (-7, -12), (7, -12), foot["S"], -.02, .4, .32, color=(.2, 0, .3, 0))
    kit.stone_run(m, (7, 12), (-7, 12), foot["N"], -.02, .4, .32, color=(.2, 0, .3, 0))
    kit.stone_run(m, (7, -12), (7, 12), min(foot["E"], -.4), -.02, .4, .32, color=(.2, 0, .3, 0))
    y = -12.06
    while y < 12.05:   # kerb stones the rain drips past
        w = min(m.rng.uniform(1.3, 2.2), 12.06 - y)
        if 12.06 - y - w < .7:
            w = 12.06 - y
        worn = .55 if abs(y + w / 2) < 2.6 else .15
        block = partial(hall_craft.ashlar, m) if abs(y + w / 2) < 4.8 else m.box
        block((-6.8, y + w / 2, -.08 + m.rng.uniform(-.003, .003)), (.56, w - .006, .16), "Stone_Step", 0, .022, (.1, worn, .05, .5))
        y += w
    m.hull_box((-6.8, 0, -.45), (.5, 24, .9))
    kit.stone_steps(m, (-9, 0, -.9), (1, 0), 8.0, 6, .15, .4, base=foot["W"] - 1.1 - .2, cheeks=.42, color=(.12, .1, .1, 0),
                    block=partial(hall_craft.ashlar, m))
    L.steps = {"side": "W", "rect": [-9, -4.5, -7, 4.5]}


def _floors(n):
    """Boards of the veranda, the training room and both strips."""
    kit.planks(n, -6.54, -5.12, -11.76, 11.76, 0, "y", "Timber_Worn", .28, color=(.05, .18, 0, 1), length=4.0)
    kit.planks(n, -4.9, 6.76, -7.9, 7.9, 0, "y", "Timber_Worn", .3, color=(0, .4, 0, 1), length=4.0)
    kit.planks(n, -4.9, 6.76, 8.1, 11.76, 0, "x", "Timber_Worn", .24, color=(.06, .1, 0, 1))
    kit.planks(n, -4.9, 6.76, -11.76, -8.1, 0, "x", "Timber_Worn", .24, color=(.06, .1, 0, 1))
    n.box((.9, 0, -.12), (11.8, 23.6, .14), "Timber_Dark", 0, 0, (.5, 0, 0, 1))
    n.box((-5.015, 0, .0), (.27, 23.6, .10), "Timber_Dark", 0, .012, (.1, .5, 0, 1))     # sill ends at -4.88, clear of the sliding leaves


def _veranda(m, roof, top):
    """Seven stations of posts and brackets. The middle one hangs."""
    for i, yy in enumerate((-11.8, -8, -4, 4, 8, 11.8)):
        hall_craft.veranda_post(m, X, yy, top, .2)
        jn.bracket(m, X, yy, top, -90, level=2)
        if abs(yy) < 11:
            jn.beam(m, (X, yy, 3.02), (-5.0, yy, 3.02), .17, .26, tenon=.22)
            jn.corbel(m, X + .19, yy, 2.9, 90, reach=.45, drop=.4)
    kit.moonbeam(m, (X, -11.95, top - .2), (X, 11.95, top - .2), .22, .36, 0, color=(.12, .02, 0, .8), n=12)
    zp = float(roof.under(X - .68, 0)) - .1    # eave purlin on the outer bracket blocks
    m.cylinder((X - .68, -12.6, zp), (X - .68, 12.6, zp), .085, None, 12, "Timber_Dark", True, (.12, .02, 0, .8))
    m.beam((X, -11.9, top + .42), (X, 11.9, top + .42), .12, .18, "Timber_Dark", .01, (.12, 0, 0, .9))
    kit.moonbeam(m, (X, -4, top - .62), (X, 4, top - .62), .26, .44, .05, color=(.12, .02, 0, .8))
    for sg in (-1, 1):
        for a, b in ((4, 8), (8, 11.8)):
            m.beam((X, sg * a, 2.62), (X, sg * b, 2.62), .12, .16, "Timber_Dark", .01, (.12, 0, 0, .8))
            for q in range(1, 7):   # slender struts between architrave and rail
                yy = sg * (a + (b - a) * q / 7)
                m.beam((X, yy, 2.68), (X, yy, top - .36), .05, .06, "Timber_Dark", .006, (.12, 0, 0, .8))
        jn.corbel(m, X, sg * (4 - .19), top - .84, 180 if sg > 0 else 0, reach=.75, drop=.5)
    m.lathe([(0, top - .8), (.07, top - .785), (.13, top - .74), (.2, top - .68), (.21, top - .62), (.15, top - .57), (.18, top - .53), (.18, top)], (X, 0, 0), "Timber_Dark", 16, (.12, 0, 0, .8))
    jn.bracket(m, X, 0, top, -90, level=2)
    jn.beam(m, (X, 0, 3.02), (-5.0, 0, 3.02), .17, .26, tenon=0)


def _west_wall(n, roof):
    """Inner posts and the open wall between veranda and training room."""
    for yy in (-11.8, -8, -4, 4, 8, 11.8):
        hall_craft.veranda_post(n, -5, yy, float(roof.under(-5, yy)) - .1, .19)
    n.beam((-5, -11.8, 2.86), (-5, 11.8, 2.86), .24, .34, "Timber_Dark", .015, DRY)
    n.beam((-5, -11.8, 3.62), (-5, 11.8, 3.62), .2, .24, "Timber_Dark", .012, DRY)
    n.cylinder((-5, 0, 3.0), (-5, 0, float(roof.under(-5, 0)) - .1), .16, .15, 12, "Timber_Dark", False, DRY)
    for a, b in ((-11.8, -8), (-8, -4), (-4, 0), (0, 4), (4, 8), (8, 11.8)):
        k = 3
        for q in range(k):
            w = (b - a - .3) / k
            # The beams enclose z 3.03–3.50. Bury the 6 mm end bevels in
            # both beams, with a 2 mm lap between neighbouring stiles.
            jn.lattice(n, -5, a + .15 + (q + .5) * w, 3.023, w + .002, .484, -90, pattern="bars", paper=False)
    # centre: 2.4 m clear between jambs, tall screens either side
    for sg in (-1, 1):
        hall_craft.jamb(n, sg)
        n.hull_box((-5, sg * 1.29, 1.36), (.2, .18, 2.7)), n.hull_box((-5, sg * 2.6, 1.36), (.08, 2.46, 2.7))
        for q in range(3):
            w = (4 - .18 - hall_craft.JAMB) / 3
            jn.lattice(n, -5, sg * (hall_craft.JAMB + (q + .5) * w), .05, w + .003, 2.66, -90, pattern="grid", skirt=.85, retainers=True, sheet_tone=(.4, 0.0))
        # quiet plaster bays that take the staff racks
        a, b = sorted((sg * 4.19, sg * 7.81))
        kit.wall(n, (-5, b), (-5, a), .05, 2.7, .14, "Plaster_Lime", "Plaster_Lime", holes=[(.26, 3.36, 1.95, 2.6)], cell=.4, reveal="Timber_Dark", color=(.08, .1, 0, 1), in_color=(.0, .0, 0, 1))
        for q in range(3):
            jn.lattice(n, -5, (a + b) / 2 + (q - 1) * 1.034, 1.95, 1.036, .65, -90, pattern="bars", paper=False)
        for px in (-5.09, -4.91):
            n.beam((px, a, 1.9), (px, b, 1.9), .05, .1, "Timber_Dark", .008, (.12, .2, 0, 1))
        # Skirting on both faces. Only the veranda has a dado rail: indoors it ran through the hem of the dark robe on the pegs.
        for px, zz, h in ((-5.09, .12, .16), (-4.91, .12, .16), (-5.09, .92, .1)):
            n.beam((px, a, zz), (px, b, zz), .05, h, "Timber_Dark", .008, (.2, .15, 0, 1))
        a, b = sorted((sg * 8.19, sg * 11.61))
        kit.wall(n, (-5, b), (-5, a), .05, 2.7, .14, "Plaster_Lime", "Plaster_Lime", holes=[(1.0, 2.42, 1.25, 2.3)], cell=.4, reveal="Timber_Dark", color=(.08, .08, 0, 1), in_color=(.08, .05, 0, 1))
        jn.lattice(n, -5, (a + b) / 2, 1.25, 1.4, 1.05, -90, pattern="bars", paper=False)
        for px in (-5.09, -4.91):
            n.beam((px, a, .12), (px, b, .12), .05, .16, "Timber_Dark", .008, (.2, .15, 0, 1))
    n.box((-5, 0, 2.62), (.22, 2.4, .16), "Timber_Dark", 0, .01, DRY)


def _outer_walls(m, n, roof):
    """Plastered walls on the east, south and north with their half-buried frame."""
    tE = lambda u: float(roof.under(6.88, min(11.9, max(-11.9, u - 12)))) - .02
    winE = [(u - 1.55, u + 1.55, HIGH, HIGH + 1.42) for u in (6, 10, 14, 18)] + [(1.2, 3.0, HIGH, HIGH + 1.0), (21.0, 22.8, HIGH, HIGH + 1.0)]
    kit.wall(m, (6.88, -12), (6.88, 12), 0, 3.95, .24, "Plaster_Lime", "Plaster_Lime", winE, top=tE, cell=.45, reveal="Timber_Dark")
    for (p, q, a, b) in winE:
        jn.lattice(m, 6.9, (p + q) / 2 - 12, a, q - p, b - a, 90, pattern="bars", paper=False)
        kit.rail_line(m, (7.0, p - 12.15), (7.0, q - 11.85), a - .06, .16, .12, "Timber_Dark", (.15, 0, 0, .3))
        kit.rail_line(m, (7.0, p - 12.15), (7.0, q - 11.85), b + .06, .16, .12, "Timber_Dark", (.15, 0, 0, .3))
    for side, sg in (("S", -1), ("N", 1)):
        a, b = ((-5, -11.88), (7, -11.88)) if sg < 0 else ((7, 11.88), (-5, 11.88))
        tp = (lambda u: float(roof.under(-5 + u, -11.88)) - .02) if sg < 0 else (lambda u: float(roof.under(7 - u, 11.88)) - .02)
        win = [(3.6, 5.2, 1.3, 2.4)] if sg < 0 else [(6.6, 8.2, 1.3, 2.4)]
        if sg > 0:
            win.append((1.0, 2.2, 1.6, 2.4))
        kit.wall(m, a, b, 0, 3.9, .24, "Plaster_Lime", "Plaster_Lime", win, top=tp, cell=.45, reveal="Timber_Dark")
        for (p, q, c, d) in win:
            cx = -5 + (p + q) / 2 if sg < 0 else 7 - (p + q) / 2
            jn.lattice(m, cx, sg * 11.9, c, q - p, d - c, 0 if sg < 0 else 180, pattern="bars", paper=False)
            for zz in (c - .06, d + .06):
                m.beam((cx - (q - p) / 2 - .15, sg * 12.0, zz), (cx + (q - p) / 2 + .15, sg * 12.0, zz), .16, .12, "Timber_Dark", .01, (.15, 0, 0, .3))
    for yy in (-11.86, -8, -4, 0, 4, 8, 11.86):   # east frame, half buried
        kit.square_post(m, 6.86, yy, -.02, float(roof.under(6.86, yy)) - .05, .34, shoe=.2, color=(.15, .1, 0, .3))
        n.beam((6.76, yy, 3.62), (5.6, yy, 3.62), .2, .2, "Timber_Dark", .01, DRY)
        jn.corbel(n, 6.7, yy, 3.4, -90, reach=.7, drop=.55)
    for zz in (2.0, 3.7):
        kit.rail_line(m, (6.9, -11.8), (6.9, 11.8), zz if zz < 3 else 3.7, .24, .16, "Timber_Dark", (.15, 0, 0, .4), .04)
    for sg in (-1, 1):
        for xx in (-1.2, 2.9):
            kit.square_post(m, xx, sg * 11.86, -.02, float(roof.under(xx, sg * 11.86)) - .05, .3, shoe=.2, color=(.15, .1, 0, .3))
        m.beam((-5, sg * 11.93, 2.86), (6.8, sg * 11.93, 2.86), .24, .18, "Timber_Dark", .012, (.15, 0, 0, .4))
        # veranda returns: low rail, open above
        jn.balustrade(m, (-6.5, sg * 11.8, 0), (-5.2, sg * 11.8, 0), h=.8, pattern="bars")


def _end_strips(n):
    """Staff and robe rooms at the two ends."""
    for sg in (-1, 1):
        y0 = sg * 8
        a, b = ((-5, y0), (6.76, y0)) if sg > 0 else ((6.76, y0), (-5, y0))
        door = (2.1, 3.9) if sg > 0 else (11.76 - 3.9, 11.76 - 2.1)
        kit.wall(n, a, b, 0, 3.66, .16, "Plaster_Lime", "Plaster_Lime", [(*door, 0, 2.52)], cell=.45, reveal="Timber_Dark", color=(0, 0, 0, 1), in_color=(0, 0, 0, 1))
        n.beam((-4.9, y0, 3.74), (6.76, y0, 3.74), .24, .2, "Timber_Dark", .014, DRY)     # open above: the slatted gable lights the roof space
        for jx in (-2.99, -1.01):
            n.box((jx, y0, 1.3), (.18, .24, 2.6), "Timber_Dark", 0, .012, (.12, .4, 0, 1))
        n.box((-2, y0, 2.62), (2.34, .26, .2), "Timber_Dark", 0, .012, DRY)
        for zz, h in ((.095, .21), (.95, .09)):      # the skirting is let 1 cm into the floor
            for s2 in (-1, 1):
                for p, q in ((-4.8, -3.1), (-.9, 6.7)):
                    n.beam((p, y0 + s2 * .1, zz), (q, y0 + s2 * .1, zz), .05, h, "Timber_Dark", .008, (.2, .2, 0, 1))
        for xx in (-1.0, 2.9):
            n.box((xx + (.0), y0, 1.8), (.2, .22, 3.6), "Timber_Dark", 0, .015, DRY) if xx > 0 else None
        # cross partition: planks to the ceiling with a 1.6 m gap by the aisle
        lo, hi = sorted((sg * 8.1, sg * 11.76))
        gap = (lo + .1, lo + 1.75) if sg > 0 else (hi - 1.75, hi - .1)
        kit.wall(n, (2.9, lo), (2.9, hi), 0, 3.42, .1, "Timber_Worn", "Timber_Worn", [(gap[0] - lo, gap[1] - lo, 0, 2.52)], cell=.5, color=(.1, .1, 0, 1), in_color=(.1, .1, 0, 1))
        for yy in (gap[0] - .02, gap[1] + .02):
            n.box((2.9, yy, 1.72), (.18, .14, 3.4), "Timber_Dark", 0, .01, DRY)
        kit.joists(n, -4.9, 6.7, lo, hi, 3.62, "y", .9, .12, .2)
        kit.planks(n, -4.9, 6.76, lo, hi, 3.62, "x", "Timber_Dark", .3, .02, under=True, hull=False, color=(.2, 0, 0, 1))
        kit.planks(n, -4.9, 6.76, lo, hi, 3.7, "x", "Timber_Pale", .3, .03, hull=False, color=(.1, 0, 0, 1))


def _roof_frame(n, roof):
    """Trusses and purlins over the training room."""
    for yy in (-8 + .16, -4, 0, 4, 8 - .16):
        kit.truss(n, roof, yy, -5, 6.8, CLEAR + .23, "y", .3, .44, .06, centre=0, half=6.9)
    for xx in (-4.4, 0, 4.4):
        z = float(roof.under(xx, 0))
        n.beam((xx, -7.9, z - .62 if xx == 0 else z - .5), (xx, 7.9, z - .62 if xx == 0 else z - .5), .1, .2, "Timber_Dark", .01, DRY)


def _fixtures(L, f):
    """Dais, striking post, peg rails and lanterns."""
    f.box((6.0, 0, .09), (1.4, 4.4, .18), "Timber_Dark", 0, .02, (.1, .3, 0, 1))
    kit.planks(f, 5.32, 6.68, -2.16, 2.16, .215, "y", "Timber_Worn", .27, .035, color=(.05, .25, 0, 1), hull=False)
    f.hull_box((6.0, 0, .1075), (1.4, 4.4, .215))
    kit.platform_steps(f, (5.3, 0, .215), -1, 4.4, .215)
    for yy in (-2.05, 2.05):
        f.box((6.66, yy, 1.05), (.12, .12, 1.75), "Timber_Lacquer", 0, .012, (.1, .1, 0, 1))
    f.box((6.66, 0, 1.97), (.16, 4.5, .15), "Timber_Lacquer", 0, .015, DRY)
    f.box((6.68, 0, 1.1), (.05, 3.98, 1.62), "Paper_Plain", 0, 0, (.1, .02, 0, 1))
    motto(f)
    # striking post with three arms, wrapped where hands land
    px, py = 4.7, -5.9
    f.cylinder((px, py, -.02), (px, py, 1.62), .12, .1, 14, "Timber_Pale", True, (.15, .75, 0, 1), rings=4)
    f.cylinder((px, py, 0), (px, py, .08), .24, .2, 14, "Timber_Dark", True, (.2, .1, 0, 1))
    for zz, qq in ((1.34, 200), (1.34, 160), (1.0, 185), (.55, 178)):
        q = math.radians(qq)
        f.cylinder((px, py, zz), (px + .42 * math.cos(q), py + .42 * math.sin(q), zz + (.03 if zz > .6 else -.12)), .035, .024, 8, "Timber_Pale", True, (.15, .8, 0, 1))
    for k in range(7):
        q = [(px + .125 * math.cos(t), py + .125 * math.sin(t), 1.13 + k * .017) for t in np.linspace(0, 2 * math.pi, 13)]
        kit.rope(f, q, .009, n=5)
    f.hull_box((px, py, .8), (.28, .28, 1.6))
    for sg in (-1, 1):   # peg rails on the plaster backdrop, veranda and room side
        for px in (-5.13, -4.87):
            f.beam((px, sg * 4.45, 1.62), (px, sg * 7.55, 1.62), .035, .1, "Timber_Worn", .008, (.1, .4, 0, 1))
            for q in range(9):
                yy = sg * (4.65 + q * .34)
                d = -1 if px < -5 else 1
                f.cylinder((px, yy, 1.62), (px + d * .12, yy, 1.655), .013, .011, 7, "Timber_Pale", True, (.1, .7, 0, 1))
    # Rails tenon into the veranda crossbeams and the paired outer roof ties.
    # The cords start at the soffits. Light sits below each paper shade.
    f.beam((-5.75, -4, 2.94), (-5.75, 4, 2.94), .09, .12, "Timber_Dark", .01, DRY)
    for sg in (-1, 1):
        kit.lantern(f, (-5.75, sg * 1.75, 2.88), .17, .36, "Paper_Lantern", 10, .16)
        f.beam((3.4, sg * 4, 3.47), (3.4, sg * 7.84, 3.47), .1, .14, "Timber_Dark", .012, DRY)
        kit.lantern(f, (3.4, sg * 6.2, 3.4), .19, .4, "Paper_Lantern", 12, .45)
    # One over the front edge of the dais, on the middle tie. From the door it hangs clear above the calligraphy.
    p = kit.lantern(f, (5.15, 0, 3.46), .17, .36, "Paper_Lantern", 12, .42)
    L.light("Room", *p, 520, 750, 2300, True, 10)
    # A small one in the robe room, on the joists beside the way in, so that its floor and doorway read from the hall
    p = kit.lantern(f, (-1.0, -9.9, 3.46), .12, .25, "Paper_Lantern", 10, .72)
    L.light("Room", *p, 90, 420, 2100, True, 8)
    L.light("Threshold", -5.75, 1.75, 2.0, 900, 750, 2300, True, 14)
    L.light("Threshold", -5.75, -1.75, 2.0, 500, 600, 2300, True, 14)
    L.light("Room", 3.4, 6.2, 2.2, 420, 700, 2300, True, 10)
    L.light("Room", 3.4, -6.2, 2.1, 260, 800, 3100, True, 14)


def _dress(m, n, f, top, foot):
    """Last joinery, then weathering of the three meshes."""
    hall_craft.architrave(m, X, top)
    hall_craft.screens(n)
    dry = [(-8.5, 8.1, -13.2, 13.2, 3.9)]
    ways = [([(-9, 0, .0), (-5, 0, 0), (-1, 0, 0)], 2.6), ([(-1, 0, 0), (2, 3, 0), (3, -1, 0), (0, -4, 0), (-2, 1, 0), (2, 0, 0)], 3.4), ([(-3, 3, 0), (-2, 8, 0), (-1.5, 10, 0), (5, 9, 0)], 1.4),
            ([(-3, -3, 0), (-2, -8, 0), (-1.5, -10, 0), (5, -9, 0)], 1.4), ([(-5.9, -11, 0), (-5.9, 11, 0)], 1.2)]
    kit.finish(m, dry, base=foot["W"] + .1, seed=2, loss=.7, indoors=.12, traffic=[([(-9, 0, 0), (-6, 0, 0)], 3.0)])
    kit.finish(n, [(-9, 9, -14, 14, 9)], base=-.9, seed=5, traffic=ways, age=.5, loss=.2, indoors=.12)
    kit.finish(f, [(-9, 9, -14, 14, 9)], base=-.9, seed=7)


def _records(L):
    """Rooms, doors, hooks and review views."""
    doorW = {"kind": "door", "side": "W", "x": -4.9, "y": 0, "width": 2.4, "head": 2.52, "depth": 3}
    L.room("Veranda", 0, 0, 2.9, (-6.5, -5.1, -11.5, 11.5), "porch", [{"kind": "open", "side": "W", "x": -6.5, "y": 0, "width": 8, "head": 2.9}, {"kind": "door", "side": "E", "x": -5.1, "y": 0, "width": 2.4}], True, keep=[(-7, -5, -4, 4)])
    L.room("Training", 0, 0, CLEAR, (-4.9, 6.76, -7.9, 7.9), "hall", [doorW, {"kind": "door", "side": "N", "x": -2, "y": 7.9, "width": 1.8}, {"kind": "door", "side": "S", "x": -2, "y": -7.9, "width": 1.8}] +
           [{"kind": "window", "side": "E", "x": 6.76, "y": yy, "width": 3.1, "sill": HIGH, "head": HIGH + 1.42} for yy in (-6, -2, 2, 6)] + [{"kind": "window", "side": "W", "x": -4.9, "y": yy, "width": 3.1, "sill": 1.95, "head": 2.6} for yy in (-6, 6)], True, keep=[(-4.9, 5.0, -6, 6)], note="Blade floor. Everything stays on the walls.")
    for sg, nm, use in ((1, "Staffs", "store"), (-1, "Robes", "store")):
        lo, hi = sorted((sg * 8.1, sg * 11.76))
        s_in, s_out = ("S", "N") if sg > 0 else ("N", "S")
        L.room(nm, 0, 0, 3.4, (-4.9, 2.84, lo, hi), use, [{"kind": "door", "side": s_in, "x": -2, "y": sg * 8.1, "width": 1.8}, {"kind": "window", "side": "W", "x": -4.9, "y": sg * 9.9, "width": 1.42, "sill": 1.25, "head": 2.3},
               {"kind": "window", "side": s_out, "x": -.6, "y": sg * 11.76, "width": 1.6, "sill": 1.3, "head": 2.4}, {"kind": "open", "side": "E", "x": 2.84, "y": sg * 9.0, "width": 1.65}], True)
        L.room(nm + "Back", 0, 0, 3.4, (2.96, 6.76, lo, hi), "store", [{"kind": "open", "side": "W", "x": 2.96, "y": sg * 9.0, "width": 1.65}, {"kind": "window", "side": "E", "x": 6.76, "y": sg * 9.9, "width": 1.8, "sill": HIGH, "head": HIGH + 1.0}])
    for sg in (-1, 1):   # facing west the leaf's +x runs south, so each half slides away from the middle. The leaves meet 1 mm off centre
        L.door("Door", "SM_Door_Slide_120", -4.84, sg * .618, 0, "W", 120, "Sliding", -sg)
    L.hook("staff_rack", -5.4, 6, 1.6, "W"), L.hook("staff_rack", -5.4, -6, 1.6, "W")
    L.view("approach", (-16.5, -3.4, .7), (-5, .6, 2.6), 62)
    L.view("threshold", (-6.3, -7.0, 1.6), (-5.2, 3.0, 1.9), 74)
    L.view("steps", (-11.5, 2.2, .75), (-3, -.6, 1.8), 66)
    L.view("sj04", (-3, 0, 1.6), (7, 3, 1.1), 78)
    L.view("sj04exit", (3, -1, 1.6), (-15, 0, .1), 78)
    L.view("sleeve", (-3.5, 5.5, 1.6), (6.0, -4.5, 1.4), 78)
    L.view("motto", (3.4, .4, 1.6), (6.6, 0, 1.15), 74)
    L.view("training", (-3.9, -6.6, 1.6), (4.5, 4.0, 2.3), 78)
    L.view("exit", (5.2, 1.2, 1.75), (-7, -.4, 1.5), 70)
    L.view("staffs", (6.2, 8.9, 1.6), (-3.5, 10.4, 1.4), 74)
    L.view("oblique", (-22, 17, 12), (0, 0, 2.2), 52)


def motto(f):
    """Two large brushed characters, read from the right: "halt" and "blade". Together they spell the word for the martial way."""
    unit_ = 1.22
    plane = lambda cu, cv: (lambda u, v: (6.6525, -(cu + (u - .5) * unit_), cv + (v - .5) * unit_))
    halt, blade = plane(.92, 1.1), plane(-.52, 1.1)
    for pts, w, dry in (([(.53, .93), (.5, .6), (.52, .12)], (.13, .1, .12), .08), ([(.55, .56), (.68, .575), (.84, .6)], (.09, .075, .1), .25),
                        ([(.24, .64), (.225, .4), (.24, .13)], (.11, .085, .1), .1), ([(.02, .085), (.4, .1), (.72, .12), (.98, .1)], (.1, .085, .15), .3)):
        kit.brush(f, halt, pts, w, dry)
    for pts, w, dry in (([(.05, .64), (.35, .7), (.74, .77)], (.09, .075, .09), .2), ([(.4, .95), (.46, .62), (.62, .32), (.82, .1), (.95, .07), (.96, .26)], (.12, .12, .05), .12),
                        ([(.78, .53), (.58, .3), (.2, .04)], (.12, .09, .025), .55), ([(.66, .96), (.74, .9), (.82, .81)], (.04, .08, .11), .05)):
        kit.brush(f, blade, pts, w, dry)
    side = lambda u, v: (6.6525, -(-1.62 + u), 1.45 + v)
    r = f.rng
    for k in range(5):      # the writer's line, too small to read from the floor
        z = -.13 * k
        for q in range(3):
            a = (r.uniform(-.04, 0), z + r.uniform(-.04, .04))
            kit.brush(f, side, [a, (a[0] + r.uniform(.02, .05), a[1] - r.uniform(0, .03)), (a[0] + r.uniform(.05, .09), a[1] - r.uniform(-.02, .05))], (.012, .014, .006), .2, n=9)
    f.box((6.6535, 1.6, .74), (.004, .085, .085), "Lacquer_Cinnabar", 0, 0, (.1, .2, 0, 1))
