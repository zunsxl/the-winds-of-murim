"""Shared headless Blender 5.2 (bpy) helpers for The Winds of Murim.

Enforces Common 3D Model Rules (v0.1.0-technical-spec.md & v0.1.0-art-remediation-technical-spec.md):
  - Binary FBX 7.4+
  - Z-up, X-forward, centimeters (UnitScaleFactor = 1.0)
  - Triangulated, clean normals, single render mesh (LOD0), <= 1 material slot
  - UV0 (UVMap) and UV1 (LightmapUV) strictly inside [0, 1]
  - Linear vertex color attributes (WindWeights / WaterMask) via color_attributes
  - Outward/upward hemispherical leaf-card normals (LINT-ART-09: mean normal.z > 0.15, <= 15% < 0)
  - Bundled convex UCX_ / UCP_ collision hulls with matching mesh data-block names
  - Zero cameras, lights, armatures, or animations
"""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

_DCC_DIR = Path(__file__).resolve().parent
if str(_DCC_DIR) not in sys.path:
    sys.path.insert(0, str(_DCC_DIR))

from dcc_common import append_three_col_ribbon_faces

CM_PER_M = 100.0


def parse_script_args(argv: Optional[Sequence[str]] = None) -> List[str]:
    args = list(sys.argv if argv is None else argv)
    if "--" in args:
        return args[args.index("--") + 1 :]
    return []


