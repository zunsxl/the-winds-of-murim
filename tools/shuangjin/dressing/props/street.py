"""Things that stand, lean and hang outdoors: carts, awnings, stalls, racks, scales, rain gear, repairs."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403
from tools.shuangjin.dressing.props.goods import _rub, _rx, _ry, tea_chest

S, T = "Street", "Trade"


def wheel(m, c, R=.46, spokes=10, w=.05):
    c = np.asarray(c, float)
    n = 18
    for i in range(6):                                              # six felloes with open joints
        a0, a1 = 2 * math.pi * i / 6 + .012, 2 * math.pi * (i + 1) / 6 - .012
        A = np.linspace(a0, a1, 5)
        m.sweep([(-w / 2, -.035), (w / 2, -.035), (w / 2, .035), (-w / 2, .035)], [c + (0, (R - .035) * math.cos(a), (R - .035) * math.sin(a)) for a in A], WORN, color=(.4, .3, 0, 0), up=(1, 0, .0001))
    torus(m, c, R, .009, IRON, axis="x", n=n, k=4)
    m.cylinder(c + (-.09, 0, 0), c + (.09, 0, 0), .07, .06, 12, DARK, color=OUT)
    for i in range(spokes):
        a = 2 * math.pi * i / spokes
        d = np.array([0, math.cos(a), math.sin(a)])
        m.beam(c + d * .055, c + d * (R - .06), .03, .022, WORN, 0, OUT, up=(1, 0, 0))


@prop("Handcart", S, hull=[((0, .1, .4), (1.2, 1.7, .8))], tone=OUT)
def _(m):
    """Two-wheeled freight cart resting on its prop leg, one deck board replaced, handles to the front."""
    for s in (-1, 1):
        wheel(m, (s * .54, .15, .46))
        m.beam((s * .36, .95, .56), (s * .34, -1.35, .62), .06, .07, WORN, .01, (.2, .4, 0, 0))
        m.cylinder((s * .34, -1.35, .62), (s * .33, -1.62, .635), .026, .022, 9, WORN, color=(.1, .9, 0, 0))
    m.cylinder((-.6, .15, .46), (.6, .15, .46), .03, .03, 8, IRON, color=OUT)
    planks(m, (0, .1, .615), (.86, 1.6, .03), 6, "y", WORN, gap=.01, mats=(WORN, WORN, WORN, PALE, WORN, WORN), col=OUT)
    for y in (.8, .1, -.6):
        m.beam((-.4, y, .576), (.4, y, .576), .05, .056, DARK, .006, OUT)
    m.beam((0, -.75, .56), (0, -.95, 0), .05, .05, WORN, .006, OUT, up=(1, 0, 0))
    for s in (-1, 1):
        for y in (.86, -.66):
            m.beam((s * .4, y, .6), (s * .4, y, .9), .035, .035, WORN, .004, OUT, up=(0, 1, 0))
        m.beam((s * .4, .86, .88), (s * .4, -.66, .88), .03, .035, WORN, .004, OUT)
    rope(m, smooth([(-.4, .6, .9), (-.44, .5, .72), (-.42, .35, .62), (-.44, .2, .75), (-.4, .1, .9)], 5), .009, per=3)
    # Oak axle boxes and iron keepers take the load under the shafts. A stretcher anchors the parking leg.
    bearings = Prop("Handcart_Bearings")
    bearings.box((0, -.685, .578), (.745, .083, .052), DARK, 0, .005, OUT)
    bearings.box((0, -.73, .556), (.084, .128, .067), WORN, 0, .009, OUT)
    for s in (-1, 1):
        x = s * .353
        bearings.box((x, .15, .504), (.103, .172, .152), DARK, 0, .011, OUT)
        bearings.box((x, .15, .43), (.115, .187, .016), IRON, 0, .003, OUT)
        for y in (.083, .217):
            bearings.cylinder((x, y, .413), (x, y, .437), .013, .014, 7, IRON, color=OUT)
        bearings.cylinder((s * .399, .15, .46), (s * .458, .15, .46), .049, .056, 12, WORN, color=OUT)
        # Both ferrules follow the taper and the rise of the shaft.
        grip = np.array([s * .34, -1.35, .62])
        axis = np.array([-s * .01, -.27, .015])
        for a, b in ((.15, .23), (.84, .92)):
            bearings.cylinder(grip + a * axis, grip + b * axis, .0285 - .004 * a, .0285 - .004 * b, 10, DARK, color=(.1, .65, 0, 0))
    m.merge(bearings)
    m.top(-.36, -.6, .36, .82, .632)


@prop("Handcart_Loaded", S, hull=[((0, .1, .7), (1.2, 1.7, 1.4))], tone=OUT)
def _(m):
    """Two lower chests with a third spanning their cleats, bound for the scales."""
    REG["Handcart"]["fn"](m)
    m.tops = []
    for y, z, a in ((.5, .632, 90), (-.15, .632, 90), (.175, 1.12, 88)):
        q = Prop("q")
        q.rng, q.tone = m.rng, OUT
        tea_chest(q, b=0)
        m.merge(q, (0, y, z), a)
    rope(m, smooth([(-.42, .3, .62), (-.33, .28, 1.1), (-.26, .26, 1.63), (.26, .24, 1.63), (.33, .22, 1.1), (.42, .2, .62)], 5), .011, per=3)
    for y in (-.036, .386):
        m.box((0, y, 1.106), (.452, .065, .03), WORN, 0, .004, OUT)
    # A crowned rubbing block prevents the tensioned rope from cutting the lid.
    profile = ((-.271, 1.617), (-.195, 1.655), (-.104, 1.684), (0., 1.686),
               (.104, 1.684), (.195, 1.655), (.271, 1.617))
    m.sweep([(x, z - 1.58) for x, z in profile] + [(.271, 0.), (-.271, 0.)],
            [(0, .208, 1.58), (0, .292, 1.58)], DARK, color=(.35, .58, 0, 0))


@prop("Carry_Pole", S, tone=OUT)
def _(m):
    """Shoulder pole set down across two baskets, one empty, one of greens."""
    from tools.shuangjin.dressing.props.goods import weave as wv
    for s in (-1, 1):
        wv(m, [(.18, 0), (.23, .07), (.26, .24)], 20, 7, c=(s * .72, 0, 0))
        for k in range(3):
            a = 2 * math.pi * k / 3 + .4
            cord(m, smooth([(s * .72 + .25 * math.cos(a), .25 * math.sin(a), .24), (s * .72 + .1 * math.cos(a), .1 * math.sin(a), .3), (s * .74, .0, .3)], 3), .006)
    disc(m, (.72, 0, .16), .22, "Moss", dome=.09, rough=.03, n=14)
    m.sweep([(.024 * math.cos(a), .014 * math.sin(a)) for a in np.linspace(0, 6.283, 9)[:-1]], smooth([(-.95, .02, .285), (-.4, .0, .3), (.4, -.02, .3), (.95, -.03, .285)], 4), BAMBOO, color=(.1, .8, 0, 0))


@prop("Carry_Pole_Chests", S, hull=[((-.62, 0, .25), (.6, .5, .5)), ((.62, 0, .25), (.6, .5, .5))], tone=OUT)
def _(m):
    """Two small chests set down with the pole through their loops: a carrier's rest at the turn."""
    for s in (-1, 1):
        q = Prop("q")
        q.rng, q.tone = m.rng, OUT
        tea_chest(q, .5, .38, .38)
        m.merge(q, (s * .62, 0, 0), s * 2.0)
        rope(m, smooth([(s * .62 - .14, -.19, .3), (s * .62 - .05, -.03, .44), (s * .62, 0, .47), (s * .62 + .05, .03, .44), (s * .62 + .14, .19, .3)], 4), .009, per=3)
    m.sweep([(.026 * math.cos(a), .015 * math.sin(a)) for a in np.linspace(0, 6.283, 9)[:-1]], smooth([(-1.0, 0, .42), (-.6, .0, .435), (0, .0, .445), (.6, 0, .435), (1.0, 0, .42)], 3), BAMBOO, color=(.1, .85, 0, 0))


