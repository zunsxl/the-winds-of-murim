"""Fast mesh helpers shared by the roof and joinery kits. No Blender import."""
from __future__ import annotations

import math
import random

import numpy as np

from tools.shuangjin.common.meshkit import Mesh


def emit(m: Mesh, verts, quads, mat: str, uv, color) -> range:
    """Append a vertex array, an (n, 4) index array and (n, 4, 2) UVs in one step."""
    verts = np.asarray(verts, float).reshape(-1, 3)
    quads = np.asarray(quads, int)
    base, slot = m.count, m.slot(mat)
    col = np.asarray(color, float)
    m.v.append(verts)
    m.c.append(np.tile(col, (len(verts), 1)) if col.ndim == 1 else col.reshape(-1, 4))
    m.faces += list(map(tuple, (quads + base).tolist()))
    m.fuv += list(np.asarray(uv, float).reshape(len(quads), quads.shape[1], 2))
    m.fmat += [slot] * len(quads)
    m.count += len(verts)
    return range(base, m.count)


def sheet(m: Mesh, pts, mat: str, color=(0, 0, 0, 1), uv=None, off=None) -> range:
    """Single-sided (rows, cols, 3) surface, front face cols x rows. UV metres, V along the rows."""
    p = np.asarray(pts, float)
    r, c = p.shape[:2]
    if uv is None:
        du = np.concatenate([np.zeros((r, 1)), np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), 1)], 1)
        dv = np.concatenate([np.zeros((1, c)), np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=2), 0)], 0)
        uv = np.stack([du, dv], 2)
    uv = np.asarray(uv, float) + (np.array([m.rng.random() * 7, m.rng.random() * 7]) if off is None else np.asarray(off))
    i = np.arange((r - 1) * (c - 1))
    a = (i // (c - 1)) * c + i % (c - 1)
    q = np.stack([a, a + 1, a + c + 1, a + c], 1)
    fl = uv.reshape(-1, 2)
    col = np.asarray(color, float)
    return emit(m, p, q, mat, fl[q], col.reshape(-1, 4) if col.ndim > 1 else col)


class Noise:
    """Smooth deterministic field, about -1..1. Cheap sum of sines, vectorised."""

    def __init__(self, seed, scale: float = 1.0, octaves: int = 5):
        rng = random.Random(f"noise:{seed}")
        self.k = np.array([[rng.gauss(0, 1) for _ in range(3)] for _ in range(octaves)])
        self.k /= np.linalg.norm(self.k, axis=1, keepdims=True)
        self.k *= np.array([1.7 ** i for i in range(octaves)])[:, None] / scale
        self.p = np.array([rng.random() * 6.283 for _ in range(octaves)])
        self.w = np.array([0.72 ** i for i in range(octaves)])
        self.w /= self.w.sum() * 0.62

    def __call__(self, x, y, z=0.0):
        x, y, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float))
        out = np.zeros(x.shape)
        for (a, b, c), p, w in zip(self.k, self.p, self.w):
            out += w * np.sin(a * x + b * y + c * z + p)
        return np.clip(out, -1, 1)


def earclip(p: np.ndarray) -> list[tuple[int, int, int]]:
    """Triangulate a simple counter-clockwise polygon."""
    idx, out = list(range(len(p))), []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    guard = 0
    while len(idx) > 3 and guard < 4000:
        guard += 1
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(p[i], p[j], p[l]) <= 1e-12:
                continue
            if any(cross(p[i], p[j], p[q]) >= -1e-12 and cross(p[j], p[l], p[q]) >= -1e-12 and cross(p[l], p[i], p[q]) >= -1e-12
                   for q in idx if q not in (i, j, l)):
                continue
            out.append((i, j, l))
            idx.pop(k)
            break
        else:
            break
    if len(idx) >= 3:
        out += [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
    return out


def plate(m: Mesh, poly, thick: float, frame, origin, mat: str, bevel: float = 0.0, color=(0, 0, 0, 1)) -> range:
    """Extrude a 2D outline. frame columns: outline x, outline y, thickness axis (right-handed). Centred on origin."""
    p = np.asarray(poly, float)
    if np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0:
        p = p[::-1]
    n, f, o = len(p), np.asarray(frame, float), np.asarray(origin, float)
    e0, e1 = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    n0 = np.stack([-e0[:, 1], e0[:, 0]], 1) / np.maximum(np.linalg.norm(e0, axis=1), 1e-9)[:, None]
    n1 = np.stack([-e1[:, 1], e1[:, 0]], 1) / np.maximum(np.linalg.norm(e1, axis=1), 1e-9)[:, None]
    mid = n0 + n1
    mid /= np.maximum(np.linalg.norm(mid, axis=1), .5)[:, None]
    q = p + mid * bevel
    h, b = thick / 2, min(bevel, thick * .35)
    rings = [(q, -h), (p, -h + b), (p, h - b), (q, h)] if bevel > 0 else [(p, -h), (p, h)]
    v = np.vstack([np.column_stack([r, np.full(n, z)]) for r, z in rings]) @ f.T + o
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))])
    off = np.array([m.rng.random() * 5, m.rng.random() * 5])
    faces, uv = [], []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
            z0, z1 = rings[k][1], rings[k + 1][1]
            uv.append(np.array([[z0, per[i]], [z0, per[i + 1]], [z1, per[i + 1]], [z1, per[i]]]) + off)
    top = (len(rings) - 1) * n
    for t in earclip(rings[0][0]):
        faces.append((t[2], t[1], t[0]))
        uv.append(rings[0][0][[t[2], t[1], t[0]]] + off)
        faces.append((top + t[0], top + t[1], top + t[2]))
        uv.append(rings[0][0][list(t)] + off)
    return m.add(v, faces, mat, uvs=uv, color=color)


