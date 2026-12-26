"""Runs in Blender: looks for faces seen from behind, which the engine would not draw, and proves the court stays hidden.

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/audit.py walk|streets|court|estuary

walk, streets: rays from a 1.6 m eye along the ways, both directions. A ray whose first hit is a backface is a hole in the engine.
court: 432 yard cells from the crown and the landing at 1.6 m and 2.2 m, and rays to water through both views.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.infra import kit  # noqa: E402
from tools.shuangjin.infra.walls import MOON, court_window  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402

THIN = ("Water", "Cloth", "Rope", "Paper", "Lacquer_Cinnabar")
CITY = frame.load_city()


def placed(near, reach, skip=(), include=()):
    """(name, vertices in Blender city metres, faces, slot names per face) for placements within reach of a plan point."""
    rows = json.loads((frame.STAGE / "Placements/infra.json").read_text(encoding="utf-8"))["rows"]
    eye = kit.P(*near[:2])[:2]
    for r in rows:
        if r["mesh"].startswith(tuple(skip)) or (include and not r["mesh"].startswith(include)):
            continue
        path = next(kit.CACHE.glob(f"*__{r['mesh']}.box"))
        b = np.array([float(v) for v in path.read_text().split()])
        at = np.array([r["at"][0], -r["at"][1], r["at"][2]]) / 100
        turn = kit.rot_z(-r["yaw"])
        if not at.any():
            away = np.maximum(np.maximum(b[:2] - eye, eye - b[3:5]), 0)
        else:
            away = at[:2] - eye
        if np.linalg.norm(away) > reach:
            continue
        m = kit.load(*path.stem.split("__", 1))[1]
        yield r["mesh"], np.vstack(m.v) @ turn.T + at, m.faces, [m.slots[k] for k in m.fmat]


def tree(near, reach, skip=()):
    verts, faces, tag, base = [], [], [], 0
    for name, v, f, slot in placed(near, reach, skip):
        keep = [i for i, s in enumerate(slot) if not s.startswith(THIN)]
        verts.append(v)
        faces += [tuple(base + j for j in f[i]) for i in keep]
        tag += [name] * len(keep)
        base += len(v)
    v = np.vstack(verts)
    return BVHTree.FromPolygons(v.tolist(), faces), tag


def cast(bvh, o, d, far):
    return bvh.ray_cast(Vector(o), Vector(d), far)


def lookout(points, label, reach=42.0, rays=(56, 30)):
    """points: (e, s, height of eye, heading in plan degrees). Reports every mesh whose inside can be seen."""
    found, total, group = {}, 0, []
    for p in points:
        if not group or math.dist(p[:2], group[0][:2]) < 14:
            group.append(p)
        else:
            total += _look(group, found, reach, rays)
            group = [p]
    total += _look(group, found, reach, rays)
    print(f"[audit] {label}: {total} rays from {len(points)} eyes, {sum(v[0] for v in found.values())} meet a backface first", flush=True)
    for name, (n, where) in sorted(found.items(), key=lambda t: -t[1][0])[:40]:
        print(f"[audit]   {n:5d} {name} e.g. from E{where[0]:.1f} S{where[1]:.1f} at E{where[2]:.2f} S{where[3]:.2f} +{where[4]:.2f} ({where[5]:.1f} m)", flush=True)
    return sum(v[0] for v in found.values())


def _look(group, found, reach, rays):
    bvh, tag = tree(group[len(group) // 2], reach + 14)
    n = 0
    for e, s, h, head in group:
        o = kit.P(e, s, h)
        for a in np.linspace(-50, 50, rays[0]):
            for t in np.linspace(-32, 30, rays[1]):
                y, q = math.radians(head + a), math.radians(t)
                d = np.array([math.cos(y) * math.cos(q), -math.sin(y) * math.cos(q), math.sin(q)])
                n += 1
                loc, nor, k, dist = cast(bvh, o, d, reach)
                if loc is not None and nor.dot(Vector(d)) > .02:
                    ground_ = ground.subgrade(loc.x + 225, 275 - loc.y)
                    if loc.z < ground_ - .01:  # behind the terrain mesh
                        continue
                    c = found.setdefault(tag[k], [0, (e, s, loc.x + 225, 275 - loc.y, loc.z, dist)])
                    c[0] += 1
    return n


def along(points, step):
    p = np.array(points, float)
    out = []
    for a, b in zip(p, p[1:]):
        L = float(np.linalg.norm((b - a)[:2]))
        if L < .5:
            continue
        head = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        for k in range(max(1, int(L / step))):
            q = a + (b - a) * (k + .5) / max(1, int(L / step))
            out += [(q[0], q[1], q[2] + 1.6, head), (q[0], q[1], q[2] + 1.6, head + 180)]
    return out


def court_water(bvh, tag):
    """From the signal view, sample the inner reveal and trace the rays through the outer one to water level."""
    window = court_window(CITY, "SJ-03-court")
    eye = kit.P(291, 259, 11.6)
    a, b = np.asarray(window["mesh_from"]), np.asarray(window["mesh_to"])
    failures, candidates = {}, []
    for xy in np.linspace(a, b, 23)[1:-1]:
        for z in np.linspace(window["sill"], window["head"], 15)[1:-1]:
            d = kit.P(*xy, z) - eye
            d /= np.linalg.norm(d)
            far = -eye[2] / d[2]
            hit, _, k, _ = cast(bvh, eye, d, far)
            if hit is None:
                candidates.append(far * d)
            else:
                failures[tag[k]] = failures.get(tag[k], 0) + 1
    hits = []
    if candidates:
        q = eye + np.asarray(candidates)[:, None, :] * np.linspace(.02, 1, 1501)[None, :, None]
        e, s = q[..., 0] + 225, 275 - q[..., 1]
        clear = ~(ground.on_land(e, s) & (ground.height(e, s) >= q[..., 2])).any(axis=1)
        hits = np.linalg.norm(np.asarray(candidates)[clear], axis=1)
    print(f"[audit] SJ-03 paired openings at E291 S259 +11.6: {len(hits)} of 273 samples reach water through the "
          f"infrastructure and building masses. Blockers: {failures}", flush=True)
    return len(hits)


def court_faults(water, views):
    """What fails the court audit. views: (name, floor cells seen, standing-height points seen) for each eye outside the yard."""
    faults = [] if water else ["no sample through the paired openings reaches water"]
    for name, floor, standing in views:
        if floor or standing:
            faults.append(f"{name} sees {floor} floor cells and {standing} standing-height points of the yard")
    return faults


def court():
    """Finished meshes only: the other builders' houses and terrain can hide more, never less."""
    screens = ("SM_Bank", "SM_Slip", "SM_Court", "SM_Sling", "SM_Tile", "SM_WestWalk", "SM_TeaG", "SM_Retaining", "SM_InletG")
    v, f, tag, base = [], [], [], 0
    for name, q, faces, _ in placed((255, 320, 0), 400, include=screens):
        v.append(q)
        f += [tuple(base + j for j in t) for t in faces]
        tag += [name] * len(faces)
        base += len(q)
    m = kit.Mesh("masses")
    for l in CITY["lots"]:
        h = l["storeys"] * 4
        m.box(kit.P(l["e"], l["s"], l["floor"] + h / 2 - .5), (l["w"], l["d"], h + 1), "Plaster_Damp", kit.rot_z(-l["yaw"]))
    v.append(np.vstack(m.v))
    f += [tuple(base + j for j in t) for t in m.faces]
    tag += ["building"] * len(m.faces)
    bvh = BVHTree.FromPolygons(np.vstack(v).tolist(), f)
    cells = [(282.5 + i, 247.5 + j) for i in range(18) for j in range(24)]
    A, B = np.array([277.6, 252.0]), np.array([271.8, 256.5])
    run = (B - A) / np.linalg.norm(B - A)
    water, views = court_water(bvh, tag), []
    for name, (e, s, h) in (("crown", (168.634, 344.902, 8.0)), ("landing", (183.0, 388.0, 5.6))):
        for eye in (1.6, 2.2):
            o, seen, through, cross = kit.P(e, s, h + eye), [], 0, 0
            for c in cells:
                for z in (10.02, 11.0, 11.8):  # paving, waist and head of someone standing in the cell
                    g = kit.P(*c, z)
                    d = g - o
                    L = float(np.linalg.norm(d))
                    loc, _, k, dist = cast(bvh, o, d / L, L - .05)
                    if loc is None:  # the ground itself hides a floor that lies above the eye
                        q = o + d * np.linspace(.01, .995, int(L * 4))[:, None]
                        if (ground.height(q[:, 0] + 225, 275 - q[:, 1]) > q[:, 2] + .02).any():
                            continue
                    if loc is None and z < 10.1:
                        seen.append(c)
                    elif loc is None:
                        through += 1
                    p, r = np.array([e, s]), np.array(c) - (e, s)  # where the line crosses the screen, if it does
                    den = r[0] * run[1] - r[1] * run[0]
                    t, u = ((A - p)[0] * run[1] - (A - p)[1] * run[0]) / den, ((A - p)[0] * r[1] - (A - p)[1] * r[0]) / den
                    at = A + run * u
                    cross += 0 < t < 1 and math.hypot(math.dist(at, MOON[:2]), o[2] + d[2] * t - MOON[2]) < MOON[3]
            print(f"[audit] {name} +{h + eye:.1f}: {len(seen)} of 432 floor cells visible, {through} of 864 standing-height points visible, "
                  f"{cross} of 1296 lines pass through the opening", flush=True)
            views.append((f"{name} +{h + eye:.1f}", len(seen), through))
    # water through the opening from the centre of the yard
    for e in (291, 288, 285, 282):
        o, hit, best = kit.P(e, 259, 11.6), 0, None
        n = 0
        for x in np.linspace(-1, 1, 25):
            for z in np.linspace(-1, 1, 25):
                if x * x + z * z > .95:
                    continue
                n += 1
                w = kit.P(*(np.array(MOON[:2]) + run * x * MOON[3]), MOON[2] + z * MOON[3])
                d = (w - o) / np.linalg.norm(w - o)
                if d[2] >= -1e-4:
                    continue
                far = min(o[2] / -d[2], 1500)
                r = np.arange(17, far, .5)
                q = o + np.outer(r, d)
                g = np.where(ground.on_land(q[:, 0] + 225, 275 - q[:, 1]), ground.height(q[:, 0] + 225, 275 - q[:, 1]), -9)
                if (g > q[:, 2]).any() or cast(bvh, o, d, far)[0] is not None or far >= 1500:
                    continue
                hit += 1
                best = far if best is None else min(best, far)
        print(f"[audit] water through the opening from E{e} S259 +11.6: {100 * hit / n:.0f} % of it" + (f", nearest {best:.0f} m" if best else ""), flush=True)
    return court_faults(water, views)


