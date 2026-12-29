"""Cargo, containers, cloth, paper, clay and office goods."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.dressing.kit import *  # noqa: F403

T, FU = "Trade", "Furniture"


def _impression(m, centre, size, yaw=0., upright=False, dry=False):
    """The same vermilion mark on the test leaf, freight tag and released tally. No written characters."""
    strips = [(0, 0, 12, 1), (0, 1, 1, 12), (1, 11, 12, 12), (11, 1, 12, 11),
              (2, 3, 3, 10), (3, 9, 6, 10), (5, 5, 6, 9), (3, 5, 5, 6),
              (7, 2, 8, 10), (8, 6, 10, 7), (9, 7, 10, 10), (3, 2, 6, 3)]
    if dry:
        strips[:2] = [(0, 0, 8, 1), (0, 4, 1, 12), (.2, 1, 1, 2)]
    vertices, faces = [], []
    for a, b, c, d in strips:
        faces.append(tuple(range(len(vertices), len(vertices) + 4)))
        vertices.extend((x - 6, y - 6, 0.) for x, y in ((a, b), (c, b), (c, d), (a, d)))
    v = (np.array(vertices) * (size / 12)) @ rot_z(yaw).T
    if upright:
        v = v[:, (0, 2, 1)]
    m.add(v + centre, faces, CINNABAR, color=m.tone)


def _chest_joints(m, w, d, h, z0, slack, tag, bands, detail):
    """End rails carry the loose boards. Pegs go through the slats into the corner posts."""
    q = Prop("TeaChest_Joints")
    q.tone = m.tone
    for s in (-1, 1):
        q.box((s * (w / 2 - .029), 0, z0 + h - .023), (.032, d - .036, .026), DARK, color=m.tone)
        q.box((s * (w / 2 - .1), 0, z0 + .01325), (.036, d - .018, .004), DARK, 0, 0, m.tone)
        for side in (-1, 1):
            x = side * (w / 2 - .029)
            # On returns the back sits against the wall. The unbanded chest lies face down.
            proud = (not slack or s < 0) if bands else s > 0
            for k in range(5) if detail and proud else ():
                z = z0 + .03 + (h - .06) * (k + .5) / 5
                y = s * d / 2
                q.cylinder((x, y - s * .007, z), (x, y + s * .002, z), .0065, .005, 5, DARK, color=m.tone)
            if bands and (not slack or s < 0):
                x = side * w * .27
                q.box((x, s * (d / 2 - .002), z0 + .0225), (.046, .015, .022), CANE, color=m.tone)
    if tag:
        # Loop the tie through the paper and back round the band. On a return the cut tie stays on the side.
        x, y, z = w * .27, -d / 2 - (.012 if slack else 0.), z0 + h * .73
        for side in (-1, 1) if detail else ():
            xx = x + side * .013
            cord(q, [(xx, -d / 2 + .004, z + .024), (xx, y - .009, z + .017),
                     (x + side * .008, y - .018, z), (xx, -d / 2 + .004, z - .011)], .004, OCHRE, 5)
        eye = (x - .06, y - .009, z0 + h * .5 + .04)
        if detail:
            cord(q, [(x - .014, y - .016, z), (x - .033, y - .015, z + .001), eye,
                     (x - .06, y - .003, eye[2] + .002), (x - .02, y - .005, z)], .0023, OCHRE, 5)
            q.cylinder(eye, (eye[0], eye[1] + .006, eye[2]), .0055, .005, 8, OCHRE, color=m.tone)
        else:
            q.beam((x, y - .01, z), eye, .007, .007, OCHRE, color=m.tone)
    m.merge(q)


def _cane_bands(m, w, d, h, z0, slack, fill, off):
    """Paired cane bands, always at the quarter points."""
    for x in (-w * .27, w * .27):
        for dx in (-.012, .012):
            band = [(x + dx, -d / 2 - .004 - off, z0 + .012), (x + dx, -d / 2 - .004 - off, z0 + h + .004), (x + dx, d / 2 + .004, z0 + h + .004), (x + dx, d / 2 + .004, z0 + .012)]
            if slack:
                band = smooth([(x + dx, -d / 2 - .005, z0 + .012), (x + dx * 2, -d / 2 - .03, z0 + h * .5), (x + dx * 4, -d / 2 - .06, z0 + h * .32), (x + dx * 6, -d / 2 - .11, z0 + .03)], 4)
            profile = [(-.008, -.0025), (.008, -.0025), (.008, .0025), (-.008, .0025)]
            if fill:
                # The removed lid has freed both pairs. The short ends turn back over the rim.
                for s in (-1, 1):
                    band = [(x + dx, s * (d / 2 + .004), z0 + .012), (x + dx, s * (d / 2 + .004), z0 + h - .014),
                            (x + dx, s * (d / 2 - .028), z0 + h - .014), (x + dx, s * (d / 2 - .035), z0 + h - .071)]
                    m.sweep(profile, band, CANE, color=(.15, .4, 0, m.tone[3]))
            else:
                m.sweep(profile, band, CANE, color=(.15, .4, 0, m.tone[3]))


# -- the recurring object: a slatted tea chest, double cane band, crossed cord and an ochre tie -------------------------
def tea_chest(m, w=.62, d=.46, h=.46, lid=True, fill=None, slack=False, z0=0.0, tag=True, bands=True, b=.003):
    t = .016
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((sx * (w / 2 - .028), sy * (d / 2 - .028), z0 + h / 2), (.036, .036, h - .02), DARK, 0, .003, m.tone)
    n = 5
    for k in range(n):
        z = z0 + .03 + (h - .06) * (k + .5) / n
        hh = (h - .06) / n - .012
        for s in (-1, 1):
            m.box((m.rng.uniform(-.003, .003), s * (d / 2 - t / 2), z), (w, t, hh), WORN, m.rng.uniform(-.15, .15), b, _rub(m))
            m.box((s * (w / 2 - t / 2), 0, z), (t, d - 2 * t, hh), WORN, 0, b, _rub(m))
    for s in (-1, 1):                                             # paper lining behind the slats
        m.box((0, s * (d / 2 - t - .004), z0 + h / 2), (w - .05, .003, h - .05), PLAIN if not slack else FLAX, 0, 0, (.3, .2, 0, m.tone[3]))
        m.box((s * (w / 2 - t - .004), 0, z0 + h / 2), (.003, d - .05, h - .05), PLAIN if not slack else FLAX, 0, 0, (.3, .2, 0, m.tone[3]))
    planks(m, (0, 0, z0 + .02), (w - .02, d - .02, .018), 3, "x", WORN, b=.002)
    for s in (-1, 1):
        m.box((s * (w / 2 - .1), 0, z0 + .006), (.05, d + .01, .012), DARK, 0, .003, m.tone)
    if lid:
        planks(m, (0, 0, z0 + h - .006), (w + .012, d + .012, .018), 3, "x", WORN, gap=.007, b=.003)
    off = 0.0 if not slack else .012
    if bands:
        _cane_bands(m, w, d, h, z0, slack, fill, off)
    if lid and not slack and b:                                    # crossed cord on the lid with a square knot
        z = z0 + h + .012
        for s in (-1, 1):
            rope(m, smooth([(-w * .27, -s * d * .5, z - .02), (-w * .25, -s * d * .46, z), (0, 0, z + .004 + .006 * s), (w * .25, s * d * .46, z), (w * .27, s * d * .5, z - .02)], 4), .0065, per=3, k=5)
        blob(m, (0, 0, z + .014), .018, ROPE, 6, squash=.7)
    if tag:                                                        # ochre tie at the right front corner, the return mark
        x = w * .27
        m.box((x, -d / 2 - .012 - off, z0 + h * .73), (.045, .012, .03), OCHRE, 0, .004, m.tone)
        for q, l in ((-.014, .12), (.014, .09)):
            m.sweep([(-.011, -.0012), (.011, -.0012), (.011, .0012), (-.011, .0012)],
                    smooth([(x + q * .3, -d / 2 - .018 - off, z0 + h * .72), (x + q, -d / 2 - .024 - off, z0 + h * .72 - l * .5), (x + q * 1.8, -d / 2 - .018 - off, z0 + h * .72 - l)], 3), OCHRE, color=m.tone, up=(0, 1, 0))
        m.box((x - .06, -d / 2 - .006 - off, z0 + h * .5), (.06, .002, .1), PLAIN, 0, 0, m.tone)
        _impression(m, (x - .06, -d / 2 - .00765 - off, z0 + h * .47), .034, 5, upright=True, dry=slack)
    if fill:
        dry = (.7, .1, 0, 1)
        g = [[(-w / 2 + .03 + (w - .06) * k / 9, -d / 2 + .03 + (d - .06) * r / 7, z0 + h * .76 + .07 * math.sin(math.pi * k / 9) * math.sin(math.pi * r / 7) + m.rng.uniform(-.008, .008)) for k in range(10)] for r in range(8)]
        m.grid(g, fill, dry)
    _chest_joints(m, w, d, h, z0, slack, tag, bands, b)


def _rub(m):
    k = list(m.tone)
    k[0] += m.rng.uniform(0, .2)
    k[1] += m.rng.uniform(0, .3)
    return k


@prop("TeaChest_Full", T, hull="box", tone=OUT)
def _(m):
    tea_chest(m)
    m.top(-.28, -.2, .28, .2, .466)


@prop("TeaChest_Empty", T, hull="box", tone=OUT)
def _(m):
    """Returned: lid gone, band cut and springing loose, ochre tie still on."""
    tea_chest(m, lid=False, slack=True)


@prop("TeaChest_Tipped", T, hull="box", tone=OUT)
def _(m):
    """Empty turned on its side to drain, mouth to the front."""
    q = Prop("q")
    q.rng = m.rng
    q.tone = m.tone
    tea_chest(q, lid=False, slack=True, tag=False, bands=False)
    r = np.array([[1, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])
    m.merge(q, (0, .23, .235), r)
    m.top(-.28, -.18, .28, .18, .47)


@prop("TeaChest_Open", T, hull="box")
def _(m):
    """Opened at the counter: lid against the side, tea heaped, a scoop standing in it."""
    tea_chest(m, lid=False, fill="Moss")
    for i in (-1, 0, 1):
        m.box((.36, .154 * i, .25), (.018, .152, .46), WORN, _ry(-9), .003, m.tone)
    # Two small lugs take the lower edge. Battens across the back hold the three boards together.
    for s in (-1, 1):
        m.box((.349, s * .132, .021), (.098, .034, .018), DARK, 0, .003, m.tone)
        m.beam((.306, s * .132, .08), (.356, s * .132, .024), .023, .018, DARK, .003, m.tone)
    for z in (-.14, .118):
        m.box(np.array((.36, 0, .25)) + _ry(-9) @ (-.013, 0, z), (.013, .419, .035), DARK, _ry(-9), .003, m.tone)
    m.cylinder((.05, .02, .38), (.13, .07, .56), .009, .012, 7, PALE, color=HAND)
    m.box((.045, .015, .385), (.08, .06, .012), PALE, _ry(40), .003, HAND)


def _ry(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


def _rx(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


@prop("TeaChest_Nested", T, hull="box", tone=OUT)
def _(m):
    """Broken-down empties: side slats bundled flat with the same double band."""
    z = .0
    for k in range(9):
        c = _rub(m)
        x, y, angle = m.rng.uniform(-.012, .012), m.rng.uniform(-.01, .01), m.rng.uniform(-1.2, 1.2)
        if k == 8:
            for j in range(5):
                p = np.array((x, y, z + .00775)) + rot_z(angle) @ (0, (j - 2) * .089, 0)
                m.box(p, (.62, .084, .0175), WORN, angle, .003, c)
        else:
            t = .0175 if k else .015
            m.box((x, y, z + .0165 - t / 2), (.62, .44, t), WORN, angle, .003, c)
        z += .0175
    for x in (-.17, .17):
        for dx in (-.012, .012):
            m.sweep([(-.008, -.0025), (.008, -.0025), (.008, .0025), (-.008, .0025)], [(x + dx, -.232, 0), (x + dx, -.232, z + .003), (x + dx, .232, z + .003), (x + dx, .232, 0)], CANE, color=m.tone)
    m.box((.17, -.24, .09), (.045, .012, .03), OCHRE, 0, .004, m.tone)
    for s in (-1, 1):
        m.box((s * .17, 0, .1575), (.057, .398, .004), CANE, 0, .001, m.tone)
        m.beam((.17 + s * .008, -.242, .087), (.17 + s * .028, -.237, .026 + .011 * s),
               .016, .003, OCHRE, color=m.tone, up=(0, 1, 0))
    m.top(-.26, -.18, .26, .18, z + .006)


@prop("TeaChest_Slung", T, mount="hang", tone=OUT, light=None)
def _(m):
    """The load in the air: a chest in a four-leg rope sling below an iron hook. Origin at the hook."""
    tea_chest(m, .74, .56, .54, z0=-2.05)
    torus(m, (0, 0, -.06), .05, .013, IRON, axis="y", n=14, k=7, arc=.86, start=-.9)
    m.cylinder((0, 0, 0), (0, 0, -.03), .022, .016, 9, IRON, color=m.tone)
    for sx in (-1, 1):
        for sy in (-1, 1):
            rope(m, [(0, 0, -.12), (sx * .37, sy * .29, -1.5), (sx * .2, sy * .29, -2.06), (0, sy * .29, -2.07)], .014, per=3)
    rope(m, smooth([(-.03, 0, -.1), (.03, .03, -.14), (.02, -.03, -.17), (-.03, -.01, -.2)], 5), .014, per=3)


@prop("TeaPacket_Stack", T)
def _(m):
    """Paper packets tied for customers. The end folds are visible from behind the counter."""
    for i, (x, y, z) in enumerate(((-.12, 0, 0), (.02, .01, 0), (.16, -.01, 0), (-.05, .0, .072), (.1, .01, .072), (.02, 0, .144))):
        yaw = m.rng.uniform(-8, 8)
        m.box((x, y, z + .036), (.125, .125, .07), PLAIN, yaw, .008, IN)
        for a in (yaw, yaw + 90):
            m.box((x, y, z + .036), (.005, .131, .076), ROPE, a, 0, IN)
        m.box((x + .02, y - .066, z + .036), (.028, .002, .036), CINNABAR if i == 5 else OCHRE, yaw, 0, IN)
        folds = Prop("Packet_Folds")
        for side in (-1, 1):
            p = [(-.055, .017), (.055, .017), (.024, -.006), (-.024, -.006)]
            for s in (-1, 1):
                vertices = [(a, side * (.0635 + .0007 * s), .036 + s * (b + .010)) for a, b in p]
                face = (0, 1, 2, 3) if s == side else (3, 2, 1, 0)
                folds.add(vertices, [face], PLAIN, color=(.27 if s < 0 else .15, .12, 0, 1))
        folds.box((.013, .063, .039), (.016, .003, .021), OCHRE if i != 5 else CINNABAR, 0, 0, HAND)
        folds.box((.017, -.063, .036), (.021, .007, .03), PLAIN, 0, 0, IN)
        m.merge(folds, (x, y, z), yaw)


@prop("TeaCaddy_Row", T)
def _(m):
    """A run ordered by tally. The second cover has slid aside, its paper seal torn at the shoulder."""
    for i, h in enumerate((.26, .22, .26, .2)):
        x = -.33 + i * .22
        ctrl = [(.065, 0), (.088, .03), (.092, h * .6), (.07, h * .86), (.045, h * .92), (.046, h)]
        pot(m, ctrl, (x, 0, 0), CELADON if i % 2 else BROWN, n=14)
        shift = .032 if i == 1 else 0.
        m.lathe([(.001, 0), (.05, 0), (.054, .003), (.054, .011), (.05, .015), (.016, .02), (.012, .025),
                 (.016, .029), (.015, .033), (.001, .034)], (x + shift, 0, h + (.002 if shift else 0.)), WORN, 18, HAND)
        # A curved paper label. Short pieces of the same clay glaze mark the count along its lower edge.
        def label_y(u):
            return -.093 + max(0., abs(u) - .014) * .19

        label = [[(x + u, label_y(u), h * .42 + v) for u in (-.03, -.014, .014, .03)] for v in (-.04, .04)]
        m.grid(label, PLAIN, IN, .0025)
        for j in range(i + 1):
            a = -.028 + .003 * j
            m.grid([[(x + u, label_y(u) - .0004, h * .42 + v) for u in (a, a + .0015)]
                    for v in (-.03, -.011)], BROWN, IN)
        neck = smooth([(r, 0, z) for r, z in ctrl], 4)
        shoulder = [(-.092, h * .55)]
        shoulder += [(-min(.093, r + .001), z) for r, _, z in neck if h * .60 <= z <= h * .86]
        if shift:
            shoulder += [(-.061, h * .90), (-.070, h * .925)]
        else:
            shoulder += [(-r - .001, z) for r, _, z in neck if z > h * .86]
            shoulder += [(-.055, h + .003), (-.055, h + .013),
                         (-.047, h + .016), (-.026, h + .0195)]
        m.grid([[(x + u, y, z) for u in (-.008, .008)] for y, z in shoulder], PLAIN, IN, .0011)
        if not shift:
            # The merchant sees the tail on the far side of the same seal.
            m.grid([[(x + u, -y, z) for u in (.008, -.008)] for y, z in shoulder[3:]], PLAIN, IN, .0011)


# -- jars -----------------------------------------------------------------------------------------------------------
@prop("Jar_Water", T, hull="box", tone=OUT)
def _(m):
    pot(m, [(.19, 0), (.27, .1), (.37, .38), (.36, .6), (.3, .72), (.33, .77)], mat=BROWN, t=.02, n=24, glaze=(CELADON, .3))
    disc(m, (0, 0, .64), .32, "Water")
    planks(m, (.1, 0, .782), (.42, .62, .02), 3, "y", WORN)
    # Two cleats on the underside keep the loose boards together while the cover is pushed aside.
    for y in (-.112, .112):
        m.box((.089, y, .764), (.354, .036, .021), WORN, 0, .004, (.21, .5, .01, 0))


@prop("Jar_Lidded", T, hull="box")
def _(m):
    pot(m, [(.15, 0), (.24, .1), (.29, .3), (.25, .48), (.16, .57), (.17, .6)], mat=BROWN, t=.014, n=20)
    m.lathe([(.19, .6), (.195, .615), (.12, .65), (.04, .66), (.045, .7), (.001, .71)], (0, 0, 0), WORN, 16, HAND)


@prop("Jar_Wine", T, hull="box")
def _(m):
    """Sealed with clay and cloth, tied, a red paper label."""
    pot(m, [(.12, 0), (.18, .06), (.22, .22), (.17, .4), (.085, .47), (.09, .5)], mat=BROWN, t=.012, n=18)
    m.lathe([(.16, .43), (.115, .47), (.105, .52), (.08, .56), (.001, .57)], (0, 0, 0), FLAX, 16, IN)
    torus(m, (0, 0, .485), .107, .007, ROPE, n=16, k=5)
    m.box((0, -.222, .24), (.12, .004, .12), CINNABAR, np.array([[.7071, 0, -.7071], [0, 1, 0], [.7071, 0, .7071]]), 0, IN)


@prop("Jar_Pickle", T, hull="box")
def _(m):
    pot(m, [(.1, 0), (.15, .06), (.18, .18), (.14, .3), (.09, .33), (.13, .35), (.135, .37)], mat=CELADON, t=.009, n=18)
    m.lathe([(.1, .35), (.105, .39), (.06, .42), (.018, .425), (.02, .45), (.001, .455)], (0, 0, 0), CELADON, 14, IN)


@prop("Jar_Oil", T, hull="box")
def _(m):
    """Lamp-oil jar with a dipper hooked on the lip and oil runs below it."""
    pot(m, [(.16, 0), (.26, .12), (.31, .36), (.26, .56), (.15, .66), (.17, .7)], mat=BROWN, t=.014, n=20)
    disc(m, (0, 0, .6), .13, INK)
    for a in (-1.7, -1.45, -1.2):
        L = m.rng.uniform(.2, .42)
        pts = [(.165 * math.cos(a), .165 * math.sin(a), .69), (.268 * math.cos(a), .268 * math.sin(a), .56), (.316 * math.cos(a), .316 * math.sin(a), .56 - L * .6)]
        m.sweep([(-.012, -.002), (.012, -.002), (.0, .003)], smooth(pts, 3), INK, color=IN, up=(math.cos(a), math.sin(a), 0))
    m.cylinder((.1, 0, .56), (.17, 0, .95), .008, .008, 6, BAMBOO, color=HAND)
    m.cylinder((.1, 0, .5), (.1, 0, .57), .035, .035, 9, BAMBOO, color=IN)


@prop("Jars_Shelf", T)
def _(m):
    """Mixed small jars, no two the same height."""
    x = -.42
    for i in range(6):
        h, r = m.rng.uniform(.13, .25), m.rng.uniform(.048, .068)
        x += r
        pot(m, [(r * .7, 0), (r, h * .3), (r * .92, h * .7), (r * .55, h * .9), (r * .6, h)], (x, m.rng.uniform(-.02, .02), 0), m.rng.choice((BROWN, BROWN, CELADON)), .006, 12, 3)
        if i % 2 == 0:
            m.lathe([(r * .66, h), (r * .5, h + .015), (r * .2, h + .02), (r * .22, h + .035), (.001, h + .036)], (x, 0, 0), WORN, 9, IN)
        else:
            m.lathe([(r * .82, h * .92), (r * .66, h + .012), (.001, h + .018)], (x, 0, 0), FLAX, 9, IN)
        x += r + .012


# -- baskets -----------------------------------------------------------------------------------------------------------
@prop("Basket_Round", T, hull="box", tone=OUT)
def _(m):
    weave(m, [(.2, 0), (.25, .08), (.29, .3)], 22, 9)
    # Bent ear grips folded down against the weave, with the ends tucked beneath the rim.
    for a in (-.89, math.pi - .89):
        def bend(t, r, z):
            return (r * math.cos(a + t), r * math.sin(a + t), z)
        grip = [(-.19, .276, .254), (-.22, .285, .232), (-.19, .282, .18), (-.1, .278, .154),
                (.1, .278, .154), (.19, .282, .18), (.22, .285, .232), (.19, .276, .254)]
        cord(m, [bend(*p) for p in grip], .009, BAMBOO, 6, (.21, .66, .03, 0))
        for s in (-1, 1):
            cord(m, [bend(s * .19, r, z) for r, z in ((.269, .264), (.286, .264), (.286, .23), (.269, .23))], .006, CANE, 4)


@prop("Basket_Tall", T, hull="box", tone=OUT)
def _(m):
    """Carrier's freight basket, open hexagon-like cane in the upper half."""
    weave(m, [(.26, 0), (.31, .1), (.33, .45), (.31, .66)], 24, 11, band=.034)
    for a in (0, math.pi):
        rope(m, smooth([(.33 * math.cos(a), .06, .62), (.4 * math.cos(a), .05, .7), (.4 * math.cos(a), -.05, .7), (.33 * math.cos(a), -.06, .62)], 5), .012, per=3)


