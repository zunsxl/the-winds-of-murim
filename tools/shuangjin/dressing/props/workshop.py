"""Tools and work in progress: boats, sails, rope, looms, dye, lanterns, paper, parasols, fans, blades, boots, clay."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403
from tools.shuangjin.dressing.props.goods import _rub, _rx, _ry, brush, staves

T, FU, S = "Trade", "Furniture", "Street"
FL = "Paper_Lantern"


# -- rope and net ------------------------------------------------------------------------------------------------------------
@prop("Rope_Coil", T, flat=True, tone=OUT)
def _(m):
    p = coil((0, 0, 0), .3, .02, 5)
    p += [(p[-1][0] + .1, p[-1][1] - .05, .05), (.14, -.24, .055), (.3, -.4, .02), (.46, -.42, .02), (.5, -.3, .02)]
    rope(m, smooth(p, 1), .02, per=3)


@prop("Rope_Coil_Heavy", T, hull="box", tone=OUT)
def _(m):
    """Mooring cable, three layers, bitter end over the top."""
    p = coil((0, 0, 0), .44, .034, 3, 3)
    q = p[-1]
    rope(m, p + [tuple(v) for v in smooth([q, (.1, -.3, .2), (.32, -.42, .14), (.5, -.44, .034), (.62, -.3, .034)], 4)[1:]], .034, per=3, k=6)


@prop("Rope_Hank", T, mount="wall")
def _(m):
    """Coil hung on a peg, finished with three turns round the neck."""
    m.cylinder((0, 0, 0), (0, -.13, .03), .016, .018, 7, PALE, color=HAND)
    for k in range(6):
        w, h, y = .13 + .012 * k, .52 + .03 * ((k * 3) % 4), -.03 - .016 * k
        rope(m, [(w * math.sin(a) * (.35 + .65 * (.5 - .5 * math.cos(a))), y + .01 * math.sin(2 * a), .02 - h / 2 + h / 2 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 26)], .012, per=3, k=5)
    for k in range(3):
        rope(m, [(.05 * math.cos(a), -.07 + .06 * math.sin(a), -.12 - .024 * k) for a in np.linspace(0, 6.4, 12)], .012, per=3, k=5)


@prop("Rope_Jack", T, hull=[((0, 0, .5), (.7, .6, 1.0))], core=(-.4, -.3, .4, .3))
def _(m):
    """Twisting frame of the rope walk: crank wheel, three hooks, strands leading off to the right."""
    for s in (-1, 1):
        m.beam((s * .28, -.22, 0), (s * .1, 0, 1.05), .06, .06, DARK, .006, IN, up=(0, 1, 0))
        m.beam((s * .28, .22, 0), (s * .1, 0, 1.05), .06, .06, DARK, .006, IN, up=(0, 1, 0))
        m.beam((s * .24, -.26, .06), (s * .24, .26, .06), .06, .08, DARK, .006, IN)
    m.beam((-.26, 0, .95), (.26, 0, .95), .08, .09, DARK, .006, IN)
    torus(m, (-.24, 0, .95), .3, .024, WORN, axis="x", n=22, k=6)
    for k in range(3):
        a = math.pi * k / 3
        m.beam((-.24, -.29 * math.cos(a), .95 - .29 * math.sin(a)), (-.24, .29 * math.cos(a), .95 + .29 * math.sin(a)), .024, .034, WORN, .004, IN)
    m.cylinder((-.24, .18, 1.1), (-.38, .18, 1.1), .014, .017, 7, PALE, color=HAND)
    for k in range(3):
        y, z = (-.09, 0, .09)[k], (.92, 1.0, .92)[k]
        m.cylinder((.1, y, z), (.33, y, z), .009, .009, 6, IRON, color=IN)
        torus(m, (.35, y, z), .024, .006, IRON, axis="y", n=8, k=4)
        rope(m, smooth([(.37, y, z), (1.6, y * .8, z - .09), (2.9, y * .2, .84)], 6), .009, pitch=.1, per=2, k=5)


@prop("Rope_Top", T, hull=[((0, 0, .45), (.5, .5, .9))], core=(-.12, -.25, .5, .25))
def _(m):
    """The far trestle of the rope walk: grooved top where three strands close into one."""
    for s in (-1, 1):
        m.beam((-.02, s * .2, 0), (0, s * .05, .8), .05, .05, DARK, .005, IN, up=(1, 0, 0))
        m.beam((.24, s * .16, 0), (.02, s * .04, .72), .04, .04, DARK, .005, IN, up=(1, 0, 0))
    m.cylinder((-.1, 0, .84), (.12, 0, .84), .075, .04, 12, PALE, color=HAND, rings=3, bulge=.1)
    rope(m, smooth([(.12, 0, .84), (.5, 0, .7), (.9, .05, .3), (1.1, .12, .025), (1.5, .1, .024)], 6), .022, per=3)


@prop("Hemp_Bundle", T, hull="box")
def _(m):
    for k in range(5):
        y = -.13 + .065 * k
        z = .07 + .06 * (k % 2)
        for i in range(9):
            a = i * 2.4
            o = .02 * math.sqrt(i)
            p = smooth([(-.5 + m.rng.uniform(-.05, .05), y + 1.7 * o * math.cos(a), max(.012, z + 1.5 * o * math.sin(a))), (0, y + .6 * o * math.cos(a), z + .5 * o * math.sin(a)), (.5 + m.rng.uniform(-.08, .08), y + 1.9 * o * math.cos(a), max(.012, z + 1.4 * o * math.sin(a)))], 3)
            rope(m, p, .015, STRAW, pitch=.12, per=2, k=4)
        m.cylinder((-.03, y, z), (.03, y, z), .034, .034, 8, ROPE, color=IN)


def netting(m, P, r=.003, mat=ROPE, col=None):
    """Diamond mesh over an (h+1, n+1) array of points."""
    P = np.asarray(P, float)
    h, n = P.shape[0] - 1, P.shape[1] - 1
    for k in range(h):
        for i in range(n + 1):
            for j in ((i, i + 1) if k % 2 else (i - 1, i)):
                if 0 <= j <= n and np.linalg.norm(P[k, i] - P[k + 1, j]) > 1e-3:
                    m.cylinder(P[k, i], P[k + 1, j], r, r, 3, mat, caps=False, color=col or m.tone)


@prop("Net_Hung", T, mount="hang")
def _(m):
    """Drying net bellied between three hooks. Origin at the middle of the top rope."""
    n, h = 24, 14
    P = []
    for k in range(h + 1):
        row = []
        for i in range(n + 1):
            u = (i + .5 * (k % 2)) / (n + .5) * 2 - 1
            sag = .16 * (1 - (2 * abs(u) - 1) ** 2)
            q = k / h
            row.append((u * 1.35 * (1 - .14 * q), -.1 * math.sin(math.pi * q) + .05 * math.sin(u * 9) * q, -sag * (1 - .4 * q) - q * 1.25))
        P.append(row)
    netting(m, P, .0032)
    rope(m, smooth([P[0][i] for i in range(0, n + 1, 3)], 3), .01, per=3)
    for i in range(1, n, 3):
        p = np.asarray(P[0][i])
        m.cylinder(p + (-.045, 0, 0), p + (.045, 0, 0), .016, .015, 7, WORN, color=HAND, rings=3, bulge=.62)
    for i in range(0, n + 1, 2):
        blob(m, P[-1][i], .018, "Ceramic_Brown", 5)
    # The clay sinkers share a footrope. A few doubled meshes and a free end show where the mender stopped.
    cord(m, P[-1], .007, ROPE, 4)
    for i in (0, n):
        edge = np.array([row[i] for row in P[1:]])
        edge[:, 0] += -.004 if i else .004
        edge[:, 1] += .004
        cord(m, edge, .006, ROPE, 4)
    repair = [P[k][i] for k, i in ((5, 5), (6, 6), (7, 6), (8, 7), (9, 6), (10, 6), (11, 5), (12, 5))]
    cord(m, np.array(repair) + (0., .004, 0.), .006, ROPE, 4, (.38, .55, 0, m.tone[3]))
    x, y, z = repair[-1]
    cord(m, [(x, y, z), (x - .02, y - .018, z - .023), (x - .012, y - .033, z - .089)], .005, ROPE, 4)


@prop("Net_Heap", T, hull="box", tone=OUT)
def _(m):
    """Wet net dumped by the mender: folds over folds, needle and twine on top."""
    R, C = 10, 26
    for lay in range(2):
        P = []
        for k in range(R + 1):
            q = k / R
            P.append([((.62 - .13 * lay) * q * (1 + .16 * math.sin(3 * a + lay)) * math.cos(a), (.46 - .1 * lay) * q * (1 + .2 * math.sin(2 * a + 1)) * math.sin(a),
                       (.3 + .05 * lay) * (1 - q ** 2) + .035 * math.sin(7 * a + 5 * q + lay) * (1 - q) + .012) for a in (2 * math.pi * (i + .5 * (k % 2)) / C for i in range(C + 1))])
        # A folded section turns back across the coil while the weighted perimeter lies flat.
        for k in range(3, R - 1):
            fold = math.sin(math.pi * (k - 2) / (R - 3))
            P[k] = [(x + .042 * fold * math.sin(9 * y), y + .037 * fold * math.cos(7 * x + lay),
                     z + .024 * fold * math.sin(15 * x - 6 * y)) for x, y, z in P[k]]
        netting(m, P[1:], .0045)
    m.grid([[((.56 * q) * (1 + .16 * math.sin(3 * a)) * math.cos(a), .42 * q * (1 + .2 * math.sin(2 * a + 1)) * math.sin(a), .27 * (1 - q ** 2) + .005) for a in np.linspace(0, 2 * math.pi, 20)] for q in (1, .75, .5, .25, .02)], ROPE, (.55, .1, .1, 0))
    floats = []
    for i in range(9):
        a = i * .8 + .3
        m.cylinder((.5 * math.cos(a), .38 * math.sin(a), .09), (.56 * math.cos(a + .1), .42 * math.sin(a + .1), .07), .026, .022, 7, WORN, color=HAND)
        floats.extend([(.5 * math.cos(a), .38 * math.sin(a), .09), (.58 * math.cos(a + .35), .39 * math.sin(a + .35), .055)])
    cord(m, floats, .009, ROPE, 4)
    needle = Prop("Net_Needle")
    for s in (-1, 1):
        needle.beam((-.14, 0, 0), (-.083, s * .021, 0), .012, .008, BAMBOO, .002, HAND)
        needle.beam((-.083, s * .021, 0), (.138, s * .016, 0), .013, .009, BAMBOO, .002, HAND)
    needle.box((.004, 0, 0), (.132, .04, .009), BAMBOO, 0, .002, HAND)
    for x in np.linspace(-.042, .037, 7):
        cord(needle, [(x, -.022, -.006), (x, -.026, .007), (x + .004, .024, .007), (x + .004, .024, -.006)], .0045, ROPE, 4, OUT)
    m.merge(needle, (.013, -.076, .365), -18)
    cord(m, [(.025, -.088, .37), (.058, -.149, .343), (.205, -.214, .24), (.352, -.278, .127)], .005)


@prop("Net_Floats", T, mount="wall")
def _(m):
    m.cylinder((0, 0, 0), (0, -.12, .02), .014, .016, 7, PALE, color=HAND)
    p = [(.16 * math.sin(a), -.06 + .02 * math.cos(3 * a), -.42 + .42 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 30)]
    rope(m, p, .008, per=3, k=5)
    for i in range(3, 28, 3):
        blob(m, p[i], .05, WORN if i % 2 else BROWN, 7, squash=.8, jitter=.04)


# -- sails --------------------------------------------------------------------------------------------------------------------
@prop("Sail_Bolt", T, tone=OUT)
def _(m):
    bolt(m, (0, 0, .1), 1.3, .1, SAIL, tail=.12)
    for x in (-.4, .4):
        torus(m, (x, 0, .1), .104, .007, ROPE, axis="x", n=14, k=5)


@prop("Sail_Bench", T, hull=[((0, 0, .4), (2.4, .9, .8))])
def _(m):
    """The job on the bench: tanned sail over trestles, new pale panel tacked in, needle and palm left at the seam."""
    for x in (-.85, .85):
        for y in (-.3, .3):
            leg(m, x, y * .8, 0, .7, .06, splay=(0, y * .25), mat=DARK)
        m.beam((x, -.42, .73), (x, .42, .73), .07, .07, DARK, .006, IN)
    planks(m, (0, 0, .78), (2.3, .8, .03), 4, "x", WORN)

    def surf(x, y):
        z = .802 + .006 * math.sin(x * 9) * math.sin(y * 11) + .012 * max(0, math.sin(x * 3 + y * 6)) ** 4
        if y < -.4:
            z = .8 - (-.4 - y) * 1.0
            y = -.45 - .02 * math.sin(x * 14) * min(1, (-.4 - y) * 4)
        return x, y, z
    ys = np.concatenate([np.linspace(-1.0, -.42, 6), np.linspace(-.38, .36, 8)])
    m.grid([[surf(x, y) for x in np.linspace(-1.1, 1.12, 26)] for y in ys], SAIL, IN, .004)
    m.grid([[(surf(x, y)[0], surf(x, y)[1], surf(x, y)[2] + .005) for x in np.linspace(.1, .75, 9)] for y in np.linspace(-.38, .3, 7)], FLAX, IN, .003)
    for i in range(18):
        x, y, z = surf(.1 + .65 * i / 18, -.36)
        m.box((x, y, z + .009), (.018, .005, .003), INK, 25, 0, IN)
        if i < 11:
            x, y, z = surf(.115, -.36 + .6 * i / 17)
            m.box((x, y, z + .009), (.005, .018, .003), INK, 25, 0, IN)
    m.cylinder((.12, .06, .82), (.2, .1, .818), .0028, .001, 5, IRON, color=HAND)
    cord(m, smooth([(.12, .06, .82), (.02, .12, .83), (-.1, .05, .818), (-.2, .15, .815)], 4), .002, FLAX, 4)
    m.lathe([(.04, 0), (.045, .015), (.03, .03), (.001, .03)], (-.3, .2, .812), "Ceramic_Brown", 10, HAND)
    bolt(m, (-.78, .16, .87), .5, .06, FLAX, axis="y", tail=.05)
    m.top(-.6, -.1, -.35, .1, .812)


@prop("Sail_Folded", T, hull="box", tone=OUT)
def _(m):
    folded(m, (0, 0, 0), (1.3, .6, .28), SAIL, 5)
    m.beam((-.78, .1, .3), (.8, .06, .31), .035, .035, BAMBOO, .008, m.tone)
    for x in (-.4, .4):
        m.sweep([(-.01, -.004), (.01, -.004), (.01, .004), (-.01, .004)], [(x, -.31, 0), (x, -.31, .285), (x, .31, .285), (x, .31, 0)], ROPE, color=m.tone)


@prop("Sail_Hung", T, mount="hang")
def _(m):
    """Battened lug sail hoisted to dry, a pale patch low on the leech. Origin at the yard."""
    m.cylinder((-1.5, 0, 0), (1.5, 0, 0), .035, .028, 9, WORN, color=IN)
    for k in range(5):
        z0, z1 = -.04 - k * .5, -.04 - (k + 1) * .5
        w0, w1 = 2.7 - .06 * k, 2.7 - .06 * (k + 1)
        m.grid([[((c / 14 - .5) * (w1 + (w0 - w1) * r / 4), -.09 * math.sin(math.pi * r / 4) * (1 - .3 * k / 5) + .012 * math.sin(c * 1.9 + k), z1 + (z0 - z1) * r / 4) for c in range(15)] for r in range(5)], SAIL, IN, .003)
        m.cylinder((-w1 / 2 - .06, -.012, z1), (w1 / 2 + .06, -.012, z1), .018, .016, 7, BAMBOO, color=IN)
        for c in range(9):
            cord(m, [(-w1 / 2 + .05 + c * (w1 - .1) / 8, .012, z1 + .03), (-w1 / 2 + .06 + c * (w1 - .1) / 8, -.035, z1 - .01), (-w1 / 2 + .05 + c * (w1 - .1) / 8, .012, z1 - .03)], .003, ROPE, 3)
    m.grid([[(.55 + .5 * c / 5, -.105 * math.sin(math.pi * (.2 + .6 * r / 3)) - .012, -2.02 + .3 * r / 3 + .02) for c in range(6)] for r in range(4)], FLAX, IN, .003)


# -- boatwright ----------------------------------------------------------------------------------------------------------------
def handle(m, a, b, r=.015, mat=PALE):
    m.cylinder(a, b, r, r * .85, 8, mat, color=HAND, rings=2, bulge=.12)


@prop("Tools_Wall", T, mount="wall")
def _(m):
    """Boatwright's board: two saws, adze, mallet, auger, plane, square. One outline is empty."""
    planks(m, (0, -.012, -.45), (1.7, .024, .95), 3, "x", DARK)
    for x, L in ((-.6, .62), (-.32, .5)):                              # frame saws
        for s in (-1, 1):
            m.beam((x + s * .1, -.05, -.12), (x + s * .1, -.05, -.12 - L), .02, .028, WORN, .004, HAND, up=(0, 1, 0))
        m.beam((x - .1, -.05, -.12 - L * .5), (x + .1, -.05, -.12 - L * .5), .02, .024, WORN, .004, IN)
        m.box((x - .1 + .003, -.05, -.12 - L * .5), (.001, .001, .001), IRON)
        m.box((x + .1, -.066, -.12 - L * .5), (.03, .002, L * .94), IRON, 0, 0, HAND)
        cord(m, [(x - .1, -.05, -.13), (x + .1, -.05, -.13)], .004)
        m.cylinder((x, -.02, -.115), (x, -.07, -.115), .006, .006, 5, IRON, color=IN)
    handle(m, (-.08, -.05, -.1), (-.08, -.05, -.72))
    m.box((-.08, -.1, -.13), (.05, .15, .035), IRON, _rx(20), .004, HAND)
    handle(m, (.13, -.05, -.2), (.13, -.05, -.56))
    m.cylinder((.03, -.05, -.16), (.23, -.05, -.16), .05, .05, 10, WORN, color=(.2, .8, 0, 1))
    m.cylinder((.36, -.045, -.12), (.36, -.045, -.62), .008, .008, 6, IRON, color=HAND)
    handle(m, (.26, -.045, -.14), (.46, -.045, -.14), .013)
    m.beam((.6, -.045, -.12), (.6, -.045, -.5), .035, .012, PALE, .002, HAND, up=(0, 1, 0))
    m.beam((.6, -.045, -.49), (.78, -.045, -.49), .035, .012, PALE, .002, HAND)
    for k in range(4):
        m.cylinder((-.2 + k * .055, -.04, -.62), (-.2 + k * .055, -.045, -.82 + .02 * k), .009, .006, 6, IRON, color=HAND)
    for x in (.58, .8):
        m.cylinder((x, -.02, -.66), (x, -.075, -.65), .008, .008, 6, PALE, color=HAND)


