"""Shared headless Blender 5.2 (bpy) helpers for The Winds of Murim (v0.1.3 PB-01 / PB-04).

Enforces Common 3D Model Rules (docs/specs/v0.1.3-technical-spec.md, DEC-061, DEC-062):
  - Binary FBX 7.4+
  - Z-up, X-forward, centimeters (UnitScaleFactor = 1.0)
  - Triangulated, clean normals, single render mesh (LOD0), per-category multi-slot support:
      * Botanical trees: up to 2 slots (Slot 0 Opaque Bark Wrap + Slot 1 Masked Foliage Clamp)
      * Rocks / single-surface props: <= 1 slot
      * Modular architectural kits (v0.2.0-ready): <= 6 slots
  - Scoped UV0 (UVMap):
      * Clamp / cutout slots strictly inside [0, 1]
      * Wrap slots unconfined with hero world texel density 128-512 px/m and <= 2.2:1 anisotropy
  - Optional UV1 wind-pivot / macro-AO channel without dummy LightmapUV grids under dynamic lighting
  - Linear vertex color attributes (WindWeights / WaterMask) via color_attributes
  - Outward/upward hemispherical leaf-card normals (LINT-ART-09: mean normal.z > 0.15, <= 15% < 0)
  - Bundled convex UCX_ / UCP_ collision hulls with matching mesh data-block names
  - Shared Cycles + CPU-universal OpenImageDenoise (OIDN) configuration with auto-GPU acceleration
  - Zero cameras, lights, armatures, or animations
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from functools import partial
import hashlib
import math
import re
import sys
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

_DCC_DIR = Path(__file__).resolve().parent
_GATES_DIR = _DCC_DIR.parents[1] / "quality-gates"
for _p in (_DCC_DIR, _GATES_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from dcc_common import append_three_col_ribbon_faces
from gates.art_quality_gate import (
    BARK_WRAP_SLOT_RE as _WRAP_SLOT_RE,
    FOLIAGE_CLAMP_SLOT_RE as _CLAMP_SLOT_RE,
    WRAP_TEXEL_DENSITY_MAX_PXM,
    WRAP_TEXEL_DENSITY_MIN_PXM,
    WRAP_UV_ANISOTROPY_MAX,
    triangle_uv_anisotropy,
    weighted_median,
)

CM_PER_M = 100.0
DEFAULT_WRAP_TEXEL_DENSITY_PXM = 256.0
_GPU_BACKEND_ORDER: Tuple[str, ...] = ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL")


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


def configure_cycles_oidn(
    scene: bpy.types.Scene,
    samples: int = 32,
    res_x: int = 1024,
    res_y: int = 1024,
    prefer_gpu: bool = True,
    transparent_bounces: int = 128,
) -> Tuple[str, str]:
    """Configure Cycles with CPU-universal OpenImageDenoise (OIDN) and automatic GPU acceleration.

    Returns ``(device_label, denoiser_label)`` describing the active compute and denoiser backends.
    """
    scene.render.engine = "CYCLES"
    scene.cycles.samples = max(1, int(samples))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = max(8, int(transparent_bounces))

    scene.render.resolution_x = max(16, int(res_x))
    scene.render.resolution_y = max(16, int(res_y))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Default denoiser to CPU-universal OPENIMAGEDENOISE (OIDN) per v0.1.3 Risk table & PB-04.
    scene.cycles.use_denoising = True
    denoiser_label = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        if hasattr(scene.cycles, "denoising_prefilter"):
            scene.cycles.denoising_prefilter = "ACCURATE"
    except Exception:
        denoiser_label = str(getattr(scene.cycles, "denoiser", "OPENIMAGEDENOISE"))

    device_label = "CPU"
    if prefer_gpu:
        try:
            addon = bpy.context.preferences.addons.get("cycles")
            if addon is not None:
                prefs = addon.preferences
                for backend in _GPU_BACKEND_ORDER:
                    try:
                        devices = prefs.get_devices_for_type(backend)
                    except Exception:
                        continue
                    gpu_devs = [d for d in devices if d.type != "CPU"]
                    if not gpu_devs:
                        continue
                    prefs.compute_device_type = backend
                    prefs.get_devices()
                    enabled_names: List[str] = []
                    for dev in prefs.devices:
                        use_dev = dev.type != "CPU"
                        dev.use = use_dev
                        if use_dev:
                            enabled_names.append(dev.name)
                    if enabled_names:
                        scene.cycles.device = "GPU"
                        device_label = f"GPU:{backend}({enabled_names[0]})"
                        # Keep OIDN universal; allow GPU OIDN only if explicitly supported without error.
                        if hasattr(scene.cycles, "denoising_use_gpu"):
                            scene.cycles.denoising_use_gpu = False
                        break
        except Exception:
            scene.cycles.device = "CPU"
            device_label = "CPU"
    else:
        scene.cycles.device = "CPU"

    return device_label, denoiser_label


def ensure_materials(obj: bpy.types.Object, material_names: Sequence[str]) -> List[bpy.types.Material]:
    """Assign one or more named materials to ``obj`` in exact slot order."""
    if not material_names:
        raise ValueError("material_names must contain at least one material name.")
    obj.data.materials.clear()
    mats: List[bpy.types.Material] = []
    for mat_name in material_names:
        mat = bpy.data.materials.get(mat_name)
        if mat is None:
            mat = bpy.data.materials.new(name=mat_name)
            mat.use_nodes = True
        obj.data.materials.append(mat)
        mats.append(mat)
    return mats


def ensure_single_material(obj: bpy.types.Object, mat_name: str) -> None:
    ensure_materials(obj, [mat_name])


def classify_material_slot_mode(mat_name: str, slot_idx: int, total_slots: int) -> str:
    """Classify a material slot as ``Wrap`` or ``Clamp`` matching lint_art.py / DEC-061."""
    if mat_name.endswith(('Wrap', 'WrapDry')):
        return 'Wrap'
    if mat_name.endswith(('Clamp', 'ClampDry')):
        return 'Clamp'
    if _CLAMP_SLOT_RE.search(mat_name):
        return "Clamp"
    if _WRAP_SLOT_RE.search(mat_name):
        return "Wrap"
    if total_slots == 2:
        return "Wrap" if slot_idx == 0 else "Clamp"
    return "Clamp"


def clamp_uv_layer(
    mesh: bpy.types.Mesh,
    layer_name: str,
    eps: float = 0.002,
    clamp_slots: Optional[Set[int]] = None,
) -> None:
    """Clamp UV coordinates strictly to [eps, 1-eps] on all faces or only faces in ``clamp_slots``."""
    uv_layer = mesh.uv_layers.get(layer_name)
    if uv_layer is None:
        return
    lo, hi = eps, 1.0 - eps
    if clamp_slots is None:
        for loop_uv in uv_layer.data:
            u = max(lo, min(hi, float(loop_uv.uv[0])))
            v = max(lo, min(hi, float(loop_uv.uv[1])))
            loop_uv.uv = (u, v)
        return

    for poly in mesh.polygons:
        if poly.material_index not in clamp_slots:
            continue
        for loop_idx in poly.loop_indices:
            uv = uv_layer.data[loop_idx].uv
            uv_layer.data[loop_idx].uv = (
                max(lo, min(hi, float(uv[0]))),
                max(lo, min(hi, float(uv[1]))),
            )


def build_lightmap_uv1(mesh: bpy.types.Mesh) -> None:
    """Create deterministic LightmapUV (UV1) strictly in [0.005, 0.995] (opt-in for static lighting)."""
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


def build_wind_pivot_ao_uv1(
    mesh: bpy.types.Mesh,
    face_tags: Optional[Sequence[int]] = None,
    uv1_fn: Optional[Callable[[Vector, Tuple[float, float], int], Tuple[float, float]]] = None,
    layer_name: str = "WindPivotAO",
) -> None:
    """Populate UV1 with hierarchical wind-pivot / macro-AO data (no dummy lightmap grid).

    Default encoding when ``uv1_fn`` is None:
      - U: Macro ambient-occlusion / canopy exterior exposure [0.0 = inner core/root, 1.0 = sunlit exterior tip]
      - V: Normalized vertical wind-pivot height [0.0 = ground root, 1.0 = crown apex]
    """
    uv1 = mesh.uv_layers.get(layer_name)
    if uv1 is None:
        uv1 = mesh.uv_layers.new(name=layer_name)

    verts = mesh.vertices
    if not verts:
        return

    zs = [v.co.z / CM_PER_M for v in verts]
    z_min, z_max = min(zs), max(zs)
    z_span = max(z_max - z_min, 1e-4)
    max_r = max((math.hypot(v.co.x, v.co.y) / CM_PER_M for v in verts), default=1.0)
    max_r = max(max_r, 1e-4)
    uv0_layer = mesh.uv_layers.get("UVMap")
    uv0_data = uv0_layer.data if uv0_layer is not None else None

    for p_idx, poly in enumerate(mesh.polygons):
        tag = face_tags[p_idx] if (face_tags is not None and p_idx < len(face_tags)) else int(poly.material_index)
        for loop_idx in poly.loop_indices:
            v_co_m = verts[mesh.loops[loop_idx].vertex_index].co / CM_PER_M
            uv0 = (
                (float(uv0_data[loop_idx].uv[0]), float(uv0_data[loop_idx].uv[1]))
                if uv0_data is not None
                else (0.5, 0.5)
            )
            if uv1_fn is not None:
                u1, v1 = uv1_fn(v_co_m, uv0, tag)
            else:
                h_norm = max(0.0, min(1.0, (v_co_m.z - z_min) / z_span))
                r_norm = max(0.0, min(1.0, math.hypot(v_co_m.x, v_co_m.y) / max_r))
                macro_ao = max(0.0, min(1.0, 0.25 + 0.45 * h_norm + 0.30 * r_norm))
                u1, v1 = macro_ao, h_norm
            uv1.data[loop_idx].uv = (float(u1), float(v1))


def apply_wrap_box_uvs(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    faces: Optional[Iterable[bmesh.types.BMFace]] = None,
    texel_density_pxm: float = DEFAULT_WRAP_TEXEL_DENSITY_PXM,
    texture_size_px: int = 1024,
) -> None:
    """Apply world-scale box/triplanar Wrap UVs in meters at target texel density (1.0:1 anisotropy)."""
    uv_per_m = float(texel_density_pxm) / float(max(1, texture_size_px))
    target_faces = bm.faces if faces is None else faces
    for face in target_faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_per_m, co.y * uv_per_m
            elif ax >= ay:
                u, v = co.y * uv_per_m, co.z * uv_per_m
            else:
                u, v = co.x * uv_per_m, co.z * uv_per_m
            loop[uv_layer].uv = (float(u), float(v))


def compute_wrap_uv_metrics(
    mesh: bpy.types.Mesh,
    slot_index: int = 0,
    texture_size_px: int = 1024,
) -> Tuple[float, float]:
    """Return area-weighted median ``(texel_density_pxm, uv_anisotropy_ratio)`` for a Wrap slot.

    Matches the exact Jacobian SVD metric enforced by ``tools/art/lint_art.py`` (LINT-ART-06).
    """
    uv_layer = mesh.uv_layers.get("UVMap")
    if uv_layer is None:
        return (0.0, 999.0)

    td_samples: List[Tuple[float, float]] = []
    aniso_samples: List[Tuple[float, float]] = []
    verts = mesh.vertices
    tex_sz = float(max(1, texture_size_px))

    for poly in mesh.polygons:
        if poly.material_index != slot_index or len(poly.loop_indices) != 3:
            continue
        l0, l1, l2 = poly.loop_indices
        p0 = verts[mesh.loops[l0].vertex_index].co / CM_PER_M
        p1 = verts[mesh.loops[l1].vertex_index].co / CM_PER_M
        p2 = verts[mesh.loops[l2].vertex_index].co / CM_PER_M
        e1 = p1 - p0
        e2 = p2 - p0
        area3d = 0.5 * e1.cross(e2).length
        if area3d <= 1e-6:
            continue
        uv0 = uv_layer.data[l0].uv
        uv1 = uv_layer.data[l1].uv
        uv2 = uv_layer.data[l2].uv
        du1, dv1 = float(uv1[0] - uv0[0]), float(uv1[1] - uv0[1])
        du2, dv2 = float(uv2[0] - uv0[0]), float(uv2[1] - uv0[1])
        area_uv = 0.5 * abs(du1 * dv2 - du2 * dv1)
        if area_uv <= 1e-9:
            continue

        td_pxm = math.sqrt(area_uv / area3d) * tex_sz
        td_samples.append((td_pxm, area3d))

        aniso = triangle_uv_anisotropy(
            (float(e1.x), float(e1.y), float(e1.z)),
            (float(e2.x), float(e2.y), float(e2.z)),
            du1,
            dv1,
            du2,
            dv2,
        )
        if aniso is not None:
            aniso_samples.append((aniso, area3d))

    return (weighted_median(td_samples), weighted_median(aniso_samples))


def trim_interior_cards(bm, tag_layer, name):
    """Remove whole overlapping leaf islands, never isolated triangles or bark.

    Use actual card area (masked pass workload), not card count. Prefer groups
    with crowded centres while keeping the crown envelope and tip silhouettes.
    """
    bm.faces.index_update()
    seen = set()
    cards = []
    for root in bm.faces:
        if root[tag_layer] != 1 or root.index in seen:
            continue
        pending, faces = [root], []
        while pending:
            f = pending.pop()
            if f.index in seen or f[tag_layer] != 1:
                continue
            seen.add(f.index)
            faces.append(f)
            pending.extend(n for e in f.edges for n in e.link_faces)
        center = sum((f.calc_center_median() for f in faces), Vector()) / len(faces)
        cards.append((center, sum(f.calc_area() for f in faces), faces))

    total = sum(area for _, area, _ in cards)
    origin = sum((p for p, _, _ in cards), Vector()) / len(cards)
    radius = max((p - origin).length for p, _, _ in cards)

    def crowding(card):
        p, area, _ = card
        neighbours = sum(max(0., 1. - (p-q).length_squared / (area + a)) for q, a, _ in cards)
        return neighbours * (1. - 0.85 * (p-origin).length / radius)

    removed, discard = 0., []
    for _, area, faces in sorted(cards, key=crowding, reverse=True):
        if removed + area <= 0.12 * total:
            discard.extend(faces)
            removed += area
        if removed >= 0.11 * total:
            break
    assert 0.10 <= removed / total <= 0.12, f'{name}: cannot trim whole cards within contract'
    bmesh.ops.delete(bm, geom=discard, context='FACES')
    print(f'[PE-04] {name}: interior masked area -{100 * removed / total:.2f}% ({removed:.2f}/{total:.2f} m2)')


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
    *,
    material_slots: Optional[Sequence[str]] = None,
    tag_to_slot: Optional[Dict[int, int]] = None,
    wrap_slots: Optional[Sequence[int]] = None,
    uv1_mode: str = "none",
    uv1_fn: Optional[Callable[[Vector, Tuple[float, float], int], Tuple[float, float]]] = None,
    uv1_layer_name: str = "WindPivotAO",
) -> bpy.types.Object:
    """Convert BMesh (in meters) to centimeter UE5-ready Blender mesh object.

    Backward compatible with all single-slot callers while supporting v0.1.3 multi-slot FBX export:
      - ``material_slots``: Sequence of 1..N slot material names (e.g. ``["MI_Bark_Wrap", "MI_Foliage_Clamp"]``).
        When supplied, faces map from ``RegionTag`` (via ``tag_to_slot`` or direct clamped index) to ``material_index``.
      - ``wrap_slots``: Optional indices of Wrap slots whose UV0 stays unconfined; all other slots are clamped
        to ``[0.002, 0.998]``. If omitted in multi-slot mode, auto-detected via ``classify_material_slot_mode``.
      - ``uv1_mode``: ``"none"`` (default under dynamic lighting — no dummy LightmapUV grid), ``"wind_pivot_ao"``,
        or ``"lightmap"`` (opt-in legacy static-lighting grid). Providing ``uv1_fn`` enables ``"wind_pivot_ao"``.
      - ``leaf_normal_fn``: Optional callback setting deterministic custom split normals per loop (LINT-ART-09).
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

    resolved_slots: List[str] = list(material_slots) if material_slots else [mat_name]
    n_slots = len(resolved_slots)

    # Populate mesh.materials BEFORE setting poly.material_index!
    # Calling mesh.materials.clear() AFTER assigning poly.material_index resets every polygon back to slot 0 in Blender!
    for m_name in resolved_slots:
        mat = bpy.data.materials.get(m_name)
        if mat is None:
            mat = bpy.data.materials.new(name=m_name)
            mat.use_nodes = True
        mesh.materials.append(mat)

    if n_slots > 1:
        for p_idx, poly in enumerate(mesh.polygons):
            if p_idx < len(face_tags):
                tag = face_tags[p_idx]
                if tag_to_slot is not None and tag in tag_to_slot:
                    slot = tag_to_slot[tag]
                else:
                    slot = max(0, min(n_slots - 1, tag))
                poly.material_index = slot
            else:
                poly.material_index = max(0, min(n_slots - 1, int(poly.material_index)))

    if wrap_slots is not None:
        wrap_slot_set = {int(s) for s in wrap_slots}
    elif material_slots is not None:
        wrap_slot_set = {
            idx
            for idx, mname in enumerate(resolved_slots)
            if classify_material_slot_mode(mname, idx, n_slots) == "Wrap"
        }
    else:
        wrap_slot_set = set()

    clamp_slot_set = {idx for idx in range(n_slots) if idx not in wrap_slot_set}
    if clamp_slot_set:
        clamp_uv_layer(mesh, "UVMap", clamp_slots=clamp_slot_set if wrap_slot_set else None)

    eff_uv1_mode = "wind_pivot_ao" if (uv1_fn is not None and uv1_mode == "none") else uv1_mode.lower()
    if color_attr_name == 'WindWeights' and eff_uv1_mode == 'none':
        eff_uv1_mode = 'wind_pivot_ao'
    if eff_uv1_mode == "lightmap":
        build_lightmap_uv1(mesh)
    elif eff_uv1_mode in ("wind_pivot_ao", "custom"):
        build_wind_pivot_ao_uv1(mesh, face_tags=face_tags, uv1_fn=uv1_fn, layer_name=uv1_layer_name)
    elif eff_uv1_mode != "none":
        raise ValueError(f"Unknown uv1_mode '{uv1_mode}' (expected 'none', 'wind_pivot_ao', or 'lightmap').")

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


