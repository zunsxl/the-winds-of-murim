"""Sweep every landmark door leaf through its full travel against the render geometry around it.

  python -m tools.shuangjin.arch.landmarks.doorways [--staged] [names]

By default the named landmarks and the leaves are built in memory, so a source change can be checked before any export.
--staged reads the exported FBX files and the placement table instead. Prints one line per door and fails on any contact.

Each door is measured in its own frame, in metres: u along the wall towards the actor's +X, v outwards, z up from the
threshold. AMurimDoorActor slides a leaf along u and swings a pair towards -v. Furnishing is not included.
"""
from __future__ import annotations

import importlib
import json
import math
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from tools.shuangjin.arch import doors as leafs
from tools.shuangjin.arch.landmarks.build import NAMES
from tools.shuangjin.common import frame

EPS = .0002
SILL = .05                              # raised thresholds reach 45 mm, under the foot of a closed leaf
LOAD = (1.2, .5, 2.4)                   # width, depth and height of a porter with a load, walked 0.9 m either side
LOTS = dict(zip(NAMES, ("D1-01", "D2-01", "D3-01", "D3-02", "D4-01", "D4-02", "D6-01", "D6-02")))
SWING = {"DoubleHinged": 105, "CourtyardGate": 100}


def triangles(faces, vertices):
    """Fan a list of polygons, skipping none, into an (n, 3, 3) array."""
    by = {}
    for f in faces:
        by.setdefault(len(f), []).append(f)
    return np.concatenate([vertices[np.asarray(f)[:, [0, i, i + 1]]] for n, f in by.items() for i in range(1, n - 1)])


def of_mesh(mesh):
    return triangles(mesh.faces, np.vstack(mesh.v))


def built(name):
    """Door rows, lot and render triangles of one landmark, straight from its builder."""
    L = importlib.import_module(f"tools.shuangjin.arch.landmarks.{name}").build()
    return {"lot": L.lot, "floor": L.floor, "doors": L.doors, "parts": {m.name: of_mesh(m) for m in L.parts.values()},
            "hulls": [h for m in L.parts.values() for h in m.hulls], "rooms": L.rooms, "levels": sorted({round(r["floor"], 3) if r["floor"] > .3 else 0.0 for r in L.rooms})}


def built_leaves():
    return {m.name: of_mesh(m) for m in leafs.leaves()}


def read(name):
    return json.loads((frame.STAGE / name).read_text(encoding="utf-8"))


def of_fbx(row):
    """Render triangles of an exported mesh, without its collision hulls."""
    from tools.shuangjin.arch.check_stairs import _parse_fbx_nodes
    data = (frame.STAGE / row["file"]).read_bytes()
    objects = next(n.children for n in _parse_fbx_nodes(data, 27, len(data), struct.unpack_from("<I", data, 23)[0]) if n.name == "Objects")
    mesh, = [n for n in objects if n.name == "Geometry" and n.props[1].split("\0")[0] == row["name"]]
    fields = {n.name: n for n in mesh.children}
    ix = np.array(fields["PolygonVertexIndex"].props[0])
    ends = np.flatnonzero(ix < 0)
    ix[ends] = ~ix[ends]
    size = np.diff(ends, prepend=-1)
    faces = [ix[ends[size == n, None] - np.arange(n - 1, -1, -1)] for n in np.unique(size)]
    v = np.asarray(fields["Vertices"].props[0]).reshape(-1, 3)
    return np.concatenate([v[f[:, [0, i, i + 1]]] for f in faces for i in range(1, f.shape[1] - 1)])


def staged_leaves():
    return {m["name"]: of_fbx(m) for m in read("Manifest/Doors.json")["meshes"]}


def staged(lot_id):
    """The same record from the exported meshes and placements."""
    lot = next(x for x in frame.load_city()["lots"] if x["id"] == lot_id)
    stock = {m["name"]: m for m in read("Manifest/Landmarks.json")["meshes"]}
    used = [r["mesh"] for r in read("Placements/landmarks.json")["rows"] if r["owner"] == lot_id]
    rows = [r for r in read("Placements/doors_landmarks.json")["rows"] if r["lot"] == lot_id]
    return {"lot": lot, "floor": float(lot["floor"]), "doors": rows, "parts": {n: of_fbx(stock[n]) for n in used}}


def travel():
    """Slide distance in metres, from the runtime door config the actor reads."""
    data = json.loads((frame.ROOT / "Content/Data/Crossings/ShuangjinDoors.json").read_text(encoding="utf-8"))
    return data["variants"]["SlidingLattice"]["slideDistanceCm"] / 100


def door_frame(place, row):
    """Threshold and (u, v, z) axes of a door as columns, in the lot-local east/north/up metres of the meshes."""
    lot, (e, s, h) = place["lot"], frame.plan(*row["at"])
    t, de, ds = math.radians(lot["yaw"]), e - lot["e"], s - lot["s"]
    at = np.array([de * math.cos(t) + ds * math.sin(t), de * math.sin(t) - ds * math.cos(t), h - place["floor"]])
    q = math.radians(row["yaw"] - lot["yaw"])
    return at, np.array([[math.sin(q), math.cos(q), 0], [math.cos(q), -math.sin(q), 0], [0, 0, 1.0]])


