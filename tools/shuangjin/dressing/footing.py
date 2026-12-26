"""Vertical contacts on the city-origin FBX meshes produced by meshkit.Mesh.export.

The survey gives the intended finished level. The terrain triangles, uneven pavers and
grit in the joints determine where a rigid piece actually rests.
"""
from __future__ import annotations

import copy
from functools import lru_cache
import json
import math
import struct
import zlib

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from tools.shuangjin.common.frame import CENTRE, STAGE, lot_to_plan, plan, ue
from tools.shuangjin.dressing import compose, library, sites

LIMIT = .01
MAX_TILT = 4.0


def geometry(path):
    """Read the render geometry from the project's binary FBX 7400 export, excluding UCX meshes."""
    raw = path.read_bytes()
    if not raw.startswith(b"Kaydara FBX Binary  \x00\x1a\x00") or struct.unpack_from("<I", raw, 23)[0] != 7400:
        raise ValueError(f"Unexpected meshkit export format in {path.name}")

    def children(start, end):
        while start + 13 <= end:
            stop, _, length, size = struct.unpack_from("<IIIB", raw, start)
            if not stop:
                break
            props = start + 13 + size
            if not props + length <= stop <= end:
                raise ValueError(f"Invalid node in {path.name}")
            yield raw[start + 13:props], props, props + length, stop
            start = stop

    def array(offset, dtype):
        n, encoding, size = struct.unpack_from("<III", raw, offset + 1)
        data = raw[offset + 13:offset + 13 + size]
        return np.frombuffer(zlib.decompress(data) if encoding else data, dtype, count=n)

    for tag, _, a, b in children(27, len(raw)):
        if tag != b"Objects":
            continue
        for kind, header, c, d in children(a, b):
            if kind != b"Geometry" or b"UCX_" in raw[header:c]:
                continue
            fields = {name: pos for name, pos, _, _ in children(c, d)}
            return array(fields[b"Vertices"], "<f8").reshape(-1, 3), array(fields[b"PolygonVertexIndex"], "<i4")
    raise ValueError(f"No render mesh in {path.name}")


def triangles(path):
    """Terrain uses triangles. Paving also uses convex quads and rings."""
    vertices, indices = geometry(path)
    ends = np.flatnonzero(indices < 0)
    start = np.r_[0, ends[:-1] + 1]
    indices = np.where(indices < 0, ~indices, indices)
    counts = ends - start - 1
    first = np.repeat(start, counts)
    second = np.arange(len(first)) + 2 * np.repeat(np.arange(len(start)), counts) + 1
    return vertices[indices[np.column_stack((first, second, second + 1))]]


class Surface:
    """Index upward faces by projected extent so the narrow seams get the same test as large slopes."""

    def __init__(self, meshes):
        bins = {}
        for tri in meshes:
            ab, ac = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
            up = np.cross(ab, ac)[:, 2] > 1e-10
            tri = tri[up]
            xy = tri[:, :, :2]
            size = np.maximum(np.ptp(xy, axis=1).max(axis=1) * .5, .0625)
            radius = np.exp2(np.ceil(np.log2(size)))
            for key in np.unique(radius):
                bins.setdefault(key, []).append(tri[radius == key])
        self.blocks = []
        for radius in sorted(bins):
            tri = np.concatenate(bins.pop(radius))
            lo, hi = tri[:, :, :2].min(axis=1), tri[:, :, :2].max(axis=1)
            self.blocks.append((radius, cKDTree((lo + hi) / 2), tri))

    def top(self, xy):
        """Highest upward-facing hit for each point in plan metres. A miss is a failure."""
        points = (np.asarray(xy) - CENTRE) * [1, -1]
        height = np.full(len(points), -np.inf)
        for radius, tree, tri in self.blocks:
            for start in range(0, len(points), 10000):
                p = points[start:start + 10000]
                ids = tree.query_ball_point(p, radius + 1e-7, p=np.inf)
                count = np.fromiter(map(len, ids), int)
                if not count.any():
                    continue
                i = np.repeat(np.arange(len(p)), count)
                t = tri[np.concatenate(ids[count > 0])]
                a = t[:, 0]
                b, c = t[:, 1] - a, t[:, 2] - a
                x, y = (p[i] - a[:, :2]).T
                det = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]
                u = (x * c[:, 1] - y * c[:, 0]) / det
                v = (y * b[:, 0] - x * b[:, 1]) / det
                hit = (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1.0000001)
                z = a[:, 2] + u * b[:, 2] + v * c[:, 2]
                np.maximum.at(height, start + i[hit], z[hit])
        return height


