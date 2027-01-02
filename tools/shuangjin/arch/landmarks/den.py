"""D1-01 Black-Market Den. A salt-stained net and sail loft that anyone may walk past.

The south bay opens under one great salvaged beam into a repair room. Nets hang on a frame across the back. Round their west end
a dark slip runs east to a second, low-lit threshold: the den. Its far door gives on to the quay lane and the water. The loft is
reached only by the outside stair.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.arch import joinery as jn, roofs
from tools.shuangjin.arch.landmarks import kit
from tools.shuangjin.arch.landmarks.base import Landmark

IN = (.12, .08, 0, 1)
DRY = (.18, .06, 0, 1)
Z2, PLATE = 4.0, 7.2
BASE = 1.25
RAIL = 3.2
DRYING_SAILS = ((-2.4, 1.2, 3.4, 2.5, 8, -4.6), (2.6, 2.4, 2.8, 2.1, -5, 0))


def build() -> Landmark:
    L = Landmark("D1-01", "BlackMarketDen")
    L.trade = "Net and sail repair"
    m, n, f, t = L.mesh("Shell"), L.mesh("Interior"), L.mesh("Fixtures"), L.mesh("Roof")
    # The raised south approach reaches only the centre of the opening. Seat
    # both ends of the tread and the loft foot on the surrounding quay.
    g = min(L.grade["S"], L.grade["E"], L.grade["W"])
    roof = roofs.Roof(-9.5, 9.5, -6.5, 6.5, PLATE, form="gable", axis="x", over={"S": 1.2, "N": 1.1, "E": .8, "W": 1.05}, pitch=28, curve=.28, lift=.04, sag=.16, tiers=1,
                      ridge_kind="cap", exposed=True, age=.95, moss=.8, seed="D1-01")
    roof.build(t)
    U = lambda x, y: float(roof.under(x, y))
    L.roofs.append((roof, -10.4, 10.2, -7.6, 7.5))
    # a patched lean-to keeps rain off the side door on the quay lane, and a tiled hood over the loft door
    pent = roofs.Skirt(-9.5, 9.5, 1.4, 5.4, 3.75, sides="W", depth=1.15, pitch=20, age=1, moss=.9, seed="den-w")
    pent.build(m)
    hood = roofs.Skirt(2.3, 4.6, -6.5, 6.5, Z2 + 3.02, sides="S", depth=.95, pitch=22, age=.9, moss=.8, seed="den-s")
    hood.build(m)

    # -- stone base, waterline stains, rubble repair on the west
    low = min(g, L.low) - .4
    doorS, doorW = (6.0, 13.0), (13 - 11.1 - .0, 13 - 9.1)
    for a, b, sk, mat in (((-9.5, -6.5), (9.5, -6.5), [(*doorS, 9)], "Stone_Ashlar"), ((9.5, -6.5), (9.5, 6.5), [], "Stone_Ashlar"), ((9.5, 6.5), (-9.5, 6.5), [], "Stone_Ashlar"), ((-9.5, 6.5), (-9.5, -6.5), [(1.9, 3.9, 9)], "Stone_Ashlar")):
        kit.stone_run(m, a, b, low, -.02, .5, .3, mat, color=(.35, .02, .35, 0), out=.05)
        kit.stone_run(m, a, b, -.02, BASE, .42, .33, mat, color=(.3, .04, .25, 0), out=.03, skip=sk, rough=.014, lengths=(.5, .95))
    nr = jn.stone_risers(-g, .17)
    apron = (nr - 1) * .32
    kit.stone_steps(m, (0, -6.5 - apron, g), (0, 1), 6.6, nr, -g / nr, .32, base=low - g, cheeks=0, color=(.2, .25, .2, 0))
    kit.stone_steps(m, (-9.5 - apron, 3.6, g), (1, 0), 2.2, nr, -g / nr, .32, base=low - g, cheeks=0, color=(.25, .2, .3, 0))
    L.steps = {"side": "S", "rect": [-3.4, 6.5, 3.4, round(6.5 + apron + .04, 3)]}

    # -- plaster loft over the base
    T = .26
    S = [(6.0, 13.0, 0, 3.05, "door"), (1.6, 2.8, 1.95, 2.95, "bars"), (12.1, 13.7, Z2, Z2 + 2.52, "leaf"), (2.6, 3.9, 5.25, 6.35, "shutter"), (8.2, 9.3, 5.3, 6.25, "bars"), (16.6, 17.7, 5.2, 6.3, "bars")]
    wall_split(m, (-9.46, -6.5 + T / 2), (9.46, -6.5 + T / 2), S, lambda u: PLATE)
    wall_split(m, (9.46, 6.5 - T / 2), (-9.46, 6.5 - T / 2), [(3.0, 4.2, 1.9, 2.7, "bars"), (12.4, 13.4, 1.9, 2.7, "bars"), (4.4, 6.0, 5.2, 6.4, "shutter"), (12.0, 13.2, 5.3, 6.3, "bars")], lambda u: PLATE)
    gab = lambda u: U(9.36, -6.5 + u) - .02
    wall_split(m, (9.5 - T / 2, -6.5), (9.5 - T / 2, 6.5), [(5.6, 7.4, 4.9, 6.5, "bars"), (2.0, 3.0, 1.9, 2.8, "bars")], gab, (6.5,))
    gab = lambda u: U(-9.36, 6.5 - u) - .02
    wall_split(m, (-9.5 + T / 2, 6.5), (-9.5 + T / 2, -6.5), [(2.1, 3.7, 0, 2.52, "leaf"), (5.4, 7.6, 4.7, 6.6, "open"), (10.0, 11.0, 1.9, 2.8, "bars")], gab, (6.5,))
    # loading beam over the west loft opening
    m.beam((-7.2, 0, 8.5), (-10.9, 0, 8.62), .2, .26, "Timber_Dark", .02, (.25, .1, .05, .1))
    m.beam((-9.6, 0, 7.6), (-10.55, 0, 8.45), .12, .14, "Timber_Dark", .012, (.25, .1, .05, .1))
    for s in (-1, 1):
        m.cylinder((-10.7, s * .05, 8.28), (-10.7, s * .09, 8.28), .19, .19, 16, "Timber_Worn", True, (.2, .5, 0, .1))
    m.cylinder((-10.7, -.05, 8.28), (-10.7, .05, 8.28), .13, None, 14, "Iron", True, (.4, .3, 0, .1))
    m.beam((-10.7, 0, 8.24), (-10.7, 0, 8.55), .04, .06, "Iron", .004, (.4, .2, 0, .1))
    kit.rope(m, [(-10.57, 0, 8.28), (-10.55, .02, 6.5), (-10.6, .0, 4.6)], .018)
    kit.rope(m, [(-10.83, 0, 8.28), (-9.9, -.15, 5.4)], .016, sag=.3)
    m.sweep([(.014 * math.cos(q), .014 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 7)[:-1]], [(-10.6, 0, 4.6), (-10.6, 0, 4.5), (-10.53, 0, 4.42), (-10.5, 0, 4.5), (-10.52, 0, 4.56)], "Iron", color=(.4, .3, 0, .1))

    # frame that shows through the plaster, sagging a little
    for x in (-9.42, -3.55, 3.55, 9.42):
        for y, s in ((-6.43, -1), (6.43, 1)):
            if s < 0 and abs(x) < 4:
                kit.square_post(m, x, y, 0, 3.3, .42, shoe=.3, color=(.35, .2, .1, .3))
                kit.square_post(m, min(x, 2.3), y, 3.3, PLATE - .05, .26, shoe=0, color=(.3, .1, .05, .2))
            else:
                kit.square_post(m, x, y, BASE, PLATE - .05, .26, shoe=0, color=(.3, .1, .05, .1))
    for sx in (-1, 1):   # gable ends: one rail at the loft floor, two studs, a replaced length in paler wood
        X = sx * 9.46
        m.beam((X, -6.3, Z2 - .1), (X, 6.3, Z2 - .1), .14, .3, "Timber_Dark", .016, (.3, .1, .05, .1))
        for y in (-2.9, 2.9):
            m.beam((X, y, Z2 + .05), (X, y, U(sx * 9.36, y) - .06), .13, .22, "Timber_Pale" if (sx, y) == (-1, -2.9) else "Timber_Dark", .015, (.3, .1, .05, .1), up=(0, 1, 0))
        m.beam((X, -5.6, PLATE + .1), (X, 5.6, PLATE + .1), .12, .22, "Timber_Dark", .015, (.3, .1, .05, .3))
    # the south beam: a ship's keel timber, scarfed and strapped
    pts = [(-4.6, 0), (-3, -.02), (0, -.055), (3, -.03), (4.7, .01)]
    m.sweep([(-.24, -.26), (.2, -.27), (.25, -.18), (.24, .22), (.17, .27), (-.21, .25), (-.25, .16)], [(x, -6.5, 3.3 + z) for x, z in pts], "Timber_Dark", color=(.25, .35, .05, .4))
    for x in (-1.6, -.7):
        for y in (-6.77, -6.23):
            m.box((x, y, 3.27), (.09, .02, .6), "Iron", 0, .004, (.5, .2, 0, .4))
    m.hull_box((0, -6.5, 3.3), (9.2, .5, .54))
    for sg in (-1, 1):
        kit.brace(m, (sg * 3.45, -6.45), 2.2, 3.05, .85, (-sg, 0), .15, .2, color=(.3, .3, 0, .5))
    # two of four shutters are down, one leans inside
    for x in (-1.28, 1.98):
        m.box((x, -6.4, 1.52), (.16, .2, 3.02), "Timber_Dark", 0, .014, (.25, .45, 0, .6)), m.hull_box((x, -6.4, 1.5), (.16, .2, 3.0))
    m.box((.35, -6.4, 2.62), (3.1, .16, .16), "Timber_Dark", 0, .012, (.25, .2, 0, .6)), m.box((.35, -6.4, 2.87), (3.05, .05, .36), "Timber_Worn", 0, .006, (.3, .1, 0, .6))
    for x0, x1, k in ((-3.3, -1.32, 2), (2.02, 3.3, 1)):
        w = (x1 - x0) / k
        for i in range(k):
            jn.shutter(m, x0 + (i + .5) * w, -6.4, .04, w - .01, 2.98, 0, open=0)
        m.hull_box(((x0 + x1) / 2, -6.4, 1.5), (x1 - x0, .1, 3.0))

    # -- outside stair: down along the south wall from the loft door, 1.5 m clear on brackets and posts
    zt, run = Z2, .26
    nr = math.ceil((zt - g) / .175)
    rise = (zt - g) / nr
    xl0, xl1, yo = 2.55, 4.4, -8.05
    kit.planks(m, xl0, xl1, yo - .02, -6.24, zt, "y", "Timber_Worn", .24, .06, color=(.25, .35, .1, .2), hull=True)
    for x in (xl0 + .1, xl1 - .1):
        m.beam((x, -6.4, zt - .18), (x, yo - .05, zt - .18), .16, .22, "Timber_Dark", .014, (.3, .1, .1, .3))
        jn.corbel(m, x, -6.5, zt - .29, 0, reach=1.0, drop=.95)
    kit.square_post(m, xl1 - .1, yo + .1, g, zt - .28, .2, shoe=.2, color=(.35, .2, .15, .0))
    kit.square_post(m, xl0 + .1, yo + .1, g, zt - .28, .2, shoe=.2, color=(.35, .2, .15, .0))
    jn.stair(m, xl1 + (nr - 1) * run, (yo - 6.5) / 2, g, zt, 90, w=1.5, going=run, rise=rise, closed=False)
    xf = xl1 + (nr - 1) * run
    rail(m, (xf, yo, g), (xl1, yo, zt - rise))
    jn.balustrade(m, (xl0, yo, zt), (xl1, yo, zt), h=1.0)
    jn.balustrade(m, (xl0, -6.55, zt), (xl0, yo, zt), h=1.0)
    m.beam((xl1 + (nr - 1) * run * .5, yo + .1, g), (xl1 + (nr - 1) * run * .5, yo + .1, (g + zt) / 2 - .3), .16, .16, "Timber_Dark", .012, (.35, .1, .1, 0))

    # -- floors
    kit.flags(n, -9.24, 9.24, -6.24, 1.4, 0, "Stone_Paver", color=(.3, .2, .05, 1), rough=.007, size=(.6, 1.1))
    kit.planks(n, -9.24, 9.24, 1.4, 6.24, 0, "x", "Timber_Worn", .29, color=(.25, .2, 0, 1), lift=.003)
    n.box((0, 0, -.2), (18.6, 12.6, .2), "Earth", 0, 0, (.5, 0, 0, 1))
    kit.storey_floor(n, -9.24, 9.24, -6.24, 6.24, Z2, [(-8.3, -6.7, -.8, .8)], "x", color=(.2, .15, 0, 1), jh=.24)
    # hatch for hauling sails up to the loft
    jn.balustrade(n, (-6.65, -.8, Z2), (-6.65, .8, Z2), h=.95), jn.balustrade(n, (-8.35, .85, Z2), (-6.65, .85, Z2), h=.95), jn.balustrade(n, (-8.35, -.85, Z2), (-6.65, -.85, Z2), h=.95)

    # -- heavy inner frame
    for x in (-5.2, 0, 5.2):
        for y in (-1.9, 2.3):
            if (x, y) == (0, -1.9):
                continue
            kit.square_post(n, x, y, 0, Z2 - .55, .3, shoe=.24, color=IN)
            jn.corbel(n, x, y + .15, Z2 - .55, 180, reach=.55, drop=.45), jn.corbel(n, x, y - .15, Z2 - .55, 0, reach=.55, drop=.45)
        n.beam((x, -6.3, Z2 - .42), (x, 6.3, Z2 - .42), .26, .32, "Timber_Dark", .02, DRY)
    n.beam((-5.2, -1.9, Z2 - .64), (5.2, -1.9, Z2 - .64), .24, .26, "Timber_Dark", .02, DRY)
    # The repair net and the two lamps hang from rails let into the girders.
    for x, y, z in ((-5.2, -1.0, RAIL), (-5.2, -3.6, 3.3), (0, 5.4, RAIL)):
        n.beam((x, y, z + .12), (x + 5.2, y, z + .12), .14, .24, "Timber_Dark", .01, DRY)

    # -- net partition: standing frame, three layers of net, floats, one net half mended
    net_frame(n, -4.6, 3.6, 0.0)
    # -- plank wall of the den with its second threshold, and a dog-leg screen that hides the light
    kit.solid_bay(n, (-9.2, 2.3), (9.2, 2.3), 0, Z2 - .3, [(12.0, 13.7, 0, 2.52, "leaf"), (6.2, 6.9, 1.45, 1.7, "open")], "Timber_Dark", "Timber_Worn", t=.12, color=(.3, .1, 0, 1), in_color=(.2, .1, 0, 1))
    kit.solid_bay(n, (4.9, 2.2), (4.9, -.6), 0, Z2 - .3, [], "Timber_Dark", "Timber_Dark", t=.1, color=(.3, .1, 0, 1))
    # store room in the south-east for honest rope
    kit.solid_bay(n, (4.9, -.6), (9.2, -.6), 0, Z2 - .3, [], "Timber_Worn", "Timber_Worn", t=.1, color=IN)
    kit.solid_bay(n, (4.9, -.6), (4.9, -6.2), 0, Z2 - .3, [(1.8, 3.5, 0, 2.52, "leaf")], "Timber_Worn", "Timber_Worn", t=.1, color=IN)
    # exit lobby of the den toward the quay lane
    kit.solid_bay(n, (-5.2, 6.2), (-5.2, 2.4), 0, Z2 - .3, [(1.4, 3.1, 0, 2.52, "door")], "Timber_Worn", "Timber_Dark", t=.1, color=IN)

    # -- den fixtures: broker's cage and counter, brazier niche, floor trap over the drain
    jn.counter(f, (4.9, 4.7), (1.1, 4.7), 0, 1.0)
    L.counters.append({"room": "D1-01_Den", "from": [1.1, -4.7], "to": [4.9, -4.7], "top": 1.0, "faces": "S"})
    for i in range(20):   # bars above the counter with a passing slot
        x = 1.15 + i * .197
        if 7 <= i <= 9:
            f.cylinder((x, 4.7, 1.36), (x, 4.7, 2.5), .016, None, 7, "Iron", True, (.3, .4, 0, 1))
        else:
            f.cylinder((x, 4.7, 1.0), (x, 4.7, 2.5), .016, None, 7, "Iron", True, (.3, .3, 0, 1))
    f.beam((1.0, 4.7, 2.55), (5.0, 4.7, 2.55), .12, .14, "Timber_Dark", .012, DRY)
    f.beam((2.45, 4.7, 1.36), (3.0, 4.7, 1.36), .05, .05, "Iron", .004, (.3, .5, 0, 1))
    for x in (1.0, 5.0):
        f.box((x, 4.7, 1.3), (.14, .14, 2.6), "Timber_Dark", 0, .012, DRY)
        f.beam((x, 4.7, 2.55), (x, 6.2, 2.55), .1, .12, "Timber_Dark", .01, DRY)
    f.hull_box((3.0, 4.7, 1.8), (4.0, .1, 1.5))
    f.box((-1.8, 4.6, -.003), (1.3, 1.1, .03), "Timber_Dark", 2, .006, (.4, .5, 0, 1))    # trap
    for x in (-2.25, -1.35):
        f.box((x, 4.6, .016), (.05, 1.0, .01), "Iron", 2, .002, (.4, .5, 0, 1))
    f.lathe([(.04, .0), (.16, .02), (.12, .1), (.09, .25), (.2, .34), (.3, .46), (.32, .56), (.29, .56), (.2, .44), (0, .42)], (6.8, 3.5, 0), "Iron", 18, (.4, .2, 0, 1))
    f.lathe([(.27, .5), (.15, .53), (0, .55)], (6.8, 3.5, 0), "Ember", 14, (.2, 0, 0, 1))
    f.hull_box((6.8, 3.5, .28), (.55, .55, .56))
    # trestle for sail work under the south beam
    for x in (-3.9, -1.5):
        for y in (-4.2, -3.5):
            f.beam((x, y - .1 * (1 if y < -3.9 else -1), 0), (x, y, .74), .08, .1, "Timber_Dark", .01, IN)
        f.beam((x, -4.4, .74), (x, -3.3, .74), .1, .1, "Timber_Dark", .01, IN)
    kit.planks(f, -4.5, -.9, -4.4, -3.3, .85, "x", "Timber_Worn", .27, .055, color=(.15, .5, 0, 1), hull=False)
    f.hull_box((-2.7, -3.85, .43), (3.6, 1.1, .86))

    # -- roof frame seen from the loft, sail cloth drying on the ties
    for x in (-9.2, -4.6, 0, 4.6, 9.2):
        if abs(x) < 9:
            for y in (-6.2, 6.2):
                kit.square_post(n, x, y, Z2, U(x, y) - .12, .22, shoe=0, color=IN)
        # Raise the tie between the posts without moving the ridge. Short
        # sloping shoulders return it to the original seats under the eaves.
        tie = Z2 + 3.36
        kit.truss(n, roof, x, -5.8, 5.8, tie, "x", .24, .24, .03, levels=(.5,), half=6.3)
        for s in (-1, 1):
            n.beam((x, s * 5.76, tie), (x, s * 6.24, PLATE - .12), .2, .18, "Timber_Dark", .012, DRY)
    for y in (-3.15, 0, 3.15):
        z = U(0, y)
        n.beam((-9.2, y, z - .5 if y == 0 else z - .4), (9.2, y, z - .5 if y == 0 else z - .4), .1, .18, "Timber_Dark", .01, DRY)
    # The dressed sail and net meet the underside of the rails. The two
    # separate drying rods are slung from opposite ties at their ends.
    for x, y in ((0, -3.6), (4.6, 1.6)):
        n.beam((-4.6, y, Z2 + RAIL + .07), (x, y, Z2 + RAIL + .07), .12, .14, "Timber_Dark", .01, DRY)
    for x, y, w, h, yaw, left in DRYING_SAILS:
        kit.banner(f, x, y, PLATE - .3, w, h, yaw, "Cloth_Sail")
        f.hull_box((x, y, PLATE - .3 - h + .3), (w, .1, .7), yaw)       # the batten along the foot. The cloth above it gives way
        a = math.radians(yaw)
        for end, seat in ((-.53, left), (.53, left + 4.6)):
            u, v = x + end * w * math.cos(a), y + end * w * math.sin(a)
            kit.rope(n, [(u, v, PLATE - .3), (seat, v, tie)], .011)
    kit.solid_bay(n, (5.4, 6.2), (5.4, .6), Z2, PLATE - .2, [(3.4, 5.1, Z2, Z2 + 2.4, "open")], "Timber_Worn", "Timber_Worn", t=.1, color=IN)
    kit.solid_bay(n, (5.4, .6), (9.2, .6), Z2, PLATE - .2, [], "Timber_Worn", "Timber_Worn", t=.1, color=IN)

    # -- light: one shielded lamp past the second threshold, one honest lamp over the trestle
    p = kit.lantern(f, (-2.7, -3.6, 3.3), .16, .3, "Paper_Lantern", 10, .8)
    L.light("Threshold", *p, 500, 650, 2300, False, 10)
    p = kit.lantern(f, (3.0, 5.4, 3.2), .15, .3, "Paper_Lantern", 10, .7)
    L.light("Room", *p, 650, 600, 2100, True, 10)
    # the quay side after dark: one hooded lamp at the corner where the lane turns to the side door. The door itself stays in shadow
    p = kit.hooded_lamp(m, (-9.6, -5.35, 3.0), (-1, 0), .55)
    L.light("Street", *p, 380, 650, 2050, True, 5)
    L.light("Hearth", 6.8, 3.5, .8, 260, 350, 1800, False, 14)
    L.effect("Hearth", 6.8, 3.5, .55)
    L.effect("Dust", -1, -3.5, 2.0, [350, 200, 120])

    dry = [(-10.55, 10.3, -7.7, 7.6, roof.eave_z), (-10.7, -9.4, 1.4, 5.4, pent.eave_z), (2.3, 4.6, -7.45, -6.4, hood.eave_z)]
    ways = [([(0, -6.5, 0), (-1, -2.2, 0), (-5.6, -1, 0), (-5.6, 1.2, 0), (3.6, 1.2, 0), (3.6, 3.4, 0)], 1.5), ([(3.6, 3.4, 0), (-4, 3.4, 0), (-9.4, 3.6, 0)], 1.4), ([(-2.7, -5.2, 0), (-1, -2.6, 0)], 1.6),
            ([(3.4, -6.4, Z2), (3.0, 0, Z2), (-6, -2, Z2)], 1.6)]
    kit.finish(m, dry, base=g, seed=11, damp=.9, moss=.8, age=2.0, tide=g + .55, foot=BASE, loss=1.35)
    kit.finish(t, dry, base=-9, seed=12)
    kit.finish(n, [(-20, 20, -20, 20, 20)], base=g, seed=13, traffic=ways, age=1.4)
    kit.finish(f, [(-20, 20, -20, 20, 20)], base=-3, seed=14, hearth=[(6.8, 3.5, .8, 1.3)])

    W = "window"
    L.room("Repair", 0, 0, RAIL, (-9.2, 4.8, -6.2, -.1), "workshop", [{"kind": "open", "side": "S", "x": .3, "y": -6.2, "width": 3.0, "head": 2.55}, {"kind": W, "side": "S", "x": -7.3, "y": -6.2, "width": 1.2, "sill": 1.95}, {"kind": W, "side": "W", "x": -9.2, "y": -4.0, "width": 1.0, "sill": 1.9}, {"kind": "door", "side": "E", "x": 4.8, "y": -3.25, "width": 1.7}], True, keep=[(-1.2, 1.8, -6.2, -1), (-6.4, -4.7, -2.6, 2.2)])
    L.room("Slip", 0, 0, 3.4, (-9.2, 4.8, .2, 2.2), "stair", [{"kind": "open", "side": "S", "x": -5.6, "y": .2, "width": 1.7}, {"kind": "door", "side": "N", "x": 3.65, "y": 2.2, "width": 1.7}], keep=[(-6.5, 4.8, .2, 2.2)], note="Unlit passage behind the nets")
    L.room("Rope", 0, 0, 3.4, (5.0, 9.2, -6.2, -.7), "store", [{"kind": "door", "side": "W", "x": 5.0, "y": -3.25, "width": 1.7}, {"kind": W, "side": "E", "x": 9.2, "y": -4, "width": 1, "sill": 1.9}])
    L.room("Den", 0, 0, 3.4, (-5.1, 9.2, 2.4, 6.2), "shop", [{"kind": "door", "side": "S", "x": 3.65, "y": 2.4, "width": 1.7}, {"kind": "door", "side": "W", "x": -5.1, "y": 3.95, "width": 1.7}, {"kind": W, "side": "N", "x": 5.9, "y": 6.2, "width": 1.2, "sill": 1.9}], keep=[(-5.1, 5, 2.4, 4.3)])
    L.room("QuayDoor", 0, 0, 3.4, (-9.2, -5.3, 2.4, 6.2), "stair", [{"kind": "door", "side": "W", "x": -9.2, "y": 3.6, "width": 1.6}, {"kind": "door", "side": "E", "x": -5.3, "y": 3.95, "width": 1.7}])
    L.room("Loft", 1, Z2, RAIL, (-9.2, 5.3, -6.2, 6.2), "workshop", [{"kind": "door", "side": "S", "x": 3.4, "y": -6.2, "width": 1.6}, {"kind": "open", "side": "W", "x": -9.2, "y": 0, "width": 2.2, "sill": .7}, {"kind": W, "side": "S", "x": -6.25, "y": -6.2, "width": 1.3, "sill": 1.25}, {"kind": W, "side": "N", "x": 4.3, "y": 6.2, "width": 1.6, "sill": 1.2}], True, void=[-8.3, -.8, -6.7, .8])
    L.room("Tally", 1, Z2, 3.2, (5.5, 9.2, .7, 6.2), "office", [{"kind": "open", "side": "W", "x": 5.5, "y": 1.95, "width": 1.7}])
    kit.stops(m, lambda u, z, q: (.35 + u, -6.4 - q, z), 3.0, .2, 0, 2.54, color=(.25, .45, 0, .6))
    L.door("Door", "SM_Door_Gate_150", 0.35, -6.4, 0, "S", 300, "CourtyardGate", wall=.13)
    # 1.6 m wide, so that the south leaf stays clear of the plank wall at y = 2.3
    L.door("BackDoor", "SM_Door_Plank_80", -9.37, 3.6, 0, "W", 160, "DoubleHinged", wall=.26)
    L.door("InteriorDoor", "SM_Door_Plank_80", 3.65, 2.3, 0, "S", 160, "DoubleHinged", wall=.12)
    # south of the frame post at (5.2, -1.9)
    L.door("InteriorDoor", "SM_Door_Plank_80", 4.9, -3.25, 0, "W", 160, "DoubleHinged", wall=.1)
    L.door("UpperDoor", "SM_Door_Plank_80", 3.44, -6.37, Z2, "S", 160, "DoubleHinged", wall=.26)
    L.hook("lantern", 3.4, -6.9, 2.9, "S"), L.hook("sign", -4.4, -6.7, 2.7, "S")
    L.view("approach", (-7.5, -17.5, g + 1.6), (.5, -5, 3.4), 66)
    L.view("threshold", (1.6, -8.4, g + 1.7), (-1.6, 0, 1.5), 74)
    L.view("repair", (3.9, -5.6, 1.6), (-5.5, .3, 1.5), 78)
    L.view("slip", (-5.9, .9, 1.6), (3.6, 1.6, 1.4), 74)
    L.view("den", (-4.2, 3.0, 1.6), (4.2, 5.0, 1.3), 76)
    L.view("loft", (4.4, -5.2, Z2 + 1.6), (-7, 2, Z2 + 1.6), 78)
    L.view("oblique", (-22, -20, 13), (0, 0, 3.2), 50)
    L.view("quay", (-20, -1, g + 1.6), (-1, -17, 1.5), 78, inside=False)
    L.view("side", (-20, 7, g + 1.6), (-8, 1, 4.0), 58)
    return L


def wall_split(m, a, b, ops, top, peaks=()):
    """Plaster above the stone base with every opening framed; boards show where the plaster has gone."""
    kit.solid_bay(m, a, b, 0, PLATE, ops, "Plaster_Lime", "Plaster_Damp", t=.26, top=top, peaks=peaks, color=(.18, .12, .05, 0), in_color=(.25, .1, 0, 1))


def rail(m, a, b, h=.95):
    from tools.shuangjin.arch.landmarks.teahouse import slope_rail
    slope_rail(m, a, b, h)


def net_frame(m, x0, x1, y):
    """Standing drying frame hung with overlapping nets. Real cords, cut into diamond mesh."""
    z1 = 3.15
    for x in np.linspace(x0, x1, 4):
        m.cylinder((x, y, 0), (x + .02, y, z1 + .15), .06, .05, 10, "Timber_Worn", True, (.2, .3, 0, 1))
    for z in (z1, .22):
        m.cylinder((x0 - .2, y, z), (x1 + .2, y, z - .03), .042, .038, 8, "Bamboo", True, (.2, .3, 0, 1))
    m.hull_box(((x0 + x1) / 2, y, z1 / 2), (x1 - x0, .12, z1))
    r = m.rng
    for layer, (a, b, zlo, off, cell, mat) in enumerate(((x0, x1, .25, .07, .17, "Rope"), (x0 + .8, x0 + 4.6, .9, .16, .13, "Straw"), (x1 - 3.4, x1 + .1, .5, -.09, .15, "Rope"))):
        h = z1 - zlo
        nx, nz = int((b - a) / cell), int(h / cell)
        ph = r.uniform(0, 6)

        def pos(u, v):
            sag = .22 * math.sin(math.pi * u / nx) * (1 - v / nz)
            return (a + u * cell + .03 * math.sin(v * .8 + ph), y + off + .05 * math.sin(u * .55 + ph + v * .15) * (1.1 - v / nz), zlo + v * cell - sag * (.4 + .6 * (1 - v / nz)))
        for v in range(nz):
            for u in range(nx):
                if (u + v) % 2:
                    continue
                if layer == 1 and (u - nx * .6) ** 2 + (v - nz * .45) ** 2 < 6:   # the tear being mended
                    continue
                p = pos(u + .0, v)
                for du in (-1, 1):
                    if 0 <= u + du <= nx:
                        strand(m, p, pos(u + du, v + 1), mat)
                        if v + 2 <= nz:
                            strand(m, pos(u + du, v + 1), pos(u, v + 2), mat)
    for i in range(16):
        x = x0 + .3 + i * (x1 - x0 - .6) / 15
        m.lathe([(0, 0), (.045, .02), (.06, .06), (.045, .1), (0, .12)], (x, y + .13, .28 + .12 * abs(math.sin(i * 1.7))), "Timber_Pale", 8, (.2, .4, 0, 1))


def strand(m, p, q, mat, r=.0065):
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = q - p
    s = np.cross(d, (0, 1, 0))
    s = s / np.linalg.norm(s) * r
    o = np.array([0, r, 0])
    v = [p + s, p - s * .5 + o, p - s * .5 - o, q + s, q - s * .5 + o, q - s * .5 - o]
    m.add(v, [(0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], mat, color=(.2, .1, 0, 1))
