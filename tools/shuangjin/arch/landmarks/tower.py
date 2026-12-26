"""D6-02 Signal Tower. Battered stone base with the enclosed watch store, a braced timber stage with its landing, and an open fire
chamber on four slender posts under one hipped roof. Terrace +24, brazier +34. Every member above the terrace is sized so the
unlit chamber still shows sky from the practice court, 253 m away.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import kit
from tools.shuangjin.arch.landmarks.base import Landmark
from tools.shuangjin.arch.landmarks.teahouse import slope_rail

IN = (.1, .08, 0, 1)
OUT = (.15, .12, .05, .1)
BASE, FIRE = 3.75, 34.0


def build() -> Landmark:
    L = Landmark("D6-02", "SignalTower")
    L.trade = "Signal watch"
    m, n, f, t = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures"), L.mesh("Roof")
    g = L.grade["E"]
    fire = FIRE - L.floor
    deck = round(fire - 1.2, 3)
    plate = deck + 3.75
    roof = roofs.Roof(-3.15, 3.15, -3.15, 3.15, plate, form="hip", axis="x", over=1.3, pitch=33, curve=.42, lift=.4, sag=0, tiers=2, ridge_kind="cap", exposed=True, age=.3, moss=.2, seed="D6-02")
    roof.build(t)
    apex = float(roof.ridge_z)
    L.roofs.append((roof, -4.3, 4.3, -4.3, 4.3))
    t.lathe([(.3, apex - .25), (.34, apex - .05), (.2, apex + .06), (.16, apex + .14), (.27, apex + .3), (.3, apex + .44), (.2, apex + .62), (.09, apex + .72), (.12, apex + .8), (.05, apex + .95), (.015, apex + 1.35), (0, apex + 1.36)], (0, 0, 0), "Tile_Ridge", 18, (.25, .2, .05, 0))

    # -- battered masonry base with real thickness. Courses lean in 0.3 m over the height
    low = min(g, L.low) - .5
    lean = lambda z: 5.0 - .3 * max(0, z) / BASE
    th = .78
    door = (-.8, .8, 0, 2.52)
    slits = {"S": [(-2.6, -2.0, 1.5, 2.5), (1.9, 2.5, 1.5, 2.5)], "W": [(-.35, .35, 1.6, 2.6)], "N": [], "E": [(2.4, 2.95, 1.6, 2.5)]}
    for side, rot in (("S", 0), ("E", 90), ("N", 180), ("W", 270)):
        masonry_side(m, rot, low, lean, slits[side], door if side == "E" else None)
    quoins(m, low, lean)
    # inner lining and core
    R = 5.0 - th
    for side, a, b, holes in (("S", (-R, -R), (R, -R), [(u + R, v + R, c, d) for u, v, c, d in slits["S"]]), ("E", (R, -R), (R, R), [(R - .85, R + .85, 0, 2.52), (R + 2.4, R + 2.95, 1.6, 2.5)]), ("N", (R, R), (-R, R), []), ("W", (-R, R), (-R, -R), [(R - .35, R + .35, 1.6, 2.6)])):
        kit.wall(n, b, a, 0, BASE - .1, .06, "Stone_Rubble", "Stone_Rubble", [(2 * R - q, 2 * R - p, c, d) for p, q, c, d in holes], color=(.2, .05, 0, 1), in_color=(.4, 0, 0, 1), hull=False)
    # deep lintel, threshold and jambs
    m.box((4.62, 0, 2.7), (.84, 2.4, .38), "Stone_Pale", 0, .03, (.2, .1, .1, .5)), m.box((4.62, 0, -.042), (.86, 1.6, .1), "Stone_Step", 0, .025, (.1, .85, 0, .5))
    for y in (-.86, .86):
        m.box((4.625, y, 1.26), (.75, .13, 2.52), "Stone_Ashlar", 0, .02, (.2, .35, .05, .6))
    kit.stone_steps(m, (5.0 + 2 * .36, 0, g), (-1, 0), 2.6, 3, -g / 3, .36, base=low - g, cheeks=.34, color=(.12, .25, .1, 0))
    L.steps = {"side": "E", "rect": [5.0, -1.7, 5.9, 1.7]}
    hood = roofs.Skirt(-5, 4.86, -1.5, 1.5, 3.32, sides="E", depth=.85, pitch=24, age=.5, moss=.5, seed="D6-02h")
    hood.build(m)

    # -- watch store
    kit.flags(n, -4.2, 4.2, -4.2, 4.2, 0, "Stone_Paver", color=(.25, .15, 0, 1), size=(.7, 1.1), row=.6)
    n.box((0, 0, -.25), (9, 9, .3), "Earth", 0, 0, (.5, 0, 0, 1))
    hole = (-2.55, 3.0, 2.12, 4.0)
    # A wider, shallower girder keeps the joist seat and clears the watch room.
    beam_z, depth = BASE - .38, .26
    soffit = beam_z - depth / 2
    for x in (-2.75, 0, 2.75):
        n.beam((x, -4.4, beam_z), (x, 4.4 if abs(x) > 2.6 else 2.1, beam_z), .32, depth, "Timber_Dark", .02, IN)
    n.beam((-2.75, 2.05, beam_z), (3.2, 2.05, beam_z), .28, depth, "Timber_Dark", .02, IN)
    kit.joists(n, -4.3, 4.3, -4.3, 4.3, BASE - .12, "x", .55, .12, .16, [hole])
    kit.planks(n, -4.3, 4.3, -4.3, 4.3, BASE - .13, "y", "Timber_Dark", .28, .03, [hole], under=True, hull=False, color=(.3, 0, 0, 1))
    kit.square_post(n, 0, -.2, 0, soffit, .34, shoe=.26, color=IN)
    kit.brace(n, (0, -.2), 2.3, soffit, .8, (0, 1), color=IN), kit.brace(n, (0, -.2), 2.3, soffit, .8, (0, -1), color=IN)
    # Preserve the well and leave room for the irregular paving at both ends.
    nr, run = 22, 2.9 - hole[0]
    jn.stair(n, 2.9, 3.06, 0, BASE, 90, w=1.8, going=run / (nr - 1), rise=BASE / nr)
    slope_rail(n, (2.9, 2.12, 0), (2.9 - run, 2.12, BASE - BASE / nr))
    # oil jars niche, keeper's bench and a rack for signal flags built into the store
    n.box((-3.95, -1.2, .45), (.5, 3.4, .08), "Timber_Worn", 0, .014, (.1, .7, 0, 1)), n.hull_box((-3.95, -1.2, .24), (.5, 3.4, .48))
    for y in (-2.7, -1.2, .3):
        n.box((-3.95, y, .2), (.44, .1, .42), "Timber_Dark", 0, .012, IN)
    for z in (.5, 1.25, 2.0):
        kit.planks(n, -1.8, 1.8, -4.18, -3.6, z, "x", "Timber_Worn", .28, .045, color=(.2, .25, 0, 1), hull=False, segs=1)
    for x in (-1.8, -.6, .6, 1.8):
        for y in (-4.12, -3.64):
            n.box((x, y, 1.1), (.09, .09, 2.2), "Timber_Dark", 0, .01, IN)
    n.hull_box((0, -3.9, 1.1), (3.7, .6, 2.2))

    # -- terrace deck and parapet
    kit.flags(m, -4.62, 4.62, -4.62, 4.62, BASE, "Stone_Paver", color=(.15, .15, .15, 0), size=(.7, 1.2), row=.62, thick=.12, holes=[hole])
    for a, b, k in (((-4.7, -4.7), (4.7, -4.7), 0), ((4.7, -4.7), (4.7, 4.7), 1), ((4.7, 4.7), (-4.7, 4.7), 2), ((-4.7, 4.7), (-4.7, -4.7), 3)):
        kit.stone_run(m, a, b, BASE, BASE + .82, .3, .27, color=(.2, .1, .2, 0), out=.0, core=False)
        A, ln, eu, o, yaw = kit.facing(a, b)
        u = -.06
        while u < ln + .05:
            w = min(m.rng.uniform(1.1, 1.7), ln + .06 - u)
            m.box(A + eu * (u + w / 2) - o * .15 + (0, 0, BASE + .88), (w - .006, .42, .13), "Stone_Step", math.degrees(math.atan2(eu[1], eu[0])), .025, (.15, .35, .15, 0))
            u += w
        for q in (.25, .7):    # drain mouths
            m.box(A + eu * ln * q + o * .12 + (0, 0, BASE + .02), (.26, .3, .12), "Stone_Pale", math.degrees(math.atan2(eu[1], eu[0])), .03, (.4, .1, .4, 0))
    jn.balustrade(m, (-2.4, 2.02, BASE), (3.1, 2.02, BASE), h=.95), jn.balustrade(m, (3.1, 2.05, BASE), (3.1, 4.3, BASE), h=.95)

    # -- braced timber stage, leaning slightly inward
    z0, z1 = BASE, deck
    k = lambda z: 3.35 - .3 * (z - z0) / (plate - z0)
    legs = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
    for sx, sy in legs:
        m.box((sx * 3.35, sy * 3.35, z0 + .13), (.66, .66, .3), "Stone_Ashlar", 0, .04, (.25, .15, .25, 0))
        m.hull_box((sx * 3.3, sy * 3.3, (z0 + z1) / 2), (.34, .34, z1 - z0))
        m.beam((sx * k(z0), sy * k(z0), z0 + .26), (sx * k(z1 - .1), sy * k(z1 - .1), z1 - .1), .34, .34, "Timber_Dark", .03, OUT, up=(0, 1, 0))
        m.beam((sx * k(z1 - .1), sy * k(z1 - .1), z1 - .12), (sx * k(plate), sy * k(plate), plate - .42), .22, .22, "Timber_Dark", .022, (.3, .1, 0, .5), up=(0, 1, 0))
        m.hull_box((sx * 3.12, sy * 3.12, (z1 + plate) / 2), (.24, .24, plate - z1))
    mid = z0 + 2.38
    for q in range(4):
        r_ = kit.np.array
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][q]
        P = lambda u, z, c=c, s=s: np.array([-s * u * k(z) + c * k(z), c * u * k(z) + s * k(z), z])
        for z, h in ((z0 + .55, .2), (mid, .26), (z1 - .32, .34)):
            if z < mid and (q == 1 or q == 2):
                continue      # north and west stay open at the foot for the stair
            m.beam(P(-1.05, z), P(1.05, z), .2, h, "Timber_Dark", .016, OUT)
        lo = [(z0 + .62, mid - .12), (mid + .12, z1 - .45)]
        if q in (0, 3):      # rails and crossed braces close the east and south sides of the stage
            a_, b_ = P(-1.0, z0), P(1.0, z0)
            m.hull_box((*((a_ + b_) / 2)[:2], z0 + 1.45), (*(np.abs(b_ - a_)[:2] + .16 * np.abs(np.array([c, s]))), 2.1))
        for i, (za, zb) in enumerate(lo):
            if i == 0 and q in (1, 2):
                continue
            for sg in (-1, 1):
                off = np.array([c, s, 0]) * (.05 * sg)
                m.beam(P(-.95 * sg, za) + off, P(.95 * sg, zb) + off, .09, .17, "Timber_Dark", .012, OUT)
        # head frame of the fire chamber: thin twin beams, small braces, brackets
        m.beam(P(-1.12, plate - .52), P(1.12, plate - .52), .15, .2, "Timber_Dark", .014, (.35, .05, 0, .8))
        m.beam(P(-1.06, plate - .86), P(1.06, plate - .86), .08, .1, "Timber_Dark", .01, (.35, .05, 0, .8))
        for u in np.linspace(-.8, .8, 5):
            m.beam(P(u, plate - .82), P(u, plate - .6), .06, .06, "Timber_Dark", .008, (.35, .05, 0, .8), up=(0, 1, 0))
        for u in (-1, 0, 1):
            x, y, _ = P(u * .985, plate)
            jn.bracket(m, x, y, plate - .42, {(1, 0): 90, (0, 1): 180, (-1, 0): -90, (0, -1): 0}[(c, s)], level=1)
        for sg in (-1, 1):
            a = P(sg * .96, plate - 1.35)
            b = P(sg * .80, plate - .9)
            m.beam(a, b, .07, .1, "Timber_Dark", .01, (.35, .05, 0, .8))

    # -- stair landing stage: two flights round the north-west corner
    nr = 26
    rise = (deck - BASE) / nr
    jn.stair(m, -2.5, -1.3, BASE, BASE + 13 * rise, 0, w=1.55, going=.25, rise=rise, closed=False)
    zl = BASE + 13 * rise
    kit.planks(m, -3.28, -1.72, 1.7, 3.28, zl, "x", "Timber_Worn", .24, .055, color=(.15, .5, .05, .2))
    for y in (1.8, 3.15):
        m.beam((-3.3, y, zl - .16), (-1.7, y, zl - .16), .13, .2, "Timber_Dark", .012, OUT)
    m.beam((-1.8, 1.75, zl - .1), (-1.8, 1.75, BASE + .05), .16, .16, "Timber_Dark", .015, OUT, up=(0, 1, 0))
    jn.stair(m, -1.7, 2.5, zl, deck, -90, w=1.55, going=.25, rise=rise, closed=False)
    slope_rail(m, (-1.72, -1.3, BASE), (-1.72, 1.7, zl - rise)), slope_rail(m, (-1.7, 1.72, zl), (1.3, 1.72, deck - rise)), slope_rail(m, (-3.28, -1.3, BASE), (-3.28, 1.7, zl - rise)), slope_rail(m, (-1.7, 3.28, zl), (1.3, 3.28, deck - rise))
    jn.balustrade(m, (-3.28, 1.75, zl), (-3.28, 3.25, zl), h=.95), jn.balustrade(m, (-3.28, 3.28, zl), (-1.75, 3.28, zl), h=.95)

    # -- fire deck, cantilevered on beam ends
    D = 4.05
    hole2 = (-1.95, 1.3, 1.72, 3.3)
    kit.planks(m, -D, D, -D, D, deck, "x", "Timber_Worn", .26, .06, holes=[hole2], color=(.4, .35, .05, .3))
    for u in (-3.6, -2.4, -1.2, 0, 1.2, 2.4, 3.6):
        parts = [(-D - .12, D + .12)] if not (-1.95 < u < 1.3) else [(-D - .12, 1.7), (3.32, D + .12)]
        for a, b in parts:
            m.beam((u, a, deck - .16), (u, b, deck - .16), .15, .2, "Timber_Dark", .014, OUT)
    for y in (-3.05, 3.05 + .32, -1.0, 1.0):
        m.beam((-D + .1, y, deck - .36), (D - .1, y, deck - .36), .2, .22, "Timber_Dark", .016, OUT)
    for a, b in (((-D, -D), (D, -D)), ((D, -D), (D, D)), ((D, D), (-D, D)), ((-D, D), (-D, -D))):
        m.beam((*a, deck - .05), (*b, deck - .05), .1, .24, "Timber_Dark", .014, OUT)
        e = kit.unit(np.subtract(b, a)) * .1
        inn = np.array([-(b[1] - a[1]), b[0] - a[0]]) / (2 * D) * .12
        p, q = np.add(a, e) + inn, np.subtract(b, e) + inn
        c = (p + q) / 2
        jn.balustrade(m, (*p, deck), (*c, deck), h=.92, pattern="bars"), jn.balustrade(m, (*c, deck), (*q, deck), h=.92, pattern="bars")
    jn.balustrade(m, (-1.95, 1.68, deck), (1.3, 1.68, deck), h=.9), jn.balustrade(m, (-1.98, 1.7, deck), (-1.98, 3.3, deck), h=.9), jn.balustrade(m, (-1.95, 3.34, deck), (1.3, 3.34, deck), h=.9)

    brazier(f, deck, fire)
    L.effect("Beacon", 0, 0, fire, [80, 80, 160])
    L.light("Beacon", 0, 0, fire + .5, 9000, 3500, 1900, True, 45)
    p = kit.lantern(m, (5.35, 1.15, 2.95), .17, .34, "Paper_Lantern", 10, .2)
    L.light("Threshold", *p, 420, 600, 2300, False, 10)

    dry = [(-4.3, 4.3, -4.3, 4.3, roof.eave_z), (4.7, 5.7, -1.4, 1.4, hood.eave_z)]
    kit.finish(m, dry, base=g, seed=71, damp=.5, moss=.7, hearth=[(0, 0, fire + .2, 1.5), (0, 0, plate, 2.2)], traffic=[([(-2.5, 3, BASE), (-2.5, -1.4, BASE)], 1.2)])
    kit.finish(t, dry, base=-9, seed=72, hearth=[(0, 0, plate + .7, 3.2)])
    kit.finish(n, [(-20, 20, -20, 20, 20)], base=0, seed=73, traffic=[([(4.2, 0, 0), (3.2, 2.4, 0), (2.9, 3, 0)], 1.4)])
    kit.finish(f, dry, base=-9, seed=74, hearth=[(0, 0, fire, 1.0)])

    L.room("Store", 0, 0, 3.2, (-4.15, 4.15, -4.15, 4.15), "watch", [{"kind": "door", "side": "E", "x": 4.15, "y": 0, "width": 1.6}, {"kind": "stair", "side": "N", "x": .2, "y": 4.15, "width": 5.6, "depth": 2.1}, {"kind": "window", "side": "S", "x": -2.3, "y": -4.15, "width": .6, "sill": 1.5}, {"kind": "window", "side": "S", "x": 2.2, "y": -4.15, "width": .6, "sill": 1.5}, {"kind": "window", "side": "W", "x": -4.15, "y": 0, "width": .7, "sill": 1.6}], True, keep=[(2, 4.15, -1, 4), (-2.6, 3, 2.1, 4.1)])
    L.room("Terrace", 1, BASE, 3.8, (-4.3, 4.3, -4.3, 4.3), "porch", [], True, keep=[(-4, 4, -1.5, 4)])
    L.room("Fire", 2, deck, 2.9, (-3.9, 3.9, -3.9, 3.9), "watch", [], True, keep=[(-3.9, 3.9, -3.9, 3.9)], openAir=True, note="Leave clear: the unlit silhouette must show sky")
    L.door("Door", "SM_Door_Plank_80", 4.187, 0, 0, "E", 160, "DoubleHinged")      # on the inner face, the masonry jambs are its stop
    L.hook("smoke", 0, 0, apex + .5, "S")
    L.view("approach", (21, 11.5, g + 1.6), (0, 0, 6.9), 60)
    L.view("threshold", (8.4, -1.7, g + 1.65), (3.0, .6, 1.9), 70)
    L.view("store", (3.4, -3.3, 1.6), (-2.6, 2.4, 1.6), 82, inside=True)
    L.view("terrace", (4.2, -1.4, BASE + 1.6), (-2.4, 2.0, BASE + 2.4), 84)
    L.view("deck", (3.6, -1.6, deck + 1.6), (-2.2, 1.0, deck + 1.1), 84, inside=False)
    L.view("oblique", (17, -20, 15), (0, 0, 6.3), 52)
    L.view("far", (140, 211, 11.6 - L.floor), (0, 0, fire), 7, ground=False)
    return L


def _place(rot, u, d, z):
    q = math.radians(rot)
    e, o = (math.cos(q), math.sin(q)), (math.sin(q), -math.cos(q))
    return np.array([e[0] * u + o[0] * d, e[1] * u + o[1] * d, z])


def masonry_side(m, rot, low, lean, slits, door):
    """One battered face, stone by stone, with openings cut through and dressed."""
    r, z = m.rng, low
    rows = int(round((BASE - low) / .36))
    h = (BASE - low) / rows
    holes = list(slits) + ([door] if door else [])
    for i in range(rows):
        zc = z + h / 2
        half = lean(zc) - .02
        u = -half + .55
        while u < half - .56:
            w = min(r.uniform(.6, 1.15), half - .55 - u)
            if half - .55 - u - w < .3:
                w = half - .55 - u
            parts = kit._cut(u, u + w, zc - h / 2, zc + h / 2, [(a - .02, b + .02, c, d) for a, b, c, d in holes])
            for p, q in parts:
                d = lean(zc) - .19 + r.uniform(-.012, .012)
                tilt = math.degrees(math.atan2(.3, BASE)) if zc > 0 else 0
                m.box(_place(rot, (p + q) / 2, d, zc), (q - p - .007, .38, h - .007), "Stone_Ashlar", kit_rot(rot, tilt), .026, (.18 + r.uniform(-.05, .15), .05, .2 * r.random(), 0), (1, 0, 0))
            u += w
        z += h
    ins = [(a, b, c, d) for a, b, c, d in holes]
    for a, b, zlo, zhi in kit_rects(-4.45, 4.45, low + .02, BASE - .13, ins):   # solid core behind the facing
        m.box(_place(rot, (a + b) / 2, 4.47, (zlo + zhi) / 2), (b - a, .42, zhi - zlo), "Stone_Ashlar", rot, 0, (.6, 0, .2, .5))
        m.hull_box(_place(rot, (a + b) / 2, 4.55, (zlo + zhi) / 2), (b - a, .78, zhi - zlo), rot)
    for a, b, c, d in slits:
        m.box(_place(rot, (a + b) / 2, lean(d) - .3, d + .12), (b - a + .6, .66, .24), "Stone_Pale", rot, .025, (.2, .05, .15, 0))
        m.box(_place(rot, (a + b) / 2, lean(c) - .28, c - .08), (b - a + .5, .74, .16), "Stone_Pale", rot, .025, (.25, .1, .2, 0))
        for u in (a - .06, b + .06):
            m.box(_place(rot, u, lean(c) - .42, (c + d) / 2), (.12, .74, d - c), "Stone_Ashlar", rot, .02, (.2, .05, .1, .3))
        for u in np.linspace(a, b, 4)[1:-1]:
            m.box(_place(rot, u, lean(c) - .42, (c + d) / 2), (.03, .03, d - c), "Iron", rot + 45, 0, (.4, .1, 0, .4))


def kit_rot(rot, tilt):
    q = math.radians(tilt)
    return kit_mat(rot) @ np.array([[1, 0, 0], [0, math.cos(q), -math.sin(q)], [0, math.sin(q), math.cos(q)]])


def kit_mat(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def kit_rects(u0, u1, z0, z1, holes):
    return kit.rects(u0, u1, z0, z1, holes)


def quoins(m, low, lean):
    r = m.rng
    rows = int(round((BASE - low) / .36))
    h = (BASE - low) / rows
    for sx in (-1, 1):
        for sy in (-1, 1):
            for i in range(rows):
                zc = low + (i + .5) * h
                a, b = (1.0, .62) if i % 2 else (.62, 1.0)
                e = lean(zc) + .012
                m.box((sx * (e - a / 2), sy * (e - b / 2), zc), (a - .006, b - .006, h - .006), "Stone_Ashlar", 0, .034, (.14 + r.uniform(0, .1), .16, .12 * r.random(), 0))


def brazier(f, deck, fire):
    """Iron fire basket on a bronze-collared stone drum. The rim stands at the signal level."""
    f.lathe([(.62, deck), (.66, deck + .05), (.5, deck + .14), (.42, deck + .3), (.44, deck + .5), (.56, deck + .6), (.56, deck + .66), (0, deck + .66)], (0, 0, 0), "Stone_Ashlar", 24, (.4, .1, 0, .7))
    f.hull_box((0, 0, deck + .6), (1.2, 1.2, 1.2))
    f.lathe([(.46, deck + .30), (.5, deck + .33), (.5, deck + .42), (.46, deck + .45)], (0, 0, 0), "Bronze", 24, (.35, .3, 0, .7))
    z0, z1 = deck + .66, fire + .02
    f.lathe([(.1, z0), (.4, z0 + .04), (.66, z0 + .2), (.78, z0 + .4), (.82, z1 - .04), (.88, z1), (.88, z1 + .035), (.78, z1 + .035), (.74, z0 + .42), (.6, z0 + .25), (0, z0 + .16)], (0, 0, 0), "Iron", 28, (.55, .25, 0, .7))
    for q in range(14):   # upright bars of the basket flare like petals
        a = 2 * math.pi * q / 14
        c, s = math.cos(a), math.sin(a)
        pts = [(c * r_, s * r_, z) for r_, z in ((.83, z1 - .12), (.88, z1 + .1), (.93, z1 + .24), (1.0, z1 + .34))]
        f.sweep([(-.02, -.012), (.02, -.012), (.02, .012), (-.02, .012)], pts, "Iron", color=(.6, .2, 0, .7), up=(c, s, .1))
    for z, rr in ((z1 + .12, .89),):
        f.sweep([(-.012, -.02), (.012, -.02), (.012, .02), (-.012, .02)], [(rr * math.cos(t), rr * math.sin(t), z) for t in np.linspace(0, 2 * math.pi, 29)], "Iron", color=(.6, .2, 0, .7))
    f.hull_points([(r_ * math.cos(a), r_ * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 9)[:-1] for r_, z in ((.72, z0 + .2), (1.02, z1 + .1), (1.02, z1 + .34))])
    r = f.rng
    for i in range(16):   # laid fuel, unlit
        a = r.uniform(0, math.pi)
        d = r.uniform(-.3, .3)
        c, s = math.cos(a), math.sin(a)
        zc = z0 + .32 + i * .022
        f.cylinder((-c * .52 - s * d, -s * .52 + c * d, zc), (c * .52 - s * d, s * .52 + c * d, zc + r.uniform(-.03, .05)), r.uniform(.035, .06), None, 8, "Bark" if i % 3 else "Timber_Pale", True, (.5, .1, 0, .7))
    for x, y in ((-2.7, -2.6), (-2.35, -2.8), (-2.75, -2.2)):   # split logs kept by the rail
        for k in range(5):
            f.cylinder((x - .3, y + .02 * k, deck + .08 + k * .12), (x + .32, y - .02 * k, deck + .08 + k * .12), .06, None, 8, "Bark", True, (.3, .1, 0, .6))
        f.hull_box((x, y, deck + .31), (.66, .24, .62))
