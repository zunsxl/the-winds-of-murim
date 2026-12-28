"""Large pieces that give a yard its skyline: covered freight, spars, drying sails, lean-tos, lines across a lane, practice gear."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403
from tools.shuangjin.dressing.props.goods import _rub, _rx, _ry, weave as cane
from tools.shuangjin.dressing.props.workshop import staff

S, T, FU = "Street", "Trade", "Furniture"


def crate(m, c, size, yaw=0.0, pale=False):
    """Plain slatted case, cheap enough to stack twelve deep."""
    w, d, h = size
    r, c = rot_z(yaw), np.asarray(c, float)
    m.box(c + (0, 0, h / 2), (w - .04, d - .04, h - .02), DARK, yaw, 0, (.5, .1, 0, m.tone[3]))
    for k in range(3):
        z = .04 + (h - .08) * (k + .5) / 3
        for s in (-1, 1):
            m.box(c + r @ np.array([0, s * (d / 2 - .01), z]), (w, .02, (h - .08) / 3 - .02), PALE if pale and k == 1 else WORN, yaw, 0, _rub(m))
            m.box(c + r @ np.array([s * (w / 2 - .01), 0, z]), (.02, d - .04, (h - .08) / 3 - .02), WORN, yaw, 0, _rub(m))
    for sx in (-1, 1):
        for s in (-1, 1):
            m.box(c + r @ np.array([sx * (w / 2 - .07), s * (d / 2 + .008), h / 2]), (.07, .016, h), WORN, yaw, 0, _rub(m))
    m.box(c + (0, 0, h - .012), (w, d + .03, .024), WORN, yaw, .004, _rub(m))


def tarp(m, W, D, H, mat, hem=.25, lift=None, ropes=(-.3, .3), seed=1.0):
    """Sailcloth thrown over a block W x D x H, bunched at the corners, roped down, one hem hitched up to show the load."""
    n, k = 30, 26
    U, V = np.linspace(-1.55, 1.55, n), np.linspace(-1.7, 1.7, k)
    fall = H - hem

    def at(u, v):
        ou, ov = max(0, abs(u) - 1) / .55, max(0, abs(v) - 1) / .7
        o = max(ou, ov)
        x = W / 2 * max(-1, min(1, u)) + math.copysign(1, u) * (.05 * ou + .05 * math.sin(v * 9 + seed) * ou)
        y = D / 2 * max(-1, min(1, v)) + math.copysign(1, v) * (.05 * ov + .05 * math.sin(u * 11 + seed * 2) * ov)
        z = H + .03 - o * fall
        if o == 0:
            z += .035 * math.sin(u * 5 + seed) * math.sin(v * 4) + .02 * math.sin(u * 13 + v * 7)
        else:
            z += .05 * math.sin((u + v) * 8 + seed) * o
        if lift and u * lift[0] > .55 and v * lift[1] > 0 and o > 0:
            z += (min(1, (u * lift[0] - .55) * 1.6)) * o * fall * .55
        return x, y, max(.02, z)
    m.grid([[at(u, v) for u in U] for v in V], mat, (.3, .2, 0, 0), .008)
    for q in ropes:
        p = [np.array(at(q * 1.0, v)) + (0, -.012 if v < -1 else .012 if v > 1 else 0, .016 if abs(v) <= 1.02 else .004) for v in np.linspace(-1.68, 1.68, 24)]
        rope(m, p, .012, pitch=.16, per=2, k=5)
    p = [np.array(at(u, .1)) + (-.012 if u < -1 else .012 if u > 1 else 0, 0, .03 if abs(u) <= 1.02 else .004) for u in np.linspace(-1.53, 1.53, 24)]
    rope(m, p, .012, pitch=.16, per=2, k=5)
    for x, y in ((-W / 2 - .12, -D / 2 - .12), (W / 2 + .13, D / 2 + .1), (-W / 2 - .1, D / 2 + .13)):
        blob(m, (x, y, .07), .09, "Stone_Rubble", 7, squash=.8)


@prop("Freight_Covered", T, hull=[((0, 0, .95), (2.3, 1.5, 1.9))], tone=OUT)
def _(m):
    """Consignment for the next tide: chests under sailcloth, one corner hitched where the tally man looked in."""
    for x in (-.72, 0, .72):
        crate(m, (x, -.28, .05), (.66, .5, .5), pale=x == 0)
        m.box((x, 0, .025), (.1, 1.3, .05), DARK, 0, 0, OUT)
    crate(m, (.72, -.28, .56), (.66, .5, .5), 2)
    tarp(m, 2.25, 1.42, 1.85, SAIL, .3, (1, -1))


@prop("Freight_Covered_Low", T, hull=[((0, 0, .6), (2.7, 1.4, 1.2))], tone=OUT)
def _(m):
    for x in (-.9, 0, .9):
        m.box((x, 0, .025), (.1, 1.3, .05), DARK, 0, 0, OUT)
        crate(m, (x, -.25, .05), (.7, .55, .45))
    tarp(m, 2.7, 1.35, 1.15, FLAX, .22, (-1, -1), (-.55, 0, .55), 2.3)


@prop("Freight_Cases", T, hull=[((0, 0, 1.0), (2.2, 1.0, 2.0))], tone=OUT)
def _(m):
    """Open stack, four courses, uneven at the top, chocked and roped once round."""
    for x in (-.7, .7):
        m.box((x, 0, .04), (.12, 1.05, .08), DARK, 0, .008, OUT)
    z = .08
    for lay, (xs, h) in enumerate((((-.72, 0, .72), .52), ((-.7, .02, .73), .5), ((-.68, .06), .52), ((-.62,), .44))):
        for x in xs:
            crate(m, (x + m.rng.uniform(-.02, .02), m.rng.uniform(-.03, .03), z), (.68, .84, h), m.rng.uniform(-2.5, 2.5), pale=(lay + int(x > .3)) % 3 == 1)
        z += h
    rope(m, [(-1.1, -.46, .9), (1.09, -.46, .84), (1.09, .46, .86), (-1.1, .46, .92), (-1.1, -.46, .9)], .013, pitch=.16, per=2, k=5)
    m.top(-.3, -.35, .35, .35, 1.62)


def _bale_body(m, c, r, size, ties, mat):
    """The cloth itself: a rounded block that swells between the cords. c: middle of its foot, r: how it is turned."""
    w, d, h = size
    long_ = w >= d
    n, k = 26, 7
    P = lambda q, e: math.copysign(abs(q) ** e, q)  # noqa: E731
    rows = []
    for i in range(k + 1):
        t = -1 + 2 * i / k
        g = (1 - abs(t) ** 7) ** (1 / 7) if abs(t) < 1 else 0.0
        row = []
        for j in range(n):
            a = 2 * math.pi * j / n
            x, y = P(math.cos(a), .30), P(math.sin(a), .30)
            u = x if long_ else y
            pinch = sum(math.exp(-((u * .5 - q) / .035) ** 2) for q in ties)
            swell = 1 + .035 * (1 - t * t) - .035 * pinch
            row.append(c + r @ np.array([x * w / 2 * (.90 + .10 * g) * (1 if long_ else swell), y * d / 2 * (.90 + .10 * g) * (swell if long_ else 1), h / 2 + h / 2 * t - (.012 * pinch if i == k else 0)]))
        rows.append(row)
    v = np.array(rows).reshape(-1, 3)
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k) for j in range(n)]
    f += [tuple(range(n))[::-1], tuple(range(k * n, (k + 1) * n))]
    m.add(v, f, mat, color=_rub(m))


def _bale_cords(m, c, r, size, ties):
    """A ring round each tie and one cord lengthwise over the top."""
    w, d, h = size
    long_ = w >= d
    loops = []
    for q in ties:
        a, e = (w * q, d / 2 * 1.0) if long_ else (d * q, w / 2 * 1.0)
        ring_ = [(a, -e * .9, .004), (a, -e, h * .12), (a, -e * 1.01, h * .5), (a, -e, h * .9), (a, -e * .88, h + .002), (a, e * .88, h + .002), (a, e, h * .9), (a, e * 1.01, h * .5), (a, e, h * .12), (a, e * .9, .004)]
        loops.append([(p[0], p[1], p[2]) if long_ else (p[1], p[0], p[2]) for p in ring_])
    e, s0 = (w / 2, 0.0) if long_ else (d / 2, 0.0)
    ring_ = [(-e * .9, s0, h + .003), (-e, s0, h * .88), (-e * 1.005, s0, h * .5), (-e, s0, h * .1)], [(e * .9, s0, h + .003), (e, s0, h * .88), (e * 1.005, s0, h * .5), (e, s0, h * .1)], [(-e * .9, s0, h + .003), (e * .9, s0, h + .003)]
    loops += [[p if long_ else (p[1], p[0], p[2]) for p in q] for q in ring_]
    for q in loops:
        cord(m, [c + r @ np.array(p) for p in q], .009, k=4)


def _bale_mark(m, c, r, size, ties, yaw, sg):
    """The owner's mark, brushed on the broad side that shows: sg is 1 or -1."""
    w, d, h = size
    long_, L = w >= d, max(w, d)
    e = (d if long_ else w) / 2 * 1.015 + .006
    for (a, z, wa, wz) in ((-.10, .55, .030, .22), (.0, .66, .20, .030), (.0, .40, .16, .026), (.09, .52, .028, .20)):
        p = np.array([(ties[0] + ties[-1]) * L / 2 + a, sg * e, h * z])
        if len(ties) == 1:
            p[0] += .17 * L
        s_ = (wa, .004, wz * h / .44)
        m.box(c + r @ (p if long_ else np.array([p[1], p[0], p[2]])), s_ if long_ else (s_[1], s_[0], s_[2]), INK, yaw + 0, 0, OUT)