@lru_cache(1)
def load():
    def meshes():
        for group in ("Terrain", "Streets"):
            path = STAGE / "Manifest" / f"{group}.json"
            for row in json.loads(path.read_text(encoding="utf-8"))["meshes"]:
                yield triangles(STAGE / row["file"])
    return Surface(meshes())


@lru_cache(1)
def masonry():
    """Tops of the walls, kerb edging and copings from the staged Walls meshes."""
    rows = json.loads((STAGE / "Manifest/Walls.json").read_text(encoding="utf-8"))["meshes"]
    return Surface([triangles(STAGE / row["file"]) for row in rows])


@lru_cache(None)
def spread(name, step=.02):
    """Points over the surface of a staged mesh in its own metres, x east and y south, at yaw 0."""
    row = next(m for p in (STAGE / "Manifest").glob("*.json") for m in json.loads(p.read_text(encoding="utf-8")).get("meshes", []) if m["name"] == name)
    t = triangles(STAGE / row["file"]) * [1, -1, 1]
    n = np.clip(np.ceil(np.linalg.norm(t - np.roll(t, 1, 1), axis=2).max(1) / step), 1, 80).astype(int)
    out = []
    for k in np.unique(n):
        a, b = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k)
        u, w = a[a + b <= 1.0001], b[a + b <= 1.0001]
        q = t[n == k]
        out.append((q[:, None, 0] * (1 - u - w)[:, None] + q[:, None, 1] * u[:, None] + q[:, None, 2] * w[:, None]).reshape(-1, 3))
    return np.concatenate(out)


@lru_cache(None)
def soles(name):
    """One bearing per disconnected foot. Split broad soles into quadrants to check rocking.

    A slab or basket ring may bridge the gap between two pavers, but the high point of
    every bearing has to meet the object. Include the lower bevel and the cart's prop leg.
    """
    group = library.catalog()[name]["group"]
    v, indices = geometry(STAGE / "Meshes" / group / f"SM_{name}.fbx")
    v = v * [1, -1, 1]  # meshkit to UE local metres
    foot = np.flatnonzero(v[:, 2] < v[:, 2].min() + LIMIT)
    ends = np.flatnonzero(indices < 0)
    indices = np.where(indices < 0, ~indices, indices)
    other = np.roll(indices, -1)
    other[ends] = indices[np.r_[0, ends[:-1] + 1]]
    graph = coo_matrix((np.ones(len(indices)), (indices, other)), shape=(len(v), len(v))).tocsr()
    # A woven foot or a barrel rim consists of separate fibres or staves. Join their
    # neighbouring contact points across narrow joints, never across separate legs.
    p = v[foot]
    # Trace low connections up to the first 15 cm. In a folded net the strands join
    # above the contact ring. On a bench the legs remain distinct below the seat.
    # Only actual sole vertices in the bottom centimetre can supply a contact.
    band = np.flatnonzero(v[:, 2] < v[:, 2].min() + .15)
    tree = cKDTree(v[band])
    neighbours = tree.sparse_distance_matrix(tree, .025, output_type="coo_matrix")
    _, component = connected_components(graph[band][:, band] + neighbours, directed=False)
    group = component[np.searchsorted(band, foot)]
    mid = (p[:, :2].min(0) + p[:, :2].max(0)) / 2
    bearing = group * 4 + 2 * (p[:, 0] > mid[0]) + (p[:, 1] > mid[1])
    return p, np.unique(bearing, return_inverse=True)[1]


def rotation(it):
    """Unreal yaw, pitch, roll. Positive pitch lifts the forward (+X) axis."""
    return Rotation.from_euler("ZYX", (it.yaw, -getattr(it, "pitch", 0), -getattr(it, "roll", 0)), degrees=True)


def points(lot, it):
    """Local sole vertices in plan metres at the exact serialized transform."""
    local, _ = soles(it.prop)
    yaw = round((lot["yaw"] + it.yaw + 180) % 360 - 180, 2)
    pitch, roll = (round(float(getattr(it, a, 0)), 4) for a in ("pitch", "roll"))
    rot = Rotation.from_euler("ZYX", (yaw, -pitch, -roll), degrees=True)
    at = ue(*lot_to_plan(lot, it.e, it.s), lot["floor"] + it.z)
    return rot.apply(local * it.scale) + plan(*(round(v, 2) for v in at))