def rz(deg: float) -> np.ndarray:
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])


_BOX = {}


def _box_template():
    """Vertex signs, inset flags and outward faces of a chamfered box, once."""
    if _BOX:
        return _BOX["t"]
    probe = Mesh("probe")
    probe.box((0, 0, 0), (2, 2, 2), "Timber_Dark", 0.0, .5)
    v, faces = probe.v[0], probe.faces
    quads = np.array([f for f in faces if len(f) == 4])
    tris = np.array([f for f in faces if len(f) == 3])
    _BOX["t"] = (np.sign(v), np.abs(np.abs(v) - 1) > .1, quads, tris)
    return _BOX["t"]


class Fast(Mesh):
    """Mesh with vectorised box and box-projection. Same output layout, about ten times quicker."""

    def add(self, verts, faces, mat, uvs=None, color=(0, 0, 0, 0), grain=None, jitter=True):
        if uvs is not None:
            return super().add(verts, faces, mat, uvs, color, grain, jitter)
        verts = np.asarray(verts, float).reshape(-1, 3)
        faces = [tuple(f) for f in faces]
        off = np.array([self.rng.random() * 7.0, self.rng.random() * 7.0]) if jitter else np.zeros(2)
        base, slot = self.count, self.slot(mat)
        col = np.asarray(color, float)
        g = None if grain is None else np.asarray(grain, float) / np.linalg.norm(grain)
        uv: list = [None] * len(faces)
        for n in {len(f) for f in faces}:
            ids = [i for i, f in enumerate(faces) if len(f) == n]
            for i, w in zip(ids, self._project(verts[np.array([faces[i] for i in ids])], g) + off):
                uv[i] = w
        self.v.append(verts)
        self.c.append(np.tile(col, (len(verts), 1)) if col.ndim == 1 else col)
        self.faces += [tuple(base + j for j in f) for f in faces]
        self.fuv += uv
        self.fmat += [slot] * len(faces)
        self.count += len(verts)
        return range(base, self.count)

    @staticmethod
    def _project(p, g):
        a, b = (p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) if p.shape[1] == 3 else (p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
        n = np.stack([a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1], a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2], a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], 1)
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        axis = np.tile(g, (len(p), 1)) if g is not None else np.where(np.abs(n[:, 2:]) < .75, [[0, 0, 1.0]], [[0, 1.0, 0]])
        along = axis - n * np.sum(axis * n, 1)[:, None]
        weak = np.linalg.norm(along, axis=1) < .12
        if weak.any():
            alt = np.where(np.abs(n[:, :1]) < .8, [[1.0, 0, 0]], [[0, 1.0, 0]])
            along = np.where(weak[:, None], alt - n * np.sum(alt * n, 1)[:, None], along)
        along /= np.linalg.norm(along, axis=1)[:, None]
        t = np.stack([along[:, 1] * n[:, 2] - along[:, 2] * n[:, 1], along[:, 2] * n[:, 0] - along[:, 0] * n[:, 2], along[:, 0] * n[:, 1] - along[:, 1] * n[:, 0]], 1)
        return np.stack([np.einsum("ijk,ik->ij", p, t), np.einsum("ijk,ik->ij", p, along)], 2)

    def box(self, centre, size, mat, rot=0.0, bevel=0.0, color=(0, 0, 0, 0), grain="auto"):
        h = np.asarray(size, float) / 2
        b = min(bevel, float(h.min()) * .8)
        if b <= 0:
            return super().box(centre, size, mat, rot, 0.0, color, grain)
        r = rz(rot) if np.isscalar(rot) else np.asarray(rot, float)
        g = r[:, int(np.argmax(h))] if isinstance(grain, str) else r @ np.asarray(grain, float)
        sg, inset, quads, tris = _box_template()
        v = (sg * (h - b * inset)) @ r.T + np.asarray(centre, float)
        base, slot = self.count, self.slot(mat)
        off = np.array([self.rng.random() * 7.0, self.rng.random() * 7.0])
        g = g / np.linalg.norm(g)
        self.v.append(v)
        self.c.append(np.tile(np.asarray(color, float), (len(v), 1)))
        self.faces += list(map(tuple, (quads + base).tolist())) + list(map(tuple, (tris + base).tolist()))
        self.fuv += list(self._project(v[quads], g) + off) + list(self._project(v[tris], g) + off)
        self.fmat += [slot] * (len(quads) + len(tris))
        self.count += len(v)
        return range(base, self.count)