@prop("Tools_Bench", T)
def _(m):
    """Tools put down mid-job: plane in its shavings, mallet, two irons, a marked batten."""
    m.box((-.2, .02, .03), (.26, .065, .055), WORN, 14, .008, HAND)
    m.box((-.22, .015, .075), (.012, .045, .07), IRON, np.asarray(rot_z(14)) @ _ry(-35), .001, HAND)
    for s in (-1, 1):
        m.cylinder((-.13, .03 + s * .01, .045), (-.12, .03 + s * .085, .05), .011, .013, 7, PALE, color=HAND)
    for i in range(12):                                               # shavings are curls
        c = np.array([-.42 + m.rng.uniform(-.12, .16), m.rng.uniform(-.16, .16), .018])
        a0, w = m.rng.random() * 6.28, .02
        d = np.array([math.cos(a0), math.sin(a0), 0])
        n = np.array([-d[1], d[0], 0])
        g = [[c + n * (.018 + .002 * k) * math.cos(k * .8) + (0, 0, (.018 + .002 * k) * math.sin(k * .8)) + d * (w * q + .004 * k) for q in (0, 1)] for k in range(9)]
        m.grid(g, PALE, IN, .0008)
    handle(m, (.12, -.1, .045), (.42, -.02, .02))
    m.cylinder((.1, -.15, .045), (.14, -.05, .045), .045, .045, 10, WORN, color=(.2, .8, 0, 1))
    for y in (.08, .13):
        m.cylinder((.1, y, .01), (.3, y + .03, .01), .01, .006, 7, IRON, color=HAND)


@prop("Trestle", T, hull="box", tone=OUT)
def _(m):
    m.beam((-.6, 0, .62), (.6, 0, .62), .1, .1, WORN, .01, (.3, .7, 0, 0))
    for s in (-1, 1):
        for y in (-1, 1):
            m.beam((s * .56, y * .26, 0), (s * .44, y * .03, .6), .055, .055, WORN, .006, m.tone, up=(1, 0, 0))
        m.beam((s * .52, -.17, .24), (s * .52, .17, .24), .03, .045, WORN, .004, m.tone)
    m.top(-.55, -.04, .55, .04, .67)


@prop("Planks_Stack", T, hull="box", tone=OUT)
def _(m):
    """Seasoning planks stickered with battens, one fresh and pale."""
    z = .06
    for x in (-1.1, 0, 1.1):
        m.box((x, 0, .03), (.1, .62, .06), DARK, 0, .008, m.tone)
    for k in range(5):
        planks(m, (m.rng.uniform(-.06, .06), 0, z + .02), (2.8, .56, .038), 3, "x", WORN, gap=.012, mats=(WORN, PALE if k == 4 else WORN, WORN))
        z += .042
        if k < 4:
            for x in (-1.1, 0, 1.1):
                m.box((x, 0, z + .01), (.035, .6, .02), WORN, 0, .002, m.tone)
            z += .021
    m.top(-1.2, -.22, 1.2, .22, z)


@prop("Boat_Ribs", T, hull=[((0, 0, .45), (4.6, 1.5, .9))], tone=OUT)
def _(m):
    """Skiff on the stocks: keel, eleven frames, four strakes hung on one side, clamps still biting."""
    L = 4.6

    def half(x):
        return .68 * (1 - abs(2 * x / L) ** 2.4) + .05

    def rise(x):
        return .3 * abs(2 * x / L) ** 3
    for x in (-1.5, 0, 1.5):
        m.box((x, 0, .13), (.2, .8, .16), DARK, 0, .012, OUT)
        m.box((x, 0, .035), (.26, 1.1, .07), DARK, 0, .01, OUT)
    keel = [(x, 0, .27 + rise(x)) for x in np.linspace(-L / 2, L / 2, 13)]
    m.sweep([(-.045, -.055), (.045, -.055), (.045, .055), (-.045, .055)], keel, WORN, color=OUT)

    def sec(x, q):                                                    # q 0 keel .. 1 gunwale on the +y side
        a = q * 1.35
        return half(x) * math.sin(a) / math.sin(1.35), .31 + rise(x) + .52 * (1 - math.cos(a)) / (1 - math.cos(1.35))
    for i in range(11):
        x = -L / 2 * .88 + i * L * .88 / 10
        pts = [(x, -sec(x, q)[0], sec(x, q)[1]) for q in (1.06, .8, .55, .3)] + [(x, 0, .32 + rise(x))] + [(x, sec(x, q)[0], sec(x, q)[1]) for q in (.3, .55, .8, 1.06)]
        m.sweep([(-.022, -.03), (.022, -.03), (.022, .03), (-.022, .03)], pts, PALE if i in (4, 5) else WORN, color=OUT, up=(1, 0, .001))
    for side, n in ((1, 5), (-1, 2)):
        for k in range(n):
            q0, q1 = .06 + k * .19, .06 + (k + 1) * .19 + .012
            xs = np.linspace(-L / 2 + .06, L / 2 - .06, 15)
            g = [[(x, side * (sec(x, q)[0] + .034), sec(x, q)[1] - .012) for x in (xs if side < 0 else xs[::-1])] for q in (q0, (q0 + q1) / 2, q1)]
            m.grid(g, PALE if (k == 1 and side < 0) else WORN, _rub(m), .02)
    for s in (-1, 1):
        m.beam((s * L / 2, 0, .5), (s * (L / 2 + .22), 0, 1.0), .08, .1, WORN, .01, OUT, up=(0, 1, 0))
    for x in (-1.1, .3, 1.3):
        y, z = sec(x, .42)
        m.box((x, -y - .06, z + .02), (.05, .12, .2), PALE, _rx(35), .006, HAND)


