"""Shared headless Blender 5.2 (bpy) helpers for The Winds of Murim.

Enforces Common 3D Model Rules (v0.1.0-technical-spec.md):
  - Binary FBX 7.4+
  - Z-up, X-forward, centimeters (UnitScaleFactor = 1.0)
  - Triangulated, clean normals, single render mesh (LOD0), <= 1 material slot
  - UV0 (UVMap) and UV1 (LightmapUV) strictly inside [0, 1]
  - Linear vertex color attributes (WindWeights / WaterMask) via color_attributes
  - Bundled convex UCX_ / UCP_ collision hulls with matching mesh data-block names
  - Zero cameras, lights, armatures, or animations
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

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
        # Map triangle corners cleanly inside cell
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
) -> bpy.types.Object:
    """Convert BMesh (in meters) to centimeter UE5-ready Blender mesh object."""
    # Scale from meters to centimeters
    bmesh.ops.scale(bm, vec=(CM_PER_M, CM_PER_M, CM_PER_M), verts=bm.verts[:])
    triangulate_bmesh(bm)
    bm.normal_update()

    # Ensure UV0 exists on bmesh
    uv_layer_bm = bm.loops.layers.uv.get("UVMap")
    if uv_layer_bm is None:
        uv_layer_bm = bm.loops.layers.uv.new("UVMap")

    # Optional face tag layer for bark vs leaf or region identification
    tag_layer = bm.faces.layers.int.get("RegionTag")

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)

    # Extract per-face region tags before freeing bm
    face_tags: List[int] = []
    if tag_layer is not None:
        face_tags = [int(f[tag_layer]) for f in bm.faces]
    bm.free()

    # Smooth shading
    if smooth_shading and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    # Clamp UV0 to [0, 1] and build LightmapUV (UV1)
    clamp_uv_layer(mesh, "UVMap")
    build_lightmap_uv1(mesh)

    # Optional linear vertex color attribute (e.g., WindWeights or WaterMask)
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
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    ensure_single_material(obj, mat_name)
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

    # Build low-poly closed convex capsule with dome caps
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

    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    # Delete interior vertices if any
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


def create_convex_collision_from_points(
    name: str,
    points_m: Sequence[Tuple[float, float, float]],
) -> bpy.types.Object:
    """Create a closed convex UCX_ collision hull from 3D points (in meters, zero materials)."""
    bm = bmesh.new()
    for x, y, z in points_m:
        bm.verts.new((float(x), float(y), float(z)))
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

        # Parallel transport frame to prevent twisting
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
) -> None:
    """Add a gently arched botanical leaf/frond card mapped to exact atlas UV bounds."""
    normal = right.cross(up).normalized()
    u0, u1 = u_range
    v0, v1 = v_range

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        tv = iv / float(subdiv_v)
        # Arch curve along card length + subtle V-cupping across width
        arch = math.sin(tv * math.pi) * bend
        p_mid = center + up * ((tv - 0.5) * height) + normal * arch
        cup = -abs(bend) * 0.35
        v_left = bm.verts.new(p_mid - right * (0.5 * width) + normal * cup)
        v_center = bm.verts.new(p_mid)
        v_right = bm.verts.new(p_mid + right * (0.5 * width) + normal * cup)
        rows.append((v_left, v_center, v_right))

    u_mid = 0.5 * (u0 + u1)
    for iv in range(subdiv_v):
        tv0 = iv / float(subdiv_v)
        tv1 = (iv + 1) / float(subdiv_v)
        vv0 = v0 + (v1 - v0) * tv0
        vv1 = v0 + (v1 - v0) * tv1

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