def leaf_frame(tri):
    """The importer mirrors local y, so the leaf's modelled -y face looks out."""
    return tri * (1, -1, 1)


def clip(tri, lo, hi):
    """Points of the triangles left inside a box. Grazing contact within EPS does not count."""
    lo, hi = np.asarray(lo) + EPS, np.asarray(hi) - EPS
    tri = tri[((tri.max(1) > lo) & (tri.min(1) < hi)).all(1)]
    whole = ((tri >= lo) & (tri <= hi)).all((1, 2))
    out = [tri[whole].reshape(-1, 3)]
    for t in tri[~whole]:
        poly = list(t)
        for k in range(3):
            for sg, edge in ((1, lo[k]), (-1, hi[k])):
                nxt = []
                for a, b in zip(poly, poly[1:] + poly[:1]):
                    x, y = sg * (a[k] - edge), sg * (b[k] - edge)
                    if x >= 0:
                        nxt.append(a)
                    if x * y < 0:
                        nxt.append(a + (b - a) * x / (x - y))
                poly = nxt
        if poly:
            out.append(np.asarray(poly))
    return np.concatenate(out)


def slide(row, leaf, around, run):
    """One sliding leaf: contacts over its run, gaps on both faces, and the way through once it is parked."""
    lo, hi = leaf.min((0, 1)), leaf.max((0, 1))
    shift = np.array([row["slide"] * run, 0, 0])
    a, b = lo + np.minimum(shift, 0), hi + np.maximum(shift, 0)
    hit = clip(around, a, b)
    near = clip(around, a - (0, .6, 0), b + (0, .6, 0))
    mid = (a[1] + b[1]) / 2
    behind, front = near[near[:, 1] < mid][:, 1], near[near[:, 1] >= mid][:, 1]
    half = row["width"] / 200
    # clear width between the parked leaf's nearer edge and the far jamb
    parked = (lo + shift, hi + shift)
    edge = parked[0][0] if row["slide"] > 0 else -parked[1][0]
    return {"track": (a, b), "parked": parked, "contact": hit, "depth": float(np.ptp(hit[:, 1])) if len(hit) else 0.0,
            "back": float(a[1] - behind.max()) if len(behind) else math.inf, "front": float(front.min() - b[1]) if len(front) else math.inf,
            "clears": float(edge - half)}


