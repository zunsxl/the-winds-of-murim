"""Shared mesh authoring for the Shuangjin builders. Runs inside Blender 5.2 (numpy is bundled).

Units are metres in the Blender frame described in frame.py. UV0 is in METRES, so every material keeps one texel
density. V runs along the grain or the long axis. Materials are named by slot (see MATERIALS) and bind to
/Game/Shuangjin/Materials/MI_<slot>.

Vertex colour carries the story of each surface and drives the shared weather material:
  R grime    soot, tide stain, splash-back, hand dirt        0 clean .. 1 heavy
  G wear     edge and foot polish, exposed substrate          0 none  .. 1 bare
  B moss     damp growth in joints and shaded feet            0 none  .. 1 covered
  A shelter  1 fully under cover and dry in rain, 0 open sky  (drip lines sit at the 0/1 boundary)
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Callable, Iterable, Sequence

import numpy as np

MATERIALS = (
    "Timber_Dark", "Timber_Worn", "Timber_Pale", "Timber_Lacquer", "Plaster_Lime", "Plaster_Damp", "Stone_Ashlar",
    "Stone_Rubble", "Stone_Paver", "Stone_Step", "Stone_Pale", "Brick_Grey", "Tile_Roof", "Tile_Ridge", "Paper_Window",
    "Paper_Lantern", "Paper_Lantern_Red", "Paper_Plain", "Cloth_Flax", "Cloth_Indigo", "Cloth_Ochre", "Cloth_Sail",
    "Rope", "Wicker", "Bamboo", "Straw", "Iron", "Bronze", "Ceramic_Celadon", "Ceramic_Brown", "Lacquer_Cinnabar",
    "Ink_Black", "Ember", "Food_Mixed", "Earth", "Gravel", "Turf", "Mud_Tidal", "Rock_Cliff", "Moss", "Bark",
    "Leaf_Broad", "Leaf_Willow", "Leaf_Pine", "Leaf_Bamboo", "Leaf_Persimmon", "Leaf_Maple", "Grass_Blade", "Reed",
    "Water",
)
Vec = Sequence[float]


def _basis(direction: np.ndarray, up: Vec = (0, 0, 1)) -> np.ndarray:
    """Right-handed columns: right, up-ish, forward."""
    f = direction / np.linalg.norm(direction)
    u = np.asarray(up, float)
    if abs(float(f @ u)) > 0.985:
        u = np.array([0.0, 1.0, 0.0])
    r = np.cross(u, f)
    r /= np.linalg.norm(r)
    return np.stack([r, np.cross(f, r), f], axis=1)


def rot_z(deg: float) -> np.ndarray:
    """Counter-clockwise seen from above in Blender. A clockwise plan yaw of a is rot_z(-a)."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


