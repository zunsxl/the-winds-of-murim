"""Weathered, jointed rock. Boulders are plane-cut and bedded, cliffs are displaced along the surveyed bank line with
beds, joints, ledges, an undercut and a tide band. Vertex colour: R stain and wet, G bare worn stone, B moss.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.nature.geo import Flora, cells2, fbm3, noise3, p2, ridged3, seed_of, smooth, unit


def cube_sphere(n):
    """Welded cube sphere: unit directions and quads."""
    t = np.tan(np.linspace(-1, 1, n + 1) * math.pi / 4)
    vs, qs, base = [], [], 0
    for ax in range(3):
        for sg in (-1, 1):
            a, b = np.meshgrid(t, t, indexing="ij")
            p = np.zeros((n + 1, n + 1, 3))
            p[..., ax], p[..., (ax + 1) % 3], p[..., (ax + 2) % 3] = sg, a * sg, b
            vs.append(p.reshape(-1, 3))
            i = np.arange((n + 1) ** 2).reshape(n + 1, n + 1) + base
            qs.append(np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4))
            base += (n + 1) ** 2
    v, q = np.vstack(vs), np.vstack(qs)
    _, first, inv = np.unique(np.round(v, 6), axis=0, return_index=True, return_inverse=True)
    return unit(v[first]), inv.reshape(-1)[q]


def planar_uv(v, q):
    p = v[q]
    n = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    n = unit(n)
    for _ in range(7):  # one projection per broad facet, not per triangle
        acc = np.zeros_like(v)
        for k in range(4):
            np.add.at(acc, q[:, k], n)
        n = unit(unit(acc)[q].mean(1))
    ax = np.argmax(np.abs(n) * np.array([1, 1, .8]), 1)
    uv = np.empty((len(q), 4, 2))
    for k, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):
        s = ax == k
        uv[s] = p[s][:, :, [a, b]]
    return uv


def vnormals(v, q):
    n = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]])
    out = np.zeros_like(v)
    for k in range(q.shape[1]):
        np.add.at(out, q[:, k], n)
    return unit(out)


def beds(z, seed, lo=.28, hi=.95):
    """Bedding: layer index, signed offset per layer and distance to the nearest bed joint."""
    rng = np.random.default_rng(seed)
    edge = np.cumsum(rng.uniform(lo, hi, 160)) - 40
    i = np.clip(np.searchsorted(edge, z), 1, 159)
    off = rng.random(161) * 2 - 1
    d = np.minimum(z - edge[i - 1], edge[i] - z)
    return i, off[i], d


def rock_mesh(rng, size, n, seed, planes=16, sharp=11, bed=.5, rough=1.0, joints=2):
    d, q = cube_sphere(n)
    pn = unit(rng.normal(size=(planes, 3)) + np.array([0, 0, .15]))
    pd = rng.uniform(.66, 1.0, planes)
    k = np.maximum(d @ pn.T, 0) / pd
    r = (np.sum(k ** sharp, 1) + 1e-9) ** (-1 / sharp)
    r = np.minimum(r, 1.35)
    size = np.asarray(size, float)
    v = d * r[:, None] * size
    s = float(size.mean())
    tilt = unit(np.array([rng.normal() * .3, rng.normal() * .3, 1]))
    z = v @ tilt / s
    _, off, gap = beds(z * 2.2 + .25 * noise3(v / s * 1.3, seed), seed)
    h = v * np.array([1, 1, .25])
    v = v + unit(h) * ((off * .075 - .06 * np.exp(-(gap / .06) ** 2)) * bed * s)[:, None]
    for j in range(joints):  # open joints split the mass
        jn = unit(np.append(rng.normal(size=2), rng.normal() * .25))
        x = v @ jn - rng.uniform(-.35, .35) * s + .1 * s * noise3(v / s * 1.7 + 5, seed + j)
        v = v - unit(v) * (.13 * s * np.exp(-np.abs(x) / (.035 * s)))[:, None]
        v = v + jn * (np.sign(x) * .025 * s)[:, None]
    nrm = vnormals(v, q)
    f = fbm3(v / s * 2.2 + 3, 4, seed + 9) * .07 + (ridged3(v / s * 3.1, 3, seed + 4) - .62) * .05 + fbm3(v * 7, 2, seed) * .010 / s
    v = v + nrm * (f * s * rough)[:, None]
    return v, q


def rock_colour(v, q, seed, tide=None, moss=.7, damp=.25):
    n = vnormals(v, q)
    cav = fbm3(v * 1.9, 3, seed + 2)
    nb = np.zeros(len(v))
    cnt = np.zeros(len(v))
    c = v[q].mean(1)
    for k in range(4):
        np.add.at(nb, q[:, k], np.sum((c - v[q[:, k]]) * n[q[:, k]], 1))
        np.add.at(cnt, q[:, k], 1)
    conc = nb / np.maximum(cnt, 1)
    conc = conc / (np.percentile(np.abs(conc), 92) + 1e-9)
    grime = np.clip(damp + .35 * np.maximum(conc, 0) + .35 * cav, 0, 1)
    wear = np.clip(.15 + .5 * np.maximum(-conc, 0) + .35 * noise3(v * 3.1, seed + 6), 0, 1)
    m = np.clip(moss * (.9 * n[:, 2] + .35 * n[:, 1] + 1.6 * fbm3(v * .8, 3, seed + 5) + .4 * np.maximum(conc, 0) - .15), 0, 1)
    if tide is not None:
        z = v[:, 2] - tide + .18 * noise3(v * 1.4, seed + 8)
        wet = 1 - smooth(.35, .75, z)
        green = smooth(-.5, .0, z) * (1 - smooth(.15, .5, z))
        grime = np.maximum(grime, wet * .85)
        wear = np.maximum(wear * (1 - wet), .55 * np.exp(-((z - .5) / .12) ** 2) * (noise3(v * 9, seed) > 0))
        m = np.where(z < .7, green * .85 * np.clip(.6 + noise3(v * 2.2, seed), 0, 1), m)
    return np.stack([grime, wear, m, 0 * m], 1)


def put(m: Flora, v, q, col, mat="Rock_Cliff"):
    return m.raw(v, q, mat, planar_uv(v, q), col)


def hull_of(m, v, cells=1):
    d = unit(np.random.default_rng(3).normal(size=(26, 3)))
    m.hull_points(v[np.unique(np.argmax(v @ d.T, 0))] * .985)


def boulders():
    out = []
    spec = (("A", (1.7, 1.25, 1.15), 40), ("B", (1.05, .8, .75), 30), ("C", (.62, .5, .42), 20), ("D", (2.6, 1.7, 1.5), 48),
            ("E", (1.3, 1.9, .8), 36), ("F", (.36, .3, .24), 12))
    for n, size, res in spec:
        m = Flora(f"SM_Boulder_{n}")
        s = seed_of(m.name) % 9999
        v, q = rock_mesh(m.np, size, res, s, bed=.5 if n in "AD" else .35)
        v[:, 2] += size[2] * .45
        v[:, 2] = np.where(v[:, 2] < -.25 * size[2], -.25 * size[2] + (v[:, 2] + .25 * size[2]) * .2, v[:, 2])
        put(m, v, q, rock_colour(v, q, s))
        if size[0] > .5:
            hull_of(m, v)
        m.meta = {"group": "Rocks"}
        out.append(m)
    for n, size, res in (("A", (1.9, 1.4, 1.0), 40), ("B", (1.1, 1.5, .8), 34), ("C", (2.7, 1.9, 1.25), 48), ("D", (.7, .55, .42), 20)):
        m = Flora(f"SM_TidalRock_{n}")  # origin at water level
        s = seed_of(m.name) % 9999
        v, q = rock_mesh(m.np, size, res, s, sharp=7, bed=.7, joints=3)
        v[:, 2] += size[2] * .1
        put(m, v, q, rock_colour(v, q, s, tide=0.0, moss=.45))
        if size[0] > .8:
            hull_of(m, v)
        m.meta = {"group": "Rocks"}
        out.append(m)
    return out


def loose():
    out = []
    for n, count, area, lo, hi, tide, heap in (("SM_Riprap_A", 34, (3.4, 1.6), .22, .55, .1, .75), ("SM_Riprap_B", 26, (2.4, 1.5), .25, .62, .1, .6),
                                               ("SM_Scree_A", 60, (2.8, 1.8), .05, .24, None, .12), ("SM_Scree_B", 46, (1.8, 1.4), .04, .2, None, .1)):
        m = Flora(n)
        rng = m.np
        rad = np.sort(rng.uniform(lo, hi, count) * rng.uniform(.6, 1, count))[::-1]
        done = []
        for i, r in enumerate(rad):
            best = None
            for _ in range(14):
                x, y = rng.normal() * area[0] * .42, rng.normal() * area[1] * .42
                z = heap * max(0, 1 - (x / area[0]) ** 2 * 3 - (y / area[1]) ** 2 * 3)
                gap = min((math.hypot(x - a, y - b) - .7 * (r + c) for a, b, c in done), default=1)
                if best is None or gap > best[0]:
                    best = (gap, x, y, z)
            _, x, y, z = best
            done.append((x, y, r))
            v, q = rock_mesh(rng, r * rng.uniform(.65, 1.15, 3) * np.array([1, 1, .72]), 9 if r > .3 else 6 if r > .12 else 3, i + 77, planes=11, sharp=13, joints=0, bed=.2)
            a = rng.random() * 6.28
            c, s = math.cos(a), math.sin(a)
            v = v @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]]).T + np.array([x, y, z * rng.uniform(.4, 1) + r * .22])
            put(m, v, q, rock_colour(v, q, i, tide=tide, moss=.4))
        m.meta = {"group": "Rocks"}
        out.append(m)
    return out


def jointed(S, Z, seed, tall):
    """Outward relief of a jointed face: great buttresses and chutes, then blocks, then broken courses, with quiet areas.
    S runs along the face and Z up, in metres. tall 0..1 opens the largest scale on high cliffs."""
    q0 = seed * 13.7
    warp = .9 * fbm3(p2(S / 5 + q0, Z / 5), 2, seed)
    zb = Z + .05 * S * math.sin(seed) * .35 + .6 * noise3(p2(S / 5.5 + q0, Z / 7, 3.3), seed)
    _, off, gap = beds(zb, seed, .5, 1.9)
    big = 1.0 * fbm3(p2(S / 11 + q0, Z / 22), 3, seed + 1) - .9 * tall * smooth(.72, .97, ridged3(p2(S / 15 + q0, Z / 48, 5), 2, seed + 2))
    b1, b2, a1, a2, ax, ay = cells2(S / 7.5 + warp * .7 + q0, Z / 6.0 + warp * .5, seed + 7)
    great = tall * ((a1 - .5) * 1.7 + ax * (a2 - .5) * 1.9 + ay * (a1 - .7) * 1.2 - .5 * np.exp(-((b2 - b1) / .05) ** 1.3))
    f1, f2, h1, h2, ox, oy = cells2(S / 2.9 + warp + q0, Z / 2.3 + warp * .5, seed + 3)
    block = (h1 - .5) * 1.0 + ox * (h2 - .5) * 1.5 + oy * (h1 - .65) * 1.0 - .7 * np.hypot(ox, oy) ** 3 - .4 * np.exp(-((f2 - f1) / .075) ** 1.3)
    g1, g2, k1, k2, gx, gy = cells2(S / 1.05 + warp + q0, Z / .8, seed + 4)
    small = (k1 - .5) * .3 + gx * (k2 - .5) * .35 - .12 * np.exp(-((g2 - g1) / .09) ** 1.3)
    ledge = off * .2 - .16 * np.exp(-(gap / .06) ** 2) * (.4 + .6 * (h2 > .35))
    broken = smooth(-.18, .22, fbm3(p2(S / 8 + 3, Z / 6 + q0, 8), 2, seed + 12))       # massive faces stay quiet
    rough = .16 * fbm3(p2(S * 1.1 + q0, Z * 1.1, 9), 4, seed + 5) + .05 * (ridged3(p2(S * 2.6, Z * 2.6), 2, seed + 6) - .6)
    butt = 1.9 * tall * np.maximum(0, 1.5 * fbm3(p2(S / 13 + q0, Z / 42, 6), 2, seed + 15) + .12)   # standing buttresses
    return big + butt + great + block * (.45 + .55 * broken) + small * (.15 + .85 * broken) + ledge + rough


def modules():
    """Outcrops of a few great jointed blocks, half buried. 0 is ground or water, the face looks along -y."""
    out = []
    #        name  tide  blocks: (x, y, z, half sizes)
    spec = (("A", False, [(-1.6, .9, 1.6, (2.5, 2.0, 2.7)), (1.7, .7, 1.1, (2.3, 1.9, 2.0)), (.2, -.9, .3, (1.9, 1.4, 1.2)), (3.4, -.3, .2, (1.3, 1.2, 1.0)),
                          (-3.4, -.4, .3, (1.4, 1.2, 1.0))]),
            ("B", False, [(-2.7, .6, .8, (2.6, 1.8, 1.6)), (.7, .8, 1.0, (2.5, 1.9, 1.9)), (3.7, .5, .5, (2.1, 1.6, 1.3)), (-.8, -.9, .1, (1.6, 1.2, .8)),
                          (2.4, -1.0, .1, (1.5, 1.1, .8))]),
            ("C", False, [(-.6, 1.0, 3.6, (2.1, 1.9, 3.0)), (1.2, .8, 1.9, (2.0, 1.8, 2.6)), (-1.4, -.2, 1.1, (1.8, 1.5, 1.9)), (.7, -.9, .4, (1.7, 1.3, 1.3)),
                          (2.4, -.2, .3, (1.2, 1.2, 1.1))]),
            ("D", False, [(-1.3, .5, .3, (2.1, 1.5, 1.1)), (1.4, .4, .4, (2.0, 1.4, 1.2)), (.2, -.8, 0, (1.4, 1.0, .7))]),
            ("E", True, [(-2.0, .9, .9, (2.7, 1.9, 2.0)), (1.4, 1.0, 1.4, (2.6, 2.0, 2.6)), (3.7, .2, .3, (1.8, 1.5, 1.4)), (-.4, -1.0, .1, (2.0, 1.4, 1.1)),
                         (-3.8, -.4, .1, (1.6, 1.3, 1.0)), (2.4, -1.6, -.1, (1.3, 1.1, .8))]))
    for n, tide, blocks in spec:
        m = Flora(f"SM_Cliff_{n}")
        rng = m.np
        for i, (x, y, z, size) in enumerate(blocks):
            sz = np.array(size)
            v, q = rock_mesh(rng, sz * 1.12, int(np.clip(sz.max() * 17, 16, 46)), seed_of(m.name) % 997 + i, planes=18, sharp=13, bed=.45, joints=2 if sz.max() > 1.7 else 1)
            v = v + np.array([x, y, z])
            keep = (v[q][:, :, 2].max(1) > -1.0)
            q = q[keep]
            put(m, v, q, rock_colour(v, q, i + 5, tide=0.0 if tide else None, moss=.7))
            hull_of(m, v)
        m.meta = {"group": "Rocks"}
        out.append(m)
    return out