@prop("Oars_Leaning", S, mount="lean", hull="box", tone=OUT)
def _(m):
    for i, x in enumerate((-.24, -.08, .09, .25)):
        a, b = np.array([x, -.55 + .04 * i, .0]), np.array([x * .8 + .02 * i, -.05, 2.5 + .1 * (i % 2)])
        d = (b - a) / np.linalg.norm(b - a)
        r = np.stack([np.array([1.0, 0, 0]), np.cross(d, [1.0, 0, 0]), d], 1)
        m.box(a + d * .35, (.13, .022, .7), WORN if i != 2 else PALE, r, .008, OUT)
        m.cylinder(a + d * .55, b, .021, .017, 8, WORN, color=(.2, .6, 0, 0))


@prop("Pitch_Pot", T, hull="box", tone=OUT, smoke=(0, 0, .8))
def _(m):
    """Caulking pitch kept warm on three stones."""
    for i in range(3):
        a = 2 * math.pi * i / 3
        blob(m, (.24 * math.cos(a), .24 * math.sin(a), .09), .11, "Stone_Rubble", 7, squash=.9)
    pot(m, [(.08, .16), (.18, .2), (.21, .32), (.18, .42), (.2, .45)], mat=IRON, t=.008, n=16, per=3, col=(.9, .1, 0, 0))
    disc(m, (0, 0, .4), .17, INK)
    for i in range(6):
        blob(m, (.05 * math.cos(i * 2.4) * i ** .5, .05 * math.sin(i * 2.4) * i ** .5, .04), .04, "Ember" if i % 2 else INK, 5, squash=.6)
    m.cylinder((.05, 0, .38), (.24, -.05, .74), .012, .012, 7, PALE, color=HAND)


@prop("Anchor", S, hull="box", tone=OUT)
def _(m):
    """Timber-and-iron river anchor laid on its side."""
    m.beam((-.75, 0, .1), (.65, 0, .1), .085, .085, WORN, .012, OUT)
    for s in (-1, 1):
        m.beam((-.75, 0, .1), (-.3, s * .42, .13), .07, .08, WORN, .01, OUT)
        m.beam((-.34, s * .39, .13), (-.18, s * .5, .13), .055, .06, IRON, .01, OUT)
    m.cylinder((-.24, -.4, .13), (-.24, .4, .13), .022, .022, 7, WORN, color=OUT)
    m.box((.45, 0, .1), (.16, .7, .11), "Stone_Ashlar", 0, .025, OUT)
    torus(m, (.72, 0, .1), .07, .014, IRON, n=14, k=6)
    rope(m, smooth([(.74, .05, .1), (.85, .1, .03), (.8, .35, .022), (.45, .55, .022), (.1, .6, .022)], 6), .02, per=3)


# -- weaving and dye -------------------------------------------------------------------------------------------------------------
def _loom_drive(m, width):
    """A treadle axle, two grooved pulleys and the joints carrying the cloth and beater."""
    m.cylinder((-.65, .62, .05), (.65, .62, .05), .016, .016, 10, PALE, color=HAND)
    m.cylinder((-.65, -.02, 1.66), (.65, -.02, 1.66), .021, .021, 10, WORN, color=IN)
    for s in (-1, 1):
        x = s * width
        m.box((x, .62, .09), (.068, .094, .14), WORN, 0, .008, IN)
        m.box((x, -.654, .42), (.078, .164, .11), WORN, 0, .007, IN)
        m.box((x, .21, 1.626), (.077, .104, .13), WORN, 0, .008, IN)
        for y, z, r in ((.21, 1.6, .026), (-.02, 1.66, .027), (.62, .05, .023), (-.6, .42, .082), (1., .94, .086)):
            m.cylinder((s * .64, y, z), (s * .669, y, z), r, .85 * r, 12, PALE, color=HAND)
        # Each pair of heddle cords comes up over the wheel at the same lateral station.
        x = s * .4
        m.cylinder((x - .017, .21, 1.6), (x + .017, .21, 1.6), .086, .086, 22, WORN, color=HAND)
        for side in (-1, 1):
            m.cylinder((x + side * .009, .21, 1.6), (x + side * .017, .21, 1.6), .093, .091, 22, PALE, color=IN)
            m.cylinder((x + side * .015, .21, 1.6), (x + side * .026, .21, 1.6), .034, .032, 10, PALE, color=HAND)
        torus(m, (x, .21, 1.6), .09, .004, ROPE, "x", 12, 5, .5)
        # Pegs at the timber joints frame the warp when seen from behind.
        for y, z in ((.51, 1.66), (1.088, .8), (1.088, .30)):
            m.cylinder((s * .61, y - .018, z), (s * .61, y - .0005, z), .011, .009, 8, PALE, color=HAND)


def _shuttle(m):
    """A tapered boat with a bobbin in the opening. A short free weft runs back to the cloth."""
    boat = Prop("Shuttle")
    for s in (-1, 1):
        for side in (-1, 1):
            boat.beam((s * .122, 0, .01), (s * .073, side * .023, .01), .012, .02, PALE, .003, HAND)
        boat.box((0, .023 * s, .012), (.15, .01, .024), PALE, 0, .003, HAND)
    boat.cylinder((-.096, 0, .012), (.096, 0, .012), .005, .005, 8, BAMBOO, color=HAND)
    boat.cylinder((-.061, 0, .012), (.061, 0, .012), .012, .012, 12, FLAX, color=IN, rings=4, bulge=.15)
    m.merge(boat, (.2, -.5, .908), 8)
    cord(m, [(.2, -.5, .931), (.191, -.468, .934), (.15, -.428, .912), (.088, -.413, .912), (.06, -.36, .91)], .0016, FLAX)


@prop("Loom", FU, hull=[((0, .1, .75), (1.4, 2.1, 1.5))])
def _(m):
    """Treadle floor loom facing -y: warp opened by two heddles, reed swung forward, cloth on the breast beam."""
    W = .62
    for s in (-1, 1):
        for y, h in ((-.72, .86), (.25, 1.72), (1.05, .98)):
            m.beam((s * W, y, 0), (s * W, y, h), .075, .075, WORN, .008, IN, up=(0, 1, 0))
        m.beam((s * W, -.72, .8), (s * W, 1.05, .8), .055, .08, WORN, .008, IN)
        m.beam((s * W, -.72, .14), (s * W, 1.05, .14), .05, .07, WORN, .008, IN)
        m.beam((s * W, -.1, 1.7), (s * W, .62, 1.7), .05, .06, WORN, .008, IN)
    for y, z in ((-.72, .3), (1.05, .3), (.48, 1.66)):
        m.beam((-W, y, z), (W, y, z), .05, .07, WORN, .008, IN)
    m.cylinder((-W - .06, -.74, .86), (W + .06, -.74, .86), .04, .04, 10, WORN, color=HAND)
    m.cylinder((-W - .06, -.6, .42), (W + .06, -.6, .42), .075, .075, 12, OCHRE, color=IN)
    m.cylinder((-W - .06, 1.0, .94), (W + .06, 1.0, .94), .085, .085, 12, FLAX, color=IN)
    ww = .5
    cloth = ((-.62, .35), (-.795, .8), (-.78, .892), (-.7, .905), (-.36, .91))
    m.grid([[((c / 6 - .5) * 2 * ww, y, z) for c in range(7)] for y, z in cloth], OCHRE, IN, .003)
    for s in (-1, 1):
        for x in (.448, .476, .485):
            cord(m, [(s * x, y, z) for y, z in cloth], .004 if x == .448 else .002, FLAX)
    for i in range(46):
        x = -ww + 2 * ww * (i + .5) / 46
        up = .07 if i % 2 else -.05
        m.sweep([(-.0018, -.0012), (.0018, -.0012), (0, .0016)], [(x, -.36, .911), (x, .12, .92 + up), (x, .3, .925 + up * .8), (x, .98, 1.02)], FLAX, color=IN)
    for k, y in enumerate((.12, .3)):                                  # heddle shafts
        dz = .07 if k else -.05
        for z in (1.1 + dz, .72 + dz):
            m.beam((-.56, y, z), (.56, y, z), .02, .024, PALE, .003, HAND)
        for i in range(k, 46, 2):
            x = -ww + 2 * ww * (i + .5) / 46
            m.sweep([(-.0012, 0), (.0012, 0), (0, .002)], [(x, y, .73 + dz), (x, y, 1.09 + dz)], FLAX, color=IN, caps=False, up=(0, 1, 0))
        for x in (-.4, .4):
            cord(m, [(x, y, 1.11 + dz), (x, y, 1.6)], .004)
            treadle = (-.1 if k else .1) + x * .0375
            cord(m, [(x, y, .71 + dz), (treadle, y - .1, .068 if k else .116)], .004)
    m.cylinder((-.65, .21, 1.6), (.65, .21, 1.6), .018, .018, 10, PALE, color=HAND)
    for x in (-.1, .1):
        m.beam((x, .62, .05), (x, -.35, .1 + (.05 if x > 0 else -.02)), .09, .024, WORN, .005, (.4, .8, 0, 1))
    for s in (-1, 1):
        m.beam((s * .55, -.2, .84), (s * .55, -.02, 1.66), .03, .03, WORN, .004, IN, up=(1, 0, 0))
    m.beam((-.58, -.2, .86), (.58, -.2, .86), .05, .06, WORN, .008, (.1, .9, 0, 1))
    m.beam((-.58, -.18, .98), (.58, -.18, .98), .04, .035, WORN, .006, HAND)
    for i in range(56):
        x = -ww + 2 * ww * i / 55
        m.box((x, -.19, .92), (.002, .008, .09), BAMBOO, 0, 0, IN)
    _loom_drive(m, W)
    _shuttle(m)
    m.beam((-.68, -1.0, .46), (.68, -1.0, .46), .24, .04, WORN, .01, (.1, .9, 0, 1), up=(0, 0, 1))
    for s in (-1, 1):
        m.beam((s * .55, -1.0, 0), (s * .55, -1.0, .44), .05, .05, WORN, .006, IN, up=(0, 1, 0))
        m.box((s * .55, -1., .426), (.074, .204, .039), WORN, 0, .005, IN)
    m.box((0., -1., .19), (1.145, .032, .044), WORN, 0, .005, HAND)