def contacts(built):
    """Each result is floor height minus foot height, positive for penetration."""
    legs = [(lot, sid, items, i) for lot, sid, _, items in built for i, it in enumerate(items) if it.kind == "floor"]
    if not legs:
        return
    pts = [points(lot, items[i]) for lot, _, items, i in legs]
    p = np.vstack(pts)
    delta = load().top(p[:, :2]) - p[:, 2]
    start = 0
    for leg, v in zip(legs, pts):
        yield (*leg, delta[start:start + len(v)])
        start += len(v)


def patches(it, delta):
    _, labels = soles(it.prop)
    high = np.full(labels.max() + 1, -np.inf)
    np.maximum.at(high, labels, delta)
    return high


def fit(it, delta, *, minimise=False):
    """Try a level placement first. Fit a shallow grade through the bearing heights if needed."""
    v, labels = soles(it.prop)
    xy = (v * it.scale)[:, :2]
    slope = np.zeros(2)
    for _ in range(4):
        d = delta - xy @ slope
        high = patches(it, d)
        if np.ptp(high) < .018:
            break
        idx = np.flatnonzero(d == high[labels])
        m = xy[idx] - xy[idx].mean(0)
        slope += np.linalg.lstsq(m, d[idx] - d[idx].mean(), rcond=1e-5)[0]
        slope /= max(1., np.linalg.norm(slope) / math.sin(math.radians(MAX_TILT)))
    high = patches(it, delta - xy @ slope)
    if minimise and np.ptp(high) >= .019:
        # Least squares can leave one corner too high. Minimise the worst error, with
        # one actual high point per bearing and a penetration bound on every vertex.
        from scipy.optimize import linprog
        maxima = np.flatnonzero(delta - xy @ slope == high[labels])
        plane = np.column_stack((xy, np.ones(len(v))))
        rows = np.vstack((-plane, plane[maxima]))
        rhs = np.r_[-delta, delta[maxima]]
        rate = math.sin(math.radians(MAX_TILT))
        result = linprog([0., 0., 0., 1.], np.column_stack((rows, -np.ones(len(rows)))), rhs,
                         bounds=[(-rate, rate), (-rate, rate), (None, None), (0, None)])
        if result.success and np.linalg.norm(result.x[:2]) <= rate:
            slope = result.x[:2]
            high = patches(it, delta - xy @ slope)
    pitch = math.asin(slope[0])
    roll = -math.asin(slope[1] / math.cos(pitch))
    return np.ptp(high) * .5, math.degrees(pitch), math.degrees(roll)


def place(items, root, dz, pitch, roll, dx=0., dy=0., turn=0.):
    """Rigidly transform the support and its entire stack. Keep stock on the same shelf."""
    base = items[root]
    old = rotation(base)
    before = np.array([base.e, base.s, base.z])
    base.e += dx
    base.s += dy
    base.z += dz
    base.yaw = (base.yaw + turn) % 360
    base.pitch, base.roll = round(pitch, 4), round(roll, 4)
    change = rotation(base) * old.inv()
    moved = {root}
    for i, child in enumerate(items):
        if child.kind != "on" or child.base not in moved:
            continue
        child.e, child.s, child.z = change.apply([child.e, child.s, child.z] - before) + [base.e, base.s, base.z]
        yaw, p, r = (change * rotation(child)).as_euler("ZYX", degrees=True)
        child.yaw, child.pitch, child.roll = yaw % 360, -p, -r
        moved.add(i)


