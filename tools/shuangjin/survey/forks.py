"""Where two ways part at different levels. infra/forks.py builds a low wall on each parting line named here.

The ground model blends two crossing ways over a shoulder, except where one of them carries a flight. Those keep their
true level up to their own edge, so at the point of the fork one level drops to the other within a slab's width. The levels
stay as surveyed. Beside a parting line the ground keeps to the way on that side, and the terrain mesh is cut under the
wall. Without that cut its triangles ramp from one level to the other through the lower paving.
"""
from __future__ import annotations

import functools
import math

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.survey.geom import resample

KERB, FLUSH = .10, .02  # upstand over the upper paving: a kerb where the ways run on side by side, an edging stone at a short corner
HALF = .16           # the strip kept free of paving on each side of the parting line
STEP = .15           # the wall ends where the drop across half a metre is less than this
REACH, EASE = 1.6, .9  # past EASE the paving returns to the blended ground, and has reached it at REACH
OUT = .20            # start outside the corner, in the bank between the two ways
# Name, upper way, lower way, the corner where their edges cross, the upstand, and where the wall starts if a neighbour gives it a better
# end than the bank. Every one drops 20 cm or more within half a metre at the corner. "bed" closes the ground behind the
# start: (east, south) of a corner that is laid with cobbles up to the level of the upper way.
FORKS = (
    ("ST-23c over ST-22a", "ST-23c", "ST-22a", (335.60, 234.76), KERB, ((333.36, 234.606), (335.25, 234.871)),
     ((333.34, 234.76), (334.95, 234.99), (333.34, 235.76))),
    ("ST-21d over ST-03a", "ST-21d", "ST-03a", (321.94, 158.78), KERB, ((322.52, 158.27),), ()),
    ("ST-34b over ST-36b", "ST-34b", "ST-36b", (428.51, 174.22), KERB, (), ()),
    ("ST-38 over ST-27e", "ST-38", "ST-27e", (244.84, 421.11), FLUSH, (), ()),
    ("ST-22a over ST-04d", "ST-22a", "ST-04d", (343.44, 230.81), FLUSH, (), ()),
    ("ST-53 over ST-21a", "ST-53", "ST-21a", (365.58, 167.79), FLUSH, (), ()),
    ("ST-52 over ST-20a", "ST-52", "ST-20a", (260.67, 66.19), FLUSH, (), ()),
)


def _way(c, sid):
    s = next(t for t in c["streets"] if t["id"] == sid)
    p = np.array(s["points"], float)
    return s["width"] / 2, [(a, b) for a, b in zip(p, p[1:]) if math.dist(a[:2], b[:2]) > .05]


def _on(way, q):
    """(depth inside the way, its own level) at plan points."""
    r, legs = way
    best, level = np.full(len(q), np.inf), np.zeros(len(q))
    for a, b in legs:
        d = (b - a)[:2]
        t = np.clip((q - a[:2]) @ d / (d @ d), 0, 1)
        far = np.linalg.norm(q - a[:2] - t[:, None] * d, axis=1)
        m = far < best
        best[m], level[m] = far[m], (a[2] + (b[2] - a[2]) * t)[m]
    return r - best, level


def _inward(high, low, corner):
    """Unit direction from the corner along which both ways are equally deep."""
    t = np.linspace(0, 2 * math.pi, 1441)[:-1]
    ring = np.array(corner) + .8 * np.stack([np.cos(t), np.sin(t)], 1)
    a, b = _on(high, ring)[0], _on(low, ring)[0]
    k = np.argmin(np.abs(a - b) + 10 * ((a < 0) | (b < 0)))
    return np.array([math.cos(t[k]), math.sin(t[k])])


