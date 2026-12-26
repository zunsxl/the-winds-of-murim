"""Check every outdoor piece against the survey and against its neighbours, after a full streets.py run.

  python -m tools.shuangjin.dressing.verify_streets

Support   feet on ground.height within 5 cm, wall and roof pieces touching a shell
Clear     no geometry under 2.3 m inside a public clear width, an approach path, the practice floor, the sling sweep or the rill,
          nothing at all in the sightline strip above 1.2 m
Overlap   pieces do not share space with each other or with any shell's collision hulls
Land      nothing over water
"""
from __future__ import annotations

import math
import pickle
import sys
from collections import Counter

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import compose, library, sites, streets, verify


def plan_points(lot, it):
    p = verify.world(it)
    e, s = frame.lot_to_plan(lot, p[:, 0], p[:, 1])
    return np.stack([e, s, p[:, 2] + lot["floor"]], 1)


def alone(job):
    """Every test a piece can fail by itself. One process per site."""
    from tools.shuangjin.survey import ground
    k, (lot, sid, _, items) = job
    out, P = [], []
    for i, it in enumerate(items):
        p = plan_points(lot, it)
        P.append((sid, i, it, p, p.min(0), p.max(0), items, lot))

    def bad(sid, kind, text):
        out.append((sid, kind, text, (k, i)))
    for sid, i, it, p, lo, hi, items, lot in P:
        name = it.prop
        if it.kind == "floor":
            foot = p[p[:, 2] < lo[2] + .02]
            g = ground.height(foot[:, 0], foot[:, 1])
            d = foot[:, 2] - g
            if np.median(d) > .05 or np.median(d) < -.08 or d.max() > .12:
                bad(sid, "support", f"{name} median {np.median(d):+.3f} worst {d.max():+.3f} m")
            if not ground.on_land(lo[0], lo[1]) or not ground.on_land(hi[0], hi[1]):
                bad(sid, "land", f"{name} over water")
        if it.kind == "on":
            q = P_of(P, sid, it.base)
            if q is not None and abs(p[:, 2].min() - q[3][:, 2][np.abs(q[3][:, 2] - p[:, 2].min()) < .05].mean() if (np.abs(q[3][:, 2] - p[:, 2].min()) < .05).any() else 9) > .05 and not compose.info(name).get("drape"):
                bad(sid, "support", f"{name} has nothing under it")
        if it.kind == "hook" and it.base is None:
            t = streets.shell_tris(lot["id"])
            w = verify.world(it)
            v = t.reshape(-1, 3)
            box = v[((v > w.min(0) - .5) & (v < w.max(0) + .5)).all(1)]
            if name.startswith("Lantern") or name.startswith("Blind") or name.startswith(("Cloth", "Noren")):
                pass                                               # hung by a ray cast straight up, checked with its cord
            elif not len(box):
                bad(sid, "support", f"{name} touches nothing")
        if it.kind == "span":
            for sg, who in zip((-1, 1), lot["ends"]):
                a, L = math.radians(it.yaw), 3.0 * it.scale[0]
                q = next(x for x in sites.city()["lots"] if x["id"] == who)
                e, s = it.e + sg * L * math.cos(a) - q["e"], it.s + sg * L * math.sin(a) - q["s"]
                b = math.radians(-q["yaw"])
                o = np.array([e * math.cos(b) - s * math.sin(b), e * math.sin(b) + s * math.cos(b), it.z + lot["floor"] - q["floor"]])
                t = np.array([math.cos(a + b), math.sin(a + b), 0.0]) * sg
                if streets.ray(who, o - t * .3, t, .45) is None:
                    bad(sid, "support", f"{name} is tied to nothing on {who}")
            if (p[:, 2] - ground.height(p[:, 0], p[:, 1])).min() < 2.3:
                bad(sid, "street", f"{name} hangs below 2.3 m")
            continue
        if it.kind == "cord" and streets.ray(lot["id"], (it.e, it.s, it.z + it.scale[2] - .1), (0, 0, 1), .16) is None:
            bad(sid, "support", "lantern cord ends in the air")
        low = p[(p[:, 2] < ground.height(p[:, 0], p[:, 1]) + 2.3)]
        if len(low) and it.kind != "cord":
            gap = sites.street_gap(low[:, 0], low[:, 1])
            if (gap < -.02).sum() > 3 and not sid.startswith("Yard_TeaGallery"):
                bad(sid, "street", f"{name} {-gap.min():.2f} m inside a public way")
            r = sites.reserved(low[:, 0], low[:, 1], tall=False)
            if r.sum() > 3 and it.kind != "hook":
                bad(sid, "reserved", f"{name} in kept-clear ground")
        high = p[p[:, 2] > ground.height(p[:, 0], p[:, 1]) + 1.2]
        if len(high) and (sites.seg_dist(high[:, 0], high[:, 1], np.array([291.0, 259.0]), np.array([151.0, 470.0])) < 4).any() and name not in ("Hook_Cord",):
            bad(sid, "sightline", name)
    for sid, i, it, p, lo, hi, items, lot in P:
        if it.kind in ("cord", "hook", "span"):
            continue
        c = (lo + hi) / 2
        for q in sites.near_lots(c[0], c[1], math.dist(lo[:2], hi[:2]) / 2):
            hit = 0
            for h in sites.hulls_plan(q["id"]):
                a, b = h.min(0), h.max(0)
                m = ((p > a) & (p < b)).all(1)
                if m.sum() > 6:
                    hit = max(hit, int(verify.inside(h, p[m], .03).sum()))
            if hit > max(8, .012 * len(p)):
                bad(sid, "shell", f"{it.prop} runs into {q['id']} ({hit} samples)")
    return out, [(q[4], q[5]) for q in P]


