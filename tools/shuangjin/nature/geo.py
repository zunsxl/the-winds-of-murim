"""Noise, foliage-aware mesh and cache helpers for the Nature builders. Geometry is authored in plain Python (numpy and
scipy) and cached. Blender only previews and exports it, so the shared Blender queue stays short.
"""
from __future__ import annotations

import math
import zlib
from pathlib import Path

import numpy as np

from tools.shuangjin.common import cache_data
from tools.shuangjin.common.meshkit import Mesh

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "Saved/nature/cache"


def seed_of(name: str) -> int:
    return zlib.crc32(name.encode())


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _hash(ix, iy, iz, seed):
    ix, iy, iz = np.asarray(ix), np.asarray(iy), np.asarray(iz)
    h = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 1103515245) & 0xFFFFFFFF
    return (h ^ (h >> 15)) & 0xFFFFFFFF


def noise3(p, seed: int = 0):
    """Gradient noise, roughly -1..1. p is (..., 3)."""
    p = np.asarray(p, float)
    i = np.floor(p).astype(np.int64)
    f = p - i
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
                a = (h & 0xFFFF) / 65536.0 * 2 * math.pi
                z = ((h >> 16) & 0xFFFF) / 32768.0 - 1
                r = np.sqrt(np.maximum(0, 1 - z * z))
                d = (f[..., 0] - dx) * r * np.cos(a) + (f[..., 1] - dy) * r * np.sin(a) + (f[..., 2] - dz) * z
                w = (u[..., 0] if dx else 1 - u[..., 0]) * (u[..., 1] if dy else 1 - u[..., 1]) \
                    * (u[..., 2] if dz else 1 - u[..., 2])
                out = out + w * d
    return out * 1.6


def fbm3(p, octaves: int = 4, seed: int = 0, gain: float = 0.5, lac: float = 2.03):
    p = np.asarray(p, float)
    out, a, n = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + a * noise3(p, seed + o * 17)
        n += a
        a *= gain
        p = p * lac + 11.3
    return out / n


def ridged3(p, octaves: int = 4, seed: int = 0):
    p = np.asarray(p, float)
    out, a, n = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + a * (1 - np.abs(noise3(p, seed + o * 31)))
        n += a
        a *= .5
        p = p * 2.05 + 7.7
    return out / n


def p2(x, y, z=0.0):
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    return np.stack([x, y, np.broadcast_to(np.asarray(z, float), x.shape)], -1)