def clearance(lot, rect, trial, items, i):
    """Reject lateral moves into another stack, a building face, or a protected route."""
    c = trial.corners()
    if lot["id"].startswith("D"):
        if (c.min(0) < np.array(rect[:2]) - .012).any() or (c.max(0) > np.array(rect[2:]) + .012).any():
            return False
        e, s = lot_to_plan(lot, c[:, 0], c[:, 1])
        if sites.reserved(e, s, tall=False).any():
            return False
    for j, other in enumerate(items):
        if j == i or other.kind != "floor" or math.hypot(trial.e - other.e, trial.s - other.s) > 4:
            continue
        if trial.prop.startswith("Leanto_") or other.prop.startswith("Leanto_"):
            # Stock belongs under a canopy. Keep clear of its posts, stones and
            # guy stakes here. The final mesh check still tests the entire roof.
            tent, stock = (trial, other) if trial.prop.startswith("Leanto_") else (other, trial)
            p = rotation(tent).apply(soles(tent.prop)[0] * tent.scale)[:, :2]
            p += [tent.e - stock.e, tent.s - stock.s]
            a = math.radians(stock.yaw)
            xy = p @ [[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]
            lo, hi = compose.box_of(stock.prop, stock.scale)
            if ((xy[:, 0] > lo[0] - .02) & (xy[:, 0] < hi[0] + .02)
                    & (xy[:, 1] > -hi[1] - .02) & (xy[:, 1] < -lo[1] + .02)).any():
                return False
            continue
        q = other.corners()
        axes = np.array([c[1] - c[0], c[2] - c[1], q[1] - q[0], q[2] - q[1]])
        axes /= np.maximum(np.linalg.norm(axes, axis=1, keepdims=True), 1e-9)
        a, b = c @ axes.T, q @ axes.T
        if np.minimum(a.max(0) - b.min(0), b.max(0) - a.min(0)).min() > .005:
            return False
    return True


def spread_stacks(items):
    """Give adjacent chest towers room to lean independently, and keep a stool clear of a reed bundle."""
    for i, it in enumerate(items):
        if it.kind != "floor":
            continue
        if it.tag == "freight_wall":
            # This dense double row is already braced by the crates on its end.
            continue
        if it.prop == "Stool_Work" and it.tag == "reed_corner":
            other = next((q for q in items[:i][::-1] if q.prop == "Reed_Bundle"), None)
        elif it.prop in ("TeaChest_Full", "TeaChest_Nested", "TeaChest_Tipped", "Firewood"):
            prev = "TeaChest_Empty" if it.prop == "TeaChest_Tipped" else it.prop
            other = next((q for q in items[:i][::-1] if q.kind == "floor" and q.prop == prev and q.tag == it.tag), None)
        else:
            continue
        if other is None:
            continue
        length = math.hypot(it.e - other.e, it.s - other.s)
        want = {"Stool_Work": 1.14, "TeaChest_Full": .77, "TeaChest_Nested": .76,
                "TeaChest_Tipped": .83, "Firewood": 1.39}[it.prop]
        if .1 < length < want:
            scale = want / length - 1
            dx, dy = (it.e - other.e) * scale, (it.s - other.s) * scale
            if it.prop == "TeaChest_Nested":
                # The tipped and open cases already occupy the other end of this row.
                place(items, items.index(other), 0., 0., 0., -dx, -dy)
            else:
                place(items, i, 0., 0., 0., dx, dy)


# Marks on the narrow aprons where a regular radial search straddles a paver
# edge. Keep the same trade, case stack and frontage. The fit and all clearance
# checks apply to these in exactly the same way as to the original marks.
MARKS = {
    # Steps occupy the flat strip in front of both doors. Turn the stock round
    # the nearest corner of the same shop where the side apron remains level.
    ("D3-47_Front", "Pallet_Freight"): (-5.49776, 6.44563, -94.625),
    ("D5-05_Front", "Repair_Tiles"): (-7.12304, 5.2332, 90.231),
    ("D5-04_Front", "Repair_Plaster"): (-2.23965, 5.30611, -5.081),
    ("D1-08_Front", "Rope_Coil_Heavy"): (-2.22, -5.076, 0.),       # a hand clear of the kerb along the house apron
    ("D1-05_Front", "Repair_Tiles"): (1.8353, -5.29527, 181.284),
    ("D3-24_Front", "Pallet_Freight"): (-4.997, -5.539, 180.),
    ("D3-27_Front", "Repair_Tiles"): (1.73908, 6.44014, .0775),
    ("D3-35_Front", "Repair_Tiles"): (-1.94413, -5.96369, 272.778),
    ("D5-32_Front", "Planks_Stack"): (-2.72581, -5.54076, 183.014),
    ("Ground_2_3", "Freight_Covered_Low"): (54.327, 84.886, 242.),
    # Give the outer tower room to lean without pushing the row into the crates.
    ("Ground_4_12", "TeaChest_Full"): (110.192, 305.915, 309.56),
}


def reseat(built):
    """Set each stack on its original mark if possible, then search the immediate vicinity.

    Test every fit against the exported triangles a second time after the tilt changes
    the horizontal projection of the feet. Never drop the piece if a position fails.
    """
    # Legacy survey rows have no pitch/roll. On a subsequent run keep already
    # supported sites exactly as authored, including their stacks and anchors.
    # A mixed set keeps its seated sites and gives every newly composed one a seat.
    seated = [all(hasattr(it, "pitch") and hasattr(it, "roll") for it in row[3] if it.kind == "floor") for row in built]
    if not built or any(ok and any(it.kind == "floor" for it in row[3]) for ok, row in zip(seated, built)):
        changed = {sid for _, sid, items, i, delta in contacts([row for ok, row in zip(seated, built) if ok])
                   if not (np.abs(patches(items[i], delta)) <= LIMIT).all()}
        print(f"  {len(changed)} sites need new seats, {seated.count(False)} are new", flush=True)
        built = [row for ok, row in zip(seated, built) if not ok or row[1] in changed]
    for _, sid, _, items in built:
        for (site, prop), (x, y, a) in MARKS.items():
            if site != sid:
                continue
            candidates = [(math.hypot(it.e - x, it.s - y), i) for i, it in enumerate(items)
                          if it.kind == "floor" and it.prop == prop]
            if candidates:
                distance, i = min(candidates)
                it = items[i]
                if distance < 4.:
                    place(items, i, 0., 0., 0., x - it.e, y - it.s, a - it.yaw)
        if sid.startswith("Ground_"):
            spread_stacks(items)
        elif sid == "Yard_Watch":
            for it in items:
                if it.prop == "Rope_Coil_Heavy":
                    it.s = min(it.s, 461.20)  # clear the cheek at the foot of ST-05d
    rects = {sid: rect for _, sid, rect, _ in built}
    legs = [(lot, sid, items, i) for lot, sid, _, items in built for i, it in enumerate(items) if it.kind == "floor"]
    pending = set(range(len(legs)))
    shifted = tilted = 0
    attempts = [(d, 0.) for d in (0, .025, .06, .11, .17, .24, .32, .41, .53, .67, .85)]
    attempts += [(d, a) for d in (0, .1, .25, .45, .65, .85) for a in (5., -5., 12., -12.)]
    attempts += [(d, a) for d in (.1, .35, .55, .75) for a in (25., -25., 45., -45.)]
    for distance, turn in attempts:
        if not pending:
            break
        count = 8 if distance < .17 else 24
        moves = [(0., 0.)] if not distance else [
            (distance * math.cos(a), distance * math.sin(a)) for a in np.arange(count) * (2 * math.pi / count)]
        tests = []
        for j in sorted(pending):
            lot, _, items, i = legs[j]
            it = items[i]
            yaw = round(lot["yaw"] + it.yaw + turn, 2)
            xy = Rotation.from_euler("Z", yaw, degrees=True).apply(soles(it.prop)[0] * it.scale)
            for dx, dy in moves:
                px, py = lot_to_plan(lot, it.e + dx, it.s + dy)
                tests.append((j, dx, dy, xy + np.round([px, py, lot["floor"] + it.z], 4)))
        coords = np.vstack([test[-1] for test in tests])
        delta = load().top(coords[:, :2]) - coords[:, 2]
        candidates, offset = [], 0
        for j, dx, dy, p in tests:
            dz = delta[offset:offset + len(p)]
            offset += len(p)
            if not np.isfinite(dz).all():
                continue
            lot, _, items, i = legs[j]
            it = items[i]
            err, pitch, roll = fit(it, dz, minimise=distance >= .32 or (legs[j][1], it.prop) in MARKS)
            if err > LIMIT + .001:
                continue
            trial = copy.copy(it)
            trial.e += dx
            trial.s += dy
            trial.yaw += turn
            trial.pitch, trial.roll = round(pitch, 4), round(roll, 4)
            candidates.append((j, dx, dy, trial, points(lot, trial)))
        if not candidates:
            continue
        coords = np.vstack([test[-1] for test in candidates])
        delta = load().top(coords[:, :2]) - coords[:, 2]
        best, offset = {}, 0
        for j, dx, dy, trial, p in candidates:
            d = patches(trial, delta[offset:offset + len(p)])
            offset += len(p)
            if not np.isfinite(d).all() or np.ptp(d) > .0198:
                continue
            shift = (d.max() + d.min()) * .5
            score = math.hypot(trial.pitch, trial.roll) + 20 * abs(shift) + 100 * np.ptp(d)
            if j not in best or score < best[j][0]:
                lot, sid, items, i = legs[j]
                if (distance or turn) and not clearance(lot, rects[sid], trial, items, i):
                    continue
                best[j] = (score, shift, trial.pitch, trial.roll, dx, dy)
        for j, (_, dz, pitch, roll, dx, dy) in best.items():
            lot, _, items, i = legs[j]
            place(items, i, float(dz), pitch, roll, dx, dy, turn)
            pending.remove(j)
            tilted += int(bool(pitch or roll))
            shifted += int(bool(dx or dy))
        print(f"  seating within {distance:.3f} m: {len(pending)} still need support", flush=True)
    print(f"  {len(legs)} floor pieces, {tilted} tilted, {shifted} moved", flush=True)
    return [(legs[j][1], legs[j][2][legs[j][3]].prop) for j in sorted(pending)]