def reset_scene_cm() -> None:
    """Reset Blender to a clean empty scene configured in centimeters (Z-up)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 Blender Unit = 1 cm
    scene.unit_settings.length_unit = "CENTIMETERS"


def ensure_single_material(obj: bpy.types.Object, mat_name: str) -> None:
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def clamp_uv_layer(mesh: bpy.types.Mesh, layer_name: str, eps: float = 0.001) -> None:
    uv_layer = mesh.uv_layers.get(layer_name)
    if uv_layer is None:
        return
    lo, hi = eps, 1.0 - eps
    for loop_uv in uv_layer.data:
        u = max(lo, min(hi, float(loop_uv.uv[0])))
        v = max(lo, min(hi, float(loop_uv.uv[1])))
        loop_uv.uv = (u, v)


def build_lightmap_uv1(mesh: bpy.types.Mesh) -> None:
    """Create deterministic LightmapUV (UV1) strictly in [0.005, 0.995]."""
    uv1 = mesh.uv_layers.get("LightmapUV")
    if uv1 is None:
        uv1 = mesh.uv_layers.new(name="LightmapUV")

    polys = mesh.polygons
    n_polys = max(len(polys), 1)
    grid_n = max(1, int(math.ceil(math.sqrt(n_polys))))
    cell = 0.98 / float(grid_n)
    pad = cell * 0.08
    inner = cell - 2.0 * pad

    for p_idx, poly in enumerate(polys):
        gx = p_idx % grid_n
        gy = p_idx // grid_n
        u0 = 0.01 + gx * cell + pad
        v0 = 0.01 + gy * cell + pad
        corners = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
        for local_i, loop_idx in enumerate(poly.loop_indices):
            cu, cv = corners[local_i % len(corners)]
            uv1.data[loop_idx].uv = (u0 + cu * inner, v0 + cv * inner)


def triangulate_bmesh(bm: bmesh.types.BMesh) -> None:
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")


def finalize_render_mesh(
    bm: bmesh.types.BMesh,
    name: str,
    mat_name: str,
    color_attr_name: Optional[str] = None,
    color_fn: Optional[Callable[[Vector, Tuple[float, float], int], Tuple[float, float, float, float]]] = None,
    smooth_shading: bool = True,
    leaf_normal_fn: Optional[Callable[[Vector, Vector, int], Vector]] = None,
) -> bpy.types.Object:
    """Convert BMesh (in meters) to centimeter UE5-ready Blender mesh object.

    If leaf_normal_fn(pos_m, face_normal, tag) is provided, sets deterministic custom split
    normals on every loop (preserving outward/upward hemispherical leaf-card normals for LINT-ART-09
    while keeping smooth bark/trunk normals on tag == 0).
    """
    bmesh.ops.scale(bm, vec=(CM_PER_M, CM_PER_M, CM_PER_M), verts=bm.verts[:])
    triangulate_bmesh(bm)
    bm.normal_update()

    uv_layer_bm = bm.loops.layers.uv.get("UVMap")
    if uv_layer_bm is None:
        uv_layer_bm = bm.loops.layers.uv.new("UVMap")

    tag_layer = bm.faces.layers.int.get("RegionTag")

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)

    face_tags: List[int] = []
    if tag_layer is not None:
        face_tags = [int(f[tag_layer]) for f in bm.faces]
    bm.free()

    if smooth_shading and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    clamp_uv_layer(mesh, "UVMap")
    build_lightmap_uv1(mesh)

    if color_attr_name and color_fn is not None:
        cattr = mesh.color_attributes.new(name=color_attr_name, type="BYTE_COLOR", domain="CORNER")
        uv0_data = mesh.uv_layers["UVMap"].data
        verts = mesh.vertices
        for p_idx, poly in enumerate(mesh.polygons):
            tag = face_tags[p_idx] if p_idx < len(face_tags) else 0
            for loop_idx in poly.loop_indices:
                v_co_m = verts[mesh.loops[loop_idx].vertex_index].co / CM_PER_M
                uv = (float(uv0_data[loop_idx].uv[0]), float(uv0_data[loop_idx].uv[1]))
                r, g, b, a = color_fn(v_co_m, uv, tag)
                cattr.data[loop_idx].color = (
                    max(0.0, min(1.0, float(r))),
                    max(0.0, min(1.0, float(g))),
                    max(0.0, min(1.0, float(b))),
                    max(0.0, min(1.0, float(a))),
                )

    mesh.update()

    if leaf_normal_fn is not None and len(mesh.loops) > 0:
        # Compute default smooth vertex normals for bark/non-leaf geometry, then apply
        # outward/upward hemispherical normals on leaf cards (tag == 1).
        verts = mesh.vertices
        custom_normals: List[Tuple[float, float, float]] = [(0.0, 0.0, 1.0)] * len(mesh.loops)
        for p_idx, poly in enumerate(mesh.polygons):
            tag = face_tags[p_idx] if p_idx < len(face_tags) else 0
            f_norm = poly.normal.copy()
            if f_norm.length < 1e-6:
                f_norm = Vector((0.0, 0.0, 1.0))
            else:
                f_norm.normalize()
            for loop_idx in poly.loop_indices:
                v_idx = mesh.loops[loop_idx].vertex_index
                if tag == 1:
                    v_co_m = verts[v_idx].co / CM_PER_M
                    n_vec = leaf_normal_fn(v_co_m, f_norm, tag)
                    if n_vec.length < 1e-6:
                        n_vec = Vector((0.0, 0.0, 1.0))
                    else:
                        n_vec = n_vec.normalized()
                    custom_normals[loop_idx] = (float(n_vec.x), float(n_vec.y), float(n_vec.z))
                else:
                    vn = verts[v_idx].normal
                    if vn.length < 1e-6:
                        vn = f_norm
                    else:
                        vn = vn.normalized()
                    custom_normals[loop_idx] = (float(vn.x), float(vn.y), float(vn.z))
        mesh.normals_split_custom_set(custom_normals)
        mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    ensure_single_material(obj, mat_name)
    return obj


def normalize_foliage_bounds(
    bm: bmesh.types.BMesh,
    height_m: float,
    max_radius_m: float,
    radius_trigger: float = 0.96,
    radius_target: float = 0.95,
) -> None:
    """Normalize vertical span to [0.0, height_m] and softly clamp horizontal radius if exceeding trigger."""
    zs = [v.co.z for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    z_scale = height_m / max(z_max - z_min, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_min) * z_scale
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * radius_trigger:
        r_scale = (max_radius_m * radius_target) / cur_r
        for v in bm.verts:
            v.co.x *= r_scale
            v.co.y *= r_scale


def _finalize_convex_collision(bm: bmesh.types.BMesh, name: str) -> bpy.types.Object:
    """Compute convex hull, scale to centimeters, triangulate, and link collision object."""
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    geom_hull = set(res["geom"])
    del_verts = [v for v in bm.verts if v not in geom_hull]
    if del_verts:
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")

    bmesh.ops.scale(bm, vec=(CM_PER_M, CM_PER_M, CM_PER_M), verts=bm.verts[:])
    triangulate_bmesh(bm)
    bm.normal_update()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_capsule_collision(
    name: str,
    radius_m: float,
    height_m: float,
    z_bottom_m: float = 0.0,
    segments: int = 10,
) -> bpy.types.Object:
    """Create a closed convex UCP_ capsule collision hull (in cm, zero materials)."""
    bm = bmesh.new()
    r = max(radius_m, 0.15)
    h = max(height_m, r * 2.2)
    z0 = z_bottom_m
    z1 = z0 + h

    rings = [
        (z0, 0.001),
        (z0 + r * 0.35, r * 0.72),
        (z0 + r, r),
        (z1 - r, r),
        (z1 - r * 0.35, r * 0.72),
        (z1, 0.001),
    ]
    for z, rad in rings:
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            bm.verts.new((math.cos(ang) * rad, math.sin(ang) * rad, z))

    return _finalize_convex_collision(bm, name)


def create_convex_collision_from_points(
    name: str,
    points_m: Sequence[Tuple[float, float, float]],
) -> bpy.types.Object:
    """Create a closed convex UCX_ collision hull from 3D points (in meters, zero materials)."""
    bm = bmesh.new()
    for x, y, z in points_m:
        bm.verts.new((float(x), float(y), float(z)))
    return _finalize_convex_collision(bm, name)


def export_ue5_fbx(output_path: Path) -> None:
    """Export current scene meshes to UE5-compliant binary FBX 7.4+ (Z-up, X-forward, cm)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(output_path),
        use_selection=False,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        use_space_transform=False,
        bake_space_transform=False,
        axis_forward="X",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_triangles=True,
        colors_type="LINEAR",
        prioritize_active_color=False,
        bake_anim=False,
        add_leaf_bones=False,
        path_mode="AUTO",
        embed_textures=False,
    )


