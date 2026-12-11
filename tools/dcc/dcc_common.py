"""Shared botanical geometry helpers for headless Blender 5.2 (bpy) tree & foliage builders."""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

import bmesh
from mathutils import Vector


def horizontal_dir(vec: Vector, eps: float = 1e-5) -> Vector:
    """Return a unit XY direction vector, falling back to +X when near-vertical."""
    xy = Vector((vec.x, vec.y, 0.0))
    if xy.length < eps:
        xy = Vector((1.0, 0.0, 0.0))
    xy.normalize()
    return xy


def eval_cubic_bezier(
    p0: Vector,
    p1: Vector,
    p2: Vector,
    p3: Vector,
    n_pts: int,
) -> List[Vector]:
    """Sample `n_pts` points uniformly along a C1 cubic Bezier curve from `p0` to `p3`."""
    denom = float(max(1, n_pts - 1))
    pts: List[Vector] = []
    for i in range(n_pts):
        t = i / denom
        u = 1.0 - t
        pts.append(
            p0 * (u * u * u)
            + p1 * (3.0 * u * u * t)
            + p2 * (3.0 * u * t * t)
            + p3 * (t * t * t)
        )
    return pts


def append_three_col_ribbon_faces(
    bm: bmesh.types.BMesh,
    tag_spec: Tuple[bmesh.types.BMLayerItem, bmesh.types.BMLayerItem, int],
    rows: Sequence[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]],
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
) -> None:
    """Stitch sequential 3-vertex rows into tagged leaf-ribbon quads with linear UV interpolation."""
    uv_layer, tag_layer, tag_value = tag_spec
    u0, u1 = u_range
    u_mid = 0.5 * (u0 + u1)
    v_start, v_end = v_range
    subdiv_v = len(rows) - 1
    if subdiv_v <= 0:
        return

    for iv in range(subdiv_v):
        td0 = iv / float(subdiv_v)
        td1 = (iv + 1) / float(subdiv_v)
        vv0 = v_start + (v_end - v_start) * td0
        vv1 = v_start + (v_end - v_start) * td1
        l0, c0, r0 = rows[iv]
        l1, c1, r1 = rows[iv + 1]
        for quad, uvs in (
            ((l0, c0, c1, l1), [(u0, vv0), (u_mid, vv0), (u_mid, vv1), (u0, vv1)]),
            ((c0, r0, r1, c1), [(u_mid, vv0), (u1, vv0), (u1, vv1), (u_mid, vv1)]),
        ):
            try:
                f = bm.faces.new(quad)
            except ValueError:
                continue
            f[tag_layer] = tag_value
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def append_uv_grid_faces(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    grid: Sequence[Sequence[bmesh.types.BMVert]],
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
    tag_value: int = 1,
) -> None:
    """Stitch a 2D vertex grid (rows in V, columns in U) into tagged quads with bilinear UVs."""
    grid_v = len(grid) - 1
    if grid_v <= 0:
        return
    grid_u = len(grid[0]) - 1
    if grid_u <= 0:
        return

    u0, u1 = u_range
    v0, v1 = v_range
    for iv in range(grid_v):
        vv0 = v0 + (v1 - v0) * (iv / float(grid_v))
        vv1 = v0 + (v1 - v0) * ((iv + 1) / float(grid_v))
        for iu in range(grid_u):
            uu0 = u0 + (u1 - u0) * (iu / float(grid_u))
            uu1 = u0 + (u1 - u0) * ((iu + 1) / float(grid_u))
            quad = (grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu])
            uvs = ((uu0, vv0), (uu1, vv0), (uu1, vv1), (uu0, vv1))
            try:
                f = bm.faces.new(quad)
            except ValueError:
                continue
            f[tag_layer] = tag_value
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def extract_tri_mesh_arrays(
    mesh: "bpy.types.Mesh",
    cm_per_m: float = 100.0,
) -> Optional[Tuple["bpy.types.MeshUVLoopLayer", "np.ndarray", "np.ndarray", "np.ndarray"]]:
    """Extract (uv_layer, pts_m, tri_verts_m, poly_normals) from a non-empty triangulated Mesh."""
    import numpy as np

    n_polys = len(mesh.polygons)
    n_loops = len(mesh.loops)
    n_verts = len(mesh.vertices)
    if n_polys == 0 or n_loops == 0 or n_verts == 0:
        return None

    uv_layer = mesh.uv_layers.get("UVMap") or mesh.uv_layers.new(name="UVMap")

    v_co = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", v_co)
    pts_m = v_co.reshape((n_verts, 3)) / float(cm_per_m)

    loop_v_idx = np.empty(n_loops, dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", loop_v_idx)
    p_co = pts_m[loop_v_idx].reshape((n_polys, 3, 3))

    poly_nrm = np.empty(n_polys * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", poly_nrm)
    fn = poly_nrm.reshape((n_polys, 3))

    return uv_layer, pts_m, p_co, fn
