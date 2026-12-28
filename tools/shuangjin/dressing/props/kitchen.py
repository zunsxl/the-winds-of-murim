"""Cooking, serving, medicine and altar goods."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403
from tools.shuangjin.dressing.props.goods import _rx, _ry, bowl, fish, teapot

T, FU = "Trade", "Furniture"


def bricks(m, x0, x1, y0, y1, z0, z1, face="S", mat="Brick_Grey", course=.09, length=.3, col=(.3, .1, 0, 1)):
    """A coursed face in running bond on a solid core."""
    m.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0 - .01, y1 - y0 - .01, z1 - z0), mat, 0, .004, col)
    n = max(1, round((z1 - z0) / course))
    h = (z1 - z0) / n
    for side in face:
        a0, a1 = (x0, x1) if side in "SN" else (y0, y1)
        for k in range(n):
            a = a0 - (length / 2 if k % 2 else 0)
            while a < a1 - .01:
                p, q = max(a, a0) + .003, min(a + length, a1) - .003
                a += length
                if q - p < .03:
                    continue
                c = list(col)
                c[0] = min(1, c[0] + m.rng.uniform(0, .25))
                o = m.rng.uniform(-.002, .003)
                z = z0 + h * (k + .5)
                if side in "SN":
                    m.box(((p + q) / 2, (y0 - o) if side == "S" else (y1 + o), z), (q - p, .02, h - .007), mat, 0, 0, c)
                else:
                    m.box(((x0 - o) if side == "W" else (x1 + o), (p + q) / 2, z), (.02, q - p, h - .007), mat, 0, 0, c)


@prop("Stove_Range", FU, hull="box", smoke=(0, .3, 1.5), light=(-.35, -.42, .2))
def _(m):
    """Brick range with two sunk pans, fire mouths below, soot fanning up the splash wall."""
    w, d, h = 1.8, .84, .76
    for x0, x1 in ((-w / 2, -.62), (-.22, .22), (.62, w / 2)):
        bricks(m, x0, x1, -d / 2, d / 2, 0, h - .05, "S")
    bricks(m, -w / 2, w / 2, d / 2 - .2, d / 2, 0, 1.35, "SWE")
    m.box((0, -.02, .42), (w - .04, d - .14, .02), INK, 0, 0, SOOT)
    for x in (-.42, .42):
        m.box((x, -d / 2 + .02, .62), (.42, .1, .16), "Stone_Ashlar", 0, .01, (.7, .1, 0, 1))
        m.box((x, -.1, .03), (.38, .5, .05), INK, 0, 0, SOOT)
        for i in range(7):
            a = m.rng.uniform(-.5, .5)
            m.cylinder((x + m.rng.uniform(-.12, .12), -.44 - .1 * (i % 3 == 0), .08 + .02 * (i % 3)), (x + a * .2, .05, .1), .02, .024, 6, "Bark", color=SOOT)
        for i in range(8):
            blob(m, (x + m.rng.uniform(-.14, .14), m.rng.uniform(-.25, .05), .075), .035, "Ember" if x < 0 and i % 2 else INK, 5, squash=.6)
    for x in (-.42, .42):                                         # slab top cut round each pan
        n = 24
        v, f = [], []
        for z in (h, h - .05):
            for i in range(n):
                a = 2 * math.pi * i / n + math.pi / n
                k = 1 / max(abs(math.cos(a)), abs(math.sin(a)))
                v += [(x + .275 * math.cos(a), -.1 + .275 * math.sin(a), z), (x + max(-.448, min(.448, .46 * k * math.cos(a))), -.1 + max(-.325, min(.325, .46 * k * math.sin(a))), z)]
        for i in range(n):
            j = (i + 1) % n
            f += [(2 * i, 2 * i + 1, 2 * j + 1, 2 * j), (2 * n + 2 * i, 2 * n + 2 * j, 2 * n + 2 * j + 1, 2 * n + 2 * i + 1),
                  (2 * i + 1, 2 * n + 2 * i + 1, 2 * n + 2 * j + 1, 2 * j + 1), (2 * i, 2 * j, 2 * n + 2 * j, 2 * n + 2 * i)]
        m.add(v, f, "Stone_Ashlar", color=(.55, .3, 0, 1))
        pot(m, [(.05, h - .13), (.19, h - .08), (.27, h + .004), (.3, h + .035)], (x, -.1, 0), IRON, .008, 22, 3, col=(.7, .3, 0, 1))
    disc(m, (-.42, -.1, h - .03), .24, "Water")
    m.lathe([(.29, h + .035), (.27, h + .07), (.1, h + .11), (.03, h + .115), (.035, h + .15), (.001, h + .155)], (.42, -.1, 0), WORN, 18, (.4, .4, 0, 1))

    def soot(p, c):
        c[:, 0] = np.maximum(c[:, 0], np.clip(1 - np.abs(np.abs(p[:, 0]) - .42) / .34, 0, 1) * (p[:, 1] > .1) * .85)
        return c
    m.paint(soot)
    m.top(-.18, -.35, .18, .16, h)


@prop("Stove_Clay", FU, hull="box", smoke=(0, 0, .5), light=(0, -.18, .15))
def _(m):
    """Portable tea stove, mouth to the front, kettle just off the boil."""
    n, prof = 20, [(.15, 0), (.17, .05), (.185, .22), (.17, .33), (.185, .36)]
    v = [(r * math.cos(2 * math.pi * (i + .5) / n - math.pi / 2), r * math.sin(2 * math.pi * (i + .5) / n - math.pi / 2), z) for r, z in prof for i in range(n)]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(4) for i in range(n) if not (k == 1 and i in (n - 2, n - 1, 0))]
    m.add(v, f, BROWN, color=(.45, .2, 0, 1))
    m.lathe([(.185, .36), (.16, .355), (.145, .2), (.001, .19)], (0, 0, 0), BROWN, 20, SOOT)
    for i in range(9):
        a = i * 2.4
        blob(m, (.03 * math.sqrt(i) * math.cos(a), .03 * math.sqrt(i) * math.sin(a), .215), .034, "Ember" if i % 3 else INK, 5, squash=.6)
    m.box((0, -.05, .09), (.1, .2, .06), "Ember", 0, 0, IN)
    for i in range(3):
        a = 2 * math.pi * i / 3
        m.box((.16 * math.cos(a), .16 * math.sin(a), .375), (.03, .03, .04), BROWN, math.degrees(a), .004, IN)
    q = Prop("q")
    q.rng = m.rng
    REG["Kettle"]["fn"](q)
    m.merge(q, (0, 0, .39), 30)


@prop("Table_Chopping", FU, hull="box")
def _(m):
    """Round block set into a bench: cleaver standing in the wood, spring onions half cut."""
    planks(m, (0, 0, .76), (1.3, .6, .05), 3, "x", WORN, col=(.3, .7, 0, 1))
    four_legs(m, 1.3, .6, 0, .735, .075, .03, .01, DARK)
    rails(m, 1.3, .6, .22, .03, .045, .03, .075, DARK)
    planks(m, (0, 0, .25), (1.1, .45, .02), 4, "x", WORN, gap=.01)
    m.lathe([(.001, .785), (.2, .785), (.21, .8), (.205, .87), (.19, .88), (.001, .872)], (-.28, 0, 0), PALE, 20, (.3, .8, 0, 1))
    m.box((-.3, .03, .955), (.006, .2, .12), IRON, 14, .001, (.1, .7, 0, 1))
    m.cylinder((-.275, -.07, .99), (-.24, -.19, 1.0), .013, .015, 8, PALE, color=HAND)
    for i in range(12):
        x, y = -.18 + m.rng.uniform(-.05, .05), -.08 + m.rng.uniform(-.04, .05)
        m.cylinder((x, y, .876), (x + .008, y + .008, .884), .006, .006, 5, "Moss", color=IN)
    for i in range(7):
        m.cylinder((.12, -.14 + .02 * i, .795), (.52, -.17 + .03 * i, .797), .0065, .003, 5, "Moss", color=IN)
        m.cylinder((.12, -.14 + .02 * i, .795), (.05, -.135 + .018 * i, .795), .0075, .0085, 5, FLAX, color=IN)
    m.top(.15, -.02, .6, .25, .785)
    m.top(-.5, -.2, .5, .2, .26)


@prop("Steamer_Stack", T, steam=(0, 0, .5))
def _(m):
    """Four bamboo tiers, lid ajar."""
    steamer(m, (0, 0, 0), 4)
    lid(m, (.03, .01, .39), 7)


def steamer(m, c, tiers, r=.24):
    for i in range(tiers):
        z = c[2] + i * .095
        o = (c[0] + m.rng.uniform(-.006, .006), c[1] + m.rng.uniform(-.006, .006), z)
        m.lathe([(r - .012, 0), (r, .0), (r, .085), (r - .012, .085), (r - .012, 0)], o, BAMBOO, 22, (.25, .3, 0, 1))
        for zz in (.012, .073):
            m.lathe([(r, -.012), (r + .007, -.008), (r + .007, .008), (r, .012)], (o[0], o[1], z + zz), CANE, 22, (.2, .3, 0, 1))
        for k in range(7):
            x = -r * .84 + 1.68 * r * k / 6
            hw = math.sqrt(max(0, (r - .014) ** 2 - x * x))
            m.box((o[0] + x, o[1], z + .014), (.02, 2 * hw, .006), BAMBOO, 0, 0, IN)


def lid(m, c, tilt=0, r=.25):
    q = Prop("q")
    q.rng = m.rng
    q.lathe([(r, 0), (r + .004, .02), (r * .7, .055), (r * .1, .075), (.001, .076)], (0, 0, 0), CANE, 22, IN)
    for k in range(3):
        torus(q, (0, 0, .024 + .018 * k), r * (.96 - .25 * k), .005, BAMBOO, n=22, k=4)
    torus(q, (0, 0, .09), .03, .006, CANE, axis="y", n=10, k=5)
    m.merge(q, c, _ry(tilt))


def bun(m, c, r=.045):
    m.lathe([(r * .8, 0), (r, r * .35), (r * .85, r * .85), (r * .4, r * 1.15), (r * .12, r * 1.1), (.001, r * 1.2)], c, FLAX, 10, (0, 0, 0, 1))


@prop("Steamer_Open", T, steam=(0, 0, .3))
def _(m):
    """Two tiers, the top one half sold, lid leaned beside."""
    steamer(m, (0, 0, 0), 2)
    for i in range(9):
        if i in (2, 5, 6):
            continue
        a, q = i * 2.4, .068 * math.sqrt(i)
        bun(m, (q * math.cos(a), q * math.sin(a), .113))
    q = Prop("q")
    q.rng = m.rng
    lid(q, (0, 0, 0))
    m.merge(q, (.3, .02, .2), _ry(78))


@prop("Noodle_Board", T)
def _(m):
    """Floured board, rolled dough, a fan of cut noodles and the pin left on the sheet."""
    m.box((0, 0, .015), (.9, .5, .03), PALE, 0, .006, HAND)
    disc(m, (-.18, .02, .031), .22, FLAX, n=22, dome=.004, rough=.002)
    m.cylinder((-.38, -.12, .058), (.02, .12, .058), .02, .02, 9, WORN, color=HAND, rings=2, bulge=.2)
    for i in range(26):
        x = .12 + .012 * i
        w = m.rng.uniform(-.02, .02)
        cord(m, [(x, -.18 + w, .034), (x + m.rng.uniform(-.012, .012), 0, .037), (x + .01, .17 + w, .034)], .0028, FLAX, 4)
    for x, y in ((.36, .14), (.3, .19)):
        blob(m, (x, y, .06), .035, FLAX, 7, squash=.6, jitter=.05)


@prop("Noodle_Rack", T, hull="box")
def _(m):
    """Drying gallows hung with loops of fresh noodles."""
    for s in (-1, 1):
        m.beam((s * .55, 0, .04), (s * .55, 0, 1.5), .045, .045, WORN, .006, IN, up=(0, 1, 0))
        m.box((s * .55, 0, .03), (.06, .5, .06), WORN, 0, .01, IN)
    for y, z in ((-.13, 1.42), (.13, 1.3)):
        m.cylinder((-.6, y, z), (.6, y, z), .013, .013, 7, BAMBOO, color=HAND)
        for s in (-1, 1):
            m.beam((s * .55, 0, z - .02), (s * .55, y * 1.2, z - .02), .025, .025, WORN, .004, IN)
        for i in range(34):
            x = -.48 + i * .029
            if .1 < x < .24 and y < 0:
                continue
            L = m.rng.uniform(.68, .8)
            for q in (-.014, .014):
                m.sweep([(-.0035, -.0015), (.0035, -.0015), (.0035, .0015), (-.0035, .0015)], [(x, y + q * .4, z + .013), (x, y + q, z - .02), (x + m.rng.uniform(-.006, .006), y + q * .7, z - L)], FLAX, color=(.05, 0, 0, 1), up=(0, 1, 0))


@prop("Dumpling_Tray", T)
def _(m):
    m.box((0, 0, .01), (.62, .4, .02), BAMBOO, 0, .004, IN)
    for s in (-1, 1):
        m.box((0, s * .2, .022), (.64, .014, .036), WORN, 0, .003, IN)
        m.box((s * .31, 0, .022), (.014, .4, .036), WORN, 0, .003, IN)
    for i in range(8):
        for k in range(5):
            if i > 5 and k < 3:
                continue
            c = np.array([-.265 + i * .075, -.15 + k * .075, .02])
            n = 7                                                # crescent with a pleated crest
            v = []
            for q in range(n):
                a = math.pi * q / (n - 1)
                p = c + (.031 * math.cos(a), .008 - .01 * math.sin(a), 0)
                fat = .018 * math.sin(a) + .003
                v += [p + (0, -fat, 0), p + (0, fat, 0), p + (0, .002 * (-1) ** q, .012 + .022 * math.sin(a))]
            f = []
            for q in range(n - 1):
                a, b = 3 * q, 3 * q + 3
                f += [(a, b, b + 2, a + 2), (b + 1, a + 1, a + 2, b + 2), (a + 1, b + 1, b, a)]
            f += [(0, 2, 1), (3 * n - 3, 3 * n - 2, 3 * n - 1)]
            m.add(v, f, FLAX, color=(.05, 0, 0, 1))


@prop("Wok_Hung", T, mount="wall")
def _(m):
    """Iron pans, ladles and a strainer on a smoke-blackened rail."""
    m.beam((-.7, -.03, 0), (.7, -.03, 0), .03, .045, DARK, .005, SOOT)
    for x, r in ((-.48, .2), (-.02, .16)):
        q = Prop("q")
        q.rng = m.rng
        pot(q, [(.03, 0), (r * .7, .03), (r, .085), (r * 1.03, .09)], mat=IRON, t=.004, n=18, per=3, col=(.7, .3, 0, 1))
        torus(q, (r * 1.08, 0, .085), .025, .006, IRON, n=10, k=5)
        m.merge(q, (x, -.012, -r - .06), _rx(90) @ rot_z(90))
    for i, x in enumerate((.26, .38, .5, .62)):
        L = .34 + .05 * (i % 2)
        m.cylinder((x, -.05, .01), (x, -.06, -L), .007, .006, 6, PALE if i % 2 else IRON, color=HAND)
        if i % 2:
            pot(m, [(.012, 0), (.035, .012), (.045, .035)], (x, -.075, -L - .03), IRON, .003, 10, 2)
        else:
            m.cylinder((x, -.055, -L - .045), (x, -.065, -L - .045), .055, .055, 12, CANE, color=IN)


@prop("Pot_Soup", T, hull="box", steam=(0, 0, .5))
def _(m):
    pot(m, [(.16, 0), (.21, .03), (.22, .25), (.215, .31), (.235, .33)], mat=IRON, t=.008, n=20, per=3, col=(.6, .3, 0, 1))
    disc(m, (0, 0, .28), .205, "Food_Mixed", dome=.004)
    m.cylinder((.04, 0, .26), (.2, .06, .58), .009, .009, 7, PALE, color=HAND)
    for s in (-1, 1):
        torus(m, (s * .235, 0, .24), .035, .008, IRON, axis="x", n=10, k=5)


@prop("Bowls_Served", FU)
def _(m):
    """A meal just left: noodle bowl, side dish, chopsticks across the rim."""
    bowl(m, (0, 0, 0), .085, .07, n=16)
    disc(m, (0, 0, .052), .072, "Food_Mixed", dome=.008, rough=.004)
    m.cylinder((-.11, .02, .075), (.12, -.03, .075), .0025, .0035, 5, BAMBOO, color=IN)
    m.cylinder((-.11, .03, .075), (.12, -.018, .075), .0025, .0035, 5, BAMBOO, color=IN)
    m.lathe([(.035, 0), (.04, .004), (.065, .014), (.062, .018), (.001, .008)], (.17, .08, 0), CELADON, 12, IN)
    disc(m, (.17, .08, .014), .05, "Moss", dome=.014, rough=.005, n=10)
    bowl(m, (-.16, -.05, 0), .032, .036, n=10)


@prop("Chopstick_Jar", FU)
def _(m):
    pot(m, [(.035, 0), (.042, .02), (.04, .1), (.044, .11)], mat=BAMBOO, t=.004, n=12, per=3)
    for i in range(16):
        a, q = i * 2.4, .008 * math.sqrt(i)
        m.cylinder((q * math.cos(a), q * math.sin(a), .008), (1.7 * q * math.cos(a), 1.7 * q * math.sin(a), m.rng.uniform(.2, .23)), .0028, .0035, 5, BAMBOO if i % 3 else DARK, color=IN)


@prop("Firewood", T, hull="box", tone=OUT)
def _(m):
    """Split billets stacked against two stakes, pale faces out."""
    z = .055
    for r in range(6):
        x = -.5 + (.05 if r % 2 else 0)
        while x < .5:
            rad = m.rng.uniform(.042, .058)
            y = m.rng.uniform(-.02, .02)
            a0 = m.rng.random() * 6.28
            pr = [(rad * math.cos(a0 + q), rad * math.sin(a0 + q)) for q in (0, .9, 1.8, 2.7)] + [(rad * .2 * math.cos(a0 + 4.4), rad * .2 * math.sin(a0 + 4.4))]
            m.sweep(pr, [(x + rad, y - .19, z), (x + rad, y + .19, z)], "Bark", caps=False, color=m.tone)
            for s in (-1, 1):
                m.add([(x + rad + a, y + s * .19, z + b) for a, b in pr], [tuple(range(5)) if s < 0 else tuple(reversed(range(5)))], PALE, color=m.tone)
            x += rad * 2 * .97
        z += .088
    for s in (-1, 1):
        m.beam((s * .56, 0, 0), (s * .58, 0, .68), .05, .05, WORN, .006, OUT, up=(0, 1, 0))


# -- medicine ---------------------------------------------------------------------------------------------------------------
@prop("Mortar", T)
def _(m):
    pot(m, [(.05, 0), (.075, .012), (.06, .03), (.09, .09), (.105, .14)], mat="Stone_Ashlar", t=.022, n=16, per=3)
    disc(m, (0, 0, .07), .06, "Moss", dome=.012, col=(.5, 0, 0, 1))
    m.cylinder((.01, 0, .07), (.09, .03, .25), .02, .012, 9, "Stone_Ashlar", color=HAND)


@prop("Herb_Bundles", T, mount="hang")
def _(m):
    """Drying bundles tied to a pole. Origin at the middle of the pole."""
    m.cylinder((-.75, 0, 0), (.75, 0, 0), .014, .012, 7, BAMBOO, color=HAND)
    for i in range(8):
        x = -.65 + i * .186
        cord(m, [(x, 0, .016), (x, 0, -.09)], .003)
        mt = ("Moss", STRAW, "Moss", "Bark")[i % 4]
        for k in range(16):
            a, q = k * 2.4, m.rng.uniform(.02, .075)
            L = m.rng.uniform(.26, .42)
            e = (x + q * math.cos(a), q * math.sin(a), -.1 - L)
            m.cylinder((x, 0, -.07), e, .003, .002, 3, mt, caps=False, color=(.4, .1, 0, 1))
            for z in (.5, .75, 1.0):
                p = np.array([x, 0, -.07]) * (1 - z) + np.array(e) * z
                b = m.rng.random() * 6.28
                m.add([p, p + (.03 * math.cos(b), .03 * math.sin(b), -.01), p + (.02 * math.cos(b), .02 * math.sin(b), -.045)], [(0, 1, 2), (2, 1, 0)], mt, color=(.5, 0, 0, 1))
        m.cylinder((x, 0, -.085), (x, 0, -.115), .018, .02, 8, ROPE, color=IN)


@prop("Medicine_Papers", T)
def _(m):
    """A prescription being made up: six papers, unequal heaps, hand scale lying across."""
    for i in range(6):
        x, y = -.24 + .16 * (i % 3) , -.08 + .16 * (i // 3)
        m.box((x, y, .001 + i * .0004), (.14, .14, .001), PLAIN, m.rng.uniform(-9, 9), 0, IN)
        if i < 4:
            disc(m, (x, y, .003), .026 + .008 * (i % 3), ("Moss", "Bark", STRAW, "Food_Mixed")[i], n=8, dome=.018, rough=.004, col=(.4, 0, 0, 1))
    balance(m, (.24, 0, 0))


def balance(m, c):
    c = np.asarray(c, float)
    m.cylinder(c + (0, -.15, .012), c + (0, .16, .012), .004, .003, 6, "Stone_Pale", color=HAND)
    pot(m, [(.01, 0), (.03, .004), (.04, .012)], c + (0, -.15, 0), BRONZE, .002, 12, 2)
    m.lathe([(.011, 0), (.012, .016), (.004, .022), (.001, .022)], c + (.01, .08, 0), BRONZE, 9, IN)
    for s in (-1, 1):
        cord(m, [c + (.036 * s, -.15, .012), c + (.004, -.13, .017)], .001, ROPE, 3)


@prop("Medicine_Jars", T)
def _(m):
    for i in range(5):
        x = -.36 + i * .18
        pot(m, [(.045, 0), (.062, .03), (.06, .13), (.045, .155), (.047, .165)], (x, 0, 0), CELADON, .004, 14, 3)
        m.lathe([(.05, .16), (.05, .175), (.015, .185), (.012, .2), (.001, .202)], (x, 0, 0), WORN, 11, HAND)
        m.box((x, -.0625, .08), (.045, .003, .07), CINNABAR if i == 2 else PLAIN, 0, 0, IN)


# -- altar -------------------------------------------------------------------------------------------------------------------
@prop("Incense_Burner", FU, incense=(0, 0, .45))
def _(m):
    """Three-legged bronze burner bedded with ash, three sticks at different lengths."""
    pot(m, [(.06, .07), (.13, .09), (.16, .15), (.14, .21), (.165, .235), (.165, .25)], mat=BRONZE, t=.014, n=20, per=3)
    disc(m, (0, 0, .225), .135, "Stone_Ashlar", dome=.02, rough=.004)
    for i in range(3):
        a = 2 * math.pi * i / 3 + .52
        m.cylinder((.12 * math.cos(a), .12 * math.sin(a), 0), (.09 * math.cos(a), .09 * math.sin(a), .1), .018, .026, 8, BRONZE, color=IN)
    for s in (-1, 1):
        m.sweep([(-.012, -.006), (.012, -.006), (.012, .006), (-.012, .006)], smooth([(s * .155, -.035, .235), (s * .165, -.04, .31), (s * .165, .04, .31), (s * .155, .035, .235)], 3), BRONZE, color=HAND, up=(1, 0, 0))
    for x, L in ((-.03, .2), (.0, .26), (.032, .14)):
        m.cylinder((x, 0, .23), (x * 1.3, .0, .23 + L), .0022, .0022, 5, CINNABAR, color=IN)
        m.cylinder((x * 1.3, 0, .23 + L), (x * 1.32, 0, .238 + L), .0026, .0026, 5, "Ember", color=IN)


@prop("Offering_Fruit", FU)
def _(m):
    m.lathe([(.07, 0), (.075, .01), (.03, .03), (.026, .07), (.12, .095), (.15, .12), (.145, .124), (.11, .102), (.001, .096)], (0, 0, 0), CELADON, 18, IN)
    for x, y, z in ((-.06, -.035, .135), (.06, -.035, .135), (0, .065, .135), (0, 0, .195)):
        blob(m, (x, y, z), .046, OCHRE, 9, squash=.78, jitter=.03)
        m.box((x, y, z + .034), (.03, .03, .004), "Moss", 45, 0, IN)


@prop("Offering_Paper", T)
def _(m):
    """Folded paper boats and a bundle of spirit paper with an ochre tie."""
    leaves_of_paper(m, (-.16, 0, 0), .16, .2, 12, OCHRE, t=.004, fan=3)
    m.box((-.16, 0, .025), (.168, .02, .052), CINNABAR, 0, 0, IN)
    for i, (x, y) in enumerate(((.05, -.05), (.15, .04), (.02, .07), (.2, -.07))):
        yaw = i * 50
        r = rot_z(yaw)
        v = np.array([[-.07, 0, .035], [.07, 0, .035], [-.03, -.022, 0], [.03, -.022, 0], [-.03, .022, 0], [.03, .022, 0], [0, -.03, .034], [0, .03, .034], [0, 0, .062]])
        m.add(v @ r.T + (x, y, 0), [(0, 2, 6), (2, 3, 6), (3, 1, 6), (0, 7, 4), (4, 7, 5), (5, 7, 1), (6, 8, 0), (6, 1, 8), (7, 0, 8), (7, 8, 1), (2, 4, 5, 3), (0, 4, 2), (1, 3, 5)], PLAIN, color=IN)


@prop("Spirit_Tablets", FU)
def _(m):
    for i, (x, h) in enumerate(((-.36, .26), (-.18, .3), (0, .38), (.18, .3), (.36, .26))):
        m.box((x, 0, .02), (.13, .09, .04), DARK, 0, .008, IN)
        m.box((x, 0, .04 + h / 2), (.09, .022, h), LACQ, 0, .004, IN)
        m.box((x, -.013, .04 + h / 2), (.055, .006, h * .78), "Bronze", 0, 0, IN)
        for k in range(4):
            glyph(m, (x, -.0165, .04 + h * (.75 - .16 * k)), .034, flat=False)
        m.cylinder((x, .008, .04 + h), (x, -.008, .04 + h), .045, .045, 12, LACQ, color=IN)


@prop("Bell_Altar", FU)
def _(m):
    """Bowl bell on a cushion with its striker."""
    m.lathe([(.001, 0), (.11, 0), (.125, .02), (.1, .045), (.001, .05)], (0, 0, 0), CINNABAR, 16, IN)
    pot(m, [(.03, .045), (.085, .065), (.105, .12), (.1, .165), (.104, .17)], mat=BRONZE, t=.006, n=20, per=3)
    m.cylinder((.13, -.1, .012), (.2, .12, .012), .007, .013, 8, WORN, color=HAND)


@prop("Flowers_Vase", FU)
def _(m):
    pot(m, [(.045, 0), (.06, .04), (.055, .12), (.03, .17), (.04, .2)], mat=CELADON, t=.004, n=14, per=3)
    for i in range(6):
        a = i * 2.2
        e = np.array([.12 * math.cos(a), .1 * math.sin(a), .36 + .05 * (i % 3)])
        p = smooth([(0, 0, .15), e * (.45, .45, .75), e], 3)
        cord(m, p, .0035, "Bark", 4)
        for k in range(5):
            q = p[-1 - k] + np.array([m.rng.uniform(-.02, .02) for _ in range(3)])
            blob(m, q, .014, CINNABAR if i % 3 == 0 else FLAX, 5, jitter=.3)


@prop("Candlesticks_Pair", FU, light=(-.38, 0, .42))
def _(m):
    for s in (-1, 1):
        x = s * .38
        m.lathe([(.06, 0), (.065, .012), (.025, .03), (.02, .09), (.045, .1), (.02, .115), (.016, .18), (.05, .195), (.052, .205), (.001, .205)], (x, 0, 0), BRONZE, 14, IN)
        h = .16 if s < 0 else .13
        m.cylinder((x, 0, .205), (x, 0, .205 + h), .018, .016, 9, CINNABAR, color=IN)
        m.lathe([(.001, 0), (.008, .012), (.005, .03), (.001, .048)], (x, 0, .208 + h), "Ember", 6)


@prop("Wooden_Fish", FU)
def _(m):
    m.lathe([(.001, 0), (.1, 0), (.115, .02), (.09, .045), (.001, .05)], (0, 0, 0), OCHRE, 16, IN)
    for s in (1,):
        m.lathe([(.001, .045), (.06, .055), (.095, .1), (.085, .15), (.04, .18), (.001, .185)], (0, 0, 0), LACQ, 16, HAND)
    m.box((0, -.075, .1), (.16, .05, .012), INK, 0, 0, IN)
    m.cylinder((.12, -.13, .016), (.16, .1, .016), .006, .006, 6, PALE, color=HAND)
    blob(m, (.118, -.14, .02), .02, PALE, 7)


@prop("Counter_Balance", T)
def _(m):
    """Shop scale: brass pans on a pillar, one weighed down by a packet."""
    m.box((0, 0, .015), (.34, .14, .03), DARK, 0, .006, IN)
    m.lathe([(.02, .03), (.024, .05), (.01, .07), (.009, .36), (.014, .38), (.001, .4)], (0, 0, 0), BRONZE, 10, HAND)
    m.cylinder((-.2, 0, .325), (.2, 0, .395), .006, .006, 7, BRONZE, color=HAND)
    for x, z in ((-.2, .325), (.2, .395)):
        torus(m, (x, 0, z - .008), .0068, .002, BRONZE, axis="y", n=12, k=5, col=HAND)
        for k in range(3):
            a = 2 * math.pi * k / 3
            cord(m, [(x, 0, z - .0145), (x + .075 * math.cos(a), .075 * math.sin(a), z - .238)], .0017, BRONZE, 5)
        pot(m, [(.02, 0), (.055, .006), (.078, .022)], (x, 0, z - .26), BRONZE, .002, 14, 2)
        torus(m, (x, 0, z - .238), .075, .002, BRONZE, n=24, k=5, col=HAND)
    m.box((-.2, 0, .092), (.06, .05, .05), PLAIN, 12, .007, IN)
    # The fold is tucked under a narrow binding. Its underside bears on the left pan.
    m.box((-.2, 0, .117), (.047, .016, .004), PLAIN, 12, .001, (.18, .38, 0, 1))
    m.box((-.2, 0, .094), (.003, .052, .053), DARK, 12, .001, HAND)
    for i, r in enumerate((.02, .016, .013, .01)):
        m.lathe([(r, 0), (r, r * 1.5), (r * .4, r * 1.7), (r * .5, r * 2.2), (.001, r * 2.3)], (.25 + .0 * i, -.09 + .05 * i, 0), BRONZE, 9, HAND)
    m.lathe([(.039, .029), (.038, .034), (.029, .038), (.025, .053), (.018, .061)], (0, 0, 0), BRONZE, 16, HAND)
    # A transverse pin sits in the fork above the column. The pointer hangs just clear of the front of the scale.
    m.cylinder((0, -.014, .36), (0, .014, .36), .005, .005, 8, BRONZE, caps=False, color=HAND)
    for s in (-1, 1):
        m.beam((0, s * .005, .304), (0, s * .014, .36), .015, .008, BRONZE, .002, HAND, up=(0, 1, 0))
        m.cylinder((0, s * .011, .36), (0, s * .02, .36), .018, .014, 14, BRONZE, color=HAND)
        m.cylinder((0, s * .02, .36), (0, s * .024, .36), .0075, .006, 10, DARK, color=HAND)
        m.box((s * .11, 0, .034), (.016, .122, .014), BRONZE, 0, .003, HAND)
    m.cylinder((0, -.02, .36), (.019, -.024, .25), .004, .001, 8, BRONZE, color=HAND)
    m.box((0, -.011, .258), (.078, .016, .023), DARK, 0, .003, IN)
    for i in range(-3, 4):
        m.box((i * .01, -.019, .26), (.002, .002, .017 if not i else .009), BRONZE, 0, 0, HAND)


@prop("Grain_Measures", T)
def _(m):
    """Three square measures and the levelling stick, grain spilled at the smallest."""
    for x, s, h in ((-.26, .3, .2), (.05, .22, .15), (.26, .15, .1)):
        for a in (-1, 1):
            m.box((x + a * (s / 2 - .008), 0, h / 2), (.016, s, h), WORN, 0, .003, HAND)
            m.box((x, a * (s / 2 - .008), h / 2), (s - .032, .016, h), WORN, 0, .003, HAND)
        m.box((x, 0, .012), (s - .03, s - .03, .016), WORN, 0, 0, IN)
        for q in (-1, 1):
            m.box((x, q * (s / 2 + .001), h * .5), (.03, .004, h), IRON, 0, 0, IN)
        if s < .25:
            m.box((x, 0, h * .8), (s - .034, s - .034, .01), "Food_Mixed", 0, 0, IN)
    m.cylinder((-.4, -.05, .212), (-.12, .06, .212), .012, .012, 7, PALE, color=HAND)
    disc(m, (.3, -.12, .0), .05, "Food_Mixed", dome=.012, rough=.003, n=9)