@prop("Spinning_Wheel", FU, hull="box")
def _(m):
    m.beam((-.5, 0, .1), (.5, 0, .1), .12, .05, WORN, .008, IN)
    for s in (-1, 1):
        m.beam((s * .42, -.2, .03), (s * .42, .2, .03), .06, .06, WORN, .008, IN)
        m.beam((-.2, s * .09, .12), (-.2, s * .09, .62), .035, .05, WORN, .005, IN, up=(0, 1, 0))
    m.cylinder((-.2, -.14, .55), (-.2, .14, .55), .014, .014, 7, DARK, color=HAND)
    for y in (-.045, .045):
        torus(m, (-.2, y, .55), .36, .008, BAMBOO, axis="y", n=26, k=4)
        for k in range(6):
            a = math.pi * k / 6
            m.beam((-.2 - .36 * math.cos(a), y, .55 - .36 * math.sin(a)), (-.2 + .36 * math.cos(a), y, .55 + .36 * math.sin(a)), .008, .014, BAMBOO, 0, IN)
    m.beam((.4, 0, .12), (.4, 0, .5), .05, .05, WORN, .006, IN, up=(0, 1, 0))
    m.cylinder((.4, -.2, .5), (.4, .1, .5), .006, .004, 6, IRON, color=IN)
    m.cylinder((.4, -.16, .5), (.4, -.05, .5), .028, .012, 9, FLAX, color=IN, rings=2, bulge=.3)
    cord(m, smooth([(-.2, 0, .91), (.1, 0, .72), (.4, 0, .506)], 3), .002, FLAX, 3)
    cord(m, smooth([(-.2, 0, .19), (.1, 0, .36), (.4, 0, .494)], 3), .002, FLAX, 3)


@prop("Warp_Frame", FU, mount="lean", hull="box")
def _(m):
    """Warping pegs against the wall, thread laid back and forth."""
    for s in (-1, 1):
        m.beam((s * .7, -.22, 0), (s * .7, -.05, 1.7), .05, .05, WORN, .006, IN, up=(1, 0, 0))
    for z in (.3, 1.6):
        y = -.22 + .17 * z / 1.7
        m.beam((-.7, y, z), (.7, y, z), .04, .05, WORN, .005, IN)
    P = []
    for k in range(6):
        for s in (-1, 1):
            z = .4 + k * .21 + (.1 if s > 0 else 0)
            y = -.22 + .17 * z / 1.7
            m.cylinder((s * .7, y - .02, z), (s * .7, y - .16, z + .01), .011, .013, 6, PALE, color=HAND)
            P.append((s * .7, y - .08, z))
    for q in range(6):
        mt = (FLAX, FLAX, OCHRE)[q % 3]
        cord(m, [(x, y - .012 * q, z + .012) for x, y, z in P], .0035, mt, 3)


@prop("Dye_Vat_Indigo", T, hull="box", tone=OUT)
def _(m):
    vat(m, INDIGO)


@prop("Dye_Vat_Ochre", T, hull="box", tone=OUT)
def _(m):
    vat(m, OCHRE)


def vat(m, mat):
    staves(m, .52, .48, .72, 20, wall=.03)
    disc(m, (0, 0, .6), .47, mat, n=20, dome=.006, rough=.004)
    for i in range(9):                                                 # dribbles over the rim
        a = m.rng.random() * 6.283
        L = m.rng.uniform(.12, .5)
        u = np.array([math.cos(a), math.sin(a), 0])
        m.sweep([(-.014, -.002), (.014, -.002), (0, .003)], [u * .5 + (0, 0, .725), u * .527 + (0, 0, .7), u * (.525 - .04 * L) + (0, 0, .7 - L)], mat, color=m.tone, up=tuple(u + (0, 0, .001)))
    g = []
    for r in range(8):                                                 # a length being lifted out over a pole
        q = r / 7
        g.append([(-.2 + .4 * c / 8 + .02 * math.sin(r), .1 + .1 * math.sin(c * 1.9 + r * .5) * (1 - q) * .6, .6 + .42 * q) for c in range(9)])
    m.grid(np.array(g), mat, m.tone, .004)
    m.cylinder((-.56, .1, .76), (.0, .1, 1.05), .016, .016, 7, BAMBOO, color=HAND)
    m.cylinder((.0, .1, 1.05), (.62, .1, .8), .016, .016, 7, BAMBOO, color=HAND)


@prop("Dye_Rack", T, hull=[((-1.45, 0, 1.2), (.12, .7, 2.4)), ((1.45, 0, 1.2), (.12, .7, 2.4))], tone=OUT)
def _(m):
    """Two high rails with long dyed lengths falling almost to the ground."""
    for s in (-1, 1):
        for y in (-.35, .35):
            m.cylinder((s * 1.45, y, 0), (s * 1.45, y * .1, 2.5), .04, .032, 8, BAMBOO, color=OUT)
        torus(m, (s * 1.45, 0, 2.36), .06, .012, ROPE, axis="z", n=10, k=5)
        m.cylinder((s * 1.45, -.27, .6), (s * 1.45, .27, .6), .022, .022, 7, BAMBOO, color=OUT)
    m.cylinder((-1.65, 0, 2.42), (1.65, 0, 2.42), .035, .03, 9, BAMBOO, color=OUT)
    for x, w, mt, d1, d2 in ((-.95, .7, INDIGO, 1.95, 1.5), (-.1, .7, FLAX, 1.7, 1.9), (.8, .7, INDIGO, 1.85, 1.3)):
        hang(m, w, d1, mt, z=2.455, y=-.04, x=x, folds=3, amp=.04, rows=9, sway=.03, sag=.0)
        hang(m, w, d2, mt, z=2.455, y=.04, x=x, folds=3, amp=.03, rows=7, sway=-.02)
        m.grid([[(x - w / 2 + w * c / 6, -.045 + .03 * r, 2.45 + .012 * math.sin(math.pi * r / 3)) for c in range(7)] for r in range(4)], mt, m.tone, .004)


@prop("Cloth_Wall_Indigo", T, mount="hang", tone=OUT)
def _(m):
    m.cylinder((-.62, 0, 0), (.62, 0, 0), .014, .014, 7, BAMBOO, color=HAND)
    hang(m, 1.1, 1.5, INDIGO, z=.012, y=-.012, folds=5, amp=.035, rows=8)


@prop("Cloth_Wall_Ochre", T, mount="hang", tone=OUT)
def _(m):
    m.cylinder((-.62, 0, 0), (.62, 0, 0), .014, .014, 7, BAMBOO, color=HAND)
    hang(m, .5, 1.3, OCHRE, z=.012, y=-.012, x=-.3, folds=2, amp=.03, rows=7)
    hang(m, .5, 1.05, FLAX, z=.012, y=-.012, x=.28, folds=2, amp=.03, rows=6)


# -- lantern street ------------------------------------------------------------------------------------------------------------------
def lantern_profile(R, H, n=9, neck=.42):
    return [(R * (neck + (1 - neck) * math.sin(math.pi * (.08 + .84 * k / (n - 1))) ** .7), -H / 2 + H * k / (n - 1)) for k in range(n)]


def hoop(m, c, r, thick, n, slot=BAMBOO, color=None):
    """A split-cane hoop on the paper. Only its outer two faces show, so n sides cost 4n triangles; the grain runs round it."""
    a = 2 * math.pi * np.arange(n) / n
    v = [np.stack([c[0] + q * np.cos(a), c[1] + q * np.sin(a), np.full(n, c[2] + z)], 1) for q, z in ((r - thick * 1.2, -thick), (r + thick * .6, 0), (r - thick * 1.2, thick))]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(2) for i in range(n)]
    step, wide = 2 * math.pi * r / n, 2.06 * thick
    uv = [np.array([[k * wide, i * step], [k * wide, (i + 1) * step], [(k + 1) * wide, (i + 1) * step], [(k + 1) * wide, i * step]]) for k in range(2) for i in range(n)]
    m.add(np.vstack(v), f, slot, uvs=uv, color=m.tone if color is None else color)


