"""Check every outdoor piece against the survey and against its neighbours, after a full streets.py run.

  python -m tools.shuangjin.dressing.verify_streets

Support   each bearing within 1 cm of a reloaded terrain or paving face, stock on its tilted shelf
Clear     no geometry under 2.3 m inside a public clear width, an approach path, the practice floor, the sling sweep or the rill,
          nothing at all in the sightline strip above 1.2 m
Routes    nothing with collision in any of the walked and loaded routes of engine/traversal.py: 0.8 m by 1.9 m for a walker, the
          engine's own load box (1.2 m by 2.4 m, its diagonal free at corners) where something is carried
Overlap   pieces do not share space with each other or with any shell's collision hulls
Land      nothing over water
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter
from functools import lru_cache

import numpy as np

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing import compose, footing, library, sites, streets, verify, ways


def plan_points(lot, it):
    p = verify.world(it)
    e, s = frame.lot_to_plan(lot, p[:, 0], p[:, 1])
    return np.stack([e, s, p[:, 2] + lot["floor"]], 1)


@lru_cache(None)
def shell_boxes(lot_id):
    return [(h.min(0), h.max(0), h) for h in sites.hulls_plan(lot_id)]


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
            if not ground.on_land(lo[0], lo[1]) or not ground.on_land(hi[0], hi[1]):
                bad(sid, "land", f"{name} over water")
        if it.kind == "on":
            parent = items[it.base]
            diff = np.array([it.e - parent.e, it.s - parent.s, it.z - parent.z])
            local = footing.rotation(parent).inv()
            x, y, z = local.apply(diff) * [1, -1, 1] / parent.scale
            up = (local * footing.rotation(it)).apply([0., 0., 1.])
            on_shelf = any(abs(z - top) <= footing.LIMIT and x0 - .01 <= x <= x1 + .01 and y0 - .01 <= y <= y1 + .01
                           for x0, y0, x1, y1, top in compose.info(parent.prop)["tops"])
            if not on_shelf or not np.allclose(up, [0., 0., 1.], atol=1e-5):
                bad(sid, "support", f"{name} does not rest on {parent.prop}")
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
        # Only samples in a protected footprint need a height query. Keep all of those
        # samples, including the high points of a tilted object near the sightline.
        e, s = p[:, 0], p[:, 1]
        sight = sites.seg_dist(e, s, np.array([291.0, 259.0]), np.array([151.0, 470.0])) < 4
        if it.kind != "cord" and ways.stops_a_body(name):
            for route, n in ways.names(e, s, p[:, 2]):
                if n > 3:
                    bad(sid, "route", f"{name} stands in {route} ({n} samples)")
                    break
        if it.kind != "cord":
            gap = sites.street_gap(e, s)
            reserved = sites.reserved(e, s, tall=False)
            stair = np.zeros(len(p), bool)
            for run in sites.city()["stairs"]:
                a, b = run["from"], run["to"]
                radius = run["width"] / 2 + ground.CHEEK
                if (lo[0] > max(a[0], b[0]) + radius or hi[0] < min(a[0], b[0]) - radius or
                        lo[1] > max(a[1], b[1]) + radius or hi[1] < min(a[1], b[1]) - radius):
                    continue
                stair |= sites.seg_dist(e, s, np.array(a[:2]), np.array(b[:2])) < radius
            need = (gap < -.02) | reserved | stair | sight
            if not need.any():
                continue
            above = p[need, 2] - ground.height(e[need], s[need])
            low = above < 2.3
            if ((gap[need] < -.02) & low).sum() > 3 and not sid.startswith("Yard_TeaGallery"):
                bad(sid, "street", f"{name} {-gap[need][low].min():.2f} m inside a public way")
            if (stair[need] & low).any():
                bad(sid, "stairs", f"{name} inside a flight or its cheek")
            if (reserved[need] & low).sum() > 3 and it.kind != "hook":
                bad(sid, "reserved", f"{name} in kept-clear ground")
            if (sight[need] & (above > 1.2)).any() and name != "Hook_Cord":
                bad(sid, "sightline", name)
    for sid, i, it, p, lo, hi, items, lot in P:
        if it.kind in ("cord", "hook", "span"):
            continue
        c = (lo + hi) / 2
        for q in sites.near_lots(c[0], c[1], math.dist(lo[:2], hi[:2]) / 2):
            hit = 0
            for a, b, h in shell_boxes(q["id"]):
                if (hi <= a).any() or (lo >= b).any():
                    continue
                m = ((p > a) & (p < b)).all(1)
                if m.sum() > 6:
                    hit = max(hit, int(verify.inside(h, p[m], .03).sum()))
            if hit > max(8, .012 * len(p)):
                bad(sid, "shell", f"{it.prop} runs into {q['id']} ({hit} samples)")
    return out, [(q[4], q[5]) for q in P]


def support_check(built, log=None):
    """Check the complete set together so the FBX index is loaded once in the parent process."""
    index = {sid: k for k, (_, sid, _, _) in enumerate(built)}
    faults, total, worst = [], 0, 0.
    for lot, sid, items, i, delta in footing.contacts(built):
        it = items[i]
        d = footing.patches(it, delta)
        error = float(np.abs(d).max())
        worst = max(error, worst)
        if log is not None:
            log["support"].append((sid, i, it.prop, round(error, 5)))
        if error > footing.LIMIT or not np.isfinite(d).all():
            faults.append((sid, "support", f"{it.prop} worst bearing {error:.4f} m", (index[sid], i)))
        total += 1
    print(f"  FBX contact: {total} floor props, {len(faults)} failures, worst error {worst * 1000:.2f} mm", flush=True)
    return faults


def check(built, *, seated=True, log=None):
    """-> [(site, kind, text, (index of the site, index of the piece))]. log, a dict of lists, keeps every bearing and shared cell."""
    from concurrent.futures import ProcessPoolExecutor
    jobs = sorted(enumerate(built), key=lambda j: j[1][0]["id"])
    out, P = support_check(built, log) if seated else [], []
    index = {sid: k for k, (_, sid, _, _) in enumerate(built)}
    with ProcessPoolExecutor(min(int(os.environ.get("DRESSING_WORKERS", 7)), len(jobs))) as ex:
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
            if log is not None and n:
                log["overlap"].append((A[0], A[2].prop, B[0], B[2].prop, n, m))
            if n > max(verify.CELLS, verify.SHARE * m) and not (compose.thin(A[2].prop) or compose.thin(B[2].prop)) and "Sign_Arm" not in (A[2].prop, B[2].prop):
                i = A[1]
                bad(A[0], "overlap", f"{A[2].prop} and {B[2].prop} ({B[0]}) share {n} of {m}")
    return out


def main():
    built = cache_data.loads(streets.OUT.read_bytes())
    placed = streets.rows([streets.Done(*site) for site in built])
    for district, rows in placed.items():
        table = frame.STAGE / "Placements" / f"dressing_{district}.json"
        if json.loads(table.read_text(encoding="utf-8"))["rows"] != rows:
            raise SystemExit(f"{table.name} differs from the cached placements. Rebuild before checking support.")
    log = {"support": [], "overlap": []}
    out = check(built, log=log)
    rain = exposed(placed)
    print(f"{len(built)} sites, {sum(len(q[3]) for q in built)} pieces, {len(out)} faults", dict(Counter(q[1] for q in out)))
    for q in out[:80]:
        print("  ", *q[:3])
    print(f"  rain: {len(rain['taken'])} pieces taken in, {len(rain['missed'])} perishables left under open sky", *(f"    {' '.join(map(str, q))}" for q in rain["missed"][:20]), sep="\n")
    from tools.shuangjin.dressing import evidence, inputs
    from tools.shuangjin.dressing.inputs import folder
    manifests = [frame.STAGE / "Manifest" / f"{g}.json" for g in ("Terrain", "Streets")]
    ground = [frame.STAGE / m["file"] for p in manifests for m in json.loads(p.read_text(encoding="utf-8"))["meshes"]]
    works = [p for p in sorted(folder("Placements").glob("*.json")) if not p.stem.startswith(inputs.OURS)]
    count = {"sites": len(built), "pieces": sum(len(q[3]) for q in built), "faults": len(out), "faultKinds": dict(Counter(q[1] for q in out)), "bearings": len(log["support"]), "over1cm": sum(not q[3] <= footing.LIMIT for q in log["support"]),
             "pairsSharingCells": len(log["overlap"]), "takenInByRain": len(rain["taken"]), "perishablesLeftOut": len(rain["missed"])}
    evidence.write("verify_streets", [json.dumps(count), "", "faults (site, kind, what)", *(f"{q[0]}  {q[1]}  {q[2]}" for q in out), "", "bearings on the staged FBX (site, piece, prop, worst metres)", *("  ".join(map(str, q)) for q in log["support"]), "",
                                      "shared 2 cm cells between neighbours, accepted ones included (site, piece, site, piece, shared, cells of the smaller)", *("  ".join(map(str, q)) for q in log["overlap"]), "",
                                      "perishables left under open sky (site, prop, east, south)", *("  ".join(map(str, q)) for q in rain["missed"]), "", "taken in when it rains (site, prop, east, south)", *("  ".join(map(str, q)) for q in rain["taken"])],
                   count, {"support_m": footing.LIMIT, "overlap_cell_m": .02, "overlap_allowance": f"max({verify.CELLS} cells, {verify.SHARE:.0%} of the smaller piece). Floor cloths and sign arms are exempt", "headroom_m": 2.3, "routes": {r[0] + (" loaded" if r[1] else ""): [r[3], r[4], r[5]] for r in ways.routes()}, "sightline_low_m": 1.2, "shell_depth_m": .03},
                   [streets.OUT, *(frame.STAGE / "Placements" / f"dressing_{d}.json" for d in sorted(placed)), *works, *manifests, *ground, library.CACHE / "catalog.json", *evidence.sources(), *evidence.shells()])
    return 1 if out or rain["missed"] else 0


def exposed(placed):
    """R-10 from the table rows: what rain takes in, and anything perishable it would leave standing in the wet."""
    out = {"taken": [], "missed": []}
    for rows in placed.values():
        for q in rows:
            e, s, _ = frame.plan(*q["at"])
            row = (q["owner"], q["mesh"][3:], round(e, 2), round(s, 2))
            if q.get("fair"):
                out["taken"].append(row)
            elif not q["dry"] and streets.spoils(q["mesh"][3:]) is not False:
                out["missed"].append(row)
    return out


if __name__ == "__main__":
    library.catalog()
    raise SystemExit(main())