def add_tapered_tube(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    points: Sequence[Vector],
    radii: Sequence[float],
    sides: int = 8,
    u_range: Tuple[float, float] = (0.01, 0.99),
    v_range: Tuple[float, float] = (0.01, 0.99),
    tag_value: int = 0,
    cap_top: bool = True,
) -> None:
    """Add a smooth tapered branch/trunk/culm tube along a 3D polyline."""
    assert len(points) == len(radii) and len(points) >= 2
    rings: List[List[bmesh.types.BMVert]] = []
    u0, u1 = u_range
    v0, v1 = v_range

    prev_t = (points[1] - points[0]).normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(prev_t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    n_vec = prev_t.cross(ref).normalized()
    b_vec = prev_t.cross(n_vec).normalized()

    for idx, (pt, rad) in enumerate(zip(points, radii)):
        if idx == 0:
            tangent = (points[1] - points[0]).normalized()
        elif idx == len(points) - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[idx + 1] - points[idx - 1]).normalized()

        rot_axis = prev_t.cross(tangent)
        if rot_axis.length > 1e-6:
            ang = prev_t.angle(tangent)
            rot_m = Matrix.Rotation(ang, 3, rot_axis.normalized())
            n_vec = (rot_m @ n_vec).normalized()
            b_vec = tangent.cross(n_vec).normalized()
        prev_t = tangent

        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            offset = (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * rad
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    n_rings = len(rings)
    for r_idx in range(n_rings - 1):
        v_lo = v0 + (v1 - v0) * (r_idx / float(n_rings - 1))
        v_hi = v0 + (v1 - v0) * ((r_idx + 1) / float(n_rings - 1))
        for s in range(sides):
            s_next = (s + 1) % sides
            u_lo = u0 + (u1 - u0) * (s / float(sides))
            u_hi = u0 + (u1 - u0) * ((s + 1) / float(sides))
            v_a = rings[r_idx][s]
            v_b = rings[r_idx][s_next]
            v_c = rings[r_idx + 1][s_next]
            v_d = rings[r_idx + 1][s]
            try:
                f = bm.faces.new((v_a, v_b, v_c, v_d))
            except ValueError:
                continue
            f[tag_layer] = tag_value
            uvs = [(u_lo, v_lo), (u_hi, v_lo), (u_hi, v_hi), (u_lo, v_hi)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    if cap_top and len(rings[-1]) >= 3:
        top_center = bm.verts.new(points[-1])
        top_ring = rings[-1]
        for s in range(sides):
            s_next = (s + 1) % sides
            try:
                f = bm.faces.new((top_ring[s], top_ring[s_next], top_center))
            except ValueError:
                continue
            f[tag_layer] = tag_value
            for loop in f.loops:
                loop[uv_layer].uv = (0.5 * (u0 + u1), v1)


def add_bent_card(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    center: Vector,
    right: Vector,
    up: Vector,
    width: float,
    height: float,
    bend: float,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
    tag_value: int = 1,
    subdiv_v: int = 2,
    ensure_upward_normal: bool = True,
    desired_normal: Optional[Vector] = None,
) -> None:
    """Add a gently arched botanical leaf/frond card with guaranteed outward/upward face normal.

    Fixes AR-P0-01 / LINT-ART-09: previously `right.cross(up)` could emit downward (-Z) face normals
    when `right` was chosen as `Z x out`. We explicitly enforce face winding so `right x up` aligns
    with `desired_normal` (or strictly +Z upward when `ensure_upward_normal` is True).
    """
    r_vec = right.normalized()
    u_vec = up.normalized()
    normal = r_vec.cross(u_vec)
    if normal.length < 1e-6:
        return
    normal.normalize()

    if desired_normal is not None and desired_normal.length > 1e-6:
        if normal.dot(desired_normal.normalized()) < 0.0:
            r_vec = -r_vec
            normal = -normal
    elif ensure_upward_normal and normal.z < 0.0:
        r_vec = -r_vec
        normal = -normal

    u0, u1 = u_range
    v0, v1 = v_range

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        tv = iv / float(subdiv_v)
        arch = math.sin(tv * math.pi) * bend
        p_mid = center + u_vec * ((tv - 0.5) * height) + normal * arch
        cup = -abs(bend) * 0.25
        v_left = bm.verts.new(p_mid - r_vec * (0.5 * width) + normal * cup)
        v_center = bm.verts.new(p_mid)
        v_right = bm.verts.new(p_mid + r_vec * (0.5 * width) + normal * cup)
        rows.append((v_left, v_center, v_right))

    append_three_col_ribbon_faces(bm, (uv_layer, tag_layer, tag_value), rows, (u0, u1), (v0, v1))


def add_domed_pad(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    center: Vector,
    forward: Vector,
    width: float,
    length: float,
    dome_height: float,
    pitch_rad: float,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
    tag_value: int = 1,
    grid_u: int = 2,
    grid_v: int = 2,
) -> None:
    """Add a gently vaulted horizontal/pitched botanical pad (pine needle pad or bamboo plume).

    Winding is strictly counter-clockwise viewed from +Z so every triangle normal points upward (+Z).
    """
    fwd_xy = Vector((forward.x, forward.y, 0.0))
    if fwd_xy.length < 1e-6:
        fwd_xy = Vector((1.0, 0.0, 0.0))
    fwd_xy.normalize()

    # Right vector such that right x fwd_xy = +Z -> right = fwd_xy x (-Z) = (fwd_xy.y, -fwd_xy.x, 0)
    right = Vector((fwd_xy.y, -fwd_xy.x, 0.0)).normalized()
    # Apply gentle pitch tilt along forward axis (positive pitch tilts far tip upward)
    fwd = (fwd_xy * math.cos(pitch_rad) + Vector((0.0, 0.0, 1.0)) * math.sin(pitch_rad)).normalized()
    up_n = right.cross(fwd).normalized()
    if up_n.z < 0.0:
        right = -right
        up_n = -up_n

    u0, u1 = u_range
    v0, v1 = v_range

    grid: List[List[bmesh.types.BMVert]] = []
    for iv in range(grid_v + 1):
        tv = iv / float(grid_v)
        sv = tv * 2.0 - 1.0  # -1..+1
        row = []
        for iu in range(grid_u + 1):
            tu = iu / float(grid_u)
            su = tu * 2.0 - 1.0  # -1..+1
            # Smooth elliptical dome vault peaking in center and drooping slightly at rim
            r2 = min(1.0, 0.55 * (su * su + sv * sv))
            vault = dome_height * (1.0 - r2)
            pt = center + right * (su * 0.5 * width) + fwd * (sv * 0.5 * length) + up_n * vault
            row.append(bm.verts.new(pt))
        grid.append(row)

    for iv in range(grid_v):
        vv0 = v0 + (v1 - v0) * (iv / float(grid_v))
        vv1 = v0 + (v1 - v0) * ((iv + 1) / float(grid_v))
        for iu in range(grid_u):
            uu0 = u0 + (u1 - u0) * (iu / float(grid_u))
            uu1 = u0 + (u1 - u0) * ((iu + 1) / float(grid_u))
            # (iu, iv) -> (iu+1, iv) -> (iu+1, iv+1) -> (iu, iv+1): right x fwd = +up_n (+Z)
            quad = (grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu])
            uvs = [(uu0, vv0), (uu1, vv0), (uu1, vv1), (uu0, vv1)]
            try:
                f = bm.faces.new(quad)
            except ValueError:
                continue
            f[tag_layer] = tag_value
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def load_raw3d_ply_bmesh(ply_path: Path) -> bmesh.types.BMesh:
    """Load binary little-endian Stanford PLY (x, y, z, s, t) from ArtSource/Raw3D/ into BMesh (in meters)."""
    raw = ply_path.read_bytes()
    end_marker = b"end_header\n"
    hdr_end = raw.find(end_marker)
    if hdr_end < 0:
        raise ValueError(f"Invalid PLY header in {ply_path.name}")
    header_txt = raw[:hdr_end].decode("ascii", errors="replace")
    body = raw[hdr_end + len(end_marker) :]

    n_verts = 0
    n_faces = 0
    for line in header_txt.splitlines():
        parts = line.strip().split()
        if len(parts) == 3 and parts[0] == "element":
            if parts[1] == "vertex":
                n_verts = int(parts[2])
            elif parts[1] == "face":
                n_faces = int(parts[2])

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    pos = 0
    v_uvs: List[Tuple[float, float]] = []
    bm_verts: List[bmesh.types.BMVert] = []
    for _ in range(n_verts):
        x, y, z, s, t = struct.unpack_from("<5f", body, pos)
        pos += 20
        bm_verts.append(bm.verts.new((x, y, z)))
        v_uvs.append((max(0.005, min(0.995, s)), max(0.005, min(0.995, t))))

    for _ in range(n_faces):
        cnt = body[pos]
        pos += 1
        idxs = struct.unpack_from(f"<{cnt}i", body, pos)
        pos += 4 * cnt
        if cnt >= 3:
            try:
                f = bm.faces.new([bm_verts[i] for i in idxs])
                f[tag_layer] = 0
                for loop, vi in zip(f.loops, idxs):
                    loop[uv_layer].uv = v_uvs[vi]
            except ValueError:
                pass
    bm.normal_update()
    return bm


def export_raw3d_solid_fbx(
    ply_path: Path,
    mesh_name: str,
    output_path: Path,
    max_tris: int,
    with_collision: bool,
    crease_deg: float = 48.0,
) -> None:
    """Clean a sculpted ArtSource/Raw3D/*.ply base mesh in bpy, add optional UCX_ hull, and export UE5 FBX."""
    reset_scene_cm()
    bm = load_raw3d_ply_bmesh(ply_path)
    triangulate_bmesh(bm)

    hull_pts: List[Tuple[float, float, float]] = []
    if with_collision:
        all_pts = [(v.co.x, v.co.y, v.co.z) for v in bm.verts]
        step = max(1, len(all_pts) // 64)
        hull_pts = all_pts[::step]

    if crease_deg > 0.0:
        bm.normal_update()
        sharp_edges = [
            e for e in bm.edges
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(crease_deg)
        ]
        if sharp_edges:
            bmesh.ops.split_edges(bm, edges=sharp_edges)

    obj = finalize_render_mesh(bm, mesh_name, "M_MurimRock", smooth_shading=True)
    tri_count = len(obj.data.polygons)
    zs = [v.co.z / CM_PER_M for v in obj.data.vertices]
    max_r = max(math.hypot(v.co.x / CM_PER_M, v.co.y / CM_PER_M) for v in obj.data.vertices)
    print(
        f"[Raw3D->FBX] {mesh_name}: {tri_count} tris "
        f"(Z=[{min(zs):.2f}..{max(zs):.2f}]m, R={max_r:.2f}m <= max_tris {max_tris})"
    )
    assert tri_count <= max_tris, f"{mesh_name} exceeded {max_tris} tris: {tri_count}"
    if with_collision and hull_pts:
        create_convex_collision_from_points(f"UCX_{mesh_name}_01", hull_pts)
    export_ue5_fbx(output_path)