def lantern_body(m, c, R, H, paper=FL, ribs=9, n=None, bare=False, arc=1.0, hang_h=.14, tassel=None, cap=DARK):
    """Bamboo hoops, paper drawn in between them, turned caps and a bail. A hanging lantern, met at arm's length, gets enough
    sides to look round; bench work and stock pass their own smaller n."""
    fine_round = n is None
    n = n or (28 if R < .12 else 36)
    c = np.asarray(c, float)
    prof = lantern_profile(R, H, ribs)
    if not bare:
        fine = []
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            fine += [(r0, z0), ((r0 + r1) / 2 - R * .018, (z0 + z1) / 2)]
        fine.append(prof[-1])
        if arc >= 1:
            m.lathe(fine, c, paper, n, IN)
        else:
            k = int(n * arc)
            v = [c + (r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for r, z in fine for i in range(k + 1)]
            f = [(a * (k + 1) + i, a * (k + 1) + i + 1, (a + 1) * (k + 1) + i + 1, (a + 1) * (k + 1) + i) for a in range(len(fine) - 1) for i in range(k)]
            m.add(v, f + [tuple(reversed(q)) for q in f], PLAIN, color=IN)
    for i, (r, z) in enumerate(prof):
        if fine_round:
            # Bare cane shows only where it binds the paper to the caps. The hoops between are pasted under the skin: they read
            # as darker ribs against the flame, and bare cane there would catch the lamp and outshine the paper.
            end = i in (0, len(prof) - 1)
            hoop(m, c + (0, 0, z), r + .001, max(.002, R * .014), n, BAMBOO if end else paper, None if end else (.9, *IN[1:]))
        else:
            torus(m, c + (0, 0, z), r + .001, max(.002, R * .014), BAMBOO, n=n, k=3)
    if bare:
        for i in range(12):
            a = 2 * math.pi * i / 12
            m.sweep([(-.004, -.0015), (.004, -.0015), (.004, .0015), (-.004, .0015)], [c + ((r + .003) * math.cos(a), (r + .003) * math.sin(a), z) for r, z in prof], BAMBOO, color=IN, up=(math.cos(a), math.sin(a), .001))
    r = prof[0][0]
    for s in (-1, 1):
        m.lathe([(r * 1.04, -.012), (r * 1.1, 0), (r * 1.04, .012), (r * .8, .014), (.001 if s < 0 else r * .5, .014)] if s > 0 else [(.001, -.014), (r * .8, -.014), (r * 1.04, -.012), (r * 1.1, 0), (r * 1.04, .012)], c + (0, 0, s * H / 2), cap, n if fine_round else 14, IN)
    if hang_h:
        t = c + (0, 0, H / 2)
        cord(m, smooth([t + (-r * .8, 0, 0), t + (-r * .5, 0, hang_h * .6), t + (0, 0, hang_h), t + (r * .5, 0, hang_h * .6), t + (r * .8, 0, 0)], 3), max(.0025, R * .012), IRON, 4)
    if tassel:
        b = c + (0, 0, -H / 2)
        cord(m, [b + (0, 0, -.01), b + (0, 0, -.05)], .003, ROPE, 4)
        blob(m, b + (0, 0, -.055), .014, tassel, 6)
        for i in range(12):
            a = 2 * math.pi * i / 12
            cord(m, [b + (.006 * math.cos(a), .006 * math.sin(a), -.06), b + (.016 * math.cos(a), .016 * math.sin(a), -.06 - R * .9)], .0025, tassel, 3)


for _n, _R, _H in (("Small", .1, .2), ("Medium", .15, .34), ("Large", .24, .46)):
    @prop(f"Lantern_{_n}", S, mount="hang", tone=IN, drop=_H + .16)
    def _(m, R=_R, H=_H):
        """Hanging paper lantern. Origin at the hook."""
        lantern_body(m, (0, 0, -H / 2 - .14), R, H, ribs=8 if R < .2 else 10, tassel=OCHRE if R > .12 else None)


@prop("Lantern_Red_Pair", S, mount="hang", tone=IN, drop=1.3)
def _(m):
    """The consequential threshold: two cinnabar lanterns on one cord. Origin at the hook."""
    for z in (-.4, -.93):
        lantern_body(m, (0, 0, z), .22, .34, "Paper_Lantern_Red", 9, tassel=CINNABAR if z < -.8 else None, hang_h=.0)
    cord(m, [(0, 0, 0), (0, 0, -.22)], .006, ROPE)
    cord(m, [(0, 0, -.57), (0, 0, -.76)], .006, ROPE)


@prop("Lantern_Bracket", S, mount="wall", tone=OUT, drop=.45)
def _(m):
    """Arm from a post or wall with a scroll brace and a medium lantern."""
    m.box((0, -.012, -.06), (.09, .024, .34), DARK, 0, .006, m.tone)
    m.beam((0, -.02, .06), (0, -.52, .09), .035, .045, DARK, .006, m.tone)
    m.sweep([(-.013, -.016), (.013, -.016), (.013, .016), (-.013, .016)], smooth([(0, -.02, -.18), (0, -.13, -.1), (0, -.22, .0), (0, -.36, .06)], 4), DARK, color=m.tone, up=(1, 0, 0))
    lantern_body(m, (0, -.46, -.24), .14, .32, ribs=8)


@prop("Lantern_Frames_Hung", T, mount="hang")
def _(m):
    """Bare frames waiting for paper, four on a pole. Origin at the middle of the pole."""
    m.cylinder((-1.0, 0, 0), (1.0, 0, 0), .018, .016, 8, BAMBOO, color=HAND)
    for x, R, H in ((-.72, .17, .34), (-.22, .2, .4), (.3, .14, .28), (.74, .19, .36)):
        lantern_body(m, (x, 0, -.12 - H / 2), R, H, bare=True, ribs=7, n=16)


@prop("Lanterns_Finished_Hung", T, mount="hang")
def _(m):
    """Finished, unlit: plain oiled paper, one red. Origin at the middle of the pole."""
    m.cylinder((-1.0, 0, 0), (1.0, 0, 0), .018, .016, 8, BAMBOO, color=HAND)
    for x, R, H, p in ((-.72, .19, .36, PLAIN), (-.24, .16, .3, PLAIN), (.24, .2, .38, CINNABAR), (.74, .17, .32, PLAIN)):
        lantern_body(m, (x, 0, -.12 - H / 2), R, H, p, ribs=8, n=16, tassel=OCHRE if p == CINNABAR else None)


@prop("Lantern_Half", T)
def _(m):
    """On the bench: a frame on its turning stand, papered two thirds round, the loose sheet ready."""
    m.box((0, 0, .015), (.26, .26, .03), DARK, 0, .006, IN)
    m.cylinder((0, 0, .03), (0, 0, .62), .012, .01, 7, WORN, color=IN)
    lantern_body(m, (0, 0, .33), .2, .4, ribs=9, n=20, bare=True, hang_h=0)
    lantern_body(m, (0, 0, .33), .2, .4, ribs=9, n=20, arc=.62, hang_h=0)
    m.grid([[(.24 + .3 * c / 5, -.16 + .2 * r / 4, .012 + .009 * math.sin(c + r)) for c in range(6)] for r in range(5)], PLAIN, IN, .001)
    pot(m, [(.04, 0), (.055, .02), (.05, .06)], (-.26, -.1, 0), CELADON, .004, 12, 3)
    disc(m, (-.26, -.1, .05), .045, FLAX, n=9)
    brush(m, (-.27, -.1, .06), (-.17, -.16, .13), .007)


@prop("Splints_Bamboo", T, hull="box")
def _(m):
    """Bundles of split bamboo standing in a cut barrel."""
    staves(m, .2, .18, .4, 12, wall=.016)
    for i in range(46):
        a, q = i * 2.4, .022 * math.sqrt(i)
        x, y = q * math.cos(a), q * math.sin(a)
        L = m.rng.uniform(1.05, 1.5)
        m.sweep([(-.006, -.0015), (.006, -.0015), (.006, .0015), (-.006, .0015)], [(x, y, .05), (x * 1.6, y * 1.6, L)], BAMBOO if i % 4 else PALE, color=IN, up=(math.cos(a), math.sin(a), 0))


@prop("Splint_Bench", T, hull="box")
def _(m):
    """Splitting horse: draw knife, half-split cane, curls underneath."""
    m.beam((-.6, 0, .5), (.6, 0, .5), .2, .06, WORN, .01, (.2, .8, 0, 1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * .48, sy * .06, 0, .47, .045, splay=(sx * .05, sy * .1))
    m.beam((.3, 0, .53), (.3, 0, .72), .09, .05, DARK, .008, IN, up=(1, 0, 0))
    m.cylinder((-.1, 0, .55), (.9, 0, .6), .022, .02, 8, BAMBOO, color=IN)
    for k in range(4):
        a = -.03 + .02 * k
        cord(m, smooth([(-.1, a * .5, .555), (-.4, a * 2.5, .6 - .02 * k), (-.75, a * 5, .5 - .07 * k)], 4), .005, PALE, 4)
    m.box((.05, 0, .585), (.03, .36, .012), IRON, 0, .002, HAND)
    for s in (-1, 1):
        m.cylinder((.05, s * .17, .585), (.12, s * .22, .585), .013, .015, 7, PALE, color=HAND)
    for i in range(16):
        m.box((m.rng.uniform(-.7, .4), m.rng.uniform(-.3, .3), .004), (m.rng.uniform(.06, .16), .008, .003), PALE, m.rng.uniform(0, 180), 0, IN)


@prop("Wick_Rack", T, hull="box")
def _(m):
    """Dipping frame: rows of candles growing on their wicks over a wax trough."""
    for s in (-1, 1):
        m.beam((s * .6, 0, 0), (s * .6, 0, 1.25), .05, .05, WORN, .006, IN, up=(0, 1, 0))
        m.box((s * .6, 0, .03), (.07, .6, .06), WORN, 0, .01, IN)
        m.beam((s * .6, -.24, 1.22), (s * .6, .24, 1.22), .04, .04, WORN, .005, IN)
    m.box((0, 0, .22), (.9, .4, .24), IRON, 0, .012, (.5, .3, 0, 1))
    m.box((0, 0, .335), (.84, .34, .02), CINNABAR, 0, 0, IN)
    for r, y in enumerate((-.18, -.06, .06, .18)):
        m.beam((-.58, y, 1.25), (.58, y, 1.25), .02, .02, BAMBOO, .003, HAND)
        for i in range(12):
            x = -.48 + i * .087
            cord(m, [(x, y, 1.24), (x, y, 1.12)], .0018, FLAX, 3)
            rad = .006 + .0045 * r
            m.cylinder((x, y, 1.14), (x, y, .84), rad * .6, rad, 7, CINNABAR if r != 1 else FLAX, color=IN)


@prop("Wick_Bundles", T, mount="wall")
def _(m):
    m.beam((-.6, -.02, 0), (.6, -.02, 0), .035, .05, WORN, .005, IN)
    for i in range(7):
        x = -.5 + i * .167
        m.cylinder((x, -.03, 0), (x, -.12, .02), .01, .011, 6, PALE, color=HAND)
        for k in range(10):
            a, q = k * 2.4, .012 * math.sqrt(k)
            cord(m, [(x + q * .5 * math.cos(a), -.08 + q * .5 * math.sin(a), .02), (x + q * math.cos(a), -.08 + q * math.sin(a), -.07), (x + 1.7 * q * math.cos(a), -.08 + 1.7 * q * math.sin(a), -.42 - m.rng.uniform(0, .05))], .0035, FLAX if i % 3 else OCHRE, 3)
        m.cylinder((x, -.08, -.05), (x, -.08, -.075), .022, .022, 7, CINNABAR, color=IN)


@prop("Paper_Vat", T, hull="box")
def _(m):
    """Cutting table for paper: straightedge, knife, stencil sheet with cut openings, scraps on the floor side."""
    planks(m, (0, 0, .76), (1.5, .8, .04), 3, "x", PALE, col=HAND)
    four_legs(m, 1.5, .8, 0, .74, .07, .04, 0, DARK)
    rails(m, 1.5, .8, .68, .024, .07, .04, .07, DARK)
    m.box((-.1, .02, .7825), (1.0, .56, .003), PLAIN, 2, 0, IN)
    for i in range(5):
        for k in range(3):
            x, y = -.45 + i * .15, -.14 + k * .15
            m.box((x, y, .7845), (.1, .1, .001), INK if (i + k) % 2 == 0 else CINNABAR, 45, 0, IN)
            m.box((x, y, .7852), (.05, .05, .001), PLAIN, 0, 0, IN)
    m.box((.1, .26, .792), (1.1, .05, .014), WORN, 2, .003, HAND)
    m.box((.45, -.1, .79), (.02, .16, .012), IRON, -30, .002, HAND)
    m.cylinder((.47, -.05, .795), (.52, .03, .795), .011, .012, 7, PALE, color=HAND)
    for i in range(14):
        m.box((m.rng.uniform(-.7, .7), m.rng.uniform(-.62, -.42), .003 + .001 * i), (m.rng.uniform(.03, .09), m.rng.uniform(.01, .05), .001), PLAIN if i % 3 else CINNABAR, m.rng.uniform(0, 180), 0, IN)
    m.top(.5, .05, .7, .3, .785)


@prop("Silk_Stretcher", T, hull="box")
def _(m):
    """Painter's silk laced in a tilted frame: a branch half painted, dishes on the ledge."""
    r = _rx(-12)
    q = Prop("q")
    q.rng = m.rng
    frame(q, (0, .0), 1.1, 1.3, .05, .035, WORN)
    q.box((0, 0, .65), (.9, .004, 1.1), FLAX, 0, 0, IN)
    for i in range(13):
        for s in (-1, 1):
            cord(q, [(s * .45, -.003, .12 + i * .088), (s * .53, -.02, .16 + i * .088)], .002, ROPE, 3)
    strip(q, (-.4, .3), (.12, .82), .05, .02, -.003, .002, "Bark", bow=.05)
    strip(q, (-.12, .55), (.02, 1.0), .026, .008, -.003, .002, "Bark", bow=-.04)
    for i in range(11):
        a, x, z = i * 2.4, -.14 + .034 * i, .52 + .042 * i
        for k in range(5):
            b = a + 1.257 * k
            strip(q, (x, z), (x + .034 * math.cos(b), z + .034 * math.sin(b)), .016, .024, -.0045, .0015, CINNABAR if i < 8 else PLAIN, seg=2)
    m.merge(q, (0, .0, .62), r)
    for s in (-1, 1):
        m.beam((s * .48, -.1, 0), (s * .5, .27, 1.85), .045, .045, WORN, .006, IN, up=(1, 0, 0))
        m.beam((s * .48, .55, 0), (s * .48, .2, 1.4), .035, .035, WORN, .005, IN, up=(1, 0, 0))
    m.box((0, -.09, .6), (1.1, .18, .024), WORN, 0, .005, HAND)
    for i, mt in enumerate((CINNABAR, INDIGO, OCHRE, INK)):
        pot(m, [(.022, 0), (.036, .012), (.038, .022)], (-.3 + .1 * i, -.11, .612), CELADON, .003, 11, 2)
        disc(m, (-.3 + .1 * i, -.11, .628), .032, mt, n=9)
    brush(m, (.2, -.12, .618), (.38, -.09, .62), .005)


# -- parasols and fans ------------------------------------------------------------------------------------------------------------------
def parasol(m, c, R, H, mat, ribs=16, bare=False, sag=.015, rot=None):
    q = Prop("q")
    q.rng = m.rng
    for i in range(ribs):
        a0, a1 = 2 * math.pi * i / ribs, 2 * math.pi * (i + 1) / ribs
        rows = []
        for t in (1, .66, .33, .04):
            z = -H * t ** 1.35
            row = []
            for k in range(4):
                b = a0 + (a1 - a0) * k / 3
                dip = sag * t * math.sin(math.pi * k / 3)
                rr = R * t * (1 - .02 * math.sin(math.pi * k / 3))
                row.append((rr * math.cos(b), rr * math.sin(b), z - dip))
            rows.append(row)
        if not bare or i % 16 < 6:
            q.grid(rows, mat, IN, .0015)
        q.sweep([(-.004, -.006), (.004, -.006), (.004, .003), (-.004, .003)], [(.03 * math.cos(a0), .03 * math.sin(a0), -.004), (R * .5 * math.cos(a0), R * .5 * math.sin(a0), -H * .5 ** 1.35 - .006), (R * math.cos(a0), R * math.sin(a0), -H - .005)], BAMBOO, color=IN)
        q.cylinder((.02 * math.cos(a0), .02 * math.sin(a0), -H * 1.5), (R * .5 * math.cos(a0), R * .5 * math.sin(a0), -H * .5 ** 1.35 - .01), .003, .003, 3, BAMBOO, caps=False, color=IN)
    q.cylinder((0, 0, .05), (0, 0, -R * 1.25), .013, .011, 8, WORN, color=HAND)
    q.cylinder((0, 0, -H * 1.42), (0, 0, -H * 1.58), .026, .026, 9, DARK, color=IN)
    q.lathe([(.05, -.02), (.02, .03), (.001, .035)], (0, 0, .01), DARK, 9, IN)
    m.merge(q, c, rot if rot is not None else 0.0)


@prop("Parasol_Open", T)
def _(m):
    """Open and resting on its rim and handle to dry."""
    parasol(m, (0, .08, .52), .55, .18, OCHRE, rot=_rx(66))


@prop("Parasol_Red", T)
def _(m):
    parasol(m, (0, .08, .52), .55, .18, CINNABAR, rot=_rx(66))


@prop("Parasol_Frame", T)
def _(m):
    """Ribs assembled, papered over six segments."""
    parasol(m, (0, 0, .7), .52, .17, PLAIN, bare=True)
    m.box((0, 0, .02), (.24, .24, .04), DARK, 0, .008, IN)


@prop("Parasols_Hung", T, mount="hang")
def _(m):
    """Three open under the ceiling, tops down the room. Origin at the ceiling hook."""
    for x, y, mt, R in ((-.75, 0, INDIGO, .5), (.1, .1, OCHRE, .58), (.95, -.05, FLAX, .48)):
        cord(m, [(x, y, 0), (x, y, -.3)], .003)
        parasol(m, (x, y, -.36), R, .17, mt)


@prop("Parasols_Closed", T, hull="box")
def _(m):
    """A stand of closed parasols, handles up."""
    for z in (.06, .52):
        frame_ring(m, z)
    for sx in (-1, 1):
        for sy in (-1, 1):
            leg(m, sx * .26, sy * .14, 0, .56, .035, mat=DARK)
    for i, mt in enumerate((OCHRE, INDIGO, CINNABAR, FLAX, OCHRE, INDIGO, FLAX)):
        x, y = -.2 + .068 * i, (-.05, .05)[i % 2]
        t = m.rng.uniform(-.05, .05)
        n = 10
        prof = [((.042 if j % 2 else .03) * math.cos(2 * math.pi * j / n), (.042 if j % 2 else .03) * math.sin(2 * math.pi * j / n)) for j in range(n)]
        m.sweep(prof, [(x, y, .07), (x + t * .3, y, .3), (x + t * .7, y, .66)], mt, color=IN, scale=lambda q: .55 + .7 * q)
        m.cylinder((x + t * .7, y, .66), (x + t, y, .92), .011, .012, 7, WORN if i % 2 else BAMBOO, color=HAND)


def frame_ring(m, z):
    for s in (-1, 1):
        m.beam((-.26, s * .14, z), (.26, s * .14, z), .022, .03, DARK, .003, IN)
        m.beam((s * .26, -.14, z), (s * .26, .14, z), .022, .03, DARK, .003, IN)
    m.box((0, 0, z - .01), (.5, .26, .012), DARK, 0, 0, IN) if z < .1 else None


def fan(m, c, R=.24, spread=150, mat=PLAIN, yaw=0.0, flat=True, art=None, lean=70):
    q = Prop("q")
    q.rng = m.rng
    n = 16
    a0 = math.radians(90 - spread / 2)
    A = [a0 + math.radians(spread) * i / n for i in range(n + 1)]
    rows = [[(r * math.cos(a), (-.004 if i % 2 else .004) * r / R, r * math.sin(a)) for i, a in enumerate(A[::-1])][::-1] for r in (R * .42, R * .7, R)]
    q.grid(rows, mat, IN, .001)
    for i, a in enumerate(A):
        q.beam((0, .006, 0), (R * .98 * math.cos(a), .006, R * .98 * math.sin(a)), .008, .003, BAMBOO if 0 < i < n else DARK, 0, HAND, up=(0, 1, 0))
    if art:
        for i in range(4):
            a = a0 + math.radians(spread) * (.2 + .18 * i)
            strip(q, (R * .55 * math.cos(a), R * .55 * math.sin(a)), (R * .9 * math.cos(a + .12), R * .9 * math.sin(a + .12)), .012, .003, -.006, .001, art, bow=.02)
    m.merge(q, c, _rx(90 - lean) @ rot_z(yaw) if not flat else rot_z(yaw) @ _rx(-90))


@prop("Fan_Folding", T)
def _(m):
    fan(m, (0, .06, .012), art=INDIGO)


@prop("Fans_Wall", T, mount="wall")
def _(m):
    """Seven fans spread on a rail, no two painted alike."""
    m.beam((-.9, -.012, -.62), (.9, -.012, -.62), .024, .04, WORN, .004, IN)
    m.beam((-.9, -.012, -.02), (.9, -.012, -.02), .024, .04, WORN, .004, IN)
    for i, (x, z, R, mt, art) in enumerate(((-.62, -.3, .25, PLAIN, INDIGO), (0, -.26, .28, PLAIN, CINNABAR), (.62, -.3, .25, OCHRE, INK), (-.33, -.62, .22, INDIGO, PLAIN), (.33, -.62, .22, PLAIN, "Moss"), (-.86, -.62, .16, OCHRE, None), (.86, -.62, .16, CINNABAR, None))):
        q = Prop("q")
        q.rng = m.rng
        fan(q, (0, 0, 0), R, 150 if i < 3 else 120, mt, flat=False, art=art, lean=90)
        m.merge(q, (x, -.045, z), 0.0)


@prop("Fans_Round", T)
def _(m):
    """Moon fans in a jar."""
    pot(m, [(.07, 0), (.095, .03), (.1, .14), (.085, .2)], mat=BROWN, t=.007, n=16, per=3)
    for i, (a, mt) in enumerate(((-28, PLAIN), (-9, INDIGO), (10, OCHRE), (30, PLAIN))):
        q = Prop("q")
        q.rng = m.rng
        q.cylinder((0, 0, 0), (0, 0, .3), .008, .007, 7, BAMBOO, color=HAND)
        q.cylinder((0, -.002, .41), (0, .002, .41), .13, .13, 20, mt, color=IN)
        torus(q, (0, 0, .41), .13, .0055, BAMBOO, axis="y", n=22, k=5)
        strip(q, (-.07, .36), (.06, .47), .018, .004, -.003, .001, INK if mt != INDIGO else PLAIN, bow=.02)
        m.merge(q, (.0, -.03 + .02 * i, .04), _ry(a))


# -- blades and practice --------------------------------------------------------------------------------------------------------------
def sword(m, a, b, sheath=DARK, n=8):
    """Sheathed straight sword from pommel a to chape b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    m.cylinder(a, a + d * .035, .02, .017, 9, BRONZE, color=HAND)
    rope(m, [a + d * .035, a + d * .19], .0135, INK, pitch=.03, per=3, k=6)
    up = np.array([0, 0, 1.0]) if abs(d[2]) < .9 else np.array([0, 1.0, 0])
    m.beam(a + d * .19, a + d * .215, .075, .026, BRONZE, .008, HAND, up)
    m.beam(a + d * .215, b, .036, .018, sheath, .006, HAND, up)
    for t in (.3, .5):
        m.beam(a + d * t, a + d * (t + .02), .041, .023, BRONZE, .003, IN, up)
    m.beam(b - d * .06, b, .04, .022, BRONZE, .005, IN, up)


@prop("Sword_Stand", FU)
def _(m):
    m.box((0, 0, .015), (.6, .18, .03), LACQ, 0, .008, IN)
    for s in (-1, 1):
        m.sweep([(-.012, -.035), (.012, -.035), (.012, .035), (-.012, .035)], [(s * .24, .02, .03), (s * .24, .01, .22), (s * .24, .03, .36)], LACQ, color=IN, up=(0, 1, 0))
        for z in (.16, .29):
            m.box((s * .24, -.035, z), (.022, .06, .02), LACQ, 0, .004, IN)
    sword(m, (-.5, -.04, .182), (.48, -.04, .182), LACQ)
    sword(m, (.48, -.04, .312), (-.44, -.04, .312), INDIGO)


@prop("Fittings_Tray", T)
def _(m):
    """Felt tray of guards, pommels and chapes in graded rows with a file laid across."""
    m.box((0, 0, .012), (.6, .36, .024), DARK, 0, .005, IN)
    m.box((0, 0, .025), (.55, .31, .003), INDIGO, 0, 0, IN)
    for s in (-1, 1):
        m.box((0, s * .175, .025), (.6, .012, .03), DARK, 0, .003, HAND)
        m.box((s * .295, 0, .025), (.012, .36, .03), DARK, 0, .003, HAND)
    for i in range(6):
        x = -.23 + i * .085
        torus(m, (x, .1, .032), .022 + .001 * i, .007, BRONZE if i % 2 else IRON, n=12, k=5)
        m.lathe([(.001, 0), (.014, .002), (.018, .012), (.01, .024), (.001, .025)], (x, .02, .027), BRONZE if i != 4 else "Stone_Pale", 9, HAND)
        m.beam((x, -.09, .035), (x, -.03, .035), .022, .012, BRONZE if i % 3 else IRON, .004, HAND)
    m.cylinder((-.05, -.14, .034), (.2, -.12, .034), .006, .004, 5, IRON, color=HAND)


@prop("Grindstone", T, hull="box")
def _(m):
    """Foot-turned whetstone over a water trough."""
    for s in (-1, 1):
        for y in (-1, 1):
            m.beam((s * .1, y * .32, 0), (s * .1, y * .08, .72), .05, .05, DARK, .005, IN, up=(1, 0, 0))
    m.cylinder((-.16, 0, .68), (.16, 0, .68), .016, .016, 8, IRON, color=HAND)
    m.cylinder((-.045, 0, .68), (.045, 0, .68), .26, .26, 26, "Stone_Ashlar", color=(.2, .6, 0, 1))
    m.box((0, 0, .36), (.16, .46, .12), WORN, 0, .008, IN)
    m.box((0, 0, .415), (.12, .42, .012), "Water", 0, 0, IN)
    m.beam((.16, 0, .68), (.16, .1, .58), .014, .025, IRON, .002, IN, up=(1, 0, 0))
    m.beam((.18, .1, .58), (.18, .02, .1), .014, .014, WORN, 0, IN, up=(1, 0, 0))
    m.beam((.18, .22, .05), (.18, -.32, .1), .08, .018, WORN, .004, HAND)


@prop("Anvil_Small", T, hull="box")
def _(m):
    m.cylinder((0, 0, 0), (0, 0, .5), .2, .18, 14, "Bark", color=IN)
    m.cylinder((0, 0, .495), (0, 0, .505), .175, .17, 14, PALE, color=IN)
    m.box((0, 0, .57), (.12, .1, .13), IRON, 0, .012, HAND)
    m.box((.02, 0, .655), (.3, .12, .05), IRON, 0, .008, (.1, .9, 0, 1))
    m.cylinder((-.12, 0, .655), (-.26, 0, .665), .035, .006, 8, IRON, color=HAND)
    handle(m, (.02, -.05, .695), (.26, -.1, .7), .012)
    m.box((.0, -.045, .7), (.045, .11, .04), IRON, 12, .005, HAND)


def staff(m, a, b, r=.0145, mat=PALE, wrap=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    m.cylinder(a, b, r, r * .9, 8, mat, color=(.1, .7, 0, 1), rings=2, bulge=.06)
    if wrap:
        rope(m, [a + (b - a) * .42, a + (b - a) * .6], r * 1.25, wrap, pitch=.035, per=3, k=6)


@prop("Rack_Staffs", FU, mount="lean", hull="box")
def _(m):
    """Practice staffs in a raked frame, the middle one newly wrapped, one notch empty."""
    for s in (-1, 1):
        m.beam((s * .85, -.42, .03), (s * .78, -.06, 1.5), .06, .07, DARK, .008, IN, up=(1, 0, 0))
        m.beam((s * .85, -.5, .035), (s * .85, -.02, .035), .07, .07, DARK, .01, IN)
        m.beam((s * .83, -.04, .05), (s * .8, -.1, 1.2), .04, .04, DARK, .006, IN, up=(1, 0, 0))
    for z in (.32, 1.25):
        y = -.42 + .36 * z / 1.5
        m.beam((-.85, y, z), (.85, y, z), .05, .07, DARK, .006, HAND)
    m.box((0, -.46, .017), (1.66, .076, .0125), DARK, 0, .003, IN)
    m.box((0, -.492, .039), (1.656, .013, .043), DARK, 0, .003, HAND)
    for i in range(8):
        x = -.68 + i * .194
        h = 1.86 + .05 * (i % 3)
        if i != 5:
            staff(m, (x, -.47, .02), (x * .97, -.05, h), wrap=FLAX if i == 3 else (INDIGO if i == 6 else None), mat=PALE if i % 3 else WORN)
        for z in (.32, 1.25):
            back = -.42 + .36 * z / 1.5
            rest = -.47 + .42 * (z - .02) / (h - .02) + .012
            m.box((x, (back + rest) / 2, z), (.075, back - rest, .05), DARK, 0, .004, HAND)
            m.box((x + .097, back - .045, z + .005), (.016, .06, .03), DARK, 0, .004, IN)
            if i == 5:
                m.box((x, rest, z), (.038, .004, .027), WORN, 0, .001, HAND)


STEEL = (.120, .410, .024)                       # centre and size, in metres of texture, of a patch of Iron without rust


def ground(m, sections, colors):
    """Blade of ground steel through cross sections of five points: back, bevel and edge, each side. Its texture is one clean patch drawn
    out along the blade, since the rust scale of Iron reads as dirt on a hand's breadth of steel."""
    v = np.array(sections, float).reshape(-1, 3)
    n = len(sections)
    f = [(5 * i + a, 5 * i + b, 5 * i + 5 + b, 5 * i + 5 + a) for i in range(n - 1) for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0))] + [(4, 3, 2, 1, 0), tuple(5 * n - 5 + k for k in range(5))]
    across = np.tile([0, .55, 1, .55, 0], n)
    along = np.repeat(np.linspace(0, 1, n), 5)
    uv = np.stack([STEEL[0] + (across - .5) * STEEL[2], STEEL[1] + (along - .5) * STEEL[2]], 1)
    m.add(v, f, IRON, [uv[list(q)] for q in f], np.tile(colors, (n, 1)), jitter=False)