def profile(leaf):
    """A swung leaf as boxes: thin at the hinge, deeper over battens and nail heads, deepest at the ring near its free edge."""
    lo, hi = leaf.min((0, 1)), leaf.max((0, 1))
    us, zs = (lo[0] - .001, .024, .2, hi[0] - .2, hi[0] + .001), (lo[2] - .001, .15, 2.35, hi[2] + .001)
    out = []
    for u0, u1 in zip(us, us[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            p = clip(leaf, (u0, -1, z0), (u1, 1, z1))
            if len(p):
                out.append((p.min(0), p.max(0)))
    return out


def swing(row, leaf, around, step=2.5):
    """Both leaves of a hinged pair. Returns the points where wall, frame, threshold or stock enter either leaf's arc."""
    boxes = profile(leaf)
    w, turn, hits = row["width"] / 200, SWING[row["variant"]], []
    for side in (0, 1):
        for deg in np.arange(0, turn + step / 2, step):
            q = math.radians(-deg if side == 0 else 180 + deg)
            c, s = math.cos(q), math.sin(q)
            local = (around - (-w if side == 0 else w, 0, 0)) @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            local = local[((local.min(1) < boxes[-1][1] + (0, .1, 0)) & (local.max(1) > boxes[0][0] - (0, .1, 0))).all(1)]
            p = np.concatenate([clip(local, *b) for b in boxes])
            if len(p):
                hits.append((side, float(min(deg, turn)), p))
    return hits


def passage(centre, around, extra=()):
    """What a loaded porter would touch walking straight through a doorway centred on u = centre."""
    w, d, h = LOAD
    lo, hi = np.array([centre - w / 2, -.9 - d / 2, SILL]), np.array([centre + w / 2, .9 + d / 2, SILL + h])
    boxes = [i for i, (a, b) in enumerate(extra) if (np.maximum(a, lo) < np.minimum(b, hi) - EPS).all()]
    return clip(around, lo, hi), boxes


def meeting(one, two):
    """Do two closed leaves that part along u share any depth where their widths overlap? A cover strip must pass outside its partner."""
    lo, hi = max(one[..., 0].min(), two[..., 0].min()), min(one[..., 0].max(), two[..., 0].max())
    if hi - lo <= 2 * EPS:
        return False
    a, b = (clip(t, (lo, -1, 0), (hi, 1, 9))[:, 1] for t in (one, two))
    return bool(len(a) and len(b) and max(a.min(), b.min()) < min(a.max(), b.max()) - EPS)


def cover(around, lo, hi, centre):
    """How far the closed leaf or pair reaches over the left jamb, the right jamb and the lintel. Negative means a gap to see through."""
    side = clip(around, (centre - 3, -.4, .3), (centre + 3, .4, 2.2))[:, 0]
    head = clip(around, (centre - .3, -.4, 2.3), (centre + .3, .4, 3.0))[:, 2]
    return float(side[side < centre].max() - lo[0]), float(hi[0] - side[side > centre].min()), float(hi[2] - head.min())


def survey(place, leaves, run=None):
    """Measure all doors of one landmark. contact, crossed and blocked are empty lists of names on a sound door."""
    run = travel() if run is None else run
    out, tracks, pairs = [], [], {}
    for row in place["doors"]:
        at, axes = door_frame(place, row)
        parts = {}
        for name, tri in place["parts"].items():
            near = ((tri.min(1) < at + (5, 5, 3.5)) & (tri.max(1) > at - (5, 5, .5))).all(1)     # long sills have no corner nearby
            parts[name] = (tri[near] - at) @ axes
        leaf, rec = leaf_frame(leaves[row["leaf"]]), {"id": row["id"], "variant": row["variant"], "slide": row.get("slide", 0), "blocked": []}
        if row["variant"] == "Sliding":
            every = np.concatenate(list(parts.values()))
            rec.update(slide(row, leaf, every, run))
            rec["contact"] = [n for n, tri in parts.items() if len(clip(tri, *rec["track"]))]
            # the pair in the Martial Hall shares one opening, so look for a partner beside this leaf
            mate = [r for r in place["doors"] if r is not row and r["variant"] == "Sliding" and r["yaw"] == row["yaw"] and
                    np.linalg.norm((np.array(door_frame(place, r)[0]) - at)) < row["width"] / 100 + .1]
            centre = float(((door_frame(place, mate[0])[0] - at) @ axes)[0] / 2) if mate else 0.0
            ends, shut_box = [rec["parked"]], [leaf.min((0, 1)), leaf.max((0, 1))]
            if mate:
                shift = np.array([2 * centre, 0, 0])
                one = leaf_frame(leaves[mate[0]["leaf"]])
                gone = shift + (mate[0]["slide"] * run, 0, 0)
                ends.append((one.min((0, 1)) + gone, one.max((0, 1)) + gone))
                pairs[row["id"]] = mate[0]["id"]
                shut_box = [np.minimum(shut_box[0], one.min((0, 1)) + shift), np.maximum(shut_box[1], one.max((0, 1)) + shift)]
            rec["cover"] = cover(every, *shut_box, centre)
            pts, shut = passage(centre, every, ends)
            rec["blocked"] = (["building"] if len(pts) else []) + [f"leaf {i}" for i in shut]
            world = np.sort(np.array([at + axes @ rec["track"][0], at + axes @ rec["track"][1]]), axis=0)
            # partners part from a shared meeting line, so they are closest when shut. Any other track must stay clear throughout.
            rec["crossed"] = [k for k, a, b in tracks if k != pairs.get(row["id"]) and (np.maximum(a, world[0]) < np.minimum(b, world[1]) - EPS).all()]
            if mate and (mate[0]["slide"] == row["slide"] or meeting(leaf, one + shift)):
                rec["crossed"].append(mate[0]["id"])
            tracks.append((row["id"], *world))
        else:
            hits = {n: swing(row, leaf, tri) for n, tri in parts.items()}
            rec["reach"] = {n: max(float(p[:, 0].max()) for _, _, p in h) for n, h in hits.items() if h}
            rec["contact"], rec["crossed"] = list(rec["reach"]), []
            if len(passage(0, np.concatenate(list(parts.values())))[0]):
                rec["blocked"] = ["building"]
        out.append(rec)
    return out


def measured(name, only=""):
    """Build one landmark and survey its doors, or those whose id contains only. Meant for a worker process."""
    place = built(name)
    place["doors"] = [r for r in place["doors"] if only in r["id"]]
    return place, survey(place, built_leaves())


def describe(rec):
    text = f"{rec['id']} {rec['variant']}"
    if rec["variant"] == "Sliding":
        text += f" slides {rec['slide']:+d}: overlap {rec['depth'] * 1000:.1f} mm, wall gap {rec['back'] * 1000:.1f} mm, room gap {rec['front'] * 1000:.0f} mm, opening clear by {rec['clears'] * 1000:.0f} mm, laps {' '.join(f'{c * 1000:.0f}' for c in rec['cover'])} mm"
    faults = [f"{k} {rec[k]}" for k in ("contact", "crossed", "blocked") if rec[k]]
    return text + (" FAULT " + "; ".join(faults) if faults else " ok")


def main(args):
    names = [a for a in args if not a.startswith("--")] or list(NAMES)
    if "--staged" in args:
        leaves = staged_leaves()
        found = [survey(staged(LOTS[n]), leaves) for n in names]
    else:
        with ProcessPoolExecutor(4) as ex:
            found = [records for _, records in ex.map(measured, names)]
    bad = 0
    for rec in (r for records in found for r in records):
        print(describe(rec))
        bad += bool(rec["contact"] or rec["crossed"] or rec["blocked"])
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
