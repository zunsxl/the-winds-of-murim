"""Growth on the steep earth beside the lanes. Runs inside the replant (repair.py), adds rows and never moves one.

A bank is open soil rising more than 40 cm per metre within REACH of paving or beside a house. Cliffs keep their rock. Rain and feet keep it from being a lawn:
the foot by the kerb is trampled bare, tufts and broad weeds hold on in drifts above it, ferns where the slope looks north or
lies under a wall, and here and there a low bush. Nothing stands higher than 80 cm, so lamps, doors and signs stay clear.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from tools.shuangjin.common.frame import CENTRE, load_city
from tools.shuangjin.nature.geo import noise3, p2, seed_of
from tools.shuangjin.nature.memo import ground

STEEP, SHEER, REACH, PITCH = .40, 1.6, 8.0, .42
BARE = .30                     # trampled strip along the kerb, metres
#        mesh, share in sun, share in shade, scale from, to, radius and height at scale 1, lean into the slope
KINDS = (("SM_Grass_Mid_A", .24, .16, .75, 1.15, .43, .38, .75), ("SM_Grass_Mid_B", .20, .13, .7, 1.0, .63, .32, .75),
         ("SM_Grass_Short_A", .13, .07, .8, 1.2, .44, .17, .9), ("SM_Grass_Tall_A", .14, .07, .55, .95, .66, .70, .5),
         ("SM_Weed_Broad_A", .13, .14, .8, 1.3, .44, .22, .85), ("SM_Weed_Broad_B", .13, .14, .8, 1.3, .36, .22, .85),
         ("SM_Fern_A", 0, .11, .6, .95, .65, .32, .7), ("SM_Fern_C", 0, .13, .55, .9, .70, .55, .6),
         ("SM_Shrub_A", .015, .03, .26, .38, 1.47, 1.98, .25), ("SM_Shrub_B", .015, .02, .24, .36, 2.1, 1.73, .25))


def slopes(e, s, step=.3):
    """Rise per metre east and south, and how far the ground is from a plane there. A wall or a cut is not a slope."""
    h = lambda x, y: ground.load().surface(x, y)[0]
    c, w, o, n, u = h(e, s), h(e - step, s), h(e + step, s), h(e, s - step), h(e, s + step)
    return (o - w) / (2 * step), (u - n) / (2 * step), np.maximum(np.abs(o + w - 2 * c), np.abs(u + n - 2 * c))


def banks(box=None):
    """Fixed trial points that lie on a lane bank: plan e, s, slope east and south, distance to paving and to a wall, dice."""
    g = ground.load()
    x0, y0, x1, y1 = box or (-19.0, -97.0, 493.0, 671.0)
    out = []
    lines = [np.array(b["line"], float)[:, :2] for b in load_city()["banks"] if b["kind"] == "cliff"]
    cliff = cKDTree(np.vstack([p + (q - p) * t for w in lines for p, q in zip(w, w[1:]) for t in np.linspace(0, 1, int(math.dist(p, q)) + 2)[:, None]]))
    for a in np.arange(math.floor(x0 / 32) * 32, x1, 32):
        for b in np.arange(math.floor(y0 / 32) * 32, y1, 32):
            rng = np.random.default_rng([seed_of("lane-banks"), int(a) + 4096, int(b) + 4096])
            i, j = np.meshgrid(np.arange(a, a + 32, PITCH), np.arange(b, b + 32, PITCH))
            e, s = i.ravel() + rng.uniform(-.2, .2, i.size), j.ravel() + rng.uniform(-.2, .2, i.size)
            dice = rng.random((i.size, 4))
            _, z = g.surface(e, s)
            k = np.flatnonzero((z == 1) | (z == 2))
            if not len(k):
                continue
            walk, wall = g.reach(e[k], s[k], REACH)
            near = ((walk < REACH - .01) | (wall < 4)) & (walk > .05) & (wall > .3)
            k, walk, wall = k[near], walk[near], wall[near]
            if not len(k):
                continue
            ge, gs, bend = slopes(e[k], s[k])
            rise = np.hypot(ge, gs)
            crag = cliff.query(np.stack([e[k], s[k]], 1))[0] < 9
            ok = (rise > STEEP) & (rise < SHEER) & (bend < .3) & ~crag
            out.append(np.column_stack([e[k], s[k], ge, gs, walk, wall, dice[k]])[ok])
    return np.vstack(out) if out else np.zeros((0, 10))


def choose(q):
    """Turn trial points into plants: (mesh, e, s, slope east, slope south, scale, yaw, radius, height, lean)."""
    e, s, ge, gs, walk, wall, d0, d1, d2, d3 = q.T
    drift = noise3(p2(e / 2.3, s / 2.3, 3), 41) + .5 * noise3(p2(e / .9, s / .9, 5), 42)      # growth comes in patches
    dense = np.clip(.62 + .8 * drift, .06, .95) * np.clip((walk - BARE) / .6 + .12, .06, 1)
    rise = np.hypot(ge, gs)
    shade = (gs / np.maximum(rise, 1e-6) > .35) | (wall < 1.6)                                # it falls to the north, or a wall is close
    from tools.shuangjin.survey.geom import inside
    island = inside(np.array(load_city()["water"]["shore"]["island"], float), e, s)            # worked ground, no meadow
    out = []
    share = np.array([[k[1] for k in KINDS], [k[2] for k in KINDS]])
    edge = np.cumsum(share / share.sum(1, keepdims=True), 1)
    for i in np.flatnonzero(d0 < dense):
        m, _, _, lo, hi, r, h, lean = KINDS[min(int(np.searchsorted(edge[int(shade[i])], d1[i])), len(KINDS) - 1)]
        k = lo + (hi - lo) * d2[i]
        if (island[i] and m.startswith("SM_Grass_Tall")) or m.startswith("SM_Shrub") and (walk[i] < 1.0 + r * k or wall[i] < .4 + r * k):
            m, _, _, lo, hi, r, h, lean = KINDS[0]
            k = lo + (hi - lo) * d2[i]
        if walk[i] < BARE:                                                                    # only a flat tuft survives the feet
            m, _, _, _, _, r, h, lean = KINDS[2]
            k = .6 + .2 * d2[i]
        if walk[i] < .75 * r * k or wall[i] < .5 * r * k:
            continue
        out.append((m, e[i], s[i], ge[i], gs[i], k, 360 * d3[i], r, h, lean))
    out.sort(key=lambda p: -p[7] * p[5])                                                      # bushes first, tufts fill in
    if not out:
        return out
    at = np.array([p[1:3] for p in out])
    size = np.array([p[5] * p[7] for p in out])
    tree, kept = cKDTree(at), np.zeros(len(out), bool)
    for i in range(len(out)):
        near = [j for j in tree.query_ball_point(at[i], .5 * (size[i] + size[0])) if kept[j]]
        kept[i] = all(math.dist(at[i], at[j]) > .5 * (size[i] + size[j]) for j in near)
    return [p for p, k in zip(out, kept) if k]


def row(p):
    from tools.shuangjin.nature.repair import sink, tilt
    m, e, s, ge, gs, k, yaw, r, h, lean = p
    z = float(ground.height(e, s)) - sink(m) - .025
    out = {"mesh": m, "at": [round((e - CENTRE[0]) * 100, 1), round((s - CENTRE[1]) * 100, 1), round(z * 100, 1)], "yaw": round(yaw, 1),
           "scale": round(k, 3), "cull": 12000 if m.startswith("SM_Shrub") else 7000}
    tilt(out, (-ge * lean, -gs * lean, 1.0))
    if not m.startswith("SM_Shrub"):
        out["shadow"] = False
    out["solid"] = False
    return out


def in_view(rows):
    """Rows that would stand in one of the kept views: beacon line, round opening, both court windows, rill and well."""
    from tools.shuangjin.nature.placement import in_channel, moon
    from tools.shuangjin.nature.window import cover, estuary
    line = load_city()["sightline"]
    a, b = np.array(line["from"][:2]), np.array(line["to"][:2])
    L = math.dist(a, b)
    out = np.asarray(in_channel(rows)) | np.array([moon(r) for r in rows])
    out[sorted(estuary(rows))] = True
    for i, r in enumerate(rows):
        p = np.array([r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]])
        t = float((p - a) @ (b - a)) / L
        across = abs((b - a)[0] * (p - a)[1] - (b - a)[1] * (p - a)[0]) / L
        if 0 < t < L and across < 5 and r["at"][2] / 100 + .9 > line["eye"] + (line["to"][2] - line["eye"]) * t / L:
            out[i] = True
        if math.dist(p, (291, 259)) < 115 and cover(r) > .001:
            out[i] = True
    return out


def plant(rows):
    """Add the bank growth that is missing. Rows already there keep their place, and running it twice adds nothing.

    Returns the rows and (points on banks, added)."""
    from tools.shuangjin.nature.repair import blocked, clear, perch
    q = banks()
    new = [row(p) for p in choose(q)]
    if not new:
        return rows, (len(q), 0)
    key = lambda r: (r["mesh"], round(r["at"][0]), round(r["at"][1]))
    ours, have = {key(r) for r in new}, {key(r) for r in rows}
    new = [r for r in new if key(r) not in have]
    if not new:
        return rows, (len(q), 0)
    low = ("SM_Litter", "SM_Moss", "SM_FarTree", "SM_Vista", "SM_Joint")
    old = np.array([r["at"][:2] for r in rows if key(r) not in ours and not r["mesh"].startswith(low)], float) / 100
    at = np.array([r["at"][:2] for r in new]) / 100
    free = cKDTree(old).query(at)[0] > .4
    bad, _ = blocked(new, [(x + CENTRE[0], y + CENTRE[1]) for x, y in at])
    new = [r for r, f, b in zip(new, free, bad) if f and not b]
    new = [r for r, v in zip(new, in_view(new)) if not v] if new else new
    # A plant the other rules would shift is left out, or the next replant would move it and grow another in its place.
    trial, city = [{**r, "at": list(r["at"])} for r in new], load_city()
    stay = {id(r) for r in clear(list(trial), city)[0]}
    perch(trial, city)
    new = [r for r, t in zip(new, trial) if id(t) in stay and t["at"] == r["at"]]
    return rows + new, (len(q), len(new))