def _bale_tag(m, c, r, size, ties, yaw):
    """The slip that the customs tied on, with its red stamp."""
    w, d, h = size
    long_, L = w >= d, max(w, d)
    p = np.array([ties[0] * L + .05, -(d if long_ else w) / 2 * 1.03 - .004, h * .60])
    p = p if long_ else np.array([p[1], p[0], p[2]])
    m.box(c + r @ p, (.07, .004, .10) if long_ else (.004, .07, .10), PLAIN, yaw, 0, OUT)
    q = p + (np.array([0, -.004, .012]) if long_ else np.array([-.004, 0, .012]))
    m.box(c + r @ q, (.026, .003, .026) if long_ else (.003, .026, .026), CINNABAR, yaw, 0, OUT)


def bale(m, c, size, mat, yaw=0.0, mark=None, tag=False):
    """One corded cloth bale: pressed flat above and below, bulging between the cords, the end sewn shut, the owner's mark brushed on."""
    w, d, h = size
    r, c = rot_z(yaw), np.asarray(c, float)
    long_ = w >= d
    L = max(w, d)
    ties = (-.27, .27) if L > 1 else (0.0,)
    _bale_body(m, c, r, size, ties, mat)
    _bale_cords(m, c, r, size, ties)
    e = max(w, d) / 2
    for sg in (-1, 1):                                             # sewn ends: a ridge of overcast stitches
        for i in range(5):
            z, off = h * (.2 + .15 * i), .012 * (-1) ** i
            p = np.array([sg * (e + .004), (off - (d if long_ else w) * .30 * 0) + (d if long_ else w) * .22, z])
            p = p if long_ else np.array([p[1], p[0], p[2]])
            m.box(c + r @ p, (.010, .045, .012) if long_ else (.045, .010, .012), ROPE, yaw, 0, OUT)
    if mark:
        _bale_mark(m, c, r, size, ties, yaw, mark)
    if tag:
        _bale_tag(m, c, r, size, ties, yaw)


