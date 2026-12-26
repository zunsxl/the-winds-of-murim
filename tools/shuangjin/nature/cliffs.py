"""Rock in place along every surveyed bank tagged cliff. Origin is the city origin.

The survey ground climbs from the shore line in a steep slope. The rock is a skin over exactly that slope, broken into
upright faces and real ledges, always standing proud of the soil and diving under it at the crest.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter, minimum_filter1d, uniform_filter1d

from tools.shuangjin.common.frame import CENTRE, load_city
from tools.shuangjin.nature.geo import Flora, noise3, p2, smooth, unit
from tools.shuangjin.nature.rocks import jointed, planar_uv, rock_colour, vnormals
from tools.shuangjin.survey.geom import seg_dist

CHUNK, STEP, REACH = 42.0, .17, 13.0
# Masonry bastions built by Infrastructure into the bank toe (banks.footings): bank, from s, to s. The rock steps back there.
BASTIONS = (("BK-02", 352, 366), ("BK-02", 326, 340), ("BK-02", 300, 314), ("BK-02", 276, 288), ("BK-03", 218, 236), ("BK-05", 188, 200), ("BK-05", 170, 178))


def bank_frame(bank, step):
    """Even stations along the bank: plan position, inland unit vector, crest height and run."""
    L = np.array(bank["line"], float)
    run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(L[:, :2], axis=0).T))])
    s = np.linspace(0, run[-1], max(8, int(run[-1] / step)))
    P = np.stack([np.interp(s, run, L[:, k]) for k in range(4)], 1)
    w = max(3, int(2.0 / step)) | 1
    ker = np.hanning(w + 2)[1:-1]
    ker /= ker.sum()
    soft = np.stack([np.convolve(np.pad(P[:, k], w // 2, mode="edge"), ker, "valid") for k in range(2)], 1)
    t = unit(np.gradient(soft, axis=0))
    return s, soft, np.stack([-t[:, 1], t[:, 0]], 1), P[:, 2]   # the low side is on the left, so inland is on the right


def profile(ground, P, inland, crest):
    """Height of the soil at each station against distance inland, made monotone and as it lies, and where it stops being a cliff."""
    x = np.arange(-1.2, REACH, .2)
    e, s = P[:, :1] + inland[:, :1] * x, P[:, 1:2] + inland[:, 1:2] * x
    lie = ground.subgrade(e, s)
    g = np.maximum.accumulate(np.where(x < 0, np.minimum(lie, 0), lie), 1)
    ahead = np.concatenate([g[:, 8:], np.repeat(g[:, -1:], 8, 1)], 1) - g   # climb over the next 1.6 m
    gentle = (ahead < 1.0) & (g > np.maximum(.5 * crest[:, None], 1.4))
    k = np.where(gentle.any(1), np.argmax(gentle, 1), len(x) - 1)
    top = np.minimum(np.take_along_axis(g, k[:, None], 1)[:, 0], np.maximum(crest, 1.6) + .3)
    return x, g, np.maximum(top, 1.3), lie


def bed_bank_walk(e, s, h, walk, margin=.66, fade=.4, depth=.10, over=np.inf):
    """Tuck the cliff lip below the paving and its verge, fading out behind the lane walls.

    Sling and Tile lane wall centres are 66 cm beyond the paving. Rock standing more than `over` above the way is a face
    beside it, not a lip, and stays."""
    line = np.array(walk["points"], float)
    wall = walk["width"] / 2 + margin
    reach = wall + fade
    lo, hi = line.min(0) - reach, line.max(0) + reach
    near = (lo[0] < e) & (e < hi[0]) & (lo[1] < s) & (s < hi[1]) & (h > line[:, 2].min() - depth)
    if not near.any():
        return
    x, y = e[near], s[near]
    best, grade = np.full(x.shape, reach), np.zeros_like(x)
    for a, b in zip(line, line[1:]):
        distance, t = seg_dist(a, b, x, y)
        closer = distance < best
        best[closer] = distance[closer]
        grade[closer] = a[2] + (b[2] - a[2]) * t[closer]
    rise = h[near] - grade
    h[near] -= smooth(reach, wall, best) * np.where(rise < over, np.maximum(rise + depth, 0), 0)


def public_ways(city):
    """Every line people walk, with its width: streets and stairs, both bridges and the piers."""
    yield from city["streets"]
    for row in city["crossings"]:
        yield {"points": row["deck"], "width": row["width"]}
    for row in city["piers"]:
        yield {"points": row["line"], "width": row["width"]}


def bed_ways(e, s, h, city):
    """No rock through a public way. A stair needs the depth of a tread as well."""
    for way in public_ways(city):
        bed_bank_walk(e, s, h, way, margin=.20, fade=.50, depth=.30 if way.get("kind") == "stair" else .12, over=1.2)


def bury_ends(ground, s, P, inland, X, H, fade=1.6):
    """Take both ends of a face down under the soil. An end left standing is a torn sheet in the air.

    The soil is read where the rock is, since it may lie far below the crest."""
    away = np.minimum(s - s[0], s[-1] - s)
    near = np.flatnonzero(away < 2 * fade)
    e, n = P[near, 0] + inland[near, 0] * X[:, near], P[near, 1] + inland[near, 1] * X[:, near]
    soil = np.min([ground.subgrade(e + a, n + b) for a, b in ((0, 0), (.6, 0), (-.6, 0), (0, .6), (0, -.6))], 0)   # behind a wall it drops
    H = H.copy()
    H[:, near] -= (1 - smooth(.5 * fade, 2 * fade, away[near])) * np.maximum(H[:, near] - soil + .4, 0)
    return H


def lip_width(x, lie, last, widest=1.7):
    """How far inland the lip may reach at each station. Where the soil falls again behind the crest it stops on the berm,
    short of the edge by the thickness of the garden wall that often stands there."""
    berm = np.maximum.accumulate(np.where(x > last[:, None] - .2, lie, -np.inf), 1)
    fall = lie < berm - .5
    w = np.where(fall.any(1), x[np.argmax(fall, 1)] - last - .85, widest)
    return uniform_filter1d(minimum_filter1d(np.clip(w, .12, widest), 7), 7)


def lowest(x, lie, at):
    """Lowest soil at the back edge, here and at the stations on both sides, so no tooth of the edge stands out."""
    return minimum_filter1d(np.array([np.interp(q, x, z) for q, z in zip(at, lie)]), 5)


def faces():
    from tools.shuangjin.survey import ground
    out = []
    city = load_city()
    for bank in city["banks"]:
        if bank["kind"] != "cliff":
            continue
        s, P, inland, crest = bank_frame(bank, STEP)
        x, g, top, lie = profile(ground, P, inland, crest)
        own = np.minimum(top, g[:, -1]) - .03         # the soil never stands higher than this at a station
        w = int(1.6 / STEP) | 1
        top = np.convolve(np.pad(top, w // 2, mode="edge"), np.ones(w) / w, "valid")
        foot = -1.5
        nv = int(np.clip((top.max() + 1.5) / STEP * 1.35, 24, 150))
        ncap = 9
        f = np.linspace(0, 1, nv)[:, None]
        Z = foot + (top[None] - foot) * f
        S = np.repeat(s[None], nv, 0)
        # inland distance of the soil at any height
        reach = lambda z: np.stack([np.interp(np.minimum(z[:, i], own[i]), g[i] + np.arange(len(x)) * 1e-5, x) for i in range(len(s))], 1)
        wob = 2.6 * noise3(p2(S / 15, Z * 0, 2), 17) + .6 * noise3(p2(S / 4, Z * 0, 6), 18)
        tall = smooth(8, 16, top)[None]
        rng = np.random.default_rng(29)
        edge = np.cumsum(rng.uniform(1.3, 5.2, 14)) - 2.6
        zz = Z + wob
        i = np.clip(np.searchsorted(edge, zz), 1, len(edge) - 1)
        low = np.maximum(edge[i - 1] - wob, foot)
        step_ = .25 + .65 * smooth(-.3, .35, noise3(p2(S / 9, Z / 9, 4), 21))
        inset = reach(Z) * (1 - step_) + reach(low) * step_           # upright faces between ledges, eased in places
        inset = np.minimum(inset, median_filter(inset, (1, 11)))      # no station may notch back alone
        rel = jointed(S, Z, 11, tall)
        tide = Z - .55 + .25 * noise3(p2(S / 2.2, 0 * S, 1), 11)
        rel = rel - .6 * np.exp(-(tide / .5) ** 2) + .7 * (1 - smooth(-1.2, .1, tide))
        rel = rel + .72
        rim = smooth(0, 1.1, top[None] - Z)
        rel = rel * (.3 + .7 * rim) + .1 * (1 - rim)
        ends = smooth(0, 1.6, np.minimum(s, s[-1] - s))[None]
        rel = np.clip(rel, .1, 2.4 + 1.8 * tall) * ends - .35 * (1 - ends)
        for bid, s0, s1 in BASTIONS:
            if bid == bank["id"]:
                a = smooth(s0 - 1.5, s0 + 1, P[:, 1]) * smooth(s1 + 1.5, s1 - 1, P[:, 1]) * (P[:, 0] > 160)
                a = a[None] * smooth(6.6, 5.0, Z)
                rel = rel * (1 - a) + np.clip(rel, -.1, .12) * a
                inset = inset * (1 - a) + reach(Z) * a
        X = inset - rel                                              # distance inland of the rock surface
        H = Z + .1 * noise3(p2(S * .8, Z * .8, 4), 19)
        last = np.maximum(X[-1], reach(Z[-1:])[0] - .25)
        X[-1] = last
        caps_x, caps_z = [], []
        wide = lip_width(x, lie, last)
        for k in range(1, ncap + 1):                                  # the weathered lip, following the soil then under it
            a = k / ncap
            cx = last + wide * a
            # the soil may fall again behind the crest, and the back edge has to go under it there too
            soil = np.array([np.interp(cx[j], x, lie[j]) for j in range(len(s))])
            lift = (.18 + .22 * noise3(p2(s * .9, 0 * s, cx * .9), 20)) * (1 - a) - .55 * smooth(.5, 1, a)
            caps_x.append(cx)
            caps_z.append(np.maximum(soil, top - .5) * (1 - a) + (soil if k < ncap else lowest(x, lie, cx)) * a + lift)
        X, H = np.vstack([X, caps_x]), np.vstack([H, caps_z])
        # even out the spacing down each column so ledge treads carry as much detail as faces
        d = np.concatenate([np.zeros((1, len(s))), np.cumsum(np.hypot(np.diff(X, axis=0), np.diff(H, axis=0)), 0)])
        n = len(X)
        for j in range(len(s)):
            q = np.linspace(0, d[-1, j], n)
            X[:, j], H[:, j] = np.interp(q, d[:, j], X[:, j]), np.interp(q, d[:, j], H[:, j])
        H = bury_ends(ground, s, P, inland, X, H)
        E, N = P[:, 0] + inland[:, 0] * X, P[:, 1] + inland[:, 1] * X
        G = np.stack([E - CENTRE[0], CENTRE[1] - N, H], -1)
        R_, C_ = G.shape[:2]
        gi = np.arange(R_ * C_).reshape(R_, C_)
        quads = lambda i: np.stack([i[:-1, 1:], i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 4)
        V, Q = G.reshape(-1, 3), quads(gi)                            # shade and paint the whole bank so chunks meet
        col = rock_colour(V, Q, 11, tide=0.0, moss=.75)
        stain = np.clip(1.4 * noise3(np.stack([np.repeat(s[None], R_, 0).ravel() * 1.7, V[:, 2] * .12, 0 * V[:, 0]], 1), 23), 0, 1)
        col[:, 0] = np.clip(col[:, 0] + .4 * stain, 0, 1)
        col = col.reshape(R_, C_, 4)
        if bank["id"] == "BK-02":
            # Make the cut after weathering so a buried edge cannot renormalise wear across the whole bank.
            bed_bank_walk(E, N, G[:, :, 2], next(t for t in city["streets"] if t["id"] == "ST-26"))
        bed_ways(E, N, G[:, :, 2], city)
        nrm = vnormals(V, Q).reshape(R_, C_, 3)
        cuts = np.linspace(0, len(s) - 1, max(1, int(round(s[-1] / CHUNK))) + 1).astype(int)
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
            sub = G[:, a:b + 1]
            rows, cols = sub.shape[:2]
            v = sub.reshape(-1, 3)
            q = quads(np.arange(rows * cols).reshape(rows, cols))
            m = Flora(f"SM_CliffFace_{bank['id'].replace('-', '')}_{k + 1:02d}")
            m.raw(v, q, "Rock_Cliff", planar_uv(v, q), col[:, a:b + 1].reshape(-1, 4), nrm[:, a:b + 1].reshape(-1, 3))
            m.meta = {"group": "Rocks", "collision": "complex", "inPlace": True}
            out.append(m)
    return out
