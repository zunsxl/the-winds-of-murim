"""Check finished step heights in the cache or on the staged FBXs after export.

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/stair_check.py --fbx
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.infra import banks, bridges, kit, streets  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402


def surfaces(group, name, fbx, tread_hulls=False):
    mode = "hulls" if tread_hulls else "complex"
    if not fbx:
        _, mesh, settings = kit.load(group, name)
        if settings["collision"] != mode:
            raise ValueError(f"{name}: steps need {mode} collision")
        return np.vstack(mesh.v), mesh.hulls if tread_hulls else []

    import bpy
    manifest = json.loads((frame.STAGE / "Manifest" / f"{group}.json").read_text(encoding="utf-8"))
    row = next(r for r in manifest["meshes"] if r["name"] == name)
    if row["collision"] != mode:
        raise ValueError(f"{name}: steps need {mode} collision")
    bpy.ops.wm.fbx_import(filepath=str(frame.STAGE / row["file"]))
    objects = list(bpy.context.selected_objects)
    mesh, = [o for o in objects if o.type == "MESH" and not o.name.startswith("UCX_")]

    def coordinates(o):
        v = np.empty((len(o.data.vertices), 3), np.float32)
        o.data.vertices.foreach_get("co", v.ravel())
        transform = np.asarray(o.matrix_world)
        return v @ transform[:3, :3].T + transform[:3, 3]

    visible = coordinates(mesh)
    hulls = [coordinates(o) for o in objects if o.type == "MESH" and o.name.startswith(f"UCX_{name}_")]
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    if tread_hulls and len(hulls) != row["hulls"]:
        raise ValueError(f"{name}: {len(hulls)} of {row['hulls']} convex bodies in FBX")
    return visible, hulls if tread_hulls else []


def check_hulls(label, ax, hulls, rows, width, start=None):
    """Require all four corners of each level tread in one convex body, independently of render geometry."""
    bodies = [ax.local(v) for v in hulls]
    measured = [] if start is None else [start]
    for i, (a, b, h) in enumerate(rows):
        if start is not None:  # the stone nosing and the hidden lap behind it
            a, b = a + .005, b + .045
        corners = np.array([(x, y, h) for x in (a, b) for y in (-width / 2, width / 2)])
        top = []
        for v in bodies:
            if len(v) != 8 or abs(v[:, 2].max() - h) > .0001:
                continue
            if np.max(np.min(np.linalg.norm(v[:, None] - corners, axis=2), axis=0)) < .0001:
                top.append(v[:, 2].max())
        if len(top) != 1:
            raise ValueError(f"{label} tread {i + 1}: expected one level collision surface, got {len(top)}")
        measured.extend(top)
    peak = np.max(abs(np.diff(measured)), initial=0.)
    if peak > bridges.MAX_RISE + 1e-5:
        raise ValueError(f"{label}: collision rise {peak:.5f} m exceeds {bridges.MAX_RISE} m")
    return peak


def check_steps(label, local, treads, width, start=None, band=(.2, .44)):
    """Measure the high points of both walking lanes, avoiding the worn centre and the bevels at each nose."""
    x, y, z = local.T
    measured = [] if start is None else [[start, start]]
    for i, (a, b, h) in enumerate(treads):
        strip = (x > a + .025) & (x < b - .025)
        tops = [np.max(z[strip & (side * y > width * band[0]) & (side * y < width * band[1])], initial=-np.inf)
                for side in (-1, 1)]
        if max(abs(top - h) for top in tops) > .01 or not np.isfinite(tops).all():
            raise ValueError(f"{label} tread {i + 1}: expected {h:.4f} m, got {tops}")
        measured.append(tops)
    peak = np.max(abs(np.diff(measured, axis=0)), initial=0.)
    if peak > bridges.MAX_RISE + 1e-5:  # FBX is single precision
        raise ValueError(f"{label}: measured rise {peak:.5f} m exceeds {bridges.MAX_RISE} m")
    return peak


def check_terrain(label, ax, rows, width, footing=None):
    """A flight can be dimensionally correct while hidden under a quay or an old bank."""
    q = np.asarray(rows)
    x = np.mean(q[:, :2], axis=1)
    points = ax(x[:, None], np.linspace(-width / 2 + .1, width / 2 - .1, 9), 0)
    terrain = ground.subgrade(points[..., 0] + frame.CENTRE[0], frame.CENTRE[1] - points[..., 1])
    buried = np.argwhere(terrain > q[:, 2:3] + .001)
    if len(buried):
        i, j = buried[0]
        raise ValueError(f"{label} tread {i + 1}: terrain +{terrain[i,j]:.3f} m covers the +{q[i,2]:.3f} m tread")
    if footing is not None:
        # On the stone flights the full-width footing has a corner on each side at every riser.
        x, y, z = footing.T
        go = q[0, 1] - q[0, 0]
        edge = np.rint((x - q[0, 0]) / go).astype(int)
        near = ((edge >= 0) & (edge <= len(q)) & (abs(x - q[0, 0] - edge * go) < .001)
                & (abs(abs(y) - width / 2) < .001))
        bases = np.full((len(q) + 1, 2), np.inf)
        np.minimum.at(bases, (edge[near], (y[near] > 0).astype(int)), z[near])
        gap = np.maximum(bases[:-1], bases[1:]).max(axis=1) - terrain.min(axis=1)
        if gap.max() > .01:
            raise ValueError(f"{label} tread {gap.argmax() + 1}: footing does not reach the cut")


def verify(city, fbx=False):
    deck = bridges.south_treads(city)
    heights = np.diff([h for _, _, h in deck])
    if not ((heights[:24] > 0).all() and (heights[24:] < 0).all() and len(heights) == 38
            and deck[24][0] <= -3.999 and deck[24][1] >= 3.999 and deck[24][2] == 8.):
        raise ValueError("South arch: expected two flights of twelve up and two of seven down with a level 8 m crown")
    v, _ = surfaces("Bridges", "SM_SouthArch_Deck", fbx)
    peaks = [check_steps("South arch", bridges.SOUTH.local(v), deck, 2 * bridges.CLEAR)]

    haul = banks.HAUL
    n = haul["risers"]
    go, rise = haul["run"] / n, (haul["top"] - haul["bottom"]) / n
    rows = [(-.05, .5, haul["top"])] + [(.5 + i * go, .5 + (i + 1) * go, haul["top"] - (i + 1) * rise) for i in range(n)]
    v, _ = surfaces("Quays", "SM_HaulSteps", fbx)
    peaks.append(check_steps("Wharf", banks.haul_axis().local(v), rows, haul["width"]))
    check_terrain("Wharf", banks.haul_axis(), rows[1:], haul["width"])

    pier = next(p for p in city["piers"] if p["id"] == "East quay pier")
    a, b, _ = np.asarray(pier["line"])
    ax, n = kit.Axis(*a[:2], *(b - a)[:2]), pier["risers"]
    go, rise = np.linalg.norm((b - a)[:2]) / n, (a[2] - b[2]) / n
    rows = [(i * go, (i + 1) * go, a[2] - (i + 1) * rise) for i in range(n)]
    v, _ = surfaces("Quays", "SM_Pier_Eastquaypier", fbx)
    # Each timber spans the full width. Sample its two ends just inside the bevel.
    peaks.append(check_steps("East quay", ax.local(v), rows, 3.2, a[2], band=(.49, .50)))
    check_terrain("East quay", ax, rows, 3.2)

    count, rests, contacts = 0, 0, 0
    for sid, flights in streets.stair_groups(city).items():
        precise = sid in streets.TREAD_HULLS
        v, hulls = surfaces("Streets", f"SM_Stair_{sid.replace('-', '')}", fbx, precise)
        for f in flights:
            a, b = sorted(np.array([f["from"], f["to"]]), key=lambda p: p[2])
            ax, n = kit.Axis(*a[:2], *(b - a)[:2]), f["risers"]
            go, rise = np.linalg.norm((b - a)[:2]) / n, (b[2] - a[2]) / n
            rows = [(i * go, (i + 1) * go, a[2] + (i + 1) * rise) for i in range(n)]
            local = ax.local(v)
            peaks.append(check_steps(f["id"], local, rows, f["width"], a[2]))
            if precise:
                peaks.append(check_hulls(f["id"], ax, hulls, rows, f["width"], a[2]))
                contacts += len(rows)
            check_terrain(f["id"], ax, rows, f["width"], local)
            count += n
        for a, b, width in streets.water_landings(city, sid):
            ax = kit.Axis(*a[:2], *(b - a)[:2])
            rows = [(0., np.linalg.norm((b - a)[:2]), a[2])]
            local = ax.local(v)
            check_steps(sid + " rest", local, rows, width)
            if precise:
                check_hulls(sid + " rest", ax, hulls, rows, width)
                contacts += 1
            check_terrain(sid + " rest", ax, rows, width, local)
            rests += 1
    if not count or rests != 5:
        raise ValueError(f"Incomplete survey: {count} street risers and {rests} waterfront rests")
    print(f"ok    {'FBX' if fbx else 'cache'}: {count} street risers, {rests} waterfront rests, {contacts} tread/rest hulls, 38 arch, "
          f"{haul['risers']} wharf, {pier['risers']} pier. Maximum measured rise {100 * max(peaks):.3f} cm")


if __name__ == "__main__":
    verify(frame.load_city(), "--fbx" in sys.argv)
