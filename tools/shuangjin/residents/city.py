"""The exported city around one spot, offline: ground, walls, things, doors, stairs, routes and lamps.

The same sources as solids.py: the UCX hulls or triangles that Unreal gets, and the placement tables. Pieces without
collision still show, so a body may not cut through them either. They count as their bounding box. All in Unreal cm.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import zipfile
from functools import cached_property, lru_cache
from pathlib import Path

import numpy as np

from tools.shuangjin.common.frame import ROOT, load_city, lot_to_plan, ue
from tools.shuangjin.engine import solids, tables

DATA = ROOT / "Content/Data/Crossings"
THINGS = ("dressing_", "rooms_")  # tables of loose pieces. All other tables count as walls.
KEPT = ROOT / "Saved/Residents/solids"
GRAIN = 5.  # cm between the points that stand for a surface
BOX = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1],
                [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])


@lru_cache(None)
def tables_kept():
    """(manifest rows, placed tables), read once in each process."""
    return tables.manifest_rows(), tables.read()[0]


def known():
    return tables_kept()[0]


@lru_cache(None)
def placed():
    """Every placed piece, moored boat and shut door with its world box."""
    read = tables_kept()[1]
    rows = list(read["mesh"])
    rows += [{**r, "table": "berths"} for r in read["berths"]]
    # Doors stand shut when the city opens. The slab closes the opening, its yaw is the way out.
    rows += [{"mesh": r["leaf"], "at": r["at"], "yaw": r["yaw"], "table": "doors", "slab": r["width"] / 2, "id": r["id"]}
             for r in read["doors"]]
    size = np.array([[(-.06, -r["slab"] / 100, 0), (.06, r["slab"] / 100, 2.4)] if "slab" in r else
                     [known()[r["mesh"]][k] for k in ("min", "max")] for r in rows], float) * 100
    turn = np.array([solids.axes(r) for r in rows])
    middle, half = size.mean(1) * (1, -1, 1), np.ptp(size, axis=1) / 2
    at = np.array([r["at"] for r in rows], float)
    centre = np.einsum("ni,nij->nj", middle, turn) + at
    reach = np.einsum("ni,nij->nj", half, abs(turn)) + 1
    return rows, centre - reach, centre + reach


@lru_cache(None)
def lights():
    """The lamps that exist in the map. assemble.py leaves the city's own Fill rows out."""
    return [row for row in tables_kept()[1]["lights"] if row["kind"] != "Fill"]


def is_solid(row):
    return "slab" in row or (row.get("solid", True) and known()[row["mesh"]]["collision"] != "none")


def piece(row, seen=False, pick=slice(None)):
    """(triangles in the world, hull of each) of one placed piece: what stops the hero, or with `seen` what is drawn.
    `pick` chooses some of them."""
    if "slab" in row:
        low, high = np.array((-6., -row["slab"], 0.)), np.array((6., row["slab"], 240.))
        faces, owner = cuboid(low, high), np.zeros(12, int)
    elif seen:
        faces, owner = drawn(row["mesh"])
    else:
        faces, owner = shape(row["mesh"])
    return faces[pick] @ solids.axes(row) + np.asarray(row["at"], float), owner[pick]


@lru_cache(None)
def shape(name):
    """Collision triangles of one mesh, or its box where it has none."""
    info = known()[name]
    return triangles(name, info["collision"]) if info["collision"] != "none" else (box(name), np.full(12, -1))


@lru_cache(None)
def drawn(name):
    """The triangles that are rendered. A porch post, a rail or a laundry line often has no collision."""
    return triangles(name, "complex")


def triangles(name, kind):
    """Reading a large FBX takes seconds and every worker needs it, so the triangles stay on disk per file version."""
    info = known()[name]
    stat = (solids.STAGE / info["file"]).stat()
    kept = KEPT / f"{name}-{kind}-{stat.st_size}-{stat.st_mtime_ns}.npz"
    try:
        with np.load(kept) as data:
            return data["faces"], data["owner"]
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        pass
    faces, owner = solids.collision(name, {**info, "collision": kind})
    KEPT.mkdir(parents=True, exist_ok=True)
    part = kept.with_name(f"{os.getpid()}-{kept.name}")
    np.savez(part, faces=faces, owner=owner)
    try:
        part.replace(kept)
    except OSError:  # another worker has just written the same file
        part.unlink(missing_ok=True)
    return faces, owner


