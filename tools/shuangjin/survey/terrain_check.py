"""Reads the exported terrain back and measures it against the survey:

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/survey/terrain_check.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tools.shuangjin.common.frame import CENTRE, STAGE, load_city  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402
from tools.shuangjin.survey.geom import lot_rect, resample  # noqa: E402
from tools.shuangjin.survey.terrain import CDT_EPSILON, hairpin_cuts, tiles  # noqa: E402

TOLERANCE = .02


def street_samples(street):
    """Check the usual route plus both grades of each acute return at 5 cm or less."""
    points = resample(street["points"], .7)[:, :2]
    # Probe between cut vertices. A thin uphill triangle can breach the
    # paving for less than a step while both vertices are at the right depth.
    extra = [a + (b - a) * t for a, b in hairpin_cuts(street) for t in np.arange(.05, 1, .1)]
    return np.vstack([points, extra]) if extra else points


def border_edges(vertices, edges, axis, at):
    """Weld coincident wall vertices, retaining the edges actually exposed at a tile boundary.

    A retaining slot that ends at a border may have two faces closing its tip
    on the same tile. Such an internal edge needs no partner across the seam.
    All the geometric segments remain available as support for the other tile.
    """
    on = np.abs(vertices[:, axis] - at) <= CDT_EPSILON + .0001
    selected = edges[on[edges].all(axis=1)]
    xyz, index = np.unique(vertices[selected.ravel()], axis=0, return_inverse=True)
    pairs = index.reshape(-1, 2)
    unique, ids = np.unique(np.sort(pairs, axis=1), axis=0, return_inverse=True)
    # Only opposite windings cancel. Repeated copies of an exposed edge still need support.
    direction = np.sign(pairs[:, 1] - pairs[:, 0])
    net = np.bincount(ids.ravel(), weights=direction, minlength=len(unique))
    return xyz[unique[net != 0]], xyz[unique]


def seam_distances(points, segments):
    """3D distance to an actual segment, including verticals and differently split edges."""
    if not len(segments):
        raise ValueError("Missing neighbouring terrain edge")
    start = segments[:, 0]
    step = segments[:, 1] - start
    delta = points[:, None] - start
    t = (delta * step).sum(axis=2) / np.maximum(1e-16, (step * step).sum(axis=1))
    remainder = delta - np.clip(t, 0, 1)[:, :, None] * step
    return np.sqrt((remainder * remainder).sum(axis=2).min(axis=1))


def check_span(segments, axis, lo, hi, name):
    """Also catch missing intervals between samples, even if both tiles omit the same span."""
    intervals = np.sort(segments[:, :, 1 - axis], axis=1)
    end = lo
    for a, b in sorted(map(tuple, intervals)):
        if a > end + TOLERANCE:
            raise ValueError(f"Missing {name} border from {end:.3f} to {a:.3f}")
        end = max(end, b)
    if hi > end + TOLERANCE:
        raise ValueError(f"Incomplete {name} border at {end:.3f}")


def check_seams(seams):
    pairs = lone = 0
    split = 0.0
    for (axis, _), rows in seams.items():
        other = 1 - axis
        for name, _, lo, hi, (_, segments) in rows:
            check_span(segments, axis, lo, hi, name)
        for n0, side, lo, hi, a in rows:
            if side != 1:
                continue
            for n1, sign, low, high, b in rows:
                left, right = max(lo, low), min(hi, high)
                if sign != -1 or left >= right:
                    continue
                pairs += 1
                for (exposed, _), (_, support) in ((a, b), (b, a)):
                    if not len(exposed):
                        raise ValueError(f"No exposed border at {n0}/{n1}")
                    pts = np.unique(np.vstack((exposed[:, 0], exposed[:, 1], exposed.mean(axis=1))), axis=0)
                    pts = pts[(pts[:, other] >= left - .001) & (pts[:, other] <= right + .001)]
                    if not len(pts):
                        raise ValueError(f"Missing tile span at {n0}/{n1}")
                    dist = seam_distances(pts, support)
                    split = max(split, float(dist.max()))
                    for (x, y, z), gap in zip(pts[dist > TOLERANCE], dist[dist > TOLERANCE]):
                        lone += 1
                        print(f"check:   seam {n0}/{n1} E{x:.3f} S{y:.3f} H{z:.3f} open by {gap:.3f} m")
    print(f"check: {pairs} tile seams, {lone} exposed samples beyond 2 cm, maximum separation {split:.4f} m")
    return lone


def ragged(points, faces, kinds, against="Earth", least=.25, sharp=60):
    """Corners of the plan line between one ground and the soil: (all, turning by more than `sharp` degrees).

    A line cut through the ground bends gently. One that follows the raw triangles is a saw and reads as a torn sheet."""
    _, weld = np.unique(np.round(points, 2), axis=0, return_inverse=True)
    weld = weld.ravel()
    at = np.zeros((weld.max() + 1, 2))
    at[weld] = points[:, :2]
    sides: dict[tuple[int, int], list[str]] = {}
    for f, kind in zip(faces, kinds):
        ring = weld[list(f)]
        for a, b in zip(ring, np.roll(ring, -1)):
            sides.setdefault((min(a, b), max(a, b)), []).append(kind)
    ends: dict[int, list[int]] = {}
    for (a, b), k in sides.items():
        if len(k) == 2 and k[0] != k[1] and against in k:
            ends.setdefault(a, []).append(b)
            ends.setdefault(b, []).append(a)
    total = bad = 0
    for p, q in ends.items():
        if len(q) == 2:
            u, v = at[p] - at[q[0]], at[q[1]] - at[p]
            lu, lv = np.hypot(*u), np.hypot(*v)
            if min(lu, lv) > least:
                total += 1
                bad += bool(np.degrees(np.arccos(np.clip(u @ v / (lu * lv), -1, 1))) > sharp)
    return total, bad


def main():
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    bpy.ops.wm.read_factory_settings(use_empty=True)
    V, F, seams, base, size_mb = [], [], {}, 0, 0.0
    soil, most = np.zeros(3), 0.0
    slots: dict[str, float] = {}
    saw = np.zeros(2, int)
    for name, e, s, size in tiles():
        path = STAGE / "Meshes/Terrain" / f"{name}.fbx"
        size_mb += path.stat().st_size / 1e6
        bpy.ops.import_scene.fbx(filepath=str(path))
        ob = bpy.context.selected_objects[0]
        me = ob.data
        v = np.array([ob.matrix_world @ p.co for p in me.vertices])
        plan = np.stack([v[:, 0] + CENTRE[0], CENTRE[1] - v[:, 1], v[:, 2]], 1)
        # Keep each polygon's directed edges. Mesh edges alone discard adjacency.
        loops = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loops)
        starts = np.empty(len(me.polygons), dtype=np.int32)
        me.polygons.foreach_get("loop_start", starts)
        edges = np.column_stack((loops, np.roll(loops, -1)))
        edges[np.roll(starts, -1) - 1, 1] = loops[starts]
        for axis, at, sign, lo in ((0, e, -1, s), (0, e + size, 1, s), (1, s, -1, e), (1, s + size, 1, e)):
            border = border_edges(plan, edges, axis, at)
            seams.setdefault((axis, at), []).append((name, sign, lo, lo + size, border))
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
        kinds = [me.materials[p.material_index].name.split(".")[0] for p in me.polygons]
        if len(set(kinds)) > 1:
            dry = [i for i, p in enumerate(me.polygons) if min(v[j][2] for j in p.vertices) > -.3]
            saw += ragged(v, [me.polygons[i].vertices for i in dry], [kinds[i] for i in dry])
        V.append(v)
        base += len(v)
        bpy.data.objects.remove(ob)
    v = np.vstack(V)
    print(f"check: {len(tiles())} tiles, {len(v)} vertices, {len(F)} faces, {size_mb:.0f} MB, height {v[:, 2].min():.2f} to {v[:, 2].max():.2f}")
    print("check: area by slot m2 " + ", ".join(f"{k} {a:.0f}" for k, a in sorted(slots.items(), key=lambda x: -x[1])))
    print(f"check: soil slot is {soil[0] / soil[2] * 100:.0f} % gravel, {soil[1] / soil[2] * 100:.0f} % turf, largest G + B {most:.3f}")
    share = saw[1] / max(saw[0], 1)
    print(f"check: rock and mud end in the soil along {saw[0]} corners, {share * 100:.1f} % sharp (a saw above 15 %)")
    lone = check_seams(seams)
    tree = BVHTree.FromPolygons([Vector(p) for p in v], F)

    def top(e, s):
        hit = tree.ray_cast(Vector((e - CENTRE[0], CENTRE[1] - s, 400)), Vector((0, 0, -1)))
        if hit[0] is None or not np.isfinite(hit[0].z):
            raise ValueError(f"Terrain hole at E{e:.3f} S{s:.3f}")
        return hit[0].z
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
        p = street_samples(st)
        p = p[(p[:, 0] > -250) & (p[:, 1] > -200)]
        fin = g.surface(p[:, 0], p[:, 1])[0]
        for (e, s), f in zip(p, fin):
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
    if share > .15 or lone or any(d > -.08 for d, *_ in high) or near or bad:
        raise ValueError("Terrain material line, seam, street, court or building clearance failed")


if __name__ == "__main__":
    main()