POLISH = [(.06, .55, 0, 1), (0, .8, 0, 1), (0, 1, 0, 1), (0, .8, 0, 1), (.06, .55, 0, 1)]


def crescent(m, x, y, z, side=1, L=.35):
    """Crescent blade of a long-hafted sword: straight back with a spur, belly widening to a point that sweeps back."""
    t = np.linspace(0, 1, 15)
    edge = np.interp(t, (0, .1, .3, .55, .75, .9, 1), (.016, .034, .056, .072, .070, .046, -.012))
    back = np.interp(t, (0, .2, .5, .8, 1), (-.016, -.014, -.017, -.022, -.016))
    ground(m, [[(x + side * u, y + w, z + L * q) for u, w in ((b, .0038), (b + (e - b) * .55, .0032), (e, 0), (b + (e - b) * .55, -.0032), (b, -.0038))] for q, e, b in zip(t, edge, back)], POLISH)
    p = [(-.012, .46), (-.052, .60), (-.014, .56)]
    q = [(x + side * u, y + w, z + L * k) for w in (.003, -.003) for u, k in p]
    m.add(q, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], IRON, color=(.06, .6, 0, 1))
    m.lathe([(.017, 0), (.024, .008), (.021, .03), (.014, .05), (.001, .052)], (x, y, z - .022), BRONZE, 10, HAND)