def check(built):
    """-> [(site, kind, text, (index of the site, index of the piece))]"""
    from concurrent.futures import ProcessPoolExecutor
    jobs = sorted(enumerate(built), key=lambda j: j[1][0]["id"])
    out, P = [], []
    index = {sid: k for k, (_, sid, _, _) in enumerate(built)}
    with ProcessPoolExecutor(min(7, len(jobs))) as ex:
        for (_, (lot, sid, _, items)), (faults, boxes) in zip(jobs, ex.map(alone, jobs, chunksize=4)):
            out += faults
            P += [(sid, i, it, None, lo, hi, items, lot) for i, (it, (lo, hi)) in enumerate(zip(items, boxes))]

    def bad(sid, kind, text):
        out.append((sid, kind, text, (index[sid], i)))
    order = sorted(range(len(P)), key=lambda k: P[k][4][0])
    keys = {}
    for x, a in enumerate(order):
        for b in order[x + 1:]:
            A, B = P[a], P[b]
            if B[4][0] > A[5][0]:
                break
            if (A[5] < B[4] + .005).any() or (B[5] < A[4] + .005).any():
                continue
            if A[0] == B[0] and (A[2].base == B[1] or B[2].base == A[1]) or "cord" in (A[2].kind, B[2].kind):
                continue
            for q in (a, b):
                if q not in keys:
                    keys[q] = np.unique(np.floor(plan_points(P[q][7], P[q][2]) / .02).astype(np.int64) @ [1 << 40, 1 << 20, 1])
            n = len(np.intersect1d(keys[a], keys[b], assume_unique=True))
            m = min(len(keys[a]), len(keys[b]))
            if n > max(14, .03 * m) and not (compose.thin(A[2].prop) or compose.thin(B[2].prop)) and "Sign_Arm" not in (A[2].prop, B[2].prop):
                i = A[1]
                bad(A[0], "overlap", f"{A[2].prop} and {B[2].prop} ({B[0]}) share {n} of {m}")
    return out


def main():
    built = pickle.loads(streets.OUT.read_bytes())
    out = check(built)
    print(f"{len(built)} sites, {sum(len(q[3]) for q in built)} pieces, {len(out)} faults", dict(Counter(q[1] for q in out)))
    for q in out[:80]:
        print("  ", *q[:3])
    return 1 if out else 0


def P_of(P, sid, i):
    return next((q for q in P if q[0] == sid and q[1] == i), None)


if __name__ == "__main__":
    library.catalog()
    raise SystemExit(main())
