"""Trees grown by space colonisation inside designed crown lobes. Trunk and scaffold limbs are laid out first with the
lean and gnarl of the species, then the twigs compete for the space of each lobe, which leaves real gaps of sky.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from tools.shuangjin.nature import atlas as A
from tools.shuangjin.nature.geo import Flora, fbm3, frames, noise3, smooth, unit


class Skeleton:
    def __init__(self):
        self.p: list = []
        self.par: list[int] = []

    def path(self, pts, parent=-1):
        ids = []
        for q in pts:
            self.p.append(np.asarray(q, float))
            self.par.append(parent)
            parent = len(self.p) - 1
            ids.append(parent)
        return ids


def curve(pts, step):
    """Catmull-Rom through the control points, resampled at about step metres."""
    p = np.asarray(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, 13)[:-1, None]
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.vstack(out + [p[-1:]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    n = max(2, int(round(run[-1] / step)) + 1)
    s = np.linspace(0, run[-1], n)
    return np.stack([np.interp(s, run, out[:, k]) for k in range(3)], 1)


def lobe_points(rng, centre, radii, n, flat=.35, seed=0, shell=.45):
    """Attractors in a lumpy ellipsoid, thinner inside and cut flatter below."""
    v = unit(rng.normal(size=(n * 3, 3)))
    r = shell + (1 - shell) * rng.random(n * 3) ** .6
    r *= 1 + .38 * noise3(v * 1.7 + seed, seed)
    q = v * r[:, None]
    q = q[q[:, 2] > -flat - .25 * rng.random(len(q))][:n]
    return np.asarray(centre) + q * np.asarray(radii)


def colonise(sk: Skeleton, attr, step, infl, kill, rng, trop=(0, 0, 0), inertia=.4, wobble=.25, limit=9000, iters=260):
    attr = np.asarray(attr, float)
    trop = np.asarray(trop, float)
    dirs = {}
    for it in range(iters):
        if not len(attr) or len(sk.p) > limit:
            break
        P = np.array(sk.p)
        d, idx = cKDTree(P).query(attr)
        keep = d > kill
        attr, d, idx = attr[keep], d[keep], idx[keep]
        near = d < (infl if it > 6 else infl * 2.2)
        if not near.any():
            infl *= 1.3
            if infl > 9:
                break
            continue
        acc = np.zeros_like(P)
        np.add.at(acc, idx[near], unit(attr[near] - P[idx[near]]))
        hit = np.unique(idx[near])
        grown = 0
        born = cKDTree(P)
        for i in hit:
            g = unit(acc[i])
            pd = unit(P[i] - P[sk.par[i]]) if sk.par[i] >= 0 else np.array([0, 0, 1.0])
            g = unit(g + inertia * pd + trop + rng.normal(size=3) * wobble)
            q = P[i] + g * step
            if born.query(q)[0] < step * .45:
                continue
            old = dirs.setdefault(int(i), [])
            if any(float(o @ g) > .9 for o in old) or len(old) > 2:
                continue
            old.append(g)
            sk.p.append(q)
            sk.par.append(int(i))
            grown += 1
        if not grown:
            break
    return sk


class Grown:
    """Radii, chains and sway weights for a finished skeleton."""

    def __init__(self, sk, trunk_r, tip_r, gnarl=(.25, .6), seed=0, sway=1.0):
        P, par = np.array(sk.p), np.array(sk.par)
        n = len(P)
        z = np.clip(np.linalg.norm(P - P[0], axis=1) / 2.0, 0, 1)[:, None]
        w = np.stack([noise3(P * gnarl[1] + 9.1 * k, seed + k) for k in range(3)], 1)
        w2 = np.stack([noise3(P * gnarl[1] * 3.3 + 5.1 * k, seed + 7 + k) for k in range(3)], 1)
        self.P = P + (w * gnarl[0] + w2 * gnarl[0] * .33) * z
        self.par = par
        kids = [[] for _ in range(n)]
        for i in range(n):
            if par[i] >= 0:
                kids[par[i]].append(i)
        self.kids = kids
        tips = np.array([0 if k else 1 for k in kids], float)
        for i in range(n - 1, 0, -1):
            tips[par[i]] += tips[i]
        k = math.log(max(tips[0], 2)) / math.log(trunk_r / tip_r)
        self.r = tip_r * tips ** (1 / k)
        self.tips = tips
        self.dist = np.zeros(n)
        for i in range(1, n):
            self.dist[i] = self.dist[par[i]] + np.linalg.norm(self.P[i] - self.P[par[i]])
        flex = np.zeros(n)
        for i in range(1, n):
            flex[i] = flex[par[i]] + (self.dist[i] - self.dist[par[i]]) * min(1.0, .035 / self.r[i])
        self.sway = np.clip(flex / max(np.percentile(flex, 97), 1e-6), 0, 1) ** 1.2 * .8 * sway
        self.joints = np.column_stack([self.P, self.sway])
        self.resampled = {}
        self.chains = []
        done = np.zeros(n, bool)
        for i in range(n):
            if done[i] and i:
                continue
            ch = [par[i], i] if par[i] >= 0 else [i]
            done[i] = True
            j = i
            while kids[j]:
                j = max(kids[j], key=lambda c: tips[c])
                ch.append(j)
                done[j] = True
            if len(ch) > 1:
                self.chains.append(ch)

    def bind(self, ids, run, stations, path, sway):
        """Keep branch junctions and leaf anchors on the rendered wood after resampling."""
        shaft = np.column_stack([path, sway])
        self.joints[ids] = np.column_stack([np.interp(run, stations, q) for q in shaft.T])
        for i, a, b in zip(ids[1:], run, run[1:]):
            self.resampled[i] = (a, b, stations, shaft)

    def attachment(self, i, t):
        """Position and sway along the twig leading to node i. Growth still uses the original skeleton."""
        if i not in self.resampled:
            a, b = self.joints[self.par[i]], self.joints[i]
        else:
            lo, hi, stations, shaft = self.resampled[i]
            at = lo + (hi - lo) * t
            j = min(len(stations) - 1, max(1, int(np.searchsorted(stations, at))))
            a, b = shaft[j - 1], shaft[j]
            t = (at - stations[j - 1]) / (stations[j] - stations[j - 1])
        return a + (b - a) * t



def bark_paint(m: Flora, ids, path, sides, seed, moss):
    """Moss follows the shaded north side, the upper face of limbs and the damp foot, broken by noise."""
    v, c = m.v[-1], m.c[-1]
    out = unit(v - np.repeat(path, sides, 0))
    n = fbm3(v * 1.6, 3, seed)
    low = 1 - smooth(.1, 3.0, v[:, 2])
    k = low * .75 + .35 * out[:, 1] + .45 * np.maximum(out[:, 2], 0) + 1.5 * n - .35
    c[:, 2] = np.clip(k * moss, 0, 1)
    c[:, 1] = np.clip(.2 + .6 * noise3(v * 2.3, seed + 3), 0, 1)


def forks(g, ids, run, path, s, sides):
    """The trunk thickens below the branch, with the strongest rib on the side bearing its weight."""
    right, up, _ = frames(path, bisect=True)
    angle = np.linspace(0, 2 * math.pi, sides + 1)
    ribs = np.zeros((len(s), len(angle)))
    for i, node in enumerate(ids[:-1]):
        for child in g.kids[node]:
            if child == ids[i + 1] or g.r[child] < .045:
                continue
            d = g.P[child] - g.P[node]
            j = int(np.searchsorted(s, run[i]))
            axis = math.atan2(d @ up[j], d @ right[j])
            extent = g.r[node] + .4 * g.r[child]
            shoulder = np.exp(-((s - run[i] + .6 * extent) / (1.55 * extent)) ** 2)
            ribs += .20 * g.r[child] / g.r[node] * shoulder[:, None] * np.maximum(0, np.cos(angle - axis)) ** 6
    return ribs


def wood(m: Flora, g: Grown, *, flare=1.0, lobes=5, ridge=.05, detail=1.0, moss=.6, roots=0, root_len=1.6,
         ground=None, skip_below=0.0, mat="Bark", trunk_sides=26):
    """Skin the skeleton. The trunk carries a flared, buttressed foot and furrowed burls."""
    seed = int(m.np.integers(1 << 20))
    phase = m.np.random(4) * 6.28
    for ci, ch in enumerate(g.chains):
        ids = np.array(ch)
        path, rad, sw = g.joints[ids, :3], g.r[ids], g.joints[ids, 3]
        if ci:  # start inside the parent limb with a collar
            rad[0] = rad[1]
        if rad.max() < skip_below:
            continue
        big = rad.max()
        fat = big > .1
        sides = trunk_sides if ci == 0 else 14 if big > .16 else 9 if big > .07 else 6 if big > .03 else 4 if big > .014 else 3
        ribs = 0
        if fat and len(path) > 2:
            run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
            ring = (.13 if ci == 0 else .2) / detail
            path = curve(path, ring)
            s = np.linspace(0, run[-1], len(path))
            rad, sw = np.interp(s, run, rad), np.interp(s, run, sw)
            # Old wood rounds off abrupt bends and loses girth gradually between heavy limbs.
            thick = smooth(.045, .19, rad)
            for _ in range(3):
                path[1:-1] += .23 * thick[1:-1, None] * np.diff(path, 2, axis=0)
                rad[1:-1] += .23 * thick[1:-1] * np.diff(rad, 2)
            rad *= 1 - .07 * thick * smooth(0, min(2 * big + 1, run[-1]), s)
            ribs = forks(g, ids, run, path, s, sides)
            g.bind(ids, run, s, path, sw)
        elif len(path) > 5 and big < .03:  # fine twigs need fewer rings
            run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
            keep = np.unique(np.concatenate([[0, 1], np.arange(3, len(path) - 1, 2), [len(path) - 1]]))
            path, rad, sw = path[keep], rad[keep], sw[keep]
            g.bind(ids, run, run[keep], path, sw)
        if ci and len(path) > 2:  # swollen collar where a limb leaves the wood
            d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
            R = g.r[ch[0]]
            rad = np.minimum(rad * (1 + .75 * np.exp(-d / (.9 * R + rad[0]))), np.maximum(R * .97, rad))
        rad[-1] *= .55

        def shape(k, a, path=path, rad=rad, ci=ci, fat=fat, ribs=ribs):
            mul = np.ones_like(a) + ribs
            if fat:
                c = np.stack([np.cos(a), np.sin(a), path[k, 2] * .55 + 0 * a], -1)
                mul = mul + .16 * noise3(c * np.array([1.6, 1.6, 1.0]) + ci * 3.1, seed)
                fur = np.sin(a * 9 + 2.4 * noise3(c * np.array([.8, .8, 1.4]), seed + 5) + path[k, 2] * .8)
                mul = mul + ridge * fur * smooth(.1, .3, rad[k])
            if ci == 0:
                h = np.maximum(path[k, 2], 0)
                f = np.exp(-h / (.42 * flare + 1e-6)) * flare
                b = .5 + .5 * np.cos(a * lobes + phase[0] + 1.3 * np.sin(a + phase[1]))
                b2 = .5 + .5 * np.cos(a * 2 + phase[2])
                flute = np.exp(-h / (2.6 * flare + 1e-6)) * .2 * (b ** 1.5 - .35)
                mul = mul + flute + f * (.22 + 1.0 * b ** 2 * (.5 + .7 * b2))
            return mul

        tid = m.tube(path, rad, sides, mat, np.stack([sw, 0 * sw, 0 * sw, 0 * sw], 1), shape=shape if fat or ci == 0 else None,
                     metric=True)
        bark_paint(m, tid, path, sides, seed + 1, moss)
    if roots:
        base_r = g.r[0]
        for i in range(roots):
            a = phase[3] + 2 * math.pi * (i + .6 * m.np.random()) / roots
            L = root_len * (.6 + .8 * m.np.random())
            t = np.linspace(0, 1, 11)
            wig = np.cumsum(m.np.normal(size=11)) * .1
            x = (base_r * .7 + t * L) * np.cos(a + wig * t)
            y = (base_r * .7 + t * L) * np.sin(a + wig * t)
            gz = 0 if ground is None else ground(x, y)
            z = base_r * 1.1 * np.exp(-t * 5.5) - t ** 2 * .16 + gz + .03 * np.sin(t * 9 + i)
            r = base_r * (.44 * (1 - t) ** 1.2 + .05)
            q = np.stack([x, y, z], 1)
            rid = m.tube(q, r, 8, mat, np.zeros((len(q), 4)), metric=True)
            bark_paint(m, rid, q, 8, seed + 1, moss + .2)


def leaf_sites(g: Grown, rng, rmax, per_m, tip_n=3, deadfrac=.06):
    """Stem points on the fine wood: (position, branch direction, sway, node index)."""
    n = len(g.P)
    dead = np.zeros(n, bool)
    for i in range(1, n):
        dead[i] = dead[g.par[i]] or (g.r[i] < .03 and rng.random() < deadfrac * .35)
    pos, d, s, node = [], [], [], []
    for i in range(1, n):
        if g.r[i] > rmax or dead[i]:
            continue
        a, b = g.P[g.par[i]], g.P[i]
        L = np.linalg.norm(b - a)
        k = rng.poisson(per_m * L)
        if not g.kids[i]:
            k += tip_n
        for _ in range(k):
            t = rng.random() if g.kids[i] else .4 + .6 * rng.random()
            joint = g.attachment(i, t)
            pos.append(joint[:3])
            d.append((b - a) / max(L, 1e-6))
            s.append(joint[3])
            node.append(i)
    return np.array(pos), np.array(d), np.array(s), np.array(node)


def crown_normal(P, centres, up=.35):
    """Outward from the nearest lobe centre with a lift toward the sky."""
    C = np.asarray(centres, float)
    d = np.linalg.norm(P[:, None] - C[None], axis=2)
    w = np.exp(-d ** 2 / (d.min(1, keepdims=True) ** 2 + .3))
    c = (w[..., None] * C[None]).sum(1) / w.sum(1, keepdims=True)
    return unit(unit(P - c) + np.array([0, 0, up]))


def crown_depth(P, k=14, reach=1.1):
    """0 on the outside of the foliage, 1 deep inside, from how surrounded each spray is."""
    t = cKDTree(P)
    near = t.query_ball_point(P, reach, return_length=True).astype(float)
    ids = t.query(P, min(k, len(P)))[1]
    lean = np.linalg.norm(P[ids].mean(1) - P, axis=1)
    x = near / np.percentile(near, 90) - 1.1 * lean / np.percentile(lean, 80)
    return smooth(-.35, .75, x)


def spray(m: Flora, P, D, S, N, cells, mat, size, *, lift=.25, spread=.9, droop=.18, fold=.12, rows=2, edge=None,
          edgefrac=.3, up_bias=.0, age=(.15, .75), nblend=.6, scale=(.75, 1.2), flat=0.0, depth=None, pinned=False):
    rng, n = m.np, len(P)
    r = unit(np.cross(D, rng.normal(size=(n, 3))))
    axis = unit(D * (1 - spread * .5) + r * spread + np.array([0, 0, lift]) + N * .35)
    if flat:
        axis[:, 2] *= 1 - flat
        axis = unit(axis)
    side = unit(np.cross(axis, np.array([0, 0, 1.0]) + rng.normal(size=(n, 3)) * (.55 if not flat else .18)))
    k = rng.integers(0, len(cells), n)
    R = np.array(cells)[k]
    sz = np.tile(np.asarray(size, float), (n, 1))
    dep = crown_depth(P) if depth is None else depth
    if edge is not None:
        use = rng.random(n) < edgefrac + .5 * (dep < .15)
        R = np.where(use[:, None], np.array(edge[0])[rng.integers(0, len(edge[0]), n)], R)
        sz = np.where(use[:, None], np.asarray(edge[1], float), sz)
    sz = sz * rng.uniform(*scale, (n, 1))
    clump = np.clip(.5 + .8 * noise3(P * .55, 31), 0, 1)
    g = np.clip(age[0] + (age[1] - age[0]) * (clump * .6 + .4 * rng.random(n)), 0, 1)
    c0 = np.stack([0 * S if pinned else S, g, dep, 0 * S], 1)
    # A pinned spray hangs from a cane that stands still, so its tip plays as freely beside the path as high in the crown.
    c1 = np.stack([.62 + .38 * S if pinned else np.clip(S + .2, 0, 1), g, dep * .85, 0 * S], 1)
    flipu = rng.random(n) < .5
    R = np.where(flipu[:, None], R[:, [2, 1, 0, 3]], R)
    m.cards(P, axis, side, sz, R, mat, c0, c1, bend=droop, fold=fold, rows=rows, normals=N, nblend=nblend, camber=.15)


# Where the main tuft begins on each bamboo spray of the atlas: across the card and up it, both from 0 to 1.
TUFTS = np.array([(.49, .61), (.50, .61), (.52, .61), (.42, .61), (.48, .62), (.50, .62), (.40, .60), (.38, .60),
                  (.51, .43), (.51, .43), (.59, .42), (.48, .43)])
BLADE = (.621, .040)  # solid green near the base of the blade, where flutter is quiet


def on_card(grid, s, t):
    """Values at s across and t up a card, between those of its corners. grid: rows by columns by values."""
    rows, cols = grid.shape[0] - 1, grid.shape[1] - 1
    r, c = np.minimum((t * rows).astype(int), rows - 1), np.minimum((s * cols).astype(int), cols - 1)
    y, x = (t * rows - r)[:, None], (s * cols - c)[:, None]
    return (grid[r, c] * (1 - x) + grid[r, c + 1] * x) * (1 - y) + (grid[r + 1, c] * (1 - x) + grid[r + 1, c + 1] * x) * y


def spray_stems(m: Flora, n, rows=2, radii=(.005, .0035), apart=.3):
    """A modelled stem under each of the n bamboo sprays just laid by spray() that stands alone, along the hairline painted on its card.

    From a few metres off the painted line is thinner than a pixel, and the tuft at its end hangs in the open sky. The root of the
    stem has no sway, like the cane and its twigs. Its end has the sway of the card there, so it holds twig and tuft together.
    A spray stands alone when fewer than four others have their leaves within `apart` metres."""
    cards, colour, normal = m.v[-1].reshape(n, rows + 1, -1, 3), m.c[-1].reshape(n, rows + 1, -1, 4), m.nrm[-1][1].reshape(n, rows + 1, -1, 3)
    corner = np.concatenate(m.fuv[-n * rows * (cards.shape[2] - 1):]).reshape(n, -1, 2)
    middle = (corner.min(1) + corner.max(1)) / 2
    cell = np.floor((1 - middle[:, 1]) * 4).astype(int) * 4 + np.floor(middle[:, 0] * 4).astype(int)
    flipped = corner[:, 0, 0] > corner[:, 1, 0]      # half of the cards show their picture mirrored
    leaves = np.array([on_card(card, np.array([.5]), np.array([.75]))[0] for card in cards])
    alone = cKDTree(leaves).query(leaves, k=5)[0][:, 4] > apart
    for i in np.flatnonzero(alone):
        across, up = TUFTS[cell[i]]
        across = 1 - across if flipped[i] else across
        s, t = .5 + (across - .5) * np.array([0, .25, 1]), np.array([0, .5, 1]) * up
        c = on_card(colour[i], s, t)
        # The wind shader squares the painted weight. Interpolate that displacement on the spray.
        c[0, 0] = 0
        c[1:, 0] = np.sqrt(on_card(colour[i, :, :, :1] ** 2, s[1:], t[1:])[:, 0])
        m.tube(on_card(cards[i], s, t), np.linspace(*radii, 3), 3, "Leaf_Bamboo", c, uvo=(0, 0), cap=False)
        m.nrm.append((m.count - 9, np.repeat(unit(on_card(normal[i], s, t)), 3, 0)))
        # Keep the three facets distinct when U is stored at half precision.
        m.fuv[-6:] = [np.asarray(uv) * (.08, .04) + BLADE for uv in m.fuv[-6:]]


def trunk_hull(m: Flora, g: Grown, height=4.0, step=1.5):
    ch = np.array(g.chains[0])
    P, r = g.P[ch], g.r[ch]
    d = g.dist[ch]
    s = 0.0
    while s < min(height, d[-1]) - .3:
        pts = []
        for q in (s, min(s + step, d[-1])):
            c = np.array([np.interp(q, d, P[:, k]) for k in range(3)])
            rr = float(np.interp(q, d, r)) * (1.25 if q == 0 else 1.0)
            if q == 0:
                c[2] -= .2
            pts += [c + [rr * math.cos(a), rr * math.sin(a), 0] for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)]
        m.hull_points(pts)
        s += step


# -- species ----------------------------------------------------------------------------------------------------
def _limbs(sk, trunk_ids, limbs, step, rng, laterals=(1.1, .9, .35)):
    """limbs: (fraction along the trunk, control points relative to the attachment). Each limb throws alternating
    side branches (length, spacing, rise), so foliage hangs off a real scaffold rather than a row of upright shoots."""
    for f, rel in limbs:
        i = trunk_ids[int(f * (len(trunk_ids) - 1))]
        o = sk.p[i]
        pts = curve([o] + [o + np.asarray(q, float) for q in rel], step)[1:]
        ids = sk.path(pts, i)
        L, gap, rise = laterals
        if not L:
            continue
        every, sgn = max(2, int(gap / step)), 1
        for k in range(every, len(ids) - 1, every):
            t = unit(pts[k] - pts[k - 1])
            sd = unit(np.cross(t, [0, 0, 1.0])) * sgn
            sgn = -sgn
            length = L * rng.uniform(.6, 1.3) * (1.15 - .5 * k / len(ids))
            a = pts[k] + length * .5 * unit(sd * .8 + t * .6 + np.array([0, 0, rise * rng.uniform(-.3, 1.6)]))
            b = a + length * .6 * unit(sd * .7 + t * .7 + rng.normal(size=3) * .35 + np.array([0, 0, .1]))
            sk.path(curve([pts[k], a, b], step)[1:], ids[k])


def broadleaf(name, trunk, limbs, lobes, *, r=.42, tip=.011, step=.27, dens=330, gnarl=(.3, .55), leaf="Leaf_Broad",
              cells=A.BROAD, size=(.66, .66), esize=(.55, .55), per_m=3.0, rmax=.036, tip_n=2, moss=.7, roots=7, flare=1.0,
              infl=1.5, kill=.36, trop=(0, 0, .06), age=(.15, .7), dead=.08, sway=1.0, ridge=.045, spray_kw=None,
              root_len=1.7, detail=1.0, limit=9000, grow=1.22, laterals=(1.5, .8, .3)):
    m = Flora(name)
    rng = m.np
    sk = Skeleton()
    ids = sk.path(curve(trunk, step))
    _limbs(sk, ids, limbs, step, rng, laterals)
    att = []
    for k, (c, rad) in enumerate(lobes):
        rad = np.asarray(rad) * grow
        vol = float(np.prod(rad)) ** (2 / 3)
        att.append(lobe_points(rng, c, rad, int(dens * vol), seed=k + 3))
    colonise(sk, np.vstack(att), step, infl, kill, rng, trop, limit=limit)
    g = Grown(sk, r, tip, gnarl, int(rng.integers(999)), sway)
    wood(m, g, flare=flare, moss=moss, roots=roots, ridge=ridge, root_len=root_len, detail=detail)
    P, D, S, node = leaf_sites(g, rng, rmax, per_m, tip_n, dead)
    if len(P):
        N = crown_normal(P, [c for c, _ in lobes])
        kw = dict(edge=(cells["edge"], esize), age=age)
        kw.update(spray_kw or {})
        spray(m, P, D, S, N, cells["full"], leaf, size, **kw)
    trunk_hull(m, g)
    m.grown = g
    m.crown = float(np.percentile(np.linalg.norm(g.P[:, :2], axis=1), 96))
    return m


def camphor():
    """Old bank camphor. A is the leaning tree of the arrival view, its crown carried out over the water on +x."""
    out = []
    out.append(broadleaf(
        "SM_Tree_Camphor_A", [(0, 0, -.2), (.35, .1, 1.3), (1.25, -.1, 2.9), (2.0, .25, 4.6), (2.3, .1, 6.2)],
        [(.62, [(1.3, .5, .9), (3.0, .3, 1.3), (4.7, 1.0, 1.2), (6.2, .7, .8)]),
         (.74, [(-1.1, -.7, 1.0), (-2.6, -1.2, 1.9), (-3.8, -.9, 2.8)]),
         (.86, [(.8, -1.4, .9), (1.6, -3.1, 1.3), (2.9, -4.2, 1.5)]),
         (.92, [(-.3, 1.4, 1.1), (.1, 2.9, 1.9), (-.7, 4.0, 2.7)]),
         (1.0, [(.9, .1, 1.3), (1.6, .7, 2.7), (2.6, .4, 3.8)])],
        [((7.4, .9, 6.3), (2.2, 2.0, 1.0)), ((5.0, 1.6, 7.7), (1.9, 1.7, .95)), ((-1.9, -.9, 7.6), (2.0, 1.8, 1.1)),
         ((4.4, -3.6, 6.9), (2.1, 1.7, .95)), ((1.4, 4.1, 8.9), (2.0, 1.8, 1.05)), ((4.7, .7, 10.4), (2.2, 2.0, 1.15)),
         ((1.0, -.6, 9.6), (1.7, 1.6, .9))],
        r=.52, dens=340, gnarl=(.42, .55), roots=9, flare=1.15, root_len=2.6, moss=.85, per_m=2.5, tip_n=2))
    out.append(broadleaf(
        "SM_Tree_Camphor_B", [(0, 0, -.2), (-.15, .2, 1.1), (.2, .1, 2.3), (.1, -.2, 3.4)],
        [(.85, [(1.2, .5, 1.1), (2.4, .9, 2.4), (3.6, .6, 3.2)]), (.9, [(-1.0, .9, 1.2), (-2.3, 1.3, 2.5), (-3.3, 2.0, 3.3)]),
         (1.0, [(-.6, -1.2, 1.3), (-1.0, -2.4, 2.7), (-1.7, -3.2, 3.5)]), (1.0, [(.4, .1, 1.6), (.2, .5, 3.4), (.7, .6, 5.0)]),
         (.75, [(1.2, -1.0, .6), (2.7, -1.9, 1.2)])],
        [((3.9, .7, 7.0), (1.7, 1.6, .95)), ((-3.3, 2.0, 7.0), (1.7, 1.6, .95)), ((-1.7, -3.2, 7.2), (1.8, 1.5, .9)),
         ((.8, .7, 9.0), (2.0, 1.9, 1.1)), ((3.0, -2.3, 5.2), (1.5, 1.4, .75)), ((-1.2, .3, 8.2), (1.4, 1.4, .8))],
        r=.44, gnarl=(.34, .6), roots=8, per_m=3.2, tip_n=4))
    out.append(broadleaf(
        "SM_Tree_Camphor_C", [(0, 0, -.2), (.2, -.1, 1.4), (-.1, .15, 3.0), (.35, .3, 4.8), (.2, .1, 6.6), (.6, .2, 8.2)],
        [(.4, [(-1.1, .4, 1.4), (-1.9, .9, 3.0), (-2.4, .6, 4.6)]), (.55, [(1.4, -.6, .8), (2.7, -1.1, 1.5)]),
         (.72, [(-.4, -1.3, .9), (-.6, -2.4, 1.7)]), (.82, [(.8, 1.2, .8), (1.3, 2.3, 1.5)])],
        [((-2.6, .7, 7.8), (1.6, 1.5, 1.1)), ((3.1, -1.2, 6.2), (1.5, 1.4, .8)), ((-.6, -2.6, 7.6), (1.4, 1.5, .9)),
         ((1.8, 2.6, 8.4), (1.5, 1.5, .9)), ((.7, .1, 10.2), (1.8, 1.7, 1.2))],
        r=.36, gnarl=(.3, .6), roots=7, per_m=3.2, tip_n=4))
    return out


def willow_one(name, trunk, limbs, r=.34, moss=.7, strands=1500, seed=0):
    m = Flora(name)
    rng = m.np
    sk = Skeleton()
    ids = sk.path(curve(trunk, .27))
    _limbs(sk, ids, limbs, .27, rng, (1.5, .7, .5))
    P0 = np.array(sk.p)
    tips = np.array([np.array(sk.p[i]) for i in range(len(sk.p)) if i not in set(sk.par)])
    tips = tips[tips[:, 2] > 2.5]
    att = [lobe_points(rng, t + unit(np.array([t[0], t[1], 0])) * .4, (1.0, 1.0, .55), 130, seed=k) for k, t in enumerate(tips)]
    colonise(sk, np.vstack(att), .27, 1.4, .34, rng, (0, 0, .03))
    g = Grown(sk, r, .01, (.34, .6), int(rng.integers(999)))
    wood(m, g, flare=.9, moss=moss, roots=7, root_len=1.5, ridge=.07)
    P, D, S, _ = leaf_sites(g, rng, .032, 3.0, 2, .05)
    keep = rng.permutation(len(P))[:strands]
    P, D, S = P[keep], D[keep], S[keep]
    c = P0[P0[:, 2] > 2.5].mean(0)
    out = unit((P - c) * np.array([1, 1, 0]))
    dist = np.linalg.norm((P - c)[:, :2], axis=1)
    edge = smooth(.4, .95, dist / np.percentile(dist, 95))
    clear = 1.0 + 1.1 * rng.random(len(P)) ** 2 + 1.4 * (1 - edge)
    want = np.minimum((P[:, 2] - clear) * (.45 + .55 * rng.random(len(P)) ** .7), 1.2 + 3.6 * edge)
    curtain = noise3(P * np.array([.9, .9, 0]), 5)
    want *= np.clip(.75 + .9 * curtain, .18, 1.1)
    strand, end = np.array(A.WILLOW["strand"]), np.array(A.WILLOW["end"])
    clump = np.clip(.45 + .6 * noise3(P * .5, 41), 0, 1)
    dep = np.clip(.75 * (1 - edge) + .2 * rng.random(len(P)), 0, 1)
    N0 = unit(out + np.array([0, 0, .5]))
    yaw = rng.random(len(P)) * math.pi
    side = np.stack([np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
    base, axis = P.copy(), unit(out * .75 + D * .35 + np.array([0, 0, .15]))
    total = np.maximum(want, .3)
    lean = noise3(P * .7, 77)[:, None] * np.array([.09, .05, 0])
    seg, k, n = .35, 0, len(P)
    cell = rng.integers(0, 4, n)
    turn = (rng.integers(0, 4, n) - 1.5)[:, None] * .18  # a strand seen edge on turns its face again within a few links
    half = .21 * rng.uniform(.75, 1.15, (n, 1))
    count = np.maximum(1, np.round(want / seg)).astype(int) * (want > .15)
    side = unit(side - axis * np.sum(side * axis, 1, keepdims=True))
    flex = (1 - S) * (.18 + .79 * smooth(.25, 2.25, total))
    while (count > k).any():
        # Share the rim and wind weight between links. The whole strand uses one atlas column,
        # including its tuft, so the seasonal mask cannot leave a disconnected end hanging.
        act, last = count > k, count == k + 1
        j = k % 3
        R = strand[cell]
        dv = (R[:, 3] - R[:, 1]) / 3
        R = np.stack([R[:, 0], R[:, 1] + dv * j, R[:, 2], R[:, 1] + dv * (j + 1)], 1)
        x0, y0, x1, y1 = np.where(last[:, None], end[cell], R)[act].T
        uv = np.stack([x0, y0, x1, y0, x1, y1, x0, y1], 1).reshape(-1, 4, 2)
        nxt = unit(axis * .66 + np.array([0, 0, -.62]) + lean * .3 + rng.normal(size=(n, 3)) * .035)
        tip = base + unit(axis + nxt) * seg
        across = unit(side - nxt * np.sum(side * nxt, 1, keepdims=True) + turn * np.cross(nxt, side))
        v = np.stack([base - side * half, base + side * half, tip + across * half, tip - across * half], 1)[act]
        normal = [unit(.7 * N0 + .3 * np.cross(a, b)) for a, b in ((side, axis), (across, nxt))]
        paint = [np.stack([S + flex * q / np.maximum(1, count), clump, dep, 0 * S], 1) for q in (k, k + 1)]
        cols = np.stack(paint, 1)[act][:, [0, 0, 1, 1]]
        nrms = np.stack(normal, 1)[act][:, [0, 0, 1, 1]]
        m.raw(v.reshape(-1, 3), np.arange(4 * len(v)).reshape(-1, 4), "Leaf_Willow", uv, cols.reshape(-1, 4), nrms.reshape(-1, 3))
        base, side, axis, k = tip, across, nxt, k + 1
    trunk_hull(m, g, 3.0)
    m.grown, m.crown = g, float(np.percentile(np.linalg.norm(g.P[:, :2], axis=1), 96))
    return m


def willow():
    return [
        willow_one("SM_Tree_Willow_A", [(0, 0, -.2), (.4, .1, 1.2), (.9, 0, 2.5), (1.0, .2, 3.6)],
                   [(.7, [(1.3, .4, 1.5), (2.7, .7, 2.6), (3.9, .9, 2.5)]), (.85, [(-1.0, .5, 1.7), (-2.4, 1.0, 2.7), (-3.4, 1.4, 2.5)]),
                    (1.0, [(.3, 1.0, 1.6), (.5, 2.5, 2.9), (.8, 3.6, 2.9)]), (1.0, [(.2, -.8, 1.9), (.6, -2.2, 3.2), (.5, -3.4, 3.1)]),
                    (1.0, [(-.3, 0, 1.6), (-.6, .3, 3.2), (-1.3, .2, 4.2)])], r=.38, strands=2300),
        willow_one("SM_Tree_Willow_B", [(0, 0, -.2), (-.2, .2, 1.4), (.1, .3, 2.8), (-.2, .1, 4.4)],
                   [(.65, [(-1.0, -.6, 1.5), (-2.1, -1.2, 2.7), (-3.0, -1.6, 2.9)]), (.8, [(.9, -.6, 1.5), (2.1, -1.2, 2.6), (2.9, -1.5, 2.4)]),
                    (1.0, [(.3, .9, 1.3), (.9, 2.1, 2.3), (1.3, 3.0, 2.1)]), (1.0, [(-.5, .4, 1.5), (-1.4, 1.2, 2.5), (-2.2, 1.7, 2.4)])],
                   r=.3, strands=2000),
        willow_one("SM_Tree_Willow_C", [(0, 0, -.2), (.9, -.1, .9), (2.1, .1, 1.6), (3.0, 0, 2.7), (3.3, .1, 4.0)],
                   [(.72, [(1.2, .6, 1.2), (2.5, .9, 1.9), (3.4, 1.4, 1.6)]), (.85, [(.5, -1.2, 1.5), (1.0, -2.4, 2.2), (1.2, -3.2, 1.9)]),
                    (1.0, [(-.8, .5, 1.5), (-1.9, .9, 2.4), (-2.9, .8, 2.3)]), (1.0, [(.6, .3, 1.6), (1.4, .4, 2.6), (2.3, 0, 2.6)])],
                   r=.34, strands=2000, moss=.85)]


def pine_one(name, trunk, limbs, pads, *, r=.34, seed=0, lat=(1.0, .7, .2)):
    m = Flora(name)
    rng = m.np
    sk = Skeleton()
    ids = sk.path(curve(trunk, .24))
    _limbs(sk, ids, limbs, .24, rng, lat)
    att = [lobe_points(rng, c, np.asarray(q) * 1.25, int(420 * float(np.prod(q)) ** (2 / 3)), flat=.25, seed=k, shell=.3)
           for k, (c, q) in enumerate(pads)]
    colonise(sk, np.vstack(att), .22, 1.3, .3, rng, (0, 0, .05), wobble=.45)
    g = Grown(sk, r, .011, (.36, .75), int(rng.integers(999)), .7)
    wood(m, g, flare=.9, lobes=4, moss=.5, roots=6, root_len=1.8, ridge=.06)
    P, D, S, _ = leaf_sites(g, rng, .032, 8.5, 5, .1)
    N = crown_normal(P, [c for c, _ in pads], .6)
    up = unit(D * .55 + np.array([0, 0, .75]) + N * .3)
    dep = crown_depth(P, reach=.7)
    spray(m, P, up, S, N, A.PINE["full"], "Leaf_Pine", (.36, .36), lift=.35, spread=.65, droop=.05, fold=.0, rows=1,
          age=(.1, .6), nblend=.7, scale=(.7, 1.15), depth=dep)
    k = rng.random(len(P)) < .45
    axis = unit(np.cross(up[k], rng.normal(size=(k.sum(), 3))))
    size = np.full((k.sum(), 2), .33) * rng.uniform(.8, 1.2, (k.sum(), 1))
    gcol = np.stack([S[k], .1 + .5 * rng.random(k.sum()), dep[k], 0 * S[k]], 1)
    # These sprays radiate from the centre of the cell. Seat that centre directly on the twig.
    m.cards(P[k] - axis * size[:, 1:] / 2, axis, np.cross(axis, up[k]), size,
            np.array(A.PINE["radial"])[rng.integers(0, 4, k.sum())], "Leaf_Pine", gcol, gcol, rows=1, normals=N[k], nblend=.7)
    trunk_hull(m, g, 3.0)
    m.grown, m.crown = g, float(np.percentile(np.linalg.norm(g.P[:, :2], axis=1), 96))
    return m


def pine():
    return [
        pine_one("SM_Tree_Pine_A", [(0, 0, -.2), (-.5, .1, 1.0), (-.2, .3, 2.1), (.8, .1, 3.2), (1.3, -.2, 4.6), (.9, -.1, 5.9), (1.5, .1, 7.2)],
                 [(.38, [(-1.1, .3, .5), (-2.3, .6, .4), (-3.4, .5, .7)]), (.55, [(1.3, .6, .3), (2.8, .9, .3), (4.1, 1.3, .1)]),
                  (.68, [(.5, -1.3, .4), (1.1, -2.7, .4)]), (.8, [(-1.1, .9, .3), (-2.3, 1.4, .5)])],
                 [((-2.9, .6, 3.4), (1.6, 1.3, .42)), ((4.0, 1.1, 4.2), (1.8, 1.4, .42)), ((2.0, -2.5, 5.4), (1.5, 1.4, .4)),
                  ((-1.2, 1.2, 6.4), (1.5, 1.3, .4)), ((1.5, .1, 7.9), (1.9, 1.7, .55))], r=.36),
        pine_one("SM_Tree_Pine_B", [(0, 0, -.2), (.7, .1, .7), (1.7, -.1, 1.4), (2.3, .1, 2.5), (2.0, .2, 3.6), (2.6, 0, 4.7)],
                 [(.45, [(1.1, .9, .2), (2.4, 1.3, .0), (3.6, 1.4, -.3)]), (.62, [(-1.0, -.6, .6), (-2.2, -.9, .8)]),
                  (.8, [(1.2, -.9, .2), (2.5, -1.3, .1)])],
                 [((4.5, 1.3, 1.9), (1.7, 1.3, .38)), ((-.1, -.9, 3.6), (1.5, 1.2, .38)), ((4.4, -1.1, 4.2), (1.5, 1.3, .38)),
                  ((2.5, .1, 5.3), (1.7, 1.5, .5))], r=.32),
        pine_one("SM_Tree_Pine_C", [(0, 0, -.2), (.1, .3, 1.7), (-.4, .1, 3.4), (.2, -.2, 5.2), (-.1, .1, 7.0), (.3, .1, 8.8)],
                 [(.5, [(1.2, .2, .4), (2.4, .4, .3)]), (.62, [(-1.1, -.7, .4), (-2.3, -1.1, .3)]), (.75, [(.4, 1.3, .3), (.6, 2.4, .4)]),
                  (.86, [(-.9, .6, .3), (-1.8, .9, .4)])],
                 [((2.3, .4, 5.6), (1.4, 1.2, .36)), ((-2.3, -1.1, 6.4), (1.5, 1.2, .38)), ((.6, 2.2, 7.4), (1.3, 1.2, .36)),
                  ((-1.5, .8, 8.6), (1.2, 1.1, .35)), ((.4, .1, 9.5), (1.5, 1.4, .5))], r=.3)]


def fruit(m: Flora, P, S, n, rad=.046):
    """Persimmons with a four-lobed calyx, hung a hand below the twig."""
    rng = m.np
    pick = rng.permutation(len(P))[:n]
    ang = np.linspace(0, 2 * math.pi, 8, endpoint=False)
    prof = [(0.35, .62), (.9, .42), (1.0, 0), (.78, -.5), (.25, -.72)]
    for i in pick:
        q = P[i] + np.array([rng.normal() * .04, rng.normal() * .04, -.07 - .05 * rng.random()])
        rr = rad * rng.uniform(.85, 1.2)
        v = [[q[0] + a * rr * math.cos(t), q[1] + a * rr * math.sin(t), q[2] + b * rr] for a, b in prof for t in ang]
        f = [(k * 8 + j, (k + 1) * 8 + j, (k + 1) * 8 + (j + 1) % 8, k * 8 + (j + 1) % 8) for k in range(4) for j in range(8)]
        s = float(np.clip(S[i] + .15, 0, 1))
        c = lambda k, j: (.006 + .026 * j / 8, .006 + .026 * k / 4)  # ripe skin patch in the persimmon atlas
        uv = [np.array([c(k, j), c(k + 1, j), c(k + 1, j + 1), c(k, j + 1)]) for k in range(4) for j in range(8)]
        ring = np.array(v)
        ids = m.raw(v, f, "Leaf_Persimmon", uv, (s, .15, .1, 0), unit(ring - q))
        for cap in (np.arange(8), np.arange(39, 31, -1)):
            m.faces.append(tuple((ids.start + cap).tolist()))
            m.fuv.append(.019 + (ring[cap, :2] - q[:2]) * (.012 / rr))
            m.fmat.append(m.slot("Leaf_Persimmon"))
        # A dry, folded calyx cups the fruit. The stalk inherits the branch weight at its upper end.
        top = q + np.array([0, 0, .62 * rr])
        span = np.where(np.arange(8) % 2, .43, .88)
        edge = np.stack([np.cos(ang) * span, np.sin(ang) * span, .75 - .37 * span], 1)
        cv = np.vstack([top, q + rr * edge])
        fan = np.array([(0, 1 + j, 1 + (j + 1) % 8) for j in range(8)])
        m.raw(cv, fan, "Bark", cv[fan, :2] - q[:2], (s, .1, .4, 0))
        m.tube([top, P[i]], [.0035, .004], 3, "Bark", [(s, 0, 0, 0), (S[i], 0, 0, 0)], cap=False)


def persimmon():
    out = []
    spec = [
        ("SM_Tree_Persimmon_A", [(0, 0, -.2), (.15, .05, .8), (-.05, .1, 1.7)],
         [(.8, [(1.1, .3, .9), (2.2, .2, 1.3), (3.3, .6, 1.4)]), (.9, [(-.9, .7, .9), (-2.0, 1.2, 1.5), (-2.8, 1.2, 1.7)]),
          (1.0, [(-.3, -1.1, 1.0), (-.8, -2.2, 1.5)]), (1.0, [(.2, .3, 1.2), (.5, .9, 2.3), (.3, 1.4, 3.1)]), (.95, [(.8, -.8, 1.1), (1.9, -1.5, 1.9)])],
         [((2.7, .3, 3.2), (1.5, 1.2, .75)), ((-2.2, 1.1, 3.4), (1.4, 1.2, .75)), ((-.7, -2.0, 3.3), (1.3, 1.2, .75)),
          ((.3, 1.1, 4.5), (1.5, 1.4, .8)), ((1.6, -1.4, 3.8), (1.2, 1.1, .7))], .2, 150),
        ("SM_Tree_Persimmon_B", [(0, 0, -.2), (-.25, .1, .9), (-.7, .1, 1.7), (-.8, .2, 2.4)],
         [(.7, [(1.0, .5, .8), (2.0, .7, 1.2)]), (.9, [(-1.0, -.3, .6), (-2.2, -.2, .9), (-3.0, .2, .8)]), (1.0, [(.1, -.9, 1.0), (.6, -1.9, 1.6)]),
          (1.0, [(0, .8, 1.1), (.2, 1.7, 1.9)])],
         [((1.2, .8, 3.0), (1.3, 1.2, .7)), ((-3.2, 0, 3.2), (1.4, 1.2, .7)), ((-.2, -1.8, 3.8), (1.4, 1.2, .75)), ((-.6, 1.7, 4.2), (1.4, 1.3, .8))], .19, 120),
        ("SM_Tree_Persimmon_C", [(0, 0, -.2), (.05, -.1, 1.2), (.2, 0, 2.3), (.1, .1, 3.3)],
         [(.6, [(-.9, .4, .8), (-1.7, .8, 1.4)]), (.75, [(.9, -.6, .7), (1.8, -.9, 1.1)]), (1.0, [(.3, .7, .9), (.7, 1.4, 1.6)]), (1.0, [(-.4, -.6, 1.1), (-.8, -1.2, 2.0)])],
         [((-1.6, .7, 3.4), (1.2, 1.1, .7)), ((1.8, -.8, 3.5), (1.2, 1.1, .7)), ((.6, 1.3, 4.7), (1.2, 1.2, .8)), ((-.6, -1.0, 5.1), (1.2, 1.2, .8))], .17, 100)]
    for name, trunk, limbs, lobes, r, n in spec:
        m = broadleaf(name, trunk, limbs, lobes, r=r, tip=.008, step=.22, gnarl=(.26, .8), leaf="Leaf_Persimmon", cells=A.PERSIMMON,
                      size=(.52, .52), esize=(.44, .44), dens=300, infl=1.3, kill=.3, per_m=3.4, tip_n=3, roots=5, root_len=.8, flare=.7,
                      dead=.12, age=(.2, 1.0), grow=1.2, laterals=(1.0, .6, .25), trop=(0, 0, .02))
        P, D, S, _ = leaf_sites(m.grown, m.np, .02, 1.0, 1, .1)
        fruit(m, P, S, n)
        out.append(m)
    return out


def maple():
    out = []
    spec = [
        ("SM_Tree_Maple_A", [(0, 0, -.2), (.2, 0, .8), (.1, .2, 1.8), (.4, .1, 2.8)],
         [(.35, [(-.7, .4, 1.2), (-1.5, .8, 2.6), (-2.2, .9, 3.2)]), (.7, [(1.1, .2, .8), (2.3, .5, 1.2), (3.2, .4, 1.1)]),
          (1.0, [(-.2, -.9, 1.0), (-.6, -2.0, 1.7)]), (1.0, [(.2, .6, 1.2), (0, 1.2, 2.5)])],
         [((-1.9, .8, 3.7), (1.6, 1.4, .4)), ((2.6, .5, 3.5), (1.7, 1.4, .36)), ((-.3, -1.9, 4.6), (1.6, 1.4, .4)), ((.4, 1.2, 5.6), (1.7, 1.6, .5)),
          ((1.4, -.8, 5.0), (1.3, 1.2, .36))], .19),
        ("SM_Tree_Maple_B", [(0, 0, -.2), (-.3, .2, 1.0), (-.2, .1, 2.2), (-.6, 0, 3.4), (-.4, .2, 4.6)],
         [(.45, [(1.0, -.4, .7), (2.1, -.6, 1.0)]), (.62, [(-1.0, .6, .6), (-2.2, .9, .8)]), (.8, [(.3, 1.1, .6), (.7, 2.2, .8)]), (.9, [(-.2, -1.0, .6), (-.4, -2.0, .9)])],
         [((1.7, -.5, 3.2), (1.5, 1.3, .36)), ((-2.3, .9, 3.9), (1.6, 1.4, .36)), ((.1, 1.9, 4.8), (1.5, 1.4, .36)), ((-.8, -1.8, 5.2), (1.5, 1.3, .36)),
          ((-.4, .2, 6.2), (1.6, 1.5, .5))], .18),
        ("SM_Tree_Maple_C", [(0, 0, -.2), (.4, .1, .6), (.9, 0, 1.4)],
         [(.6, [(-.8, .5, 1.1), (-1.7, .9, 1.9)]), (1.0, [(.9, .3, 1.0), (2.0, .5, 1.5)]), (1.0, [(-.1, -.9, 1.1), (.2, -1.9, 1.7)]), (1.0, [(0, .5, 1.4), (-.2, .9, 2.7)])],
         [((-1.1, .9, 2.9), (1.4, 1.2, .36)), ((2.8, .5, 3.0), (1.4, 1.2, .36)), ((1.0, -1.8, 3.4), (1.4, 1.2, .36)), ((.7, .8, 4.3), (1.4, 1.3, .42))], .15)]
    for name, trunk, limbs, lobes, r in spec:
        out.append(broadleaf(name, trunk, limbs, lobes, r=r, tip=.007, step=.2, gnarl=(.2, .8), leaf="Leaf_Maple", cells=A.MAPLE, size=(.58, .58),
                             esize=(.48, .48), dens=330, infl=1.2, kill=.28, per_m=5.0, tip_n=4, roots=5, root_len=.8, flare=.7, age=(.2, .85),
                             laterals=(1.0, .55, .1), trop=(0, 0, -.02), spray_kw=dict(flat=.55, lift=.05, droop=.22, spread=.8, nblend=.5)))
    return out


def bare():
    """Late-leafing zelkova: the winter tracery is the point, a few small leaves hang on."""
    out = []
    spec = [
        ("SM_Tree_Bare_A", [(0, 0, -.2), (.15, .1, 1.3), (-.1, .1, 2.7)],
         [(.85, [(1.0, .4, 1.6), (1.9, .7, 3.3), (2.5, 1.0, 4.8)]), (.95, [(-.9, .6, 1.7), (-1.8, 1.0, 3.4), (-2.6, 1.5, 4.7)]),
          (1.0, [(.1, -.8, 1.8), (.3, -1.6, 3.6), (.8, -2.3, 5.0)]), (1.0, [(-.3, .3, 1.9), (-.2, .7, 4.0), (.2, .9, 6.0)])],
         [((2.3, .9, 6.6), (1.8, 1.7, 1.6)), ((-2.3, 1.3, 6.7), (1.7, 1.7, 1.6)), ((.7, -2.0, 7.0), (1.7, 1.7, 1.6)), ((.1, .8, 8.3), (1.9, 1.8, 1.5))], .27),
        ("SM_Tree_Bare_B", [(0, 0, -.2), (-.3, 0, 1.2), (.2, .2, 2.4), (.1, .1, 4.0), (.6, .2, 5.4)],
         [(.45, [(-1.2, -.5, 1.0), (-2.4, -.8, 1.7), (-3.4, -.7, 2.9)]), (.65, [(1.0, .8, 1.1), (1.9, 1.5, 2.3)]), (.8, [(-.7, 1.0, 1.1), (-1.2, 1.9, 2.3)])],
         [((-3.0, -.7, 4.9), (1.6, 1.5, 1.2)), ((2.0, 1.5, 5.9), (1.6, 1.5, 1.3)), ((-1.0, 1.9, 7.0), (1.5, 1.5, 1.2)), ((.8, .2, 8.0), (1.8, 1.7, 1.5))], .26)]
    for name, trunk, limbs, lobes, r in spec:
        out.append(broadleaf(name, trunk, limbs, lobes, r=r, tip=.006, step=.24, gnarl=(.24, .8), leaf="Leaf_Broad", dens=430, infl=1.3, kill=.24,
                             per_m=.055, tip_n=0, esize=(.36, .36), roots=6, root_len=1.2, flare=.8, dead=.0, age=(.75, 1), laterals=(1.2, .7, .7),
                             spray_kw=dict(edge=(A.BROAD["edge"], (.36, .36)), edgefrac=1.0), limit=7000))
    return out


def street():
    out = []
    spec = [("SM_Tree_Street_A", [(0, 0, -.15), (.06, 0, 1.1), (-.05, .05, 2.3), (.05, 0, 3.3)],
             [(.75, [(.6, .3, .8), (1.1, .5, 1.6)]), (.85, [(-.6, .3, .8), (-1.1, .4, 1.6)]), (1.0, [(0, -.6, .9), (.1, -1.0, 1.7)]), (1.0, [(.1, .3, 1.1), (.0, .4, 2.0)])],
             [((1.1, .5, 4.2), (1.0, .9, .8)), ((-1.1, .4, 4.4), (1.0, .9, .8)), ((.1, -.9, 4.9), (1.0, .9, .8)), ((.1, .4, 5.7), (1.1, 1.0, .8))], .1),
            ("SM_Tree_Street_B", [(0, 0, -.15), (-.12, .05, 1.0), (.1, 0, 2.1), (.02, .1, 3.0)],
             [(.8, [(.7, -.2, .7), (1.5, -.3, 1.3)]), (.95, [(-.6, -.4, .9), (-1.2, -.7, 1.7)]), (1.0, [(0, .6, .9), (-.1, 1.2, 1.7)])],
             [((1.4, -.3, 3.8), (1.0, .9, .65)), ((-1.1, -.7, 4.3), (1.0, .9, .75)), ((-.1, 1.0, 4.7), (1.1, 1.0, .85))], .09)]
    for name, trunk, limbs, lobes, r in spec:
        out.append(broadleaf(name, trunk, limbs, lobes, r=r, tip=.006, step=.18, gnarl=(.1, .9), size=(.46, .46), esize=(.4, .4), dens=330,
                             infl=1.1, kill=.25, per_m=4.2, tip_n=5, dead=.01, roots=4, root_len=.35, flare=.5, moss=.45, laterals=(.7, .6, .4), ridge=.02))
    return out


def court():
    """Kept trees: a cloud-pruned courtyard tree and an espalier trained flat on a wall (wall on +y)."""
    a = broadleaf("SM_Tree_Court_Pruned", [(0, 0, -.15), (.3, .05, .6), (.1, .15, 1.2), (-.35, 0, 1.8), (-.1, -.05, 2.6)],
                  [(.4, [(.6, .1, .3), (1.2, .2, .4)]), (.62, [(-.7, .2, .2), (-1.3, .2, .3)]), (.8, [(.5, -.5, .3), (.9, -.7, .5)])],
                  [((1.25, .2, 1.65), (.62, .55, .26)), ((-1.5, .2, 2.05), (.62, .55, .26)), ((.75, -.7, 2.7), (.6, .52, .26)), ((-.1, -.05, 3.15), (.75, .7, .34))],
                  r=.12, tip=.006, step=.13, gnarl=(.12, 1.2), size=(.24, .24), esize=(.22, .22), dens=1500, infl=.7, kill=.13, per_m=5.5, tip_n=3, grow=1.0,
                  roots=5, root_len=.45, flare=.5, laterals=(.35, .4, .1), age=(.1, .45), dead=.02, ridge=.03)
    rows = [(.9, 1), (1.45, -1), (2.0, 1), (2.55, -1)]
    limbs = []
    for h, s in rows:
        f = (h + .1) / 3.0
        for d in (1, -1):
            limbs.append((f, [(d * .6, .02, .1), (d * 1.4, .03, .02 * s), (d * 2.1, .02, .05)]))
    lobes = [((d * x, .03, h + .12), (.62, .12, .2)) for h, _ in rows for d in (1, -1) for x in (.8, 1.7)] + [((0, .03, 2.95), (.5, .12, .25))]
    b = broadleaf("SM_Tree_Court_Espalier", [(0, 0, -.1), (.04, .02, 1.0), (-.03, .02, 2.0), (.0, .02, 2.9)], limbs, lobes, r=.07, tip=.006, step=.14,
                  gnarl=(.06, 1.2), leaf="Leaf_Persimmon", cells=A.PERSIMMON, size=(.3, .3), esize=(.26, .26), dens=1100, infl=.7, kill=.14, per_m=7.0, tip_n=3,
                  grow=1.0, roots=3, root_len=.3, flare=.4, laterals=(0, 1, 0), age=(.2, .9), ridge=.02)
    P, _, S, _ = leaf_sites(b.grown, b.np, .02, 1.0, 1, 0)
    fruit(b, P, S, 22)
    b.v = [v * np.array([1, np.where(True, .55, 1), 1]) for v in b.v]
    return [a, b]


def shrub():
    """Multi-stemmed wild growth for banks and slopes."""
    out = []
    for i, (n, w, h) in enumerate((("A", 1.1, 1.7), ("B", 1.7, 1.3), ("C", .8, 2.6), ("D", 2.2, 2.2))):
        m = Flora(f"SM_Shrub_{n}")
        rng = m.np
        for s in range(7 + i % 2):
            a = 2 * math.pi * (s + rng.random() * .7) / 7 * 2.0
            sk = Skeleton()
            far = rng.uniform(.25, .62)
            e = np.array([math.cos(a) * w * far, math.sin(a) * w * far, h * rng.uniform(.5, .85) * (1.15 - .6 * far)])
            ids = sk.path(curve([(e[0] * .12, e[1] * .12, -.08), e * np.array([.4, .4, .5]), e], .16))
            att = lobe_points(rng, e * np.array([1, 1, .8]), (w * .5, w * .5, h * .46), int(260 * (w * w * h) ** .5 / 1.5), seed=s, flat=1.0, shell=.55)
            att = att[att[:, 2] > .08]
            colonise(sk, att, .16, .9, .22, rng, (0, 0, .06))
            g = Grown(sk, .035 + .012 * h, .005, (.1, 1.4), s, 1.0)
            wood(m, g, flare=.15, moss=.4, roots=0, detail=.7, ridge=0, trunk_sides=6)
            P, D, S, _ = leaf_sites(g, rng, .02, 2.6, 2, .1)
            N = crown_normal(P, [(0, 0, h * .4)])
            spray(m, P, D, S, N, A.BROAD["full"], "Leaf_Broad", (.36, .36), edge=(A.BROAD["edge"], (.32, .32)), age=(.1 + .15 * (i % 3), .8), rows=1, fold=.14,
                  depth=np.clip(1 - np.linalg.norm(P - [0, 0, h * .35], axis=1) / (w * .95), 0, 1))
        out.append(m)
    return out


def bamboo():
    out = []
    for i, (n, culms, H, R) in enumerate((("A", 17, 8.5, .95), ("B", 11, 6.8, .7), ("C", 24, 9.6, 1.6))):
        m = Flora(f"SM_Tree_Bamboo_{n}")
        m.smooth_deg = 65.0  # round the six-sided canes while keeping the cut ends sharp
        rng = m.np
        Pp, Dd, Ss = [], [], []
        for c in range(culms):
            a, rr = rng.random() * 6.28, R * rng.random() ** .5
            b = np.array([math.cos(a) * rr, math.sin(a) * rr, -.05])
            h, r0 = H * rng.uniform(.62, 1.08), rng.uniform(.024, .043)
            lean = unit(np.array([math.cos(a), math.sin(a), 0]) * (.4 + rr) + np.array([.5, .15, 0]) + rng.normal(size=3) * .25) * h * rng.uniform(.07, .3)
            dead = rng.random() < .1
            nodes = int(h / .33)
            t = np.linspace(0, 1, nodes + 1)
            path = b + np.array([0, 0, 1.0]) * (h * (t - .12 * t ** 3))[:, None] + lean * (t ** 2.3)[:, None]
            path[:, 2] -= (np.linalg.norm(lean[:2]) * .28 * t ** 4)
            rad = r0 * (1 - .82 * t ** 1.4)
            # The three raised nodes on sets_timber.bamboo, in metres down the image.
            # UV0 runs up the culm. Unreal reverses V before dividing by the .90 m repeat.
            node = np.arange(nodes + 1) + c % 3
            band = 1 - np.take([.743, .462, .143], node % 3) + .90 * (node // 3)
            pts, rs, along = [], [], []
            for k in range(nodes):
                d = path[k + 1] - path[k]
                # Retain every branch junction and the raised node band at eye level.
                # High in the crown the cane needs just a taper between the twigs.
                bands = [(0, 1.16 if t[k] < .68 else 1.0)]
                if t[k] < .68:
                    bands.append((.05, .98))
                if t[k] < .38 or k == nodes - 1:
                    bands.append((.95, 1.0))
                for f, q in bands:
                    pts.append(path[k] + d * f)
                    rs.append(rad[k] * q)
                    along.append(band[k] + f * (band[k + 1] - band[k]))
            pts, rs = np.array(pts), np.array(rs)
            z = pts[:, 2]
            damp = 1 - smooth(.08, .94, z)
            mottling = noise3(pts * 2, seed=14)
            soil = np.clip(.09 + .46 * dead + damp * (.45 + .23 * mottling), 0, 1)
            moss = damp * np.clip(.36 + .46 * mottling, 0, .7)
            col = np.stack([soil, .11 + .24 * dead + .12 * damp, moss, 0 * z], 1)
            m.tube(pts, rs, 6, "Bamboo", col, metric=True, along=along)
            if dead:
                continue
            for k in range(int(nodes * .28), nodes):
                s0 = t[k] ** 1.7 * .85
                for _ in range(2 if rng.random() < .8 else 1):
                    aa = rng.random() * 6.28
                    L = (.35 + .75 * math.sin(math.pi * min(1, (t[k] - .2) / .85))) * rng.uniform(.5, 1.1)
                    d = np.array([math.cos(aa), math.sin(aa), .55])
                    q = path[k] + d * L * .6
                    e = q + unit(d * np.array([1, 1, .0]) + np.array([0, 0, .05])) * L * .5
                    m.tube([path[k], q, e], [.0065, .0058, .005], 3, "Bamboo", (.1, 0, .2, 0), cap=False)
                    for f in rng.random(6 if L > .5 else 3) * .75 + .25:
                        p = path[k] + (q - path[k]) * min(1, f / .55) + (e - q) * max(0, (f - .55) / .45)
                        Pp.append(p)
                        Dd.append(unit(d * np.array([1, 1, .1])))
                        Ss.append(min(1, s0 + .12 * f))
        P, D, S = np.array(Pp), np.array(Dd), np.array(Ss)
        N = unit((P - np.array([.4, .1, 0])) * np.array([1, 1, 0]) + np.array([0, 0, 1.2]))
        spray(m, P, D, S, N, A.BAMBOO["full"], "Leaf_Bamboo", (.68, .68), edge=(A.BAMBOO["edge"], (.52, .52)), lift=-.05, spread=.6, droop=.35, fold=0,
              age=(.1, .7), nblend=.5, pinned=True)
        spray_stems(m, len(P))
        for k in range(culms // 2):  # sheathed shoots and stubs at the foot
            a, rr = rng.random() * 6.28, R * (.4 + .8 * rng.random())
            h = rng.uniform(.12, .5)
            m.tube([(math.cos(a) * rr, math.sin(a) * rr, -.05), (math.cos(a) * rr * 1.03, math.sin(a) * rr * 1.03, h)], [.045, .02], 6, "Bamboo", (.6, .1, .4, 0))
        m.hull_points([[math.cos(q) * R * .8, math.sin(q) * R * .8, z] for q in np.linspace(0, 6.28, 9)[:-1] for z in (-.1, 3)])
        m.crown = R + 1.4
        out.append(m)
    return out


def forest():
    """Hillside trees for the slopes beyond the streets. Real branching with fewer, larger sprays, seen from 40 m and more."""
    out = []
    kw = dict(step=.5, infl=2.4, kill=.62, dens=70, detail=.45, roots=3, root_len=.9, size=(1.0, 1.0), esize=(.85, .85), per_m=1.25, tip_n=2, rmax=.05, tip=.016,
              laterals=(1.8, 1.3, .3), dead=.05)
    out.append(broadleaf("SM_Forest_A", [(0, 0, -.4), (.2, .1, 2.0), (-.1, .2, 4.2), (.4, 0, 6.6)],
                         [(.5, [(1.3, .4, 1.4), (2.6, .7, 2.6)]), (.6, [(-1.4, .5, 1.4), (-2.7, .9, 2.4)]), (.8, [(.2, -1.5, 1.2), (.1, -2.6, 2.2)]), (.9, [(-.2, 1.5, 1.4), (.2, 2.5, 2.4)])],
                         [((2.8, .7, 6.0), (1.9, 1.8, 1.3)), ((-2.8, .9, 6.4), (1.9, 1.8, 1.3)), ((.2, -2.6, 7.4), (1.9, 1.8, 1.3)), ((.3, 2.5, 8.2), (1.9, 1.8, 1.4)), ((.5, 0, 9.4), (2.2, 2.1, 1.5))], r=.3, **kw))
    out.append(broadleaf("SM_Forest_B", [(0, 0, -.4), (-.3, 0, 2.4), (.2, .1, 5.0), (0, -.1, 7.6), (.3, .1, 10.0)],
                         [(.4, [(1.1, -.4, 1.0), (2.1, -.8, 1.7)]), (.55, [(-1.1, .6, 1.0), (-2.1, 1.0, 1.8)]), (.7, [(.5, 1.2, 1.0), (1.0, 2.0, 1.6)]), (.8, [(-.4, -1.1, 1.0), (-.7, -1.9, 1.7)])],
                         [((2.1, -.8, 6.2), (1.5, 1.4, 1.2)), ((-2.1, 1.0, 7.4), (1.6, 1.5, 1.2)), ((1.0, 1.9, 8.8), (1.6, 1.5, 1.2)), ((-.6, -1.8, 9.8), (1.5, 1.5, 1.2)), ((.3, .1, 11.8), (1.6, 1.6, 1.5))], r=.27, **kw))
    out.append(broadleaf("SM_Forest_C", [(0, 0, -.4), (.5, .2, 1.5), (.6, 0, 3.0)],
                         [(.6, [(1.4, .6, 1.3), (2.9, .9, 1.9)]), (.8, [(-1.3, .7, 1.3), (-2.7, 1.1, 1.9)]), (1.0, [(.2, -1.4, 1.3), (.4, -2.7, 2.0)]), (1.0, [(.1, .7, 1.7), (-.2, 1.7, 3.0)])],
                         [((3.0, .9, 4.4), (1.9, 1.7, 1.1)), ((-2.5, 1.1, 4.6), (1.9, 1.7, 1.1)), ((1.0, -2.6, 5.0), (1.9, 1.7, 1.1)), ((.4, 1.6, 6.2), (2.1, 1.9, 1.3))], r=.26, age=(.35, .95), **kw))
    kw2 = {**kw, "size": (.9, .9), "esize": (.8, .8)}
    out.append(broadleaf("SM_Forest_D", [(0, 0, -.4), (.1, .2, 1.6), (-.3, .1, 3.4), (-.1, 0, 5.4)],
                         [(.45, [(1.1, .2, .9), (2.2, .3, 1.3)]), (.65, [(-1.1, -.5, .8), (-2.1, -.8, 1.2)]), (.85, [(.3, 1.1, .8), (.4, 2.0, 1.2)])],
                         [((2.2, .3, 3.8), (1.6, 1.5, .8)), ((-2.3, -.7, 4.6), (1.6, 1.5, .8)), ((.2, 1.9, 5.8), (1.6, 1.5, .8)), ((0, 0, 7.0), (1.7, 1.7, 1.1))], r=.2, leaf="Leaf_Maple", cells=A.MAPLE, age=(.3, 1), **kw2))
    # pine for the ridges and exposed shoulders
    m = Flora("SM_Forest_Pine")
    rng = m.np
    sk = Skeleton()
    ids = sk.path(curve([(0, 0, -.4), (.3, .1, 2.5), (-.1, .2, 5.2), (.4, 0, 8.0), (.3, .1, 10.4)], .5))
    limbs, pads = [], []
    for i, f in enumerate(np.linspace(.42, .97, 9)):
        a = i * 2.4 + rng.random()
        L = 2.7 * (1.12 - .55 * f) * rng.uniform(.7, 1.25)
        d = np.array([math.cos(a), math.sin(a), 0])
        limbs.append((f, [d * L * .5 + [0, 0, .35], d * L + [0, 0, .3]]))
        z = -.4 + 10.8 * f + .3
        pads.append((tuple(d * L * .85 + np.array([.2, .1, z])), (1.35, 1.25, .42)))
    pads.append(((.3, .1, 10.9), (1.1, 1.0, .6)))
    _limbs(sk, ids, limbs, .5, rng, (1.0, .9, .2))
    colonise(sk, np.vstack([lobe_points(rng, c, q, 70, flat=.3, seed=k, shell=.3) for k, (c, q) in enumerate(pads)]), .42, 1.9, .5, rng)
    g = Grown(sk, .25, .016, (.3, .6), 4, .7)
    wood(m, g, detail=.45, roots=3, moss=.4)
    P, D, S, _ = leaf_sites(g, rng, .05, 3.6, 4, .1)
    N = crown_normal(P, [c for c, _ in pads], .6)
    spray(m, P, unit(D * .5 + [0, 0, .8]), S, N, A.PINE["full"], "Leaf_Pine", (.78, .78), lift=.35, spread=.7, droop=.05, fold=0, rows=1, age=(.1, .6), nblend=.7)
    m.grown, m.crown = g, float(np.percentile(np.linalg.norm(g.P[:, :2], axis=1), 96))
    trunk_hull(m, g, 3)
    out.append(m)
    return out