def leaf(m, x, y, z, L=.32):
    """Leaf-shaped spear head with a middle ridge, on a turned socket."""
    t = np.linspace(0, 1, 11)
    half = np.interp(t, (0, .12, .3, .6, 1), (.008, .012, .026, .018, .001))
    v = [[(x - w, y, z + L * q), (x, y - .009 * (1 - q) - .001, z + L * q), (x + w, y, z + L * q), (x, y + .009 * (1 - q) + .001, z + L * q)] for q, w in zip(t, half)]
    f = [(4 * i + a, 4 * i + (a + 1) % 4, 4 * i + 4 + (a + 1) % 4, 4 * i + 4 + a) for i in range(10) for a in range(4)] + [(3, 2, 1, 0), (40, 41, 42, 43)]
    uv = np.array([(STEEL[0] + (k - .5) * STEEL[2], STEEL[1] + (q - .5) * STEEL[2]) for q in t for k in (0, .5, 1, .5)])
    m.add(np.array(v).reshape(-1, 3), f, IRON, [uv[list(q)] for q in f], np.tile([(0, 1, 0, 1), (.04, .6, 0, 1)] * 2, (11, 1)), jitter=False)
    m.cylinder((x, y, z - .06), (x, y, z + .02), .018, .011, 9, BRONZE, color=HAND)


@prop("Rack_Spears", FU, mount="lean", hull="box")
def _(m):
    """Two spears, two crescent blades and two capped staffs, edges turned the same way out."""
    for s in (-1, 1):
        m.beam((s * .7, -.16, 0), (s * .7, -.16, 1.5), .06, .06, LACQ, .008, IN, up=(0, 1, 0))
        m.box((s * .7, -.17, .04), (.08, .36, .08), LACQ, 0, .012, IN)
    for z in (.25, 1.35):
        m.beam((-.7, -.16, z), (.7, -.16, z), .09, .05, LACQ, .006, HAND)
    for i in range(6):
        x = -.55 + i * .22
        m.cylinder((x, -.16, .08), (x, -.16, 2.15), .016, .014, 8, WORN, color=(.1, .7, 0, 1))
        if i in (0, 5):
            leaf(m, x, -.16, 2.15, .30)
        elif i in (1, 4):
            crescent(m, x, -.16, 2.14, 1 if i == 1 else -1, .31)
        else:
            m.cylinder((x, -.16, 2.15), (x, -.16, 2.2), .02, .02, 8, BRONZE, color=IN)
        torus(m, (x, -.16, 2.12), .017, .009, CINNABAR if i in (0, 5) else INDIGO, n=8, k=4)


@prop("Post_Training", FU, hull=[((0, 0, .8), (.36, .36, 1.6))])
def _(m):
    """Striking post: rope wrap crushed at two heights, splintered shoulder, sand box foot."""
    m.box((0, 0, .09), (.7, .7, .18), DARK, 0, .02, IN)
    m.box((0, 0, .175), (.6, .6, .02), "Gravel", 0, 0, IN)
    m.cylinder((0, 0, .1), (0, 0, 1.62), .12, .11, 14, WORN, color=(.2, .5, 0, 1), rings=4, bulge=.03)
    for z0, z1 in ((.55, .82), (1.12, 1.38)):
        n = int((z1 - z0) / .03)
        p = [(.133 * math.cos(a), .133 * math.sin(a), z0 + .03 * a / 6.283) for a in np.linspace(0, 6.283 * n, 12 * n)]
        rope(m, p, .016, FLAX if z0 < 1 else ROPE, pitch=.09, per=2, k=5)
    for i in range(5):
        a = -1.6 + i * .25
        m.box((.125 * math.cos(a), .125 * math.sin(a), .98 + .02 * i), (.012, .02, .12), PALE, math.degrees(a) + 90, .002, (0, 1, 0, 1))


@prop("Dummy_Wooden", FU, hull=[((0, 0, .8), (.4, .6, 1.6))])
def _(m):
    m.cylinder((0, 0, 0), (0, 0, 1.55), .11, .11, 14, WORN, color=(.15, .7, 0, 1), rings=2)
    m.box((0, 0, .05), (.8, .16, .1), DARK, 0, .014, IN)
    m.box((0, 0, .05), (.16, .8, .1), DARK, 0, .014, IN)
    for x, z in ((-.16, 1.2), (.16, 1.14), (0, .92)):
        m.cylinder((x * .3, -.02, z), (x * 1.6, -.42, z), .026, .018, 9, PALE, color=(.1, .9, 0, 1))
    m.cylinder((0, -.05, .62), (.08, -.32, .45), .036, .034, 9, PALE, color=(.1, .9, 0, 1))
    m.cylinder((.08, -.32, .45), (.08, -.36, .12), .034, .028, 9, PALE, color=(.1, .9, 0, 1))


@prop("Staffs_Leaning", FU, mount="lean")
def _(m):
    """Two staffs left against the wall, one wrapped where it was held."""
    staff(m, (-.1, -.42, 0), (-.04, -.02, 1.82), wrap=FLAX)
    staff(m, (.16, -.36, 0), (.06, -.02, 1.75), mat=WORN)


@prop("Coat_On_Seat", FU, drape=True)
def _(m):
    """A coat dropped over a stool or bench end by someone who has just stepped away. Origin on the seat."""
    R, C = 15, 15
    g = np.zeros((R, C, 3))
    for r in range(R):
        for c in range(C):
            u, v = c / (C - 1) * 2 - 1, r / (R - 1)
            y = -.4 + .78 * v
            x = u * (.24 + .05 * math.sin(v * 7))
            z = .022 + .012 * math.sin(u * 8 + v * 5) + .01 * math.sin(v * 17)
            if y < -.14:
                z = .012 - (-.14 - y) * 1.0 - .02 * abs(math.sin(u * 7))
                y = -.17 - .03 * math.sin(u * 9) * min(1, (-.14 - (-.4 + .78 * v)) * 6)
            if y > .15:
                z = .012 - (y - .15) * 1.0
                y = .18
            g[r, c] = (x, y, max(z, -.3))
    m.grid(g, INDIGO, IN, .006)
    for s in (-1, 1):
        p = smooth([(s * .2, .02, .03), (s * .31, -.06, .0), (s * .33, -.1, -.14), (s * .31, -.12, -.3 if s > 0 else -.22)], 4)
        m.sweep([(.07 * math.cos(a), .018 * math.sin(a)) for a in np.linspace(0, 6.283, 9)[:-1]], p, INDIGO, color=IN, up=(s, 0, .2), scale=lambda t: .8 + .45 * t)
    m.sweep([(-.022, -.003), (.022, -.003), (.022, .003), (-.022, .003)], smooth([(-.14, .1, .044), (-.05, -.02, .046), (.03, -.1, .042), (.05, -.19, -.05), (.04, -.21, -.24)], 4), FLAX, color=IN)
    m.sweep([(-.028, -.003), (.028, -.003), (.028, .003), (-.028, .003)], smooth([(.22, .08, .035), (.1, .02, .05), (.0, .06, .05), (-.12, -.02, .05), (-.2, -.17, -.02), (-.2, -.2, -.26)], 4), OCHRE, color=IN)