@prop("Broom", S, mount="lean", tone=OUT)
def _(m):
    m.cylinder((0, -.3, .42), (0, -.03, 1.45), .013, .012, 7, BAMBOO, color=(.1, .8, 0, 0))
    for i in range(70):
        a, q = i * 2.4, .007 * math.sqrt(i)
        x, y = q * math.cos(a), q * math.sin(a) * .6
        m.cylinder((x, -.29 + y, .5), (x * 3.4, -.38 + y * 2.4, m.rng.uniform(.0, .03)), .0025, .0015, 3, STRAW if i % 4 else BAMBOO, caps=False, color=m.tone)
    for z in (.4, .46):
        torus(m, (0, -.305 + (z - .42) * .3, z), .05, .006, ROPE, n=10, k=4)


@prop("Hat_Straw", S, tone=OUT, flat=False)
def _(m):
    hat(m, (0, 0, .0))


def hat(m, c, rot=None, R=.3, H=.15):
    q = Prop("q")
    q.rng, q.tone = m.rng, m.tone
    q.lathe([(R, 0), (R + .006, .006), (R * .62, H * .45), (R * .3, H * .78), (.02, H), (.001, H)], (0, 0, 0), STRAW, 24, m.tone)
    q.lathe([(R, 0), (R * .6, H * .4), (R * .3, H * .72), (.001, H * .9)][::-1], (0, 0, 0), STRAW, 24, (.3, .1, 0, 1))
    for k in range(4):
        r = R * (1 - .22 * k)
        torus(q, (0, 0, H * (1 - r / R) * .95 + .007), r, .005, BAMBOO, n=24, k=4)
    for i in range(12):
        a = 2 * math.pi * i / 12
        cord(q, [(R * math.cos(a), R * math.sin(a), .008), (R * .6 * math.cos(a), R * .6 * math.sin(a), H * .47), (.02 * math.cos(a), .02 * math.sin(a), H + .004)], .0035, BAMBOO, 3)
    m.merge(q, c, rot if rot is not None else 0.0)


@prop("Raingear_Hooks", S, mount="wall", tone=OUT)
def _(m):
    """Straw cape and two hats on hooks; a dark drip fan on the board below shows one is still wet."""
    m.beam((-.62, -.014, 0), (.62, -.014, 0), .028, .09, WORN, .006, OUT)
    for x in (-.42, .06, .46):
        m.cylinder((x, -.02, 0), (x, -.12, .03), .012, .014, 7, IRON, color=OUT)
    cape(m, -.42, .0)
    hat(m, (.06, -.03, -.24), _rx(82))
    hat(m, (.48, -.03, -.3), _rx(80) @ rot_z(20), .27, .13)
    cord(m, [(.06, -.1, .02), (.03, -.07, -.1), (.06, -.05, -.2)], .003)


def cape(m, x, z):
    """Tiered rain cape: overlapping skirts of straw, every stem a blade."""
    for k, (z0, L, w, n) in enumerate(((.0, .42, .34, 60), (-.22, .42, .5, 74), (-.44, .5, .62, 84))):
        for i in range(n):
            t = (i + .5) / n * 2 - 1
            a = t * 1.25
            r0, r1 = w * .5 * (.35 if k == 0 else .72), w * .5
            y0, y1 = -.05 - .05 * math.cos(a), -.045 - .1 * math.cos(a) - .015 * k
            p0 = np.array([x + r0 * math.sin(a), y0 - .01 * k * 0, z + z0])
            p1 = np.array([x + r1 * math.sin(a) * 1.05, y1, z + z0 - L * m.rng.uniform(.85, 1.08)])
            mid = (p0 + p1) / 2 + (0, -.02, .02)
            wd = np.array([.0085, 0, 0])
            m.add([p0 - wd, p0 + wd, mid - wd, mid + wd, p1], [(0, 1, 3, 2), (2, 3, 4), (1, 0, 2, 3), (3, 2, 4)], STRAW, color=(.2 + .5 * m.rng.random() * (k == 2), .1, 0, .3))
        m.beam((x - w * .32, -.09, z + z0 + .004), (x + w * .32, -.09, z + z0 + .004), .02, .012, ROPE, .002, OUT) if k == 0 else None


# -- cover -------------------------------------------------------------------------------------------------------------------------
def awning(m, W, D, drop, mat, patch=None, ribs=5, sag=.06, poles=False, z=0.0, valance=.16, prop_poles=False):
    """Cloth or paper stretched from a wall rail to an outer rail. Sags between the ribs, scalloped at the lip."""
    n, d = ribs * 4, 10
    for x in np.linspace(-W / 2, W / 2, ribs + 1 if not prop_poles else 4):
        m.cylinder((x, .0, z - .03), (x, -D, z - drop - .03), .016, .013, 7, BAMBOO, color=OUT)
    m.beam((-W / 2 - .06, -.02, z - .02), (W / 2 + .06, -.02, z - .02), .04, .05, WORN, .006, OUT)
    m.cylinder((-W / 2 - .08, -D, z - drop - .02), (W / 2 + .08, -D, z - drop - .02), .02, .02, 8, BAMBOO, color=OUT)

    def pt(u, v):
        s = abs(math.sin(math.pi * u * ribs))
        return np.array([(u - .5) * W, -D * v, z - drop * v - sag * s * math.sin(math.pi * min(1, v * .96)) - .02 * math.sin(math.pi * v)])
    m.grid([[pt(c / n, 1 - r / (d - 1)) + (0, 0, .006) for c in range(n + 1)] for r in range(d)], mat, (.2, .15, .08, 0), .005)
    if valance:
        m.free_hem(m.grid([[pt(c / n, 1.0) + (0, -.012 + .012 * math.sin(c * 1.6), -valance * q * (.7 + .3 * abs(math.sin(math.pi * c / 4)))) for c in range(n + 1)] for q in (1, .5, 0)], mat, (.3, .2, .05, 0), .004), z - drop, valance, .5)
    for (u, v, w, h, mt) in patch or ():
        m.grid([[pt(u + w * c / 6, v - h * r / 5) + (0, 0, .019) for c in range(7)] for r in range(6)], mt, (.1, .2, 0, 0), .003)
        for q in np.linspace(0, 1, 9):
            for vv in (v, v - h):
                p = pt(u + w * q, vv) + (0, 0, .023)
                m.box(p, (.02, .006, .004), INK, 40, 0, OUT)