@lru_cache(None)
def box(name):
    return cuboid(*(np.array(known()[name][k], float) * (100, -100, 100) for k in ("min", "max")))


def cuboid(low, high):
    corner = np.array([[(low, high)[i][0], (low, high)[j][1], (low, high)[k][2]]
                       for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    return corner[BOX]


def crumble(faces, tags, low, high, grain=GRAIN):
    """Cut triangles until they are as small as the grain, dropping what lies outside the box. Returns points, normals z
    and tags. A point then stands for every surface within about half a grain."""
    normal = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    up = normal[:, 2] / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)
    done = []
    while len(faces):
        near = ((faces.min(1) <= high) & (faces.max(1) >= low)).all(1)
        faces, up, tags = faces[near], up[near], tags[near]
        side = np.linalg.norm(faces - np.roll(faces, -1, 1), axis=2)
        small = side.max(1) <= grain * 1.5
        done.append((faces[small].mean(1), up[small], tags[small]))
        faces, up, tags, side = faces[~small], up[~small], tags[~small], side[~small]
        if not len(faces):
            break
        rows, longest = np.arange(len(faces)), side.argmax(1)
        a, b, c = (faces[rows, (longest + i) % 3] for i in range(3))
        half = (a + b) / 2
        faces = np.concatenate((np.stack((a, half, c), 1), np.stack((half, b, c), 1)))
        up, tags = np.tile(up, 2), np.tile(tags, 2)
    return tuple(np.concatenate(part) for part in zip(*done))


class Spot:
    """Everything within `reach` cm of a place, between `down` below and `up` above its floor."""

    def __init__(self, at, reach=400., down=60., up=260., grain=GRAIN):
        self.at = np.asarray(at, float)
        low, high = self.at - (reach, reach, down), self.at + (reach, reach, up)
        rows, first, last = placed()
        self.rows, faces, tags = [], [], []
        for index in np.flatnonzero(((first <= high) & (last >= low)).all(1)):
            row = rows[index]
            solid = is_solid(row)
            if (not solid and row["table"] == "nature") or "slab" in row:
                continue  # grass and crowns are judged on the captures, and doors open and have their own rule
            # The hulls of a building leave out its porch posts and rails, which a body may not cut through either.
            for seen in ((False, True) if solid and row["table"] in ("houses", "landmarks") else (not solid,)):
                part = within(index, seen, low, high)
                faces.append(part)
                tags.append(np.full(len(part), len(self.rows)))
                self.rows.append({**row, "isSolid": not seen})
        self.faces = np.concatenate(faces) if faces else np.zeros((0, 3, 3))
        self.tags = np.concatenate(tags) if tags else np.zeros(0, int)
        self.low, self.high, self.grain = low, high, grain

    @cached_property
    def points(self):
        """(points, how level each one lies, index of the piece)"""
        return crumble(self.faces, self.tags, self.low, self.high, self.grain)

    @cached_property
    def solid(self):
        return self.solid_rows()[self.tags]

    def solid_rows(self):
        return np.array([r["isSolid"] for r in self.rows], bool)

    def floor(self, x, y, above=40.):
        """Height and name of the first solid surface under a point that starts `above` cm over the floor given."""
        faces, tags = self.faces[self.solid], self.tags[self.solid]
        near = ((faces[..., :2].min(1) <= (x, y)) & (faces[..., :2].max(1) >= (x, y))).all(1)
        best = (-math.inf, "")
        for face, tag in zip(faces[near], tags[near]):
            drop = solids.ahead(np.array([x, y, self.at[2] + above]), np.array([0., 0., -1.]), face[None])
            if drop < math.inf and self.at[2] + above - drop > best[0]:
                best = (self.at[2] + above - drop, self.rows[tag]["mesh"])
        return best

    def is_wall(self):
        return np.array([not r["table"].startswith(THINGS) for r in self.rows], bool)


@lru_cache(400)
def _boxes(index, seen):
    """Rounded boxes round the world triangles of one placed piece. They only choose, nothing is measured on them."""
    faces = piece(placed()[0][index], seen)[0]
    return faces.min(1).astype(np.float32), faces.max(1).astype(np.float32)


def within(index, seen, low, high):
    """The world triangles of one placed piece whose boxes touch the box given, at full precision."""
    least, most = _boxes(int(index), seen)
    pick = np.flatnonzero(((least <= high + .1) & (most >= low - .1)).all(1))
    faces = piece(placed()[0][index], seen, pick)[0]
    return faces[((faces.min(1) <= high) & (faces.max(1) >= low)).all(1)]


def blocked(start, end, skip=5., seen=True):
    """Name of the first piece on the straight line between two points, or None. Leaves are left out.

    `seen` goes by what is drawn. Without it only collision counts, which suits lamps: most of them cast no shadow, so a
    post or a lintel takes nothing from their light.
    """
    start, end = np.asarray(start, float), np.asarray(end, float)
    length = float(np.linalg.norm(end - start))
    ray = (end - start) / length
    low, high = np.minimum(start, end) - 1, np.maximum(start, end) + 1
    rows, first, last = placed()
    for index in np.flatnonzero(((first <= high) & (last >= low)).all(1)):
        row = rows[index]
        if not is_solid(row) and (not seen or row["table"] == "nature"):
            continue
        faces = within(index, seen and row["table"] != "nature", low, high)
        if len(faces) and solids.ahead(start, ray, faces) < length - skip:
            return "shut door " + row["id"] if "slab" in row else row["mesh"]
    return None


def _rows(kind):
    return [row for path in sorted(DATA.glob(f"SJ_{kind}_D*.json"))
            for row in json.loads(path.read_text(encoding="utf-8"))["rows"]]


@lru_cache(None)
def doors():
    """(id, middle, half the opening) of every door. The survey keeps clear of the whole circle, open leaves included."""
    out = []
    for row in _rows("Doors"):
        out.append((row["doorId"], tuple(row["locationCm"]), row["clearOpeningCm"] / 2))
    return out


@lru_cache(None)
def streets():
    """(id, points in cm, width in cm, carries carts, is a stair)."""
    from tools.shuangjin.engine import traversal
    city = load_city()
    out = [(s["id"], [ue(*p) for p in s["points"]], s["width"] * 100, bool(s.get("cart")), s["kind"] == "stair")
           for s in city["streets"]]
    # The walks across the courts and piers, and the ways up to the surveyed rooms, are nobody's street.
    walked = {name: path for name, path in traversal.routes(city).items() if not name.startswith("ST-")}
    out += [(name, [ue(*p) for p in path], 0., False, False) for name, path in walked.items()]
    out += [(p["id"], [ue(*q) for q in p["line"]], 0., False, False) for p in city["piers"]]
    return out + [(c["id"] + " crossing", [ue(*q) for q in c["deck"]], c["width"] * 100, not c["stepped"], False)
                  for c in city["crossings"]]


@lru_cache(None)
def stairs():
    """(id, foot, head, width in cm): public flights and the flights inside the landmarks."""
    from tools.shuangjin.engine import traversal
    city = load_city()
    out = [(f["id"], ue(*f["from"]), ue(*f["to"]), f["width"] * 100) for f in city["stairs"]]
    lots = {lot["id"]: lot for lot in city["lots"]}
    for name, row in {**traversal.FLIGHTS, **traversal.TOWER_FLIGHTS}.items():
        lot_id, x, north, yaw, low, high, rises, going = row
        lot, turn, run = lots[lot_id], math.radians(yaw), (rises - 1) * going
        head = (x - math.sin(turn) * run, north + math.cos(turn) * run)
        out.append((name, *(ue(*lot_to_plan(lot, e, -n), lot["floor"] + h)
                            for (e, n), h in (((x, north), low), (head, high))), 130.))
    south = next(c for c in city["crossings"] if c["id"] == "South")
    return out + [(f"south arch {i}", ue(*f["from"]), ue(*f["to"]), 500.) for i, f in enumerate(south["flights"])]


@lru_cache(None)
def covers():
    """Boxes under a roof, from the game's own table."""
    return [(r["id"], r["boxCm"]) for r in _rows("Cover")]


def district(x, y):
    """The district of the nearest lot."""
    return min(load_city()["lots"], key=lambda lot: math.dist(ue(lot["e"], lot["s"])[:2], (x, y)))["district"][:2]