def estuary():
    """What the opening really shows from the yard: rays against every exported house, landmark, plant and prop in the cone."""
    import bpy
    index = {}
    for f in (frame.STAGE / "Manifest").glob("*.json"):
        for r in json.loads(f.read_text(encoding="utf-8"))["meshes"]:
            index[r["name"]] = r
    A, B = np.array([277.6, 252.0]), np.array([271.8, 256.5])
    run = (B - A) / np.linalg.norm(B - A)
    eye = np.array([291.0, 259.0])
    way = (np.array(MOON[:2]) - eye) / np.linalg.norm(np.array(MOON[:2]) - eye)
    cache, verts, faces, tag, base = {}, [], [], [], 0
    for table in sorted((frame.STAGE / "Placements").glob("*.json")):
        if table.name.startswith(("infra", "berths", "doors", "lights", "effects", "rooms", "occupied")):
            continue
        for r in json.loads(table.read_text(encoding="utf-8")).get("rows", []):
            m = index.get(r["mesh"])
            if m is None or m["group"] in ("Vista", "Terrain", "Engine"):
                continue
            size = float(np.linalg.norm(np.maximum(np.abs(m["min"][:2]), np.abs(m["max"][:2])))) * float(np.max(r.get("scale", 1)))
            c = np.array([r["at"][0] / 100 + 225, r["at"][1] / 100 + 275]) - eye
            t, off = float(c @ way), abs(float(c[0] * way[1] - c[1] * way[0]))
            if not (0 < t < 700 or size > 150) or off > size + .085 * max(t, 0) + 1.5:
                continue
            if r["mesh"] not in cache:
                before = set(bpy.data.objects)
                bpy.ops.import_scene.fbx(filepath=str(frame.STAGE / m["file"]))
                v, f, n = [], [], 0
                for o in [o for o in bpy.data.objects if o not in before]:
                    if o.type == "MESH" and not o.name.startswith("UCX_"):
                        w = np.array(o.matrix_world)
                        q = np.empty(len(o.data.vertices) * 3)
                        o.data.vertices.foreach_get("co", q)
                        v.append(q.reshape(-1, 3) @ w[:3, :3].T + w[:3, 3])
                        f += [tuple(n + i for i in p.vertices) for p in o.data.polygons]
                        n += len(v[-1])
                    bpy.data.objects.remove(o)
                cache[r["mesh"]] = (np.vstack(v), f)
            v, f = cache[r["mesh"]]
            s = r.get("scale", 1)
            rot = kit.rot_z(-r["yaw"])
            for key, ax, sign in (("pitch", 1, -1), ("roll", 0, 1)):
                if r.get(key):
                    a = math.radians(sign * r[key])
                    k = np.eye(3)
                    i, j = ((2, 0) if ax == 1 else (1, 2))
                    k[i, i] = k[j, j] = math.cos(a)
                    k[j, i], k[i, j] = math.sin(a), -math.sin(a)
                    rot = rot @ k
            verts.append((v * np.asarray(s)) @ rot.T + np.array([r["at"][0], -r["at"][1], r["at"][2]]) / 100)
            faces += [tuple(base + i for i in p) for p in f]
            tag += [r["mesh"]] * len(f)
            base += len(v)
    city = BVHTree.FromPolygons(np.vstack(verts).tolist(), faces)
    own, own_tag = tree((MOON[0], MOON[1], 0), 260)
    print(f"[audit] real sightline: {len(tag)} faces of {len(cache)} assets in the cone", flush=True)
    for eye_h in (1.6, 2.2):
        o = kit.P(291, 259, 10 + eye_h)
        n, hit, near, why = 0, 0, 1e9, {}
        for x in np.linspace(-1, 1, 61):
            for z in np.linspace(-1, 1, 61):
                if x * x + z * z > .97:
                    continue
                n += 1
                w = kit.P(*(np.array(MOON[:2]) + run * x * MOON[3]), MOON[2] + z * MOON[3])
                d = (w - o) / np.linalg.norm(w - o)
                if d[2] >= -1e-4:
                    why["above the horizon"] = why.get("above the horizon", 0) + 1
                    continue
                far = min(o[2] / -d[2], 1400)
                a, b = cast(own, o, d, far), cast(city, o, d, far)
                first = min((q for q in ((a[3], own_tag[a[2]] if a[0] else ""), (b[3], tag[b[2]] if b[0] else "")) if q[1]), default=None)
                r = np.arange(17, far, .5)
                q = o + np.outer(r, d)
                land = np.where(ground.on_land(q[:, 0] + 225, 275 - q[:, 1]), ground.height(q[:, 0] + 225, 275 - q[:, 1]), -9)
                g = np.flatnonzero(land > q[:, 2])
                if len(g) and (first is None or r[g[0]] < first[0]):
                    first = (r[g[0]], f"ground at E{q[g[0], 0] + 225:.0f} S{275 - q[g[0], 1]:.0f}")
                if first:
                    key = first[1] if not first[1].startswith("ground") else "ground"
                    why[key] = why.get(key, 0) + 1
                elif far < 1400:
                    hit += 1
                    near = min(near, far)
        top = ", ".join(f"{k} {100 * v / n:.0f} %" for k, v in sorted(why.items(), key=lambda t: -t[1])[:7])
        print(f"[audit] real view from E291 S259 at eye {eye_h} m: open water fills {100 * hit / n:.1f} % of the opening" + (f", from {near:.0f} m out" if hit else "") + f". Rest: {top}", flush=True)


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:]
    if "walk" in want:
        st = next(t for t in CITY["streets"] if t["id"] == "ST-26")
        lookout(along(st["points"], 3.0) + along([(280, 246, 10), (280, 274, 10)], 4) + along([(291, 246, 10), (291, 268, 10)], 5) + along([(299, 259, 10), (283, 259, 10)], 4), "bank walk and court")
        lookout([(190, 338.5, 1.7, 155), (150, 352, 1.7, -15), (176, 341, 1.7, 100), (163, 349, 1.7, -90), (170, 337, 1.7, 60)], "south arch from the water")
        lookout(along([(162.78, 327.35, 4), (168.6, 344.9, 8), (176.03, 367.09, 5.6)], 4), "south arch deck")
    if "streets" in want:
        pts = []
        for t in CITY["streets"]:
            if t["id"] != "ST-26" and t["kind"] != "deck":
                pts += along(t["points"], 9.0)
        lookout(pts, "all other streets", 30.0, (40, 20))
        lookout([(p["line"][-1][0], p["line"][-1][1], max(1.7, p["line"][-1][2] + 1.6), 0 if p["line"][-1][0] < 200 else 180) for p in CITY["piers"]], "piers")
    if "court" in want:
        faults = court()
        if faults:
            raise RuntimeError("Court audit: " + "; ".join(faults))
    if "estuary" in want:
        estuary()