class Mesh:
    def __init__(self, name: str, seed: int = 0):
        self.name = name
        self.rng = random.Random(f"{name}:{seed}")
        self.v: list[np.ndarray] = []
        self.c: list[np.ndarray] = []
        self.faces: list[tuple[int, ...]] = []
        self.fuv: list[np.ndarray] = []
        self.fmat: list[int] = []
        self.slots: list[str] = []
        self.count = 0
        self.hulls: list[np.ndarray] = []
        self.sockets: dict[str, tuple[Vec, float]] = {}

    # -- core -------------------------------------------------------------------------------------------------
    def slot(self, mat: str) -> int:
        if mat not in MATERIALS:
            raise ValueError(f"Unknown material slot {mat}")
        if mat not in self.slots:
            self.slots.append(mat)
        return self.slots.index(mat)

    def add(self, verts, faces: Iterable[Sequence[int]], mat: str, uvs=None, color=(0, 0, 0, 0), grain: Vec | None = None,
            jitter: bool = True) -> range:
        """Append a primitive. uvs: one (n, 2) array per face, or None to box-project in metres with V along grain."""
        verts = np.asarray(verts, float).reshape(-1, 3)
        faces = [tuple(f) for f in faces]
        base, m = self.count, self.slot(mat)
        col = np.asarray(color, float)
        self.v.append(verts)
        self.c.append(np.tile(col, (len(verts), 1)) if col.ndim == 1 else col)
        off = np.array([self.rng.random() * 7.0, self.rng.random() * 7.0]) if jitter else np.zeros(2)
        g = None if grain is None else np.asarray(grain, float) / np.linalg.norm(grain)
        for i, f in enumerate(faces):
            p = verts[list(f)]
            if uvs is not None:
                uv = np.asarray(uvs[i], float)
            else:
                n = np.cross(p[1] - p[0], p[2] - p[0]) if len(f) == 3 else np.cross(p[2] - p[0], p[3] - p[1])
                ln = np.linalg.norm(n)
                n = n / ln if ln > 1e-12 else np.array([0, 0, 1.0])
                axis = g if g is not None else (np.array([0, 0, 1.0]) if abs(n[2]) < 0.75 else np.array([0, 1.0, 0]))
                along = axis - n * float(axis @ n)
                if np.linalg.norm(along) < 0.12:
                    alt = np.array([1.0, 0, 0]) if abs(n[0]) < 0.8 else np.array([0, 1.0, 0])
                    along = alt - n * float(alt @ n)
                along /= np.linalg.norm(along)
                across = np.cross(along, n)
                uv = np.stack([p @ across, p @ along], axis=1) + off
            self.faces.append(tuple(base + j for j in f))
            self.fuv.append(uv)
            self.fmat.append(m)
        self.count += len(verts)
        return range(base, self.count)

    # -- primitives -------------------------------------------------------------------------------------------
    def box(self, centre: Vec, size: Vec, mat: str, rot: np.ndarray | float = 0.0, bevel: float = 0.0,
            color=(0, 0, 0, 0), grain: str | Vec = "auto") -> range:
        """Chamfered box. rot is a 3x3 matrix or degrees counter-clockwise about z."""
        h = np.asarray(size, float) / 2
        r = rot_z(rot) if np.isscalar(rot) else np.asarray(rot, float)
        g = r[:, int(np.argmax(h))] if isinstance(grain, str) else r @ np.asarray(grain, float)
        b = min(bevel, float(h.min()) * 0.8)
        sg = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        if b <= 0:
            v = np.array([[s[k] * h[k] for k in range(3)] for s in sg])
            f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
            return self.add(v @ r.T + np.asarray(centre), f, mat, color=color, grain=g)
        v, idx = [], {}
        for s in sg:
            for a in range(3):  # vertex on the face normal to axis a
                idx[(s, a)] = len(v)
                v.append([s[k] * (h[k] if k == a else h[k] - b) for k in range(3)])
        v = np.array(v)
        f = []

        def face(ids, outward):
            p = v[ids]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            f.append(tuple(ids) if float(n @ np.asarray(outward, float)) > 0 else tuple(reversed(ids)))

        for a in range(3):
            o1, o2 = (a + 1) % 3, (a + 2) % 3
            for sa in (-1, 1):
                ring = []
                for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    s = [0, 0, 0]
                    s[a], s[o1], s[o2] = sa, p, q
                    ring.append(idx[(tuple(s), a)])
                out = [0, 0, 0]
                out[a] = sa
                face(ring, out)
            for p in (-1, 1):  # edges parallel to axis a
                for q in (-1, 1):
                    lo, hi = [0, 0, 0], [0, 0, 0]
                    lo[a], hi[a] = -1, 1
                    lo[o1] = hi[o1] = p
                    lo[o2] = hi[o2] = q
                    out = [0, 0, 0]
                    out[o1], out[o2] = p, q
                    face([idx[(tuple(lo), o1)], idx[(tuple(hi), o1)], idx[(tuple(hi), o2)], idx[(tuple(lo), o2)]], out)
        for s in sg:
            face([idx[(s, 0)], idx[(s, 1)], idx[(s, 2)]], s)
        return self.add(v @ r.T + np.asarray(centre), f, mat, color=color, grain=g)

    def beam(self, p0: Vec, p1: Vec, w: float, h: float, mat: str, bevel: float = 0.0, color=(0, 0, 0, 0),
             up: Vec = (0, 0, 1)) -> range:
        """Rectangular member between two points. w is horizontal, h along up. Grain follows the member."""
        a, b = np.asarray(p0, float), np.asarray(p1, float)
        d = b - a
        return self.box((a + b) / 2, (w, h, float(np.linalg.norm(d))), mat, _basis(d, up), bevel, color, (0, 0, 1))

    def cylinder(self, p0: Vec, p1: Vec, r0: float, r1: float | None = None, n: int = 12, mat: str = "Timber_Dark",
                 caps: bool = True, color=(0, 0, 0, 0), rings: int = 1, bulge: float = 0.0) -> range:
        """Round member with optional taper and mid-height bulge (entasis)."""
        r1 = r0 if r1 is None else r1
        a, b = np.asarray(p0, float), np.asarray(p1, float)
        frame, length = _basis(b - a), float(np.linalg.norm(b - a))
        ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
        v, f, uv = [], [], []
        for k in range(rings + 1):
            t = k / rings
            rad = (r0 + (r1 - r0) * t) * (1 + bulge * math.sin(math.pi * t))
            for q in ang:
                v.append(a + frame @ np.array([rad * math.cos(q), rad * math.sin(q), t * length]))
        o1, o2, circ = self.rng.random() * 5, self.rng.random() * 5, 2 * math.pi * max(r0, r1)
        for k in range(rings):
            for i in range(n):
                j = (i + 1) % n
                f.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
                u0, u1 = o1 + circ * i / n, o1 + circ * (i + 1) / n
                v0, v1 = o2 + length * k / rings, o2 + length * (k + 1) / rings
                uv.append(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]]))
        if caps:
            for start, flip, rad in ((0, True, r0), (rings * n, False, r1)):
                if rad > 1e-5:
                    ring = [start + i for i in range(n)]
                    f.append(tuple(reversed(ring)) if flip else tuple(ring))
                    c = np.stack([np.cos(ang), np.sin(ang)], 1) * rad
                    uv.append(c[::-1] if flip else c)
        return self.add(v, f, mat, uvs=uv, color=color)

    def sweep(self, profile, path, mat: str, closed: bool = True, caps: bool = True, color=(0, 0, 0, 0),
              up: Vec = (0, 0, 1), scale: Callable[[float], float] | None = None) -> range:
        """Sweep a 2D profile (right, up; counter-clockwise when looking back from the path end) along a 3D polyline, mitred."""
        prof, pts = np.asarray(profile, float), np.asarray(path, float)
        n, m = len(prof), len(pts)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        run = np.concatenate([[0], np.cumsum(seg)])
        ring = np.linalg.norm(np.diff(np.vstack([prof, prof[:1]]), axis=0), axis=1)
        per = np.concatenate([[0], np.cumsum(ring)])
        v, f, uv = [], [], []
        for k in range(m):
            d0 = pts[k] - pts[k - 1] if k else pts[1] - pts[0]
            d1 = pts[k + 1] - pts[k] if k < m - 1 else d0
            t0, t1 = d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1)
            fr = _basis(t0 + t1 if np.linalg.norm(t0 + t1) > 1e-6 else t0, up)
            miter = 1.0 / max(0.35, math.sqrt(max(0.0, (1 + float(t0 @ t1)) / 2)))
            s = scale(run[k] / run[-1]) if scale else 1.0
            for x, y in prof:
                v.append(pts[k] + fr[:, 0] * x * s * miter + fr[:, 1] * y * s)
        o = np.array([self.rng.random() * 5, self.rng.random() * 5])
        for k in range(m - 1):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                f.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
                uv.append(np.array([[per[i], run[k]], [per[i + 1], run[k]], [per[i + 1], run[k + 1]], [per[i], run[k + 1]]]) + o)
        if caps and closed:
            f.append(tuple(reversed(range(n))))
            uv.append(prof[::-1] + o)
            f.append(tuple((m - 1) * n + i for i in range(n)))
            uv.append(prof + o)
        return self.add(v, f, mat, uvs=uv, color=color)

    def lathe(self, profile, centre: Vec, mat: str, n: int = 16, color=(0, 0, 0, 0)) -> range:
        """Revolve (radius, height) points, listed bottom to top on the outside, about a vertical axis."""
        prof, c = np.asarray(profile, float), np.asarray(centre, float)
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        v = [c + [r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z] for r, z in prof for i in range(n)]
        f, uv, circ = [], [], 2 * math.pi * float(prof[:, 0].max())
        for k in range(len(prof) - 1):
            for i in range(n):
                j = (i + 1) % n
                f.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
                uv.append(np.array([[circ * i / n, run[k]], [circ * (i + 1) / n, run[k]],
                                    [circ * (i + 1) / n, run[k + 1]], [circ * i / n, run[k + 1]]]))
        return self.add(v, f, mat, uvs=uv, color=color)

    def grid(self, points, mat: str, color=(0, 0, 0, 0), thickness: float = 0.0, uv_scale: float = 1.0) -> range:
        """Surface from an (rows, cols, 3) array. Front face is cols x rows (right-handed). Optional solid thickness."""
        p = np.asarray(points, float)
        rows, cols = p.shape[:2]
        du = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[rows // 2], axis=0), axis=1))]) * uv_scale
        dv = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, cols // 2], axis=0), axis=1))]) * uv_scale
        f, uv = [], []
        for r in range(rows - 1):
            for c in range(cols - 1):
                f.append((r * cols + c, r * cols + c + 1, (r + 1) * cols + c + 1, (r + 1) * cols + c))
                uv.append(np.array([[du[c], dv[r]], [du[c + 1], dv[r]], [du[c + 1], dv[r + 1]], [du[c], dv[r + 1]]]))
        v = p.reshape(-1, 3)
        if thickness > 0:
            gu, gv = np.gradient(p, axis=1), np.gradient(p, axis=0)
            nrm = np.cross(gu, gv)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-9)
            under, k = (p - nrm * thickness).reshape(-1, 3), rows * cols
            back = [tuple(k + i for i in reversed(q)) for q in f]
            buv = [q[::-1] for q in uv]
            edge = [r * cols for r in range(rows)][::-1] + list(range(cols))[1:] \
                + [r * cols + cols - 1 for r in range(rows)][1:] + [(rows - 1) * cols + c for c in range(cols)][::-1][1:]
            run = 0.0
            for a, b in zip(edge, edge[1:]):
                step = float(np.linalg.norm(v[b] - v[a]))
                f.append((a, k + a, k + b, b))
                uv.append(np.array([[0, run], [thickness, run], [thickness, run + step], [0, run + step]]))
                run += step
            f = f[: (rows - 1) * (cols - 1)] + back + f[(rows - 1) * (cols - 1):]
            uv = uv[: (rows - 1) * (cols - 1)] + buv + uv[(rows - 1) * (cols - 1):]
            v = np.vstack([v, under])
        return self.add(v, f, mat, uvs=uv, color=color)

    # -- composition ------------------------------------------------------------------------------------------
    def merge(self, other: "Mesh", offset: Vec = (0, 0, 0), rot: np.ndarray | float = 0.0, hulls: bool = True) -> None:
        r = rot_z(rot) if np.isscalar(rot) else np.asarray(rot, float)
        o, base = np.asarray(offset, float), self.count
        for v, c in zip(other.v, other.c):
            self.v.append(v @ r.T + o)
            self.c.append(c.copy())
            self.count += len(v)
        remap = [self.slot(s) for s in other.slots]
        self.faces += [tuple(base + i for i in f) for f in other.faces]
        self.fuv += [u.copy() for u in other.fuv]
        self.fmat += [remap[m] for m in other.fmat]
        if hulls:
            self.hulls += [h @ r.T + o for h in other.hulls]

    def hull_box(self, centre: Vec, size: Vec, rot: np.ndarray | float = 0.0) -> None:
        """Simple convex collision. Walls, floors, posts wider than 0.25 m and stair ramps need one."""
        r = rot_z(rot) if np.isscalar(rot) else np.asarray(rot, float)
        h = np.asarray(size, float) / 2
        v = np.array([[x * h[0], y * h[1], z * h[2]] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
        self.hulls.append(v @ r.T + np.asarray(centre, float))

    def hull_points(self, points) -> None:
        self.hulls.append(np.asarray(points, float).reshape(-1, 3))

    def paint(self, fn: Callable[[np.ndarray, np.ndarray], np.ndarray], ids: range | None = None) -> None:
        """fn(positions (n,3), colours (n,4)) -> colours. Applied to every vertex or to a range returned by add()."""
        pos, col = np.vstack(self.v), np.vstack(self.c)
        sel = slice(None) if ids is None else slice(ids.start, ids.stop)
        col[sel] = np.clip(fn(pos[sel], col[sel]), 0, 1)
        self.v, self.c = [pos], [col]

    @property
    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)

    # -- output -----------------------------------------------------------------------------------------------
    def to_object(self, smooth_deg: float = 38.0):
        import bpy
        me = bpy.data.meshes.new(self.name)
        pos, col = np.vstack(self.v), np.clip(np.vstack(self.c), 0, 1)
        me.from_pydata(pos.tolist(), [], self.faces)
        for s in self.slots:
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        me.polygons.foreach_set("material_index", np.asarray(self.fmat, dtype=np.int32))
        uv = me.uv_layers.new(name="UV0")
        uv.data.foreach_set("uv", np.vstack(self.fuv).astype(np.float32).ravel())
        loops = np.fromiter((i for f in self.faces for i in f), dtype=np.int64)
        attr = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        attr.data.foreach_set("color", col[loops].astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", np.ones(len(self.faces), dtype=bool))
        me.set_sharp_from_angle(angle=math.radians(smooth_deg))
        me.validate(clean_customdata=False)
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def export(self, group: str, nanite: bool = True, collision: str | None = None, **extra) -> dict:
        """Write Staging/Crossings/Meshes/<group>/<name>.fbx and return its manifest row.

        collision: 'hulls' (default when hulls exist), 'complex' (terrain, paving, stairs) or 'none'.
        """
        import bpy
        from tools.shuangjin.common.frame import STAGE
        bpy.ops.object.select_all(action="DESELECT")
        obs = [self.to_object()]
        for i, pts in enumerate(self.hulls):
            import bmesh
            bm = bmesh.new()
            for p in pts:
                bm.verts.new(p)
            bmesh.ops.convex_hull(bm, input=bm.verts)
            me = bpy.data.meshes.new(f"UCX_{self.name}_{i:03d}")
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new(me.name, me)
            bpy.context.scene.collection.objects.link(ob)
            obs.append(ob)
        for ob in obs:
            ob.select_set(True)
        path = STAGE / "Meshes" / group / f"{self.name}.fbx"
        path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y",
                                 mesh_smooth_type="FACE", use_tspace=False, add_leaf_bones=False, bake_anim=False,
                                 colors_type="LINEAR", use_mesh_modifiers=True, path_mode="STRIP")
        pos = np.vstack(self.v)
        row = {"name": self.name, "group": group, "file": path.relative_to(STAGE).as_posix(), "slots": list(self.slots),
               "triangles": self.triangles, "min": pos.min(0).round(4).tolist(), "max": pos.max(0).round(4).tolist(),
               "nanite": nanite, "collision": collision or ("hulls" if self.hulls else "none"), "hulls": len(self.hulls),
               **extra}
        for ob in obs:
            data = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(data)
        return row


def write_manifest(group: str, rows: list[dict], partial: bool = False) -> Path:
    """Save Staging/Crossings/Manifest/<group>.json. partial=True updates the named rows and keeps the others."""
    import json
    from tools.shuangjin.common.frame import STAGE, write_json
    path = STAGE / "Manifest" / f"{group}.json"
    if partial and path.is_file():
        old = {r["name"]: r for r in json.loads(path.read_text(encoding="utf-8"))["meshes"]}
        old.update({r["name"]: r for r in rows})
        rows = list(old.values())
    write_json(path, {"schemaVersion": 1, "group": group, "meshes": sorted(rows, key=lambda r: r["name"])})
    return path