@functools.lru_cache(maxsize=2)
def walls(g):
    """[{name, line (n, 2), top, foot, high, low, bed}], the lower way on the left of travel."""
    c, out = frame.load_city(), []
    for name, up, down, corner, kerb, start, bed in FORKS:
        high, low = _way(c, up), _way(c, down)
        d, x = _inward(high, low, corner), np.array(corner)
        n = np.array([d[1], -d[0]])
        if np.subtract(*_on(low, np.array([x + n * .3, x - n * .3]))[0]) < 0:
            n = -n                                              # toward the lower way
        u = np.arange(0, 7, .05)
        up_, down_ = (g._street(*(x + d * u[:, None] + n * v).T) for v in (-.25, .25))
        drop = np.where(up_[0] & down_[0], up_[1] - down_[1], 0)
        first = float(np.argmax(drop >= STEP)) * .05
        end = first + float(np.argmax(np.append(drop[u >= first], 0) < STEP)) * .05
        if start:
            joined = [q for q in np.arange(.1, end, .1) if (x + d * q - np.array(start[-1])) @ d > .55][0]
            line = [np.array(q) for q in start] + [x + d * q for q in np.linspace(joined, end, max(2, round((end - joined) / .5) + 1))]
        else:
            line = [x + d * q for q in np.linspace(-OUT, end, max(2, round((end + OUT) / .5) + 1))]
        line = np.array(line)
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        upper, lower = _on(high, line)[1], _on(low, line)[1]
        top = upper + np.clip(kerb * (run[-1] - run) / .6, .015, kerb)
        if bed:                                                  # rises from the kerb of the lower way to the height of the fork
            k = len(start)
            top[:k] = np.interp(run[:k], [0, run[k]], [lower[0] + .22, top[k]])
        if (n @ [(line[-1] - line[0])[1], -(line[-1] - line[0])[0]]) < 0:
            line, top, lower = line[::-1], top[::-1], lower[::-1]
        out.append({"name": name, "line": line, "top": top, "foot": lower, "high": high, "low": low, "bed": np.array(bed)})
    return out


def _side(line, q):
    """(distance, share of the way along, positive on the left) of the nearest point of a line."""
    best, along, left = np.full(len(q), np.inf), np.zeros(len(q)), np.zeros(len(q), bool)
    run = 0.
    for a, b in zip(line, line[1:]):
        d = b - a
        size = float(np.linalg.norm(d))
        t = np.clip((q - a) @ d / size ** 2, 0, 1)
        far = np.linalg.norm(q - a - t[:, None] * d, axis=1)
        m = far < best
        best[m], along[m], left[m] = far[m], (run + t * size)[m], ((q - a) @ [d[1], -d[0]] > 0)[m]
        run += size
    return best, along, left, run


def cuts(g):
    """The parting lines, for the terrain mesh."""
    for w in walls(g):
        a = resample(w["line"], .5)
        yield from zip(a, a[1:])


def beds(g):
    return [w["bed"] for w in walls(g) if len(w["bed"])]


def split(g, e, s, h):
    """Next to a parting wall each side keeps the level of its own way. h is the blended street level at the points."""
    q, flat = np.stack([e, s], 1), h.copy()
    for w in walls(g):
        lo, hi = w["line"].min(0) - 2.5, w["line"].max(0) + 2.5
        near = np.flatnonzero(((q > lo) & (q < hi)).all(1))
        if not len(near):
            continue
        p = q[near]
        d, along, left, run = _side(w["line"], p)
        (deep_h, z_h), (deep_l, z_l) = _on(w["high"], p), _on(w["low"], p)
        own, deep = np.where(left, z_l, z_h), np.where(left, deep_l, deep_h)
        inner = along if np.linalg.norm(w["line"][0] - _tip(w)) < .01 else run - along
        k = np.clip((REACH - d) / (REACH - EASE), 0, 1) * np.clip(inner / .7, 0, 1) * (deep > -.02)
        flat[near] += (own - flat[near]) * k
    return flat


def cobbled(g, e, s, h):
    """Paving level with the closed corners filled up between the upper way and the coping of the wall."""
    e, s, h = np.asarray(e, float), np.asarray(s, float), np.array(h, float)
    q, flat = np.stack([e.ravel(), s.ravel()], 1), h.ravel()
    for w in walls(g):
        if not len(w["bed"]):
            continue
        m = np.flatnonzero(_inside(w["bed"], q))
        if len(m):
            d, along, _, _ = _side(w["line"], q[m])
            deep, own = _on(w["high"], q[m])
            edge, back = np.maximum(-deep, 0), np.maximum(d - HALF, 0)
            rim = np.interp(along, np.r_[0, np.cumsum(np.linalg.norm(np.diff(w["line"], axis=0), axis=1))], w["top"]) - .02
            flat[m] = np.maximum((own * back + rim * edge) / np.maximum(back + edge, 1e-6), flat[m] + .01)
    return flat.reshape(h.shape)


def _tip(w):
    """The end of the wall that runs out between the two ways."""
    a, b = w["line"][0], w["line"][-1]
    return a if min(_on(w["high"], a[None])[0][0], _on(w["low"], a[None])[0][0]) > min(_on(w["high"], b[None])[0][0], _on(w["low"], b[None])[0][0]) else b


def _inside(poly, q):
    x, y = np.roll(poly, -1, 0) - poly, q[:, None] - poly
    z = x[:, 0] * y[..., 1] - x[:, 1] * y[..., 0]
    return (z >= 0).all(1) | (z <= 0).all(1)
