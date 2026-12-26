"""Where people walk and carry, taken from the routes the engine probes (engine/traversal.py), so dressing and probe cannot disagree.

Streets and door approaches do not cover them all: the east quay route crosses open paving, the haul steps leave the wharf. Walkers
need 0.8 m under 1.9 m, loads the box of traversal.LOAD: 1.2 m wide and 2.4 m tall, with its diagonal free where it turns.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from tools.shuangjin.common import frame

WALKER = (.42, .42, 1.9)                       # half width, half width at a corner, headroom
SPARE = .02
STEP_OVER = .06                                # mats and cloths


@lru_cache(1)
def routes():
    """[(name, loaded, points e s h, half width, half width at corners, headroom)] for every probed route."""
    from tools.shuangjin.engine import traversal as t
    city = frame.load_city()
    w, d, h = (t.LOAD[k] / 100 for k in ("widthCm", "depthCm", "heightCm"))
    load = (w / 2 + SPARE, math.hypot(w, d) / 2 + SPARE, h)
    return [(n, False, np.array(p, float), *WALKER) for n, p in t.routes(city).items()] + [(n, True, np.array(p, float), *load) for n, (p, _) in t.loaded_routes(city).items()]


def inside(e, s, z=None):
    """True for points in the way of a walker or a load. Without z the whole column counts. With z (metres above water) only what
    stands higher than a mat and lower than the headroom of that route."""
    e, s = np.asarray(e, float), np.asarray(s, float)
    out = np.zeros(np.broadcast(e, s).shape, bool)
    if not out.size:
        return out
    lo, hi = np.array([e.min(), s.min()]), np.array([e.max(), s.max()])
    for _, _, p, half, corner, head in routes():
        if (p[:, :2].min(0) - corner > hi).any() or (p[:, :2].max(0) + corner < lo).any():
            continue
        for a, b in zip(p, p[1:]):
            if (np.minimum(a, b)[:2] - corner > hi).any() or (np.maximum(a, b)[:2] + corner < lo).any():
                continue
            u = b[:2] - a[:2]
            t = np.clip(((e - a[0]) * u[0] + (s - a[1]) * u[1]) / max(float(u @ u), 1e-9), 0, 1)
            hit = np.hypot(e - a[0] - t * u[0], s - a[1] - t * u[1]) < half
            hit |= (np.hypot(e - a[0], s - a[1]) < corner) | (np.hypot(e - b[0], s - b[1]) < corner)
            if z is not None:
                up = z - (a[2] + t * (b[2] - a[2]))
                hit &= (up > STEP_OVER) & (up < head)
            out |= hit
    return out


@lru_cache(1)
def _legs():
    """Every leg of every route with its box in plan, so a piece is measured only against the few it can reach."""
    out = [(k, a, b, r[3], r[4], r[5]) for k, r in enumerate(routes()) for a, b in zip(r[2], r[2][1:])]
    lo = np.array([np.minimum(a, b)[:2] - max(h, c) for _, a, b, h, c, _ in out])
    hi = np.array([np.maximum(a, b)[:2] + max(h, c) for _, a, b, h, c, _ in out])
    return out, lo, hi


def names(e, s, z):
    """[(route, samples)] a piece stands in, for the fault text."""
    e, s, z = (np.asarray(v, float) for v in (e, s, z))
    if not e.size:
        return []
    legs, lo, hi = _legs()
    near = np.flatnonzero((lo[:, 0] < e.max()) & (hi[:, 0] > e.min()) & (lo[:, 1] < s.max()) & (hi[:, 1] > s.min()))
    got = {}
    for i in near:
        k, a, b, half, corner, head = legs[i]
        u = b[:2] - a[:2]
        t = np.clip(((e - a[0]) * u[0] + (s - a[1]) * u[1]) / max(float(u @ u), 1e-9), 0, 1)
        up = z - (a[2] + t * (b[2] - a[2]))
        hit = (np.hypot(e - a[0] - t * u[0], s - a[1] - t * u[1]) < half) | (np.hypot(e - a[0], s - a[1]) < corner) | (np.hypot(e - b[0], s - b[1]) < corner)
        hit &= (up > STEP_OVER) & (up < head)
        got[k] = got[k] | hit if k in got else hit
    return [(routes()[k][0] + (" with a load" if routes()[k][1] else ""), int(m.sum())) for k, m in got.items() if m.any()]


def stops_a_body(prop):
    """What has collision and height. Mats, cloths on the ground and hull-less goods are stepped over or pushed aside."""
    from tools.shuangjin.dressing import compose
    r = compose.info(prop)
    return r["hulls"] > 0 and not r.get("flat")
