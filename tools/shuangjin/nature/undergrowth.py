"""Small growth: grass, ferns, creeper, reeds, kitchen beds, pots, moss, joint weeds, litter and tidal weed."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.nature import atlas as A, paving
from tools.shuangjin.nature.geo import Flora, fbm3, noise3, p2, smooth, unit


def _scatter(rng, n, rx, ry, power=.6):
    a, r = rng.random(n) * 6.28, rng.random(n) ** power
    return np.stack([np.cos(a) * r * rx, np.sin(a) * r * ry, 0 * a], 1)


def _gather(P, crowns):
    """Draw neighbouring shoots into small stands, leaving a few strays in the gaps."""
    d = np.linalg.norm(P[:, None] - crowns[None], axis=2)
    reach = .16 + .42 * smooth(-.42, .48, noise3(P * 3.1, 17))
    return P + (crowns[d.argmin(1)] - P) * reach[:, None]


def _bank(P):
    """Pull the outer roots into a convex bank. The upper shoots still reach out over its lip."""
    edge = np.minimum(1., np.linalg.norm(P[:, :2] / [1.15, 1.0], axis=1))
    # A longer pull lays the shoots of a wide patch over and leaves the ground between its tufts bare.
    pull = np.minimum(.46 * edge, .08 / np.maximum(np.linalg.norm(P[:, :2], axis=1), 1e-6))
    return np.column_stack([-pull[:, None] * P[:, :2], -.03 - .32 * edge ** 1.35])


def tufts(m, P, cells, mat, size, *, lean=.35, bend=.25, scale=(.7, 1.2), rows=2, fold=0.0, age=(.2, .8), wind=1.0,
          out=None, joint=False, bank=False, margin=None, taper=.86, sink=0., root=0., foot=1.):
    """Upright cards rooted at P, leaning away from the clump, with vertical-biased normals."""
    rng, n = m.np, len(P)
    yaw = np.zeros(n) if joint else rng.random(n) * 6.28
    side = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
    away = unit(P * np.array([1, 1, 0]) + rng.normal(size=(n, 3)) * np.array([.4, .4, 0])) if out is None else out
    axis = unit(np.array([0, 0, 1.0]) + away * (lean * rng.uniform(.3, 1.3, n))[:, None])
    sz = np.tile(np.asarray(size, float), (n, 1)) * rng.uniform(*scale, (n, 1))
    R = np.array(cells)[rng.integers(0, len(cells), n)]
    vigour = smooth(-.43, .43, noise3(P * 2.7, 42))
    g = .58 * rng.uniform(*age, n) + .42 * (age[1] + (age[0] - age[1]) * vigour)
    sz *= np.stack([.94 + .14 * vigour, .94 + .20 * vigour], 1)
    c0 = np.stack([0 * g, g, .27 + .15 * vigour, 0 * g], 1)
    c1 = np.stack([wind * np.minimum(1, .35 + .72 * sz[:, 1] / size[1]), g, 0 * g, 0 * g], 1)
    N = unit(away * .42 + np.array([0, 0, 1.0]))
    bow = bend * (rng.uniform(.35, 1.05, n) + .47 * g)
    if margin is not None:
        shoot = axis * sz[:, 1:] + margin * sz[:, 1:] * .10
        axis = unit(shoot)
        length = np.linalg.norm(shoot, axis=1)
        bow *= sz[:, 1] / length
        sz[:, 1] = length
    # Central fans can spread at the soil. Taper the lower, buried section of the outlying ones.
    root_width = .06 if joint else foot
    if bank and not fold:
        root_width = 1 - taper * smooth(.18, .62, np.linalg.norm(P[:, :2], axis=1))[:, None]
    # Cut away the empty corners of the atlas without moving the stem or stretching the image.
    trim = None
    if mat == "Grass_Blade" and rows == 2:
        if cells == A.GRASS["short"]:
            trim = (1., 1., .82)
        elif cells == A.GRASS["seed"]:
            trim = (.18, .24, .52)
        elif cells == A.GRASS["weed"]:
            trim = (1., 1., .24)
    offset = _bank(P) if bank else np.tile([0, 0, -root], (n, 1)) if root else 0.
    base = P - [0, 0, .02]
    if sink:                 # lower a share of the bank with the whole card, or falling ground shows it stretched into a reed
        drop = offset[:, 2:] * sink * [0, 0, 1]
        base, offset = base + drop, offset - drop
    m.cards(base, axis, side, sz, R, mat, c0, c1, bend=bow, rows=rows, fold=fold,
            normals=N, nblend=.82, flip=False, rooted=True, camber=.18, root_offset=offset,
            root_width=root_width, trim=trim)


def blades(m, P, h, w, rect, mat, wind=1.0, segs=3, lean=.5, root_width=1.0, bank=False):
    """True single blades, tapering and arched, for anything the player stands over."""
    rng, n = m.np, len(P)
    yaw = rng.random(n) * 6.28
    d = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
    s = np.stack([-np.sin(yaw), np.cos(yaw), 0 * yaw], 1)
    if bank:
        root_width = .45
    H = h * rng.uniform(.5, 1.25, n)
    R = np.array(rect)[rng.integers(0, len(rect), n)]
    age = rng.random(n)
    arch = lean * rng.uniform(.3, 1.4, n) * (.72 + .37 * age)
    flick = np.sin(yaw * 3 + age * 5)
    flex = wind * np.minimum(1, .22 + .86 * H / h)
    V, C, U, N = [], [], [], []
    for k in range(segs + 1):
        t = k / segs
        c = P + d * (H * arch * (.16 * t + .84 * t ** 2.2))[:, None] + s * (H * .07 * flick * t ** 2)[:, None]
        c[:, 2] += H * (t - (.23 + .23 * age) * arch * t ** 2.7)
        if bank and k == 0:
            c += _bank(P)
        twist = (flick * .86 * t ** 1.6)[:, None]
        edge = s * np.cos(twist) - d * np.sin(twist)
        ww = w * (1.0 + .17 * flick) * (1 - .85 * t ** 1.6) * (root_width if k == 0 else 1)
        span = 1 - .76 * t ** 1.2 if mat == "Grass_Blade" else 1
        for q in (-.5 * span, .5 * span):
            V.append(c + edge * (q * ww)[:, None])
            C.append(np.stack([flex * t, age, (.31 + .11 * age) * (1 - t), 0 * age], 1))
            U.append(np.stack([R[:, 0] + (R[:, 2] - R[:, 0]) * (q + .5), R[:, 1] + (R[:, 3] - R[:, 1]) * t], 1))
            N.append(unit(d * (.26 + t * .32) + edge * (q * .22) + np.array([0, 0, 1.0])))
    V, C, U, N = (np.stack(a, 1) for a in (V, C, U, N))
    k = V.shape[1]
    loc = np.array([(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(segs)])
    q = (np.arange(n)[:, None, None] * k + loc[None]).reshape(-1, 4)
    m.raw(V.reshape(-1, 3), q, mat, U[:, loc].reshape(-1, 4, 2), C.reshape(-1, 4), N.reshape(-1, 3))


def shoots(m, P, d, h, w, *, lean, droop, age, segs=4, depth=.05):
    """Slender blades for the open ground, each one a continuous arch from a root of its own.

    P (n, 3) where a blade leaves the soil, d (n, 3) the way it leans, h (n,) length, w (n,) width at the base. lean is the
    angle at the soil and droop what the tip adds to it, both in radians. The root goes straight down by depth, so on falling
    ground the blade grows out of the bank and never hangs over it, and it keeps its whole length above the soil."""
    n = len(P)
    R = np.array(A.GRASS["blade"])[m.np.integers(0, 4, n)]
    side = np.stack([-d[:, 1], d[:, 0], 0 * d[:, 0]], 1)
    sweep, twist = m.np.normal(size=n) * .16, m.np.uniform(-.9, .9, n)
    # Follow the turning angle along the blade in fine steps. A few straight rows of a parabola looked folded.
    fine = np.linspace(0, 1, 25)
    mid = (fine[1:] + fine[:-1]) / 2
    turn = lean[:, None] + droop[:, None] * mid ** 1.5
    out = np.concatenate([np.zeros((n, 1)), np.cumsum(np.sin(turn), 1)], 1) / 24
    up = np.concatenate([np.zeros((n, 1)), np.cumsum(np.cos(turn), 1)], 1) / 24
    knots = np.linspace(0, 1, segs + 1) ** .86
    # The wind weight is squared in the shader. Held in proportion to height, it bends the blade like a rod fixed in the ground.
    flex = np.sqrt(np.minimum(1, h / FULL_SWAY))
    V, C, U, N = [], [], [], []
    for t in knots:
        a = lean + droop * t ** 1.5
        at = lambda q: np.array([np.interp(t, fine, row) for row in q])  # noqa: E731
        c = P + d * (h * at(out))[:, None] + side * (h * sweep * t ** 2)[:, None]
        c[:, 2] += h * at(up) - (depth if t == 0 else 0)
        edge = side * np.cos(twist * t)[:, None] + d * np.sin(twist * t)[:, None]
        half = .5 * w * (1 - .80 * t ** 2.2)
        span = .5 * (1 - .76 * t ** 1.2)                     # the blade in the sheet narrows too
        face = d * -np.cos(a)[:, None] + np.array([0, 0, 1.0]) * np.sin(a)[:, None]
        for q in (-1, 1):
            V.append(c + edge * (q * half)[:, None])
            C.append(np.stack([flex * t, age, (.31 + .11 * age) * (1 - t), 0 * age], 1))
            U.append(np.stack([R[:, 0] + (R[:, 2] - R[:, 0]) * (.5 + q * span), R[:, 1] + (R[:, 3] - R[:, 1]) * t], 1))
            N.append(unit(face * .34 + edge * (q * .12) + np.array([0, 0, 1.0])))
    V, C, U, N = (np.stack(a, 1) for a in (V, C, U, N))
    loc = np.array([(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(segs)])
    q = (np.arange(n)[:, None, None] * V.shape[1] + loc[None]).reshape(-1, 4)
    m.raw(V.reshape(-1, 3), q, "Grass_Blade", U[:, loc].reshape(-1, 4, 2), C.reshape(-1, 4), N.reshape(-1, 3))


def _drop(P):
    """How far below its own level a root reaches. The placed clumps already sit 3 cm deep, and 1.2 m out the ground falls 7 cm
    lower than that for nine in ten of them, 4 cm at .9 m. Any deeper and the card shows as a stalk with a tuft on top."""
    return .02 + .085 * np.hypot(P[..., 0], P[..., 1]) ** 1.3


FULL_SWAY = .70             # blades this long, in metres, carry the whole SwayCm of their material


def sward(m, rx, ry, h, crowns, each, *, width, fans=0, cells=None, fan=(.3, .3), seeds=0, reach=1.35, power=.62, gap=None, fade=.62):
    """Tillers in small stands. They thin out, shorten and lie lower towards a ragged margin that has no line to it.

    rx, ry is the body of the clump, reach how far its last seedlings stray, in bodies. fans is about how many cards of fine
    leaf fill it: three or four to a strong tussock at the heart, one small one to a seedling at the edge. fade is how much
    of its vigour a plant loses on the way out."""
    rng = m.np
    a, r = rng.random(crowns) * 2 * math.pi, rng.random(crowns) ** power
    # The outline has its own bays and tongues, or every clump would end on the same oval.
    tongue = 1 + .30 * noise3(p2(np.cos(a) * 1.3, np.sin(a) * 1.3, 3.7 * h), 17) + .16 * rng.normal(size=crowns)
    r = r * np.clip(tongue, .55, 1.3)
    stray = rng.random(crowns) < .36
    r = np.where(stray, rng.uniform(.8, reach, crowns), np.minimum(r, 1.08))
    K = np.stack([np.cos(a) * r * rx, np.sin(a) * r * ry, 0 * a], 1)
    if gap is not None:                                       # bare places inside a wide patch
        keep = noise3(K * gap + 4, 5) > -.30
        K, r, stray = K[keep], r[keep], stray[keep]
    k = len(K)
    vigour = np.clip(1.06 - fade * smooth(.30, 1.25, r) + .16 * rng.normal(size=k), .32, 1.25)
    old = np.clip(.30 + .30 * noise3(K * 2.7, 42) + .18 * rng.normal(size=k), 0, 1)
    count = np.maximum(1, np.rint(each * rng.uniform(.6, 1.5, k) * np.clip(vigour, .5, 1.2)).astype(int))
    of = np.repeat(np.arange(k), count)
    n = len(of)
    # Every tiller opens like a hand from its own foot. Leaning them all away from the middle of the clump ties them in sheaves.
    spread = unit(rng.normal(size=(n, 3)) * [1, 1, 0])
    P = K[of] + spread * (rng.random(n) * (.015 + .11 * h))[:, None]
    away = unit(spread + K[of] / max(rx, ry) * .45 + [.18, 0, 0])
    length = h * vigour[of] * np.clip(rng.lognormal(.02, .36, n), .36, 1.7)
    # The middle blades stand, the outer ones arch over, and a few old ones lie along the soil about the foot.
    lean = rng.uniform(.06, .92, n) + .12 * np.minimum(1, r[of])
    droop = rng.uniform(.35, 1.25, n) + np.where(rng.random(n) < .30, rng.uniform(.3, .8, n), 0)
    dead = rng.random(n) < .10
    lean, droop = np.where(dead, rng.uniform(.95, 1.25, n), lean), np.where(dead, rng.uniform(.15, .40, n), droop)
    length = np.where(dead, length * .62, length)
    age = np.where(dead, 1., np.clip(old[of] + .13 * rng.normal(size=n), 0, 1))
    depth = _drop(P)
    wide = width * rng.uniform(.62, 1.22, n) * (.72 + .28 * np.minimum(1, length / h))
    long = length > .30
    for some, segs in ((long, 4), (~long, 3)):
        if some.any():
            shoots(m, P[some], away[some], length[some], wide[some], lean=lean[some], droop=droop[some], age=age[some], segs=segs, depth=depth[some])
    if fans:
        # Fine leaf stands in the same tussocks as the blades. The cards of one open from a single root like a palm, because a
        # card on its own shows as a flat sheaf. Seedlings get a small one each, so the clump frays out and does not stop.
        share = vigour ** 1.6 * rng.uniform(.6, 1.4, k)
        cards = np.clip(np.rint(share / share.sum() * fans), 1, 5).astype(int)
        at = np.repeat(np.arange(k), cards)
        turn = rng.random(k)[at] * 6.28 + np.arange(len(at)) * 2.25 + rng.normal(size=len(at)) * .5
        way = np.stack([np.cos(turn), np.sin(turn), 0 * turn], 1)
        foot = K[at] + way * (rng.uniform(.02, .16, len(at)) * h * vigour[at])[:, None]
        for c, d, size in zip(foot, way, np.asarray(fan) * (vigour[at] * rng.uniform(.75, 1.2, len(at)))[:, None].clip(.36, 1.2)):
            tufts(m, c[None], cells, "Grass_Blade", tuple(size), rows=3 if size[1] > .20 else 2, bend=.40, lean=.95, scale=(.85, 1.12), age=(.15, .75),
                  out=d[None], wind=math.sqrt(min(1, size[1] / FULL_SWAY)), root=float(_drop(c)), sink=.35, foot=.75)
    if seeds:
        at = K[np.argsort(r)[rng.permutation(max(seeds * 2, k // 2))[:seeds]]]
        for c in at:
            tufts(m, c[None], A.GRASS["seed"], "Grass_Blade", (.15 + .10 * h, h * rng.uniform(1.0, 1.4)), rows=3, lean=.22, bend=.12, age=(.6, 1),
                  wind=math.sqrt(min(1, h * 1.2 / FULL_SWAY)), root=float(_drop(c)), sink=.35)
    if h > .4:
        _skirt(m, K, vigour, h, width, 2)


def _skirt(m, K, vigour, h, width, each):
    """Short tillers lying out from the foot of every tussock. The fine cards end on a level cut, which snow and wet soil draw as
    a hard line under the leaf, so something low has to cross it."""
    of = np.repeat(np.arange(len(K)), each)
    n, rng = len(of), m.np
    turn = rng.random(len(K))[of] * 6.28 + np.arange(n) * 2.4 + rng.normal(size=n) * .4
    d = np.stack([np.cos(turn), np.sin(turn), 0 * turn], 1)
    P = K[of] + d * (rng.uniform(.10, .24, n) * h * vigour[of])[:, None]
    length = h * vigour[of] * rng.uniform(.24, .55, n)
    shoots(m, P, d, length, width * rng.uniform(.55, .95, n), lean=rng.uniform(.35, 1.0, n), droop=rng.uniform(.3, .9, n),
           age=rng.uniform(.15, .8, n), segs=2, depth=_drop(P))


# Which draw of each clump to use. Chosen on the city's own placements for leaf along the margin of the shore path as its two survey
# cameras see it, and least of it over the flags.
STAND = {"SM_Grass_Tall_A": 16, "SM_Grass_Tall_B": 12, "SM_Grass_Mid_A": 76, "SM_Grass_Mid_B": 100, "SM_Grass_Short_A": 123, "SM_Grass_Short_B": 157,
         "SM_Grass_Turf_A": 8, "SM_Grass_Turf_B": 4, "SM_Grass_Patch_A": 10, "SM_Grass_Patch_B": 24}


def grass():
    out = []
    G = A.GRASS
    for name, rx, h, crowns, each, width, fans, cells, fan, seeds, reach in (
            ("SM_Grass_Tall_A", .33, .56, 22, 5, .0092, 40, G["short"] * 2 + G["tall"][:1], (.50, .52), 3, 2.4),
            ("SM_Grass_Tall_B", .47, .66, 25, 5, .0096, 46, G["short"] * 2 + G["tall"][2:3], (.56, .60), 4, 2.0),
            ("SM_Grass_Mid_A", .21, .36, 19, 4, .0080, 32, G["short"], (.34, .36), 0, 1.9),
            ("SM_Grass_Mid_B", .39, .32, 26, 4, .0078, 44, G["short"], (.38, .33), 0, 1.8),
            ("SM_Grass_Short_A", .25, .18, 20, 4, .0062, 34, G["short"], (.24, .19), 0, 1.7),
            ("SM_Grass_Short_B", .55, .20, 27, 4, .0062, 46, G["short"], (.26, .21), 0, 1.5)):
        m = Flora(name, STAND.get(name, 0))
        sward(m, rx, rx * .86, h, crowns, each, width=width, fans=fans, cells=cells, fan=fan, seeds=seeds, reach=reach)
        out.append(m)
    # Short turf that closes the ground beside paths, and a broad meadow patch that keeps open slopes covered with few instances.
    # The larger patch is what lines the shore path in the survey, so its tussocks stand as strong at the rim as in the middle.
    for name, rx, ry, h, crowns, each, width, fans, cells, fan, seeds, weeds, fade in (
            ("SM_Grass_Turf_A", 1.24, 1.12, .16, 58, 1, .0062, 120, G["short"], (.29, .19), 0, 5, .62),
            ("SM_Grass_Turf_B", 1.18, 1.06, .20, 54, 1, .0064, 112, G["short"], (.30, .24), 0, 5, .62),
            ("SM_Grass_Patch_A", 1.17, 1.06, .44, 54, 2, .0080, 128, G["short"], (.42, .46), 4, 6, .50),
            ("SM_Grass_Patch_B", 1.52, 1.40, .46, 66, 2, .0080, 144, G["short"], (.42, .46), 5, 6, .22)):
        m = Flora(name, STAND.get(name, 0))
        sward(m, rx, ry, h, crowns, each, width=width, fans=fans, cells=cells, fan=fan, seeds=seeds, reach=1.16, power=.52, gap=1.3, fade=fade)
        tufts(m, _scatter(m.np, weeds, rx * .8, ry * .8), G["weed"], "Grass_Blade", (.10 + .08 * h, .09 + .08 * h), lean=.7, age=(.1, .5), wind=.35, bank=True)
        out.append(m)
    return out


def ferns():
    out = []
    for name, n, L in (("SM_Fern_A", 15, .61), ("SM_Fern_B", 14, .41), ("SM_Fern_C", 20, .83)):
        m = Flora(name)
        rng = m.np
        yaw = np.arange(n) * 2.4 + rng.random(n) * .5
        d = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
        age = np.linspace(.82, .09, n)
        el = .47 + .95 * (1 - age) + rng.uniform(-.13, .13, n)
        axis = unit(d * np.cos(el)[:, None] + np.array([0, 0, 1.0]) * np.sin(el)[:, None])
        side = np.stack([-np.sin(yaw), np.cos(yaw), 0 * yaw], 1)
        sz = np.stack([np.full(n, L * .69), np.full(n, L)], 1) * rng.uniform(.76, 1.08, (n, 1)) * (.74 + .39 * age[:, None])
        g = np.clip(age + rng.uniform(-.11, .11, n), 0, 1)
        bow = np.minimum(np.sin(el) * .86, .16 + .39 * age)
        # The older fronds cross the crown to grip the bank a little deeper. Keep them inside its 18 mm radius.
        root = smooth(.35, .78, age)[:, None] * (-.036 * d - [0, 0, .10]) - [0, 0, .035]
        m.cards(d * .018, axis, side, sz, np.repeat(np.array(A.GRASS["fern"]), n, 0), "Grass_Blade", np.stack([0 * g, g, 0 * g + .42, 0 * g], 1),
                np.stack([0 * g + .7, g, 0 * g, 0 * g], 1), bend=bow, fold=.085, rows=4,
                normals=unit(d * .4 + np.array([0, 0, 1.0])), nblend=.68, rooted=True, camber=.22,
                root_offset=root, trim=(.22, .96, .92, .96, .42))
        out.append(m)
    m = Flora("SM_Weed_Broad_A")
    tufts(m, _scatter(m.np, 14, .29, .25), A.GRASS["weed"], "Grass_Blade", (.26, .26), lean=.8, bend=.35, fold=.08, age=(.05, .5), wind=.3, bank=True)
    out.append(m)
    m = Flora("SM_Weed_Broad_B")
    tufts(m, _scatter(m.np, 9, .2, .17), A.GRASS["weed"], "Grass_Blade", (.2, .2), lean=.66, bend=.35, fold=.08, age=(.2, .9), wind=.3, bank=True)
    blades(m, _scatter(m.np, 24, .21, .19), .2, .01, A.GRASS["blade"], "Grass_Blade", wind=.4, bank=True)
    out.append(m)
    return out


def joints():
    """Short broken colonies whose roots fit inside the joint band checked against the finished stones."""
    out = []
    # Tussock centres in fractions of each run. Keep to parts open across the placed joints.
    for name, L, n, h, stops in (("SM_Joint_Weed_A", 1.0, 34, .1, (-.33, -.11, .19, .29)),
                                ("SM_Joint_Weed_B", .6, 26, .14, (-.325, -.11, .285)),
                                ("SM_Joint_Weed_C", .3, 22, .2, (-.25, .065, .315))):
        m = Flora(name)
        rng = m.np
        run = paving.LENGTH[name]
        k = len(stops)
        centres = np.array(stops) * run
        x = centres[np.arange(n) % k] + rng.uniform(-.004, .004, n)
        P = np.stack([x, rng.uniform(-.12, .12, n) * paving.SPREAD, 0 * x], 1)
        blades(m, P, h, .008, A.GRASS["blade"], "Grass_Blade", wind=.35, lean=.7, root_width=.38)
        across = np.stack([0 * centres, rng.choice([-1, 1], k), 0 * centres], 1)
        tufts(m, np.stack([centres, 0 * centres, 0 * centres], 1), A.GRASS["short"], "Grass_Blade", (.09, h * 1.1),
              age=(.2, .9), wind=.35, out=across, joint=True)
        # A strip along the whole run reads as a plank on open gravel. Give each tussock its own low mound. Its sides run out
        # into the bed, or falling ground shows the corners of the grid like a cut card, or a steep rim like a pot.
        for c in centres:
            cushion(m, rng.uniform(.10, .13), rng.uniform(.07, .085), .012, 7, 5, bumps=.4, at=(c, 0, 0), sunk=.03)
        out.append(m)
    return out


def cushion(m, w, d, h, nx=14, ny=10, bumps=1.0, at=(0, 0, 0), mat="Moss", sunk=0.):
    x, y = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny))
    if sunk:                 # bend the square grid into a ragged disc
        x, y = x * np.sqrt(1 - y ** 2 / 2), y * np.sqrt(1 - x ** 2 / 2)
    r = np.sqrt(x ** 2 + y ** 2) * (1 + .3 * noise3(p2(x * 1.5, y * 1.5, m.np.random() * 9), 3))
    z = np.sqrt(np.maximum(0, 1 - np.clip(r, 0, 1) ** 2)) * h * (1 + bumps * .8 * noise3(p2(x * w * 14, y * d * 14, 2), 5)) - .012
    if sunk:
        z -= sunk * np.hypot(x, y) ** 1.4
    v = np.stack([x * w / 2, y * d / 2, z], -1).reshape(-1, 3) + np.asarray(at)
    i = np.arange(nx * ny).reshape(ny, nx)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    q = q[(r.reshape(-1)[q] < 1.12).any(1)]
    dry = np.clip(.35 + .5 * fbm3(v * 6, 2, 8), 0, 1)
    m.raw(v, q, mat, v[q][:, :, :2], np.stack([.2 * dry, dry * .6, .8 - .3 * dry, 0 * dry], 1))


def moss():
    out = []
    for name, spec in (("SM_Moss_A", [(.5, .34, .05, 0, 0), (.3, .24, .04, .3, .1), (.22, .2, .035, -.3, -.1)]),
                       ("SM_Moss_B", [(.26, .2, .035, 0, 0), (.16, .13, .03, .17, .06)]), ("SM_Moss_C", [(1.1, .2, .045, 0, 0), (.4, .16, .04, .6, .02), (.3, .15, .04, -.6, .03)])):
        m = Flora(name)
        for w, d, h, x, y in spec:
            cushion(m, w, d, h, 18, 12, at=(x, y, 0))
        out.append(m)
    return out


def _fallen(m, centres, radius, size, cells, mat, matting=False):
    """The middle of the leaf rests on the paving. Turn up only the two ends and dry margins."""
    n, rng = len(centres), m.np
    angle = rng.uniform(0, 2 * math.pi, n)
    up = np.tile([0, 0, 1.0], (n, 1))
    curl = np.zeros(n) if matting else rng.uniform(.04, .22, n)
    axis = np.stack([np.cos(angle), np.sin(angle), 0 * angle], 1)
    side = np.cross(axis, up)
    axis = axis * np.sqrt(1 - curl[:, None] ** 2) - up * curl[:, None]
    # Keep the whole card inside the fitted ellipse, even on the narrow drift beside a kerb.
    fold = 0 if matting else .06
    lip = np.cross(side, axis) * fold * size[:, :1]
    corners = np.stack([centres + axis * size[:, 1:] * a + side * size[:, :1] * b + 2 * abs(b) * lip
                        for a in (-.5, .5) for b in (-.5, 0., .5)], 1)
    fit = np.maximum(1, np.linalg.norm(corners[:, :, :2] / radius, axis=2).max(1, keepdims=True))
    size = size / fit
    z = .001 + .00045 * np.arange(n) if matting else rng.uniform(.002, .007, n)
    base = centres / fit - axis * size[:, 1:] * .5 + up * (z - curl * size[:, 1] * .25)[:, None]
    age = rng.uniform(.73, 1, n)
    col = np.stack([0 * age, age, .32 - .15 * age, 0 * age], 1)
    rects = np.asarray(cells)[rng.integers(0, len(cells), n)]
    m.cards(base, axis, side, size, rects, mat, col, col, bend=-curl, fold=fold,
            rows=2, normals=up, nblend=.85, flip=False, camber=0 if matting else .13)


def litter():
    """Drifts of dead leaves with individual curled leaves on the flattened layer."""
    from tools.shuangjin.nature.repair import LITTER
    out = []
    for name, mats, n in (("SM_Litter_A", 7, 70), ("SM_Litter_B", 3, 40), ("SM_Litter_Drift_A", 9, 110), ("SM_Litter_Maple_A", 0, 26)):
        m = Flora(name)
        rx, ry = LITTER[name]
        if mats:
            centres = _scatter(m.np, mats, rx * .75, ry * .75)
            _fallen(m, centres, (rx, ry), np.full((mats, 2), .5), A.BROAD["litter"], "Leaf_Broad", matting=True)
        maple = name.endswith("Maple_A")
        size = (.13 if maple else .12) * m.np.uniform(.65, 1.18, (n, 2))
        centres = _scatter(m.np, n, rx * .97, ry * .97, .7)
        _fallen(m, centres, (rx, ry), size, A.MAPLE["small"] if maple else A.PERSIMMON["small"],
                "Leaf_Maple" if maple else "Leaf_Persimmon")
        out.append(m)
    return out


def reeds():
    out = []
    for name, n, r, cells, size, nb in (("SM_Reed_A", 13, .5, A.REED["plume"] + A.REED["leaf"], (.6, 1.8), 34), ("SM_Reed_B", 22, .9, A.REED["leaf"] + A.REED["plume"][:1], (.6, 1.55), 50),
                                        ("SM_Reed_C", 8, .33, A.REED["leaf"], (.55, 1.2), 22)):
        m = Flora(name)
        tufts(m, _scatter(m.np, n, r, r * .75), cells, "Reed", size, lean=.14, bend=.16, rows=4, age=(.3, .95), wind=1.0, scale=(.7, 1.15))
        blades(m, _scatter(m.np, nb, r * 1.1, r * .8), size[1] * .62, .024, A.REED["blade"], "Reed", segs=4, lean=.5)
        out.append(m)
    for name, n, r in (("SM_Rush_A", 14, .5), ("SM_Rush_B", 9, .32)):
        m = Flora(name)
        tufts(m, _scatter(m.np, n, r, r * .7), A.REED["low"], "Reed", (.52, .55), lean=.3, bend=.2, rows=3, age=(.2, .8), wind=.7)
        blades(m, _scatter(m.np, 40, r, r * .7), .6, .008, A.REED["blade"], "Reed", segs=3, lean=.3, wind=.8)
        out.append(m)
    return out


def algae():
    """Weed skirt on a wall or pile at the waterline. Hangs on y=0 facing -y, z=0 is mean water, 1 m wide."""
    out = []
    for name, w, n in (("SM_Algae_Skirt_A", 1.6, 90), ("SM_Algae_Skirt_B", .8, 50)):
        m = Flora(name)
        rng = m.np
        x, z = np.meshgrid(np.linspace(-w / 2, w / 2, int(w * 14)), np.linspace(-.55, .42, 14))
        edge = noise3(p2(x * 3, z * 0 + 2), 4) * .16
        d = -.012 - .03 * np.maximum(0, fbm3(p2(x * 9, z * 5), 3, 2) + .3) * smooth(.4 + edge, .15 + edge, z)
        v = np.stack([x, np.where(z > .3 + edge, .03, d), z], -1).reshape(-1, 3)
        i = np.arange(x.size).reshape(x.shape)
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        k = smooth(-.3, .3, v[:, 2])
        m.raw(v, q, "Moss", v[q][:, :, [0, 2]], np.stack([.95 - .5 * k, .15 * k, .9 - .3 * k, 0 * k], 1))
        P = np.stack([rng.uniform(-w / 2, w / 2, n), np.full(n, -.02), rng.uniform(-.32, .26, n)], 1)
        ax = unit(np.stack([rng.normal(size=n) * .25, np.full(n, -.3), -np.ones(n)], 1))
        g = rng.uniform(.1, .7, n)
        m.cards(P, ax, np.tile([1.0, 0, 0], (n, 1)) + rng.normal(size=(n, 3)) * .25, np.stack([np.full(n, .05), rng.uniform(.14, .36, n)], 1),
                np.array(A.REED["blade"])[rng.integers(0, 4, n)], "Reed", np.stack([0 * g, g, 0 * g + .7, 0 * g], 1), np.stack([0 * g + .5, g, 0 * g + .3, 0 * g], 1),
                bend=.1, rows=2, normals=np.tile([0, -1.0, .3], (n, 1)), nblend=.8, flip=False)
        out.append(m)
    return out


def cabbage(m, x, y, z, r, rng, young=False):
    n = 9 if young else 15
    k = np.arange(n)
    yaw = k * 2.4 + rng.random() * 6
    t = k / n
    el = .25 + 1.15 * t ** 1.3
    d = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
    ax = unit(d * np.cos(el)[:, None] + np.array([0, 0, 1.0]) * np.sin(el)[:, None])
    sz = np.stack([r * (1.05 - .45 * t), r * (1.1 - .45 * t)], 1)
    g = np.clip(.1 + .5 * (1 - t) * rng.random(n), 0, 1)
    m.cards(np.array([x, y, z]) + d * .015, ax, np.stack([-np.sin(yaw), np.cos(yaw), 0 * yaw], 1), sz, np.repeat(np.array(A.BROAD["cabbage"]), n, 0), "Leaf_Broad",
            np.stack([0 * g, g, .55 * t, 0 * g], 1), np.stack([.1 + 0 * g, g, .15 * t, 0 * g], 1), bend=.25 - .5 * t, fold=.22, rows=3,
            normals=unit(d * .5 + np.array([0, 0, 1.0])), nblend=.4, flip=False)


def bed(m, w, d, h=.16):
    """Raised row of worked earth along x."""
    x, y = np.meshgrid(np.linspace(-w / 2, w / 2, int(w * 9)), np.linspace(-1, 1, 11))
    e = np.minimum(1, (w / 2 - np.abs(x)) / .15)
    z = h * np.sqrt(np.maximum(0, 1 - np.abs(y) ** 2.4)) * e * (1 + .35 * fbm3(p2(x * 3.5, y * 3), 3, 4)) - .05
    v = np.stack([x, y * d / 2 + .03 * noise3(p2(x * 2, y), 2), z], -1).reshape(-1, 3)
    i = np.arange(x.size).reshape(x.shape)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    n = np.clip(.35 + .5 * noise3(v * 6, 6), 0, 1)
    m.raw(v, q, "Earth", v[q][:, :, :2], np.stack([n * .7, .2 * n, .15 * n, 0 * n], 1))


def garden():
    out = []
    m = Flora("SM_Garden_Cabbage")
    bed(m, 3.0, .75)
    for i in range(8):
        for s in (-1, 1):
            if m.np.random() < .92:
                cabbage(m, -1.3 + i * .37 + m.np.normal() * .03, s * .17 + m.np.normal() * .02, .12, m.np.uniform(.17, .27), m.np, m.np.random() < .2)
    out.append(m)
    m = Flora("SM_Garden_Beans")
    rng = m.np
    bed(m, 3.0, .7)
    P, D, S = [], [], []
    for i in range(7):
        x = -1.35 + i * .45
        for s in (-1, 1):
            a, b = np.array([x + rng.normal() * .03, s * .26, 0]), np.array([x + rng.normal() * .05, -s * .05, 1.95 + rng.normal() * .07])
            m.tube([a, (a + b) / 2 + [0, 0, .0], b], [.012, .011, .008], 5, "Bamboo", (.35, .3, .1, 0))
            n = int(rng.uniform(30, 60))
            t = rng.uniform(.06, .95, n)
            ang = t * 26
            P.append(a + (b - a) * t[:, None])
            D.append(unit(np.stack([np.cos(ang), np.sin(ang), .5 + 0 * t], 1)))
            S.append(t)
            v = np.linspace(0, .95, 40)
            m.tube(a + (b - a) * v[:, None] + np.stack([np.cos(v * 26), np.sin(v * 26), 0 * v], 1) * .016, np.full(40, .003), 3, "Bark", (.05, .1, .7, 0), cap=False)
    m.tube([[-1.5, 0, 1.86], [0, .01, 1.84], [1.5, 0, 1.87]], [.012, .013, .011], 6, "Bamboo", (.3, .2, .1, 0))
    m.tube([[-1.45, .16, 1.1], [1.45, .17, 1.12]], [.009, .009], 5, "Bamboo", (.3, .2, .1, 0))
    P, D, S = np.vstack(P), np.vstack(D), np.concatenate(S)
    n = len(P)
    g = rng.uniform(.1, .8, n)
    m.cards(P, D, np.cross(D, [0, 0, 1.0]) + rng.normal(size=(n, 3)) * .3, np.full((n, 2), .27) * rng.uniform(.6, 1.15, (n, 1)), np.repeat(np.array(A.BROAD["bean"]), n, 0), "Leaf_Broad",
            np.stack([.05 + .1 * S, g, .5 + 0 * g, 0 * g], 1), np.stack([.25 + .25 * S, g, 0 * g, 0 * g], 1), bend=.35, fold=.12, rows=2,
            normals=unit(P * np.array([0, 3.0, 0]) + np.array([0, 0, .8])), nblend=.5)
    out.append(m)
    m = Flora("SM_Garden_Leek")
    bed(m, 3.0, .6)
    x = np.concatenate([np.linspace(-1.35, 1.35, 22)] * 2) + m.np.normal(size=44) * .02
    P = np.stack([x, np.repeat([-.13, .13], 22) + m.np.normal(size=44) * .015, np.full(44, .1)], 1)
    blades(m, np.repeat(P, 5, 0), .42, .024, A.GRASS["blade"], "Grass_Blade", wind=.4, lean=.45)
    out.append(m)
    m = Flora("SM_Garden_Mixed")  # greens gone partly to seed, weeds at the edge
    bed(m, 2.4, .8, .12)
    for i in range(9):
        if m.np.random() < .7:
            cabbage(m, -1.0 + i * .25, m.np.normal() * .16, .08, m.np.uniform(.12, .22), m.np, True)
    tufts(m, np.array([[m.np.uniform(-1.1, 1.1), m.np.choice([-1, 1]) * m.np.uniform(.25, .42), 0] for _ in range(16)]), A.GRASS["weed"] + A.GRASS["short"], "Grass_Blade", (.22, .22), lean=.5, wind=.3)
    tufts(m, _scatter(m.np, 6, .9, .2) + [0, 0, .08], A.GRASS["seed"], "Grass_Blade", (.24, .62), lean=.2, age=(.4, .9))
    out.append(m)
    return out


def pots():
    out = []
    # a glazed basin with a small shrub, a tall jar with orchid blades, a shallow tray pine
    m = Flora("SM_Pot_Shrub")
    prof = [(.13, 0), (.15, .015), (.2, .14), (.215, .24), (.225, .26), (.225, .285), (.2, .285), (.195, .25), (0.001, .245)]
    m.lathe(prof[:7], (0, 0, 0), "Ceramic_Brown", 20, (.3, .25, .25, 0))
    m.lathe([(.2, .285), (.195, .25), (.12, .255), (.004, .262)], (0, 0, 0), "Earth", 14, (.5, .1, .4, 0))
    from tools.shuangjin.nature.trees import Grown, Skeleton, colonise, crown_normal, curve, leaf_sites, lobe_points, spray, wood
    sk = Skeleton()
    ids = sk.path(curve([(0, 0, .24), (.03, .01, .42), (-.02, .02, .6)], .06))
    att = lobe_points(m.np, (0, .01, .78), (.3, .28, .24), 420, seed=2, flat=.8)
    colonise(sk, att, .06, .45, .08, m.np)
    g = Grown(sk, .018, .003, (.03, 3), 2, .5)
    wood(m, g, flare=.05, roots=0, moss=.2, ridge=0, trunk_sides=7)
    P, D, S, _ = leaf_sites(g, m.np, .012, 5, 2, 0)
    spray(m, P, D, S, crown_normal(P, [(0, 0, .72)]), A.BROAD["edge"], "Leaf_Broad", (.19, .19), age=(.1, .5), rows=1)
    m.hull_box((0, 0, .14), (.4, .4, .28))
    out.append(m)
    m = Flora("SM_Pot_Orchid")
    m.lathe([(.09, 0), (.1, .01), (.085, .05), (.13, .2), (.15, .31), (.165, .33), (.165, .345), (.145, .345)], (0, 0, 0), "Ceramic_Celadon", 20, (.15, .2, .1, 0))
    m.lathe([(.145, .345), (.14, .325), (.004, .335)], (0, 0, 0), "Earth", 14, (.5, .1, .5, 0))
    blades(m, _scatter(m.np, 42, .06, .06) + [0, 0, .32], .5, .018, A.GRASS["blade"], "Grass_Blade", wind=.3, segs=5, lean=.8)
    m.hull_box((0, 0, .17), (.3, .3, .34))
    out.append(m)
    m = Flora("SM_Pot_Herbs")  # old chipped trough of kitchen herbs
    m.box((0, 0, .1), (.72, .26, .2), "Stone_Rubble", 1.5, .02, (.45, .3, .5, 0))
    m.box((0, 0, .205), (.62, .17, .02), "Earth", 1.5, 0, (.5, .1, .3, 0))
    for i in range(5):
        tufts(m, _scatter(m.np, 5, .05, .05) + [-.26 + i * .13, 0, .21], A.GRASS["weed"] if i % 2 else A.GRASS["short"], "Grass_Blade", (.18, .2), lean=.5, wind=.25, age=(.1, .6))
    m.hull_box((0, 0, .1), (.72, .26, .2))
    out.append(m)
    return out
