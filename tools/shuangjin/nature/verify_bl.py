"""Independent check of the grown ivy, and the footprint of the rill and well. Run after creeper_bl.py or when walls change:

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/nature/verify_bl.py [part/parts]

Measures the distance from sampled ivy vertices to the nearest staged wall, rock or soil face, whatever grew them, and
writes Saved/nature/keepout.npy with plan points (10 cm raster) covered by the orchard rill and the village well.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE  # noqa: E402
from tools.shuangjin.nature.creeper_bl import World  # noqa: E402
from tools.shuangjin.nature.geo import CACHE, load  # noqa: E402

LIMIT = .22


def keepout():
    man = {r["name"]: r for r in json.loads((STAGE / "Manifest/Works.json").read_text(encoding="utf-8"))["meshes"]}
    rows = json.loads((STAGE / "Placements/infra.json").read_text(encoding="utf-8"))["rows"]
    out = []
    for r in rows:
        if not r["mesh"].startswith(("SM_OrchardRill", "SM_VillageWell")):
            continue
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=str(STAGE / man[r["mesh"]]["file"]))
        bpy.context.view_layer.update()
        for ob in [o for o in bpy.data.objects if o not in before]:
            if ob.type == "MESH" and not ob.name.startswith("UCX"):
                v = np.array([ob.matrix_world @ p.co for p in ob.data.vertices])
                for f in ob.data.polygons:                       # fill faces so long slabs leave no gaps
                    q = v[list(f.vertices)]
                    n = max(2, int(np.ptp(q[:, :2], 0).max() / .08) + 1)
                    t = np.linspace(0, 1, n)
                    for a in range(1, len(q) - 1):
                        u, w = np.meshgrid(t, t)
                        k = u + w <= 1.001
                        out.append(q[0, :2] + u[k][:, None] * (q[a, :2] - q[0, :2]) + w[k][:, None] * (q[a + 1, :2] - q[0, :2]))
                a = np.radians(-r.get("yaw", 0))
                m = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
                k = len(f.vertices) if len(ob.data.polygons) else 0
                pts = np.unique(np.round(np.vstack(out) * 10), axis=0) / 10 if k else np.zeros((0, 2))
                yield np.stack([(pts @ m.T)[:, 0] + r["at"][0] / 100 + CENTRE[0], CENTRE[1] - ((pts @ m.T)[:, 1] - r["at"][1] / 100)], 1)
                out = []
        for o in [o for o in bpy.data.objects if o not in before]:
            bpy.data.objects.remove(o)


def main(argv):
    part, parts = (int(v) for v in (argv[0] if argv else "0/1").split("/"))
    t0 = time.time()
    if part == 0:
        pts = np.vstack(list(keepout()))
        np.save(CACHE.parent / "keepout.npy", pts)
        print(f"[verify] keepout {len(pts)} points, e {pts[:, 0].min():.1f}..{pts[:, 0].max():.1f} s {pts[:, 1].min():.1f}..{pts[:, 1].max():.1f}", flush=True)
    w = World()
    far = total = 0
    worst, bad = 0.0, []
    for f in sorted(CACHE.glob("SM_Ivy_*.pkl"))[part::parts]:
        m = load(f.stem)
        v = np.vstack(m.v) + np.array(m.meta["at"])
        w.near(v.min(0), v.max(0))
        pick = v[np.random.default_rng(1).permutation(len(v))[:600]]
        sets = w.solid + w.soil
        d = []
        for p in pick:
            best = 1.0
            for tree, lo, hi, _ in sets:
                if (p < lo - best).any() or (p > hi + best).any():
                    continue
                hit = tree.find_nearest(Vector(p), best)
                if hit[0] is not None:
                    best = min(best, hit[3])
            d.append(best)
        d = np.array(d)
        total += len(d)
        far += int((d > LIMIT).sum())
        worst = max(worst, float(d.max()))
        if (d > LIMIT).mean() > .01:
            bad.append((f.stem, round(float((d > LIMIT).mean()), 3), round(float(d.max()), 2)))
    print(f"[verify] part {part}/{parts}: {total} samples, {far} beyond {LIMIT} m, worst {worst:.2f} m, meshes over 1 %: {bad}, {time.time() - t0:.0f}s", flush=True)


main(sys.argv[sys.argv.index("--") + 1:])