@prop("Awning_Flax", S, mount="wall", tone=OUT, drop=.75)
def _(m):
    awning(m, 2.6, 1.15, .42, FLAX, [(.62, .72, .14, .34, SAIL)])


@prop("Awning_Flax_Patched", S, mount="wall", tone=OUT, drop=.75)
def _(m):
    """Twice mended: an ochre square and a pale strip sewn over an old tear."""
    awning(m, 2.6, 1.15, .45, SAIL, [(.12, .6, .16, .36, OCHRE), (.55, .9, .3, .16, FLAX)], sag=.085)


@prop("Awning_Paper", S, mount="wall", tone=OUT, drop=.6)
def _(m):
    """Oiled paper on close bamboo ribs, one panel renewed."""
    awning(m, 2.0, .95, .36, "Paper_Window", [(.4, .95, .2, .9, PLAIN)], ribs=5, sag=.018, valance=.0)


@prop("Awning_Indigo", S, mount="wall", tone=OUT, drop=.75)
def _(m):
    awning(m, 2.2, 1.0, .38, INDIGO, [(.7, .8, .12, .3, FLAX)], ribs=4)


@prop("Stall_Flax", S, hull=[((0, .1, .4), (2.2, .8, .8))], tone=OUT)
def _(m):
    stall(m, FLAX, [(.2, .5, .18, .3, OCHRE)])


@prop("Stall_Indigo", S, hull=[((0, .1, .4), (2.2, .8, .8))], tone=OUT)
def _(m):
    stall(m, INDIGO, [(.62, .7, .16, .4, FLAX)])


@prop("Stall_Bare", S, hull=[((0, .1, .4), (2.2, .8, .8))], tone=OUT)
def _(m):
    """Closed for the day: cloth rolled on the back rail, boards wiped."""
    stall(m, None, None)


def stall(m, mat, patch):
    for sx in (-1, 1):
        for y, h in ((-.62, 2.12), (.62, 2.5)):
            m.cylinder((sx * 1.12, y, 0), (sx * 1.1, y, h), .034, .028, 8, BAMBOO, color=OUT)
            m.box((sx * 1.12, y, .05), (.2, .2, .1), "Stone_Rubble", 0, .03, OUT)
        m.cylinder((sx * 1.1, -.72, 2.08), (sx * 1.1, .7, 2.5), .022, .022, 7, BAMBOO, color=OUT)
        for z in (.72,):
            m.cylinder((sx * 1.12, -.62, z), (sx * 1.12, .62, z), .024, .024, 7, BAMBOO, color=OUT)
        for y, z in ((-.62, 2.08), (.62, 2.46)):
            for k in range(3):
                torus(m, (sx * 1.1, y, z - .02 + .016 * k), .036, .007, ROPE, n=9, k=4)
    for y, z in ((-.68, 2.11), (.62, 2.5)):
        m.cylinder((-1.25, y, z), (1.25, y, z), .025, .022, 8, BAMBOO, color=OUT)
    for y in (-.28, .42):
        m.cylinder((-1.16, y, .745), (1.16, y, .745), .026, .026, 8, BAMBOO, color=OUT)
    planks(m, (0, .08, .785), (2.16, .84, .03), 4, "x", WORN, gap=.01, col=(.25, .6, 0, 0), mats=(WORN, PALE, WORN, WORN))
    m.top(-1.0, -.3, 1.0, .44, .8)
    if mat:
        q = Prop("q")
        q.rng, q.tone = m.rng, OUT
        n, d = 20, 10

        def pt(u, v):
            return np.array([(u - .5) * 2.6, .68 - 1.55 * v, 2.545 - .47 * v - .07 * abs(math.sin(math.pi * u * 3)) * math.sin(math.pi * v)])
        q.grid([[pt(c / n, 1 - r / (d - 1)) for c in range(n + 1)] for r in range(d)], mat, (.2, .15, .06, 0), .005)
        q.free_hem(q.grid([[pt(c / n, 1.0) + (0, -.008 + .012 * math.sin(c * 1.4), -.2 * w * (.75 + .25 * abs(math.sin(math.pi * c / 5)))) for c in range(n + 1)] for w in (1, .5, 0)], mat, (.3, .2, .04, 0), .004), float(pt(0, 1.0)[2]), .2, .5)
        for u, v, w, h, mt in patch or ():
            q.grid([[pt(u + w * c / 6, v - h * r / 5) + (0, 0, .012) for c in range(7)] for r in range(6)], mt, OUT, .003)
        for s in (0, 1):
            p = pt(s, 1.0)
            cord(q, smooth([p, p + ((s - .5) * .2, .05, -.2), ((s - .5) * 2.3, -.62, 1.7)], 4), .005)
        m.merge(q)
    else:
        bolt(m, (0, .62, 2.56), 2.1, .07, FLAX, tail=0)
        for x in (-.8, 0, .8):
            torus(m, (x, .62, 2.545), .085, .007, ROPE, axis="x", n=12, k=4)


@prop("Blind_Bamboo", S, mount="hang", tone=OUT, drop=1.5)
def _(m):
    blind(m, 1.25, 1.45)


@prop("Blind_Rolled", S, mount="hang", tone=OUT, drop=.6)
def _(m):
    """Half raised, rolled unevenly on its cords."""
    blind(m, 1.25, .42, roll=.055)