@prop("Basket_Lidded", T, hull="box", tone=OUT)
def _(m):
    weave(m, [(.24, 0), (.3, .08), (.31, .36)], 22, 9)
    weave(m, [(.32, .36), (.3, .41), (.14, .46), (.03, .475)], 22, 6, rim=0, base=False)
    torus(m, (0, 0, .365), .315, .014, CANE, n=24, k=5)
    for a in (.0, 2.1, 4.2):
        cord(m, [(.33 * math.cos(a), .33 * math.sin(a), .3), (.335 * math.cos(a), .335 * math.sin(a), .38), (.27 * math.cos(a), .27 * math.sin(a), .43)], .006, OCHRE)
    m.box((0, -.325, .24), (.05, .01, .04), OCHRE, 0, .003, m.tone)


def heap(m, r, z, item, n, seed_r=None, layers=2):
    for k in range(layers):
        rr = r * (1 - .42 * k)
        for i in range(max(1, n // (k + 1))):
            a, q = m.rng.random() * 6.283, rr * math.sqrt(m.rng.random())
            item((q * math.cos(a), q * math.sin(a), z + k * .055 + m.rng.uniform(-.008, .008)))


@prop("Basket_Persimmon", T, hull="box", tone=OUT)
def _(m):
    weave(m, [(.17, 0), (.23, .06), (.26, .2)], 20, 6)
    disc(m, (0, 0, .13), .235, STRAW, dome=.03)
    heap(m, .19, .19, lambda p: (blob(m, p, .036, OCHRE, 7, squash=.75, jitter=.04), m.box((p[0], p[1], p[2] + .027), (.022, .022, .004), "Moss", 45, 0, m.tone)), 30)


@prop("Basket_Greens", T, hull="box", tone=OUT)
def _(m):
    weave(m, [(.17, 0), (.24, .06), (.27, .19)], 20, 6)
    disc(m, (0, 0, .12), .24, "Moss", dome=.03)
    for i in range(9):
        a, q = i * 2.4, .055 * math.sqrt(i) + .02
        c = np.array([q * math.cos(a), q * math.sin(a), .17 + .03 * (1 - q * 4)])
        for k in range(7):                                         # cupped cabbage leaves
            b = 2 * math.pi * k / 7 + i
            d = np.array([math.cos(b), math.sin(b), 0])
            s = np.array([-math.sin(b), math.cos(b), 0]) * .035
            m.add([c + d * .012, c + d * .045 - s + (0, 0, .04), c + d * .062 + (0, 0, .055), c + d * .045 + s + (0, 0, .04), c + d * .075 + (0, 0, .085)],
                  [(0, 2, 1), (0, 3, 2), (1, 2, 4), (2, 3, 4)], "Moss", color=m.tone)
        blob(m, c + (0, 0, .035), .03, "Moss", 6, squash=1.2)


@prop("Basket_Cotton", T, hull="box")
def _(m):
    weave(m, [(.18, 0), (.24, .06), (.26, .22)], 20, 7)
    disc(m, (0, 0, .15), .23, FLAX, dome=.05)
    heap(m, .18, .21, lambda p: blob(m, p, .05, FLAX, 6, jitter=.2, squash=.8), 20)


@prop("Basket_Fish", T, hull="box", tone=OUT)
def _(m):
    weave(m, [(.19, 0), (.26, .05), (.28, .15)], 20, 5)
    disc(m, (0, 0, .09), .25, "Moss", dome=.02)
    for i in range(11):
        a = m.rng.uniform(-.5, .5) + (math.pi if i % 2 else 0)
        o = np.array([m.rng.uniform(-.09, .09), -.13 + .026 * i, .135 + .008 * (i % 3)])
        fish(m, o, a, .26)


def fish(m, o, yaw, L=.28, mat="Stone_Pale", lie=True):
    d, s = np.array([math.cos(yaw), math.sin(yaw), 0]), np.array([-math.sin(yaw), math.cos(yaw), 0])
    up = np.array([0, 0, 1.0])
    if lie:
        s, up = up * .34, s
    v, f, prof = [], [], ((-.5, .02), (-.36, .1), (-.1, .15), (.18, .09), (.34, .035))
    n = 6
    for t, r in prof:
        for k in range(n):
            a = 2 * math.pi * k / n
            v.append(np.asarray(o) + d * L * t + s * L * r * .6 * math.cos(a) * (1 if lie else .6) + up * L * r * math.sin(a))
    for i in range(len(prof) - 1):
        f += [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for k in range(n)]
    f += [tuple(reversed(range(n))), tuple(range((len(prof) - 1) * n, len(prof) * n))]
    m.add(v, f, mat, color=(.25, .3, 0, m.tone[3]))
    e = np.asarray(o) + d * L * .33
    m.add([e, e + d * L * .17 + up * L * .12, e + d * L * .12, e + d * L * .17 - up * L * .12], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], mat, color=m.tone)


@prop("Basket_Stack", T, hull="box", tone=OUT)
def _(m):
    """Nested empties, three rims showing."""
    weave(m, [(.2, 0), (.25, .08), (.29, .3)], 20, 8)
    for k in (1, 2):
        weave(m, [(.27, .2 + .1 * k), (.292, .3 + .1 * k)], 20, 2, base=False, c=(.008 * k, .006, 0))


def tray(m, r=.42, z=0.0, mat=CANE):
    weave(m, [(r * .15, z + .004), (r * .55, z + .006), (r * .93, z + .012), (r, z + .05)], 26, 9, rim=.012, base=False, amp=.004, thick=.004)
    m.lathe([(.001, z + .001), (r * .92, z + .006)][::-1], (0, 0, 0), mat, 20, m.tone)


@prop("Tray_Empty", T, tone=OUT)
def _(m):
    tray(m)
    m.top(-.25, -.25, .25, .25, .016)


@prop("Tray_Persimmon", T, tone=OUT)
def _(m):
    """Sliced fruit drying in rings, a few turned already."""
    tray(m)
    for ring, n in ((.09, 5), (.19, 11), (.29, 17), (.365, 22)):
        for i in range(n):
            if m.rng.random() < .12:
                continue
            a = 2 * math.pi * i / n + ring
            m.lathe([(.034, 0), (.036, .006), (.03, .012), (.001, .0125)], (ring * math.cos(a), ring * math.sin(a), .014), OCHRE, 8, (.25 + .4 * m.rng.random(), .3, 0, 0))


@prop("Tray_Chilli", T, tone=OUT)
def _(m):
    tray(m)
    disc(m, (0, 0, .013), .36, CINNABAR, n=20, dome=.012, rough=.004)
    for i in range(130):
        a, q = m.rng.random() * 6.283, .36 * math.sqrt(m.rng.random())
        o, b = np.array([q * math.cos(a), q * math.sin(a), .026]), m.rng.random() * 6.28
        d, s = np.array([math.cos(b), math.sin(b), .1]) * .055, np.array([-math.sin(b), math.cos(b), 0]) * .007
        m.add([o - s, o + s, o + d, o + d * .3 + (0, 0, .01)], [(0, 1, 3), (1, 2, 3), (2, 0, 3)], CINNABAR, color=(.1 + .5 * m.rng.random(), .2, 0, 0))


@prop("Tray_Tea", T, tone=OUT)
def _(m):
    """Leaf spread thin to wither, a hand's sweep through it."""
    tray(m)
    pts = [(.36 * math.sqrt(m.rng.random()), m.rng.random() * 6.283) for _ in range(260)]
    for q, a in pts:
        if abs(q * math.sin(a) - .08 - .2 * q * math.cos(a)) < .035 and q * math.cos(a) > -.1:
            continue
        o, b = np.array([q * math.cos(a), q * math.sin(a), .018]), m.rng.random() * 6.28
        d, s = np.array([math.cos(b), math.sin(b), .18]) * .05, np.array([-math.sin(b), math.cos(b), 0]) * .012
        m.add([o, o + d * .5 + s, o + d, o + d * .5 - s], [(0, 3, 2, 1)] if m.rng.random() < .5 else [(0, 1, 2, 3)], "Moss", color=(.4 * m.rng.random(), 0, 0, 0))


@prop("Tray_Fish", T, tone=OUT)
def _(m):
    tray(m)
    for i in range(12):
        fish(m, (m.rng.uniform(-.03, .03) + (.14 if i % 2 else -.14), -.3 + .052 * i, .024), m.rng.uniform(-.12, .12), .24)


# -- sacks and crates -----------------------------------------------------------------------------------------------------
def sack(m, c, size, mat=FLAX, yaw=0.0, lie=True, patch=False, tone=None, n=20, k=15):
    """Filled grain bag: flat where it rests, belly slumped wide, cloth drawn into pleats at a sewn end and a tied neck."""
    L, W, H = size
    c, r = np.asarray(c, float), rot_z(yaw)
    ph = m.rng.random() * 6
    v, f, uv = [], [], []
    for i in range(k + 1):
        t = -1 + 2 * i / k
        full = (1 - abs(t) ** 4.6) ** .5 if abs(t) < 1 else 0
        neck = .3 if t > 0 else .52                                   # one end sewn wide and flat, the other gathered
        q = neck + (1 - neck) * full
        flat = (1 - full) * (.62 if t < 0 else 0)
        for j in range(n):
            a = 2 * math.pi * j / n
            x, z = math.cos(a), math.sin(a)
            pleat = 1 + (.07 * math.cos(6 * a + ph) + .035 * math.cos(11 * a)) * (1 - full) ** .7
            dent = 1 + .028 * math.sin(2 * a + 3.1 * t + ph) + .022 * math.sin(5.2 * t + ph * 2 + 2 * a)
            y = W / 2 * q * x * pleat * dent * (1 + .06 * full * (z < 0))
            h = H / 2 * (q * (1 - flat)) * z * pleat * dent
            if z < 0:
                h = max(h, -H / 2 * (.92 * full + .30 * (1 - full)))
            sag = H * (.5 - .10 * t * t - .05 * full * math.sin(t * 2.2 + ph) * .5)
            v.append(c + r @ np.array([L / 2 * t, y, max(.0, sag + h)]))
    per = math.pi * (W + H) / 2
    for i in range(k):
        for j in range(n):
            jj = (j + 1) % n
            f.append((i * n + j, i * n + jj, (i + 1) * n + jj, (i + 1) * n + j))
            uv.append(np.array([[per * j / n, L * i / k], [per * (j + 1) / n, L * i / k], [per * (j + 1) / n, L * (i + 1) / k], [per * j / n, L * (i + 1) / k]]))
    f += [tuple(reversed(range(n))), tuple(range(k * n, (k + 1) * n))]
    uv += [np.zeros((n, 2)), np.zeros((n, 2))]
    tn = tone or m.tone
    m.add(v, f, mat, uvs=uv, color=tn)
    ends = np.asarray(v).reshape(k + 1, n, 3)
    rope(m, np.vstack([ends[-2], ends[-2][:1]]), .008, per=2, k=5)                 # cord round the neck
    e = ends[-1].mean(0)
    out = r @ np.array([1.0, 0, 0])
    for j in range(5):                                                             # the gathered cloth beyond the cord
        a = 2 * math.pi * j / 5 + ph
        p = e + r @ np.array([.0, .035 * math.cos(a), .03 * math.sin(a)])
        q = p + out * .055 + r @ np.array([0, .03 * math.cos(a), .022 * math.sin(a) - .012])
        m.sweep([(-.02, -.004), (.02, -.004), (.02, .004), (-.02, .004)], [p - out * .01, (p + q) / 2, q], mat, color=tn, up=tuple(r @ np.array([0, math.cos(a), math.sin(a)])))
    if patch:
        top = ends[k // 2 - 2:k // 2 + 3, n // 4 - 2:n // 4 + 3]
        m.grid(top + (0, 0, .004), OCHRE, tn, .003)


@prop("Sack_Full", T, hull="box", tone=OUT)
def _(m):
    sack(m, (0, 0, 0), (.78, .46, .24))


@prop("Sack_Patched", T, hull="box", tone=OUT)
def _(m):
    sack(m, (0, 0, 0), (.76, .47, .23), patch=True)


@prop("Sack_Pile", T, hull="box", tone=OUT)
def _(m):
    for i, (x, y, z, a) in enumerate(((-.42, -.22, 0, 2), (.4, -.25, 0, -3), (-.4, .26, 0, -2), (.42, .23, 0, 3), (0, -.02, .215, 92), (-.5, .02, .215, 86), (.5, 0, .21, 95), (.02, .02, .42, 4))):
        sack(m, (x, y, z), (.8, .47, .24), yaw=a, patch=i == 5, n=18, k=12)


@prop("Sack_Standing", T, hull="box", tone=OUT)
def _(m):
    """Neck rolled open to show the grain, with a measure pushed in."""
    prof = smooth([(.17, 0, 0), (.225, 0, .06), (.235, 0, .28), (.2, 0, .46), (.21, 0, .5), (.225, 0, .47), (.215, 0, .44)], 4)[:, [0, 2]]
    m.lathe([(.001, 0)] + [tuple(p) for p in prof], (0, 0, 0), FLAX, 18, m.tone)
    disc(m, (0, 0, .43), .2, "Food_Mixed", dome=.05, rough=.004)
    m.cylinder((.05, -.02, .44), (.09, -.05, .55), .045, .05, 10, BAMBOO, color=HAND)


@prop("Crate", T, hull="box", tone=OUT)
def _(m):
    w, d, h = .8, .55, .5
    for k in range(4):
        z = .05 + (h - .06) * (k + .5) / 4
        for s in (-1, 1):
            m.box((0, s * (d / 2 - .01), z), (w, .02, (h - .06) / 4 - .008), WORN, m.rng.uniform(-.2, .2), .003, _rub(m))
            m.box((s * (w / 2 - .01), 0, z), (.02, d - .04, (h - .06) / 4 - .008), WORN, 0, .003, _rub(m))
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((sx * (w / 2 - .06), sy * (d / 2 + .009), h / 2), (.07, .018, h), WORN, 0, .003, _rub(m))
    planks(m, (0, 0, h), (w, d + .03, .02), 4, "x", WORN, b=.003, mats=(WORN, WORN, PALE, WORN))
    rope(m, smooth([(-.4, 0, .3), (-.46, 0, .26), (-.45, 0, .2), (-.4, 0, .18)], 5), .012, per=3)
    # Bottom boards, paired lid cleats and a diagonal on each face of the shipping case.
    planks(m, (0, 0, .046), (.787, d + .009, .025), 4, "y", WORN, b=0)
    for s in (-1, 1):
        m.box((s * .365, 0, .474), (.041, .524, .039), WORN, color=m.tone)
        m.beam((-.315, s * .281, .076), (.315, s * .281, .46), .018, .049, WORN, .003, m.tone)
        for x, z in ((-.277, .099), (.277, .437)):
            m.cylinder((x, s * .285, z), (x, s * .292, z), .009, .007, 7, PALE, color=m.tone)
        m.box((s * .378, 0, .242), (.024, .065, .324), PALE if s == -1 else WORN, color=m.tone)
    m.top(-.36, -.24, .36, .24, h + .012)


@prop("Crate_Porcelain", T, hull="box")
def _(m):
    """Slatted crate, straw boiling out, two bowls already lifted."""
    w, d, h = .74, .52, .42
    for k in range(3):
        z = .06 + (h - .08) * (k + .5) / 3
        for s in (-1, 1):
            m.box((0, s * (d / 2 - .01), z), (w, .018, .075), WORN, 0, .003, _rub(m))
            m.box((s * (w / 2 - .01), 0, z), (.018, d - .04, .075), WORN, 0, .003, _rub(m))
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box((sx * (w / 2 - .035), sy * (d / 2 - .035), h / 2), (.04, .04, h), DARK, 0, .003, IN)
    m.box((0, 0, .3), (w - .06, d - .06, .03), STRAW, 0, 0, IN)
    blades(m, [((m.rng.uniform(-.32, .32), m.rng.uniform(-.2, .2), .31), (m.rng.uniform(-1, 1), m.rng.uniform(-1, 1), .7)) for _ in range(150)], .16, w=.007)
    for i, x in enumerate((-.2, .02, .23)):
        pot(m, [(.035, .32), (.05, .33), (.085, .385), (.095, .4)], (x, .04 * (-1) ** i, .0), CELADON, .004, 14, 3)


@prop("Tub", T, hull="box", tone=OUT)
def _(m):
    staves(m, .3, .27, .34, 14)
    disc(m, (0, 0, .25), .27, "Water")


def _bucket_stave(m, centre, size, mat, rot, tone):
    """Keep the bevelled end grain. Silt wicks up each stave to a different height below the lower hoop."""
    q = Prop("Stave")
    q.box(centre, size, mat, rot, .003)
    v = list(q.v[0])
    # Flare the upper ends with the pail so the seams still close at the waterline.
    for p in v:
        if p[2] > .2:
            p += math.copysign(.004, (p - centre) @ rot[:, 0]) * rot[:, 0] + .0018 * rot[:, 1]
    colours = [(.62, .12, .02, 0) if p[2] < .01 else (tone[0], tone[1] + .13, .01, 0) for p in v]
    faces, cuts = [], {}
    for f in q.faces:
        if np.ptp([v[k][2] for k in f]) < .2:
            faces.append(f)
            continue
        # Each pair of adjoining faces shares both cuts. Keep the grain continuous across them.
        i = next(i for i in range(4) if v[f[i]][2] < .01 and v[f[(i + 1) % 4]][2] < .01)
        a, b, c, d = f[i:] + f[:i]
        for lo, hi in ((a, d), (b, c)):
            if lo in cuts:
                continue
            t = .072 + .024 * math.sin(44 * v[lo][0] + 17 * v[lo][1])
            cuts[lo] = len(v)
            v.extend(v[lo] + h * (v[hi] - v[lo]) for h in (t, t + .067))
            colours.extend([(.47, .17, .025, 0), (.105, tone[1], .015, 0)])
        u, w = cuts[a], cuts[b]
        faces.extend(((a, b, w, u), (u, w, w + 1, u + 1), (u + 1, w + 1, c, d)))
    m.add(v, faces, mat, color=colours, grain=rot[:, 2])


def staves(m, r1, r0, h, n, mat=WORN, hoop=BAMBOO, z=0.0, c=(0, 0), wall=.02, wick=False):
    for i in range(n):
        a = 360 * i / n + m.rng.uniform(-.5, .5)
        w = 2 * math.pi * r1 / n * .985
        t = math.radians(a)
        lean = math.atan2(r1 - r0, h)
        u = np.array([math.cos(t), math.sin(t), 0])
        s = np.array([-math.sin(t), math.cos(t), 0])
        up = np.array([0, 0, 1.0]) * math.cos(lean) + u * math.sin(lean)
        rot = np.stack([s, np.cross(up, s), up], 1)
        hh = h + m.rng.uniform(-.004, .006)
        centre = np.array([c[0], c[1], z + hh / 2]) + u * ((r0 + r1) / 2 - wall / 2)
        size = (w * (r0 + r1) / 2 / r1, wall, hh)
        if wick:
            _bucket_stave(m, centre, size, mat, rot, _rub(m))
        else:
            m.box(centre, size, mat, rot, .003, _rub(m), (0, 0, 1))
    for q in (.2, .78):
        torus(m, (c[0], c[1], z + h * q), r0 + (r1 - r0) * q + .004, .008, hoop, n=22, k=5)
    m.cylinder((c[0], c[1], z + .03), (c[0], c[1], z + .05), r0 - wall * .6, None, 16, mat, color=m.tone)


@prop("Bucket", T, tone=OUT)
def _(m):
    staves(m, .15, .125, .26, 11, wall=.014, wick=True)
    disc(m, (0, 0, .19), .13, "Water")
    for s in (-1, 1):
        m.box((s * .142, 0, .3), (.016, .045, .13), WORN, 0, .004, m.tone)
    # The handle ears extend under the upper hoop and the grip is worn smooth in the middle.
    m.cylinder((-.15, 0, .345), (.15, 0, .345), .012, .012, 7, WORN, color=(.1, .8, 0, 0), rings=4, bulge=.26)
    m.c[-1][:, 1] = .85 - 4 * np.abs(m.v[-1][:, 0])
    for s in (-1, 1):
        m.box((s * .141, 0, .229), (.013, .041, .066), WORN, color=m.tone)
        for z in (.248, .345):
            m.cylinder((s * .146, 0, z), (s * .153, 0, z), .008, .007, 6, WORN, color=(.53, .21, 0, 0))
    # Split cane overlaps at each hoop joint. Narrow bindings hold down the cut ends.
    for z, r, a in ((.052, .134, 3.86), (.2028, .1485, -.73)):
        arc = [(r * math.cos(u), r * math.sin(u), z) for u in np.linspace(a - .31, a + .31, 7)]
        m.sweep([(-.005, -.01), (-.005, .01), (-.01, .009), (-.01, -.008)], arc, BAMBOO, color=(.36, .41, 0, 0))
        for u in (a - .2, a + .2):
            path = [((r + x) * math.cos(u), (r + x) * math.sin(u), z + h)
                    for x, h in ((-.004, .009), (.008, .012), (.012, .006), (.012, -.006), (.007, -.012), (-.004, -.008))]
            m.sweep([(-.004, -.002), (.004, -.002), (.004, .002), (-.004, .002)], path, BAMBOO,
                    up=(math.cos(u), math.sin(u), 0), color=(.15, .55, 0, 0))


@prop("Barrel", T, hull="box", tone=OUT)
def _(m):
    prof = [(.23, 0), (.27, .16), (.285, .34), (.27, .52), (.23, .68)]
    for i in range(16):
        a = 2 * math.pi * i / 16
        w = 2 * math.pi / 16
        pts = [(r * math.cos(a), r * math.sin(a), z) for r, z in prof]
        m.sweep([(-.052, -.008), (.052, -.008), (.05, .009), (-.05, .009)], pts, WORN, color=_rub(m), up=(math.cos(a), math.sin(a), .001), scale=None)
    for z, r in ((.07, .254), (.2, .286), (.48, .286), (.61, .254)):
        torus(m, (0, 0, z), r, .009, BAMBOO, n=24, k=5)
    m.cylinder((0, 0, .02), (0, 0, .655), .22, .22, 16, WORN, color=m.tone)
    m.top(-.14, -.14, .14, .14, .655)


@prop("Weights_Stone", T, tone=OUT)
def _(m):
    """Drilled stone weights with rope eyes, four sizes."""
    for x, r, h in ((-.28, .11, .15), (-.03, .09, .12), (.17, .07, .1), (.32, .05, .075)):
        m.lathe([(.001, 0), (r * .9, 0), (r, h * .15), (r, h * .8), (r * .86, h), (.001, h)], (x, 0, 0), "Stone_Ashlar", 14, m.tone)
        rope(m, smooth([(x - r * .3, 0, h), (x - r * .4, 0, h + r * .7), (x + r * .4, 0, h + r * .7), (x + r * .3, 0, h)], 4), .008, per=3)


# -- cloth and paper goods -----------------------------------------------------------------------------------------------
for _n, _mt in (("Indigo", INDIGO), ("Ochre", OCHRE), ("Flax", FLAX)):
    @prop(f"Bolt_{_n}", T, hull=None)
    def _(m, mt=_mt):
        bolt(m, (0, 0, .062), .72, .062, mt)

    @prop(f"Bolt_Open_{_n}", T, drape=True)
    def _(m, mt=_mt):
        """Unrolled across the counter for a customer, one hem over the front."""
        bolt(m, (0, .12, .066), .62, .066, mt, tail=0)
        g = [[((k / 8 - .5) * .62, y, z + .004 * math.sin(k * 1.1 + y * 20)) for k in range(9)] for y, z in
             ((-.36, -.26), (-.352, -.12), (-.335, -.01), (-.31, .006), (-.2, .008), (-.1, .012), (0, .006), (.1, .004))]
        m.grid(g, mt, IN, .003)


@prop("Bolts_Stack", T)
def _(m):
    for i, (y, z, mt) in enumerate(((-.13, .06, INDIGO), (0, .06, FLAX), (.13, .06, OCHRE), (-.065, .165, FLAX), (.065, .165, INDIGO), (0, .27, OCHRE))):
        bolt(m, (m.rng.uniform(-.02, .02), y, z), .74, .06, mt, tail=.025)


@prop("Bolts_Upright", T)
def _(m):
    """Bolts standing in a slotted trough, six colours of the same three dyes."""
    m.box((0, 0, .1), (1.1, .3, .2), WORN, 0, .008, IN)
    for i, mt in enumerate((INDIGO, FLAX, OCHRE, INDIGO, SAIL, OCHRE, FLAX)):
        x = -.45 + i * .15
        h = m.rng.uniform(.62, .74)
        q = Prop("q")
        q.rng = m.rng
        bolt(q, (0, 0, 0), h, .058, mt, tail=.02)
        m.merge(q, (x, 0, .1 + h / 2), _ry(90 + m.rng.uniform(-3, 3)))


@prop("Cloth_Folded", T)
def _(m):
    folded(m, (0, 0, 0), (.42, .32, .2), (INDIGO, FLAX, OCHRE, FLAX, INDIGO), 6)


@prop("Cloth_Folded_Flax", T)
def _(m):
    folded(m, (0, 0, 0), (.4, .3, .15), FLAX, 5)


@prop("Cloth_Patched", T)
def _(m):
    """The same ochre cloth, mended at the loom: pale squares, needle left in."""
    folded(m, (0, 0, 0), (.46, .34, .09), OCHRE, 2)
    m.box((.05, -.02, .0905), (.16, .13, .004), FLAX, 6, 0, IN)
    for k in range(6):
        for s in (-1, 1):
            m.box((-.02 + .028 * k, -.02 + s * .062 + .003 * k, .0935), (.014, .003, .002), INK, 6, 0, IN)
    m.cylinder((.1, .04, .096), (.15, .06, .1), .0015, .0006, 4, IRON, color=IN)


@prop("Yarn_Rack", T, mount="wall")
def _(m):
    m.beam((-.6, -.02, 0), (.6, -.02, 0), .04, .06, WORN, .006, IN)
    for i, mt in enumerate((INDIGO, OCHRE, FLAX, INDIGO, FLAX, OCHRE)):
        x = -.5 + i * .2
        m.cylinder((x, -.03, 0), (x, -.16, .03), .012, .012, 6, PALE, color=HAND)
        for k in range(3):
            y = -.07 - k * .028
            p = [(x + .055 * math.sin(a) * (1 + .1 * k), y + .008 * math.cos(3 * a), -.19 + .2 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 15)]
            rope(m, p, .015, mt, pitch=.09, per=2, k=5)


@prop("Paper_Stack", T)
def _(m):
    leaves_of_paper(m, (0, 0, 0), .5, .36, 14, t=.006, fan=2.5)
    m.box((.1, .05, .094), (.2, .035, .02), "Stone_Ashlar", 12, .006, HAND)


@prop("Paper_Reams", T, hull="box")
def _(m):
    """Wrapped reams, corner torn on the top one."""
    for i, (x, y, z, a) in enumerate(((-.27, 0, 0, 1), (.27, .01, 0, -2), (-.25, .01, .16, -1), (.27, -.01, .16, 3), (-.02, 0, .32, 5))):
        m.box((x, y, z + .078), (.5, .38, .155), PLAIN, a, .012, IN)
        for q in (-.14, .14):
            m.box(np.array([x, y, z + .078]) + rot_z(a) @ np.array([q, 0, 0]), (.012, .39, .162), CANE, a, 0, IN)


@prop("Paper_Rolls", T, hull="box")
def _(m):
    """Long rolls standing in a tall basket."""
    weave(m, [(.17, 0), (.2, .1), (.2, .4)], 18, 8)
    for i in range(9):
        a, q = i * 2.4, .045 * math.sqrt(i + .2)
        x, y = q * math.cos(a), q * math.sin(a)
        h = m.rng.uniform(.62, .9)
        m.cylinder((x, y, .02), (x * 1.3, y * 1.3, h), .032, .03, 9, m.rng.choice((PLAIN, PLAIN, OCHRE, CINNABAR if i == 3 else PLAIN)), color=IN)


@prop("Paper_Drying", T, mount="hang")
def _(m):
    """Sheets pegged on a line to dry. Origin at the middle of the line."""
    cord(m, smooth([(-1.0, 0, .05), (0, 0, 0), (1.0, 0, .05)], 5), .004)
    for i in range(5):
        x = -.78 + i * .39
        g = [[(x + (k / 5 - .5) * .34, .01 * math.sin(k * 1.3 + i) * (1 - r / 5), -.48 + .096 * r + .03 * (x * x)) for k in range(6)] for r in range(6)]
        m.grid(g, PLAIN, IN, .0015)
        for s in (-.12, .12):
            m.box((x + s, 0, .005 + .03 * x * x), (.012, .016, .05), BAMBOO, 0, .002, IN)


# -- office ---------------------------------------------------------------------------------------------------------------
def _follow_sheet(m, xs, heights):
    """Take the last impression onto its actual piecewise-linear paper, including the curl at the binding."""
    v = m.v[-1]
    v[:, 2] = np.interp(v[:, 0], xs, heights) + .00058


@prop("Ledger_Open", FU)
def _(m):
    """Open account book: curled pages, two columns of marks, brush across the gutter."""
    for s in (-1, 1):
        xs = np.linspace(min(0, s * .19), max(0, s * .19), 7)
        heights = .012 + .022 * np.sin(math.pi * (np.abs(xs) / .19) ** .7) * (1 if s > 0 else .8)
        m.grid([[(x, y, z) for x, z in zip(xs, heights)] for y in np.linspace(-.14, .14, 4)], PLAIN, IN, .008)
        for c in range(6):
            for r in range(m.rng.randint(4, 8)):
                q = (c + .8) / 6.6
                glyph(m, (s * .19 * q, .112 - r * .026, 0), .016)
                _follow_sheet(m, xs, heights)
        # The entries run short of the ruled foot of the left page. Totals are still being entered on the right.
        for y in (.128, -.084, -.116):
            m.grid([[(x, y + v, z + .00048) for x, z in zip(xs, heights)] for v in (0, .0013)], INK, IN)
        for c in range(6 if s < 0 else 2):
            glyph(m, (s * .19 * (c + .8) / 6.6, -.1, 0), .014)
            _follow_sheet(m, xs, heights)
    m.box((0, 0, .004), (.41, .3, .008), INDIGO, 0, .002, IN)
    brush(m, (.05, -.06, .05), (.17, .1, .044))
    for f in (.29, .78):
        x, y, z = .05 + .12 * f, -.06 + .16 * f, .05 - .006 * f
        page = np.interp(x, xs, heights)
        m.cylinder((x, y, page - .003), (x, y, z - .004), .011, .008, 10, BAMBOO, color=HAND)
        for s in (-1, 1):
            u, v = x - s * .0056, y + s * .0042
            m.cylinder((u, v, z - .008), (u, v, z + .001), .003, .0023, 7, BAMBOO, color=HAND)
    m.cylinder((.10, .00667, .0475), (.106, .01467, .0472), .006, .006, 10, INK, color=HAND)


def brush(m, tip, end, r=.005):
    tip, end = np.asarray(tip, float), np.asarray(end, float)
    d = (end - tip) / np.linalg.norm(end - tip)
    m.cylinder(tip + d * .025, end, r, r, 7, BAMBOO, color=HAND)
    m.cylinder(tip + d * .03, tip, r * 1.05, .0006, 7, INK, color=IN)


@prop("Ledger_Stack", FU)
def _(m):
    z = 0
    for i in range(5):
        t = m.rng.uniform(.02, .036)
        book(m, (m.rng.uniform(-.015, .015), m.rng.uniform(-.015, .015), z), .19, .27, t, m.rng.choice((INDIGO, INDIGO, OCHRE, PLAIN)), m.rng.uniform(-9, 9))
        z += t


@prop("Scroll_Pile", FU)
def _(m):
    for i, (x, z) in enumerate(((-.075, .028), (0, .028), (.075, .028), (-.036, .078), (.04, .078))):
        scroll(m, (x, 0, z), .34, .028, PLAIN, 90 + m.rng.uniform(-3, 3), tie=(INDIGO, CINNABAR, OCHRE)[i % 3])


@prop("Scroll_Open", FU)
def _(m):
    """Half-unrolled tally held by two weights."""
    inner = np.linspace(-.26, .3, 12)
    xs = np.r_[-.277, -.266, inner, .307, .315]
    heights = np.r_[.009, .0068, .003 + .002 * np.sin(inner * 20), .004, .01]
    g = [[(x, y, z) for x, z in zip(xs, heights)] for y in (-.13, 0, .13)]
    m.grid(g, PLAIN, IN, .002)
    scroll(m, (-.29, 0, .024), .27, .024, PLAIN, 90)
    scroll(m, (.32, 0, .016), .27, .014, PLAIN, 90)
    for i in range(9):
        for k in range(m.rng.randint(3, 6)):
            glyph(m, (-.181 + i * .048, .094 - k * .034, 0.), .018)
            _follow_sheet(m, xs, heights)
    _impression(m, (.22, -.08, 0.), .044, 4)
    _follow_sheet(m, xs, heights)
    for y in (-.113, .113):
        m.grid([[(x, y + v, z + .00048) for x, z in zip(xs[2:-2], heights[2:-2])] for v in (0, .0016)], INK, IN)
    for x in (-.24, .27):
        z = np.interp(x * .92, xs, heights)
        m.box((x * .92, .09, z + .0095), (.03, .06, .02), "Stone_Ashlar", 8, .005, HAND)
        m.box((x * .92, .09, z + .02), (.012, .04, .005), DARK, 8, .002, HAND)


@prop("Scroll_Jar", FU)
def _(m):
    pot(m, [(.1, 0), (.135, .05), (.14, .2), (.12, .34), (.135, .37)], mat=CELADON, t=.008, n=18)
    for i in range(7):
        a, q = i * 2.4, .03 * math.sqrt(i)
        x, y = q * math.cos(a), q * math.sin(a)
        scr = (x * 2.0, y * 2.0, m.rng.uniform(.5, .68))
        m.cylinder((x, y, .02), scr, .024, .024, 8, PLAIN, color=IN)
        m.cylinder(scr, np.array(scr) + (x * .1, y * .1, .03), .012, .014, 7, DARK, color=HAND)


@prop("Writing_Set", FU)
def _(m):
    """Inkstone wet on one side, ink stick, brush rest with three brushes, water dropper."""
    m.box((0, 0, .014), (.13, .19, .028), INK, 0, .008, (.1, .5, 0, 1))
    m.box((0, -.015, .0288), (.09, .12, .002), "Stone_Ashlar", 0, 0, HAND)
    m.box((.045, .06, .034), (.02, .085, .012), INK, 24, .003, IN)
    relief(m, [(.12, .0), (.14, .05), (.16, .025), (.185, .06), (.21, .025), (.23, .05), (.25, 0)], [(.12 + .13 * i / 6, 0) for i in range(7)], .03, .025, CELADON)
    for i, x in enumerate((.15, .185, .222)):
        brush(m, (x, -.12, .035), (x + .008 * (i - 1), .13, .037))
    pot(m, [(.02, 0), (.036, .015), (.034, .035), (.014, .046), (.015, .05)], (-.12, .05, 0), CELADON, .003, 12, 3)


@prop("Brush_Rack", FU)
def _(m):
    """Desk gallows for hanging brushes, eight sizes."""
    m.box((0, 0, .012), (.4, .11, .024), DARK, 0, .006, IN)
    for s in (-1, 1):
        m.beam((s * .18, 0, .02), (s * .18, 0, .34), .016, .016, DARK, .003, IN, up=(0, 1, 0))
    m.beam((-.22, 0, .345), (.22, 0, .345), .018, .022, DARK, .005, HAND)
    for i in range(8):
        x, L, r = -.15 + i * .043, .15 + .012 * ((i * 5) % 7), .0045 + .0012 * ((i * 3) % 4)
        cord(m, [(x, 0, .335), (x, 0, .315)], .0012, ROPE, 3)
        m.cylinder((x, 0, .315), (x, 0, .315 - L), r, r, 7, BAMBOO if i % 3 else DARK, color=HAND)
        m.cylinder((x, 0, .315 - L), (x, 0, .272 - L), r * 1.3, .0008, 7, FLAX if i % 2 else INK, color=IN)


@prop("Brush_Bundles", T)
def _(m):
    """Finished brushes tied in tens, tips up in clay cups."""
    for x, r, mt in ((-.14, .055, BROWN), (.02, .065, CELADON), (.18, .05, BROWN)):
        pot(m, [(r * .8, 0), (r, .02), (r * .95, .1), (r, .11)], (x, 0, 0), mt, .005, 14, 3)
        for i in range(12):
            a, q = i * 2.4, .013 * math.sqrt(i)
            o = np.array([x + q * math.cos(a), q * math.sin(a), .01])
            e = np.array([x + 1.9 * q * math.cos(a), 1.9 * q * math.sin(a), m.rng.uniform(.22, .27)])
            m.cylinder(o, e, .004, .004, 5, BAMBOO, color=IN, caps=False)
            m.cylinder(e, e + (0, 0, .035), .0055, .0006, 5, FLAX, color=IN)


@prop("Seal_Set", FU)
def _(m):
    """Carved seals, vermilion paste and a test print."""
    m.box((0, .02, .015), (.3, .16, .03), DARK, 0, .006, IN)
    for i, (x, h, s) in enumerate(((-.1, .07, .03), (-.05, .05, .024), (.0, .085, .034), (.055, .06, .026))):
        m.box((x, .03, .03 + h / 2), (s, s, h), "Stone_Pale" if i % 2 else CELADON, 10 * i, .003, HAND)
        blob(m, (x, .03, .03 + h + .008), s * .42, "Stone_Pale" if i % 2 else CELADON, 6)
    m.lathe([(.001, .03), (.03, .03), (.036, .045), (.034, .05)], (.11, .02, 0), CELADON, 12, IN)
    disc(m, (.11, .02, .046), .03, CINNABAR)
    leaves_of_paper(m, (.0, -.16, 0), .24, .15, 3)
    _impression(m, (-.04, -.16, .00796), .033, dry=True)
    _impression(m, (.03, -.15, .00796), .033, 7)
    for y in (-.008, .07):
        m.box((-.027, y, .039), (.214, .011, .023), DARK, 0, .003, HAND)
    for x in (-.127, -.075, -.026, .029, .077):
        m.box((x, .03, .037), (.009, .071, .018), DARK, 0, .003, IN)
    for i, (x, h, s) in enumerate(((-.1, .07, .03), (-.05, .05, .024), (0., .085, .034), (.055, .06, .026))):
        stone = "Stone_Pale" if i % 2 else CELADON
        m.box((x, .03, .029 + h), (s + .002, s + .002, .007), stone, 10 * i, .002, HAND)
        m.box((x, .03, .023 + h), (s + .001, s + .001, .003), DARK, 10 * i, .001, HAND)
    # A trace of wet paste transferred to the rest.
    m.box((.047, -.008, .0513), (.013, .005, .0018), CINNABAR, 11, 0, IN)


@prop("Tallies_Wall", FU, mount="wall")
def _(m):
    """Bamboo tallies on pegs, one row turned to show the released side."""
    planks(m, (0, -.012, -.35), (1.3, .02, .78), 1, "x", DARK)
    for r in range(3):
        for i in range(12):
            if m.rng.random() < .13:
                continue
            x, z = -.57 + i * .104, -.04 - r * .25
            m.cylinder((x, -.02, z), (x, -.05, z + .006), .004, .004, 5, IRON, color=IN)
            m.box((x, -.032, z - .09), (.034, .008, .18), BAMBOO if r != 1 else OCHRE, _ry(m.rng.uniform(-4, 4)), .002, (.1, .6, 0, 1))
            for k in range(3):
                m.box((x, -.0367, z - .06 - .03 * k), (.018, .001, .012), INK, 0, 0, IN)


@prop("Tally_Bundle", FU)
def _(m):
    """Fourteen split slips, packed tightly at the two ties and fanned at the cut ends."""
    extent = [.013 * math.sqrt(i) * math.cos(i * 2.4) * 1.3 for i in range(14)]
    # Keep the cut ends in their original positions. Sorting across the four rows
    # lets them fan out from the bindings without crossing neighbouring slips.
    packed = sorted(((j - (count - 1) / 2) * .021, .0365 + (row - 1.5) * .015)
                    for row, count in enumerate((3, 4, 4, 3)) for j in range(count))
    slots = dict(zip(sorted(extent), packed))
    section = ((-.008, -.0075), (.008, -.0075), (.01, -.0055), (.01, .0055),
               (.008, .0075), (-.008, .0075), (-.01, .0055), (-.01, -.0055))
    n = len(section)
    for tip in extent:
        x, z = slots[tip]
        y = m.rng.uniform(-.01, .01)
        v, f = [], [tuple(reversed(range(n)))]
        for k, (xx, yy) in enumerate(((tip, y - .12), (x, -.061), (x, .061), (tip, y + .12))):
            v.extend((xx + a, yy, z + b) for a, b in section)
            if k:
                for a in range(n):
                    u, w = n * k + a, n * k + (a + 1) % n
                    f.append((u - n, w - n, w, u))
        f.append(tuple(range(3 * n, 4 * n)))
        m.add(v, f, BAMBOO, color=HAND, grain=(0, 1, 0))
    for count, x in enumerate((-.021, 0, .021), 1):
        for tick in range(count):
            m.box((x, .041 - tick * .006, .0665), (.014, .002, .0015), BAMBOO, 4, 0, (.75, .03, 0, 1))
    for y in (-.06, .06):
        torus(m, (0, y, .034), .05, .005, OCHRE, axis="y", n=12, k=4)
    m.box((.02, -.06, .076), (.022, .019, .016), OCHRE, 15, .003, HAND)
    cord(m, [(.023, -.06, .081), (.041, -.073, .079), (.055, -.082, .064), (.057, -.091, .041)], .004, OCHRE)


@prop("Abacus", FU)
def _(m):
    w, d = .42, .19
    for s in (-1, 1):
        m.box((0, s * d / 2, .017), (w, .016, .034), DARK, 0, .003, HAND)
        m.box((s * w / 2, 0, .017), (.016, d + .016, .034), DARK, 0, .003, HAND)
    m.box((0, .035, .017), (w, .01, .028), DARK, 0, .002, IN)
    for i in range(11):
        x = -w / 2 + .035 + i * .035
        m.cylinder((x, -d / 2, .018), (x, d / 2, .018), .002, .002, 4, BAMBOO, caps=False, color=IN)
        up, lo = m.rng.randint(0, 2), m.rng.randint(0, 5)
        for k in range(2):
            y = .052 + .013 * k + (.012 if k >= up else 0)
            torus(m, (x, y, .018), .008, .0055, WORN, axis="y", n=7, k=4)
        for k in range(5):
            y = -.082 + .0125 * k + (.04 if k >= lo else 0)
            torus(m, (x, y, .018), .008, .0055, WORN, axis="y", n=7, k=4)


@prop("Letters_Tied", FU)
def _(m):
    leaves_of_paper(m, (0, 0, 0), .13, .26, 8, t=.004, fan=3)
    m.box((0, 0, .017), (.016, .266, .036), OCHRE, 0, 0, IN)
    m.box((0, 0, .017), (.138, .014, .036), OCHRE, 0, 0, IN)
    m.lathe([(.016, 0), (.014, .005), (.001, .006)], (0, 0, .035), CINNABAR, 8, IN)


@prop("Satchel", FU)
def _(m):
    """Courier's oiled satchel slumped with the strap coiled on top."""
    v = [[(x * (1 - .1 * abs(z - .5)), y * (1.1 - .55 * z), .3 * z + .012 * math.sin(x * 25)) for x in np.linspace(-.2, .2, 7)] for y, z in ((-.09, 0), (-.105, .3), (-.09, .7), (0, .98), (.09, .7), (.1, .3), (.09, 0))]
    m.grid(v, SAIL, HAND, .006)
    for s in (-1, 1):
        m.box((s * .185, 0, .13), (.012, .15, .25), SAIL, 0, .005, HAND)
    m.grid([[(x, -.112 - .012 * q + .02 * (q > .8), .3 - .2 * q) for x in np.linspace(-.19, .19, 7)] for q in (1.0, .8, .5, .2, 0)], SAIL, (.2, .6, 0, 1), .006)
    m.box((0, -.128, .125), (.03, .012, .045), BRONZE, 0, .003, HAND)
    m.sweep([(-.018, -.003), (.018, -.003), (.018, .003), (-.018, .003)], smooth([(-.19, 0, .22), (-.23, -.02, .3), (-.05, .02, .325), (.1, -.02, .325), (.22, 0, .24), (.27, -.03, .1), (.27, -.08, .012), (.2, -.17, .006)], 5), DARK, color=HAND)


@prop("Parcel_Sealed", FU)
def _(m):
    m.box((0, 0, .07), (.34, .24, .14), FLAX, 0, .014, IN)
    for c, s in (((0, 0, .07), (.012, .252, .152)), ((0, 0, .07), (.352, .012, .152))):
        m.box(c, s, ROPE, 0, 0, IN)
    m.lathe([(.022, 0), (.02, .008), (.001, .01)], (0, 0, .146), CINNABAR, 9, IN)
    m.box((.09, -.121, .08), (.09, .002, .05), PLAIN, 0, 0, IN)


# -- fine ceramics ----------------------------------------------------------------------------------------------------------
def bowl(m, c, r=.07, h=.05, mat=CELADON, n=14):
    pot(m, [(r * .42, 0), (r * .5, h * .1), (r * .85, h * .55), (r, h)], c, mat, .0035, n, 3)


@prop("Bowls_Stack", T)
def _(m):
    for x, k, r in ((-.17, 6, .075), (.02, 4, .085), (.2, 7, .062)):
        for i in range(k):
            bowl(m, (x + m.rng.uniform(-.002, .002), m.rng.uniform(-.002, .002), i * .019), r, .052, n=10)


@prop("Plates_Stack", T)
def _(m):
    for x, k in ((-.13, 8), (.14, 5)):
        for i in range(k):
            m.lathe([(.05, 0), (.06, .004), (.105, .016), (.125, .024), (.122, .028), (.1, .02), (.001, .01)], (x + m.rng.uniform(-.003, .003), 0, i * .011), CELADON, 16, IN)


@prop("Plate_Stand", T)
def _(m):
    """Charger on a cut stand, turned to the street."""
    r = _rx(76)
    q = Prop("q")
    q.rng = m.rng
    q.lathe([(.08, 0), (.09, .006), (.18, .024), (.215, .036), (.21, .042), (.17, .03), (.001, .016)], (0, 0, 0), CELADON, 24, IN)
    for i in range(6):
        a = 2 * math.pi * i / 6
        q.sweep([(-.007, 0), (.007, 0), (0, .003)], smooth([(.06 * math.cos(a), .06 * math.sin(a), .0185), (.12 * math.cos(a + .25), .12 * math.sin(a + .25), .025), (.17 * math.cos(a), .17 * math.sin(a), .032)], 3), INDIGO, color=IN)
    m.merge(q, (0, .02, .225), r)
    for s in (-1, 1):
        m.sweep([(-.008, -.008), (.008, -.008), (.008, .008), (-.008, .008)], smooth([(s * .08, -.09, .03), (s * .08, -.07, .012), (s * .08, .06, .012), (s * .08, .09, .2)], 3), DARK, color=IN)
    m.beam((-.09, .02, .012), (.09, .02, .012), .014, .014, DARK, .002, IN)


@prop("Vase_Tall", T)
def _(m):
    pot(m, [(.07, 0), (.075, .02), (.13, .22), (.12, .33), (.05, .42), (.045, .48), (.075, .53)], mat=CELADON, t=.006, n=20)


@prop("Vase_Bottle", T)
def _(m):
    pot(m, [(.055, 0), (.09, .05), (.1, .11), (.05, .19), (.022, .25), (.02, .33), (.028, .345)], mat=CELADON, t=.005, n=18, glaze=(INDIGO, .28))


@prop("Porcelain_Mixed", T)
def _(m):
    """Shelf run of ewers, cups and a lidded box."""
    pot(m, [(.04, 0), (.065, .04), (.06, .1), (.025, .14), (.03, .165)], (-.38, 0, 0), CELADON, .004, 14, 3)
    for i in range(3):
        bowl(m, (-.23 + .012 * i, 0, .022 * i), .062, .05, n=12)
    pot(m, [(.05, 0), (.07, .03), (.07, .07), (.066, .075)], (-.06, 0, 0), CELADON, .004, 14, 3)
    m.lathe([(.071, .075), (.07, .095), (.03, .11), (.008, .112), (.01, .125), (.001, .127)], (-.06, 0, 0), CELADON, 14, IN)
    pot(m, [(.03, 0), (.05, .06), (.044, .13), (.016, .18), (.022, .215)], (.1, .01, 0), INDIGO, .004, 14, 3)
    for i in range(4):
        bowl(m, (.25 + .085 * (i % 2), -.04 + .075 * (i // 2), 0), .035, .035, n=10)


@prop("Tea_Set", FU)
def _(m):
    """Pot, four cups, one turned mouth down, on a slatted tray with a wet ring."""
    m.box((0, 0, .008), (.42, .28, .016), DARK, 0, .005, HAND)
    for i in range(8):
        m.box((-.17 + i * .0485, 0, .021), (.036, .25, .01), BAMBOO, 0, .002, HAND)
    for s in (-1, 1):
        m.box((s * .205, 0, .024), (.012, .28, .02), DARK, 0, .003, HAND)
        m.box((0, s * .131, .024), (.4, .012, .019), DARK, 0, .002, HAND)
    # The fourth cup has been moved and inverted. Its ring breaks at the gap between the two slats.
    for turn in (0, math.pi):
        m.grid([[(.14525 + r * math.cos(a), -.021 + r * math.sin(a), .0266)
                 for a in np.linspace(turn - 1.18, turn + 1.18, 10)]
                for r in (.0335, .029)], BAMBOO, (.85, .56, 0, 1))
    teapot(m, (-.08, .03, .026))
    for i, (x, y) in enumerate(((.06, .07), (.15, .055), (.07, -.05), (.155, -.086))):
        if i == 3:
            m.lathe([(.034, 0), (.03, .022), (.014, .036), (.013, .042), (.001, .042)], (x, y, .026), CELADON, 11, IN)
        else:
            bowl(m, (x, y, .026), .034, .04, n=11)
            disc(m, (x, y, .057), .029, "Ceramic_Brown", n=9)


def teapot(m, c, s=1.0, mat=BROWN):
    c = np.asarray(c, float)
    pot(m, [(.04 * s, 0), (.066 * s, .02 * s), (.07 * s, .055 * s), (.045 * s, .088 * s), (.036 * s, .092 * s)], c, mat, .004, 16, 3)
    m.lathe([(.04 * s, .09 * s), (.036 * s, .1 * s), (.012 * s, .107 * s), (.008 * s, .112 * s), (.013 * s, .122 * s), (.001, .126 * s)], c, mat, 12, HAND)
    # A drawn spout, pinched at the bend and turning back down inside the lip.
    neck = [(.058, .04, .015, .18), (.079, .047, .012, .56), (.093, .063, .009, .93),
            (.105, .08, .007, .85), (.117, .089, .0075, .39), (.121, .09, .008, .21),
            (.121, .09, .005, .21), (.117, .089, .0045, .39), (.105, .08, .004, .85),
            (.093, .063, .006, .93), (.079, .047, .008, .56), (.058, .04, .011, .18)]
    v, f = [], []
    for i, (x, z, r, tilt) in enumerate(neck):
        for j in range(10):
            a = j * math.pi / 5
            v.append((x - r * math.sin(a) * math.sin(tilt), r * math.cos(a), z + r * math.sin(a) * math.cos(tilt)))
            if i:
                p, q = i * 10 + j, i * 10 + (j + 1) % 10
                f.append((p - 10, q - 10, q, p))
    m.add(c + np.asarray(v) * s, f, mat, color=m.tone)
    torus(m, c + np.array([-.072, 0, .055]) * s, .028 * s, .0055 * s, mat, axis="y", n=10, k=5, arc=.62, start=1.2)


@prop("Cups_Two", FU)
def _(m):
    """Two cups pushed apart, one still half full."""
    bowl(m, (-.09, .02, 0), .036, .042, n=12)
    bowl(m, (.1, -.03, 0), .036, .042, n=12)
    disc(m, (.1, -.03, .024), .027, BROWN, n=10)


@prop("Kettle", FU)
def _(m):
    pot(m, [(.08, 0), (.115, .03), (.12, .09), (.07, .15), (.05, .155)], mat=IRON, t=.005, n=16, per=3, col=(.6, .2, 0, 1))
    m.lathe([(.054, .154), (.05, .168), (.012, .176), (.014, .192), (.001, .196)], (0, 0, 0), IRON, 12, IN)
    m.cylinder((.1, 0, .09), (.18, 0, .16), .02, .01, 8, IRON, color=IN)
    m.sweep([(-.006, -.008), (.006, -.008), (.006, .008), (-.006, .008)], smooth([(-.06, 0, .15), (-.075, 0, .24), (0, 0, .285), (.075, 0, .24), (.06, 0, .15)], 4), IRON, color=HAND)


# -- shelf runs. Each is about 0.4 to 0.8 m long so that two shelves in one street never repeat the same line. -----------------
@prop("Jars_Squat", T)
def _(m):
    """Four squat ointment jars, one lid off."""
    for i, (x, r) in enumerate(((-.27, .085), (-.08, .075), (.1, .09), (.29, .07))):
        h = r * 1.35
        pot(m, [(r * .7, 0), (r, h * .35), (r * .95, h * .75), (r * .72, h)], (x, m.rng.uniform(-.015, .015), 0), BROWN if i != 2 else CELADON, .005, 13, 3)
        if i != 1:
            m.lathe([(r * .8, h), (r * .82, h + .014), (r * .2, h + .026), (r * .16, h + .045), (.001, h + .046)], (x, 0, 0), BROWN if i != 2 else CELADON, 13, IN)
        m.box((x, -r - .001, h * .45), (.05, .003, .055), PLAIN, 0, 0, IN)


@prop("Boxes_Shelf", T)
def _(m):
    """Small wooden boxes with paper end labels, stacked by whoever was in a hurry."""
    for x, y, z, w, h in ((-.24, 0, 0, .2, .1), (-.24, .01, .1, .19, .09), (0, -.01, 0, .22, .13), (.02, .0, .13, .16, .07), (.25, .01, 0, .19, .1)):
        a = m.rng.uniform(-6, 6)
        m.box((x, y, z + h / 2 - .008), (w, .2, h - .018), WORN, a, .003, _rub(m))
        m.box((x, y, z + h - .009), (w + .006, .206, .016), m.rng.choice((WORN, DARK, PALE)), a, .003, HAND)
        m.box(np.array([x, y, z + h * .42]) + rot_z(a) @ np.array([0, -.102, 0]), (w * .5, .003, h * .45), m.rng.choice((PLAIN, PLAIN, OCHRE)), a, 0, IN)


@prop("Baskets_Shelf", T)
def _(m):
    for x, r, h in ((-.2, .1, .13), (.03, .09, .16), (.24, .085, .11)):
        weave(m, [(r * .8, 0), (r, h * .4), (r * .97, h)], 14, 5, c=(x, 0, 0), rim=.006, amp=.004, thick=.004)
        m.lathe([(r * .98, h + .004), (r * .5, h + .028), (.012, h + .034), (.001, h + .034)], (x, 0, 0), CANE, 14, IN)


@prop("Bundles_Shelf", T)
def _(m):
    """Paper-wrapped bundles, tied, one opened and folded shut again."""
    for i, (x, w, h) in enumerate(((-.26, .2, .1), (-.02, .24, .13), (.24, .2, .08))):
        a = m.rng.uniform(-7, 7)
        m.box((x, 0, h / 2), (w, .2, h), PLAIN if i != 1 else FLAX, a, .012, IN)
        for q in (0, 90):
            m.box((x, 0, h / 2), (.006, .208 if q == 0 else w + .008, h + .006), ROPE, a + q, 0, IN)
    m.box((.24, -.01, .092), (.16, .12, .02), PLAIN, 12, .006, IN)


@prop("Bottles_Shelf", T)
def _(m):
    x = -.3
    ends = Prop("Bottle_Ties")
    for i in range(6):
        h, r = m.rng.uniform(.18, .29), m.rng.uniform(.035, .05)
        x += r
        y = m.rng.uniform(-.03, .03)
        pot(m, [(r * .8, 0), (r, h * .12), (r * .95, h * .5), (r * .35, h * .72), (r * .3, h * .95), (r * .42, h)],
            (x, y, 0), (CELADON, BROWN, BROWN)[i % 3], .004, 11, 3)
        if i % 2 == 0:
            cloth = OCHRE if i == 2 else FLAX
            fold = m.rng.uniform(.004, .01)
            m.lathe([(r * .25, h - .009), (r * .35, h), (r * .5, h + .003), (r * .44, h + fold),
                     (r * .34, h + .016), (r * .18, h + .02), (.001, h + .02)], (x, y, 0), cloth, 12, IN)
            torus(ends, (x, y, h - .012), .36 * r, .0028, cloth, n=12, k=4)
            ends.beam((x, y - .34 * r, h - .012), (x + .008, y - .49 * r, h - .042), .008, .003, cloth, color=IN, up=(0, 1, 0))
        x += r + m.rng.uniform(.01, .03)
    m.merge(ends)


@prop("Bolts_Shelf", T)
def _(m):
    """Short bolts end-on, so the spirals face the shop."""
    for i, (x, z, mt) in enumerate(((-.21, .05, INDIGO), (-.105, .05, FLAX), (0, .05, OCHRE), (.105, .05, INDIGO), (-.155, .14, FLAX), (-.05, .14, INDIGO), (.21, .05, FLAX))):
        bolt(m, (x, 0, z), .3, .05, mt, axis="y", tail=.02)