@prop("Bales_Stack", T, hull=[((0, 0, .75), (2.1, 1.3, 1.5))], tone=OUT)
def _(m):
    """Cloth bales, sewn and corded, three courses crossing. Two houses' goods: each lot carries its mark, one still its customs tag."""
    z = .06
    for x in (-.7, .7):
        m.box((x, 0, .03), (.12, 1.2, .06), DARK, 0, .006, OUT)
    for lay in range(3):
        for i in range(3 if lay < 2 else 2):
            if lay % 2 == 0:
                c, s = (-.7 + .7 * i + (.3 if lay == 2 else 0), 0), (.655, 1.2)
            else:
                c, s = (0, -.42 + .42 * i), (2.0, .40)
            bale(m, (c[0], c[1], z), (s[0], s[1], .44), FLAX if (lay + i) % 3 else SAIL, m.rng.uniform(-2, 2), mark=(-1 if lay % 2 and i == 0 else 1 if lay % 2 and i == 2 else 0) or None, tag=(lay, i) in ((1, 0),))
        z += .445
    m.top(-.3, -.4, .6, .4, z - .005)


@prop("Barrels_Bank", T, hull=[((0, 0, .6), (2.4, .8, 1.2))], tone=OUT)
def _(m):
    """Six casks lying in a pyramid between chocks, bungs up, one leaking at the stave."""
    R, L = .3, .8
    for i, (x, z) in enumerate(((-.62, R), (0, R), (.62, R), (-.31, R + .537), (.31, R + .537), (0, R + 1.074))):
        q = [(R * .84, -L / 2), (R * .97, -L / 5), (R, 0), (R * .97, L / 5), (R * .84, L / 2)]
        n = 14
        for k in range(4):
            v, f = [], []
            for r, y in q[k:k + 2]:
                v += [(x + r * math.cos(2 * math.pi * j / n), y, z + r * math.sin(2 * math.pi * j / n)) for j in range(n)]
            f = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
            m.add(v, [g[::-1] for g in f], WORN, color=_rub(m), grain=(0, 1, 0))
        for y, r in ((-L * .42, R * .88), (-L * .2, R * .975), (L * .2, R * .975), (L * .42, R * .88)):
            torus(m, (x, y, z), r + .005, .011, BAMBOO, axis="y", n=16, k=4)
        for s in (-1, 1):
            m.cylinder((x, s * L * .46, z), (x, s * L * .47, z), R * .82, R * .82, 14, WORN, color=OUT)
    for x in (-.98, .98):
        for y in (-.25, .25):
            m.box((x, y, .06), (.16, .1, .12), DARK, 0, .015, OUT)


