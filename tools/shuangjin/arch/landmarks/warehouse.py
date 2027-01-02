"""D2-01 Canal Warehouse. Three deep strips on a heavy frame: inspection to the south, storage under the hoist well, dispatch to the north.

Goods come in at the south gate under the cathead, are opened in the inspection strip, stacked or hoisted through the well, and leave
by the east gate toward the quay. The south-west bay is cut back so that people can queue out of the rain.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import freight, kit
from tools.shuangjin.arch.landmarks.base import Landmark

IN = (.12, .08, 0, 1)
DRY = (.16, .05, 0, 1)
Z2, PLATE = 4.4, 7.95
PX = (-11.76, -7, -2.1, 2.1, 7, 11.76)
ROWS = (-2.5, 2.5)
RISERS, GOING = 25, .27
STAIR = (-11.65, -9.55, -3.0, -2.9 + (RISERS - 1) * GOING)
TRIMMER = STAIR[1] + .15
HEADERS = STAIR[2] - .15, STAIR[3] + .15


def _stone_foot(m, low):
    """Coursed foot, left open at the gates and the queue bay."""
    outline = (((-12, -7.5), (12, -7.5), "S"), ((12, -7.5), (12, 7.5), "E"), ((12, 7.5), (-12, 7.5), "N"), ((-12, 7.5), (-12, -7.5), "W"))
    gaps = {"S": [(0, 4.9, 9), (9.9, 14.1, 9)], "E": [(10.8, 14.2, 9)], "N": [], "W": []}
    for a, b, k in outline:
        kit.stone_run(m, a, b, low, -.02, .5, .32, color=(.25, .02, .3, 0), out=.05)
        kit.stone_run(m, a, b, -.02, .95, .4, .32, color=(.2, .03, .2, 0), out=.02, skip=gaps[k])


def _cart_ramps(m, low, g):
    """Paved ramps, not steps, at both gates."""
    for c, d, w in (((0, -7.55), (0, -1), 4.0), ((12.05, 5.0), (1, 0), 3.6)):
        dx, dy = d
        ln = 1.05
        far = (c[0] + dx * ln, c[1] + dy * ln)
        s = (-dy, dx)
        pts = lambda z0, z1: [(c[0] + s[0] * w / 2, c[1] + s[1] * w / 2, z0), (c[0] - s[0] * w / 2, c[1] - s[1] * w / 2, z0), (far[0] - s[0] * w / 2, far[1] - s[1] * w / 2, z1), (far[0] + s[0] * w / 2, far[1] + s[1] * w / 2, z1)]
        kit.solid(m, pts(low, low), pts(-.05, g - .02), "Stone_Ashlar", (.3, .2, .2, 0), hull=True)
        for i in range(5):
            for q in range(3):
                u0, u1 = -w / 2 + i * w / 5 + .006, -w / 2 + (i + 1) * w / 5 - .006
                a0, a1 = ln * q / 3 + .005, ln * (q + 1) / 3 - .005
                zz = lambda a: (g - .02) * a / ln
                P = lambda u, a, dz: (c[0] + s[0] * u + dx * a, c[1] + s[1] * u + dy * a, zz(a) + dz)
                kit.solid(m, [P(u0, a0, -.1), P(u1, a0, -.1), P(u1, a1, -.1), P(u0, a1, -.1)], [P(u0, a0, .0), P(u1, a0, .0), P(u1, a1, .0), P(u0, a1, .0)], "Stone_Paver", (.2, .3 if i in (1, 3) else .08, .1, 0))


def _outer_frame(m, n, roof):
    """Posts on both storeys with the plates of the four walls. Every post, brace and tie shows."""
    U = lambda x, y: float(roof.under(x, y))
    for x in PX:
        for y in (-7.3, 7.3):
            kit.square_post(m, x, y, 0, PLATE - .08, .4, shoe=.3, color=(.25, .15, .05, .3))
        for y in ROWS:
            kit.square_post(n, x, y, 0, Z2 - .62, .42, shoe=.3, color=(.15, .2, 0, 1))
            kit.square_post(n, x, y, Z2, U(x, y) - .12, .3, shoe=0, color=IN)
    for y in (-7.32, 7.32):
        for z, h in ((Z2 - .2, .4), (PLATE - .2, .3)):
            for a, b in zip(PX, PX[1:]):
                m.beam((a, y, z), (b, y, z), .3, h, "Timber_Dark", .02, (.2, .04, 0, .5))
    for x in (-11.8, 11.8):
        for z, h in ((Z2 - .2, .4), (PLATE - .2, .3)):
            m.beam((x, -7.3, z), (x, 7.3, z), .3, h, "Timber_Dark", .02, (.2, .04, 0, .4))
        for y in ROWS:
            kit.square_post(m, x * 1.006, y, .95, U(x, y) - .1, .36, shoe=0, color=(.22, .08, .05, .2))


def _floor_frame(n):
    """Ties, girders and knee braces under the loft, trimmed round the stairwell."""
    for y in ROWS:
        for a, b in zip(PX, PX[1:]):
            # Both ties stop at the stairwell. The trimmer carries their
            # ends to headers over the main girders, clear of a raised load.
            cut = a == PX[0]
            n.beam((TRIMMER if cut else a, y, Z2 - .48), (b, y, Z2 - .48), .3, .42, "Timber_Dark", .02, DRY)
            for x, sg in ((a, 1), (b, -1)):
                if cut and x == a:
                    continue
                if abs(x) < 11 or sg * x < 0:
                    kit.brace(n, (x, y), 2.75, Z2 - .72, .95, (sg, 0), .16, .2, color=IN)
    for y in HEADERS:
        n.beam((PX[0], y, Z2 - .48), (PX[1], y, Z2 - .48), .3, .42, "Timber_Dark", .02, DRY)
    n.beam((TRIMMER, HEADERS[0], Z2 - .48), (TRIMMER, HEADERS[1], Z2 - .48), .3, .42, "Timber_Dark", .02, DRY)
    for x in PX:
        for a, b in ((-7.2, -2.5), (-2.5, 2.5), (2.5, 7.2)):
            n.beam((x, a, Z2 - .46), (x, b, Z2 - .46), .3, .44, "Timber_Dark", .02, DRY)
        kit.brace(n, (x, -2.5), 2.75, Z2 - .7, .95, (0, -1), .16, .2, color=IN), kit.brace(n, (x, 2.5), 2.75, Z2 - .7, .95, (0, 1), .16, .2, color=IN)


def _south_walls(m):
    """Open queue bay, inspection hatch with raised flaps, both gates and the planked store front."""
    y = -7.36
    kit.solid_bay(m, (-11.6, -4.4), (-7.0, -4.4), 0, Z2 - .4, [(1.0, 3.6, 1.05, 2.45, "bars")], "Plaster_Lime", "Plaster_Lime", t=.2, color=(.15, .1, 0, .9), dado=.95)
    kit.solid_bay(m, (-7.0, -4.4), (-7.0, -7.1), 0, Z2 - .4, [], "Timber_Worn", "Timber_Worn", t=.12, color=(.2, .1, 0, .7), in_color=IN)
    m.box((-9.3, -4.78, .45), (3.9, .44, .08), "Timber_Worn", 0, .015, (.1, .7, 0, 1)), [m.box((x, -4.78, .2), (.1, .36, .42), "Timber_Dark", 0, .012, (.2, .2, 0, 1)) for x in (-10.9, -9.3, -7.7)]
    m.hull_box((-9.3, -4.78, .24), (3.9, .44, .48))
    kit.wall(m, (-6.8, y), (-2.3, y), .95, Z2 - .4, .16, "Timber_Worn", "Timber_Worn", [(.35, 2.1, 1.05, 2.5), (2.4, 4.15, 1.05, 2.5)], color=(.2, .12, .05, .5), in_color=IN)
    for c in (-5.575, -3.525):
        m.box((c, y - .12, 1.0), (1.95, .55, .08), "Timber_Worn", 0, .014, (.12, .75, 0, .6))
        q = math.radians(28)
        R = np.array([[1, 0, 0], [0, math.cos(q), math.sin(q)], [0, -math.sin(q), math.cos(q)]])
        m.box((c, y - .68, 2.80), (1.78, 1.28, .05), "Timber_Worn", R, .01, (.2, .15, .05, .5))
        for sx in (-.75, .75):
            m.box((c + sx, y - .68, 2.76), (.08, 1.26, .05), "Timber_Dark", R, .006, (.2, .15, 0, .6))
            m.beam((c + sx * .98, y - .08, 1.9), (c + sx * .98, y - 1.12, 2.5), .035, .035, "Timber_Pale", .006, (.15, .4, 0, .6))
    kit.wall(m, (2.3, y), (6.8, y), .95, Z2 - .4, .16, "Timber_Worn", "Timber_Worn", [(1.5, 3.0, 1.7, 2.7)], color=(.22, .1, .08, .2), in_color=IN)
    jn.lattice(m, 4.55, y, 1.7, 1.5, 1.0, 0, "bars", False)
    kit.solid_bay(m, (7.2, y), (11.6, y), .95, Z2 - .4, [], "Brick_Grey", "Plaster_Damp", t=.24, color=(.2, .1, .1, .15), in_color=(.2, .1, 0, 1))
    gate(m, (0, -7.36), 0, 3.9, 3.0, Z2 - .4)
    gate(m, (11.85, 5.0), 90, 3.2, 3.0, Z2 - .4)


def _other_walls(m):
    """Ground storey to the east, north and west."""
    ex = 11.80
    kit.solid_bay(m, (ex, -7.1), (ex, 3.45), .95, Z2 - .4, [(1.6, 2.9, 1.8, 2.7, "bars"), (6.7, 8.0, 1.8, 2.7, "bars")], "Brick_Grey", "Plaster_Damp", t=.24, color=(.2, .1, .1, .1), in_color=(.2, .1, 0, 1))
    kit.solid_bay(m, (ex, 6.55), (ex, 7.1), .95, Z2 - .4, [], "Brick_Grey", "Plaster_Damp", t=.24, frame=False)
    yn = 7.36
    for i, (a, b) in enumerate(zip(PX, PX[1:])):
        w = b - a - .24
        ops = [(w / 2 - 1.1, w / 2 + 1.1, 1.8, 2.85, "bars")] if i in (0, 2, 4) else []
        kit.solid_bay(m, (b - .12, yn), (a + .12, yn), .95, Z2 - .4, ops, "Plaster_Lime" if i not in (1, 4) else "Timber_Worn", "Plaster_Damp" if i not in (1, 4) else "Timber_Worn", t=.22, color=(.2, .1, .1, .2), in_color=IN)
    kit.solid_bay(m, (-ex, 7.1), (-ex, -4.4), .95, Z2 - .4, [(1.6, 2.8, 1.9, 2.7, "bars"), (8.3, 9.5, 1.9, 2.7, "bars")], t=.22, color=(.2, .12, .1, .15))
    m.beam((-ex, -4.4, Z2 - .9), (-ex, -7.3, Z2 - .9), .12, .2, "Timber_Dark", .014, (.25, .1, 0, .5))
    kit.stone_run(m, (-7.05, -4.42), (-7.05, -7.3), -.02, .5, .3, .26, color=(.2, .1, .1, .6))


def _loft_walls(m, roof):
    """Upper storey with its shutters, grilles and gables."""
    U = lambda x, y: float(roof.under(x, y))
    for i, (a, b) in enumerate(zip(PX, PX[1:])):
        w = b - a - .2
        ops = [(.45, 1.9, Z2 + .9, Z2 + 2.2, "shutter"), (w - 1.6, w - .5, Z2 + 1.0, Z2 + 2.1, "bars")] if i in (1, 4) else [(w / 2 - .7, w / 2 + .7, Z2 + .95, Z2 + 2.1, "bars" if i else "shutter")]
        if i == 2:
            ops = [(w / 2 - 1.0, w / 2 + 1.0, Z2, Z2 + 2.55, "leaf")]
        kit.solid_bay(m, (a + .1, -7.38), (b - .1, -7.38), Z2, PLATE - .3, ops, "Plaster_Lime" if i != 2 else "Timber_Worn", "Plaster_Lime" if i != 2 else "Timber_Worn", t=.18, color=(.15, .1, .03, .3), in_color=IN)
        ops = [(w / 2 - .7, w / 2 + .7, Z2 + .95, Z2 + 2.1, "bars")] if i % 2 == 0 else []
        kit.solid_bay(m, (b - .1, 7.38), (a + .1, 7.38), Z2, PLATE - .3, ops, t=.18, color=(.15, .1, .05, .3), in_color=IN)
    for sg in (-1, 1):
        a, b = ((11.82, -7.3), (11.82, 7.3)) if sg > 0 else ((-11.82, 7.3), (-11.82, -7.3))
        top = lambda u, sg=sg: U(sg * 11.8, (-7.3 + u) * sg) - .02
        kit.solid_bay(m, a, b, Z2, PLATE, [(5.4, 6.6, Z2 + 1.0, Z2 + 2.1, "bars"), (8.0, 9.2, Z2 + 1.0, Z2 + 2.1, "bars"), (6.7, 7.9, Z2 + 3.55, Z2 + 4.4, "bars")], t=.2, top=top, peaks=(7.3,), color=(.18, .12, .05, .15), in_color=IN)
        m.beam((sg * 11.96, -7.2, PLATE + .1), (sg * 11.96, 7.2, PLATE + .1), .14, .24, "Timber_Dark", .015, (.2, .05, 0, .2))
        for y_ in (-1.4, 1.4):
            m.beam((sg * 11.96, y_ - .0, PLATE + .2), (sg * 11.96, y_, U(sg * 11.8, y_) - .06), .14, .16, "Timber_Dark", .015, (.2, .05, 0, .2), up=(0, 1, 0))


def _hoist(m):
    """Receiving deck at the loft door, and the cathead over the gate with its block and fall."""
    # The loft door opens onto a receiving deck. Tie its two cantilevers back
    # into the loft and keep the knees above the cart gate's 3 m lintel.
    kit.planks(m, -1.4, 1.4, -9.0, -7.22, Z2, "x", "Timber_Worn", .25, .065, color=(.14, .5, 0, .2))
    for side in (-1, 1):
        x = side * 1.26
        m.beam((x, -6.1, Z2 - .18), (x, -9.02, Z2 - .18), .2, .24, "Timber_Dark", .014, DRY)
        m.beam((side * 2.1, -7.42, Z2 - 1.1), (x, -8.85, Z2 - .25), .15, .19, "Timber_Dark", .012, DRY)
        jn.balustrade(m, (x, -7.45, Z2), (x, -8.91, Z2), h=1.0, pattern="cross")
    # Removable guard across the working edge, below the hoist's return line.
    kit.rope(m, [(-1.26, -8.91, Z2 + .96), (1.26, -8.91, Z2 + .96)], .028, sag=.13)
    m.hull_box((0, -8.91, Z2 + .46), (2.52, .05, .92))
    # -- cathead over the gate with its own hood, block and fall
    hood = roofs.Skirt(-1.7, 1.7, -7.48, 7.48, Z2 + 3.38, sides="S", depth=1.12, pitch=22, age=.8, moss=.6, seed="D2-01h")
    m.beam((0, -5.4, Z2 + 2.86), (0, -10.0, Z2 + 2.98), .26, .34, "Timber_Dark", .02, (.25, .1, .05, .3))
    for sx in (-1, 1):
        # the stays of the cathead spring from above the door head and leave 2.4 m over the deck
        m.beam((sx * 1.05, -7.45, Z2 + 2.55), (sx * .1, -8.75, Z2 + 2.84), .11, .14, "Timber_Dark", .014, (.25, .1, .05, .3))
    m.box((0, -9.75, Z2 + 2.62), (.05, .12, .5), "Iron", 0, .005, (.4, .3, 0, 0))
    m.cylinder((-.06, -9.75, Z2 + 2.36), (.06, -9.75, Z2 + 2.36), .22, None, 18, "Timber_Worn", True, (.2, .5, 0, 0))
    m.cylinder((-.1, -9.75, Z2 + 2.36), (.1, -9.75, Z2 + 2.36), .04, None, 8, "Iron", True, (.4, .4, 0, 0))
    kit.rope(m, [(0, -9.97, Z2 + 2.36), (0, -9.98, 3.3)], .021)
    kit.rope(m, [(0, -9.53, Z2 + 2.36), (1.26, -8.91, Z2 + 1.04)], .019, sag=.12)
    kit.rope(m, [(0, -9.98, 3.3), (.3, -9.98, 2.65), (-.3, -9.98, 2.65), (0, -9.98, 3.3)], .016)
    m.beam((-.35, -9.98, 2.62), (.35, -9.98, 2.62), .05, .05, "Timber_Pale", .008, (.2, .6, 0, 0))


def _floors(n):
    """Flags below, boards with the hoist well and the stair opening above."""
    kit.flags(n, -11.7, 11.7, -7.2, 7.2, 0, "Stone_Paver", color=(.25, .12, 0, 1), size=(.8, 1.4), row=.7, rough=.005)
    n.box((0, 0, -.22), (23.6, 14.7, .2), "Earth", 0, 0, (.5, 0, 0, 1))
    well = (-2.0, 2.0, -2.2, 2.2)
    # The floor meets the top riser directly above the stair header.
    kit.storey_floor(n, -11.7, 11.7, -7.22, 7.22, Z2, [well, STAIR], "y", color=(.15, .15, 0, 1), jh=.26)
    for a, b in (((-2.05, -2.25), (2.05, -2.25)), ((2.05, -2.25), (2.05, 2.25)), ((2.05, 2.25), (-2.05, 2.25)), ((-2.05, 2.25), (-2.05, -2.25))):
        jn.balustrade(n, (*a, Z2), (*b, Z2), h=1.0)
        n.beam((*a, Z2 - .3), (*b, Z2 - .3), .2, .4, "Timber_Dark", .015, DRY)


def _stair(n):
    """Stair along the west wall. Returns its joints."""
    stair_joints = []
    jn.stair(n, -10.6, -2.9, 0, Z2, 0, w=2.0, going=GOING, rise=Z2 / RISERS, joints=stair_joints)
    from tools.shuangjin.arch.landmarks.teahouse import slope_rail
    slope_rail(n, (-9.58, -2.9, 0), (-9.58, STAIR[3], Z2 - Z2 / RISERS))
    jn.balustrade(n, (-9.5, -3.05, Z2), (-9.5, 3.7, Z2), h=1.0), jn.balustrade(n, (-11.6, -3.05, Z2), (-9.5, -3.05, Z2), h=1.0)
    return stair_joints


def _partitions(n):
    """Post-and-rail screens with gates between the strips, never full walls."""
    for y_, segs in ((-2.5, ((-7, -2.1), (2.1, 7))), (2.5, ((-7, -2.1), (7, 11.7)))):
        for a, b in segs:
            slat_screen(n, (a + .25, y_), (b - .25, y_), 2.5)
    kit.solid_bay(n, (2.3, 2.5), (6.8, 2.5), 0, Z2 - .7, [(1.3, 3.1, 1.0, 2.2, "open")], "Timber_Worn", "Timber_Worn", t=.1, color=IN)   # dispatch clerk's hatch
    n.box((4.5, 2.5, 1.02), (2.0, .6, .06), "Timber_Worn", 0, .012, (.1, .8, 0, 1))
    # duty cage in the storage strip
    slat_screen(n, (7.2, -2.3), (7.2, 2.3), 2.9, gap=(1.5, 3.1))


def _fixtures(L, f):
    """Racks, the windlass at the well and the inspection benches."""
    racks(f)
    windlass(f)
    for x0, x1 in ((-6.4, -2.9),):
        for x in np.linspace(x0 + .2, x1 - .2, 3):
            f.beam((x, -6.55, 0), (x, -6.55, .8), .12, .12, "Timber_Dark", .012, IN), f.beam((x, -5.75, 0), (x, -5.75, .8), .12, .12, "Timber_Dark", .012, IN)
            f.beam((x, -6.6, .74), (x, -5.7, .74), .1, .12, "Timber_Dark", .012, IN)
        kit.planks(f, x0, x1, -6.65, -5.65, .88, "x", "Timber_Worn", .25, .06, color=(.12, .6, 0, 1), hull=False)
        f.hull_box(((x0 + x1) / 2, -6.15, .44), (x1 - x0, 1.0, .88))
    L.workbays.append({"room": "D2-01_Inspection", "rect": [-6.4, 5.65, -2.9, 6.65], "faces": "N"})


def _roof_frame(n, roof):
    """Trusses and purlins, with the boarded end of the sample room."""
    U = lambda x, y: float(roof.under(x, y))
    for x in PX:
        kit.truss(n, roof, x, -7.3, 7.3, PLATE - .1, "x", .28, .38, .06, levels=(.62, .3), half=7.3)
    for y_ in (-4.4, -2.2, 0, 2.2, 4.4):
        z = U(0, y_)
        n.beam((-11.7, y_, z - .45), (11.7, y_, z - .45), .12, .2, "Timber_Dark", .01, DRY)
    kit.solid_bay(n, (-7, 7.1), (-7, 2.6), Z2, PLATE - .3, [(2.2, 3.9, Z2, Z2 + 2.4, "open")], "Timber_Worn", "Timber_Worn", t=.1, color=IN)


def _lamps(L, f):
    """Lanterns at the gate, the dispatch strip and the well."""
    p = kit.lantern(f, (0, -5.2, 3.9), .2, .42, "Paper_Lantern", 12, .5)
    L.light("Threshold", *p, 900, 800, 2350, True, 14)
    p = kit.lantern(f, (4.5, 4.6, 3.9), .18, .38, "Paper_Lantern", 12, .7)
    L.light("Room", *p, 700, 750, 2350, False, 12)
    p = kit.lantern(f, (-2.1, 2.75, 3.7), .17, .36, "Paper_Lantern", 12, .5)
    L.light("Room", *p, 450, 650, 2350, False, 12)
    L.effect("Dust", 0, 0, 3.2, [180, 180, 300])


def _finish(m, n, f, t, roof, pent, g, stair_joints):
    """Weathering, with wear along the ways people take."""
    dry = [(-12.7, 12.3, -8.65, 8.55, roof.eave_z), (-12.3, -2.3, -8.85, -4, pent.eave_z)]
    ways = [([(0, -7.5, 0), (0, 0, 0), (0, 5, 0), (12, 5, 0)], 2.8), ([(-1, -4.6, 0), (-6.8, -4.0, 0), (-10.6, -3.6, 0)], 1.8), ([(-10.6, 4.4, Z2), (-6, 4.6, Z2), (-3, 0, Z2)], 1.6), ([(0, -7, Z2), (0, -3, Z2), (4, -4, Z2)], 2.0)]
    kit.finish(m, dry, base=g, seed=21, damp=.6, moss=.6, age=1.6, foot=.95, loss=1.0)
    kit.finish(t, dry, base=-9, seed=22)
    kit.finish(n, [(-20, 20, -20, 20, 20)], base=-1, seed=23, traffic=ways, age=1.2)
    freight.finish(n, stair_joints)
    kit.finish(f, [(-20, 20, -20, 20, 20)], base=-3, seed=24)


def _rooms(L):
    """Rooms, their openings and what must stay clear."""
    W = "window"
    L.room("Queue", 0, 0, 3.8, (-11.5, -7.2, -7.3, -4.6), "porch", [{"kind": "open", "side": "S", "x": -9.4, "y": -7.3, "width": 4.2, "head": 3.4}, {"kind": "counter", "side": "N", "x": -9.0, "y": -4.6, "width": 2.6, "sill": 1.05}], True)
    L.room("Inspection", 0, 0, 3.5, (-6.8, 11.6, -7.2, -2.7), "workshop", [{"kind": "door", "side": "S", "x": 0, "y": -7.2, "width": 3.6, "head": 3.0}, {"kind": "counter", "side": "S", "x": -4.55, "y": -7.2, "width": 3.8, "sill": 1.05}, {"kind": W, "side": "S", "x": 4.55, "y": -7.2, "width": 1.5, "sill": 1.7}, {"kind": "open", "side": "N", "x": 0, "y": -2.7, "width": 3.8}, {"kind": "open", "side": "N", "x": 9.3, "y": -2.7, "width": 4.2}, {"kind": W, "side": "E", "x": 11.6, "y": -4.8, "width": 1.3, "sill": 1.8}], True, keep=[(-2, 2, -7.2, -2.7)])
    L.room("Storage", 0, 0, 3.5, (-9.4, 11.6, -2.3, 2.3), "store", [{"kind": "open", "side": "S", "x": 0, "y": -2.3, "width": 3.8}, {"kind": "open", "side": "N", "x": 0, "y": 2.3, "width": 3.8}, {"kind": "stair", "side": "W", "x": -9.4, "y": -2.0, "width": 2}], keep=[(-2.1, 2.1, -2.3, 2.3)], racks=[[-8.9, -2.0, -2.6, -.9], [-8.9, .9, -2.6, 2.0], [2.6, -2.0, 6.7, -.9], [2.6, .9, 6.7, 2.0]], well=[-2, -2.2, 2, 2.2])
    L.room("Dispatch", 0, 0, 3.5, (-11.6, 11.6, 2.7, 7.2), "workshop", [{"kind": "door", "side": "E", "x": 11.6, "y": 5, "width": 3.0, "head": 3.0}, {"kind": "open", "side": "S", "x": 0, "y": 2.7, "width": 3.8}, {"kind": "counter", "side": "S", "x": 4.5, "y": 2.7, "width": 1.8, "sill": 1.0}, {"kind": W, "side": "N", "x": 0, "y": 7.2, "width": 2.2, "sill": 1.8}, {"kind": W, "side": "N", "x": 9.4, "y": 7.2, "width": 2.2, "sill": 1.8}, {"kind": W, "side": "N", "x": -9.4, "y": 7.2, "width": 2.2, "sill": 1.8}], True, keep=[(-2, 11.6, 3.4, 6.6)])
    L.room("Clerk", 0, 0, 3.6, (-11.6, -7.2, -4.2, -3.1), "office", [{"kind": "counter", "side": "S", "x": -9.0, "y": -4.2, "width": 2.6, "sill": 1.05}, {"kind": "open", "side": "E", "x": -7.2, "y": -3.6, "width": 1.6}])
    L.room("LoftSouth", 1, Z2, 3.2, (-11.6, 11.6, -7.2, -3.1), "store", [{"kind": "door", "side": "S", "x": 0, "y": -7.2, "width": 2.0}, {"kind": W, "side": "S", "x": -5.6, "y": -7.2, "width": 1.5, "sill": .9}, {"kind": W, "side": "S", "x": 8.4, "y": -7.2, "width": 1.5, "sill": .9}], True, keep=[(-1.6, 1.6, -7.2, -3)])
    L.room("LoftEast", 1, Z2, 3.2, (2.3, 11.6, -3, 7.2), "store", [{"kind": W, "side": "E", "x": 11.6, "y": 0, "width": 4, "sill": 1.0}], True)
    L.room("Samples", 1, Z2, 3.2, (-11.6, -7.2, 4.1, 7.2), "office", [{"kind": "open", "side": "E", "x": -7.2, "y": 4.1, "width": 1.7}, {"kind": W, "side": "N", "x": -9.4, "y": 7.2, "width": 1.4, "sill": .95}, {"kind": "stair", "side": "S", "x": -10.6, "y": 4.1, "width": 2.0}])


def _doors_and_views(L, g):
    """Gates, the loft door, hooks and the review cameras."""
    L.door("Door", "SM_Door_Gate_150", 0, -7.36, 0, "S", 300, "CourtyardGate", wall=.27)
    L.door("BackDoor", "SM_Door_Gate_150", 11.85, 5.0, 0, "E", 300, "CourtyardGate", wall=.27)
    L.door("UpperDoor", "SM_Door_Plank_100", 0, -7.38, Z2, "S", 200, "DoubleHinged", wall=.18)
    L.hook("lantern", -7, -8.0, 3.2, "S"), L.hook("sign", -4.5, -7.8, 3.5, "S")
    L.view("approach", (-9, -19.5, g + 1.6), (1.0, -5, 4.2), 66)
    L.view("threshold", (-9.6, -10.6, g + 1.7), (-3.4, -5.0, 1.7), 76)
    L.view("inspection", (9.8, -6.5, 1.6), (-3, -2, 1.9), 80)
    L.view("storage", (1.6, -5.4, 1.6), (-1.4, 4.0, 2.7), 80)
    L.view("dispatch", (-6.0, 6.4, 1.6), (9, 3.8, 1.7), 78)
    L.view("loft", (9.8, -5.8, Z2 + 1.65), (-5, 2, Z2 + 1.4), 80)
    L.view("oblique", (24, -23, 14), (0, 0, 3.2), 50)


def build() -> Landmark:
    L = Landmark("D2-01", "CanalWarehouse")
    L.trade = "Bonded storage"
    m, n, f, t = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures"), L.mesh("Roof")
    g = L.grade["S"]
    roof = roofs.Roof(-12, 12, -7.5, 7.5, PLATE, form="gable", axis="x", over={"S": 1.3, "N": 1.2, "E": .42, "W": .85}, pitch=29, curve=.26, lift=.03, sag=.1, tiers=1, ridge_kind="cap",
                      ridge_h=.3, exposed=True, age=.7, moss=.6, seed="D2-01")
    roof.build(t)
    L.roofs.append((roof, -12.7, 12.3, -8.6, 8.5))
    jn.vent(t, roof, -5.2, 0, "x", 2.6, 1.3, seed=1), jn.vent(t, roof, 6.4, 0, "x", 1.8, 1.2, seed=2)
    pent = roofs.Skirt(-12, -2.35, -7.5, 7.5, 4.3, sides="S", depth=1.45, pitch=22, row=.32, course=.4, age=.8, moss=.7, seed="D2-01p", extend={"W": .4, "E": .1})
    pent.build(m)

    low = min(g, L.low) - .4
    _stone_foot(m, low)
    _cart_ramps(m, low, g)
    L.steps = {"side": "S", "rect": [-2.1, 7.5, 2.1, 8.6]}
    _outer_frame(m, n, roof)
    _floor_frame(n)
    _south_walls(m)
    _other_walls(m)
    _loft_walls(m, roof)
    _hoist(m)
    _floors(n)
    stair_joints = _stair(n)
    _partitions(n)
    _fixtures(L, f)
    _roof_frame(n, roof)
    _lamps(L, f)
    # One broad tread up to the queue bay's stone sill, 2 cm below the floor.
    kit.stone_steps(m, (-9.4, -7.55 - .4, g), (0, 1), 4.2, 2, (-.02 - g) / 2, .4, base=low - g, cheeks=0)
    _finish(m, n, f, t, roof, pent, g, stair_joints)
    _rooms(L)
    _doors_and_views(L, g)
    return L


def gate(m, c, yaw, w, h, z1):
    """Cart gate: jambs, double lintel, guard stones and strap hinges. The leaves are Doors rows."""
    q = math.radians(yaw)
    e, o = np.array([math.cos(q), math.sin(q), 0]), np.array([math.sin(q), -math.cos(q), 0])
    P = lambda u, z, k=0.0: np.array([*c, 0.0]) + e * u + o * k + np.array([0, 0, z])
    lw = 3.0
    jamb = max(.16, (w - lw) / 2 - kit.REBATE)
    for s in (-1, 1):
        m.box(P(s * (lw / 2 + kit.REBATE + jamb / 2), h / 2), (jamb, .34, h), "Timber_Dark", yaw, .02, (.25, .35, .05, .5))
        m.cylinder(P(s * (lw / 2 + .12), -.05, .32), P(s * (lw / 2 + .1), .62, .26), .17, .1, 12, "Stone_Ashlar", True, (.25, .55, .1, .1))
    m.box(P(0, h + .14), (w + .5, .38, .3), "Timber_Dark", yaw, .02, (.25, .1, 0, .5))
    m.box(P(0, -.026), (lw + 2 * kit.REBATE, .3, .07), "Stone_Step", yaw, .02, (.2, .9, 0, .4))
    kit.stops(m, lambda u, z, k: P(u, z, k), lw, .34, 0, h, deg=yaw, color=(.25, .35, .05, .5))
    a, b = P(-w / 2, 0), P(w / 2, 0)
    kit.wall(m, a[:2], b[:2], h + .28, z1, .16, "Timber_Worn", "Timber_Worn", color=(.22, .1, 0, .6), in_color=IN)
    for s in (-1, 1):
        m.hull_box(P(s * (lw / 2 + kit.REBATE + jamb / 2), h / 2), (jamb, .34, h), yaw)


def slat_screen(m, a, b, h, gap=None):
    """Open slatted partition, the timber worn where sacks slide past."""
    A, ln, eu, o, yaw = kit.facing(a, b)
    deg = math.degrees(math.atan2(eu[1], eu[0]))
    parts = [(0, ln)] if not gap else [(0, gap[0]), (gap[1], ln)]
    for p, q in parts:
        k = max(2, int((q - p) / .17))
        for i in range(k + 1):
            u = p + (q - p) * i / k
            m.box(A + eu * u + (0, 0, h / 2 + .06), (.075, .045, h - .1 + m.rng.uniform(-.03, .03)), "Timber_Worn", deg + m.rng.uniform(-1, 1), .006, (.15, m.rng.uniform(.05, .4), 0, 1))
        for z in (.35, h * .55, h - .2):
            m.beam(A + eu * p + o * .045 + (0, 0, z), A + eu * q + o * .045 + (0, 0, z), .05, .11, "Timber_Dark", .008, (.15, .2, 0, 1))
        m.hull_box(A + eu * (p + q) / 2 + (0, 0, h / 2), (q - p, .1, h), deg)


def racks(f):
    """Two-tier storage racks, built in, heavy enough to climb."""
    for x0, x1, y0, y1, lv in ((-8.9, -2.6, -2.0, -.9, (.18, 1.35, 2.5)), (-8.9, -2.6, .9, 2.0, (.18, 1.35)), (2.6, 6.7, -2.0, -.9, (.18, 1.7)), (2.6, 6.7, .9, 2.0, (.18, 1.35, 2.5))):
        k = int(round((x1 - x0) / 2.1))
        for i in range(k + 1):
            x = x0 + (x1 - x0) * i / k
            for y in (y0, y1):
                f.box((x, y, lv[-1] / 2 + .35), (.13, .13, lv[-1] + .7), "Timber_Dark", 0, .012, (.15, .25, 0, 1))
            for z in lv:
                f.beam((x, y0 - .05, z - .1), (x, y1 + .05, z - .1), .1, .13, "Timber_Dark", .01, IN)
            f.beam((x, y0, .3), (x, y1, lv[-1] + .2), .05, .09, "Timber_Dark", .008, IN)
        for z in lv:
            kit.planks(f, x0 - .05, x1 + .05, y0 - .05, y1 + .05, z, "x", "Timber_Worn", .28, .045, color=(.15, .3, 0, 1), hull=False, segs=1)
            f.hull_box(((x0 + x1) / 2, (y0 + y1) / 2, z - .05), (x1 - x0, y1 - y0, .1))


def windlass(f):
    """Two-man windlass beside the well upstairs and the sling hanging down it."""
    z = Z2
    for y in (-1.1, 1.1):
        for s in (-1, 1):
            f.beam((2.75 + s * .42, y, z), (2.75, y, z + 1.12), .11, .13, "Timber_Dark", .012, (.15, .3, 0, 1))
        f.beam((2.3, y, z + .06), (3.2, y, z + .06), .14, .12, "Timber_Dark", .012, IN)
        f.box((2.75, y, z + 1.12), (.24, .16, .24), "Timber_Dark", 0, .02, (.2, .5, 0, 1))
    f.cylinder((2.75, -1.45, z + 1.12), (2.75, 1.45, z + 1.12), .13, .13, 14, "Timber_Worn", True, (.15, .6, 0, 1))
    for k in range(17):
        y = -.55 + k * .066
        f.cylinder((2.75, y - .03, z + 1.12), (2.75, y + .03, z + 1.12), .165, .165, 14, "Rope", True, (.15, .3, 0, 1))
    for y in (-1.4, 1.4):
        for q in range(4):
            a = q * math.pi / 2 + .4 + (.7 if y > 0 else 0)
            f.beam((2.75, y, z + 1.12), (2.75 + .55 * math.cos(a), y, z + 1.12 + .55 * math.sin(a)), .045, .05, "Timber_Pale", .01, (.15, .8, 0, 1))
    f.hull_box((2.75, 0, z + .6), (.9, 2.9, 1.2))
    top = PLATE - .3
    f.beam((0, -2.5, top), (0, 2.5, top), .24, .3, "Timber_Dark", .02, DRY)
    f.cylinder((0, -.07, top - .5), (0, .07, top - .5), .2, None, 16, "Timber_Worn", True, (.2, .5, 0, 1))
    f.box((0, 0, top - .3), (.06, .2, .5), "Iron", 0, .005, (.3, .3, 0, 1))
    kit.rope(f, [(.2, 0, top - .5), (2.6, 0, z + 1.2)], .02, sag=.05)
    kit.rope(f, [(-.2, 0, top - .5), (-.2, 0, 1.9)], .02)
    f.cylinder((-.2, 0, 1.55), (-.2, 0, 1.95), .035, .05, 8, "Iron", True, (.3, .4, 0, 1))
    for q in range(4):
        a = q * math.pi / 2 + .5
        kit.rope(f, [(-.2, 0, 1.6), (-.2 + .55 * math.cos(a), .55 * math.sin(a), 1.02)], .013)
    kit.planks(f, -.75, .35, -.55, .55, 1.0, "x", "Timber_Worn", .22, .05, color=(.15, .6, 0, 1), hull=False)
    f.hull_box((-.2, 0, .97), (1.1, 1.1, .1))
