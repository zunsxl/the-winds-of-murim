"""Is a point free of the exported collision? Offline, from the staged meshes and the placement tables.

  python -m tools.shuangjin.engine.solids        every registered camera and every frame of the recorded walks

It uses what the engine gets: the UCX hulls of a mesh, or its triangles where the manifest says "complex". Pieces the
tables mark as not solid are left out, as in assemble.py. Door leaves and moored boats are actors of their own and are
not checked.
"""
from __future__ import annotations

import math
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.arch.check_stairs import FBX_MAGIC, _parse_fbx_nodes, triangles  # noqa: E402
from tools.shuangjin.common.frame import STAGE, ue as world_cm  # noqa: E402
from tools.shuangjin.engine import tables  # noqa: E402

# MeasureCaptureLensOcclusion in the playtest hook marks a frame as blocked when a sphere of this size touches something,
# or when one of five rays through the picture meets something nearer than 35 cm. This check asks for 2 and 5 cm more: a
# camera that had 36.5 cm by these tables was blocked in the game.
LENS_CM, NEAR_CM = 10., 40.
RAYS_DEG = ((0, 0), (-16, 0), (16, 0), (0, -10), (0, 10))  # yaw, pitch
CAMERA_CM = 28.  # the ghost camera's own sphere, which every recorded move sweeps


def collision(name, info):
    """Collision triangles of one mesh in Unreal centimetres, and which hull each belongs to (-1: open surface)."""
    data = (STAGE / info["file"]).read_bytes()
    if not data.startswith(FBX_MAGIC):
        raise ValueError(f"{name}: expected a binary FBX, is Git LFS pulled?")
    nodes = _parse_fbx_nodes(data, 27, len(data), struct.unpack_from("<I", data, 23)[0])
    hulls = info["collision"] == "hulls"
    faces, owner = [], []
    for node in next(n.children for n in nodes if n.name == "Objects"):
        if node.name != "Geometry" or node.props[1].startswith("UCX_") != hulls:
            continue
        fields = {n.name: n for n in node.children}
        corners = np.asarray(fields["Vertices"].props[0], float).reshape(-1, 3) * (100, -100, 100)
        index = np.array(fields["PolygonVertexIndex"].props[0])
        ends = np.flatnonzero(index < 0)
        index[ends] = ~index[ends]
        faces.append(triangles(corners, index, ends))
        owner.append(np.full(len(faces[-1]), len(owner) if hulls else -1))
    if not faces:
        raise ValueError(f"{name}: the manifest names collision that the file does not have")
    return np.concatenate(faces), np.concatenate(owner)


def axes(row):
    """Rows are the piece's X, Y and Z axes in the world, scaled. The same rotation as FRotationMatrix."""
    (sr, cr), (sp, cp), (sy, cy) = ((math.sin(a), math.cos(a)) for a in
                                    (math.radians(row.get(key, 0.)) for key in ("roll", "pitch", "yaw")))
    turn = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                     [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]])
    scale = row.get("scale", 1)
    return turn * np.reshape(scale if isinstance(scale, list) else [scale] * 3, (3, 1))


def distance(point, faces):
    """Distance from a point to each triangle."""
    a, b, c = (faces[:, i] - point for i in range(3))
    best = np.full(len(faces), np.inf)
    for p, q in ((a, b), (b, c), (c, a)):
        side = q - p
        t = np.clip(-(p * side).sum(1) / np.maximum((side * side).sum(1), 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(p + side * t[:, None], axis=1))
    normal = np.cross(b - a, c - a)
    size = np.linalg.norm(normal, axis=1)
    flat = size > 1e-9
    normal[flat] /= size[flat, None]
    height = (a * normal).sum(1)
    over = flat & np.logical_and.reduce([(np.cross(q - p, height[:, None] * normal - p) * normal).sum(1) >= 0
                                         for p, q in ((a, b), (b, c), (c, a))])
    return np.where(over, np.minimum(best, abs(height)), best)


def ahead(point, ray, faces):
    """Distance along a unit vector to the first triangle, or infinity."""
    a, one, two = faces[:, 0], faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]
    p = np.cross(ray, two)
    turn = (one * p).sum(1)
    ok = abs(turn) > 1e-9
    inverse = np.divide(1, turn, out=np.zeros_like(turn), where=ok)
    offset = point - a
    q = np.cross(offset, one)
    u, v, t = (offset * p).sum(1) * inverse, (ray * q).sum(1) * inverse, (two * q).sum(1) * inverse
    met = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0)
    return float(t[met].min()) if met.any() else math.inf


def inside(point, hull):
    """True where a point lies within all faces of a convex hull."""
    normal = np.cross(hull[:, 1] - hull[:, 0], hull[:, 2] - hull[:, 0])
    wide = np.linalg.norm(normal, axis=1) > 1e-6
    facing = np.sign(((hull.mean((0, 1)) - hull[:, 0]) * normal).sum(1))
    return bool(((((point - hull[:, 0]) * normal).sum(1) * facing)[wide] > 0).all())


