"""Shared street, terrain and mesh bearings for offline review and assembly."""
from __future__ import annotations

from functools import lru_cache
import math
from pathlib import Path
import sys

CONTACT_CM = 1.0


def outside(lo, hi):
    return not -CONTACT_CM <= lo <= hi <= CONTACT_CM


def contacts(name, stock, root, batch):
    from tools.art.lint_art import inspect_fbx_extended
    mesh = inspect_fbx_extended(root/stock['mesh'])
    bottom = min(p[2] for p in mesh.render_verts_m)
    sole = {(x*100,y*100,z*100) for x,y,z in mesh.render_verts_m if z <= bottom+.0001}
    hulls, _ = batch.geometry(stock)
    # Rounded feet can have a collision inset. Retain its real Z.
    heel = min(p[2] for _, points in hulls for p in points)
    corners = {p for _, points in hulls for p in points if p[2] <= max(1., heel+.01)}
    if not sole or not corners:
        raise ValueError(name+" missing ground contacts")
    return sole | corners


_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_FBX_MAGIC = b"Kaydara FBX Binary  \x00\x1a\x00"
_STREET_CELL_CM = 250.0
_STREET_SEARCH_Z_CM = 250.0

def _has_magic(path: Path, magic: bytes) -> bool:
    if not path.is_file():
        return False
    try:
        with path.open("rb") as fh:
            return fh.read(len(magic)) == magic
    except OSError:
        return False


@lru_cache(maxsize=2)
def height_map(repo_root: Path):
    """Load hydrated Staging/Terrain/T_Shuangjin_H16.png as a (1009, 1009) float64 cm array, or None."""
    path = repo_root / "Staging" / "Terrain" / "T_Shuangjin_H16.png"
    if not _has_magic(path, _PNG_MAGIC):
        return None
    import numpy as np
    from PIL import Image

    with Image.open(path) as img:
        raw = np.asarray(img, dtype=np.float64)
    return (raw - 32768.0) / 1.28


@lru_cache(maxsize=2)
def street_surface(repo_root: Path, area):
    """Cache the street FBX upward visible triangles in a 250 cm spatial grid, or None."""
    path = repo_root / "Staging" / "Meshes" / "Shuangjin" / "Streets" / f"SM_Street_{area}_Connections.fbx"
    if not _has_magic(path, _FBX_MAGIC):
        return None
    art_dir = str(repo_root / "tools" / "art")
    if art_dir not in sys.path:
        sys.path.insert(0, art_dir)
    import numpy as np
    from lint_art import inspect_fbx_extended  # type: ignore

    mesh = inspect_fbx_extended(path)
    if not mesh.render_verts_m or not mesh.render_polys:
        return None
    verts = np.asarray(mesh.render_verts_m, dtype=np.float64) * 100.0
    tri_indices: list[tuple[int, int, int]] = []
    for poly in mesh.render_polys:
        if len(poly) == 3:
            tri_indices.append((int(poly[0]), int(poly[1]), int(poly[2])))
        elif len(poly) > 3:
            v0 = int(poly[0])
            for j in range(1, len(poly) - 1):
                tri_indices.append((v0, int(poly[j]), int(poly[j + 1])))
    if not tri_indices:
        return None
    tris = verts[np.asarray(tri_indices, dtype=np.int32)]
    p = tris[:, 0, :]
    u = tris[:, 1, :] - p
    v = tris[:, 2, :] - p
    den = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    upward = den > 1e-7
    if not np.any(upward):
        return None
    p = np.ascontiguousarray(p[upward])
    u = np.ascontiguousarray(u[upward])
    v = np.ascontiguousarray(v[upward])
    den = np.ascontiguousarray(den[upward])
    tris_up = tris[upward]
    lo_xy = np.floor(tris_up[:, :, :2].min(axis=1) / _STREET_CELL_CM).astype(np.int32)
    hi_xy = np.floor(tris_up[:, :, :2].max(axis=1) / _STREET_CELL_CM).astype(np.int32)
    grid: dict[tuple[int, int], list[int]] = {}
    for idx in range(len(p)):
        x0, y0 = int(lo_xy[idx, 0]), int(lo_xy[idx, 1])
        x1, y1 = int(hi_xy[idx, 0]), int(hi_xy[idx, 1])
        for cx in range(x0, x1 + 1):
            for cy in range(y0, y1 + 1):
                grid.setdefault((cx, cy), []).append(idx)
    packed = {cell: np.asarray(idxs, dtype=np.int32) for cell, idxs in grid.items()}
    return (p, u, v, den, packed)


def sample(x, y, ref_z, root, area) -> float:
    """Sample the highest district ground surface (H16 quad diagonals or street FBX) at (x, y) near ref_z."""
    h16 = height_map(root)
    street = street_surface(root, area)
    if h16 is None and street is None:
        return round(float(ref_z), 2)

    best = -math.inf
    if h16 is not None:
        rows, cols = h16.shape
        gx = float(x) / 100.0 + 504.0
        gy = float(y) / 100.0 + 504.0
        if 0.0 <= gx <= cols - 1 and 0.0 <= gy <= rows - 1:
            i = min(cols - 2, max(0, int(math.floor(gx))))
            j = min(rows - 2, max(0, int(math.floor(gy))))
            u = gx - i
            v = gy - j
            a = float(h16[j, i])
            b = float(h16[j, i + 1])
            c = float(h16[j + 1, i + 1])
            d = float(h16[j + 1, i])
            plane = a + (b - a) * u + (d - a) * v
            twist = a - b + c - d
            best = max(best, plane + twist * min(u, v), plane + twist * max(0.0, u + v - 1.0))

    if street is not None:
        p, u, v, den, grid = street
        cell = (int(math.floor(float(x) / _STREET_CELL_CM)), int(math.floor(float(y) / _STREET_CELL_CM)))
        idxs = grid.get(cell)
        if idxs is not None:
            ps = p[idxs]
            us = u[idxs]
            vs = v[idxs]
            ds = den[idxs]
            dx = float(x) - ps[:, 0]
            dy = float(y) - ps[:, 1]
            bi = (dx * vs[:, 1] - dy * vs[:, 0]) / ds
            bj = (dy * us[:, 0] - dx * us[:, 1]) / ds
            zs = ps[:, 2] + bi * us[:, 2] + bj * vs[:, 2]
            inside = (
                (bi >= -1e-6)
                & (bj >= -1e-6)
                & (bi + bj <= 1.000001)
                & (abs(zs - float(ref_z)) <= _STREET_SEARCH_Z_CM)
            )
            if inside.any():
                best = max(best, float(zs[inside].max()))

    if not math.isfinite(best):
        return round(float(ref_z), 2)
    return round(best, 2)