@contextmanager
def stable_fbx_metadata():
    """Pin Blender FBX timestamp and salted object IDs for repeatable Shuangjin exports."""
    from io_scene_fbx import export_fbx_bin, fbx_utils
    header, allocate = export_fbx_bin.fbx_header_elements, fbx_utils._key_to_uuid

    def stable_id(used, key):
        if not isinstance(key, int):
            key = int.from_bytes(hashlib.sha256(str(key).encode('utf8')).digest()[:7], 'big')
        return allocate(used, key)

    try:
        fbx_utils._key_to_uuid = stable_id
        export_fbx_bin.fbx_header_elements = partial(header, time=datetime(2026, 4, 2))
        yield
    finally:
        export_fbx_bin.fbx_header_elements = header
        fbx_utils._key_to_uuid = allocate


def export_shuangjin_fbx(row, root=_DCC_DIR.parents[1]):
    """Export one catalog render node + matching hulls from a reset_scene_cm scene.

    Author positions in cm, including collision. Keep numeric XYZ unchanged:
    city_fbx on import is the sole Y reflection. Sockets are named FBX nulls.
    """
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    stem = row['variant']
    dest = root / row['mesh']
    dest.resolve().relative_to(root.resolve() / 'Staging/Meshes/Shuangjin')
    if dest.is_symlink():
        raise ValueError(f'{stem}: linked export path')
    if dest.stem != stem or abs(scene.unit_settings.scale_length-0.01) > 1e-7:
        raise ValueError(f'{stem}: expected identity cm scene and catalog path')
    render = scene.objects[stem]
    if [m.name for m in render.data.materials] != row['slots']:
        raise ValueError(f'{stem}: slot order differs from catalog')
    if row.get('fabric'):
        # Validate before publishing: Blender's FBX writer exports active
        # colours first. R=0 is the fixed edge, not a default white layer.
        colors = render.data.color_attributes.active_color
        if not colors or colors.name != 'WindWeights' or colors.domain != 'CORNER':
            raise ValueError(f'{stem}: expected active per-corner WindWeights')
        low, high = 1.0, 0.0
        for entry in colors.data:
            if not all(0 <= v <= 1 for v in entry.color):
                raise ValueError(f'{stem}: invalid motion RGBA')
            low, high = min(low,entry.color[0]), max(high,entry.color[0])
        if low != 0 or high <= 0:
            raise ValueError(f'{stem}: cloth needs anchored and free vertices')
    hulls = [obj for obj in scene.objects if obj.type == 'MESH' and obj != render]
    expected = {f"{row['collision']}_{stem}_{n+1:02}" for n in range(len(hulls))}
    if (row['collision'] == 'none') != (not hulls) or expected != {obj.name for obj in hulls}:
        raise ValueError(f'{stem}: invalid collision set')
    for obj in [render, *hulls]:
        if obj.data.name != obj.name or obj.matrix_world != Matrix.Identity(4) or obj.modifiers:
            raise ValueError(f'{obj.name}: apply transforms and modifiers; match geometry name')
    for i, axis in enumerate(zip(*render.bound_box)):
        tolerance = max(1, row['spanCm'][i]*0.01)
        if (abs(max(axis)-min(axis)-row['spanCm'][i]) > tolerance or
                abs(min(axis)-row['boundsCm'][i]) > tolerance or abs(max(axis)-row['boundsCm'][i+3]) > tolerance):
            raise ValueError(f'{stem}: axis {i} outside catalog bounds')
    if any(obj.type == 'EMPTY' for obj in scene.objects):
        raise ValueError(f'{stem}: unexpected empty in export scene')
    dest.parent.mkdir(parents=True, exist_ok=True)
    sockets = []
    try:
        for key, point in sorted(row['sockets'].items()):
            label = f'SOCKET_{stem}_{key}'
            obj = bpy.data.objects.new(label, None)
            sockets.append(obj)
            if obj.name != label:
                raise ValueError(f'{stem}: truncated or duplicate socket')
            obj.location = point
            scene.collection.objects.link(obj)
        with stable_fbx_metadata():
            result = bpy.ops.export_scene.fbx(
                filepath=str(dest), object_types={'MESH','EMPTY'}, global_scale=1.0,
                apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE',
                use_space_transform=False, axis_forward='X', axis_up='Z',
                use_triangles=True, mesh_smooth_type='FACE', colors_type='LINEAR',
                bake_anim=False, add_leaf_bones=False, embed_textures=False)
        if result != {'FINISHED'}:
            raise RuntimeError(f'{stem}: Blender FBX export failed')
    finally:
        for obj in sockets:
            bpy.data.objects.remove(obj, do_unlink=True)
    return dest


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
    *,
    world_texel_density_pxm: Optional[float] = None,
    texture_size_px: int = 1024,
    material_index: Optional[int] = None,
) -> None:
    """Add a smooth tapered branch/trunk/culm tube along a 3D polyline.

    When ``world_texel_density_pxm`` is provided (e.g. ``256.0`` for 1024 px Wrap bark),
    generates arc-length-parameterized unconfined Wrap UVs maintaining 128-512 px/m
    world texel density and <= 1.5:1 UV anisotropy (DEC-061 / LINT-ART-06).
    """
    assert len(points) == len(radii) and len(points) >= 2
    rings: List[List[bmesh.types.BMVert]] = []
    u0, u1 = u_range
    v0, v1 = v_range

    prev_t = (points[1] - points[0]).normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(prev_t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    n_vec = prev_t.cross(ref).normalized()
    b_vec = prev_t.cross(n_vec).normalized()

    cum_arc: List[float] = [0.0]
    for idx in range(1, len(points)):
        cum_arc.append(cum_arc[-1] + (points[idx] - points[idx - 1]).length)

    for idx, (pt, rad) in enumerate(zip(points, radii)):
        if idx == 0:
            tangent = (points[1] - points[0]).normalized()
        elif idx == len(points) - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[idx + 1] - points[idx - 1]).normalized()

        rot_axis = prev_t.cross(tangent)
        if rot_axis.length > 1e-6 and prev_t.length > 1e-6 and tangent.length > 1e-6:
            ang = prev_t.angle(tangent)
            rot_m = Matrix.Rotation(ang, 3, rot_axis.normalized())
            n_vec = (rot_m @ n_vec).normalized()
            b_vec = tangent.cross(n_vec).normalized()
        if tangent.length > 1e-6:
            prev_t = tangent

        ring = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            offset = (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * rad
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    use_world_wrap = world_texel_density_pxm is not None and world_texel_density_pxm > 0.0
    uv_per_m = (float(world_texel_density_pxm) / float(max(1, texture_size_px))) if use_world_wrap else 0.0
    if use_world_wrap:
        mean_r = sum(float(r) for r in radii) / float(len(radii))
        circum_uv = max(1e-4, 2.0 * math.pi * mean_r * uv_per_m)
        snapped = max(1, int(round(circum_uv)))
        # Snap to integer wrap tiles around trunk when anisotropy stays well inside <= 1.5:1
        if 0.68 <= (snapped / circum_uv) <= 1.48:
            wrap_u_span = float(snapped)
        else:
            wrap_u_span = circum_uv
    else:
        wrap_u_span = 0.0

    n_rings = len(rings)
    for r_idx in range(n_rings - 1):
        if use_world_wrap:
            v_lo = cum_arc[r_idx] * uv_per_m
            v_hi = cum_arc[r_idx + 1] * uv_per_m
        else:
            v_lo = v0 + (v1 - v0) * (r_idx / float(n_rings - 1))
            v_hi = v0 + (v1 - v0) * ((r_idx + 1) / float(n_rings - 1))
        for s in range(sides):
            s_next = (s + 1) % sides
            if use_world_wrap:
                u_lo = wrap_u_span * (s / float(sides))
                u_hi = wrap_u_span * ((s + 1) / float(sides))
            else:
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
            if material_index is not None:
                f.material_index = int(material_index)
            uvs = [(u_lo, v_lo), (u_hi, v_lo), (u_hi, v_hi), (u_lo, v_hi)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    if cap_top and len(rings[-1]) >= 3:
        top_center = bm.verts.new(points[-1])
        top_ring = rings[-1]
        cap_v = (cum_arc[-1] * uv_per_m) if use_world_wrap else v1
        cap_u = (0.5 * wrap_u_span) if use_world_wrap else (0.5 * (u0 + u1))
        for s in range(sides):
            s_next = (s + 1) % sides
            try:
                f = bm.faces.new((top_ring[s], top_ring[s_next], top_center))
            except ValueError:
                continue
            f[tag_layer] = tag_value
            if material_index is not None:
                f.material_index = int(material_index)
            # Unwrap end grain in the terminal ring frame. Reusing a single
            # longitudinal coordinate collapses the entire cap to one texel.
            for loop in f.loops:
                radial = loop.vert.co - top_center.co
                loop[uv_layer].uv = (cap_u + radial.dot(n_vec) * uv_per_m,
                                     cap_v + radial.dot(b_vec) * uv_per_m)


def add_bark_tube(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    points: Sequence[Vector],
    radii: Sequence[float],
    sides: int = 6,
    cap_top: bool = True,
    world_texel_density_pxm: float = 250.0,
    texture_size_px: int = 1024,
) -> None:
    """Convenience wrapper for Slot 0 Wrap bark tubes at standard world texel density."""
    add_tapered_tube(
        bm,
        uv_layer,
        tag_layer,
        points,
        radii,
        sides=sides,
        tag_value=0,
        cap_top=cap_top,
        world_texel_density_pxm=world_texel_density_pxm,
        texture_size_px=texture_size_px,
    )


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