def slats_rolled(m, W, R, axis, slats=16):
    """The rolled part of a blind: slats side by side round the roll, each cut from its own length of cane, and the turns
    inside showing at the ends. One closed skin would read as a single thick culm."""
    turn = 2 * math.pi / slats
    way = [(R * r * math.cos(turn * (i + t)), R * r * math.sin(turn * (i + t))) for i in range(slats) for t, r in ((.03, .955), (.27, .997), (.73, .997))]
    n, wide = len(way), R * turn / 3
    ring = np.array([[(x, a, axis(x) + b) for a, b in way] for x in (-W / 2, W / 2)])
    cut = [(m.rng.uniform(0, 1.2), m.rng.uniform(0, 2.0), (.1 + .3 * m.rng.random(), .15, 0, .4)) for _ in range(slats)]
    f, uv = [], []
    for i in range(n):
        j, k = (i + 1) % n, i // 3
        u, v = cut[k][0] + wide * (i % 3), cut[k][1]
        f.append((i, j, n + j, n + i))
        uv.append(np.array([[u, v], [u + wide, v], [u + wide, v + W], [u, v + W]]))
    m.add(ring.reshape(-1, 3), f, BAMBOO, uvs=uv, color=np.array([cut[i // 3][2] for i in range(n)] * 2))
    for s, row in ((-1, ring[0]), (1, ring[1])):
        c = np.array([s * W / 2, 0, axis(s * W / 2)])
        inner = [c + (row[1::3] - c) * q - (s * d, 0, 0) for q, d in ((.80, .0), (.74, .007), (.40, .007), (.34, .0))]
        v = np.vstack([row, *inner])
        g = [(n + a * slats + i, n + a * slats + (i + 1) % slats, n + (a + 1) * slats + (i + 1) % slats, n + (a + 1) * slats + i) for a in range(3) for i in range(slats)]
        for i in range(slats):
            a, b, e, nx = 3 * i, 3 * i + 1, 3 * i + 2, (3 * i + 3) % n
            g += [(a, b, n + i), (b, e, n + (i + 1) % slats, n + i), (e, nx, n + (i + 1) % slats)]
        g.append(tuple(n + 3 * slats + i for i in range(slats)))
        dark = np.vstack([np.tile((.2, .15, 0, .4), (n + slats, 1)), np.tile((.75, .0, 0, .8), (2 * slats, 1)), np.tile((.3, .1, 0, .6), (slats, 1))])
        m.add(v, g if s > 0 else [q[::-1] for q in g], BAMBOO, color=dark)


def blind(m, W, H, roll=0.0):
    n = int(H / .021)
    m.beam((-W / 2 - .03, 0, -.015), (W / 2 + .03, 0, -.015), .03, .03, BAMBOO, .004, OUT)
    for i in range(n):
        z = -.036 - i * .021
        c = (.1 + .3 * m.rng.random(), .15, 0, .4)
        m.box((m.rng.uniform(-.004, .004), .004 * math.sin(i * .4), z), (W, .006, .017), BAMBOO, 0, 0, c)
    for x in (-W * .4, -W * .13, W * .13, W * .4):
        for y in (-.006, .006):
            cord(m, [(x, y, -.02), (x, y, -.036 - n * .021)], .0025, ROPE, 3)
    z = -.036 - n * .021
    if roll:
        axis = lambda x: z - roll - .03 * (x / W + .5)  # rolled by hand, so one end hangs lower
        slats_rolled(m, W, roll * 1.06, axis)
        for x in (-W * .4, W * .4):
            torus(m, (x, 0, axis(x)), roll * 1.06, .004, ROPE, axis="x", n=20, k=4)  # drawn tight: a loose one shades the end
    else:
        m.beam((-W / 2, 0, z), (W / 2, 0, z), .02, .035, WORN, .004, OUT)


@prop("Door_Curtain", S, mount="hang", tone=(.2, .3, 0, .7), drop=.9)
def _(m):
    """Split indigo half-curtain over a shop door, hand-worn at the parting."""
    m.cylinder((-.78, 0, 0), (.78, 0, 0), .014, .014, 7, BAMBOO, color=OUT)
    for i in range(4):
        hang(m, .365, .78 + .02 * (i % 2), INDIGO, z=-.012, y=0, x=-.57 + .38 * i, folds=1, amp=.022, cols=8, rows=6)
        for x in (-.12, .12):
            torus(m, (-.57 + .38 * i + x, 0, -.004), .02, .005, INDIGO, axis="x", n=8, k=4)


# -- drying, laundry -------------------------------------------------------------------------------------------------------------------
@prop("Rack_Drying", S, hull="box", tone=OUT)
def _(m):
    """Two-tier bamboo staging for flat trays."""
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.cylinder((sx * 1.0, sy * .44, 0), (sx * .95, sy * .4, 1.1), .026, .022, 8, BAMBOO, color=OUT)
        for z in (.45, .98):
            m.cylinder((sx * .97, -.52, z), (sx * .97, .52, z), .02, .02, 7, BAMBOO, color=OUT)
    for z in (.45, .98):
        for y in (-.36, -.12, .12, .36):
            m.cylinder((-1.12, y, z + .035), (1.12, y, z + .035), .018, .016, 7, BAMBOO, color=OUT)
        for sx in (-1, 1):
            for sy in (-1, 1):
                torus(m, (sx * .97, sy * .42, z + .01), .032, .007, ROPE, n=8, k=4)
        m.top(-.95, -.4, .95, .4, z + .053)


@prop("Trestle_Low", S, hull="box", tone=OUT)
def _(m):
    for s in (-1, 1):
        m.box((s * .36, 0, .4), (.07, .86, .07), WORN, 0, .008, OUT)
        for y in (-1, 1):
            m.beam((s * .42, y * .38, 0), (s * .36, y * .32, .37), .045, .045, WORN, .005, OUT, up=(1, 0, 0))
    # The basket foot and the low ring of a drying tray sit on two flush crossrails.
    # Their tenons pass through the side rails and end just proud of the outer face.
    for side in (-1, 1):
        m.box((0, side * .105, .416), (.662, .088, .038), WORN, 0, .004, (.24, .46, .01, 0))
        for end in (-1, 1):
            m.box((end * .355, side * .105, .415), (.086, .043, .022), WORN, 0, .002, (.49, .21, .01, 0))
    m.top(-.4, -.4, .4, .4, .435)


LINE_W = 3.4


@prop("Laundry_Line", S, hull=None, tone=OUT)
def _(m):
    """Line between two forked poles: a patched ochre cloth, work shirts, small things at the end."""
    for s in (-1, 1):
        m.cylinder((s * LINE_W / 2, 0, 0), (s * LINE_W / 2, 0, 2.05), .03, .024, 8, BAMBOO, color=OUT)
        for q in (-1, 1):
            m.cylinder((s * LINE_W / 2, 0, 2.0), (s * LINE_W / 2, q * .05, 2.14), .013, .01, 6, BAMBOO, color=OUT)
        m.cylinder((s * LINE_W / 2, 0, 1.5), (s * (LINE_W / 2 + .4), .12, 0), .016, .016, 7, BAMBOO, color=OUT)
    laundry(m, 2.06)


@prop("Laundry_Wall", S, mount="hang", tone=OUT)
def _(m):
    """The same washing strung high between two houses. Origin at the middle of the line."""
    laundry(m, .0)


def laundry(m, z):
    f = lambda x: z - .12 * (1 - (2 * x / LINE_W) ** 2)
    rope(m, [(x, 0, f(x)) for x in np.linspace(-LINE_W / 2, LINE_W / 2, 18)], .006, per=2, k=5)
    for x, w, d, mt in ((-1.05, .82, .95, OCHRE), (.55, .5, .55, INDIGO), (1.2, .28, .42, FLAX)):
        for y, k in ((-.012, 1.0), (.012, .86)):
            hang(m, w, d * k, mt, z=f(x) + .01, y=y, x=x, folds=max(1, int(w * 4)), amp=.022, rows=7, sway=.05)
    m.grid([[(-1.2 + .3 * c / 4, -.045 + .004 * r, f(-1.05) - .5 + .26 * r / 3) for c in range(5)] for r in range(4)], FLAX, OUT, .003)
    x = -.2                                                          # shirt through its sleeves on a bamboo
    g = []
    for r in range(7):
        q = 1 - r / 6
        g.append([(x + (c / 8 - .5) * (.46 + .06 * q), -.02 - .018 * math.sin(c * 1.6 + r * .3) * q, f(x) - .02 - .62 * q) for c in range(9)])
    m.grid(np.array(g), FLAX, OUT, .004)
    for s in (-1, 1):
        m.sweep([(.075 * math.cos(a), .014 * math.sin(a)) for a in np.linspace(0, 6.283, 9)[:-1]], [(x + s * .2, -.02, f(x) - .09), (x + s * .36, -.02, f(x) - .12), (x + s * .5, -.02, f(x) - .17)], FLAX, color=OUT, up=(0, 0, 1))


# -- scales, sling, wharf ------------------------------------------------------------------------------------------------------------------
@prop("Scale_Beam", S, hull=[((0, 0, 1.3), (.9, 1.1, 2.6))], tone=OUT)
def _(m):
    """Freight steelyard on a tripod: tea chest on the hook side, stone weight on the notched arm."""
    top = np.array([0, 0, 2.75])
    for a in (100, 220, 340):
        r = math.radians(a)
        m.cylinder((.85 * math.cos(r), .85 * math.sin(r), 0), top + (.05 * math.cos(r), .05 * math.sin(r), .12), .055, .045, 9, WORN, color=(.35, .3, .1, 0))
    for k in range(5):
        torus(m, (0, 0, 2.6 + .03 * k), .115 - .008 * k, .015, ROPE, n=12, k=5)
    rope(m, [(0, 0, 2.62), (0, 0, 2.22)], .016, per=3)
    a, b = np.array([-.42, 0, 2.12]), np.array([1.55, 0, 2.2])
    m.cylinder(a, b, .042, .026, 10, WORN, color=(.1, .8, 0, 0))
    m.cylinder((-.04, 0, 2.13), (.04, 0, 2.135), .052, .052, 10, IRON, color=OUT)
    for i in range(16):
        x = .2 + i * .08
        m.cylinder((x, -.004, 2.17 + .003 * i), (x, .0, 2.182 + .003 * i), .008, .008, 5, BRONZE, color=OUT)
    torus(m, (-.36, 0, 2.05), .045, .012, IRON, axis="x", n=12, k=6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            rope(m, [(-.36, 0, 2.0), (-.36 + sx * .33, sy * .24, 1.05), (-.36 + sx * .33, sy * .24, .86)], .011, per=3)
    planks(m, (-.36, 0, .84), (.78, .6, .04), 3, "x", WORN, col=OUT)
    q = Prop("q")
    q.rng, q.tone = m.rng, OUT
    tea_chest(q)
    m.merge(q, (-.36, 0, .86), 3)
    rope(m, [(1.1, 0, 2.2), (1.1, 0, 1.5)], .009, per=3)
    m.lathe([(.001, 1.2), (.1, 1.2), (.115, 1.23), (.115, 1.4), (.09, 1.46), (.03, 1.48), (.03, 1.52), (.001, 1.52)], (1.1, 0, 0), "Stone_Ashlar", 14, OUT)


@prop("Pallet_Freight", S, hull="box", tone=OUT)
def _(m):
    for y in (-.45, 0, .45):
        m.box((0, y, .05), (1.5, .1, .1), DARK, 0, .01, OUT)
    planks(m, (0, 0, .115), (1.5, 1.05, .03), 7, "y", WORN, gap=.03, col=(.4, .4, .05, 0), mats=(WORN, WORN, PALE, WORN, WORN, WORN, WORN))
    m.top(-.7, -.48, .7, .48, .13)


@prop("Sling_Empty", S, tone=OUT)
def _(m):
    """The four-leg sling dropped where the last chest was freed."""
    c = np.array([0, 0, .014])
    for i, e in enumerate(((.5, .3), (.55, -.25), (-.35, .5), (-.5, -.3))):
        a = np.array(e)
        n = np.array([-a[1], a[0]]) * .3 * (-1) ** i
        rope(m, smooth([c, (*(a * .4 + n), .014 + .012 * i), (*(a * .85), .014), (*(a * 1.1 + n * .4), .014), (*(a * .8 + n), .014 + .01 * i)], 6), .014, per=3)
    torus(m, (0, 0, .03), .05, .013, IRON, n=14, k=6)
    m.flat = True


@prop("Mat_Drain", S, tone=OUT)
def _(m):
    """Slatted duckboard at a wet sill."""
    for y in (-.2, .2):
        m.box((0, y, .015), (1.3, .06, .03), DARK, 0, .004, OUT)
    for i in range(12):
        m.box((-.6 + i * .109, 0, .04), (.08, .6, .02), WORN if i != 7 else PALE, m.rng.uniform(-.6, .6), .004, _rub(m))


@prop("Repair_Plaster", S, hull=[((0, -.35, .5), (1.9, .7, 1.0))], tone=OUT)
def _(m):
    """A wall being limed: low staging board on trestles, tub, hawk and float laid down wet."""
    for s in (-1, 1):
        m.beam((s * .7, -.62, 0), (s * .68, -.4, .62), .05, .05, WORN, .006, OUT, up=(1, 0, 0))
        m.beam((s * .7, -.12, 0), (s * .68, -.34, .62), .05, .05, WORN, .006, OUT, up=(1, 0, 0))
        m.beam((s * .68, -.62, .64), (s * .68, -.1, .64), .06, .06, WORN, .006, OUT)
    planks(m, (0, -.36, .69), (1.8, .42, .036), 2, "x", WORN, col=(.7, .3, 0, 0), gap=.008)
    m.lathe([(.14, .708), (.17, .72), (.19, .9), (.2, .91), (.18, .91), (.16, .75), (.001, .74)], (-.5, -.36, 0), WORN, 14, OUT)
    disc(m, (-.5, -.36, .86), .175, "Plaster_Lime", dome=.02, rough=.01)
    m.box((.12, -.34, .72), (.3, .3, .018), PALE, 14, .003, OUT)
    disc(m, (.12, -.34, .73), .1, "Plaster_Lime", dome=.05, rough=.01, n=10)
    m.box((.5, -.4, .713), (.26, .1, .012), WORN, -20, .003, OUT)
    m.cylinder((.45, -.4, .745), (.56, -.44, .745), .013, .013, 7, WORN, color=(.4, .8, 0, 0))
    for i in range(9):
        disc(m, (m.rng.uniform(-.8, .6), m.rng.uniform(-.75, -.05), .001), m.rng.uniform(.02, .06), "Plaster_Lime", n=8, dome=.004)
    m.top(.65, -.5, .85, -.22, .708)


@prop("Repair_Tiles", S, hull="box", tone=OUT)
def _(m):
    """Roof tiles stood on edge in two rows, a bucket hook rope and three broken ones aside."""
    def tile_(c, rot, broken=False):
        A = np.linspace(-1.0, 1.0, 5)
        L = .3 if not broken else .17
        g = [[(.1 * math.sin(a), y, .055 * math.cos(a) - .03) for a in A] for y in (0, L)]
        q = Prop("q")
        q.rng = m.rng
        q.grid(g, "Tile_Roof", OUT, .013)
        m.merge(q, c, rot)
    for r in range(2):
        for i in range(15):
            tile_((-.52 + i * .062, -.12 + .3 * r, .012), _ry(6) @ np.array([[0, 0, 1.0], [1, 0, 0], [0, 1, 0]]))
    for i, (x, y, a) in enumerate(((.6, -.1, 20), (.68, .12, 100), (.55, .2, 200))):
        tile_((x, y, .035), rot_z(a), True)
    m.beam((-.6, -.24, .02), (.5, -.24, .02), .05, .04, WORN, .005, OUT)


@prop("Repair_Post", S, mount="wall", tone=OUT)
def _(m):
    """A pale new board scarfed over a rotten sill, pegs proud, chips not yet swept. Origin at ground on the wall face."""
    m.box((-.1, -.02, .3), (.72, .04, .2), PALE, 0, .004, (.05, .1, 0, 0))
    m.box((.42, -.02, .3), (.38, .04, .2), WORN, 0, .004, (.5, .4, .2, 0))
    m.box((.245, -.0215, .3), (.06, .041, .2), PALE, _ry(28), .002, OUT)
    for x in (-.38, -.1, .16, .34):
        for z in (.25, .35):
            m.cylinder((x, -.035, z), (x, -.055, z), .011, .01, 7, DARK, color=OUT)
    for i in range(16):
        m.box((m.rng.uniform(-.45, .4), m.rng.uniform(-.34, -.06), .005), (m.rng.uniform(.02, .06), .015, .006), PALE, m.rng.uniform(0, 180), 0, OUT)


@prop("Notice_Board", S, hull="box", tone=OUT)
def _(m):
    """Customs orders under a small tiled hood: sheets layered, corners lifting."""
    for s in (-1, 1):
        m.beam((s * .82, 0, 0), (s * .82, 0, 2.1), .1, .1, DARK, .01, OUT, up=(0, 1, 0))
        m.box((s * .82, 0, .08), (.26, .3, .16), "Stone_Ashlar", 0, .03, OUT)
    planks(m, (0, 0, 1.35), (1.56, .035, 1.0), 4, "x", WORN, col=OUT)
    m.beam((-.95, 0, 2.08), (.95, 0, 2.08), .08, .08, DARK, .01, OUT)
    for s in (-1, 1):
        r = _rx(s * 28)
        m.box((0, -s * .17, 2.14), (2.0, .42, .03), WORN, r, .004, OUT)
        for i in range(12):
            q = Prop("q")
            q.rng = m.rng
            q.grid([[(.07 * math.sin(a), y, .035 * math.cos(a)) for a in np.linspace(-1.2, 1.2, 4)] for y in (-.22, .22)], "Tile_Roof", OUT, .012)
            m.merge(q, (-.92 + i * .167, -s * .175, 2.165), r)
    m.cylinder((-1.0, 0, 2.27), (1.0, 0, 2.27), .05, .05, 9, "Tile_Ridge", color=OUT)
    for x, z, w, h, a in ((-.5, 1.5, .34, .46, 1), (-.1, 1.42, .3, .5, -2), (.32, 1.52, .36, .4, 2), (.55, 1.2, .3, .36, -4), (-.55, 1.08, .28, .3, 3), (.0, 1.06, .3, .26, -1)):
        q = Prop("q")
        q.rng, q.tone = m.rng, OUT
        q.grid([[(w * (c / 3 - .5), -.002 - .03 * (r == 0 and c == 3), h * (r / 3 - .5)) for c in range(4)] for r in range(4)], PLAIN, (.3, .2, 0, 0), .0015)
        for c in range(4):
            for k in range(4):
                glyph(q, (w * (.33 - .22 * c), -.0055, h * (.32 - .18 * k)), .034, flat=False)
        q.box((w * .3, -.0045, -h * .33), (.045, .002, .045), CINNABAR, 0, 0, OUT)
        m.merge(q, (x, -.0215, z), _ry(a))


@prop("Lamp_Post", S, hull=[((0, 0, 1.1), (.3, .3, 2.2))], tone=OUT, light=(0, 0, 1.93))
def _(m):
    """Landing lamp: stone foot, square post, paper chamber under a little pyramid roof."""
    m.box((0, 0, .1), (.42, .42, .2), "Stone_Ashlar", 0, .03, OUT)
    m.box((0, 0, .25), (.28, .28, .1), "Stone_Ashlar", 0, .02, OUT)
    m.beam((0, 0, .3), (0, 0, 1.68), .12, .12, DARK, .012, OUT, up=(0, 1, 0))
    m.box((0, 0, 1.7), (.34, .34, .05), DARK, 0, .01, OUT)
    for x in (-.13, .13):
        for y in (-.13, .13):
            m.beam((x, y, 1.72), (x, y, 2.14), .026, .026, DARK, .003, OUT, up=(0, 1, 0))
    m.box((0, 0, 1.93), (.24, .24, .38), "Paper_Lantern", 0, 0, IN)
    for z in (1.84, 2.02):
        for s in (-1, 1):
            m.beam((-.13, s * .125, z), (.13, s * .125, z), .012, .014, DARK, 0, OUT)
            m.beam((s * .125, -.13, z), (s * .125, .13, z), .012, .014, DARK, 0, OUT)
    v = [(-.31, -.31, 2.15), (.31, -.31, 2.15), (.31, .31, 2.15), (-.31, .31, 2.15), (-.31, -.31, 2.18), (.31, -.31, 2.18), (.31, .31, 2.18), (-.31, .31, 2.18), (0, 0, 2.42)]
    m.add(v, [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8)], WORN, color=(.2, .1, .3, 0))
    m.lathe([(.03, 0), (.045, .03), (.015, .07), (.001, .08)], (0, 0, 2.41), DARK, 9, OUT)


@prop("Trough_Stone", S, hull="box", tone=OUT)
def _(m):
    for s in (-1, 1):
        m.box((0, s * .24, .22), (1.3, .1, .44), "Stone_Ashlar", 0, .025, OUT)
        m.box((s * .6, 0, .22), (.1, .4, .44), "Stone_Ashlar", 0, .025, OUT)
    m.box((0, 0, .06), (1.16, .4, .12), "Stone_Ashlar", 0, 0, OUT)
    m.box((0, 0, .34), (1.12, .4, .01), "Water", 0, 0, OUT)


@prop("Bench_Stone", S, hull="box", tone=OUT)
def _(m):
    m.box((0, 0, .41), (1.3, .4, .12), "Stone_Ashlar", 0, .03, (.2, .6, .05, 0))
    for s in (-1, 1):
        m.box((s * .45, 0, .18), (.2, .32, .36), "Stone_Rubble", 0, .03, OUT)
    m.top(-.55, -.14, .55, .14, .47)


@prop("Poles_Bamboo", S, mount="lean", hull="box", tone=OUT)
def _(m):
    for i in range(11):
        x = -.3 + i * .058 + m.rng.uniform(-.015, .015)
        h, r = m.rng.uniform(2.3, 2.9), m.rng.uniform(.02, .03)
        a, b = np.array([x, -.5 + m.rng.uniform(-.08, .05), 0]), np.array([x * .7, -.05, h])
        m.cylinder(a, b, r, r * .75, 8, BAMBOO, color=OUT)
        for k in range(1, 6):
            p = a + (b - a) * k / 6
            torus(m, p, r * (1 - .25 * k / 6) + .001, .003, BAMBOO, n=8, k=4)
    rope(m, smooth([(-.36, -.33, 1.0), (0, -.42, 1.02), (.34, -.33, 1.0), (.0, -.24, .99), (-.36, -.33, 1.0)], 6), .009, per=3)


@prop("Crab_Pots", S, hull="box", tone=OUT)
def _(m):
    """Three cane traps, funnel mouths out."""
    for x, y, z, a in ((-.33, 0, .0, 0), (.33, .02, 0, 25), (0, .0, .43, -15)):
        q = Prop("q")
        q.rng, q.tone = m.rng, OUT
        weave(q, [(.17, 0), (.21, .1), (.2, .32), (.13, .42)], 14, 5, band=.022)
        weave(q, [(.12, .42), (.06, .3)], 10, 2, base=False, rim=0)
        m.merge(q, (x, y, z), a)
    # Two bamboo runners bridge the open mouths of the bottom traps under the third pot.
    for s in (-1, 1):
        y = .067 * s
        m.box((0, y, .421), (.928, .034, .025), BAMBOO, 0, .003, OUT)
        for x in (-.217, .217):
            cord(m, [(x, y - .023, .414), (x, y - .015, .435), (x - .005, y + .016, .435),
                     (x - .005, y + .022, .416), (x, y, .402)], .005, CANE, 4)


@prop("Rain_Barrel", S, hull="box", tone=OUT)
def _(m):
    from tools.shuangjin.dressing.props.goods import staves
    staves(m, .36, .33, .82, 16, wall=.025)
    disc(m, (0, 0, .72), .33, "Water")
    m.cylinder((-.1, .1, .74), (.42, -.08, .87), .008, .008, 6, BAMBOO, color=HAND)
    m.cylinder((-.14, .11, .72), (-.08, .09, .74), .05, .05, 10, BAMBOO, color=HAND)


@prop("Flowerpot", S, tone=OUT)
def _(m):
    pot(m, [(.1, 0), (.14, .04), (.17, .2), (.185, .22)], mat=BROWN, t=.014, n=16, per=3)
    disc(m, (0, 0, .19), .155, "Earth", dome=.01, rough=.006)
    for i in range(16):
        a = i * 2.4
        o = np.array([.02 * math.sqrt(i) * math.cos(a), .02 * math.sqrt(i) * math.sin(a), .19])
        L = m.rng.uniform(.25, .42)
        d = np.array([math.cos(a) * .5, math.sin(a) * .5, 1.0])
        p = smooth([o, o + d * L * .6, o + (d[0] * L * 1.1, d[1] * L * 1.1, L * .75)], 3)
        m.sweep([(-.008, 0), (0, .002), (.008, 0), (0, -.001)], p, "Moss", color=OUT, up=(math.cos(a), math.sin(a), .5), scale=lambda t: 1.1 - .9 * t)


@prop("Shrine_Wayside", S, hull="box", tone=OUT)
def _(m):
    """Knee-high stone niche with a cup, three sticks and a persimmon."""
    m.box((0, 0, .06), (.6, .5, .12), "Stone_Rubble", 0, .03, OUT)
    for s in (-1, 1):
        m.box((s * .2, 0, .32), (.1, .36, .4), "Stone_Pale", 0, .02, OUT)
    m.box((0, .14, .32), (.32, .08, .4), "Stone_Pale", 0, 0, (.6, .1, .2, .8))
    for s in (-1, 1):
        m.box((s * .16, 0, .6), (.4, .52, .06), "Stone_Pale", _ry(s * 22), .015, (.2, .1, .5, 0))
    m.lathe([(.02, 0), (.034, .012), (.036, .04)], (-.06, -.08, .12), CELADON, 9, OUT)
    blob(m, (.07, -.08, .15), .034, OCHRE, 8, squash=.8)
    m.lathe([(.001, 0), (.04, 0), (.045, .04), (.001, .04)], (0, .02, .12), BRONZE, 9, OUT)
    for x in (-.015, 0, .015):
        m.cylinder((x, .02, .15), (x * 1.6, .02, .28), .0016, .0016, 4, CINNABAR, color=OUT)


@prop("Spread_Ochre", S, flat=True, tone=OUT)
def _(m):
    """Seller's cloth on the ground with goods laid to one end; weighted with stones."""
    m.grid([[(-.8 + 1.6 * c / 12, -.5 + 1.0 * r / 8, .006 + .008 * max(0, math.sin(c * 1.7 + r)) ** 2) for c in range(13)] for r in range(9)], OCHRE, OUT, .003)
    for s in (-1, 1):
        for y in (-.44, .44):
            blob(m, (s * .74, y, .03), .045, "Stone_Rubble", 7, squash=.6)


@prop("Shutters_Stacked", S, mount="lean", hull="box", tone=OUT)
def _(m):
    """Numbered shop boards lifted out for the day and leaned aside."""
    for i in range(5):
        a, b = np.array([0, -.42 + .045 * i, 0]), np.array([0, -.24 + .045 * i, 2.1])
        d = (b - a) / np.linalg.norm(b - a)
        r = np.stack([np.array([1.0, 0, 0]), np.cross(d, [1.0, 0, 0]), d], 1)
        c = (a + b) / 2 + (m.rng.uniform(-.03, .03), 0, 0)
        m.box(c, (.42, .028, 2.1), WORN if i != 1 else PALE, r, .005, _rub(m))
        for z in (-.75, .75):
            m.box(c + r @ np.array([0, .0, z]), (.4, .034, .06), DARK, r, .003, OUT) if i == 0 else None


@prop("Kites_Wall", S, mount="wall", tone=OUT)
def _(m):
    """Three paper swallows hung out by a paper seller."""
    for x, z, k, mt in ((-.5, -.2, 1.0, CINNABAR), (.1, -.35, 1.25, PLAIN), (.65, -.15, .85, INDIGO)):
        y = -.05
        for s in (-1, 1):
            m.grid([[(x + s * k * q * .3, y - .02 * math.sin(q * 3), z + k * (h * .11 * (1 - q * .7) + .05 * q)) for q in ((0, .33, .66, 1) if s > 0 else (1, .66, .33, 0))] for h in (-1, 0, 1)], mt, OUT, .0015)
            m.grid([[(x + s * k * (.02 + .09 * q + .05 * c), y, z - k * (.1 + .22 * q)) for c in ((0, 1) if s > 0 else (1, 0))] for q in (1, .5, 0)], mt, OUT, .0015)
        m.cylinder((x - k * .3, y + .01, z + k * .05), (x + k * .3, y + .01, z + k * .05), .003, .003, 4, BAMBOO, color=OUT)
        cord(m, [(x, 0, z + k * .2), (x, y, z + k * .05)], .002)


@prop("Fish_Rack", S, hull=[((0, 0, .8), (2.0, .4, 1.6))], tone=OUT)
def _(m):
    from tools.shuangjin.dressing.props.goods import fish
    for s in (-1, 1):
        for y in (-.22, .22):
            m.cylinder((s * .95, y, 0), (s * .95, y * .15, 1.7), .026, .02, 7, BAMBOO, color=OUT)
    for z in (1.05, 1.6):
        m.cylinder((-1.08, 0, z), (1.08, 0, z), .017, .015, 7, BAMBOO, color=OUT)
        for i in range(10):
            if (i * 7 + int(z * 10)) % 9 == 0:
                continue
            x = -.82 + i * .182
            q = Prop("q")
            q.rng, q.tone = m.rng, OUT
            fish(q, (0, 0, 0), 0, .28)
            m.merge(q, (x, 0, z - .22), _ry(90 + m.rng.uniform(-5, 5)) @ rot_z(0))
            cord(m, [(x, 0, z + .018), (x, 0, z - .11)], .0025)


@prop("Hook_Cord", S, mount="hang", tone=IN)
def _(m):
    """One metre of cord rising from the origin. Stretch it in z to meet the beam above."""
    rope(m, [(0, 0, 0), (0, 0, 1.0)], .004, pitch=.08, per=2, k=4)


@prop("Sign_Arm", S, mount="wall", tone=OUT)
def _(m):
    """Timber arm that carries a trade sign clear of the front beam. The sign hangs 0.45 m out, 0.03 m below the origin."""
    m.box((0, -.02, -.05), (.1, .04, .3), DARK, 0, .008, m.tone)
    m.beam((0, -.03, .0), (0, -.82, .03), .05, .06, DARK, .008, m.tone)
    m.sweep([(-.016, -.02), (.016, -.02), (.016, .02), (-.016, .02)], smooth([(0, -.035, -.18), (0, -.14, -.12), (0, -.28, -.03)], 4), DARK, color=m.tone, up=(1, 0, 0))
    m.box((0, -.82, .03), (.07, .05, .08), WORN, 0, .012, m.tone)
    for y in (-.25, -.65):
        torus(m, (0, y, -.03), .018, .005, IRON, axis="x", n=9, k=4)


@prop("Lanterns_Packed", T, hull="box")
def _(m):
    """End of the lantern street chain: finished lanterns nested in straw, one red, waiting for the carrier."""
    from tools.shuangjin.dressing.props.workshop import lantern_body
    w, d, h = .9, .62, .34
    for k in range(3):
        z = .05 + (h - .06) * (k + .5) / 3
        for s in (-1, 1):
            m.box((0, s * (d / 2 - .01), z), (w, .018, .07), WORN, 0, .003, _rub(m))
            m.box((s * (w / 2 - .01), 0, z), (.018, d - .04, .07), WORN, 0, .003, _rub(m))
    m.box((0, 0, .06), (w - .05, d - .05, .03), STRAW, 0, 0, IN)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((sx * (w / 2 - .03), sy * (d / 2 - .03), h / 2), (.04, .04, h), DARK, 0, .003, IN)
    for x, y, R, p in ((-.27, .1, .15, PLAIN), (.04, .12, .15, CINNABAR), (.3, .08, .13, PLAIN), (-.12, -.15, .12, PLAIN), (.19, -.16, .13, PLAIN)):
        lantern_body(m, (x, y, .08 + R * .95 + .02), R, R * 1.9, p, ribs=7, n=14, hang_h=.1)
    blades(m, [((m.rng.uniform(-.4, .4), m.rng.uniform(-.26, .26), .2), (m.rng.uniform(-1, 1), m.rng.uniform(-1, 1), .6)) for _ in range(70)], .16, w=.007)


@prop("Lamp_Floor_Out", "Furniture", hull="box")
def _(m):
    """The floor lamp of a room where nobody is home: cold paper."""
    REG["Lamp_Floor"]["fn"](m)
    unlit(m)


@prop("Lamp_Oil_Out", "Furniture")
def _(m):
    REG["Lamp_Oil"]["fn"](m)
    unlit(m)


@prop("Candle_Out", "Furniture")
def _(m):
    REG["Candle"]["fn"](m)
    unlit(m)


@prop("Candlesticks_Pair_Out", "Furniture")
def _(m):
    REG["Candlesticks_Pair"]["fn"](m)
    unlit(m)


def unlit(m):
    m.slots = [{"Paper_Lantern": PLAIN, "Ember": INK}.get(s, s) for s in m.slots]
    if len(set(m.slots)) < len(m.slots):
        keep = list(dict.fromkeys(m.slots))
        m.fmat = [keep.index(m.slots[i]) for i in m.fmat]
        m.slots = keep


@prop("Stall_Goods_Greens", T, tone=OUT)
def _(m):
    """A market seller's rows: greens tied in bundles, roots, one gap where someone has just bought."""
    for i in range(7):
        for k in range(2):
            if (i, k) == (4, 0):
                continue
            x, y = -.6 + i * .2, -.12 + k * .26
            if i % 3 == 2:
                for q in range(5):
                    blob(m, (x + m.rng.uniform(-.05, .05), y + m.rng.uniform(-.07, .07), .03 + .035 * (q > 3)), .035, FLAX, 7, squash=.9)
                    m.cylinder((x, y, .05), (x + m.rng.uniform(-.06, .06), y + .1, .09), .004, .002, 4, "Moss", color=OUT)
            else:
                for q in range(13):
                    a = m.rng.uniform(-.5, .5)
                    m.cylinder((x, y - .02, .03 + .012 * (q % 3)), (x + .09 * math.sin(a), y + .13 * math.cos(a), m.rng.uniform(.02, .08)), .004, .009, 4, "Moss", caps=False, color=(m.rng.uniform(0, .5), .1, 0, 0))
                    m.cylinder((x, y - .02, .03 + .012 * (q % 3)), (x + .03 * math.sin(a), y - .08, .02), .006, .004, 4, FLAX, color=OUT)
                rope(m, [(x + .03 * math.cos(t), y, .035 + .03 * math.sin(t)) for t in np.linspace(0, 6.3, 7)], .004, STRAW, per=2, k=4)