def cells2(x, y, seed=0, jitter=.85):
    """Worley cells in the plane. Returns (F1, F2, cell hash 0..1, second hash, centre offset x, y)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    f1, f2 = np.full(x.shape, 9.0), np.full(x.shape, 9.0)
    best = np.zeros(x.shape, np.int64)
    ox, oy = np.zeros(x.shape), np.zeros(x.shape)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            h = _hash(ix + dx, iy + dy, np.zeros_like(ix), seed)
            px = ix + dx + .5 + ((h & 0xFFFF) / 65536.0 - .5) * jitter - x
            py = iy + dy + .5 + ((h >> 16) / 65536.0 - .5) * jitter - y
            d = np.hypot(px, py)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            f1 = np.where(near, d, f1)
            best, ox, oy = np.where(near, h, best), np.where(near, -px, ox), np.where(near, -py, oy)
    a = _hash(best, best * 0 + 3, best * 0 + 5, seed)
    return f1, f2, (a & 0xFFFF) / 65536.0, (a >> 16) / 65536.0, ox, oy


def frames(path, bisect=False):
    """Parallel-transported (right, up, tangent) along a polyline."""
    path = np.asarray(path, float)
    if bisect:
        # Unequal lengths at a tight elbow must not turn a ring inside out.
        segment = unit(np.diff(path, axis=0))
        t = unit(np.vstack([segment[:1], segment[:-1] + segment[1:], segment[-1:]]))
    else:
        t = unit(np.gradient(path, axis=0) if len(path) > 2 else np.repeat(path[1:2] - path[:1], len(path), 0))
    r = np.zeros_like(path)
    a = np.array([1.0, 0, 0]) if abs(t[0][0]) < .9 else np.array([0, 1.0, 0])
    r[0] = unit(a - t[0] * (a @ t[0]))
    for k in range(1, len(path)):
        v = r[k - 1] - t[k] * (r[k - 1] @ t[k])
        n = np.linalg.norm(v)
        r[k] = v / n if n > 1e-6 else r[k - 1]
    return r, np.cross(t, r), t


class Flora(Mesh):
    """Mesh with optional authored normals (leaf cards take a normal bent outward from the crown)."""

    def __init__(self, name: str, seed: int = 0):
        super().__init__(name, seed)
        self.np = np.random.default_rng(seed_of(name) + seed)
        self.nrm: list[tuple[int, np.ndarray]] = []

    def raw(self, verts, quads, mat, uvs, colors, normals=None):
        """Fast append. quads (n, k) index array, uvs (n, k, 2), colours per vertex."""
        verts, quads = np.asarray(verts, float), np.asarray(quads, int)
        base, m = self.count, self.slot(mat)
        self.v.append(verts)
        self.c.append(np.broadcast_to(np.asarray(colors, float), (len(verts), 4)).copy())
        self.faces += [tuple(q) for q in (quads + base).tolist()]
        self.fuv += list(np.asarray(uvs, float))
        self.fmat += [m] * len(quads)
        if normals is not None:
            self.nrm.append((base, np.asarray(normals, float)))
        self.count += len(verts)
        return range(base, self.count)

    def merge(self, other, offset=(0, 0, 0), rot=0.0, hulls=True):
        from tools.shuangjin.common.meshkit import rot_z
        base = self.count
        super().merge(other, offset, rot, hulls)
        r = rot_z(rot) if np.isscalar(rot) else np.asarray(rot, float)
        for b, n in getattr(other, "nrm", []):
            self.nrm.append((base + b, n @ r.T))

    def tube(self, path, radii, sides, mat, color, uvo=None, shape=None, cap=True, metric=False, along=None):
        """Tapered tube. shape(k_index_array, angle_array) scales the radius. along sets the V at each ring."""
        path, radii = np.asarray(path, float), np.asarray(radii, float)
        n = len(path)
        r, u, _ = frames(path, bisect=metric)
        ang = np.linspace(0, 2 * math.pi, sides + 1)
        mul = np.ones((n, sides + 1)) if shape is None else shape(np.repeat(np.arange(n)[:, None], sides + 1, 1), np.repeat(ang[None], n, 0))
        mul[:, -1] = mul[:, 0]
        rr = radii[:, None] * mul
        v = path[:, None] + r[:, None] * (rr * np.cos(ang))[..., None] + u[:, None] * (rr * np.sin(ang))[..., None]
        o = self.np.random(2) * 5 if uvo is None else uvo
        if metric:
            # Each ring is its own girth. Centre the taper so the grain can follow both sides of a flared trunk.
            run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(v[:, :-1], axis=0), axis=2).mean(1))]
            width = np.linalg.norm(np.diff(v, axis=1), axis=2)
            across = np.column_stack([np.zeros(n), np.cumsum(width, axis=1)])
            across -= across[:, -1:] * .5
            o = (o[0] % 1, o[1])  # half-precision UVs still separate the sides of the thinnest twigs
        else:
            run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
            circ = max(2 * math.pi * float(np.median(radii)), .02)
            across = ang / (2 * math.pi) * circ
        height = run + o[1] if along is None else np.asarray(along, float)
        uv = np.stack(np.broadcast_arrays(across + o[0], height[:, None]), -1)
        # weld the seam in position, keep it in UV
        w = sides
        vid = np.arange(n * w).reshape(n, w)
        nxt = np.roll(vid, -1, 1)
        q = np.stack([vid[:-1], nxt[:-1], nxt[1:], vid[1:]], -1).reshape(-1, 4)
        quv = np.stack([uv[:-1, :-1], uv[:-1, 1:], uv[1:, 1:], uv[1:, :-1]], 2).reshape(-1, 4, 2)
        color = np.asarray(color, float)
        if color.ndim == 2 and len(color) == n:
            color = np.repeat(color, w, 0)
        ids = self.raw(v[:, :-1].reshape(-1, 3), q, mat, quv, color)
        if cap and radii[-1] > .004:
            c = ids.start + (n - 1) * w
            ring = v[-1, :-1]
            self.faces.append(tuple(range(c, c + w)))
            self.fuv.append((ring - path[-1]) @ np.stack([r[-1], u[-1]], 1))
            self.fmat.append(self.slot(mat))
        return ids

    def cards(self, base, axis, side, size, rects, mat, color0, color1, bend=0.0, fold=0.0, rows=2, normals=None,
              nblend=.65, flip=True, rooted=False, camber=0.0, root_offset=0.0, root_width=1.0, trim=None):
        """Leaf sprays. base (n,3) stem points, axis (n,3) growth, side (n,3), size (n,2) width/height in metres,
        rects (n,4) atlas u0 v0 u1 v1 with the stem at v0. bend droops the tip, fold lifts the two edges.
        Rooted cards have a level base, which can be narrowed or set deeper without moving the upper rows.
        trim gives the fraction of each row occupied by the cutout, shared by the mesh and its UVs."""
        base, axis, n = np.asarray(base, float), unit(axis), len(base)
        if n == 0:
            return
        side = unit(side - axis * np.sum(side * axis, -1, keepdims=True))
        up = np.cross(side, axis)
        if normals is not None and flip:  # front face looks out of the crown
            s = np.where(np.sum(up * normals, -1, keepdims=True) < 0, -1.0, 1.0)
            side, up = side * s, up * s
        size, rects = np.asarray(size, float), np.asarray(rects, float)
        cols = 3 if fold else 2
        us, vs = np.linspace(0, 1, cols), np.linspace(0, 1, rows + 1)
        bend = np.broadcast_to(np.asarray(bend, float), (n,))
        P, C, U, N = [], [], [], []
        dz = np.array([0, 0, -1.0])
        for row, t in enumerate(vs):
            for s in (us if trim is None else .5 + (us - .5) * trim[row]):
                x = (s - .5) * size[:, :1] * (root_width if t == 0 else 1)
                y = t * size[:, 1:2]
                p = base + side * x + axis * y + dz * (bend * t * t * size[:, 1])[:, None]
                if fold:
                    p = p + up * (abs(s - .5) * 2 * fold * size[:, :1])
                if rooted:
                    # A tilted card otherwise holds one side of its root band in the air.
                    spine = base[:, 2] + axis[:, 2] * y[:, 0] - bend * t * t * size[:, 1]
                    p[:, 2] = spine + t * (p[:, 2] - spine)
                    if t == 0:
                        p += root_offset
                P.append(p)
                C.append(color0 + (color1 - color0) * t)
                U.append(np.stack([rects[:, 0] + (rects[:, 2] - rects[:, 0]) * s, rects[:, 1] + (rects[:, 3] - rects[:, 1]) * t], -1))
                nn = up if normals is None else unit(up * (1 - nblend) + normals * nblend)
                if camber:
                    nn = unit(nn + side * (camber * (1 - 2 * s)) + axis * ((t - .5) * bend)[:, None])
                N.append(nn)
        k = len(P)
        P, C, U, N = (np.stack(a, 1) for a in (P, C, U, N))
        local = [(r * cols + c, r * cols + c + 1, (r + 1) * cols + c + 1, (r + 1) * cols + c)
                 for r in range(rows) for c in range(cols - 1)]
        loc = np.array(local)
        quads = (np.arange(n)[:, None, None] * k + loc[None]).reshape(-1, 4)
        uv = U[:, loc].reshape(-1, 4, 2)
        self.raw(P.reshape(-1, 3), quads, mat, uv, C.reshape(-1, 4), N.reshape(-1, 3))

    def to_object(self, smooth_deg: float = 38.0):
        ob = super().to_object(getattr(self, "smooth_deg", smooth_deg))
        if self.nrm:
            me = ob.data
            pos_n = np.full((self.count, 3), np.nan)
            for b, n in self.nrm:
                pos_n[b:b + len(n)] = n
            li = np.zeros(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", li)
            cn = np.zeros(len(me.loops) * 3, np.float32)
            me.corner_normals.foreach_get("vector", cn)
            cn = cn.reshape(-1, 3)
            want = pos_n[li]
            ok = ~np.isnan(want[:, 0])
            cn[ok] = want[ok]
            me.normals_split_custom_set(cn.tolist())
        return ob


def save(mesh: Mesh, group: str, **extra) -> None:
    mesh.meta = {"group": group, **extra}
    path = CACHE / f"{mesh.name}.sjc"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        cache_data.dump(mesh, fh)


def load(name: str) -> Mesh:
    with (CACHE / f"{name}.sjc").open("rb") as fh:
        return cache_data.load(fh)
