#!/usr/bin/env python3
"""Staging & Asset Pipeline Linter (LINT-ART-01 through LINT-ART-10) for The Winds of Murim (v0.1.3 ARCH-002).

Usage:
  python tools/art/lint_art.py [--spec docs/specs/v0.1.3-technical-spec.md]
                               [--paths Staging/Textures]
                               [--filter LINT-ART-01,LINT-ART-02,LINT-ART-03,LINT-ART-04]
                               [--allow-legacy-fill] [--require-imported] [--format text|json]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, gaussian_filter, laplace

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
for _p in (GATES_ROOT, REPO_ROOT / "tools", REPO_ROOT / "tools" / "art", REPO_ROOT / "tools" / "terrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from generate_home_valley import compute_steep_slope_fft_ratio  # noqa: E402
from pack_pbr_maps import compute_autocorr_and_mirror  # noqa: E402
from terrain_spline import catmull_rom_samples  # noqa: E402

from gates.art_quality_gate import (  # noqa: E402
    FBX_MAGIC,
    ArtDeliverable,
    _parse_fbx_nodes,
    _parse_max_materials,
    inspect_fbx,
    inspect_font,
    inspect_png,
    parse_art_contract,
    ue_asset_path_for,
)

REQUIRED_EXTRA_GLYPHS = (0x00B7, 0x2014, 0x00D7)  # '·', '—', '×'
COLLISION_PREFIX_RE = re.compile(r"^(UCX|UBX|UCP|USP)_", re.IGNORECASE)
SPEC_COLLISION_RE = re.compile(r"\b((?:UCX|UBX|UCP|USP)_[A-Za-z0-9_]+)\b")

TERRAIN_MASKS_V011 = (
    "T_HomeValley_Mask_Meadow.png",
    "T_HomeValley_Mask_Bench.png",
    "T_HomeValley_Mask_Rock.png",
    "T_HomeValley_Mask_Woodland.png",
    "T_HomeValley_Mask_Streambed.png",
    "T_HomeValley_Mask_ClearingTurf.png",
    "T_HomeValley_Mask_Puddle.png",
    "T_HomeValley_Mask_Flow.png",
    "T_HomeValley_Mask_Cavity.png",
    "T_HomeValley_Mask_Talus.png",
)


# v0.1.3 Phase B Quantitative Thresholds (docs/specs/v0.1.3-technical-spec.md Overview §2.1, DEC-061, DEC-062)
DIELECTRIC_P05_MIN_SRGB = 32.0
DIELECTRIC_P95_MAX_SRGB = 238.0
DIRECTIONAL_BIAS_MAX_PCT = 8.0
SEAMLESS_EDGE_RMSE_MAX = 12.0
BORDER_LAPLACIAN_RATIO_MIN = 0.65
BORDER_BAND_PX = 64
AUTOCORR_PEAK_MAX = 0.42
MIRROR_CORR_MAX = 0.45
CLAMP_UV0_MIN = -0.005
CLAMP_UV0_MAX = 1.005
WRAP_TEXEL_DENSITY_MIN_PXM = 128.0
WRAP_TEXEL_DENSITY_MAX_PXM = 512.0
WRAP_UV_ANISOTROPY_MAX = 2.2
BOTANICAL_SKY_GAP_MIN_PCT = 8.0
BOTANICAL_FILL_WINDOWS: Dict[str, Tuple[float, float]] = {
    "pine": (28.0, 48.0),
    "bamboo": (22.0, 42.0),
    "deciduous": (26.0, 46.0),
    "willow": (26.0, 46.0),
}
LEGACY_BOTANICAL_FILL_WINDOW: Tuple[float, float] = (22.0, 70.0)
WRAP_MATERIAL_NAME_RE = re.compile(
    r"(?:bark|wrap|tile|timber|plaster|wall|roof|brick|floor|wood|trim|stone_tile)",
    re.IGNORECASE,
)
CLAMP_MATERIAL_NAME_RE = re.compile(
    r"(?:foliage|leaf|needle|frond|clamp|atlas|cutout|card|sprite|decal|blossom)",
    re.IGNORECASE,
)
MACRO_WORLD_MESH_RE = re.compile(
    r"(?:SM_HorizonRidgeRing|SM_RidgeCloudBank|SM_StreamRibbon|SM_NaturalPool)",
    re.IGNORECASE,
)


def is_botanical_mesh(rel_path: str) -> bool:
    """Return True for all botanical FBXs governed by LINT-ART-07 & LINT-ART-09."""
    if "Staging/Meshes/Foliage/" in rel_path:
        return True
    if rel_path.endswith("Staging/Meshes/Debris/SM_Debris_Fern_01.fbx"):
        return True
    if "Staging/Meshes/Aquatic/SM_Aquatic_" in rel_path:
        return True
    return False


def is_ground_height_albedo(d: ArtDeliverable) -> bool:
    """Return True for Ground _D.png textures contracted to store linear height in Alpha."""
    return (
        d.kind == "texture"
        and d.texture_rule is not None
        and d.texture_rule.channels == "RGBA"
        and d.rel_path.startswith("Staging/Textures/Ground/")
        and d.filename.endswith("_D.png")
    )


def validate_ground_height_alpha(fp: Path, rel_path: str) -> Optional[str]:
    """Verify a Ground _D.png has an 8-bit RGBA non-flat linear height Alpha channel."""
    with Image.open(fp) as im_g:
        if im_g.mode != "RGBA":
            return f"{rel_path}: Expected 8-bit RGBA for Ground height-blend albedo, got mode {im_g.mode}."
        alpha = np.asarray(im_g.getchannel("A"), dtype=np.float32)
    a_min = float(alpha.min())
    a_max = float(alpha.max())
    a_span = a_max - a_min
    a_std = float(alpha.std())
    if a_span < 16.0 or a_std < 5.0:
        return (
            f"{rel_path}: Ground _D.A height channel is flat/degenerate "
            f"(min={a_min:.0f}, max={a_max:.0f}, span={a_span:.1f}, std={a_std:.2f}; require span>=16, std>=5)."
        )
    return None


@dataclass
class LintCheckResult:
    check_id: str
    title: str
    status: str  # PASS | FAIL | SKIP
    summary: str
    errors: List[str] = field(default_factory=list)


@dataclass
class FbxExtendedInfo:
    version: int = 0
    unit_scale_factor: float = 1.0
    uv_layer_count: int = 0
    uv_layers_bounds: List[Tuple[float, float, float, float]] = field(default_factory=list)
    uv0_per_corner: List[Tuple[float, float]] = field(default_factory=list)
    collision_hulls: Dict[str, Tuple[List[Tuple[float, float, float]], List[Tuple[int, ...]]]] = field(
        default_factory=dict
    )
    color_layers: Dict[str, List[Tuple[float, float, float, float]]] = field(default_factory=dict)
    normals_per_corner: List[Tuple[float, float, float]] = field(default_factory=list)
    render_verts_m: List[Tuple[float, float, float]] = field(default_factory=list)
    render_polys: List[Tuple[int, ...]] = field(default_factory=list)
    render_poly_indices: List[int] = field(default_factory=list)
    material_names: List[str] = field(default_factory=list)
    poly_material_indices: List[int] = field(default_factory=list)


def inspect_fbx_extended(path: Path) -> FbxExtendedInfo:
    """Parse binary FBX for UV0/UV1, material slots, WindWeights, corner normals, and UCX_/UCP_ hulls."""
    ext = FbxExtendedInfo()
    data = path.read_bytes()
    if len(data) < 27 or data[:23] != FBX_MAGIC:
        return ext
    version = struct.unpack_from("<I", data, 23)[0]
    ext.version = version
    top_nodes = _parse_fbx_nodes(data, 27, len(data), version)

    for node in top_nodes:
        if node.name == "GlobalSettings":
            for child in node.children:
                if child.name == "Properties70":
                    for pnode in child.children:
                        if pnode.name == "P" and len(pnode.props) >= 5 and str(pnode.props[0]) == "UnitScaleFactor":
                            try:
                                ext.unit_scale_factor = float(pnode.props[4])
                            except (TypeError, ValueError):
                                ext.unit_scale_factor = 0.0

    scale_to_m = ext.unit_scale_factor / 100.0 if ext.unit_scale_factor > 0 else 1.0

    for node in top_nodes:
        if node.name != "Objects":
            continue
        for obj in node.children:
            if obj.name == "Material":
                mat_name = next((p for p in obj.props if isinstance(p, str) and p != "Material"), "")
                ext.material_names.append(mat_name.split("\x00", 1)[0].strip())
                continue
            if obj.name != "Geometry" or not any(isinstance(p, str) and "Mesh" in p for p in obj.props):
                continue
            geom_name = next((p for p in obj.props if isinstance(p, str) and p != "Mesh"), "")
            geom_base = geom_name.split("\x00", 1)[0].strip()

            verts: List[Tuple[float, float, float]] = []
            polys: List[Tuple[int, ...]] = []
            raw_poly_idx: List[int] = []
            for sub in obj.children:
                if sub.name == "Vertices" and sub.props and isinstance(sub.props[0], list):
                    rv = sub.props[0]
                    for i in range(0, len(rv) - 2, 3):
                        verts.append((float(rv[i]) * scale_to_m, float(rv[i + 1]) * scale_to_m, float(rv[i + 2]) * scale_to_m))
                elif sub.name == "PolygonVertexIndex" and sub.props and isinstance(sub.props[0], list):
                    cur: List[int] = []
                    for idx_val in sub.props[0]:
                        iv = int(idx_val)
                        if iv < 0:
                            real_i = ~iv
                            cur.append(real_i)
                            raw_poly_idx.append(real_i)
                            polys.append(tuple(cur))
                            cur = []
                        else:
                            cur.append(iv)
                            raw_poly_idx.append(iv)

            if COLLISION_PREFIX_RE.match(geom_base):
                hull_key = re.sub(r"\.\d{3}$", "", geom_base)
                ext.collision_hulls[hull_key] = (verts, polys)
                continue

            ext.render_verts_m = verts
            ext.render_polys = polys
            ext.render_poly_indices = raw_poly_idx

            uv0_layer_assigned = False
            for sub in obj.children:
                if sub.name == "LayerElementUV":
                    raw_uv: List[float] = []
                    uv_idx: Optional[List[int]] = None
                    uv_mapping = ""
                    for c in sub.children:
                        if c.name == "UV" and c.props and isinstance(c.props[0], list) and len(c.props[0]) >= 2:
                            raw_uv = [float(v) for v in c.props[0]]
                        elif c.name == "UVIndex" and c.props and isinstance(c.props[0], list):
                            uv_idx = [int(v) for v in c.props[0]]
                        elif c.name == "MappingInformationType" and c.props:
                            uv_mapping = str(c.props[0]).split("\x00", 1)[0].strip()
                    if raw_uv:
                        layer_idx = int(sub.props[0]) if (sub.props and isinstance(sub.props[0], int)) else ext.uv_layer_count
                        ext.uv_layer_count += 1
                        us = [raw_uv[i] for i in range(0, len(raw_uv) - 1, 2)]
                        vs = [raw_uv[i + 1] for i in range(0, len(raw_uv) - 1, 2)]
                        ext.uv_layers_bounds.append((min(us), max(us), min(vs), max(vs)))
                        if layer_idx == 0 or (not uv0_layer_assigned and ext.uv_layer_count == 1):
                            pairs = [(raw_uv[i], raw_uv[i + 1]) for i in range(0, len(raw_uv) - 1, 2)]
                            if uv_mapping == "ByVertice" and raw_poly_idx:
                                mapped_uv = [pairs[ui] for ui in uv_idx if 0 <= ui < len(pairs)] if uv_idx is not None else pairs
                                ext.uv0_per_corner = [
                                    mapped_uv[vi] if 0 <= vi < len(mapped_uv) else (0.0, 0.0) for vi in raw_poly_idx
                                ]
                            elif uv_idx is not None:
                                ext.uv0_per_corner = [pairs[ui] for ui in uv_idx if 0 <= ui < len(pairs)]
                            else:
                                ext.uv0_per_corner = pairs
                            if layer_idx == 0:
                                uv0_layer_assigned = True
                elif sub.name == "LayerElementMaterial":
                    mat_map_type = ""
                    raw_mat_ids: List[int] = []
                    for c in sub.children:
                        if c.name == "MappingInformationType" and c.props:
                            mat_map_type = str(c.props[0]).split("\x00", 1)[0].strip()
                        elif c.name == "Materials" and c.props and isinstance(c.props[0], list):
                            raw_mat_ids = [int(v) for v in c.props[0]]
                    if raw_mat_ids and polys:
                        if mat_map_type == "AllSame" or len(raw_mat_ids) == 1:
                            ext.poly_material_indices = [raw_mat_ids[0]] * len(polys)
                        else:
                            ext.poly_material_indices = raw_mat_ids[: len(polys)]
                elif sub.name == "LayerElementNormal":
                    mapping_type = ""
                    raw_norms: List[float] = []
                    norm_idx: Optional[List[int]] = None
                    for c in sub.children:
                        if c.name == "MappingInformationType" and c.props:
                            mapping_type = str(c.props[0]).split("\x00", 1)[0].strip()
                        elif c.name == "Normals" and c.props and isinstance(c.props[0], list):
                            raw_norms = [float(v) for v in c.props[0]]
                        elif c.name == "NormalsIndex" and c.props and isinstance(c.props[0], list):
                            norm_idx = [int(v) for v in c.props[0]]
                    if raw_norms:
                        ntuples = [
                            (raw_norms[i], raw_norms[i + 1], raw_norms[i + 2])
                            for i in range(0, len(raw_norms) - 2, 3)
                        ]
                        if norm_idx is not None:
                            mapped = [ntuples[ni] for ni in norm_idx if 0 <= ni < len(ntuples)]
                        else:
                            mapped = ntuples
                        if mapping_type == "ByVertice" and raw_poly_idx:
                            ext.normals_per_corner = [
                                mapped[vi] if 0 <= vi < len(mapped) else (0.0, 0.0, 1.0) for vi in raw_poly_idx
                            ]
                        elif mapping_type == "ByPolygon" and polys:
                            expanded_n: List[Tuple[float, float, float]] = []
                            for pi, poly in enumerate(polys):
                                nval = mapped[pi] if pi < len(mapped) else (0.0, 0.0, 1.0)
                                expanded_n.extend([nval] * len(poly))
                            ext.normals_per_corner = expanded_n
                        else:
                            ext.normals_per_corner = mapped
                elif sub.name == "LayerElementColor":
                    layer_name = ""
                    mapping_type = ""
                    raw_colors: List[float] = []
                    color_idx: Optional[List[int]] = None
                    for c in sub.children:
                        if c.name == "Name" and c.props:
                            layer_name = str(c.props[0]).split("\x00", 1)[0].strip()
                        elif c.name == "MappingInformationType" and c.props:
                            mapping_type = str(c.props[0]).split("\x00", 1)[0].strip()
                        elif c.name == "Colors" and c.props and isinstance(c.props[0], list):
                            raw_colors = [float(v) for v in c.props[0]]
                        elif c.name == "ColorIndex" and c.props and isinstance(c.props[0], list):
                            color_idx = [int(v) for v in c.props[0]]
                    if raw_colors:
                        tuples = [
                            (raw_colors[i], raw_colors[i + 1], raw_colors[i + 2], raw_colors[i + 3])
                            for i in range(0, len(raw_colors) - 3, 4)
                        ]
                        if color_idx is not None:
                            expanded = [tuples[ci] for ci in color_idx if 0 <= ci < len(tuples)]
                        else:
                            expanded = tuples
                        if mapping_type == "ByVertice" and raw_poly_idx:
                            expanded = [
                                expanded[vi] if 0 <= vi < len(expanded) else (0.0, 0.0, 0.0, 1.0)
                                for vi in raw_poly_idx
                            ]
                        ext.color_layers[layer_name or "Color"] = expanded
    return ext


def is_hull_closed_and_convex(
    verts: List[Tuple[float, float, float]],
    polys: List[Tuple[int, ...]],
) -> Tuple[bool, str]:
    if len(verts) < 4 or len(polys) < 4:
        return False, f"degenerate hull ({len(verts)} verts, {len(polys)} polys)"

    edge_counts: Dict[Tuple[int, int], int] = {}
    for poly in polys:
        m = len(poly)
        for i in range(m):
            a, b = poly[i], poly[(i + 1) % m]
            key = (a, b) if a < b else (b, a)
            edge_counts[key] = edge_counts.get(key, 0) + 1
    open_edges = sum(1 for c in edge_counts.values() if c < 2)
    if open_edges > 0:
        return False, f"hull is not closed ({open_edges} boundary edge(s))"

    pts = np.asarray(verts, dtype=np.float64)
    center = pts.mean(axis=0)
    span = max(float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0))), 1e-4)
    tol = span * 0.02 + 1e-3

    for poly in polys:
        if len(poly) < 3:
            continue
        p0, p1, p2 = pts[poly[0]], pts[poly[1]], pts[poly[2]]
        normal = np.cross(p1 - p0, p2 - p0)
        nlen = float(np.linalg.norm(normal))
        if nlen < 1e-9:
            continue
        normal /= nlen
        if float(np.dot(normal, p0 - center)) < 0.0:
            normal = -normal
        signed = np.dot(pts - p0, normal)
        if float(signed.max()) > tol:
            return False, f"hull fails convexity (max plane protrusion {float(signed.max()):.4f} m)"

    return True, "ok"


def parse_expected_collisions(spec_text: str) -> Dict[str, List[str]]:
    """Map staged FBX rel_path -> list of contracted UCX_/UCP_ hull names."""
    mapping: Dict[str, List[str]] = {}
    for line in spec_text.splitlines():
        if ".fbx`" not in line.lower():
            continue
        m_fbx = re.search(r"`([^`]+?\.fbx)`", line, re.IGNORECASE)
        if not m_fbx:
            continue
        rel = m_fbx.group(1).strip()
        hulls = SPEC_COLLISION_RE.findall(line)
        if hulls:
            mapping[rel] = hulls
    return mapping


def parse_expected_rock_embeds(spec_text: str) -> Dict[str, float]:
    """Extract per-row below-origin embed depth in meters for ART-007 rocks."""
    embeds: Dict[str, float] = {}
    for line in spec_text.splitlines():
        if ".fbx`" not in line.lower():
            continue
        m_fbx = re.search(r"`([^`]+?\.fbx)`", line, re.IGNORECASE)
        m_emb = re.search(r"`?(\d+(?:\.\d+)?)\s*m`?\s+below\s+origin", line, re.IGNORECASE)
        if m_fbx and m_emb:
            embeds[m_fbx.group(1).strip()] = float(m_emb.group(1))
    return embeds


def parse_spec_model_rows(spec_text: str) -> Dict[str, str]:
    """Map staged FBX rel_path -> full spec table row text for per-row rule extraction."""
    rows: Dict[str, str] = {}
    for line in spec_text.splitlines():
        if ".fbx`" not in line.lower():
            continue
        m_fbx = re.search(r"`([^`]+?\.fbx)`", line, re.IGNORECASE)
        if m_fbx:
            rows[m_fbx.group(1).strip()] = line
    return rows


def parse_expected_max_materials(spec_text: str) -> Dict[str, int]:
    """Extract per-row max_materials caps from spec model rows (DEC-061)."""
    caps: Dict[str, int] = {}
    for rel, line in parse_spec_model_rows(spec_text).items():
        parsed = _parse_max_materials(line)
        if parsed is not None:
            caps[rel] = parsed
    return caps


def resolve_max_materials(d: ArtDeliverable, row_max_map: Dict[str, int]) -> int:
    """Resolve effective max_materials for an FBX deliverable (row -> ModelRule -> category default)."""
    if d.rel_path in row_max_map:
        return row_max_map[d.rel_path]
    if d.model_rule is not None:
        rule_max = getattr(d.model_rule, "max_materials", None)
        if isinstance(rule_max, int) and rule_max >= 1:
            return rule_max
    low = d.rel_path.lower()
    if any(tok in low for tok in ("/architecture/", "sm_arch_", "sm_building_", "sm_pavilion_", "sm_roof_", "sm_wall_", "sm_gate_")):
        return 6
    if any(tok in low for tok in ("sm_tree_", "sm_bamboo_")) or d.art_id in ("ART-003", "ART-004", "ART-005", "ART-016"):
        return 2
    return 1


def is_dielectric_world_albedo(d: ArtDeliverable) -> bool:
    """Return True for dielectric World BaseColor *_D.png textures governed by LINT-ART-03 delighting rules."""
    if d.kind != "texture" or d.texture_rule is None:
        return False
    if not d.filename.endswith("_D.png"):
        return False
    if d.rel_path.startswith(("Staging/UI/", "Staging/Textures/VFX/")):
        return False
    tex_group = str(d.texture_rule.import_settings.get("texture_group", "World")).lower()
    if tex_group in ("ui", "effects", "colorlookuptable"):
        return False
    return True


def is_botanical_lamina_orm(d: ArtDeliverable) -> bool:
    """Return True for botanical cutout _ORM textures encoding leaf-lamina transmission in channel B."""
    if d.kind != "texture" or not d.filename.endswith("_ORM.png"):
        return False
    stem = Path(d.filename).stem
    return stem in (
        "T_Leaf_Deciduous_ORM",
        "T_Leaf_Pine_ORM",
        "T_Bamboo_CulmLeaf_ORM",
        "T_Leaf_Willow_ORM",
        "T_Groundcover_Atlas_ORM",
        "T_Wildflower_Atlas_ORM",
        "T_Aquatic_Flora_ORM",
        "T_Woodland_Debris_ORM",
    )


def check_dielectric_albedo_array(
    arr: np.ndarray,
    rel_path: str,
    *,
    seamless_wrap: bool,
    height_in_alpha: bool = False,
) -> Tuple[List[str], Dict[str, float]]:
    """LINT-ART-03: verify dielectric sRGB p05 >= 32, p95 <= 238, and <= 8% top-vs-bottom bias on Wrap tiles."""
    errs: List[str] = []
    if arr.ndim != 3 or arr.shape[2] < 3:
        return [f"{rel_path}: Expected 3- or 4-channel RGB/RGBA albedo, got shape {arr.shape}."], {}

    rgb = arr[..., :3].astype(np.float32)
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    if arr.shape[2] == 4 and not height_in_alpha:
        opaque = arr[..., 3] >= 128
        op_lum = lum[opaque] if np.any(opaque) else lum.ravel()
    else:
        op_lum = lum.ravel()

    p05 = float(np.percentile(op_lum, 5.0))
    p50 = float(np.percentile(op_lum, 50.0))
    p95 = float(np.percentile(op_lum, 95.0))
    h = lum.shape[0]
    top_m = float(lum[: h // 2, :].mean())
    bot_m = float(lum[h // 2 :, :].mean())
    tb_bias = abs(top_m - bot_m) / max(0.5 * (top_m + bot_m), 1.0) * 100.0

    if p05 < DIELECTRIC_P05_MIN_SRGB:
        errs.append(
            f"{rel_path}: Dielectric BaseColor p05={p05:.1f} sRGB < {DIELECTRIC_P05_MIN_SRGB:.0f} "
            "(baked dark crevice shadows must be delighted into _ORM.R)."
        )
    if p95 > DIELECTRIC_P95_MAX_SRGB:
        errs.append(
            f"{rel_path}: Dielectric BaseColor p95={p95:.1f} sRGB > {DIELECTRIC_P95_MAX_SRGB:.0f} "
            "(diffuse highlight exceeds physically-based dielectric ceiling)."
        )
    if seamless_wrap and tb_bias > DIRECTIONAL_BIAS_MAX_PCT:
        errs.append(
            f"{rel_path}: Seamless Wrap top-vs-bottom directional luminance bias {tb_bias:.2f}% > {DIRECTIONAL_BIAS_MAX_PCT:.1f}%."
        )

    return errs, {"p05": p05, "p50": p50, "p95": p95, "tb_bias_pct": tb_bias}


def check_normal_map_array(arr: np.ndarray, rel_path: str) -> List[str]:
    """LINT-ART-03: verify DirectX (-Y) tangent-space normal map mean B >= 0.70 and unit-length vectors."""
    errs: List[str] = []
    if arr.ndim != 3 or arr.shape[2] < 3:
        return [f"{rel_path}: Expected 3-channel RGB normal map, got shape {arr.shape}."]
    b_mean_norm = float(arr[:, :, 2].mean()) / 255.0
    if b_mean_norm < 0.70:
        errs.append(f"{rel_path}: Normal map blue mean {b_mean_norm:.3f} < 0.700 (invalid tangent space).")
    vec = (arr[:, :, :3].astype(np.float32) / 255.0) * 2.0 - 1.0
    lengths = np.sqrt(np.sum(vec * vec, axis=-1))
    mean_len_err = float(np.mean(np.abs(lengths - 1.0)))
    if mean_len_err > 0.10:
        errs.append(f"{rel_path}: Normal map vectors are not unit-length (mean |len-1| = {mean_len_err:.3f} > 0.10).")
    return errs


def check_seamless_tile_quality(
    arr_raw: np.ndarray,
    rel_path: str,
    *,
    seamless_4way: bool = True,
    is_normal_map: bool = False,
) -> Tuple[List[str], Dict[str, float]]:
    """LINT-ART-04: verify edge RMSE <= 12.0, 64px border Laplacian >= 0.65x, autocorr <= 0.42, mirror <= 0.45."""
    errs: List[str] = []
    arr_rgb = arr_raw[..., :3] if arr_raw.ndim == 3 else arr_raw
    has_alpha = arr_raw.ndim == 3 and arr_raw.shape[2] == 4

    def _rmse(a: np.ndarray, b: np.ndarray) -> float:
        d = a.astype(np.float32) - b.astype(np.float32)
        return float(np.sqrt(np.mean(d * d)))

    lr_rmse = _rmse(arr_rgb[:, 0], arr_rgb[:, -1])
    lr_a = _rmse(arr_raw[:, 0, 3], arr_raw[:, -1, 3]) if has_alpha else 0.0
    metrics: Dict[str, float] = {"lr_rmse": lr_rmse}

    if not seamless_4way:
        if lr_rmse > SEAMLESS_EDGE_RMSE_MAX:
            errs.append(f"{rel_path}: Seamless left-right edge RMSE {lr_rmse:.2f} > {SEAMLESS_EDGE_RMSE_MAX:.1f}.")
        if has_alpha and lr_a > SEAMLESS_EDGE_RMSE_MAX:
            errs.append(f"{rel_path}: Seamless left-right alpha edge RMSE {lr_a:.2f} > {SEAMLESS_EDGE_RMSE_MAX:.1f}.")
        return errs, metrics

    tb_rmse = _rmse(arr_rgb[0, :], arr_rgb[-1, :])
    tb_a = _rmse(arr_raw[0, :, 3], arr_raw[-1, :, 3]) if has_alpha else 0.0
    metrics["tb_rmse"] = tb_rmse

    if lr_rmse > SEAMLESS_EDGE_RMSE_MAX or tb_rmse > SEAMLESS_EDGE_RMSE_MAX:
        errs.append(
            f"{rel_path}: Seamless edge RMSE exceeds {SEAMLESS_EDGE_RMSE_MAX:.1f} "
            f"(LR={lr_rmse:.2f}, TB={tb_rmse:.2f})."
        )
    if has_alpha and (lr_a > SEAMLESS_EDGE_RMSE_MAX or tb_a > SEAMLESS_EDGE_RMSE_MAX):
        errs.append(
            f"{rel_path}: Seamless alpha edge RMSE exceeds {SEAMLESS_EDGE_RMSE_MAX:.1f} "
            f"(LR_A={lr_a:.2f}, TB_A={tb_a:.2f})."
        )

    # Scalar signal for Laplacian sharpness, 2D autocorrelation & mirror symmetry
    if arr_raw.ndim == 3:
        if is_normal_map:
            # Combine tangent X/Y channels so normal-map border blur & repeats are measured accurately
            sig = 0.5 * arr_rgb[..., 0].astype(np.float32) + 0.5 * arr_rgb[..., 1].astype(np.float32)
        else:
            sig = (
                0.2126 * arr_rgb[..., 0].astype(np.float32)
                + 0.7152 * arr_rgb[..., 1].astype(np.float32)
                + 0.0722 * arr_rgb[..., 2].astype(np.float32)
            )
    else:
        sig = arr_raw.astype(np.float32)

    h, w = sig.shape
    band = min(BORDER_BAND_PX, h // 4, w // 4)
    if band >= 8 and h > 2 * band and w > 2 * band:
        lap = laplace(sig)
        var_i = float(np.var(lap[band:-band, band:-band]))
        border_vals = np.concatenate(
            [
                lap[:band, :].ravel(),
                lap[-band:, :].ravel(),
                lap[band:-band, :band].ravel(),
                lap[band:-band, -band:].ravel(),
            ]
        )
        var_b = float(np.var(border_vals))
        lap_ratio = var_b / max(var_i, 1e-6)
        metrics["lap_ratio"] = lap_ratio
        if var_i > 1e-3 and lap_ratio < BORDER_LAPLACIAN_RATIO_MIN:
            errs.append(
                f"{rel_path}: {band}px border-band Laplacian variance ratio {lap_ratio:.2f}x < "
                f"{BORDER_LAPLACIAN_RATIO_MIN:.2f}x interior (blurry cross-fade seam detected)."
            )

    # 2D normalized cross-correlation (off-origin >= 12.5% shift) & mirror-symmetry correlation
    ac_peak, mirror_corr = compute_autocorr_and_mirror(sig)
    if ac_peak > 0.0 or mirror_corr > 0.0:
        metrics["ac_peak"] = ac_peak
        metrics["mirror_corr"] = mirror_corr
        if ac_peak > AUTOCORR_PEAK_MAX:
            errs.append(
                f"{rel_path}: Off-origin 2D normalized cross-correlation peak {ac_peak:.2f} > "
                f"{AUTOCORR_PEAK_MAX:.2f} (internal tile repeat detected)."
            )
        if mirror_corr > MIRROR_CORR_MAX:
            errs.append(
                f"{rel_path}: Mirror-symmetry correlation {mirror_corr:.2f} > "
                f"{MIRROR_CORR_MAX:.2f} (Rorschach mirrored seam detected)."
            )

    return errs, metrics


def _compute_region_sky_gap_pct(opaque_region: np.ndarray) -> float:
    """Measure internal negative-space sky-gap aperture % inside a closed foliage silhouette."""
    if not np.any(opaque_region):
        return 0.0
    closed = binary_closing(opaque_region, iterations=12)
    closed_area = int(closed.sum())
    if closed_area <= 0:
        return 0.0
    gaps = int((closed & ~opaque_region).sum())
    return float(gaps) / float(closed_area) * 100.0


def check_botanical_fill_array(
    arr_rgba: np.ndarray,
    species: str,
    rel_path: str = "",
    *,
    allow_legacy_fill: bool = False,
) -> Tuple[List[str], str]:
    """LINT-ART-04: validate species airy botanical fill window & >= 8% internal sky-gap aperture."""
    errs: List[str] = []
    if arr_rgba.ndim != 3 or arr_rgba.shape[2] != 4:
        return [f"{rel_path}: Expected RGBA botanical cutout, got shape {arr_rgba.shape}."], ""

    alpha = arr_rgba[:, :, 3] >= 128
    h, w = alpha.shape
    sp_key = species.lower()
    if sp_key not in BOTANICAL_FILL_WINDOWS:
        raise ValueError(f"Unknown botanical species '{species}' (expected one of {sorted(BOTANICAL_FILL_WINDOWS)}).")

    lo_fill, hi_fill = LEGACY_BOTANICAL_FILL_WINDOW if allow_legacy_fill else BOTANICAL_FILL_WINDOWS[sp_key]
    regions: List[Tuple[str, np.ndarray]] = []
    if sp_key == "bamboo":
        u_start = int(round(w * 0.25))
        culm_fill = float(alpha[:, :u_start].mean() * 100.0)
        if culm_fill < 99.0:
            errs.append(f"{rel_path}: Bamboo culm strip opaque fill {culm_fill:.1f}% < 99.0%.")
        bands = [
            ("S1", alpha[: int(round(h * 0.34)), u_start:]),
            ("S2", alpha[int(round(h * 0.34)) : int(round(h * 0.67)), u_start:]),
            ("S3", alpha[int(round(h * 0.67)) :, u_start:]),
        ]
        regions.extend(bands)
    elif sp_key == "willow":
        sw = w // 4
        regions.extend([(f"Strip{i + 1}", alpha[:, i * sw : (i + 1) * sw]) for i in range(4)])
    else:
        qh, qw = h // 2, w // 2
        regions.extend(
            [
                ("TL", alpha[:qh, :qw]),
                ("TR", alpha[:qh, qw:]),
                ("BL", alpha[qh:, :qw]),
                ("BR", alpha[qh:, qw:]),
            ]
        )

    fills: List[float] = []
    gaps: List[float] = []
    for rname, reg in regions:
        fill_pct = float(reg.mean() * 100.0)
        gap_pct = _compute_region_sky_gap_pct(reg)
        fills.append(fill_pct)
        gaps.append(gap_pct)
        if fill_pct < lo_fill or fill_pct > hi_fill:
            mode_tag = "legacy" if allow_legacy_fill else "airy"
            errs.append(
                f"{rel_path} [{rname}]: {sp_key} opaque fill {fill_pct:.1f}% outside "
                f"{mode_tag} window [{lo_fill:.0f}%, {hi_fill:.0f}%]."
            )
        if not allow_legacy_fill and gap_pct < BOTANICAL_SKY_GAP_MIN_PCT:
            errs.append(
                f"{rel_path} [{rname}]: {sp_key} internal sky-gap aperture {gap_pct:.1f}% < "
                f"{BOTANICAL_SKY_GAP_MIN_PCT:.0f}% minimum."
            )

    tag = Path(rel_path).name if rel_path else sp_key
    note = f"{tag} fill=[{min(fills):.1f}..{max(fills):.1f}%] sky_gap=[{min(gaps):.1f}..{max(gaps):.1f}%]"
    if allow_legacy_fill:
        note += " (legacy-grandfathered)"
    return errs, note


def classify_fbx_material_slots(
    ext: FbxExtendedInfo,
    rel_path: str,
    spec_row_text: str = "",
) -> Dict[int, str]:
    """Classify each FBX material slot index as 'Wrap' or 'Clamp' per DEC-061."""
    slot_count = max(len(ext.material_names), (max(ext.poly_material_indices) + 1) if ext.poly_material_indices else 1)
    is_tree = any(tok in rel_path.lower() for tok in ("sm_tree_", "sm_bamboo_"))
    row_allows_wrap = bool(re.search(r"\bwrap\b", spec_row_text, re.IGNORECASE))

    modes: Dict[int, str] = {}
    for idx in range(slot_count):
        mname = ext.material_names[idx] if idx < len(ext.material_names) else ""
        if CLAMP_MATERIAL_NAME_RE.search(mname):
            modes[idx] = "Clamp"
        elif WRAP_MATERIAL_NAME_RE.search(mname):
            modes[idx] = "Wrap"
        elif is_tree and slot_count >= 2:
            modes[idx] = "Wrap" if idx == 0 else "Clamp"
        elif row_allows_wrap and slot_count == 1:
            modes[idx] = "Wrap"
        else:
            modes[idx] = "Clamp"
    return modes


def validate_fbx_slot_uvs(
    ext: FbxExtendedInfo,
    rel_path: str,
    spec_row_text: str = "",
    texture_size_px: Optional[int] = None,
) -> List[str]:
    """LINT-ART-06: enforce Clamp UV0 in [-0.005, 1.005] and Wrap hero world texel density (128-512 px/m, <= 2.2:1)."""
    errs: List[str] = []
    if not ext.uv0_per_corner or not ext.render_polys:
        return [f"{rel_path}: Missing UV0 coordinates or polygon topology for LINT-ART-06 UV check."]

    slot_modes = classify_fbx_material_slots(ext, rel_path, spec_row_text=spec_row_text)
    verts = ext.render_verts_m
    uvs = ext.uv0_per_corner
    poly_mats = ext.poly_material_indices if len(ext.poly_material_indices) == len(ext.render_polys) else [0] * len(ext.render_polys)
    is_macro_world = bool(MACRO_WORLD_MESH_RE.search(rel_path))

    clamp_oob_by_slot: Dict[int, Tuple[float, float, float, float]] = {}
    wrap_td_samples: Dict[int, List[Tuple[float, float]]] = {}
    wrap_aniso_samples: Dict[int, List[Tuple[float, float]]] = {}

    cursor = 0
    for poly_idx, poly in enumerate(ext.render_polys):
        plen = len(poly)
        if cursor + plen > len(uvs):
            break
        slot = poly_mats[poly_idx]
        mode = slot_modes.get(slot, "Clamp")
        tri_uvs = uvs[cursor : cursor + plen]
        cursor += plen

        if mode == "Clamp":
            us = [uv[0] for uv in tri_uvs]
            vs = [uv[1] for uv in tri_uvs]
            u_lo, u_hi, v_lo, v_hi = min(us), max(us), min(vs), max(vs)
            if u_lo < CLAMP_UV0_MIN or v_lo < CLAMP_UV0_MIN or u_hi > CLAMP_UV0_MAX or v_hi > CLAMP_UV0_MAX:
                prev = clamp_oob_by_slot.get(slot)
                if prev is None:
                    clamp_oob_by_slot[slot] = (u_lo, u_hi, v_lo, v_hi)
                else:
                    clamp_oob_by_slot[slot] = (min(prev[0], u_lo), max(prev[1], u_hi), min(prev[2], v_lo), max(prev[3], v_hi))
        elif mode == "Wrap" and not is_macro_world and plen == 3 and verts:
            p0, p1, p2 = verts[poly[0]], verts[poly[1]], verts[poly[2]]
            e1x, e1y, e1z = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            e2x, e2y, e2z = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            cx = e1y * e2z - e1z * e2y
            cy = e1z * e2x - e1x * e2z
            cz = e1x * e2y - e1y * e2x
            area3d = 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)
            if area3d <= 1e-6:
                continue
            u0, v0 = tri_uvs[0]
            u1, v1 = tri_uvs[1]
            u2, v2 = tri_uvs[2]
            du1, dv1 = u1 - u0, v1 - v0
            du2, dv2 = u2 - u0, v2 - v0
            area_uv = 0.5 * abs(du1 * dv2 - du2 * dv1)
            if area_uv <= 1e-9:
                continue

            mname = ext.material_names[slot] if slot < len(ext.material_names) else ""
            if texture_size_px is not None:
                tex_sz = float(texture_size_px)
            elif "bark" in mname.lower() or "sm_tree_" in rel_path.lower():
                tex_sz = 1024.0
            else:
                tex_sz = 2048.0
            td_pxm = math.sqrt(area_uv / area3d) * tex_sz
            wrap_td_samples.setdefault(slot, []).append((td_pxm, area3d))

            ex_len = math.sqrt(e1x * e1x + e1y * e1y + e1z * e1z)
            if ex_len > 1e-6:
                x1 = ex_len
                x2 = (e2x * e1x + e2y * e1y + e2z * e1z) / ex_len
                scale_e1 = x2 / ex_len
                ryx = e2x - scale_e1 * e1x
                ryy = e2y - scale_e1 * e1y
                ryz = e2z - scale_e1 * e1z
                y2 = math.sqrt(ryx * ryx + ryy * ryy + ryz * ryz)
                if y2 > 1e-6:
                    j00 = du1 / x1
                    j01 = (du2 - du1 * x2 / x1) / y2
                    j10 = dv1 / x1
                    j11 = (dv2 - dv1 * x2 / x1) / y2
                    # Exact analytical 2x2 singular values via J^T J eigenvalues (matches common_fbx.py)
                    a = j00 * j00 + j10 * j10
                    b = j00 * j01 + j10 * j11
                    c = j01 * j01 + j11 * j11
                    tr = a + c
                    disc = math.sqrt(max(0.0, (a - c) * (a - c) + 4.0 * b * b))
                    s_max = math.sqrt(max(0.0, 0.5 * (tr + disc)))
                    s_min = math.sqrt(max(0.0, 0.5 * (tr - disc)))
                    if s_min > 1e-9:
                        wrap_aniso_samples.setdefault(slot, []).append((s_max / s_min, area3d))

    for slot, (u_lo, u_hi, v_lo, v_hi) in sorted(clamp_oob_by_slot.items()):
        errs.append(
            f"{rel_path}: Clamp slot {slot} UV0 bounds ({u_lo:.3f}..{u_hi:.3f}, {v_lo:.3f}..{v_hi:.3f}) "
            f"exceed [{CLAMP_UV0_MIN:.3f}, {CLAMP_UV0_MAX:.3f}]."
        )

    def _weighted_median(pairs: List[Tuple[float, float]]) -> float:
        ordered = sorted(pairs, key=lambda item: item[0])
        total_w = sum(w for _, w in ordered)
        acc = 0.0
        half = 0.5 * total_w
        for val, w in ordered:
            acc += w
            if acc >= half:
                return val
        return ordered[-1][0]

    for slot, td_pairs in sorted(wrap_td_samples.items()):
        if not td_pairs:
            continue
        td_med = _weighted_median(td_pairs)
        if td_med < WRAP_TEXEL_DENSITY_MIN_PXM or td_med > WRAP_TEXEL_DENSITY_MAX_PXM:
            errs.append(
                f"{rel_path}: Wrap slot {slot} world texel density {td_med:.1f} px/m outside "
                f"[{WRAP_TEXEL_DENSITY_MIN_PXM:.0f}, {WRAP_TEXEL_DENSITY_MAX_PXM:.0f}] px/m."
            )
    for slot, aniso_pairs in sorted(wrap_aniso_samples.items()):
        if not aniso_pairs:
            continue
        aniso_med = _weighted_median(aniso_pairs)
        if aniso_med > WRAP_UV_ANISOTROPY_MAX:
            errs.append(
                f"{rel_path}: Wrap slot {slot} UV anisotropy ratio {aniso_med:.2f}:1 exceeds "
                f"<= {WRAP_UV_ANISOTROPY_MAX:.1f}:1."
            )

    return errs


def compile_filter_matchers(filter_expr: Optional[str]) -> Optional[List[re.Pattern]]:
    """Support both regex expressions and comma-separated check IDs (e.g. LINT-ART-05,LINT-ART-09)."""
    if not filter_expr:
        return None
    tokens = [tok.strip() for tok in filter_expr.split(",") if tok.strip()]
    if not tokens:
        return None
    return [re.compile(tok, re.IGNORECASE) for tok in tokens]


def should_run(check_id: str, matchers: Optional[List[re.Pattern]]) -> bool:
    if not matchers:
        return True
    return any(bool(m.search(check_id)) for m in matchers)


def resolve_scoped_deliverables(
    deliverables: List[ArtDeliverable],
    repo: Path,
    paths: Optional[Sequence[str]],
) -> Tuple[List[ArtDeliverable], Set[str]]:
    if not paths:
        return deliverables, set()

    prefixes: Set[str] = set()
    repo_res = repo.resolve()
    for p_str in paths:
        p = Path(p_str)
        full_p = p if p.is_absolute() else (repo / p)
        try:
            rel = full_p.resolve().relative_to(repo_res).as_posix().rstrip("/")
        except ValueError:
            rel = p_str.replace("\\", "/").rstrip("/")
        prefixes.add(rel)

    scoped = [
        d
        for d in deliverables
        if any(
            d.rel_path == pref
            or d.rel_path.startswith(pref + "/")
            or pref.startswith(d.rel_path.rstrip("/") + "/")
            for pref in prefixes
        )
    ]
    return scoped, prefixes


def _resolve_baseline_spec_text(spec_path: Path, spec_text: str) -> Optional[str]:
    """Return linked Baseline Technical Spec markdown text when declared in spec header."""
    m_base = re.search(r"\*\*Baseline Technical Spec:\*\*\s*\[[^\]]+\]\(([^)]+)\)", spec_text)
    if not m_base:
        return None
    cand = (spec_path.parent / m_base.group(1)).resolve()
    if cand.is_file():
        return cand.read_text(encoding="utf-8", errors="replace")
    return None


def load_effective_contract(repo: Path, spec_path: Path) -> Tuple[List[ArtDeliverable], str, Optional[str]]:
    """Load contracted deliverables directly from spec_path (plus optional linked baseline spec text)."""
    spec_text = spec_path.read_text(encoding="utf-8", errors="replace")
    is_remediation = "remediation" in spec_path.name.lower()
    linked_baseline = _resolve_baseline_spec_text(spec_path, spec_text)

    effective_text = linked_baseline if (is_remediation and linked_baseline is not None) else spec_text
    contract = parse_art_contract(effective_text)
    deliverables = list(contract.deliverables)
    return deliverables, effective_text, linked_baseline


@dataclass
class _TerrainLintCache:
    vars_cfg: Dict[str, object]
    u16: np.ndarray
    height_m: np.ndarray
    slope_deg: np.ndarray
    spacing_m: float
    half_ext_m: float
    fft_ratio: float
    fft_peak_wl: float


def _load_terrain_lint_cache(repo: Path) -> Tuple[Optional[_TerrainLintCache], List[str], str]:
    """Load T_HomeValley_H16, gradient/slope, and steep-slope FFT once for LINT-ART-05 & LINT-ART-10."""
    h16_path = repo / "Staging/Terrain/T_HomeValley_H16.png"
    vars_path = repo / "ArtSource/Terrain/HomeValley.vars.json"
    if not h16_path.is_file():
        return None, [f"Missing staged terrain heightmap {h16_path.relative_to(repo).as_posix()}."], "missing H16"
    if not vars_path.is_file():
        return None, [f"Missing terrain vars {vars_path.relative_to(repo).as_posix()}."], "missing vars"

    vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    with Image.open(h16_path) as im_h16:
        u16 = np.asarray(im_h16, dtype=np.float32)
    if u16.shape != (2521, 2521):
        return None, [f"Staging/Terrain/T_HomeValley_H16.png: Expected 2521x2521, got {u16.shape}."], f"bad shape {u16.shape}"

    u16_zero = float(vars_cfg["u16ZeroElevation"])
    u16_per_m = float(vars_cfg["u16UnitsPerMeter"])
    spacing_m = float(vars_cfg["vertexSpacingCm"]) / 100.0
    half_ext_m = float(vars_cfg["landscapeHalfExtentCm"]) / 100.0
    height_m = (u16 - u16_zero) / u16_per_m
    gy, gx = np.gradient(height_m, spacing_m)
    slope_deg = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))
    fft_ratio, peak_wl, _ = compute_steep_slope_fft_ratio(height_m, slope_deg, spacing_m)
    return (
        _TerrainLintCache(
            vars_cfg=vars_cfg,
            u16=u16,
            height_m=height_m,
            slope_deg=slope_deg,
            spacing_m=spacing_m,
            half_ext_m=half_ext_m,
            fft_ratio=fft_ratio,
            fft_peak_wl=peak_wl,
        ),
        [],
        "ok",
    )


def check_terrain_destriping_and_troughs(
    repo: Path,
    terrain_cache: Optional[_TerrainLintCache] = None,
) -> Tuple[List[str], str]:
    """LINT-ART-05 terrain extension: verify 2521x2521 H16, all 10 masks, 1024x1024 T_Water_FlowMap, <3.0x FFT, troughs."""
    if terrain_cache is None:
        terrain_cache, load_errs, load_summary = _load_terrain_lint_cache(repo)
        if terrain_cache is None:
            return load_errs, load_summary

    errs: List[str] = []
    u16 = terrain_cache.u16
    vars_cfg = terrain_cache.vars_cfg
    height_m = terrain_cache.height_m
    half_ext_m = terrain_cache.half_ext_m
    if not np.all(np.isfinite(u16)) or float(u16.max() - u16.min()) < 100.0:
        errs.append("Staging/Terrain/T_HomeValley_H16.png: Heightmap contains NaN/Inf or flatline elevation.")

    masks_ok = 0
    for mname in TERRAIN_MASKS_V011:
        mp = repo / "Staging/Terrain" / mname
        if not mp.is_file():
            errs.append(f"Staging/Terrain/{mname}: Missing terrain mask.")
        else:
            with Image.open(mp) as im_mask:
                marr = np.asarray(im_mask)
            if marr.shape[:2] != (2521, 2521):
                errs.append(f"Staging/Terrain/{mname}: Expected 2521x2521, got {marr.shape}.")
            elif marr.ndim != 2:
                errs.append(f"Staging/Terrain/{mname}: Expected 8-bit single-channel grayscale, got shape {marr.shape}.")
            else:
                masks_ok += 1

    flowmap_path = repo / "Staging/Terrain/T_Water_FlowMap.png"
    flowmap_ok = False
    if not flowmap_path.is_file():
        errs.append("Staging/Terrain/T_Water_FlowMap.png: Missing spline-baked water flowmap.")
    else:
        with Image.open(flowmap_path) as im_fm:
            fm_arr = np.asarray(im_fm)
        if fm_arr.shape != (1024, 1024, 3):
            errs.append(f"Staging/Terrain/T_Water_FlowMap.png: Expected 1024x1024x3 RGB, got {fm_arr.shape}.")
        elif float(fm_arr[:, :, 2].max() - fm_arr[:, :, 2].min()) < 5.0:
            errs.append("Staging/Terrain/T_Water_FlowMap.png: Flow speed channel B is degenerate/constant.")
        else:
            flowmap_ok = True

    # 1. Steep-slope (25-55 deg) continuum-detrended FFT power ratio across 6-14 m wavelengths (< 3.0x)
    h, w = height_m.shape
    fft_ratio = terrain_cache.fft_ratio
    peak_wl = terrain_cache.fft_peak_wl
    if fft_ratio >= 3.0:
        errs.append(
            f"Staging/Terrain/T_HomeValley_H16.png: Steep-slope 6-14m FFT ratio {fft_ratio:.3f}x "
            f"(at {peak_wl:.2f}m) exceeds < 3.0x de-striping limit."
        )

    # 2. Carved streambed depth >= 160 cm along playable centerline (X in [-700, 560])
    dense = catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=14)
    stream_depths_cm: List[float] = []
    for wx, wy, wz, _hw in dense:
        if -700.0 <= wx <= 560.0:
            col = int(round(wx + half_ext_m))
            row = int(round(wy + half_ext_m))
            if 0 <= row < h and 0 <= col < w:
                stream_depths_cm.append((wz - float(height_m[row, col])) * 100.0)
    min_stream_cm = min(stream_depths_cm) if stream_depths_cm else 0.0
    mean_stream_cm = float(np.mean(stream_depths_cm)) if stream_depths_cm else 0.0
    if min_stream_cm < 160.0:
        errs.append(
            f"Staging/Terrain/T_HomeValley_H16.png: Minimum carved streambed centerline depth "
            f"{min_stream_cm:.1f} cm < 160.0 cm required."
        )

    # 3. Natural Pool basin depth >= 220 cm at (-340 m, +210 m)
    pool_cfg = vars_cfg["naturalPoolMeters"]
    pcol = int(round(float(pool_cfg["centerX"]) + half_ext_m))
    prow = int(round(float(pool_cfg["centerY"]) + half_ext_m))
    pool_patch = height_m[max(0, prow - 5) : min(h, prow + 6), max(0, pcol - 5) : min(w, pcol + 6)]
    pool_depth_cm = (float(pool_cfg["waterSurfaceZ"]) - float(pool_patch.min())) * 100.0
    if pool_depth_cm < 220.0:
        errs.append(
            f"Staging/Terrain/T_HomeValley_H16.png: Natural Pool center depth {pool_depth_cm:.1f} cm < 220.0 cm required."
        )

    info = (
        f"masks={masks_ok}/10, flowmap={'ok' if flowmap_ok else 'fail'}, "
        f"FFT_6_14m={fft_ratio:.3f}x (<3.0x), "
        f"stream_depth={min_stream_cm:.1f}..{mean_stream_cm:.1f}cm (>=160cm), "
        f"pool_depth={pool_depth_cm:.1f}cm (>=220cm)"
    )
    return errs, info


def check_clearing_slopes_and_gullies(
    repo: Path,
    terrain_cache: Optional[_TerrainLintCache] = None,
) -> Tuple[List[str], str]:
    """LINT-ART-10: Flat buildable clearing slope caps (mean <= 4.5 deg, p95 <= 6.0 deg) & steep-slope gully relief."""
    ct_path = repo / "Staging/Terrain/T_HomeValley_Mask_ClearingTurf.png"
    if terrain_cache is None:
        terrain_cache, load_errs, _ = _load_terrain_lint_cache(repo)
        if terrain_cache is None:
            return ["LINT-ART-10: Missing or invalid H16/HomeValley.vars.json.", *load_errs], "missing terrain inputs"
    if not ct_path.is_file():
        return ["LINT-ART-10: Missing ClearingTurf mask."], "missing terrain inputs"

    with Image.open(ct_path) as im_ct:
        ct_01 = np.asarray(im_ct, dtype=np.float32) / 255.0
    if ct_01.shape != (2521, 2521):
        return [f"LINT-ART-10: Unexpected ClearingTurf dimensions {ct_01.shape}."], "bad shape"

    errs: List[str] = []
    height_m = terrain_cache.height_m
    slope_deg = terrain_cache.slope_deg

    # 1. Flat buildable clearings (ClearingTurf >= 0.75): mean <= 4.5 deg, p95 <= 6.0 deg
    clear_core = ct_01 >= 0.75
    clear_pct = float(clear_core.mean() * 100.0)
    if clear_pct < 2.0:
        errs.append(f"LINT-ART-10: ClearingTurf >= 0.75 coverage {clear_pct:.2f}% is too small (< 2.0%).")
        mean_slope = 0.0
        p95_slope = 0.0
    else:
        mean_slope = float(slope_deg[clear_core].mean())
        p95_slope = float(np.percentile(slope_deg[clear_core], 95.0))
        if mean_slope > 4.5:
            errs.append(f"LINT-ART-10: ClearingTurf >= 0.75 mean slope {mean_slope:.2f} deg exceeds <= 4.5 deg cap.")
        if p95_slope > 6.0:
            errs.append(f"LINT-ART-10: ClearingTurf >= 0.75 p95 slope {p95_slope:.2f} deg exceeds <= 6.0 deg cap.")

    # 2. Steep mountain slopes (> 16 deg outside clearings) exhibit measurable hydraulic gully relief without striping
    gully_hp = height_m - gaussian_filter(height_m, sigma=8.0)
    steep_mask = (slope_deg > 16.0) & (ct_01 < 0.10)
    if not np.any(steep_mask):
        errs.append("LINT-ART-10: Found 0 steep-slope (> 16 deg) pixels for gully relief check.")
        gully_std = 0.0
        gully_p95 = 0.0
    else:
        gully_std = float(np.std(gully_hp[steep_mask]))
        gully_p95 = float(np.percentile(np.abs(gully_hp[steep_mask]), 95.0))
        if gully_std < 0.35:
            errs.append(f"LINT-ART-10: Steep-slope gully micro-relief std {gully_std:.3f} m < 0.35 m minimum.")
        if gully_p95 < 1.0:
            errs.append(f"LINT-ART-10: Steep-slope gully relief p95 {gully_p95:.3f} m < 1.00 m minimum.")

    fft_ratio = terrain_cache.fft_ratio
    peak_wl = terrain_cache.fft_peak_wl
    if fft_ratio >= 3.0:
        errs.append(f"LINT-ART-10: Steep-slope FFT ratio {fft_ratio:.3f}x (wl={peak_wl:.2f}m) >= 3.0x periodic striping cap.")

    summary = (
        f"clearing_cov={clear_pct:.2f}%, mean_slope={mean_slope:.2f}deg (<=4.5), "
        f"p95_slope={p95_slope:.2f}deg (<=6.0), gully_std={gully_std:.3f}m, "
        f"gully_p95={gully_p95:.3f}m, FFT={fft_ratio:.3f}x (<3.0x)"
    )
    return errs, summary


def check_foliage_atlas_fill(repo: Path, *, allow_legacy_fill: bool = False) -> Tuple[List[str], str]:
    """LINT-ART-04 airy botanical fill windows & sky-gap aperture (with --allow-legacy-fill grandfathering)."""
    errs: List[str] = []
    notes: List[str] = []

    def _find_tex(staged_rel: str, src_rel: str) -> Optional[Path]:
        for rel in (staged_rel, src_rel):
            p = repo / rel
            if p.is_file():
                return p
        return None

    species_atlases = (
        ("pine", "Staging/Textures/Foliage/T_Leaf_Pine_D.png", "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Pine_D.png"),
        ("bamboo", "Staging/Textures/Foliage/T_Bamboo_CulmLeaf_D.png", "ArtSource/Concepts_2D/Environment/Foliage/T_Bamboo_CulmLeaf_D.png"),
        ("deciduous", "Staging/Textures/Foliage/T_Leaf_Deciduous_D.png", "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Deciduous_D.png"),
        ("willow", "Staging/Textures/Foliage/T_Leaf_Willow_D.png", "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Willow_D.png"),
    )
    for species, staged_rel, src_rel in species_atlases:
        tex_p = _find_tex(staged_rel, src_rel)
        if tex_p is None:
            continue
        with Image.open(tex_p) as im_bot:
            arr = np.asarray(im_bot.convert("RGBA"))
        s_errs, s_note = check_botanical_fill_array(
            arr,
            species,
            rel_path=tex_p.relative_to(repo).as_posix(),
            allow_legacy_fill=allow_legacy_fill,
        )
        errs.extend(s_errs)
        if s_note:
            notes.append(s_note)

    return errs, "; ".join(notes)


def check_foliage_leaf_normals(rel_path: str, ext: FbxExtendedInfo) -> Tuple[Optional[str], str]:
    """LINT-ART-09: Leaf-card triangles (WindWeights.B >= 0.5) must have mean normal.z > 0.15 and <= 15% < 0.0."""
    cols = ext.color_layers.get("WindWeights")
    norms = ext.normals_per_corner
    polys = ext.render_polys
    if not cols:
        return f"{rel_path}: Missing WindWeights vertex color attribute for LINT-ART-09 normal check.", ""
    if not norms:
        return f"{rel_path}: Missing LayerElementNormal corner normals for LINT-ART-09 check.", ""

    leaf_tri_nz: List[float] = []
    corner_cursor = 0
    for poly in polys:
        plen = len(poly)
        if plen < 3:
            corner_cursor += plen
            continue
        if corner_cursor + plen > len(cols) or corner_cursor + plen > len(norms):
            break
        tri_cols = cols[corner_cursor : corner_cursor + plen]
        tri_norms = norms[corner_cursor : corner_cursor + plen]
        corner_cursor += plen

        mean_b = sum(c[2] for c in tri_cols) / float(plen)
        if mean_b < 0.5:
            continue

        nx = sum(n[0] for n in tri_norms)
        ny = sum(n[1] for n in tri_norms)
        nz = sum(n[2] for n in tri_norms)
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen > 1e-6:
            leaf_tri_nz.append(nz / nlen)
        else:
            leaf_tri_nz.append(0.0)

    if not leaf_tri_nz:
        return f"{rel_path}: Found 0 leaf-card triangles (WindWeights.B >= 0.5).", ""

    arr_nz = np.asarray(leaf_tri_nz, dtype=np.float64)
    mean_nz = float(arr_nz.mean())
    neg_pct = float((arr_nz < 0.0).mean() * 100.0)
    metric = f"{Path(rel_path).stem}(leaf_tris={len(leaf_tri_nz)}, mean_nz={mean_nz:.3f}, neg={neg_pct:.1f}%)"

    errs: List[str] = []
    if mean_nz <= 0.15:
        errs.append(f"{rel_path}: Leaf-card mean normal.z = {mean_nz:.3f} <= 0.15 ({metric}).")
    if neg_pct > 15.0:
        errs.append(f"{rel_path}: {neg_pct:.1f}% of leaf-card triangles have normal.z < 0.0 (limit <= 15.0%) ({metric}).")
    return ("; ".join(errs) if errs else None), metric


def check_rock_polar_uv_pinching(rel_path: str, ext: FbxExtendedInfo) -> Optional[str]:
    """LINT-ART-06 extension: detect polar UV pinching on SM_Rock_* (top-facing tris collapsing UV area)."""
    if not ext.uv0_per_corner or not ext.render_polys or not ext.render_verts_m:
        return None
    verts = ext.render_verts_m
    uvs = ext.uv0_per_corner
    cursor = 0
    top_tris = 0
    degenerate_top_uv = 0
    for poly in ext.render_polys:
        plen = len(poly)
        if plen == 3 and cursor + 3 <= len(uvs):
            p0, p1, p2 = verts[poly[0]], verts[poly[1]], verts[poly[2]]
            e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
            e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
            nx = e1[1] * e2[2] - e1[2] * e2[1]
            ny = e1[2] * e2[0] - e1[0] * e2[2]
            nz = e1[0] * e2[1] - e1[1] * e2[0]
            area3d = 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)
            if area3d > 1e-4 and abs(nz) / (2.0 * area3d) > 0.70:
                top_tris += 1
                u0, v0 = uvs[cursor]
                u1, v1 = uvs[cursor + 1]
                u2, v2 = uvs[cursor + 2]
                uv_area = 0.5 * abs((u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0))
                # Polar cylindrical UV pinching collapses top tris along V or into tiny slivers
                if uv_area < 1e-6:
                    degenerate_top_uv += 1
        cursor += plen
    if top_tris >= 8 and (degenerate_top_uv / float(top_tris)) > 0.20:
        return f"{rel_path}: Detected polar/degenerate UV pinching on {degenerate_top_uv}/{top_tris} top-facing triangles."
    return None


def run_lint(
    repo: Path,
    spec_path: Path,
    paths: Optional[Sequence[str]] = None,
    filter_expr: Optional[str] = None,
    require_imported: bool = False,
    allow_legacy_fill: bool = False,
) -> List[LintCheckResult]:
    deliverables, effective_text, linked_baseline = load_effective_contract(repo, spec_path)
    scoped, scope_prefixes = resolve_scoped_deliverables(deliverables, repo, paths)
    expected_collisions = parse_expected_collisions(effective_text)
    expected_embeds = parse_expected_rock_embeds(linked_baseline) if linked_baseline else {}
    expected_embeds.update(parse_expected_rock_embeds(effective_text))
    expected_max_materials = parse_expected_max_materials(effective_text)
    spec_model_rows = parse_spec_model_rows(effective_text)
    matchers = compile_filter_matchers(filter_expr)

    results: List[LintCheckResult] = []

    # ------------------------------------------------------------------
    # LINT-ART-01: Provenance, license & static font completeness
    # ------------------------------------------------------------------
    if should_run("LINT-ART-01", matchers):
        errs: List[str] = []
        readme_path = repo / "ArtSource" / "ART_README.md"
        if not readme_path.is_file():
            errs.append("Missing ArtSource/ART_README.md provenance registry.")
        else:
            readme_txt = readme_path.read_text(encoding="utf-8", errors="replace")
            for idx in range(1, 20):
                aid = f"ART-{idx:03d}"
                if aid not in readme_txt:
                    errs.append(f"ArtSource/ART_README.md missing entry for {aid}.")
            stock_re = re.compile(
                r"(?:shutterstock|getty\s*images|istockphoto|adobe\s+stock|alamy|depositphotos|dreamstime|(?<!zero\s)(?<!no\s)\bwatermark)",
                re.IGNORECASE,
            )
            if stock_re.search(readme_txt):
                errs.append("ArtSource/ART_README.md contains forbidden watermark/stock-agency text.")

        font_deliverables = [d for d in scoped if d.kind == "font"]
        fonts_checked = 0
        for fd in font_deliverables:
            fdir = repo / fd.rel_path
            if not fdir.is_dir():
                errs.append(f"{fd.art_id}: Missing staged font directory {fd.rel_path}.")
                continue
            fonts = sorted(fp for fp in fdir.iterdir() if fp.is_file() and fp.suffix.lower() in (".ttf", ".otf"))
            fonts_checked += len(fonts)
            if len(fonts) != 2:
                errs.append(f"{fd.art_id}: Expected len(fonts) == 2 in {fd.rel_path}, found {len(fonts)}.")
            for fp in fonts:
                finfo = inspect_font(fp)
                if not finfo.valid:
                    errs.append(f"{fd.rel_path}/{fp.name}: Invalid font ({finfo.error}).")
                    continue
                if finfo.is_variable:
                    errs.append(f"{fd.rel_path}/{fp.name}: Variable font (fvar present); static font required.")
                missing_ascii = finfo.missing_codepoints(0x0020, 0x007E)
                if missing_ascii:
                    errs.append(f"{fd.rel_path}/{fp.name}: Missing ASCII glyph(s) e.g. U+{missing_ascii[0]:04X}.")
                for cp in REQUIRED_EXTRA_GLYPHS:
                    if finfo.missing_codepoints(cp, cp):
                        errs.append(f"{fd.rel_path}/{fp.name}: Missing required glyph U+{cp:04X}.")
                lic_file = fp.with_name(f"{fp.stem}-LICENSE.txt")
                if not lic_file.is_file() or lic_file.stat().st_size == 0:
                    errs.append(f"{fd.rel_path}/{fp.name}: Missing companion license sidecar {lic_file.name}.")

        results.append(
            LintCheckResult(
                check_id="LINT-ART-01",
                title="Provenance, license & static font completeness",
                status="PASS" if not errs else "FAIL",
                summary=f"ART_README verified (ART-001..ART-019); {fonts_checked} staged font(s) checked; {len(errs)} error(s)",
                errors=errs,
            )
        )

    # ------------------------------------------------------------------
    # LINT-ART-02: Texture dimensions, bit depth, channels, Ground _D.A, POT & naming
    # ------------------------------------------------------------------
    tex_items = [d for d in scoped if d.kind == "texture"]
    ground_alpha_cache: Dict[str, Optional[str]] = {}

    def _check_ground_alpha(d: ArtDeliverable, fp: Path) -> Optional[str]:
        if d.rel_path not in ground_alpha_cache:
            ground_alpha_cache[d.rel_path] = validate_ground_height_alpha(fp, d.rel_path)
        return ground_alpha_cache[d.rel_path]

    if should_run("LINT-ART-02", matchers):
        if not tex_items:
            results.append(LintCheckResult("LINT-ART-02", "Texture dimensions, bit depth, channels, POT & naming", "SKIP", "No textures in scope"))
        else:
            errs = []
            for d in tex_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.art_id}: Missing staged texture {d.rel_path}.")
                    continue
                if not Path(d.filename).stem.startswith("T_"):
                    errs.append(f"{d.rel_path}: Missing T_ naming prefix.")
                info = inspect_png(fp, need_pixels=False)
                if not info.valid:
                    errs.append(f"{d.rel_path}: Invalid PNG ({info.error}).")
                    continue
                rule = d.texture_rule
                assert rule is not None
                if rule.width and rule.height and (info.width, info.height) != (rule.width, rule.height):
                    errs.append(f"{d.rel_path}: Expected {rule.width}x{rule.height}, got {info.width}x{info.height}.")
                if rule.bit_depth and info.bit_depth != rule.bit_depth:
                    errs.append(f"{d.rel_path}: Expected {rule.bit_depth}-bit, got {info.bit_depth}-bit.")
                if rule.channels and info.channels != rule.channels:
                    errs.append(f"{d.rel_path}: Expected {rule.channels}, got {info.channels}.")
                if is_ground_height_albedo(d) and info.channels == "RGBA":
                    alpha_err = _check_ground_alpha(d, fp)
                    if alpha_err:
                        errs.append(alpha_err)
                no_mips = rule.import_settings.get("mipmaps") is False or rule.import_settings.get("compression") == "UserInterface2D"
                if not no_mips:
                    is_pot = (info.width & (info.width - 1) == 0) and (info.height & (info.height - 1) == 0)
                    if not is_pot or max(info.width, info.height) > 4096:
                        errs.append(f"{d.rel_path}: Mipmapped texture {info.width}x{info.height} must be POT <= 4096.")
            results.append(
                LintCheckResult(
                    "LINT-ART-02",
                    "Texture dimensions, bit depth, channels, POT & naming",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(tex_items)} texture(s); {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-03: Float32 multi-octave normal, horizon-AO _ORM, Ground _D.A & dielectric BaseColor delighting
    # ------------------------------------------------------------------
    if should_run("LINT-ART-03", matchers):
        pbr_items = [d for d in tex_items if d.filename.endswith(("_N.png", "_ORM.png"))]
        ground_height_items = [d for d in tex_items if is_ground_height_albedo(d)]
        dielectric_albedo_items = [d for d in tex_items if is_dielectric_world_albedo(d)]
        if not pbr_items and not ground_height_items and not dielectric_albedo_items:
            results.append(
                LintCheckResult(
                    "LINT-ART-03",
                    "Float32 normal, horizon-AO _ORM, Ground height-alpha & dielectric delighting",
                    "SKIP",
                    "No _N, _ORM, or dielectric _D textures in scope",
                )
            )
        else:
            errs = []
            for d in pbr_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing PBR map.")
                    continue
                with Image.open(fp) as im_pbr:
                    arr = np.asarray(im_pbr)
                if arr.ndim != 3 or arr.shape[2] < 3:
                    errs.append(f"{d.rel_path}: Expected 3-channel RGB image, got shape {arr.shape}.")
                    continue
                if d.filename.endswith("_N.png"):
                    errs.extend(check_normal_map_array(arr, d.rel_path))
                elif d.filename.endswith("_ORM.png"):
                    if arr.shape[2] != 3:
                        errs.append(f"{d.rel_path}: _ORM must be 3-channel RGB.")
                    if float(arr[:, :, 0].max()) == 0.0 and float(arr[:, :, 1].max()) == 0.0:
                        errs.append(f"{d.rel_path}: _ORM channels are degenerate (all zero).")
                    # Weather masks (T_Weather_*_ORM) store 3 procedural noise channels; PBR _ORM validates metallic/lamina B
                    if not d.filename.startswith("T_Weather_"):
                        if is_botanical_lamina_orm(d):
                            if int(arr[:, :, 2].max()) == 0:
                                errs.append(
                                    f"{d.rel_path}: Botanical cutout _ORM.B missing leaf-lamina transmission metadata (all zero)."
                                )
                        else:
                            if int(arr[:, :, 2].max()) != 0:
                                errs.append(
                                    f"{d.rel_path}: Opaque dielectric _ORM.B metallic must be 0 (got max={int(arr[:, :, 2].max())})."
                                )
            for d in ground_height_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing Ground height-blend albedo.")
                    continue
                alpha_err = _check_ground_alpha(d, fp)
                if alpha_err:
                    errs.append(alpha_err)
            for d in dielectric_albedo_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing dielectric albedo.")
                    continue
                with Image.open(fp) as im_d:
                    arr_d = np.asarray(im_d)
                d_errs, _ = check_dielectric_albedo_array(
                    arr_d,
                    d.rel_path,
                    seamless_wrap=bool(d.texture_rule and d.texture_rule.seamless_4way),
                    height_in_alpha=is_ground_height_albedo(d),
                )
                errs.extend(d_errs)
            summary = f"Checked {len(pbr_items)} PBR map(s)"
            if dielectric_albedo_items:
                summary += f", {len(dielectric_albedo_items)} dielectric _D map(s)"
            if ground_height_items:
                summary += f", {len(ground_height_items)} Ground height-alpha map(s)"
            summary += f"; {len(errs)} error(s)"
            results.append(
                LintCheckResult(
                    "LINT-ART-03",
                    "Float32 normal, horizon-AO _ORM, Ground height-alpha & dielectric delighting",
                    "PASS" if not errs else "FAIL",
                    summary,
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-04: Edge continuity, 64px Laplacian sharpness, 2D autocorr/mirror & airy botanical fill
    # ------------------------------------------------------------------
    if should_run("LINT-ART-04", matchers):
        seamless_items = [d for d in tex_items if d.texture_rule and (d.texture_rule.seamless_4way or d.texture_rule.seamless_lr)]
        check_atlas_fill = not paths or any("Texture" in p or "Foliage" in p or "Concepts_2D" in p for p in paths)
        if not seamless_items and not check_atlas_fill:
            results.append(
                LintCheckResult(
                    "LINT-ART-04",
                    "Seamless continuity, 64px border sharpness, autocorr/mirror & airy botanical fill",
                    "SKIP",
                    "No seamless/foliage textures in scope",
                )
            )
        else:
            errs = []
            for d in seamless_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing seamless texture.")
                    continue
                with Image.open(fp) as im_seamless:
                    arr_raw = np.asarray(im_seamless)
                s_errs, _ = check_seamless_tile_quality(
                    arr_raw,
                    d.rel_path,
                    seamless_4way=bool(d.texture_rule and d.texture_rule.seamless_4way),
                    is_normal_map=d.filename.endswith("_N.png"),
                )
                errs.extend(s_errs)
            fill_note = ""
            if check_atlas_fill:
                f_errs, fill_note = check_foliage_atlas_fill(repo, allow_legacy_fill=allow_legacy_fill)
                errs.extend(f_errs)
            summary = f"Checked {len(seamless_items)} seamless texture(s)"
            if fill_note:
                summary += f"; {fill_note}"
            summary += f"; {len(errs)} error(s)"
            results.append(
                LintCheckResult(
                    "LINT-ART-04",
                    "Seamless continuity, 64px border sharpness, autocorr/mirror & airy botanical fill",
                    "PASS" if not errs else "FAIL",
                    summary,
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-05 & LINT-ART-06: Terrain de-striping/troughs, FBX invariants, bounds & collision hulls
    # ------------------------------------------------------------------
    model_items = [d for d in scoped if d.kind == "model"]
    fbx_cache: Dict[str, Tuple[object, FbxExtendedInfo]] = {}
    need_fbx = any(should_run(cid, matchers) for cid in ("LINT-ART-05", "LINT-ART-06", "LINT-ART-07", "LINT-ART-09"))
    if need_fbx:
        for d in model_items:
            fp = repo / d.rel_path
            if fp.is_file():
                fbx_cache[d.rel_path] = (inspect_fbx(fp), inspect_fbx_extended(fp))

    # Shared terrain heightmap/slope/FFT cache for LINT-ART-05 & LINT-ART-10 (avoids 2x 2521x2521 PNG decode + FFT)
    check_terrain_any = not paths or any("Terrain" in p for p in paths)
    terrain_cache: Optional[_TerrainLintCache] = None
    if check_terrain_any and (should_run("LINT-ART-05", matchers) or should_run("LINT-ART-10", matchers)):
        terrain_cache, _, _ = _load_terrain_lint_cache(repo)

    if should_run("LINT-ART-05", matchers):
        check_terrain = check_terrain_any
        if not model_items and not check_terrain:
            results.append(LintCheckResult("LINT-ART-05", "Terrain de-striping/troughs & binary FBX 7.4+ invariants", "SKIP", "No terrain or FBX meshes in scope"))
        else:
            errs = []
            terrain_summary = ""
            if check_terrain:
                t_errs, terrain_summary = check_terrain_destriping_and_troughs(repo, terrain_cache=terrain_cache)
                errs.extend(t_errs)

            for d in model_items:
                if d.rel_path not in fbx_cache:
                    errs.append(f"{d.art_id}: Missing staged FBX {d.rel_path}.")
                    continue
                fbx, ext = fbx_cache[d.rel_path]
                if not fbx.valid or not fbx.is_binary or ext.version < 7400:
                    errs.append(f"{d.rel_path}: Must be valid binary FBX 7.4+ (got valid={fbx.valid}, ver={ext.version}).")
                    continue
                if fbx.up_axis != 2:
                    errs.append(f"{d.rel_path}: Expected Z-up (UpAxis=2), got {fbx.up_axis}.")
                if abs(ext.unit_scale_factor - 1.0) > 1e-4:
                    errs.append(f"{d.rel_path}: Expected UnitScaleFactor=1.0 (cm), got {ext.unit_scale_factor}.")
                if fbx.mesh_count != 1:
                    errs.append(f"{d.rel_path}: Expected 1 render mesh (LOD0), got {fbx.mesh_count}.")
                max_mats = resolve_max_materials(d, expected_max_materials)
                if fbx.material_count > max_mats:
                    errs.append(
                        f"{d.rel_path}: Expected <= {max_mats} material slot(s), got {fbx.material_count}."
                    )
                if fbx.non_tri_polygon_count > 0:
                    errs.append(f"{d.rel_path}: Found {fbx.non_tri_polygon_count} non-triangular polygon(s).")
                if not fbx.has_normals:
                    errs.append(f"{d.rel_path}: Missing vertex normals.")
                if ext.uv_layer_count < 1:
                    errs.append(f"{d.rel_path}: Expected at least UV0 layer, found {ext.uv_layer_count}.")
                if fbx.has_rig_or_anim or fbx.has_camera or fbx.has_light:
                    errs.append(f"{d.rel_path}: Forbidden rig/anim/camera/light detected.")
                req_embed = expected_embeds.get(d.rel_path)
                if req_embed is not None:
                    if fbx.min_up_m is None or (-fbx.min_up_m) + 1e-3 < req_embed:
                        errs.append(f"{d.rel_path}: Mesh must extend >= {req_embed:.2f} m below origin (got {fbx.min_up_m}).")
                else:
                    if fbx.min_up_m is not None and fbx.min_up_m < -0.05:
                        errs.append(f"{d.rel_path}: Ground-pivot mesh extends below origin (min Z={fbx.min_up_m:.3f} m).")

            summary = f"Checked {len(model_items)} FBX model(s)"
            if terrain_summary:
                summary += f"; {terrain_summary}"
            summary += f"; {len(errs)} error(s)"
            results.append(
                LintCheckResult(
                    "LINT-ART-05",
                    "Terrain masks/troughs/de-striping & binary FBX 7.4+ invariants",
                    "PASS" if not errs else "FAIL",
                    summary,
                    errs,
                )
            )

    if should_run("LINT-ART-06", matchers):
        if not model_items:
            results.append(LintCheckResult("LINT-ART-06", "Triangle budgets, bounds, UV quality & UCX_/UCP_ hulls", "SKIP", "No FBX meshes in scope"))
        else:
            errs = []
            for d in model_items:
                if d.rel_path not in fbx_cache:
                    errs.append(f"{d.art_id}: Missing staged FBX {d.rel_path}.")
                    continue
                fbx, ext = fbx_cache[d.rel_path]
                rule = d.model_rule
                assert rule is not None

                if rule.max_triangles is not None and fbx.triangle_count > rule.max_triangles:
                    errs.append(f"{d.rel_path}: {fbx.triangle_count} tris exceeds max {rule.max_triangles}.")
                if rule.height_m is not None and fbx.max_up_m is not None:
                    tol = rule.height_m * (rule.height_tol_pct / 100.0)
                    if abs(fbx.max_up_m - rule.height_m) > tol + 1e-3:
                        errs.append(f"{d.rel_path}: Height {fbx.max_up_m:.2f} m outside {rule.height_m:.2f} m ±{rule.height_tol_pct:g}%.")
                if rule.max_radius_m is not None and fbx.max_radius_m is not None:
                    if fbx.max_radius_m > rule.max_radius_m + 1e-3:
                        errs.append(f"{d.rel_path}: Radius {fbx.max_radius_m:.2f} m exceeds max {rule.max_radius_m:.2f} m.")

                # Scoped Clamp UV0 in [-0.005, 1.005] + Wrap world texel density (128-512 px/m, <= 2.2:1)
                errs.extend(
                    validate_fbx_slot_uvs(
                        ext,
                        d.rel_path,
                        spec_row_text=spec_model_rows.get(d.rel_path, ""),
                    )
                )

                # Zero polar UV pinching on SM_Rock_*
                if "SM_Rock_" in d.filename:
                    pinch_err = check_rock_polar_uv_pinching(d.rel_path, ext)
                    if pinch_err:
                        errs.append(pinch_err)

                req_hulls = expected_collisions.get(d.rel_path, [])
                for hname in req_hulls:
                    alt_hname = hname.replace("UCX_", "UCP_", 1) if hname.startswith("UCX_SM_Bamboo_") else hname
                    matched_key = hname if hname in ext.collision_hulls else (alt_hname if alt_hname in ext.collision_hulls else None)
                    if matched_key is None:
                        errs.append(f"{d.rel_path}: Missing contracted collision hull {hname} (or {alt_hname}).")
                    else:
                        h_verts, h_polys = ext.collision_hulls[matched_key]
                        ok_hull, reason = is_hull_closed_and_convex(h_verts, h_polys)
                        if not ok_hull:
                            errs.append(f"{d.rel_path}: Collision hull {matched_key} invalid: {reason}.")
            results.append(
                LintCheckResult(
                    "LINT-ART-06",
                    "Triangle budgets, bounds, UV quality & UCX_/UCP_ hulls",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(model_items)} FBX model(s); {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-07: WindWeights vertex color attribute on all botanical FBXs
    # ------------------------------------------------------------------
    foliage_items = [d for d in model_items if is_botanical_mesh(d.rel_path)]
    if should_run("LINT-ART-07", matchers):
        if not foliage_items:
            results.append(LintCheckResult("LINT-ART-07", "WindWeights vertex color attribute on botanical meshes", "SKIP", "No botanical FBXs in scope"))
        else:
            errs = []
            for d in foliage_items:
                if d.rel_path not in fbx_cache:
                    errs.append(f"{d.rel_path}: Missing botanical FBX.")
                    continue
                _, ext = fbx_cache[d.rel_path]
                if "WindWeights" not in ext.color_layers:
                    errs.append(f"{d.rel_path}: Missing WindWeights vertex color attribute (found {list(ext.color_layers.keys())}).")
                    continue
                cols = ext.color_layers["WindWeights"]
                if not cols:
                    errs.append(f"{d.rel_path}: WindWeights attribute has 0 entries.")
                    continue
                rs = [c[0] for c in cols]
                bs = [c[2] for c in cols]
                min_r, max_r = min(rs), max(rs)
                if min_r > 0.05 + 1e-3:
                    errs.append(f"{d.rel_path}: WindWeights root R min={min_r:.3f} > 0.05.")
                if max_r < 0.85 - 1e-3:
                    errs.append(f"{d.rel_path}: WindWeights tip R max={max_r:.3f} < 0.85.")
                non_binary_b = [b for b in bs if b > 0.02 and b < 0.98]
                if non_binary_b:
                    errs.append(
                        f"{d.rel_path}: WindWeights.B has {len(non_binary_b)} non-binary value(s) outside {{0, 1}} (e.g. {non_binary_b[0]:.3f})."
                    )
                if d.art_id in ("ART-003", "ART-004", "ART-005", "ART-016"):
                    has_bark = any(b <= 0.02 for b in bs)
                    has_leaf = any(b >= 0.98 for b in bs)
                    if not (has_bark and has_leaf):
                        errs.append(f"{d.rel_path}: Expected both B=0 (bark/culm) and B=1 (leaf cards) in WindWeights.")
            results.append(
                LintCheckResult(
                    "LINT-ART-07",
                    "WindWeights vertex color attribute on botanical meshes",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(foliage_items)} botanical FBX(s); {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-08: Content/ import readiness & zero placeholders
    # ------------------------------------------------------------------
    if should_run("LINT-ART-08", matchers):
        if not require_imported:
            results.append(
                LintCheckResult(
                    "LINT-ART-08",
                    "Content/ import readiness & zero placeholders",
                    "SKIP",
                    "Pass --require-imported after UE5 import to verify .uasset presence",
                )
            )
        else:
            errs = []
            for d in scoped:
                if d.kind == "font":
                    fdir = repo / d.rel_path
                    if fdir.is_dir():
                        for fp in sorted(fdir.iterdir()):
                            if fp.suffix.lower() in (".ttf", ".otf"):
                                uasset = repo / "Content/UI/Fonts" / f"{fp.stem}.uasset"
                                if not uasset.is_file() or uasset.stat().st_size == 0:
                                    errs.append(f"{d.art_id}: Missing imported font asset {uasset.relative_to(repo).as_posix()}.")
                    continue
                uasset_rel = ue_asset_path_for(d)
                uasset = repo / uasset_rel
                if not uasset.is_file() or uasset.stat().st_size == 0:
                    errs.append(f"{d.art_id}: Missing imported Unreal asset {uasset_rel} for {d.rel_path}.")
            results.append(
                LintCheckResult(
                    "LINT-ART-08",
                    "Content/ import readiness & zero placeholders",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(scoped)} deliverable(s) against Content/; {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-09: Outward/upward leaf-card normals on all botanical FBXs
    # ------------------------------------------------------------------
    if should_run("LINT-ART-09", matchers):
        if not foliage_items:
            results.append(LintCheckResult("LINT-ART-09", "Botanical leaf-card outward/upward normal orientation", "SKIP", "No botanical FBXs in scope"))
        else:
            errs = []
            metrics: List[str] = []
            for d in foliage_items:
                if d.rel_path not in fbx_cache:
                    errs.append(f"{d.rel_path}: Missing botanical FBX.")
                    continue
                _, ext = fbx_cache[d.rel_path]
                err_msg, metric = check_foliage_leaf_normals(d.rel_path, ext)
                if metric:
                    metrics.append(metric)
                if err_msg:
                    errs.append(err_msg)
            results.append(
                LintCheckResult(
                    "LINT-ART-09",
                    "Botanical leaf-card outward/upward normal orientation",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(foliage_items)} botanical FBX(s) [{', '.join(metrics)}]; {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-10: Buildable clearing flatness & steep-slope hydraulic gully relief (v0.1.1)
    # ------------------------------------------------------------------
    if should_run("LINT-ART-10", matchers):
        check_terrain_10 = not paths or any("Terrain" in p for p in paths)
        if not check_terrain_10:
            results.append(
                LintCheckResult(
                    "LINT-ART-10",
                    "Buildable clearing flatness & slope gully relief",
                    "SKIP",
                    "No terrain paths in scope",
                )
            )
        else:
            t10_errs, t10_summary = check_clearing_slopes_and_gullies(repo, terrain_cache=terrain_cache)
            results.append(
                LintCheckResult(
                    "LINT-ART-10",
                    "Buildable clearing flatness & slope gully relief",
                    "PASS" if not t10_errs else "FAIL",
                    f"{t10_summary}; {len(t10_errs)} error(s)",
                    t10_errs,
                )
            )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Staging & Asset Pipeline Linter (LINT-ART-01..10).")
    parser.add_argument("--spec", default="docs/specs/v0.1.3-technical-spec.md", help="Technical spec path")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="Repository root")
    parser.add_argument("--paths", nargs="*", default=None, help="Optional scoped paths/directories")
    parser.add_argument("--filter", default=None, help="Optional regex or comma-separated filter on check IDs")
    parser.add_argument("--require-imported", action="store_true", help="Enforce LINT-ART-08 Content/ .uasset checks")
    parser.add_argument(
        "--allow-legacy-fill",
        action="store_true",
        help="Grandfather pre-v0.1.4 2D painted botanical cards above strict airy fill windows (DEC-061).",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    spec_path = Path(args.spec) if Path(args.spec).is_absolute() else (repo / args.spec)
    if not spec_path.is_file():
        print(f"ERROR: Spec file not found: {spec_path}", file=sys.stderr)
        return 2

    results = run_lint(
        repo=repo,
        spec_path=spec_path,
        paths=args.paths,
        filter_expr=args.filter,
        require_imported=args.require_imported,
        allow_legacy_fill=args.allow_legacy_fill,
    )

    any_fail = any(r.status == "FAIL" for r in results)
    if args.format == "json":
        payload = {
            "decision": "FAIL" if any_fail else "PASS",
            "checks": [
                {
                    "id": r.check_id,
                    "title": r.title,
                    "status": r.status,
                    "summary": r.summary,
                    "errors": r.errors,
                }
                for r in results
            ],
        }
        print(json.dumps(payload, indent=2))
    else:
        print("=== LINT-ART Staging Validation ===")
        for r in results:
            print(f"[{r.status:4s}] {r.check_id}: {r.title} — {r.summary}")
            for err in r.errors:
                print(f"       - {err}")
        print(f"Decision: {'FAIL' if any_fail else 'PASS'}")

    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
