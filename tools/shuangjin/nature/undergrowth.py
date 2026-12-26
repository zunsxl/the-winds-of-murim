"""Small growth: grass, ferns, creeper, reeds, kitchen beds, pots, moss, joint weeds, litter and tidal weed."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.nature import atlas as A
from tools.shuangjin.nature.geo import Flora, fbm3, noise3, p2, smooth, unit


def _scatter(rng, n, rx, ry, power=.6):
    a, r = rng.random(n) * 6.28, rng.random(n) ** power
    return np.stack([np.cos(a) * r * rx, np.sin(a) * r * ry, 0 * a], 1)


def tufts(m, P, cells, mat, size, *, lean=.35, bend=.25, scale=(.7, 1.2), rows=2, fold=0.0, age=(.2, .8), wind=1.0, out=None, dep=.5):
    """Upright cards rooted at P, leaning away from the clump, with vertical-biased normals."""
    rng, n = m.np, len(P)
    yaw = rng.random(n) * 6.28
    side = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
    away = unit(P * np.array([1, 1, 0]) + rng.normal(size=(n, 3)) * np.array([.4, .4, 0])) if out is None else out
    axis = unit(np.array([0, 0, 1.0]) + away * (lean * rng.uniform(.3, 1.3, n))[:, None])
    sz = np.tile(np.asarray(size, float), (n, 1)) * rng.uniform(*scale, (n, 1))
    R = np.array(cells)[rng.integers(0, len(cells), n)]
    g = rng.uniform(*age, n)
    c0 = np.stack([0 * g, g, np.full(n, dep), 0 * g], 1)
    c1 = np.stack([np.full(n, wind), g, 0 * g, 0 * g], 1)
    N = unit(away * .35 + np.array([0, 0, 1.0]))
    m.cards(P - [0, 0, .02], axis, side, sz, R, mat, c0, c1, bend=bend * rng.uniform(.4, 1.4, n), rows=rows, fold=fold, normals=N, nblend=.8, flip=False)


def blades(m, P, h, w, rect, mat, wind=1.0, segs=3, lean=.5):
    """True single blades, tapering and arched, for anything the player stands over."""
    rng, n = m.np, len(P)
    yaw = rng.random(n) * 6.28
    d = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
    s = np.stack([-np.sin(yaw), np.cos(yaw), 0 * yaw], 1)
    H = h * rng.uniform(.5, 1.25, n)
    R = np.array(rect)[rng.integers(0, len(rect), n)]
    age = rng.random(n)
    arch = lean * rng.uniform(.3, 1.4, n)
    V, C, U = [], [], []
    for k in range(segs + 1):
        t = k / segs
        c = P + d * (H * arch * t ** 1.8)[:, None] + np.array([0, 0, 1.0]) * (H * (t - .3 * arch * t ** 2.5))[:, None]
        ww = w * (1 - .82 * t ** 1.6)
        for q in (-.5, .5):
            V.append(c + s * q * ww)
            C.append(np.stack([np.full(n, wind * t), age, np.full(n, .55 * (1 - t)), 0 * age], 1))
            U.append(np.stack([R[:, 0] + (R[:, 2] - R[:, 0]) * (q + .5), R[:, 1] + (R[:, 3] - R[:, 1]) * t], 1))
    V, C, U = (np.stack(a, 1) for a in (V, C, U))
    k = V.shape[1]
    loc = np.array([(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(segs)])
    q = (np.arange(n)[:, None, None] * k + loc[None]).reshape(-1, 4)
    N = np.repeat(unit(d * .3 + np.array([0, 0, 1.0])), k, 0)
    m.raw(V.reshape(-1, 3), q, mat, U[:, loc].reshape(-1, 4, 2), C.reshape(-1, 4), N)


def grass():
    out = []
    for name, n, r, cells, size, nb, bh, age in (
            ("SM_Grass_Tall_A", 14, .34, A.GRASS["tall"], (.36, .62), 60, .5, (.2, .8)),
            ("SM_Grass_Tall_B", 20, .5, A.GRASS["tall"][:2] + A.GRASS["tall"], (.38, .78), 70, .62, (.4, 1)),
            ("SM_Grass_Mid_A", 14, .32, A.GRASS["short"] + A.GRASS["tall"][2:], (.3, .36), 60, .3, (.1, .7)),
            ("SM_Grass_Mid_B", 18, .48, A.GRASS["short"], (.34, .34), 80, .28, (.2, .8)),
            ("SM_Grass_Short_A", 12, .34, A.GRASS["short"], (.24, .18), 70, .14, (.1, .6)),
            ("SM_Grass_Short_B", 18, .55, A.GRASS["short"], (.26, .2), 90, .16, (.2, .8))):
        m = Flora(name)
        P = _scatter(m.np, n, r, r * .85)
        tufts(m, P, cells, "Grass_Blade", size, age=age, wind=min(1, size[1] * 1.5))
        blades(m, _scatter(m.np, nb, r * 1.15, r), bh, .011, A.GRASS["blade"], "Grass_Blade", wind=min(1, bh * 1.6))
        if "Tall" in name:
            tufts(m, _scatter(m.np, 5, r * .7, r * .7), A.GRASS["seed"], "Grass_Blade", (.2, size[1] * 1.15), lean=.25, bend=.15, age=(.6, 1))
        out.append(m)
    # short turf that closes the ground beside paths, about 2.5 m across
    for name, n, nb, h in (("SM_Grass_Turf_A", 90, 120, .13), ("SM_Grass_Turf_B", 80, 110, .18)):
        m = Flora(name)
        P = _scatter(m.np, n, 1.3, 1.15, .55)
        P = P[noise3(P * 1.4 + 2, 5) > -.3]
        tufts(m, P, A.GRASS["short"], "Grass_Blade", (.3, h * 1.25), age=(.15, .85), scale=(.6, 1.25), rows=1, bend=.1, wind=.25,
              out=unit(m.np.normal(size=(len(P), 3)) * np.array([1, 1, 0]) + [.3, 0, 0]))
        blades(m, _scatter(m.np, nb, 1.35, 1.2, .55), h, .009, A.GRASS["blade"], "Grass_Blade", wind=.25, segs=2)
        tufts(m, _scatter(m.np, 5, 1.1, 1.0), A.GRASS["weed"], "Grass_Blade", (.17, .15), lean=.8, age=(.1, .5), wind=.15, rows=1)
        out.append(m)
    # a broad meadow patch keeps open slopes covered with few instances
    for name, n, R in (("SM_Grass_Patch_A", 95, 1.5), ("SM_Grass_Patch_B", 120, 1.8)):
        m = Flora(name)
        P = _scatter(m.np, n, R, R * .8, .55)
        keep = noise3(P * 1.1 + 4, 3) > -.28
        P = P[keep]
        out_dir = unit(m.np.normal(size=(len(P), 3)) * np.array([1, 1, 0]) + np.array([.5, .1, 0]))
        tufts(m, P, A.GRASS["tall"] + A.GRASS["short"], "Grass_Blade", (.42, .5), age=(.2, 1), scale=(.5, 1.25), out=out_dir, wind=.8)
        tufts(m, _scatter(m.np, 9, R, R * .8), A.GRASS["weed"], "Grass_Blade", (.26, .26), lean=.6, age=(.1, .5), wind=.3)
        out.append(m)
    return out


def ferns():
    out = []
    for name, n, L in (("SM_Fern_A", 13, .62), ("SM_Fern_B", 9, .42), ("SM_Fern_C", 17, .85)):
        m = Flora(name)
        rng = m.np
        yaw = np.arange(n) * 2.4 + rng.random(n) * .5
        d = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
        el = rng.uniform(.35, 1.25, n)
        axis = unit(d * np.cos(el)[:, None] + np.array([0, 0, 1.0]) * np.sin(el)[:, None])
        side = np.stack([-np.sin(yaw), np.cos(yaw), 0 * yaw], 1)
        sz = np.stack([np.full(n, L * .62), np.full(n, L)], 1) * rng.uniform(.65, 1.15, (n, 1))
        g = rng.uniform(.1, .7, n)
        m.cards(d * .02, axis, side, sz, np.repeat(np.array(A.GRASS["fern"]), n, 0), "Grass_Blade", np.stack([0 * g, g, 0 * g + .6, 0 * g], 1),
                np.stack([0 * g + .7, g, 0 * g, 0 * g], 1), bend=rng.uniform(.25, .6, n), fold=.1, rows=4, normals=unit(d * .4 + np.array([0, 0, 1.0])), nblend=.6)
        out.append(m)
    m = Flora("SM_Weed_Broad_A")
    tufts(m, _scatter(m.np, 14, .3, .26), A.GRASS["weed"], "Grass_Blade", (.26, .26), lean=.8, bend=.35, fold=.08, age=(.05, .5), wind=.3)
    out.append(m)
    m = Flora("SM_Weed_Broad_B")
    tufts(m, _scatter(m.np, 9, .2, .17), A.GRASS["weed"], "Grass_Blade", (.2, .2), lean=.8, bend=.35, fold=.08, age=(.2, .9), wind=.3)
    blades(m, _scatter(m.np, 24, .22, .2), .2, .01, A.GRASS["blade"], "Grass_Blade", wind=.4)
    out.append(m)
    return out


def joints():
    """Paving-joint growth in runs. Along +x, 1 m or 0.5 m long and a hand wide."""
    out = []
    for name, L, n, h in (("SM_Joint_Weed_A", 1.0, 34, .1), ("SM_Joint_Weed_B", .6, 26, .14), ("SM_Joint_Weed_C", .3, 22, .2)):
        m = Flora(name)
        rng = m.np
        x = rng.normal(size=n) * L * .26
        P = np.stack([x, rng.normal(size=n) * .013, 0 * x], 1)
        blades(m, P, h, .008, A.GRASS["blade"], "Grass_Blade", wind=.35, lean=.7)
        k = max(2, n // 7)
        tufts(m, np.stack([rng.normal(size=k) * L * .25, 0 * rng.random(k), 0 * rng.random(k)], 1), A.GRASS["short"], "Grass_Blade", (.13, h * 1.1), age=(.2, .9), wind=.35)
        cushion(m, L * .8, .05, .012, 16, 4, bumps=.4)
        out.append(m)
    return out


def cushion(m, w, d, h, nx=14, ny=10, bumps=1.0, at=(0, 0, 0), mat="Moss"):
    x, y = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny))
    r = np.sqrt(x ** 2 + y ** 2) * (1 + .3 * noise3(p2(x * 1.5, y * 1.5, m.np.random() * 9), 3))
    z = np.sqrt(np.maximum(0, 1 - np.clip(r, 0, 1) ** 2)) * h * (1 + bumps * .8 * noise3(p2(x * w * 14, y * d * 14, 2), 5)) - .012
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


def litter():
    """Drifts of dead leaves: flat atlas mats with real curled leaves lifted above them."""
    out = []
    for name, R, mats, n, ry in (("SM_Litter_A", .7, 7, 70, .7), ("SM_Litter_B", .4, 3, 40, .8), ("SM_Litter_Drift_A", 1.2, 9, 110, .22), ("SM_Litter_Maple_A", .55, 0, 26, .9)):
        m = Flora(name)
        rng = m.np
        up = np.array([0, 0, 1.0])
        P = _scatter(rng, mats, R * .75, R * ry * .75)
        for k in range(mats):
            a = rng.random() * 6.28
            ax = np.array([math.cos(a), math.sin(a), 0])
            m.cards((P[k] - ax * .25 + up * (.006 + .004 * k))[None], ax[None], np.cross(ax, up)[None], [[.5, .5]], A.BROAD["litter"], "Leaf_Broad",
                    np.array([[0, .9, .2, 0]]), np.array([[.05, .9, .2, 0]]), rows=2, normals=up[None], nblend=1, flip=False)
        P = _scatter(rng, n, R, R * ry, .7)
        a = rng.random(n) * 6.28
        ax = unit(np.stack([np.cos(a), np.sin(a), rng.uniform(-.15, .5, n)], 1))
        if name.endswith("Maple_A"):
            R_, mat, sz = np.array(A.MAPLE["small"]), "Leaf_Maple", (.13, .13)
        else:
            R_, mat, sz = np.array(A.PERSIMMON["small"]), "Leaf_Persimmon", (.12, .12)
        g = rng.uniform(.75, 1, n)
        c = np.stack([.1 + 0 * g, g, .1 + 0 * g, 0 * g], 1)
        m.cards(P + up * rng.uniform(.01, .035, (n, 1)), ax, np.cross(ax, up) + rng.normal(size=(n, 3)) * .25, np.array([sz]) * rng.uniform(.6, 1.2, (n, 1)),
                R_[rng.integers(0, len(R_), n)], mat, c, c, bend=.2, fold=.22, rows=2, normals=np.tile(up, (n, 1)), nblend=.6)
        out.append(m)
    return out


def reeds():
    out = []
    for name, n, r, cells, size, nb in (("SM_Reed_A", 13, .5, A.REED["plume"] + A.REED["leaf"], (.6, 1.8), 34), ("SM_Reed_B", 22, .9, A.REED["leaf"] + A.REED["plume"][:1], (.6, 1.55), 50),
                                        ("SM_Reed_C", 8, .34, A.REED["leaf"], (.55, 1.2), 22)):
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
