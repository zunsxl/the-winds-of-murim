"""D6-01 Harbor Shrine. One low, broad roof over a deep open porch. A pale carved sill crosses the way in and a bronze channel
runs from the altar over it to a basin at the porch edge. Its inscription is worn, cold metal: the one mystical note, dormant.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import kit
from tools.shuangjin.arch.landmarks.base import Landmark

IN = (.08, .05, 0, 1)
DRY = (.12, .05, 0, 1)
PLATE = 3.72
GX = (-10.76, -6.5, -2.2, 2.2, 6.5, 10.76)
YS, YW, YN = -5.72, -1.7, 5.76


def build() -> Landmark:
    L = Landmark("D6-01", "HarborShrine")
    L.trade = "Harbor shrine"
    m, n, f, t = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures"), L.mesh("Roof")
    g = L.grade["S"]
    roof = roofs.Roof(-11, 11, -6, 6, PLATE, form="halfhip", axis="x", over={"S": 1.5, "N": 1.3, "E": 1.5, "W": 1.5}, pitch=28, curve=.42, lift=.4, sag=.07, tiers=2, ridge_kind="curl", ridge_h=.45,
                      exposed=True, age=.6, moss=.75, seed="D6-01")
    roof.build(t)
    kit.close_gables(t, roof, "planks", "planks", -.1)
    U = lambda x, y: float(roof.under(x, y))
    L.roofs.append((roof, -12.3, 12.3, -7.3, 7.1))

    # -- platform: sea-worn ashlar with a pale capping
    low = min(g, L.low) - .4
    for a, b, k in (((-11, -6), (11, -6), [(8.7, 13.3, 9)]), ((11, -6), (11, 6), []), ((11, 6), (-11, 6), []), ((-11, 6), (-11, -6), [])):
        kit.stone_run(m, a, b, low, -.18, .5, .3, color=(.2, .03, .3, 0), skip=k, lengths=(.7, 1.3), out=.02)
        kit.stone_run(m, a, b, -.18, 0, .6, .18, "Stone_Pale", color=(.2, .15, .15, .1), skip=k, lengths=(1.2, 2.1), out=.1, core=False, bevel=.03)
    kit.stone_steps(m, (0, -5.98 - 3 * .38, g), (0, 1), 4.2, 4, -g / 4, .38, base=low - g, cheeks=.4, color=(.12, .3, .15, 0))
    L.steps = {"side": "S", "rect": [-2.5, 6, 2.5, 7.2]}
    ch = [(-.17, .17, -5.4, 3.0), (.17, 6.3, -3.42, -3.08)]       # floor cut for the channel: axis, then east along the porch
    floor_holes = [(-.2, .2, -3.45, 3.0), (.2, 6.3, -3.45, -3.05)]
    kit.flags(n, -10.9, 10.9, -5.92, YW, 0, "Stone_Paver", color=(.12, .15, .05, .7), size=(.9, 1.5), row=.84, holes=floor_holes)
    kit.flags(n, -10.9, 10.9, YW, 5.9, 0, "Stone_Paver", color=(.08, .12, 0, 1), size=(.8, 1.3), row=.76, holes=floor_holes)
    n.box((0, 0, -.3), (21.4, 11.4, .3), "Earth", 0, 0, (.5, 0, 0, 1))

    # -- frame. The two outer porch posts are wind-worn driftwood pale, the rest dark
    sS, sN, sE = kit.seat(roof, 0, YS, "S"), kit.seat(roof, 0, YN, "N"), kit.seat(roof, 10.76, 0, "E")
    for x in GX:
        c = min(sS, sE) if abs(x) > 10 else sS
        jn.column(m, x, YS, 0, c, r=.23, shoe="drum", mat="Timber_Worn" if abs(x) > 6 else "Timber_Dark")
        jn.bracket(m, x, YS, c, 0, level=2)
        c = min(sN, sE) if abs(x) > 10 else sN
        kit.square_post(m, x, YN, 0, c, .3, shoe=.24, color=(.15, .06, .05, .4)), jn.bracket(m, x, YN, c, 180, level=2)
        if abs(x) < 10:
            jn.column(n, x, YW, 0, U(x, YW) - .1, r=.21, shoe="drum")
            kit.moonbeam(n, (x, YS, sS - .26), (x, YW, sS - .26), .2, .3, .03, color=DRY)
            jn.corbel(n, x, YW - .2, sS - .4, 0, reach=.6, drop=.5)
        if x < 10:
            jn.bracket(m, (x + GX[GX.index(x) + 1]) / 2, YS, sS, 0, level=2)
    for sx in (-1, 1):
        for y in (YW, 2.0):
            kit.square_post(m, sx * 10.76, y, 0, sE, .3, shoe=.24, color=(.15, .06, .05, .3)), jn.bracket(m, sx * 10.76, y, sE, 90 * sx, level=2)
    for a, b, z in (((-10.9, YS), (10.9, YS), sS), ((10.78, -5.9), (10.78, 5.9), sE), ((10.9, YN), (-10.9, YN), sN), ((-10.78, 5.9), (-10.78, -5.9), sE)):
        kit.rail_line(m, a, b, z - .17, .22, .32, color=(.14, .04, 0, .8))
        kit.frieze(m, roof, a, b, z)
    kit.moonbeam(m, (-2.2, YS, sS - .62), (2.2, YS, sS - .62), .2, .3, .05, color=(.14, .05, 0, .7))

    # -- porch rails, sides open to the wind
    for a, b in zip(GX, GX[1:]):
        if a == -2.2:
            continue
        jn.balustrade(m, (a + .26, YS, 0), (b - .26, YS, 0), h=.72, pattern="bars")
        m.box(((a + b) / 2, YS + .02, .46), (b - a - .5, .4, .06), "Timber_Worn", 0, .014, (.1, .8, 0, .7))
    for sx in (-1, 1):
        jn.balustrade(m, (sx * 10.76, YS + .26, 0), (sx * 10.76, YW - .2, 0), h=.72)

    # -- sanctuary wall: screens either side of a 2.4 m way in, plaster over
    for i, (a, b) in enumerate(zip(GX, GX[1:])):
        a_, b_ = max(a, -10.7) + .22, min(b, 10.7) - .22
        if i == 2:
            for sx in (-1, 1):
                n.box((sx * 1.33, YW, 1.36), (.16, .2, 2.72), "Timber_Lacquer", 0, .014, (.1, .4, 0, 1))
                jn.lattice(n, sx * 1.695, YW, .05, .57, 2.64, 0, "steps", False, skirt=.8), n.hull_box((sx * 1.7, YW, 1.3), (.65, .1, 2.6))
            n.box((0, YW, 2.79), (3.96, .24, .2), "Timber_Lacquer", 0, .015, DRY)
            kit.stops(n, lambda u, z, q: (u, YW - q, z), 2.4, .2, .1, 2.69, "Timber_Lacquer", color=(.1, .4, 0, 1), hang=.05)
            for q in range(5):
                jn.lattice(n, -1.584 + q * .792, YW, 2.88, .79, .31, 0, "diamond", False)
            kit.wall(n, (a_, YW), (b_, YW), 3.18, 9, .1, "Plaster_Lime", "Plaster_Lime", top=lambda u, a_=a_: U(a_ + u, YW) - .03, color=IN, in_color=IN, hull=False)
        elif i in (1, 3):
            kit.screen_bay(n, (a_, YW), (b_, YW), 0, 9, 5, .85, 2.6, "steps", False, transom=.42, upper="Plaster_Lime", top=lambda u, a_=a_: U(a_ + u, YW) - .03)
        else:
            kit.solid_bay(n, (a_, YW), (b_, YW), 0, 9, [(1.2, 2.8, 0, 2.52, "leaf")], t=.16, top=lambda u, a_=a_: min(U(a_ + u + math.copysign(q, a_), YW) for q in (0, .3, .6, .75)) - .04, color=IN, dado=.85)
    top = sN - .32
    for i, (a, b) in enumerate(zip(GX, GX[1:])):
        w = b - a - .3
        kit.solid_bay(m, (b - .15, YN + .02), (a + .15, YN + .02), 0, top, [(w / 2 - .7, w / 2 + .7, 2.0, 2.75, "bars")] if i in (1, 3) else [(w / 2 - .5, w / 2 + .5, 1.5, 2.4, "shutter")] if i in (0, 4) else [], t=.24, color=(.06, .1, .06, .3))
    for sx in (-1, 1):
        for y0, y1 in ((YW, 2.0), (2.0, YN)):
            a, b = ((sx * 10.8, y0 + .15), (sx * 10.8, y1 - .15)) if sx > 0 else ((sx * 10.8, y1 - .15), (sx * 10.8, y0 + .15))
            kit.solid_bay(m, a, b, 0, sE - .32, [(1.0, 2.1, 1.4, 2.4, "bars")] if y0 > 0 else [], t=.24, color=(.06, .12, .06, .3))
        a, b = ((sx * 6.5, YN - .1), (sx * 6.5, YW)) if sx < 0 else ((sx * 6.5, YW), (sx * 6.5, YN - .1))
        kit.solid_bay(n, a, b, 0, 9, [], t=.16, top=(lambda u, a=a, b=b: min(U(q, a[1] + (b[1] - a[1]) * u / abs(b[1] - a[1])) for q in (6.35, 6.5, 6.65)) - .04), peaks=(abs(0 - a[1]),), color=IN)
        jn.column(n, sx * 2.2, 2.0, 0, U(2.2, 2.0) - .1, r=.24, shoe="drum")

    # -- roof frame
    for x in (-6.5, -2.2, 2.2, 6.5):
        kit.truss(n, roof, x, YW if abs(x) < 6 else YW, YN - .1, sS - .1, "x", .26, .36, .05, levels=(.5,), half=5.6, centre=0)
    for y in (-3.2, 0, 3.2):
        n.beam((-7.5, y, U(0, y) - .42), (7.5, y, U(0, y) - .42), .11, .19, "Timber_Dark", .01, DRY)

    sill(n), channel(f), altar(f)
    # bronze tripod for incense on the porch axis, set west so the way in stays clear
    x, y = -1.75, -4.45
    for q in range(3):
        a = q * 2 * math.pi / 3 + .5
        f.sweep([(-.035, -.03), (.035, -.03), (.035, .03), (-.035, .03)], [(x + r_ * math.cos(a), y + r_ * math.sin(a), z) for r_, z in ((.3, 0), (.24, .1), (.22, .26), (.29, .42))], "Bronze", color=(.35, .3, 0, 1))
    f.lathe([(.12, .36), (.28, .4), (.35, .52), (.34, .66), (.29, .74), (.36, .8), (.36, .84), (.29, .84), (.28, .76), (0, .74)], (x, y, 0), "Bronze", 24, (.3, .35, 0, 1))
    for sg in (-1, 1):
        f.sweep([(-.02, -.02), (.02, -.02), (.02, .02), (-.02, .02)], [(x + sg * .33, y - .05, .78), (x + sg * .41, y - .05, .95), (x + sg * .41, y + .05, .95), (x + sg * .33, y + .05, .78)], "Bronze", color=(.3, .4, 0, 1), up=(1, 0, 0))
    f.hull_box((x, y, .42), (.7, .7, .84))
    for q in range(5):
        a = q * 1.3
        f.cylinder((x + .12 * math.cos(a), y + .12 * math.sin(a), .76), (x + .13 * math.cos(a), y + .13 * math.sin(a), .98 + .02 * q), .005, None, 5, "Timber_Pale", True, (.3, 0, 0, 1))
    L.effect("Incense", x, y, .95)
    p = kit.lantern(f, (0, .9, 4.3), .22, .46, "Paper_Lantern", 12, 1.5)
    L.light("Threshold", *p, 700, 750, 2300, True, 14)
    L.light("Room", 0, 3.4, 1.7, 300, 380, 2100, False, 8)

    dry = [(-12.4, 12.4, -7.4, 7.2, roof.eave_z)]
    ways = [([(0, -7, 0), (0, -2, 0), (.9, 1.0, 0)], 2.2), ([(-1, -3.8, 0), (-8.6, -3.4, 0)], 1.4), ([(1, -4.2, 0), (8.6, -3.6, 0)], 1.4)]
    kit.finish(m, dry, base=g, seed=61, damp=.7, moss=.8, age=1.4, loss=.8)
    kit.finish(t, dry, base=-9, seed=62)
    kit.finish(n, [(-11.6, 11.6, -6.6, 20, 9)], base=-2, seed=63, traffic=ways, age=.8, hearth=[(0, 3.4, 2.2, 2.0)])
    kit.finish(f, [(-11.6, 11.6, -6.6, 20, 9)], base=-6, seed=64)

    W = "window"
    L.room("Porch", 0, 0, 3.0, (-10.5, 10.5, -5.4, -1.9), "porch", [{"kind": "open", "side": "S", "x": 0, "y": -5.4, "width": 3.9}, {"kind": "door", "side": "N", "x": 0, "y": -1.9, "width": 2.4}, {"kind": "door", "side": "N", "x": -8.6, "y": -1.9, "width": 1.6}, {"kind": "door", "side": "N", "x": 8.6, "y": -1.9, "width": 1.6}], True, keep=[(-2.2, 2.2, -5.4, -1.9)], note="Fixed benches along the south rail")
    L.room("Sanctuary", 0, 0, 3.4, (-6.3, 6.3, -1.5, 5.6), "hall", [{"kind": "door", "side": "S", "x": 0, "y": -1.5, "width": 2.4}, {"kind": W, "side": "S", "x": -4.35, "y": -1.5, "width": 3.8, "sill": .9}, {"kind": W, "side": "S", "x": 4.35, "y": -1.5, "width": 3.8, "sill": .9}, {"kind": W, "side": "N", "x": -4.35, "y": 5.6, "width": 1.4, "sill": 2.0}, {"kind": W, "side": "N", "x": 4.35, "y": 5.6, "width": 1.4, "sill": 2.0}], True, keep=[(-2.0, 2.0, -1.5, 5.6)], altar=[0, -4.3])
    L.room("Vestry", 0, 0, 3.2, (-10.6, -6.7, -1.5, 5.6), "sleep", [{"kind": "door", "side": "S", "x": -8.6, "y": -1.5, "width": 1.6}, {"kind": W, "side": "N", "x": -8.6, "y": 5.6, "width": 1.0, "sill": 1.5}, {"kind": W, "side": "W", "x": -10.6, "y": 3.8, "width": 1.1, "sill": 1.4}])
    L.room("Oil", 0, 0, 3.2, (6.7, 10.6, -1.5, 5.6), "store", [{"kind": "door", "side": "S", "x": 8.6, "y": -1.5, "width": 1.6}, {"kind": W, "side": "N", "x": 8.6, "y": 5.6, "width": 1.0, "sill": 1.5}, {"kind": W, "side": "E", "x": 10.6, "y": 3.8, "width": 1.1, "sill": 1.4}])
    # the pair hangs above the carved sill and the bronze saddle that crosses it
    L.door("Door", "SM_Door_Lattice_120", 0, YW, .15, "S", 240, "DoubleHinged", wall=.13)
    L.door("Door", "SM_Door_Plank_80", -8.48, YW, 0, "S", 160, "DoubleHinged", wall=.16), L.door("Door", "SM_Door_Plank_80", 8.72, YW, 0, "S", 160, "DoubleHinged", wall=.16)
    L.view("approach", (-9.5, -18.5, g + 1.6), (.5, -3, 2.6), 66)
    L.view("threshold", (1.5, -7.6, g + 1.9), (-.3, 2, 1.5), 74)
    L.view("porch", (-9.6, -4.6, 1.6), (3, -2.6, 1.3), 78, inside=False)
    L.view("sanctuary", (3.6, -1.0, 1.6), (-.5, 4.4, 1.5), 80)
    L.view("out", (1.6, 3.4, 1.6), (-.4, -6, 1.0), 74)
    L.view("oblique", (22, -21, 12), (0, 0, 2.2), 50)
    return L


def relief(m, pts, w, h, mat, up, color):
    m.sweep([(-w / 2, -h), (w / 2, -h), (w * .3, h), (-w * .3, h)], pts, mat, up=up, color=color)


def sill(m):
    """The pale sill: one block 4 m long, dished by feet, a wave carved along its face."""
    y0, y1, hh = YW - .3, YW + .3, .14
    xs = np.linspace(-2.0, 2.0, 33)
    prof = lambda x: hh - .035 * math.exp(-(x / .7) ** 2)
    rows = []
    for x in xs:
        z = prof(x)
        rows.append([(x, y0, -.02), (x, y0, z - .03), (x, y0 + .03, z), (x, YW - .1, z - .008 * math.exp(-(x / .7) ** 2)), (x, YW + .1, z - .008 * math.exp(-(x / .7) ** 2)), (x, y1 - .03, z), (x, y1, z - .03), (x, y1, -.02)])
    pts = np.array(rows)
    col = np.zeros((*pts.shape[:2], 4))
    col[..., 1] = .15 + .7 * np.exp(-(pts[..., 0] / .8) ** 2)
    col[..., 0], col[..., 3] = .08, 1
    ids = m.grid(pts.transpose(1, 0, 2)[::1], "Stone_Pale", (.08, .3, 0, 1))
    m.paint(lambda p, c: np.column_stack([c[:, 0], .15 + .7 * np.exp(-(p[:, 0] / .8) ** 2), c[:, 2], c[:, 3]]), ids)
    for x, s in ((-2.0, 1), (2.0, -1)):
        r = pts[0 if s > 0 else -1]
        m.add(r if s < 0 else r[::-1], [tuple(range(len(r)))], "Stone_Pale", color=(.1, .1, 0, 1))
    m.hull_box((0, YW, hh / 2 - .02), (4.0, .6, hh))
    for k in range(3):   # shallow carved swells on the south face
        pts_ = [(x, y0 - .004, .028 + k * .03 + .011 * math.sin(x * 9 + k * 1.4)) for x in np.linspace(-1.95, 1.95, 60)]
        relief(m, pts_, .012, .006, "Stone_Pale", (0, -1, 0), (.25, .1, 0, 1))


def channel(m):
    """Bronze trough let into the floor, with raised characters worn along both lips. Nothing glows."""
    r = m.rng
    path = [(0, 3.0), (0, YW + .32)], [(0, YW - .32), (0, -3.25)], [(0, -3.25), (6.1, -3.25)]
    w, d = .13, .09
    for i, (a, b) in enumerate(path):
        a, b = np.array(a, float), np.array(b, float)
        e = kit.unit(b - a)
        s = np.array([-e[1], e[0]])
        A, B = a + (e * (.13 if i == 2 else 0)) * 0, b + (e * .13 if i == 1 else 0 * e)
        prof = [(-.2, 0.004), (-w, .012), (-w + .015, -d), (w - .015, -d), (w, .012), (.2, .004)]
        pts = np.array([[(*(p + s * q), z) for q, z in prof] for p in (A + (B - A) * t for t in np.linspace(0, 1, 9))])
        m.grid(pts.transpose(1, 0, 2) if np.cross(np.append(s, 0), np.append(e, 0))[2] < 0 else pts, "Bronze", (.25, .35, .1, 1), .02)
        ln = float(np.linalg.norm(B - A))
        u = .12
        while u < ln - .1:   # invented strokes, two to four per sign
            for sg in (-1, 1):
                c = A + e * u + s * sg * .168
                for k in range(r.randint(2, 4)):
                    o = np.array([r.uniform(-.028, .028), r.uniform(-.018, .018)])
                    ang = r.choice((0, 0, 90, 35, -35))
                    p = c + e * o[0] + s * o[1]
                    m.box((p[0], p[1], .011), (r.uniform(.022, .05), .007, .008), "Bronze", math.degrees(math.atan2(e[1], e[0])) + ang, .002, (.05, .85, 0, 1))
            u += .115
    # over the sill: a short bronze saddle, then the basin at the porch edge
    m.sweep([(-.14, 0), (.14, 0), (.14, .012), (.1, .03), (-.1, .03), (-.14, .012)], [(0, YW + .34, .0), (0, YW + .27, .125), (0, YW, .118), (0, YW - .27, .125), (0, YW - .34, 0)], "Bronze", color=(.2, .6, 0, 1))
    m.lathe([(.5, -.02), (.52, .1), (.58, .24), (.6, .3), (.5, .3), (.44, .16), (0, .12)], (6.6, -3.25, 0), "Stone_Pale", 28, (.2, .25, .1, 1))
    m.lathe([(.42, .165), (.3, .175), (0, .175)], (6.6, -3.25, 0), "Water", 20, (0, 0, 0, 1))
    m.hull_box((6.6, -3.25, .15), (1.1, 1.1, .3))


def altar(m):
    """Stepped pale stone, an upright slab with a single worn ring, and the spout where the channel begins."""
    for (w, d, z, h) in ((3.6, 1.9, .0, .2), (3.0, 1.5, .2, .2), (2.5, 1.05, .4, .5)):
        m.box((0, 4.45, z + h / 2), (w, d, h), "Stone_Pale", 0, .03, (.12, .25 if z < .3 else .12, 0, 1))
        m.hull_box((0, 4.45, z + h / 2), (w, d, h))
    m.box((0, 4.42, .94), (2.7, 1.2, .1), "Stone_Pale", 0, .03, (.12, .4, 0, 1))
    y = 4.86
    out = [(-.62, .98), (.62, .98), (.66, 2.5), (.5, 2.82), (.18, 2.98), (-.18, 2.98), (-.5, 2.82), (-.66, 2.5)]
    kit.solid(m, [(x, y - .13, z) for x, z in out], [(x, y + .13, z) for x, z in out], "Stone_Pale", (.14, .1, 0, 1), hull=True)
    ring = [(.34 * math.cos(q), y - .136, 2.12 + .34 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 41)]
    m.sweep([(-.022, -.012), (.022, -.012), (.016, .012), (-.016, .012)], ring, "Bronze", up=(0, -1, 0), color=(.2, .5, 0, 1))
    m.sweep([(-.016, -.012), (.016, -.012), (.012, .012), (-.012, .012)], [(0, y - .136, 1.78), (0, y - .136, 1.0)], "Bronze", up=(0, -1, 0), color=(.2, .4, 0, 1))
    r = m.rng
    for sx in (-1, 1):
        for i in range(9):
            for k in range(r.randint(2, 4)):
                m.box((sx * .47 + r.uniform(-.04, .04), y - .134, 1.12 + i * .13 + r.uniform(-.025, .025)), (r.uniform(.03, .07), .01, .012), "Stone_Pale", kit_y(r.choice((0, 90, 30, -30))), .002, (.5, .1, 0, 1))
    m.box((0, 3.62, .52), (.34, .5, .1), "Bronze", 0, .02, (.2, .4, 0, 1)), m.hull_box((0, 3.62, .46), (.34, .5, .22))
    m.box((0, 3.1, .02), (.5, .36, .06), "Bronze", 0, .015, (.25, .4, 0, 1))
    for sx in (-1, 1):   # plain oil lamps
        m.lathe([(.12, .99), (.13, 1.01), (.05, 1.06), (.035, 1.2), (.05, 1.28), (.12, 1.33), (.125, 1.36), (.1, 1.36), (0, 1.33)], (sx * .98, 4.25, 0), "Bronze", 16, (.25, .4, 0, 1))


def kit_y(deg):
    q = math.radians(deg)
    return np.array([[math.cos(q), 0, math.sin(q)], [0, 1, 0], [-math.sin(q), 0, math.cos(q)]])