@prop("Jars_Bank", T, hull=[((0, 0, .4), (2.2, 1.1, .8))], tone=OUT)
def _(m):
    """Export jars bedded in straw rope, two courses deep, one mouth broken."""
    for i in range(7):
        x, y = -.84 + .56 * (i % 4) + (.28 if i > 3 else 0), -.24 + .5 * (i // 4)
        h = m.rng.uniform(.62, .72)
        pot(m, [(.13, 0), (.2, .08), (.25, h * .5), (.18, h * .85), (.12, h * .93), (.14, h)], (x, y, 0), CELADON if i == 2 else BROWN, .014, 14, 3)
        torus(m, (x, y, .1), .222, .03, STRAW, n=11, k=4)
        torus(m, (x, y, h * .5), .262, .024, STRAW, n=11, k=4)
        if i not in (1, 5):
            m.lathe([(.15, h - .01), (.13, h + .03), (.001, h + .05)], (x, y, 0), FLAX, 10, OUT)


@prop("Basket_Tower", T, hull=[((0, 0, .9), (.8, .8, 1.8))], tone=OUT)
def _(m):
    """Porters' empties nested mouth down, five high, none set quite square on the last."""
    for k, (x, y) in enumerate(((0, 0), (.014, -.008), (-.006, .010), (.012, .012), (.002, -.006))):
        cane(m, [(.36, .24 * k), (.33, .24 * k + .3), (.27, .24 * k + .62)], 14, 5, c=(x, y, 0), rim=.012, base=False, per=1)
    m.lathe([(.27, 1.57), (.2, 1.6), (.001, 1.605)], (.002, -.006, 0), CANE, 14, OUT)


@prop("Mast_Trestles", T, hull=[((0, 0, .5), (8.2, .6, 1.0))], tone=OUT)
def _(m):
    """New mast on low trestles: half the bark-brown surface shaved pale, a scarf bound with rope, wedges driven."""
    for x in (-3.2, 0, 3.0):
        m.beam((x, -.5, .52), (x, .5, .52), .14, .14, DARK, .012, OUT)
        for s in (-1, 1):
            m.beam((x - .16, s * .5, 0), (x, s * .36, .5), .08, .08, DARK, .008, OUT, up=(0, 1, 0))
            m.beam((x + .16, s * .5, 0), (x, s * .36, .5), .08, .08, DARK, .008, OUT, up=(0, 1, 0))
            m.box((x, s * .2, .62), (.12, .1, .07), PALE, _rx(s * 18), .008, OUT)
    m.cylinder((-4.3, 0, .77), (.7, 0, .765), .18, .165, 16, WORN, color=(.3, .3, .05, 0), rings=5, bulge=.02)
    m.cylinder((.7, 0, .765), (4.4, 0, .75), .162, .11, 16, PALE, color=(.05, .1, 0, 0), rings=4)
    for x0 in (-.9, .45, 3.7):
        p = [(x0 + .006 * a, .18 * math.cos(a) * (1 if x0 < 3 else .74), .765 + .18 * math.sin(a) * (1 if x0 < 3 else .74)) for a in np.linspace(0, 6.283 * 7, 90)]
        rope(m, p, .014, pitch=.12, per=2, k=5)
    for i in range(26):
        m.box((m.rng.uniform(.6, 4.0), m.rng.uniform(-.6, .6), .004 + .0004 * i), (m.rng.uniform(.05, .22), .03, .006), PALE, m.rng.uniform(-40, 40), 0, OUT)


def _cross_lashing(m, x, z, radius):
    """Diagonal turns over a crossbar and around the two poles below it."""
    for s in (-1, 1):
        dx = s * 1.16 * radius
        cord(m, [(x + dx, .48 * radius, z - 2.1 * radius), (x + dx, 1.18 * radius, z - .36 * radius),
                 (x + dx, 1.06 * radius, z + .72 * radius), (x + dx * .65, .18 * radius, z + 1.1 * radius),
                 (x - dx * .46, -.78 * radius, z + .92 * radius), (x - dx, -1.18 * radius, z),
                 (x - dx, -.62 * radius, z - 2.06 * radius)], .23 * radius, ROPE, 5)


@prop("Sail_Stand", S, hull=[((-1.75, 0, 1.8), (.2, .5, 3.6)), ((1.75, 0, 1.8), (.2, .5, 3.6))], tone=OUT)
def _(m):
    """Lug sail hauled up between sheer poles to dry and be looked over."""
    for s in (-1, 1):
        for y in (-.45, .45):
            m.cylinder((s * 1.85, y, 0), (s * 1.72, -y * .06, 3.95), .055, .042, 8, WORN, color=OUT)
        for k in range(3):
            torus(m, (s * 1.74, 0, 3.5 + .03 * k), .063, .014, ROPE, n=9, k=4)
    m.cylinder((-2.05, 0, 3.62), (2.05, 0, 3.62), .055, .045, 9, WORN, color=OUT)
    q = Prop("q")
    q.rng, q.tone = m.rng, OUT
    REG["Sail_Hung"]["fn"](q)
    m.merge(q, (0, -.02, 3.36))
    for x in (-1.3, 0, 1.3):
        rope(m, [(x, 0, 3.6), (x + .02, -.02, 3.37)], .012, per=2)
        torus(m, (x, 0, 3.62), .052, .009, ROPE, axis="x", n=10, k=4)
        torus(m, (x + .02, -.02, 3.36), .034, .008, ROPE, axis="x", n=10, k=4)
    for s in (-1, 1):
        _cross_lashing(m, s * 1.732, 3.62, .055)
        # Tie the foot of the sail to the near leg, at its actual splay.
        rope(m, smooth([(s * 1.235, -.032, .82), (s * 1.51, -.20, .534), (s * 1.84, -.41, .31)], 4), .009, per=2)
        torus(m, (s * 1.235, -.032, .82), .022, .008, ROPE, axis="x", n=8, k=4)
        for z in (.291, .31):
            torus(m, (s * 1.84, -.414, z), .058, .01, ROPE, n=10, k=4)
        cord(m, [(s * 1.81, -.456, .313), (s * 1.777, -.473, .274), (s * 1.76, -.445, .151)], .008)
    # Loops catch the upper hem rather than piercing the canvas with the hoisting rope.
    for x in np.linspace(-1.29, 1.29, 11):
        cord(m, [(x, -.027, 3.281), (x - .008, -.057, 3.345), (x, -.04, 3.389),
                 (x + .013, .009, 3.387), (x + .018, .014, 3.337), (x, -.037, 3.28)], .005, ROPE, 4)


def leanto(m, W, D, mat, patch, side=1, front=2.25, back=2.85, sag=.16):
    """Working shelter: four forked poles, cloth lashed over battens, one side let down against the wind."""
    for x in (-W / 2, 0, W / 2):
        for y, h in ((-D / 2, front), (D / 2, back)):
            if x == 0 and y < 0:
                continue
            m.cylinder((x, y, 0), (x + m.rng.uniform(-.05, .05), y, h + .12), .055, .045, 8, WORN if x else BAMBOO, color=OUT)
            m.box((x, y, .05), (.26, .26, .1), "Stone_Rubble", m.rng.uniform(-20, 20), .03, OUT)
    for y, h in ((-D / 2, front), (D / 2, back)):
        m.cylinder((-W / 2 - .25, y, h), (W / 2 + .25, y, h), .04, .036, 8, BAMBOO, color=OUT)
    for x in np.linspace(-W / 2, W / 2, 4):
        m.cylinder((x, -D / 2 - .22, front - .2), (x, D / 2 + .05, back - .11), .026, .022, 7, BAMBOO, color=OUT)
        for y, h in ((-D / 2, front), (D / 2, back)):
            torus(m, (x, y, h), .055, .009, ROPE, axis="x", n=8, k=4)
    n, d = 24, 13

    def pt(u, v):
        a = abs(math.sin(math.pi * u * 3))
        return np.array([(u - .5) * (W + .5), D / 2 + .15 - (D + .5) * v, back + .045 - (back - front) * v * 1.02 - sag * a * math.sin(math.pi * min(1, v))])
    m.grid([[pt(c / n, 1 - r / (d - 1)) for c in range(n + 1)] for r in range(d)], mat, (.25, .2, 0, 0), .006)
    m.free_hem(m.grid([[pt(c / n, 1.0) + (0, -.01 + .014 * math.sin(c * 1.5), -.24 * w * (.7 + .3 * abs(math.sin(math.pi * c / 4)))) for c in range(n + 1)] for w in (1, .5, 0)], mat, (.35, .2, 0, 0), .005), float(pt(0, 1.0)[2]), .24, .5)
    x = side * (W / 2 + .12)
    rows, cols = 10, 12
    g = [[(x + .03 * math.sin(c * 1.3 + r * .4) * (1 - r / 9), -D / 2 + (D + .1) * c / (cols - 1), .55 + .25 * math.sin(c * .6) * (1 - r / 9) + (front - .02 + (back - front) * c / (cols - 1) - .55) * r / (rows - 1)) for c in range(cols)] for r in range(rows)]
    m.free_hem(m.grid(g if side > 0 else [q[::-1] for q in g], mat, (.4, .2, 0, 0), .006), front, front - .55, .6)
    for u, v, w, h, mt in patch:
        m.grid([[pt(u + w * c / 6, v - h * r / 5) + (0, 0, .014) for c in range(7)] for r in range(6)], mt, OUT, .004)
    for s in (-1, 1):
        x, y = s * (W / 2 + .55), -D / 2 - .45                     # a stone holds each line: no peg goes into paving
        rope(m, [(s * (W / 2 + .2), -D / 2 - .02, front), (x, y, .17)], .009, per=2)
        m.lathe([(.001, 0), (.05, 0), (.105, .035), (.118, .08), (.095, .135), (.045, .16), (.001, .164)], (x, y, 0), "Stone_Rubble", 9, OUT)
        for a in (0, 90):
            c, w = math.cos(math.radians(a)), math.sin(math.radians(a))
            rope(m, [(x + r * c, y + r * w, z) for r, z in ((-.112, .04), (-.124, .08), (-.1, .14), (-.045, .168), (0, .172), (.045, .168), (.1, .14), (.124, .08), (.112, .04))], .007, per=2)


@prop("Leanto_Sail", S, hull=None, tone=OUT)
def _(m):
    leanto(m, 3.6, 2.3, SAIL, [(.15, .6, .18, .3, OCHRE), (.6, .85, .22, .2, FLAX)], 1)


@prop("Leanto_Flax", S, hull=None, tone=OUT)
def _(m):
    leanto(m, 3.0, 2.0, FLAX, [(.55, .5, .2, .3, SAIL)], -1, 2.2, 2.7)


@prop("Leanto_Indigo", S, hull=None, tone=OUT)
def _(m):
    leanto(m, 2.8, 1.9, INDIGO, [(.2, .7, .16, .36, FLAX)], 1, 2.2, 2.75, .12)


@prop("Net_Stand", S, hull=[((-1.45, 0, 1.2), (.16, .5, 2.4)), ((1.45, 0, 1.2), (.16, .5, 2.4))], tone=OUT)
def _(m):
    for s in (-1, 1):
        for y in (-.4, .4):
            m.cylinder((s * 1.5, y, 0), (s * 1.42, -y * .08, 2.45), .045, .036, 8, WORN, color=OUT)
    m.cylinder((-1.75, 0, 2.3), (1.75, 0, 2.3), .04, .036, 8, WORN, color=OUT)
    q = Prop("q")
    q.rng, q.tone = m.rng, OUT
    REG["Net_Hung"]["fn"](q)
    m.merge(q, (0, -.04, 2.27))
    for s in (-1, 1):
        x = s * 1.427
        m.beam((s * 1.438, .049, 1.97), (s * 1.129, .022, 2.296), .041, .047, WORN, .005, OUT)
        for z in (2.185, 2.206, 2.227):
            torus(m, (x, 0, z), .05, .011, ROPE, n=10, k=4)
        _cross_lashing(m, x, 2.3, .045)
        cord(m, [(x, -.05, 2.21), (x + s * .035, -.076, 2.14), (x + s * .025, -.084, 2.04)], .008)
    # Left corner, centre and right corner of the sagging headrope.
    for i in (0, 12, 24):
        u = i / 24.5 * 2 - 1
        x, z = u * 1.35, 2.27 - .16 * (1 - (2 * abs(u) - 1) ** 2)
        torus(m, (x, 0, 2.3), .044, .0095, ROPE, axis="x", n=10, k=4)
        cord(m, [(x, -.034, 2.32), (x - .009, -.054, z - .001), (x, -.039, z - .014),
                 (x + .009, -.03, z), (x + .01, -.03, 2.293)], .006, ROPE, 4)


@prop("Screen_Reed", S, hull=[((0, 0, .95), (2.4, .12, 1.9))], tone=OUT)
def _(m):
    """Windbreak of split reed laced to three stakes. Turns a corner of open ground into a workplace."""
    for x in (-1.15, 0, 1.15):
        m.cylinder((x, .05, 0), (x + m.rng.uniform(-.03, .03), .05, 2.05), .036, .028, 7, WORN, color=OUT)
    for i in range(62):
        x = -1.2 + 2.4 * i / 61
        h = 1.86 + m.rng.uniform(-.07, .09)
        m.sweep([(-.019, -.004), (.019, -.004), (.019, .004), (-.019, .004)], [(x, -.004 * (i % 2), .03), (x + m.rng.uniform(-.012, .012), -.004 * (i % 2), h)], BAMBOO if i % 5 else STRAW, color=(.2 + .4 * m.rng.random(), .1, 0, 0), up=(0, 1, 0))
    for z in (.3, .95, 1.6):
        for y in (-.018, .02):
            m.cylinder((-1.22, y, z), (1.22, y, z), .011, .011, 6, CANE, color=OUT)


# -- across the lane. Origin at mid span, 6 m long. Stretch in x between -20 % and +45 %. ------------------------------------------------------
def ring(m, x):
    """Iron plate and ring in the wall at the end of a line, where streets.tie() has found the wall."""
    s = 1 if x > 0 else -1
    m.box((x - s * .006, 0, .005), (.014, .09, .11), IRON, 0, .003, OUT)
    torus(m, (x - s * .03, 0, -.012), .03, .006, IRON, axis="y", n=14, k=5)


def spanline(m, L=6.0, sag=.32, r=.008):
    f = lambda x: -sag * (1 - (2 * x / L) ** 2)  # noqa: E731
    for x in (-L / 2, L / 2):
        ring(m, x)
    rope(m, [(x, 0, f(x)) for x in np.linspace(-L / 2, L / 2, 26)], r, pitch=.2, per=2, k=5)
    return f


@prop("Span_Laundry", S, mount="hang", tone=OUT)
def _(m):
    f = spanline(m)
    for x, w, d, mt in ((-2.05, .8, .95, OCHRE), (-1.1, .55, .6, FLAX), (-.35, .5, .75, INDIGO), (.7, .8, .9, FLAX), (1.6, .42, .5, INDIGO), (2.2, .5, .7, SAIL)):
        for y, k in ((-.012, 1.0), (.014, .85)):
            hang(m, w, d * k, mt, z=f(x) + .012, y=y, x=x, folds=max(1, int(w * 4)), amp=.022, sway=.05)


@prop("Span_Dyed", S, mount="hang", tone=OUT)
def _(m):
    """Dyer's long lengths, pulled over the lane to catch the wind."""
    f = spanline(m)
    for x, d, mt in ((-1.9, 1.15, INDIGO), (-1.05, .9, INDIGO), (-.15, 1.2, FLAX), (.8, 1.0, OCHRE), (1.75, 1.15, INDIGO)):
        for y, k in ((-.014, 1.0), (.016, .8)):
            hang(m, .72, d * k, mt, z=f(x) + .012, y=y, x=x, folds=3, amp=.03, sway=.04)


@prop("Span_Shade", S, mount="hang", tone=OUT)
def _(m):
    """Old sail stretched over the lane between two houses: the dark near edge of a bright street. Each end is laced to a bamboo
    spreader, and a bridle takes both of its ends to one ring in the wall."""
    L, D = 4.9, 2.4
    for s in (-1, 1):
        ring(m, s * 3.0)
        m.cylinder((s * L / 2, -D / 2 - .12, 0), (s * L / 2, D / 2 + .12, 0), .024, .02, 8, BAMBOO, color=OUT, rings=4)
        for y in (-1, 1):
            rope(m, [(s * L / 2, y * (D / 2 + .04), .02), (s * 2.955, y * .012, -.02)], .011, pitch=.18, per=2, k=5)
        for k in range(9):
            torus(m, (s * L / 2, -D / 2 + .06 + k * .285, 0), .03, .005, ROPE, axis="y", n=8, k=4)
    n, d = 24, 12

    def pt(u, v):
        x, y = (u - .5) * L, (v - .5) * D
        pin = .16 * math.sin(math.pi * u) * (2 * v - 1) ** 2
        return x, y * (1 - pin), -.42 * (1 - (2 * u - 1) ** 2) * (.6 + .4 * math.sin(math.pi * v)) - .05 * math.sin(math.pi * v)
    m.grid([[pt(c / n, r / d) for c in range(n + 1)] for r in range(d + 1)], SAIL, (.35, .2, 0, 0), .008)
    m.grid([[np.array(pt(.3 + .16 * c / 5, .3 + .3 * r / 5)) + (0, 0, .012) for c in range(6)] for r in range(6)], FLAX, OUT, .004)
    for v in (0, 1):
        rope(m, [pt(u, v) for u in np.linspace(0, 1, 22)], .014, pitch=.2, per=2, k=5)
    for r in range(6):                                                                  # loose lacing hanging from the near hem
        x, y, z = pt(.12 + .15 * r, 0)
        cord(m, [(x, y, z), (x + .02, y - .01, z - m.rng.uniform(.1, .3))], .004)


for _n, _a, _b in (("Indigo", INDIGO, FLAX), ("Ochre", OCHRE, INK), ("Flax", FLAX, CINNABAR)):
    @prop(f"Banner_Pole_{_n}", S, hull=[((0, 0, .3), (.4, .4, .6))], tone=OUT)
    def _(m, a=_a, b=_b):
        """Shop banner on a tall bamboo: weighted cloth, a brushed device that is no writing."""
        m.box((0, 0, .17), (.42, .42, .34), "Stone_Ashlar", 0, .04, OUT)
        m.cylinder((0, 0, .2), (.05, 0, 4.5), .045, .026, 9, BAMBOO, color=OUT, rings=4)
        m.cylinder((-.06, -.02, 4.28), (.72, -.02, 4.32), .017, .014, 7, BAMBOO, color=OUT)
        hang(m, .56, 1.84, a, z=4.29, y=-.03, x=.4, folds=1, amp=.045, cols=9, rows=13, sway=.09)
        z = 3.86
        for k in range(3):
            s = .2 - .02 * k
            m.cylinder((.4 + .01 * k, -.082, z - .42 * k), (.4 + .01 * k, -.086, z - .42 * k), s * .55, None, 14, b, color=(.1, .1, 0, 0))
            m.cylinder((.4 + .01 * k, -.0865, z - .42 * k), (.4 + .01 * k, -.0885, z - .42 * k), s * .3, None, 12, a, color=(.1, .1, 0, 0))
        for zz in (1.5, 3.2):
            torus(m, (.02, 0, zz), .046, .007, ROPE, n=9, k=4)


@prop("Noren_Indigo", S, mount="hang", tone=(.2, .3, 0, .8))
def _(m):
    noren(m, INDIGO)


@prop("Noren_Ochre", S, mount="hang", tone=(.2, .3, 0, .8))
def _(m):
    noren(m, OCHRE)


@prop("Noren_Flax", S, mount="hang", tone=(.2, .3, 0, .8))
def _(m):
    noren(m, FLAX)


def noren(m, mat):
    """Short split curtain along a shop beam, 1.4 m, above every head."""
    m.cylinder((-.74, 0, 0), (.74, 0, 0), .013, .013, 7, BAMBOO, color=OUT)
    for i in range(4):
        hang(m, .345, .42 + .02 * (i % 2), mat, z=-.01, y=0, x=-.54 + .36 * i, folds=1, amp=.018, cols=7)


# -- martial hall -----------------------------------------------------------------------------------------------------------------------------------
@prop("Staffs_On_Rail", FU, mount="lean", hull="box")
def _(m):
    """Staffs stood between the pegs of the hall's own rail at 1.62 m, one gap, one freshly wrapped, a sash looped over a peg."""
    for i in range(8):
        if i == 4:
            continue
        x = -1.19 + .34 * i
        z = m.rng.uniform(1.86, 1.98)
        top = np.array([x + m.rng.uniform(-.03, .03), -.045, z])
        foot = np.array([x + m.rng.uniform(-.05, .05), -.42 - m.rng.uniform(0, .05), 0])
        hit = foot + (top - foot) * (1.66 / z)
        top = foot + (top - foot) * ((-.075 - foot[1]) / (hit[1] - foot[1])) if hit[1] > -.075 else top
        staff(m, foot, top, wrap=FLAX if i == 2 else INDIGO if i == 6 else None, mat=PALE if i % 3 else WORN)


@prop("Robe_On_Peg", FU, mount="wall")
def _(m):
    from tools.shuangjin.dressing.props.furniture import robe
    robe(m, 0, 0, FLAX, .52, .92, y=-.1, sash=INDIGO, sleeve=.44)


@prop("Robe_On_Peg_Dark", FU, mount="wall")
def _(m):
    from tools.shuangjin.dressing.props.furniture import robe
    robe(m, 0, 0, INDIGO, .56, .98, y=-.1, sash=OCHRE, sleeve=.46)


@prop("Mat_Practice", FU, flat=True)
def _(m):
    """Falling mat, bound in dark cloth, dished where people land."""
    W, D = 2.0, 1.25
    m.grid([[(x, y, .034 - .012 * math.exp(-(x * x + y * y) * 2.2) + .002 * math.sin(x * 40)) for x in np.linspace(-W / 2, W / 2, 15)] for y in np.linspace(-D / 2, D / 2, 10)], STRAW, (.25, .5, 0, 1), .03)
    for s in (-1, 1):
        m.box((0, s * D / 2, .02), (W + .03, .06, .036), INDIGO, 0, .008, (.3, .5, 0, 1))
        m.box((s * W / 2, 0, .02), (.06, D, .036), INDIGO, 0, .008, (.3, .5, 0, 1))


@prop("Mats_Rolled", FU, hull="box")
def _(m):
    for x, z, r in ((-.2, .15, .15), (.13, .14, .14), (-.04, .4, .14)):
        q = Prop("q")
        q.rng, q.tone = m.rng, m.tone
        bolt(q, (0, 0, 0), 1.2, r, STRAW, core=False, tail=.03, axis="y")
        for y in (-.35, .35):
            torus(q, (0, y, 0), r + .004, .008, ROPE, axis="y", n=14, k=4)
        m.merge(q, (x, 0, z))


@prop("Drum_Stand", FU, hull="box")
def _(m):
    """Class drum on a lacquered cradle, skin pale at the centre, sticks laid across the foot."""
    R, L, z = .36, .62, .95
    n = 22
    q = [(R * .9, -L / 2), (R * 1.05, -L / 5), (R * 1.08, 0), (R * 1.05, L / 5), (R * .9, L / 2)]
    for (r0, y0), (r1, y1) in zip(q, q[1:]):
        v = [(r * math.cos(2 * math.pi * j / n), y, z + r * math.sin(2 * math.pi * j / n)) for r, y in ((r0, y0), (r1, y1)) for j in range(n)]
        m.add(v, [((j + 1) % n, j, n + j, n + (j + 1) % n) for j in range(n)], LACQ, color=HAND, grain=(0, 1, 0))
    for s in (-1, 1):
        m.cylinder((0, s * L / 2, z), (0, s * (L / 2 + .012), z), R * .92, R * .9, n, FLAX, color=(.25, .3, 0, 1))
        for j in range(22):
            a = 2 * math.pi * j / 22
            m.cylinder((R * .93 * math.cos(a), s * L * .46, z + R * .93 * math.sin(a)), (R * .97 * math.cos(a), s * L * .46, z + R * .97 * math.sin(a)), .013, .009, 6, BRONZE, color=HAND)
        torus(m, (s * R * 1.12, 0, z), .05, .009, IRON, axis="x", n=12, k=5)
        for y in (-.24, .24):
            m.sweep([(-.028, -.028), (.028, -.028), (.028, .028), (-.028, .028)], smooth([(s * .46, y, 0), (s * .3, y, .35), (s * .33, y, .72), (s * .4, y, .9)], 4), LACQ, color=IN, up=(0, 1, 0))
    for y in (-.24, .24):
        m.beam((-.42, y, .16), (.42, y, .16), .05, .06, LACQ, .008, IN)
        m.sweep([(-.028, -.025), (.028, -.025), (.028, .025), (-.028, .025)], smooth([(-.3, y, .62), (0, y, .54), (.3, y, .62)], 4), LACQ, color=IN, up=(0, 1, 0))
    for y in (-.05, .03):
        m.cylinder((-.24, y, .205), (.2, y + .04, .205), .012, .014, 8, PALE, color=HAND)
        blob(m, (-.25, y, .207), .024, PALE, 7)


@prop("Board_Strike", FU, mount="wall")
def _(m):
    """Practice wall: three rope-bound pads on a scarred board, splinters below the middle one."""
    planks(m, (0, -.02, -.75), (1.5, .04, 1.5), 4, "y", WORN, col=(.3, .6, 0, 1), mats=(WORN, WORN, PALE, WORN))
    for z in (-.06, -1.44):
        m.beam((-.8, -.05, z), (.8, -.05, z), .05, .08, DARK, .008, IN)
    for x, z in ((-.45, -.5), (.02, -.72), (.47, -.46)):
        for k in range(9):
            rope(m, [(x - .15, -.05 - .02 * math.sin(math.pi * k / 8), z - .14 + .032 * k), (x, -.085 - .02 * math.sin(math.pi * k / 8), z - .14 + .032 * k), (x + .15, -.05 - .02 * math.sin(math.pi * k / 8), z - .14 + .032 * k)], .017, FLAX if k in (3, 4, 5) else ROPE, pitch=.1, per=2, k=5)
    for i in range(9):
        m.box((m.rng.uniform(-.3, .4), -.042, m.rng.uniform(-1.2, -.9)), (.006, .004, m.rng.uniform(.05, .16)), PALE, _ry(m.rng.uniform(-15, 15)), 0, IN)


@prop("Staff_On_Floor", FU, flat=True)
def _(m):
    """Put down between bouts, wrapped grip, a sash beside it."""
    staff(m, (-.9, 0, .0145), (.92, .1, .0145), wrap=FLAX)
    m.sweep([(-.03, -.003), (.03, -.003), (.03, .003), (-.03, .003)], smooth([(-.2, -.22, .006), (.05, -.3, .012), (.2, -.2, .006), (.42, -.26, .008), (.6, -.2, .006)], 5), INDIGO, color=IN)


@prop("Water_Set", FU, hull="box")
def _(m):
    """Lidded jar on a stool-height stand, ladle across, three cups turned down."""
    four_legs(m, .7, .5, 0, .4, .05, .02, .0, DARK)
    planks(m, (0, 0, .415), (.72, .52, .03), 3, "x", WORN, col=HAND)
    pot(m, [(.12, .43), (.19, .5), (.2, .66), (.15, .78), (.16, .81)], (-.12, .02, 0), BROWN, .01, 16, 3)
    m.lathe([(.17, .81), (.17, .825), (.05, .845), (.04, .87), (.001, .872)], (-.12, .02, 0), WORN, 14, HAND)
    m.cylinder((-.3, -.1, .84), (.2, .02, .84), .008, .008, 6, BAMBOO, color=HAND)
    for x, y in ((.2, -.12), (.28, .0), (.19, .12)):
        m.lathe([(.036, .43), (.032, .455), (.016, .472), (.001, .473)], (x, y, 0), CELADON, 10, IN)

    # Carry the loose middle board on both pairs of legs. Keep the original wear and UV random stream.
    bearers = Prop("Water_Set_Bearers")
    rails(bearers, .7, .5, .386, h=.032, inset=.02, leg_t=.05, mat=DARK, sides="y")
    m.merge(bearers)


@prop("Chopping_Block", S, hull="box", tone=OUT)
def _(m):
    m.cylinder((0, 0, 0), (0, 0, .46), .24, .22, 14, "Bark", color=OUT)
    m.cylinder((0, 0, .455), (0, 0, .47), .215, .21, 14, PALE, color=OUT)
    m.cylinder((.04, 0, .56), (.5, .05, .84), .016, .019, 8, PALE, color=HAND)
    m.box((.02, 0, .53), (.05, .035, .17), IRON, _ry(18), .006, HAND)
    for i in range(9):
        a = i * 2.4
        m.cylinder((.34 * math.cos(a) + .1, .32 * math.sin(a), .045), (.34 * math.cos(a) + .1 + .2 * math.cos(a * 3), .32 * math.sin(a) + .2 * math.sin(a * 3), .05), .042, .04, 6, "Bark" if i % 2 else PALE, color=OUT)


@prop("Paper_Racks_Yard", S, hull=[((-1.3, 0, .9), (.12, .9, 1.8)), ((1.3, 0, .9), (.12, .9, 1.8))], tone=OUT)
def _(m):
    """Lantern skins and sheets pegged on a three-rail frame: oiled, translucent, one blown loose."""
    for s in (-1, 1):
        for y in (-.42, .42):
            m.cylinder((s * 1.32, y, 0), (s * 1.28, y * .1, 1.95), .03, .024, 8, BAMBOO, color=OUT)
    for z, y in ((1.88, 0), (1.35, -.14), (1.35, .14)):
        m.cylinder((-1.45, y, z), (1.45, y, z), .018, .016, 7, BAMBOO, color=OUT)
        for i in range(5):
            if (i, z) == (3, 1.88):
                continue
            x = -1.0 + .5 * i
            g = [[(x + (c / 5 - .5) * .42, y - .012 + .02 * math.sin(c * 1.4 + i) * (1 - r / 6), z - .012 - .48 + .08 * r) for c in range(6)] for r in range(7)]
            m.grid(g, CINNABAR if (i, z, y > 0) in ((1, 1.88, False), (4, 1.35, True)) else PLAIN, OUT, .002)