def penetrated(points, faces, owner):
    """[(key, point, radius, rays)] -> [(key, cm)] for each point too close to the piece: how far its sphere reaches in,
    or by how much a ray meets it nearer than NEAR_CM."""
    parts = np.split(faces, np.flatnonzero(np.diff(owner)) + 1) if owner[0] >= 0 else [faces]
    low, high = (np.array([edge(part.reshape(-1, 3), axis=0) for part in parts]) for edge in (np.min, np.max))
    if owner[0] < 0:
        face_low, face_high = faces.min(1), faces.max(1)
    out = []
    for key, point, radius, rays in points:
        point, deepest, reach = np.asarray(point, float), None, NEAR_CM if rays else radius
        for index in np.flatnonzero(((low < point + reach) & (high > point - reach)).all(1)):
            part = parts[index]
            if owner[0] < 0:
                part = part[((face_low < point + reach) & (face_high > point - reach)).all(1)]
                if not len(part):
                    continue
            gap = float(distance(point, part).min())
            if owner[0] >= 0 and inside(point, part):
                gap = -gap
            if gap < radius:
                deepest = max(deepest or 0., radius - gap)
            near = min((ahead(point, np.asarray(ray), part) for ray in rays), default=math.inf)
            if near < NEAR_CM:
                deepest = max(deepest or 0., NEAR_CM - near)
        if deepest is not None:
            out.append((key, deepest))
    return out


def _mesh(job):
    """Every hit on the copies of one mesh. Runs in a worker process."""
    name, info, copies = job
    faces, owner = collision(name, info)
    return [(key, name, round(depth, 1)) for row, points in copies
            for key, depth in penetrated(points, faces @ axes(row) + np.asarray(row["at"], float), owner)]


def hits(points, workers=4, rows=None, known=None):
    """[(key, (x, y, z) in Unreal cm, radius in cm, rays)] -> [(key, mesh, cm too close)]. Rays are unit vectors, or ()."""
    known = known or tables.manifest_rows()
    rows = [r for r in (tables.read()[0]["mesh"] if rows is None else rows)
            if r.get("solid", True) and known[r["mesh"]]["collision"] != "none"]
    if not rows or not points:
        return []
    where = np.array([p for _, p, *_ in points], float)
    reach = np.array([NEAR_CM if rays else radius for *_, radius, rays in points], float)
    size = np.array([[known[r["mesh"]][k] for k in ("min", "max")] for r in rows]) * 100
    turn = np.array([axes(r) for r in rows])
    middle, half = size.mean(1) * (1, -1, 1), np.ptp(size, axis=1) / 2
    middle = np.einsum("ni,nij->nj", middle, turn) + np.array([r["at"] for r in rows], float)
    half = np.einsum("ni,nij->nj", half, abs(turn)) + 1
    jobs = {}
    for row, centre, extent in zip(rows, middle, half):
        close = np.flatnonzero((abs(where - centre) < extent + reach[:, None]).all(1))
        if len(close):
            jobs.setdefault(row["mesh"], []).append((row, [points[i] for i in close]))
    work = sorted(((name, known[name], copies) for name, copies in jobs.items()),
                  key=lambda job: -(STAGE / job[1]["file"]).stat().st_size)
    if workers == 1:
        return [hit for job in work for hit in _mesh(job)]
    with ProcessPoolExecutor(workers) as pool:
        return [hit for found in pool.map(_mesh, work) for hit in found]


def cameras():
    """Every registered still camera, by the lens rule that the audit applies to its frame."""
    from tools.shuangjin.engine import views
    return [lens(name, *views.pose(name)) for name in (*views.VIEWS, *views.STUDIES)]


def lens(name, x, y, z, yaw, pitch):
    rays = []
    for side, up in RAYS_DEG:
        a, b = math.radians(yaw + side), math.radians(max(-89., min(89., pitch + up)))
        rays.append((math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b)))
    return name, (x, y, z), LENS_CM, tuple(rays)


def flights():
    """Every frame of the recorded walks in the city, with the sphere that has to fit through."""
    from tools.shuangjin.engine import capture, motion_pass
    out = []
    for name in (*motion_pass.CITY_ROUTES, *motion_pass.WATER):
        plan = motion_pass.script(name, "low", "noon", name)
        if plan.get("map") != motion_pass.VALLEY_MAP:
            out += path(name, plan["steps"])
    for name in capture.CLIPS:
        out += path(f"clip {name}", capture.motion_steps(name))
    return out


def path(name, steps, every=12.):
    """The straight lines the hook flies between waypoints, sampled closer than half the sphere."""
    here, out, seen = None, [], set()
    for step in steps:
        if step["op"] == "set_camera_pose":
            here = tuple(step[k] for k in "xyz")
        if step["op"] == "record_begin":
            out.append((f"{name} start", here, CAMERA_CM, ()))
        if step["op"] != "follow_route":
            continue
        length = 0.
        for goal in step["waypointsCm"]:
            while (gap := math.dist(here, goal)) > 45:
                stride = min(every, gap - 44.9)
                here = tuple(a + (b - a) * stride / gap for a, b in zip(here, goal))
                length += stride
                spot = tuple(round(v / every) for v in here)
                if spot not in seen:  # the way back is the same line
                    seen.add(spot)
                    out.append((f"{step['routeId']} after {length / 100:.1f} m", here, CAMERA_CM, ()))
    return out


def main() -> int:
    points = [*cameras(), *flights()]
    found = hits(points)
    for key, mesh, depth in found:
        print(f"{key}: {depth:.1f} cm too close to {mesh}")
    print(f"{len(points)} points, {len(found)} blocked")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