# -- feet, needles, paper binding, clay -----------------------------------------------------------------------------------------------------
def shoe(m, c, yaw=0.0, L=.25, mat=STRAW, boot=False, muddy=False):
    r = rot_z(yaw)
    c = np.asarray(c, float)
    n = 14
    o = []
    for i in range(n):
        a = 2 * math.pi * i / n
        w = .045 * (1 - .22 * math.sin(a))
        o.append((w * math.cos(a), L / 2 * math.sin(a)))
    col = (.8 if muddy else .3, .5, 0, .6)
    v = [c + r @ np.array([x, y, z]) for z in (0, .018) for x, y in o]
    f = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    m.add(v, f, mat if not boot else FLAX, color=col)
    if boot:
        rings = []
        for z, sx, y0, y1 in ((.018, 1, -L / 2 + .008, L / 2 - .008), (.06, .98, -L / 2 + .02, L / 2 - .01), (.09, .85, -.02, L / 2 - .02), (.16, .82, .02, L / 2 - .02), (.26, .95, .015, L / 2 + .0)):
            rings.append([c + r @ np.array([.042 * sx * math.cos(a), (y0 + y1) / 2 + (y1 - y0) / 2 * math.sin(a), z]) for a in np.linspace(0, 2 * math.pi, 13)])
        m.grid(rings, INK, col, .005)
    else:
        for s in (-1, 1):
            m.sweep([(-.007, -.003), (.007, -.003), (.007, .003), (-.007, .003)], [c + r @ np.array(p) for p in smooth([(0, -L * .36, .02), (s * .025, -L * .18, .05), (s * .044, L * .05, .02)], 3)], ROPE, color=col)
        m.sweep([(-.006, -.003), (.006, -.003), (.006, .003), (-.006, .003)], [c + r @ np.array(p) for p in smooth([(-.042, L * .08, .02), (-.03, L * .3, .06), (.03, L * .3, .06), (.042, L * .08, .02)], 3)], ROPE, color=col)
    if muddy:
        for _k in range(5):
            blob(m, c + r @ np.array([m.rng.uniform(-.05, .05), m.rng.uniform(-L / 2, L / 2), .006]), .014, "Earth", 5, squash=.6)


@prop("Sandals_Muddy", S, flat=True, tone=(.6, .2, 0, .6))
def _(m):
    """Two pairs kicked off at the sill, small ones set straight beside them, mud prints around."""
    shoe(m, (-.22, .0, 0), 12, muddy=True)
    shoe(m, (-.1, .05, 0), -9, muddy=True)
    shoe(m, (.08, .03, 0), 3, L=.19)
    shoe(m, (.18, .03, 0), 1, L=.19)
    for i in range(7):
        disc(m, (m.rng.uniform(-.3, 0), m.rng.uniform(-.24, .12), .001), m.rng.uniform(.02, .05), "Earth", n=7, dome=.003)


@prop("Sandal_Rack", T, hull="box")
def _(m):
    """Stepped display of straw sandals and cloth boots."""
    for k in range(3):
        z, y = .3 + k * .32, -.16 + k * .16
        m.box((0, y, z), (1.2, .28, .024), WORN, 0, .005, HAND)
        for i in range(5):
            if (i, k) in ((3, 0), (1, 2)):
                continue
            x = -.46 + i * .23
            boot = k == 2 or (k == 1 and i > 2)
            for s in (-1, 1):
                shoe(m, (x + s * .052, y, z + .013), m.rng.uniform(-4, 4), mat=STRAW if i % 2 else FLAX, boot=boot)
    for s in (-1, 1):
        m.beam((s * .58, -.24, 0), (s * .58, -.24, .3), .035, .035, WORN, .004, IN, up=(0, 1, 0))
        m.beam((s * .58, .24, 0), (s * .58, .24, .95), .035, .035, WORN, .004, IN, up=(0, 1, 0))
        for k in range(3):
            z, y = .28 + k * .32, -.16 + k * .16
            m.beam((s * .58, y - .12, z), (s * .58, .24, z), .024, .03, WORN, .003, IN)


@prop("Cobbler_Bench", T, hull="box")
def _(m):
    """Low bench with a last on its peg, awl, waxed thread and a sole half stitched."""
    planks(m, (0, 0, .42), (1.1, .42, .04), 2, "x", WORN, col=(.3, .7, 0, 1))
    four_legs(m, 1.1, .42, 0, .4, .05, .02, .02)
    m.cylinder((-.3, 0, .44), (-.3, 0, .62), .02, .02, 8, DARK, color=IN)
    shoe(m, (-.3, 0, .62), 90, boot=True)
    shoe(m, (.05, -.05, .441), 70)
    m.cylinder((.2, .08, .45), (.27, .1, .45), .012, .014, 7, PALE, color=HAND)
    m.cylinder((.2, .08, .45), (.13, .06, .447), .003, .0008, 5, IRON, color=IN)
    cord(m, smooth([(.05, .05, .47), (.16, .0, .445), (.24, -.08, .445), (.38, -.04, .444)], 4), .002, FLAX, 4)
    m.lathe([(.03, 0), (.035, .01), (.012, .02), (.012, .05), (.035, .06), (.03, .07), (.001, .07)], (.42, -.05, .44), PALE, 10, HAND)
    for i in range(5):
        m.box((m.rng.uniform(-.5, .5), m.rng.uniform(-.38, -.26), .003), (.06, .03, .004), INK if i % 2 else FLAX, m.rng.uniform(0, 180), 0, IN)
    m.top(.1, -.15, .5, .18, .44)


@prop("Shears_Cloth", T)
def _(m):
    """Tailor's cut in progress: chalked cloth, shears in the bite, measuring stick."""
    m.grid([[(-.42 + .84 * c / 12, -.24 + .48 * r / 6, .004 + .004 * math.sin(c * 1.3) * math.sin(r * 1.7)) for c in range(13)] for r in range(7)], INDIGO, IN, .003)
    for a, b in (((-.3, -.12), (.05, -.12)), ((-.3, -.12), (-.34, .14)), ((-.34, .14), (.1, .16))):
        n = np.array([b[0] - a[0], b[1] - a[1]])
        m.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, .0125), (np.linalg.norm(n), .004, .001), PLAIN, math.degrees(math.atan2(n[1], n[0])), 0, IN)
    for s in (-1, 1):
        m.beam((.06, -.12 + s * .004, .018), (.24, -.12 + s * .045, .02), .016, .004, IRON, .001, HAND)
        torus(m, (.3, -.12 + s * .07, .02), .045, .006, IRON, n=12, k=5)
    m.beam((-.35, .2, .014), (.36, .21, .014), .024, .008, BAMBOO, .001, HAND)


@prop("Robe_Stand", FU, hull="box")
def _(m):
    """Half-finished gown on a cross stand, one sleeve still pinned on in flax."""
    m.beam((0, 0, .04), (0, 0, 1.5), .04, .04, WORN, .006, IN, up=(0, 1, 0))
    for a in (0, 90):
        m.box((0, 0, .025), (.5, .05, .05), WORN, a, .01, IN)
    m.cylinder((-.7, 0, 1.42), (.7, 0, 1.42), .014, .014, 7, BAMBOO, color=HAND)
    for y, sgn in ((-.03, 1), (.03, -1)):
        hang(m, .56, 1.12, INDIGO, z=1.44, y=y, folds=4, amp=.02, rows=8, flare=.25)
        hang(m, .42, .46, INDIGO, z=1.438, y=y, x=-.45, folds=2, amp=.012, rows=5)
        hang(m, .4, .44, FLAX, z=1.438, y=y, x=.46, folds=2, amp=.012, rows=5)
    for s in (-1, 1):
        m.sweep([(-.03, -.004), (.03, -.004), (.03, .004), (-.03, .004)], smooth([(s * .06, -.02, 1.46), (s * .04, -.06, 1.3), (-.08, -.065, .95)], 3), OCHRE, color=IN, up=(0, 1, 0))


@prop("Book_Press", T, hull="box")
def _(m):
    """Screw press squeezing eight new volumes, sewing frame thread trailing."""
    m.box((0, 0, .04), (.62, .42, .08), DARK, 0, .012, IN)
    for s in (-1, 1):
        m.beam((s * .27, 0, .08), (s * .27, 0, .72), .07, .1, DARK, .008, IN, up=(0, 1, 0))
    m.box((0, 0, .73), (.66, .16, .1), DARK, 0, .012, IN)
    rope(m, [(0, 0, .42), (0, 0, .86)], .028, WORN, pitch=.05, per=4, lobes=1, k=8)
    m.cylinder((-.22, 0, .84), (.22, 0, .84), .015, .015, 7, PALE, color=(.1, .9, 0, 1))
    m.box((0, 0, .4), (.44, .34, .04), WORN, 0, .006, HAND)
    z = .08
    for i in range(7):
        book(m, (m.rng.uniform(-.01, .01), m.rng.uniform(-.01, .01), z), .24, .3, .043, INDIGO if i % 3 else OCHRE, 90 + m.rng.uniform(-2, 2))
        z += .043


@prop("Potter_Wheel", T, hull="box")
def _(m):
    """Kick wheel with a bowl still wet on the head."""
    m.cylinder((0, 0, .02), (0, 0, .1), .42, .42, 22, "Stone_Ashlar", color=(.4, .6, 0, 1))
    m.cylinder((0, 0, .1), (0, 0, .56), .03, .03, 9, DARK, color=IN)
    m.cylinder((0, 0, .56), (0, 0, .59), .17, .17, 18, WORN, color=(.5, .5, 0, 1))
    pot(m, [(.05, .59), (.07, .61), (.12, .67), (.13, .71)], mat="Earth", t=.012, n=18, per=3)
    for s in (-1, 1):
        m.beam((s * .46, .1, 0), (s * .46, .1, .62), .05, .05, WORN, .006, IN, up=(0, 1, 0))
    m.beam((-.46, .1, .62), (.46, .1, .62), .14, .035, WORN, .006, (.6, .5, 0, 1))
    blob(m, (.3, .1, .69), .06, "Earth", 8, squash=.8)
    pot(m, [(.04, 0), (.055, .02), (.055, .07)], (-.32, .1, .64), BROWN, .005, 11, 2)


@prop("Clay_Drying", T)
def _(m):
    """A plank of leather-hard cups and one slumped failure."""
    m.box((0, 0, .012), (1.1, .24, .024), WORN, 0, .004, (.5, .3, 0, 1))
    for i in range(9):
        x = -.46 + i * .115
        if i == 6:
            blob(m, (x, 0, .045), .045, "Earth", 8, squash=.55)
            continue
        pot(m, [(.025, 0), (.03, .008), (.042, .05), (.044, .07)], (x, m.rng.uniform(-.03, .03), .024), "Earth" if i > 3 else BROWN, .005, 12, 2)


@prop("Reed_Weaving", T)
def _(m):
    """Mat in progress on the floor: finished edge rolled, loose reeds fanned."""
    for i in range(20):
        y = -.3 + i * .032
        L = .5 if i < 13 else m.rng.uniform(.75, .95)
        m.box((L - .5, y, .006 + .002 * (i % 2)), (L * 2, .028, .006), STRAW, 0 if i < 13 else m.rng.uniform(-5, 5), 0, (.1 + .1 * (i % 3), .2, 0, 1))
    for i in range(24):
        x = -.46 + i * .04
        m.box((x, -.1, .0125 + .001 * (i % 2)), (.014, .42, .003), STRAW, 0, 0, (.3, .2, 0, 1))
    bolt(m, (0, -.36, .05), 1.0, .05, STRAW, core=False, tail=0)


@prop("Reed_Bundle", T, hull="box", tone=OUT)
def _(m):
    for i in range(60):
        a, q = i * 2.4, .018 * math.sqrt(i)
        L = m.rng.uniform(1.2, 1.7)
        x, z = q * math.cos(a), .15 + q * math.sin(a)
        m.cylinder((x * 1.35, -L / 2, z * 1.1 - .015), (x, 0, z), .006, .006, 4, STRAW, caps=False, color=m.tone)
        m.cylinder((x, 0, z), (x * 1.5, L / 2, z * 1.12 - .018), .006, .004, 4, STRAW, color=m.tone, caps=False)
    for y in (-.3, .3):
        rope(m, [(.155 * math.cos(a), y, .15 + .145 * math.sin(a)) for a in np.linspace(0, 6.4, 16)], .011, per=3)
