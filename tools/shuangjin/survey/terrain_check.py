"""Reads the exported terrain back and measures it against the survey:

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/survey/terrain_check.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE, load_city  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402
from tools.shuangjin.survey.geom import lot_rect, resample  # noqa: E402
from tools.shuangjin.survey.terrain import tiles  # noqa: E402


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    V, F, seams, base, size_mb = [], [], {}, 0, 0.0
    soil, most = np.zeros(3), 0.0
    slots: dict[str, float] = {}
    for name, e, s, size in tiles():
        path = STAGE / "Meshes/Terrain" / f"{name}.fbx"
        size_mb += path.stat().st_size / 1e6
        bpy.ops.import_scene.fbx(filepath=str(path))
        ob = bpy.context.selected_objects[0]
        me = ob.data
        v = np.array([ob.matrix_world @ p.co for p in me.vertices])
        plan = np.stack([v[:, 0] + CENTRE[0], CENTRE[1] - v[:, 1], v[:, 2]], 1)
        for axis, at in ((0, e), (0, e + size), (1, s), (1, s + size)):
            on = np.abs(plan[:, axis] - at) < 1e-3
            seams.setdefault((axis, at), []).append((name, plan[on]))
        paint = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes[0].data.foreach_get("color", paint)
        paint = paint.reshape(-1, 4)
        for p in me.polygons:
            if me.materials[p.material_index].name.split(".")[0] == "Earth":
                q = paint[p.loop_start:p.loop_start + p.loop_total]
                soil += np.append(q[:, 1:3].mean(0), 1) * p.area
                most = max(most, float((q[:, 1] + q[:, 2]).max()))
            k = me.materials[p.material_index].name.split(".")[0]
            slots[k] = slots.get(k, 0) + p.area
            F.append([base + i for i in p.vertices])
        V.append(v)
        base += len(v)
        bpy.data.objects.remove(ob)
    v = np.vstack(V)
    print(f"check: {len(tiles())} tiles, {len(v)} vertices, {len(F)} faces, {size_mb:.0f} MB, height {v[:, 2].min():.2f} to {v[:, 2].max():.2f}")
    print("check: area by slot m2 " + ", ".join(f"{k} {a:.0f}" for k, a in sorted(slots.items(), key=lambda x: -x[1])))
    print(f"check: soil slot is {soil[0] / soil[2] * 100:.0f} % gravel, {soil[1] / soil[2] * 100:.0f} % turf, largest G + B {most:.3f}")
    lone = worst = 0
    split = 0.0
    pairs = 0
    for (axis, at), rows in seams.items():
        for i, (n0, a) in enumerate(rows):
            for n1, b in rows[i + 1:]:
                o = 1 - axis
                lo, hi = max(a[:, o].min(), b[:, o].min()), min(a[:, o].max(), b[:, o].max())
                if hi - lo < 1:
                    continue
                side = {n: next(t for t in tiles() if t[0] == n) for n in (n0, n1)}
                if side[n0][1 + axis] == side[n1][1 + axis]:
                    continue
                A, B = (q[(q[:, o] >= lo - 1e-3) & (q[:, o] <= hi + 1e-3)] for q in (a, b))
                pairs += 1
                for p, q in ((A, B), (B, A)):
                    d = np.array([np.linalg.norm(q - x, axis=1).min() for x in p])
                    lone += int((d > 0.02).sum())
                    for x in p[d > 0.02]:                          # does the other tile's edge pass through this vertex?
                        o1 = q[np.argsort(q[:, o], kind="stable")]
                        a0, b0 = o1[o1[:, o] <= x[o] + 1e-4], o1[o1[:, o] >= x[o] - 1e-4]
                        if not len(a0) or not len(b0):
                            continue
                        a0, b0 = a0[a0[:, o] > a0[-1, o] - 1e-3], b0[b0[:, o] < b0[0, o] + 1e-3]
                        t = (x[o] - a0[-1, o]) / max(b0[0, o] - a0[-1, o], 1e-9)
                        crack = min(abs(u[2] + (w[2] - u[2]) * t - x[2]) for u in a0 for w in b0)
                        if min(a0[:, 2].min(), b0[:, 2].min()) - .02 < x[2] < max(a0[:, 2].max(), b0[:, 2].max()) + .02 and len(a0) > 1:
                            crack = 0.0                            # on a vertical face
                        split = max(split, crack)
                        if crack > 0.02:
                            print(f"check:   seam {n0}/{n1} E{x[0]:.2f} S{x[1]:.2f} open by {crack:.3f} m")
                    worst = max(worst, float(d.max()))
    print(f"check: {pairs} tile seams, {lone} border vertices without a partner within 2 cm, {split:.3f} m the widest crack")
    tree = BVHTree.FromPolygons([Vector(p) for p in v], F)

    def top(e, s):
        hit = tree.ray_cast(Vector((e - CENTRE[0], CENTRE[1] - s, 400)), Vector((0, 0, -1)))
        return hit[0].z if hit[0] else np.nan
    rng = np.random.default_rng(7)
    q = np.stack([rng.uniform(0, 450, 6000), rng.uniform(0, 550, 6000)], 1)
    z = np.array([top(*p) for p in q])
    g = ground.load()
    want, zone = g.surface(q[:, 0], q[:, 1], sub=True)
    d = z - want
    print(f"check: holes {int(np.isnan(z).sum())}, mesh minus subgrade median {np.nanmedian(np.abs(d)):.3f} m, 95 % {np.nanpercentile(np.abs(d), 95):.3f}, 99 % {np.nanpercentile(np.abs(d), 99):.3f} m")
    city = load_city()
    high = []
    for st in city["streets"]:
        if st["kind"] == "deck":
            continue
        p = resample(st["points"], 0.7)
        p = p[(p[:, 0] > -250) & (p[:, 1] > -200)]
        fin = g.surface(p[:, 0], p[:, 1])[0]
        for (e, s, _), f in zip(p, fin):
            if g.land(np.array([e]), np.array([s]))[0]:
                high.append((top(e, s) - f, st["id"], round(e, 1), round(s, 1)))
    print(f"check: mesh under street surface {min(high)[0]:.2f} to {max(high)[0]:.2f} m (must stay under -0.08), {sum(x[0] > -0.08 for x in high)} of {len(high)} samples over it")
    for x in sorted(high, reverse=True)[:14]:
        if x[0] > -0.08:
            print(f"check:   {x[0]:+.2f} m {x[1]} at E{x[2]} S{x[3]}")
    flat = [(c["e"], c["s"], c["e"] + c["w"], c["s"] + c["d"]) for c in city["courts"]]
    flat += [(*np.min(x["poly"], 0), *np.max(x["poly"], 0)) for x in city["terraces"]]
    near, n = [], 0
    for x0, y0, x1, y1 in flat:
        ee, ss = (q.ravel() for q in np.meshgrid(np.arange(x0 + .25, x1 - .2, .5), np.arange(y0 + .25, y1 - .2, .5)))
        keep = g.depth(ee, ss) > ground.RIM + .03
        ee, ss = ee[keep], ss[keep]
        fin, zone = g.surface(ee, ss)
        for e, s, f in zip(ee[zone == 5], ss[zone == 5], fin[zone == 5]):
            n += 1
            d = top(e, s) - f
            if d > -0.08:
                near.append((round(d, 2), round(float(e), 1), round(float(s), 1)))
    print(f"check: mesh under courts and terraces, {len(near)} of {n} samples closer than 0.08 m {sorted(near, reverse=True)[:8]}")
    bad = []
    for x in city["lots"]:
        r = resample(np.vstack([lot_rect(x, (-.4,) * 4), lot_rect(x, (-.4,) * 4)[:1]]), 2.0)
        m = max(top(*p) for p in r) - x["floor"]
        if m > -0.2:
            bad.append((x["id"], round(m, 2)))
    print(f"check: terrain at least 0.2 m under every floor: {213 - len(bad)}/213 {bad[:5]}")


if __name__ == "__main__":
    main()
