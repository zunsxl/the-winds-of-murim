#!/usr/bin/env python3
"""Staging & Asset Pipeline Linter (LINT-ART-01 through LINT-ART-12), SJ022 and earlier.

Usage:
  python tools/art/lint_art.py [--spec docs/specs/v0.2.0-technical-spec.md]
                               [--paths Staging/Meshes Staging/Textures Staging/UI]
                               [--filter LINT-ART-01,LINT-ART-02,LINT-ART-03,LINT-ART-04]
                               [--require-imported] [--format text|json]
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
import re
import struct
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from PIL import Image
from scipy.ndimage import binary_closing, gaussian_filter, label, laplace

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
for _p in (GATES_ROOT, REPO_ROOT / 'tools/city', REPO_ROOT / 'tools', REPO_ROOT / 'tools/art', REPO_ROOT / 'tools/terrain'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from generate_home_valley import (  # noqa: E402
    TERRAIN_MASKS_V011, clearing_pads, compute_steep_slope_fft_ratio,
    pad_metrics, sample_fluvial_channel_field,
)
import generate_shuangjin_terrain as shuangjin  # noqa: E402
import shuangjin_common as sj  # noqa: E402
from shuangjin_v3_geom import project_to_polyline  # noqa: E402
from pack_pbr_maps import compute_autocorr_and_mirror  # noqa: E402
from terrain_spline import (  # noqa: E402
    DEFAULT_KS_MIN_M,
    catmull_rom_samples,
    compute_sinuosity_index,
    evaluate_perturbed_channel,
    evaluate_pool_confluence_sdf,
    poly_smin,
    pool_norm_radius,
)

from gates.art_quality_gate import (  # noqa: E402
    BARK_WRAP_SLOT_RE as WRAP_MATERIAL_NAME_RE,
    FBX_MAGIC,
    FOLIAGE_CLAMP_SLOT_RE as CLAMP_MATERIAL_NAME_RE,
    get_wrap_texel_density_band,
    WRAP_UV_ANISOTROPY_MAX,
    ArtDeliverable,
    _parse_fbx_nodes,
    _parse_max_materials,
    inspect_fbx,
    inspect_font,
    inspect_png,
    parse_art_contract,
    run_art_quality_gate,
    triangle_uv_anisotropy,
    ue_asset_path_for,
    weighted_median,
)

REQUIRED_EXTRA_GLYPHS = (0x00B7, 0x2014, 0x00D7)  # '·', '—', '×'
COLLISION_PREFIX_RE = re.compile(r"^(UCX|UBX|UCP|USP)_", re.IGNORECASE)
SPEC_COLLISION_RE = re.compile(r"\b((?:UCX|UBX|UCP|USP)_[A-Za-z0-9_]+(?:\.\.NN)?)\b")
METAL_SHEETS = {
    'T_Arch_SongJoineryTrim_ORM.png', 'T_Door_HardwareTrim_ORM.png',
    'T_Landmark_CenterpieceProps_ORM.png', 'T_Interior_TextilesCeramics_ORM.png',
    'T_Props_StreetDressing_ORM.png', 'T_Light_LanternFixtures_ORM.png',
}
CITY_HEIGHT_SHEETS = {
    'T_Arch_RoofClayTile_D.png', 'T_Arch_StoneAshlar_D.png', 'T_Arch_PaleShrineStone_D.png',
    'T_Waterfront_CanalMasonry_D.png',
    *(f'T_ShuangjinGround_{name}_D.png' for name in (
        'WharfDirt', 'CanalFlagstone', 'CivicSlate', 'TeahousePaver', 'TerraceCobble', 'ShrineStone')),
}


# v0.1.4 Phase C Quantitative Thresholds (docs/specs/v0.1.4-technical-spec.md, DEC-061..DEC-065)
DIELECTRIC_P05_MIN_SRGB = 32.0
DIELECTRIC_P95_MAX_SRGB = 238.0
DIRECTIONAL_BIAS_MAX_PCT = 8.0
SEAMLESS_EDGE_RMSE_MAX = 12.0
BORDER_LAPLACIAN_RATIO_MIN = 0.65
BORDER_BAND_PX = 64
AUTOCORR_PEAK_MAX = 0.42
MIRROR_CORR_MAX = 0.45
CLAMP_UV0_MIN = 0.002
CLAMP_UV0_MAX = 0.998
BOTANICAL_SKY_GAP_MIN_PCT = 8.0
BOTANICAL_FILL_WINDOWS: Dict[str, Tuple[float, float]] = {
    "pine": (28.0, 48.0),
    "bamboo": (24.0, 36.0),
    "deciduous": (26.0, 46.0),
    "willow": (26.0, 46.0),
}
RETIRED_STAGING_TEXTURES: Tuple[str, ...] = (
    "Staging/Textures/Foliage/T_Bamboo_CulmLeaf_D.png",
    "Staging/Textures/Foliage/T_Bamboo_CulmLeaf_N.png",
    "Staging/Textures/Foliage/T_Bamboo_CulmLeaf_ORM.png",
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


def is_height_alpha_albedo(d: ArtDeliverable) -> bool:
    """Return True for World _D.png textures contracted to store linear height/displacement in Alpha.

    Covers legacy terrain/rocks and the ten Shuangjin displacement sets.
    """
    return (
        d.kind == "texture"
        and d.texture_rule is not None
        and d.texture_rule.channels == "RGBA"
        and d.filename.endswith("_D.png")
        and (
            d.rel_path.startswith("Staging/Textures/Ground/")
            or d.rel_path == "Staging/Textures/Rocks/T_Rock_Mountain_D.png"
            or d.filename in CITY_HEIGHT_SHEETS
        )
    )


def is_translucency_alpha_albedo(d: ArtDeliverable) -> bool:
    return d.kind == 'texture' and d.filename == 'T_Arch_LatticeScreen_D.png'


is_ground_height_albedo = is_height_alpha_albedo


def validate_height_alpha(fp: Path, rel_path: str) -> Optional[str]:
    """Verify a height-alpha _D.png (Ground/*_D or T_Rock_Mountain_D) has a non-flat 8-bit RGBA Alpha channel."""
    with Image.open(fp) as im_g:
        if im_g.mode != "RGBA":
            return f"{rel_path}: Expected 8-bit RGBA for height-alpha albedo, got mode {im_g.mode}."
        alpha = np.asarray(im_g.getchannel("A"), dtype=np.float32)
    a_min = float(alpha.min())
    a_max = float(alpha.max())
    a_span = a_max - a_min
    a_std = float(alpha.std())
    if a_span < 16.0 or a_std < 5.0:
        return (
            f"{rel_path}: _D.A linear height channel is flat/degenerate "
            f"(min={a_min:.0f}, max={a_max:.0f}, span={a_span:.1f}, std={a_std:.2f}; require span>=16, std>=5)."
        )
    return None


validate_ground_height_alpha = validate_height_alpha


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
    front_axis: Optional[int] = None
    transformed_nodes: List[str] = field(default_factory=list)
    sockets_cm: Dict[str, tuple] = field(default_factory=dict)
    uv_layer_count: int = 0
    uv_layers_bounds: List[Tuple[float, float, float, float]] = field(default_factory=list)
    uv0_per_corner: List[Tuple[float, float]] = field(default_factory=list)
    uv1_per_corner: List[Tuple[float, float]] = field(default_factory=list)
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
                        if pnode.name == 'P' and len(pnode.props) >= 5 and pnode.props[0] == 'FrontAxis':
                            ext.front_axis = pnode.props[4]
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
            if obj.name == 'Model':
                name = str(obj.props[1]).split('\x00',1)[0]
                socket = name.startswith('SOCKET_') and obj.props[2] == 'Null'
                if socket:
                    if name in ext.sockets_cm:
                        raise ValueError(f'{name}: duplicate socket')
                    ext.sockets_cm[name] = (0,0,0)
                for props in obj.children:
                    if props.name != 'Properties70':
                        continue
                    for p in props.children:
                        if p.name != 'P' or len(p.props) < 7:
                            continue
                        if socket and p.props[0] == 'Lcl Translation':
                            ext.sockets_cm[name] = tuple(p.props[4:7])
                            continue
                        if p.props[0] in ('Lcl Translation', 'Lcl Rotation', 'Lcl Scaling', 'GeometricTranslation',
                                         'GeometricRotation', 'GeometricScaling', 'RotationPivot', 'ScalingPivot'):
                            expected = 1 if p.props[0].endswith('Scaling') else 0
                            if not np.allclose(p.props[4:7], expected, atol=1e-5):
                                ext.transformed_nodes.append(str(p.props[0]))
                continue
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
                # A duplicate must fail validation rather than overwrite the first hull.
                if hull_key in ext.collision_hulls:
                    hull_key = f'{hull_key} (duplicate)'
                ext.collision_hulls[hull_key] = (verts, polys)
                continue

            ext.render_verts_m = verts
            ext.render_polys = polys
            ext.render_poly_indices = raw_poly_idx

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
                        if layer_idx in (0, 1):
                            pairs = list(zip(us, vs))
                            invalid = (math.nan, math.nan)
                            if uv_idx is not None:
                                pairs = [pairs[i] if 0 <= i < len(pairs) else invalid for i in uv_idx]
                            if uv_mapping == "ByVertice":
                                pairs = [pairs[i] if 0 <= i < len(pairs) else invalid for i in raw_poly_idx]
                            dest = ext.uv0_per_corner if layer_idx == 0 else ext.uv1_per_corner
                            dest.extend(pairs)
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
        if m < 3 or len(set(poly)) != m or min(poly) < 0 or max(poly) >= len(verts):
            return False, "invalid face indices"
        for i in range(m):
            a, b = poly[i], poly[(i + 1) % m]
            key = (a, b) if a < b else (b, a)
            edge_counts[key] = edge_counts.get(key, 0) + 1
    bad_edges = sum(c != 2 for c in edge_counts.values())
    if bad_edges or len(verts) - len(edge_counts) + len(polys) != 2:
        return False, f"hull is not a closed manifold ({bad_edges} invalid edges)"

    pts = np.asarray(verts, dtype=np.float64)
    center = pts.mean(axis=0)
    span = max(float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0))), 1e-4)
    if not np.isfinite(pts).all() or np.linalg.matrix_rank(pts - center) < 3:
        return False, "non-finite or flat hull"
    # Only allow float32 round-off, not the engine's separate bounds tolerance.
    tol = span * 1e-5

    for poly in polys:
        p0, p1, p2 = pts[poly[0]], pts[poly[1]], pts[poly[2]]
        normal = np.cross(p1 - p0, p2 - p0)
        nlen = float(np.linalg.norm(normal))
        if nlen < 1e-12:
            return False, "degenerate hull face"
        normal /= nlen
        if float(np.dot(normal, p0 - center)) < 0.0:
            normal = -normal
        signed = np.dot(pts - p0, normal)
        if np.abs(signed[list(poly)]).max() > tol:
            return False, "non-planar hull face"
        if float(signed.max()) > tol:
            return False, f"hull fails convexity (max plane protrusion {float(signed.max()):.4f} m)"

    return True, "ok"


def parse_expected_collisions(spec_text: str) -> Dict[str, List[str]]:
    """Preserve literal single hulls and _01..NN runs from authoritative model rows."""
    mapping: Dict[str, List[str]] = {}
    for rel, line in parse_spec_model_rows(spec_text).items():
        hulls = SPEC_COLLISION_RE.findall(line)
        if hulls:
            mapping[rel] = hulls
    return mapping


def collision_errors(path, required, hulls):
    errors = []
    expected = set()
    for token in required:
        if token.endswith('_01..NN'):
            prefix = token.removesuffix('01..NN')
            count = sum(bool(re.fullmatch(re.escape(prefix) + r'\d{2,}', key)) for key in hulls)
            expected.update(f'{prefix}{i:02d}' for i in range(1, max(count, 1) + 1))
        else:
            expected.add(token)
    for name in sorted(expected - hulls.keys()):
        errors.append(f'{path}: Missing contracted collision hull {name}.')
    for name, (points, faces) in hulls.items():
        if name not in expected:
            errors.append(f'{path}: Unexpected collision hull {name}.')
        valid, reason = is_hull_closed_and_convex(points, faces)
        if not valid:
            errors.append(f'{path}: Collision hull {name} invalid: {reason}.')
    return errors


def parse_expected_rock_embeds(spec_text: str) -> Dict[str, float]:
    """Extract per-row below-origin embed depths for rocks, waterfront and vessels."""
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
    """Map staged FBX rel_path -> Art Delivery Contract table row text for per-row rule extraction."""
    rows: Dict[str, str] = {}
    for line in spec_text.splitlines():
        if ".fbx`" not in line.lower():
            continue
        # Prefer authoritative Art Delivery Contract table rows (`| `path.fbx` | ...`) so later
        # ticket-table prose mentioning the same `.fbx` never overwrites its contract row.
        m_table = re.match(r"^\|\s*`([^`]+?\.fbx)`\s*\|", line.strip(), re.IGNORECASE)
        if m_table:
            rows[m_table.group(1).strip()] = line
            continue
        m_fbx = re.search(r"`([^`]+?\.fbx)`", line, re.IGNORECASE)
        if m_fbx:
            rel = m_fbx.group(1).strip()
            if rel not in rows:
                rows[rel] = line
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
        "T_Leaf_Bamboo_ORM",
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
    translucency_in_alpha: bool = False,
) -> Tuple[List[str], Dict[str, float]]:
    """LINT-ART-03: verify dielectric sRGB p05 >= 32, p95 <= 238, and <= 8% top-vs-bottom bias on Wrap tiles."""
    errs: List[str] = []
    if arr.ndim != 3 or arr.shape[2] < 3:
        return [f"{rel_path}: Expected 3- or 4-channel RGB/RGBA albedo, got shape {arr.shape}."], {}

    rgb = arr[..., :3].astype(np.float32)
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    if translucency_in_alpha and (arr.shape[2] != 4 or not np.ptp(arr[..., 3])):
        errs.append(f'{rel_path}: Missing or constant paper translucency alpha.')
    if arr.shape[2] == 4 and not (height_in_alpha or translucency_in_alpha):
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
        # Trim bands and compass divisions intentionally repeat in X, and Y
        # clamps. Measure sharpness only at the wrapped pair of borders.
        band = min(BORDER_BAND_PX, arr_raw.shape[1] // 4)
        if band >= 8:
            signal = arr_raw.astype(np.float32)
            if signal.ndim == 3:
                signal = signal.mean(axis=2)
            sharp = laplace(signal)
            interior = float(sharp[:, band:-band].var())
            edges = np.concatenate((sharp[:, :band], sharp[:, -band:]), axis=1)
            metrics['lap_ratio'] = float(edges.var()) / max(interior, 1e-6)
            if interior > 1e-3 and metrics['lap_ratio'] < BORDER_LAPLACIAN_RATIO_MIN:
                errs.append(f'{rel_path}: Blurry left-right {band}px seam (Laplacian ratio {metrics["lap_ratio"]:.3f}).')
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
) -> Tuple[List[str], str]:
    """LINT-ART-04: validate strict species airy botanical fill window & >= 8% internal sky-gap aperture (--allow-legacy-fill retired)."""
    errs: List[str] = []
    if arr_rgba.ndim != 3 or arr_rgba.shape[2] != 4:
        return [f"{rel_path}: Expected RGBA botanical cutout, got shape {arr_rgba.shape}."], ""

    alpha = arr_rgba[:, :, 3] >= 128
    h, w = alpha.shape
    sp_key = species.lower()
    if sp_key not in BOTANICAL_FILL_WINDOWS:
        raise ValueError(f"Unknown botanical species '{species}' (expected one of {sorted(BOTANICAL_FILL_WINDOWS)}).")

    lo_fill, hi_fill = BOTANICAL_FILL_WINDOWS[sp_key]
    regions: List[Tuple[str, np.ndarray]] = []
    if sp_key == "willow":
        sw = w // 4
        regions.extend([(f"Strip{i + 1}", alpha[:, i * sw : (i + 1) * sw]) for i in range(4)])
    else:
        # 2x2 botanical cutout quadrants (Pine, Deciduous, separated T_Leaf_Bamboo)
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
            errs.append(
                f"{rel_path} [{rname}]: {sp_key} opaque fill {fill_pct:.1f}% outside "
                f"airy window [{lo_fill:.0f}%, {hi_fill:.0f}%]."
            )
        if gap_pct < BOTANICAL_SKY_GAP_MIN_PCT:
            errs.append(
                f"{rel_path} [{rname}]: {sp_key} internal sky-gap aperture {gap_pct:.1f}% < "
                f"{BOTANICAL_SKY_GAP_MIN_PCT:.0f}% minimum."
            )

    tag = Path(rel_path).name if rel_path else sp_key
    note = f"{tag} fill=[{min(fills):.1f}..{max(fills):.1f}%] sky_gap=[{min(gaps):.1f}..{max(gaps):.1f}%]"
    return errs, note


def classify_fbx_material_slots(
    ext: FbxExtendedInfo,
    rel_path: str,
    spec_row_text: str = "",
    allow_wrap_uv0: bool = False,
) -> Dict[int, str]:
    """Classify each FBX material slot index as 'Wrap' or 'Clamp' per DEC-061."""
    slot_count = max(len(ext.material_names), (max(ext.poly_material_indices) + 1) if ext.poly_material_indices else 1)
    is_tree = any(tok in rel_path.lower() for tok in ("sm_tree_", "sm_bamboo_"))
    row_allows_wrap = allow_wrap_uv0 or bool(re.search(r"\bwrap\b", spec_row_text, re.IGNORECASE))

    modes: Dict[int, str] = {}
    for idx in range(slot_count):
        mname = ext.material_names[idx] if idx < len(ext.material_names) else ""
        # ART-007 samples the seamless Mountain set; ART-017 uses the same
        # master but is mapped to quadrants of the Clamp debris atlas.
        if "SM_Rock_" in rel_path or "SM_StreamRibbon_" in rel_path:
            modes[idx] = "Wrap"
        elif 'Shuangjin/' in rel_path and mname.endswith(('Wrap','WrapDry')):
            modes[idx] = 'Wrap'
        elif 'Shuangjin/' in rel_path and mname.endswith(('Clamp','ClampDry')):
            modes[idx] = 'Clamp'
        elif CLAMP_MATERIAL_NAME_RE.search(mname):
            modes[idx] = "Clamp"
        elif 'Shuangjin/' in rel_path and re.search(r'lattice|hardware|ceramics|carvedrelief|centerpiece|streetdressing|vesselscanvas|lanternfixtures|glow', mname, re.I):
            modes[idx] = 'Clamp'
        elif WRAP_MATERIAL_NAME_RE.search(mname):
            modes[idx] = "Wrap"
        elif is_tree and slot_count >= 2:
            modes[idx] = "Wrap" if idx == 0 else "Clamp"
        elif row_allows_wrap and (slot_count == 1 or ('Shuangjin/' in rel_path and 'Wrap' in spec_row_text and 'Clamp' not in spec_row_text)):
            modes[idx] = "Wrap"
        else:
            modes[idx] = "Clamp"
    return modes


def validate_fbx_slot_uvs(
    ext: FbxExtendedInfo,
    rel_path: str,
    spec_row_text: str = "",
    texture_size_px: Optional[int] = None,
    allow_wrap_uv0: bool = False,
) -> List[str]:
    """LINT-ART-06: enforce Clamp margins and per-contract Wrap texel density/anisotropy."""
    errs: List[str] = []
    if not ext.uv0_per_corner or not ext.render_polys:
        return [f"{rel_path}: Missing UV0 coordinates or polygon topology for LINT-ART-06 UV check."]

    slot_modes = classify_fbx_material_slots(
        ext,
        rel_path,
        spec_row_text=spec_row_text,
        allow_wrap_uv0=allow_wrap_uv0,
    )
    verts = ext.render_verts_m
    uvs = ext.uv0_per_corner
    if len(uvs) != sum(map(len, ext.render_polys)) or not np.isfinite(uvs).all():
        return [f"{rel_path}: Incomplete or non-finite corner UV0."]
    poly_mats = ext.poly_material_indices or [0] * len(ext.render_polys)
    if len(poly_mats) != len(ext.render_polys) or min(poly_mats) < 0 or max(poly_mats) >= max(1, len(ext.material_names)):
        return [f"{rel_path}: Invalid UV0 material mapping."]
    wrap_slots = {i for i in set(poly_mats) if slot_modes[i] == 'Wrap'}

    clamp_oob_by_slot: Dict[int, Tuple[float, float, float, float]] = {}
    wrap_td_samples: Dict[int, List[Tuple[float, float]]] = {}
    wrap_aniso_samples: Dict[int, List[Tuple[float, float]]] = {}

    cursor = 0
    for poly_idx, poly in enumerate(ext.render_polys):
        plen = len(poly)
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
        elif mode == "Wrap" and plen == 3 and verts:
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
            if not math.isfinite(area3d) or area_uv == 0.0:
                return [f'{rel_path}: Invalid or collapsed Wrap mapping on triangle {poly_idx}.']

            mname = ext.material_names[slot] if slot < len(ext.material_names) else ""
            if texture_size_px is not None:
                tex_sz = float(texture_size_px)
            elif 'Shuangjin/Water/' in rel_path or 'Shuangjin/Lighting/' in rel_path:
                tex_sz = 1024.0
            elif "bark" in mname.lower() or any(t in rel_path.lower() for t in ("sm_tree_", "sm_bamboo_", "sm_streamribbon_")):
                tex_sz = 1024.0
            else:
                tex_sz = 2048.0
            td_pxm = math.sqrt(area_uv / area3d) * tex_sz
            wrap_td_samples.setdefault(slot, []).append((td_pxm, area3d))

            aniso = triangle_uv_anisotropy((e1x, e1y, e1z), (e2x, e2y, e2z), du1, dv1, du2, dv2)
            if aniso is not None:
                wrap_aniso_samples.setdefault(slot, []).append((aniso, area3d))

    for slot, (u_lo, u_hi, v_lo, v_hi) in sorted(clamp_oob_by_slot.items()):
        errs.append(
            f"{rel_path}: Clamp slot {slot} UV0 bounds ({u_lo:.3f}..{u_hi:.3f}, {v_lo:.3f}..{v_hi:.3f}) "
            f"exceed [{CLAMP_UV0_MIN:.3f}, {CLAMP_UV0_MAX:.3f}]."
        )

    for slot in sorted(wrap_slots - (wrap_td_samples.keys() & wrap_aniso_samples.keys())):
        errs.append(f"{rel_path}: Wrap slot {slot} has no measurable UV triangles.")
    for slot, td_pairs in sorted(wrap_td_samples.items()):
        if not td_pairs:
            continue
        td_med = weighted_median(td_pairs)
        low, high = get_wrap_texel_density_band(rel_path, spec_row_text)
        if 'Shuangjin/Streets/' in rel_path:
            low, high = 256, 1024  # LD1 arc-length street ribbons, not macro terrain
        if td_med < low or td_med > high:
            errs.append(
                f"{rel_path}: Wrap slot {slot} world texel density {td_med:.1f} px/m outside "
                f"[{low:.0f}, {high:.0f}] px/m."
            )
    for slot, aniso_pairs in sorted(wrap_aniso_samples.items()):
        if not aniso_pairs:
            continue
        aniso_med = weighted_median(aniso_pairs)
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
        except ValueError as exc:
            raise ValueError('scope escapes repository') from exc
        if '..' in p.parts or rel == '.' or full_p.is_symlink():
            raise ValueError('invalid staging scope')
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
    for prefix in prefixes:
        if not any(d.rel_path == prefix or d.rel_path.startswith(prefix+'/') or
                   (d.kind=='font' and prefix.startswith(d.rel_path+'/')) for d in scoped):
            raise ValueError(f'No contracted files in {prefix}')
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
    for recipe, count in (('SJ0221', 1331), ('SJ0220', 1277), ('SJ0219', 1220), ('SJ0218C', 1108), ('SJ0218B', 1169), ('SJ0218A', 1102),
                          ('SJ0217', 1051), ('SJ0216', 1048), ('SJ0214', 1048), ('SJ0213', 1043),
                          ('SJ0212', 1041), ('SJ022', 1040), ('SJ021', 877)):
        if not any(d.source_rule_text.startswith(recipe+' ') for d in deliverables):
            continue
        if len({d.rel_path for d in deliverables}) != count or len(deliverables) != count or any(
                not d.source_rule_text for d in deliverables):
            raise ValueError(f'Incomplete {recipe} recipe')
        # Generated rules use source_line=0. Retain the inherited row syntax
        # for collision, embed and cap parsing; never index the new document.
        effective_text = '\n'.join(d.source_rule_text for d in deliverables)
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
    streambed_arr: Optional[np.ndarray] = None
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
                if mname == "T_HomeValley_Mask_Streambed.png":
                    streambed_arr = marr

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

    # 2. Full-span [-1250, +575] m carved streambed centerline depth >= 160 cm & PCHIP monotonic Z (v0.1.5 PD-01/PD-02)
    pool_cfg = vars_cfg["naturalPoolMeters"]
    dense = catmull_rom_samples(
        vars_cfg["streamWaypointsMeters"],
        samples_per_seg=20,
        pool_cfg=pool_cfg,
        monotone_z=True,
    )
    pchip_uphill = sum(1 for i in range(len(dense) - 1) if dense[i + 1][2] > dense[i][2] + 1e-9)
    if pchip_uphill > 0:
        errs.append(
            f"ArtSource/Terrain/HomeValley.vars.json: PCHIP spline Z monotonicity violated "
            f"({pchip_uphill} uphill segment(s) with dZ > 0)."
        )

    stream_depths_cm: List[float] = []
    for wx, wy, wz, _hw in dense:
        if -1250.0 <= wx <= 575.0:
            col = int(round(wx + half_ext_m))
            row = int(round(wy + half_ext_m))
            if 0 <= row < h and 0 <= col < w:
                stream_depths_cm.append((wz - float(height_m[row, col])) * 100.0)
    min_stream_cm = min(stream_depths_cm) if stream_depths_cm else 0.0
    mean_stream_cm = float(np.mean(stream_depths_cm)) if stream_depths_cm else 0.0
    if not stream_depths_cm or min_stream_cm < 160.0:
        errs.append(
            f"Staging/Terrain/T_HomeValley_H16.png: Minimum full-span [-1250, +575] m carved streambed centerline "
            f"depth {min_stream_cm:.1f} cm < 160.0 cm required."
        )

    # 3. Natural Pool basin depth >= 220 cm at (-340 m, +210 m)
    pcol = int(round(float(pool_cfg["centerX"]) + half_ext_m))
    prow = int(round(float(pool_cfg["centerY"]) + half_ext_m))
    pool_patch = height_m[max(0, prow - 5) : min(h, prow + 6), max(0, pcol - 5) : min(w, pcol + 6)]
    pool_depth_cm = (float(pool_cfg["waterSurfaceZ"]) - float(pool_patch.min())) * 100.0
    if pool_depth_cm < 220.0:
        errs.append(
            f"Staging/Terrain/T_HomeValley_H16.png: Natural Pool center depth {pool_depth_cm:.1f} cm < 220.0 cm required."
        )

    # 4. Zero dry streambed mask upstream of closed NE springhead grotto pocket (Mask_Streambed[X > +602 m] == 0)
    spring_cfg = vars_cfg.get("springheadGrottoMeters", {})
    cutoff_x_m = float(spring_cfg.get("zeroMaskCutoffXM", 602.0))
    upstream_sb_max = -1
    if streambed_arr is not None:
        col_gt_cutoff = int(math.floor(cutoff_x_m + half_ext_m)) + 1
        if col_gt_cutoff < w:
            upstream_sb_max = int(streambed_arr[:, col_gt_cutoff:].max())
            if upstream_sb_max != 0:
                errs.append(
                    f"Staging/Terrain/T_HomeValley_Mask_Streambed.png: Expected 0 dry streambed mask upstream of "
                    f"X > +{cutoff_x_m:.0f} m, got max={upstream_sb_max}."
                )

    info = (
        f"masks={masks_ok}/10, flowmap={'ok' if flowmap_ok else 'fail'}, "
        f"FFT_6_14m={fft_ratio:.3f}x (<3.0x), "
        f"stream_depth_fullspan={min_stream_cm:.1f}..{mean_stream_cm:.1f}cm (>=160cm), "
        f"pool_depth={pool_depth_cm:.1f}cm (>=220cm), "
        f"pchip_uphill={pchip_uphill}, upstream_sb_gt{cutoff_x_m:.0f}m={upstream_sb_max}"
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

    # Evaluate only staged core pixels; recompute signed bank distances from
    # the perturbed spline and smooth pool union, not the preview or a mask EDT.
    pads = terrain_cache.vars_cfg.get('clearingPads')
    pad_summary = []
    if pads != clearing_pads():
        errs.append('LINT-ART-10: clearingPads must match the four locked named footprints and 18 m setback.')
    elif clear_core.any():
        rows, cols = np.nonzero(clear_core)
        world_x = cols.astype(np.float32) * terrain_cache.spacing_m - terrain_cache.half_ext_m
        world_y = rows.astype(np.float32) * terrain_cache.spacing_m - terrain_cache.half_ext_m
        distance = sample_fluvial_channel_field(world_x, world_y, terrain_cache.vars_cfg)['d_water']
        pad_summary.append(f'aggregate_min_water={distance.min():.2f}m')
        try:
            for name, _, mean, p95, setback in pad_metrics(
                pads, rows, cols, height_m[clear_core], slope_deg[clear_core], distance
            ):
                metrics = f'{name}: mean={mean:.2f}deg p95={p95:.2f}deg min_water={setback:.2f}m'
                pad_summary.append(metrics)
                if not (mean <= 4.5 and p95 <= 6.0 and setback >= 18.0):
                    errs.append(f'LINT-ART-10: {metrics} (require <=4.5deg, <=6deg, >=18m).')
        except ValueError as exc:
            errs.append(f'LINT-ART-10: {exc}')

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

    # 3. River sinuosity SI >= 1.18 (full-valley & upper-to-pool) + PCHIP monotonic Z & pool leveling (v0.1.5 PD-02)
    vars_cfg = terrain_cache.vars_cfg
    half_ext_m = terrain_cache.half_ext_m
    waypoints = vars_cfg["streamWaypointsMeters"]
    pool_cfg = vars_cfg["naturalPoolMeters"]
    dense = catmull_rom_samples(waypoints, samples_per_seg=24, pool_cfg=pool_cfg, monotone_z=True)
    si_full = compute_sinuosity_index(dense)
    si_upper = compute_sinuosity_index(dense, x_min=-340.0, x_max=585.0)
    if si_full < 1.18:
        errs.append(f"LINT-ART-10: Full-valley river sinuosity SI={si_full:.4f} < 1.18 minimum.")
    if si_upper < 1.18:
        errs.append(f"LINT-ART-10: Upper-to-pool river sinuosity SI={si_upper:.4f} < 1.18 minimum.")

    pchip_uphill = sum(1 for i in range(len(dense) - 1) if dense[i + 1][2] > dense[i][2] + 1e-9)
    if pchip_uphill > 0:
        errs.append(f"LINT-ART-10: PCHIP spline Z monotonicity violated ({pchip_uphill} uphill dZ > 0 segment(s)).")

    pool_z = float(pool_cfg["waterSurfaceZ"])
    level_r_in = float(pool_cfg.get("levelRadiusMax", 1.25))
    pool_level_err = max(
        (abs(wz - pool_z) for wx, wy, wz, _hw in dense if pool_norm_radius(wx, wy, pool_cfg) <= level_r_in),
        default=0.0,
    )
    if pool_level_err > 1e-4:
        errs.append(
            f"LINT-ART-10: Natural Pool PCHIP leveling drift {pool_level_err:.5f} m > 1e-4 m across pool_r <= {level_r_in}."
        )

    # 4. C1 poly_smin Natural Pool confluence smoothness (k_smin >= 18 m, C1 derivative < 1e-4, 0 dry V-cusp wedges)
    k_smin = float(pool_cfg.get("confluenceSminRadiusM", DEFAULT_KS_MIN_M))
    if k_smin < 18.0:
        errs.append(f"LINT-ART-10: Natural Pool confluenceSminRadiusM={k_smin:.2f} m < 18.0 m minimum.")
    eps = 1e-6
    for seam_u in (-k_smin, k_smin):
        f_m = poly_smin(10.0 + seam_u - eps, 10.0, k_smin)
        f_0 = poly_smin(10.0 + seam_u, 10.0, k_smin)
        f_p = poly_smin(10.0 + seam_u + eps, 10.0, k_smin)
        c1_jump = abs(((f_p - f_0) - (f_0 - f_m)) / eps)
        if c1_jump > 1e-4:
            errs.append(f"LINT-ART-10: poly_smin C1 derivative jump {c1_jump:.6f} > 1e-4 at |d_p - d_s| == {k_smin:.1f} m.")

    seed = int(vars_cfg.get("seed", 20260101))
    ch_full = evaluate_perturbed_channel(waypoints, samples_per_seg=18, pool_cfg=pool_cfg, seed=seed)
    px0 = float(pool_cfg["centerX"])
    py0 = float(pool_cfg["centerY"])
    local_ch = [s for s in ch_full if math.hypot(s["x"] - px0, s["y"] - py0) <= 220.0] or ch_full
    h_rows, h_cols = height_m.shape
    junction_total = 0
    dry_cusps = 0
    min_junc_depth_cm = 1e9
    for wy_i in range(int(py0 - 105), int(py0 + 106), 2):
        for wx_i in range(int(px0 - 115), int(px0 + 116), 2):
            sdf = evaluate_pool_confluence_sdf(
                float(wx_i),
                float(wy_i),
                local_ch,
                pool_cfg,
                k_smin=k_smin,
                springhead_pocket=False,
            )
            if abs(sdf["d_pool"]) <= 2.5 and abs(sdf["d_stream"]) <= 2.5:
                junction_total += 1
                col = int(round(wx_i + half_ext_m))
                row = int(round(wy_i + half_ext_m))
                if 0 <= row < h_rows and 0 <= col < h_cols:
                    depth_cm = (pool_z - float(height_m[row, col])) * 100.0
                    min_junc_depth_cm = min(min_junc_depth_cm, depth_cm)
                    if sdf["d_water"] > -2.5 or depth_cm < 15.0:
                        dry_cusps += 1
    if junction_total == 0:
        errs.append("LINT-ART-10: Found 0 Natural Pool confluence junction points for poly_smin smoothness check.")
    elif dry_cusps > 0:
        errs.append(
            f"LINT-ART-10: Detected {dry_cusps}/{junction_total} unsmoothed V-cusp junction point(s) at Natural Pool mouths "
            f"(min carved junction depth={min_junc_depth_cm:.1f} cm; require >= 15.0 cm & d_water <= -2.5 m)."
        )

    summary = (
        f"clearing_cov={clear_pct:.2f}%, mean_slope={mean_slope:.2f}deg (<=4.5), "
        f"p95_slope={p95_slope:.2f}deg (<=6.0), gully_std={gully_std:.3f}m, "
        f"gully_p95={gully_p95:.3f}m, FFT={fft_ratio:.3f}x (<3.0x), "
        f"SI_full={si_full:.3f}/SI_upper={si_upper:.3f} (>=1.18), "
        f"pchip_uphill={pchip_uphill}, smin_cusps={dry_cusps}/{junction_total} "
        f"(min_junc_depth={min_junc_depth_cm:.1f}cm); " + '; '.join(pad_summary)
    )
    return errs, summary


def check_foliage_atlas_fill(repo: Path) -> Tuple[List[str], str]:
    """LINT-ART-04 strict airy botanical fill windows & sky-gap aperture (--allow-legacy-fill retired in v0.1.4)."""
    errs: List[str] = []
    notes: List[str] = []

    species_atlases = (
        ("pine", "Staging/Textures/Foliage/T_Leaf_Pine_D.png"),
        ("bamboo", "Staging/Textures/Foliage/T_Leaf_Bamboo_D.png"),
        ("deciduous", "Staging/Textures/Foliage/T_Leaf_Deciduous_D.png"),
        ("willow", "Staging/Textures/Foliage/T_Leaf_Willow_D.png"),
    )
    for species, staged_rel in species_atlases:
        tex_p = repo / staged_rel
        if not tex_p.is_file():
            errs.append(f"{staged_rel}: Missing 3D-baked botanical cutout atlas.")
            continue
        with Image.open(tex_p) as im_bot:
            arr = np.asarray(im_bot.convert("RGBA"))
        s_errs, s_note = check_botanical_fill_array(
            arr,
            species,
            rel_path=staged_rel,
        )
        errs.extend(s_errs)
        if s_note:
            notes.append(s_note)

    return errs, "; ".join(notes)


def check_wind_channels(rel_path: str, ext: FbxExtendedInfo) -> List[str]:
    """Verify actual corner correspondence, not just UV layer count or extrema."""
    indices = ext.render_poly_indices
    colors = ext.color_layers['WindWeights']
    errors = []
    rgba = np.asarray(colors)
    if not indices or rgba.shape != (len(indices), 4) or not np.isfinite(rgba).all() or rgba.min() < 0 or rgba.max() > 1:
        errors.append(f'{rel_path}: WindWeights requires finite normalized RGBA on every corner.')
    elif 'SM_Tree_' in rel_path or 'SM_Bamboo_' in rel_path:
        slots = np.repeat(ext.poly_material_indices, 3)
        if slots.size != len(indices) or not np.allclose(rgba[:, 2], slots, atol=0.02):
            errors.append(f'{rel_path}: WindWeights.B must match bark (0) / leaf (1) slots.')
    elif np.any(rgba[:, 2] < 0.98):
        errors.append(f'{rel_path}: Expected WindWeights.B=1 for foliage/blades.')

    uv = np.asarray(ext.uv1_per_corner)
    if not indices or min(indices) < 0 or max(indices) >= len(ext.render_verts_m):
        errors.append(f'{rel_path}: Invalid vertex indices for UV1 wind-pivot check.')
    elif uv.shape != (len(indices), 2) or not np.isfinite(uv).all() or uv.min() < 0 or uv.max() > 1:
        errors.append(f'{rel_path}: Missing or invalid UV1 wind-pivot/AO corners.')
    else:
        # Inverse check of common_fbx.build_wind_pivot_ao_uv1, in local mesh meters.
        x, y, z = np.asarray(ext.render_verts_m).T
        height = (z - z.min()) / max(np.ptp(z), 1e-4)
        radius = np.hypot(x, y)
        ao = 0.25 + 0.45 * height + 0.30 * radius / max(radius.max(), 1e-4)
        if not np.allclose(uv, np.column_stack((ao, height))[indices], atol=1e-5):
            errors.append(f'{rel_path}: UV1 does not encode macro AO (U) and normalized pivot height (V).')
    return errors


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


def _git_lines(repo, *args):
    return subprocess.check_output(['git', *args], cwd=repo, stdin=subprocess.DEVNULL,
                                   text=True, timeout=90).splitlines()


def check_source_ledger(repo, *, sj021=False, sj022=False):
    """Compare actual bytes after LFS checkout. Do not open paths supplied by a manifest."""
    errors = []
    manifest = shuangjin.read_json(repo / 'ArtSource/NanoBanana_Manifest.json')
    records = manifest['outputs']
    hashes = {row['path']: row['sha256'] for row in records}
    sources = {p.relative_to(repo).as_posix(): p for p in (repo / 'ArtSource/Concepts_2D').rglob('*.png')}
    expected_count = 160 if sj022 else 152 if sj021 else 140
    if sj021 or sj022:
        expected = {p for p in _git_lines(repo,'ls-tree','-r','--name-only',shuangjin.BASELINE,
                                          '--','ArtSource/Concepts_2D') if p.endswith('.png')}
        expected.update(f'ArtSource/Concepts_2D/Shuangjin/Detail/T_SJ_{family}_{suffix}.png'
                        for family in ('Joinery','Trade','Household','Textile','Lettering','Contact')
                        for suffix in ('D','H'))
        if sj022:
            expected.update(f'ArtSource/Concepts_2D/Shuangjin/Connectives/T_SJ_{family}_{suffix}.png'
                            for family in ('ConnectiveStone','WeatheredPlaster','BazaarCloth','CurvedFlagstone')
                            for suffix in ('D','H'))
        if expected != sources.keys():
            errors.append(f'Expected the {expected_count} specified source paths')
    if (manifest['schemaVersion'] != 1 or len(records) != expected_count
            or len(hashes) != len(records) or hashes.keys() != sources.keys()):
        errors.append(f'NanoBanana_Manifest.json: expected one record per source PNG ({expected_count} total).')
    for rel, path in sources.items():
        if (path.is_symlink() or not path.resolve().is_relative_to(repo.resolve()) or path.stat().st_size < 150
                or hashlib.sha256(path.read_bytes()).hexdigest() != hashes.get(rel)):
            errors.append(f'{rel}: source SHA-256 mismatch.')
    # Size is only a prefilter; compare byte hashes even for renamed board copies.
    refs = {}
    for p in (repo / 'docs/references').rglob('*'):
        if p.suffix.lower() in ('.jpg', '.jpeg', '.webp', '.png') and p.is_file():
            refs.setdefault(p.stat().st_size, []).append(p)
    for tree in ('ArtSource/Concepts_2D', 'Staging', 'Content'):
        for path in (repo / tree).rglob('*'):
            if path.is_file() and path.stat().st_size in refs:
                digest = hashlib.sha256(path.read_bytes()).digest()
                if any(hashlib.sha256(p.read_bytes()).digest() == digest for p in refs[path.stat().st_size]):
                    errors.append(f'{path.relative_to(repo)}: copy of a non-shipping reference.')
    return errors


def check_city_terrain(repo, *, dry=False):
    """LINT-ART-05/11. Validate the staged pixels, not just the source recipe."""
    errors = []
    cfg, controls, districts, city = shuangjin.load_inputs(repo / 'ArtSource/Terrain/Shuangjin.vars.json', root=repo)

    def read(name, shape, dtype=np.uint8):
        path = repo / f'Staging/Terrain/T_Shuangjin_{name}.png'
        with Image.open(path) as image:
            arr = np.asarray(image)
            if image.format != 'PNG' or arr.shape != shape or arr.dtype != dtype or 'srgb' in image.info:
                raise ValueError(f'{path.name}: expected linear PNG {shape} {dtype}, got {arr.shape} {arr.dtype}')
        return arr

    shape = (1009, 1009)
    h16 = read('H16', shape, np.uint16)
    if not np.all(h16[:, 0] < 32768) or not np.all(h16[:, -1] > 32768):
        errors.append('H16: western estuary or eastern foothill collar interrupted.')
    if label(h16 < 32768)[1] != 1:
        errors.append('H16: isolated water pocket outside the connected harbor and canals.')
    for reach, canal in cfg['canals'].items():
        points = np.array(canal['pointsM'])
        for start, end in zip(points, points[1:]):
            samples = np.linspace(start, end, int(np.linalg.norm(end - start) * 4) + 2)
            x, y = np.rint(samples.T).astype(int) + 504
            if np.any(h16[y, x] >= 32768):
                errors.append(f'H16: dry obstruction in {reach} canal.')
                break
    if dry:
        rgba = read('Mask_InteriorDry', (2048, 2048, 4))
        if not np.array_equal(rgba, shuangjin.shelter_texture(cfg,city['Cover'])):
            errors.append('InteriorDry: shelter cut, highest 16-bit roof elevation or AO mismatch.')
        grid = np.meshgrid(np.arange(-504.,505), np.arange(-504.,505))
        limits = np.full(shape, np.inf)
        for building in city['Lots']:
            if building['kind'] == 'OpenAir':
                continue
            x, y, z = building['centerCm']
            actual = (int(h16[504 + round(y / 100), 504 + round(x / 100)]) - 32768) * 100 / 128
            if abs(actual - z) > 2.5:
                errors.append(f"{building['id']}: terrain is not seated at the floor.")
            sl, _, hit = shuangjin.lot_field(*grid, building)
            np.minimum(limits[sl], round(32768+128*(z-2)/100), out=limits[sl], where=hit)
        pads = np.isfinite(limits)
        if not np.array_equal(h16[pads], limits[pads]):
            errors.append('Unseated rotated footprint or shared footing')
        links = {r['id']:r for r in city['Links']}
        for row in city['Connectives']:
            if row['subfamily'] in ('OverheadSpan','Paifang','MarketArcade'):
                link = links[row['linkId']]
                minimum = 260 if link['widthCm'] < 500 else 320
                if min(row['headroomClearCm'], link['headroomMinCm']) < minimum:
                    errors.append(f"{row['id']}: insufficient street headroom")
        for room in city['Spaces']:
            a,b,floor,c,d,top = room['clearBoxCm']
            if min(c-a,d-b)<200 or top-floor<320:
                errors.append(f"{room['id']}: clear box below minimum")
        for door in city['Doors']:
            rule = city['DoorsIndex']['variants'][door['variant']]
            if rule['clearWidthCm']<160 or rule['clearHeightCm']<250:
                errors.append(f"{door['doorId']}: aperture below minimum")
        return errors
    total = np.zeros(shape, dtype=np.uint16)
    for layer, district in zip(shuangjin.LAYERS, districts, strict=True):
        weight = read('Mask_' + layer, shape)
        x, y = district['centroidCm']
        if weight[504 + round(y / 100), 504 + round(x / 100)] != 255:
            errors.append(f'{layer}: wrong district centre.')
        total += weight
    if not np.all(total == 255):
        errors.append('Shuangjin layer weights do not sum to 255 at every vertex.')
    for name in ('Flow', 'Cavity', 'Puddle'):
        if not np.ptp(read('Mask_' + name, shape)):
            errors.append(f'Constant Shuangjin {name} mask.')
    flow = read('WaterFlowMap', (1024, 1024, 3))
    if not all(np.ptp(channel) for channel in flow.transpose(2, 0, 1)):
        errors.append('Degenerate Shuangjin flow vectors or speed.')
    contact = read('ContactMap',(2048,2048,4))
    expected = shuangjin.generate(cfg,controls,districts,city)
    paving = read('Mask_PavingExclude', shape)
    if not np.array_equal(np.unique(paving), [0,255]):
        errors.append('PavingExclude: expected binary exclusion and soil values')
    for name, actual in [('H16',h16),('WaterFlowMap',flow),('ContactMap',contact),('Mask_PavingExclude',paving)]:
        if not np.array_equal(expected[name],actual):
            errors.append(f'{name}: field differs from SJ022 layout and controls')
    if not all(np.ptp(channel) for channel in contact.transpose(2,0,1)):
        errors.append('ContactMap: constant distance, shelter or edge field')
    for berth in city['Berths']:
        x,y,_ = berth['centerCm']
        u,v = (np.array([x,y])+50400)*2048//100800
        if contact[v,u,1] or not contact[v,u,3] or h16[504+round(y/100),504+round(x/100)]>=32768:
            errors.append(f"{berth['id']}: missing contact or dry berth")
    return errors


def check_door_pivot(ext, variant, settings):
    """AMurimDoorActor swings a single +X leaf or translates a centred slider."""
    if ext.transformed_nodes or not ext.render_verts_m or len(ext.collision_hulls) != 1:
        return ['Expected applied transforms, one rendered leaf and one UBX.']
    width = settings['clearWidthCm'] / (200 if variant in ('DoubleHinged', 'CourtyardGate') else 100)
    start = -width / 2 if variant == 'SlidingLattice' else 0
    for name, verts in [('render', ext.render_verts_m), ('UBX', next(iter(ext.collision_hulls.values()))[0])]:
        if not verts:
            return [f'Empty {name} leaf.']
        lo, hi = np.min(verts, axis=0), np.max(verts, axis=0)
        if not np.allclose([lo[0], hi[0], lo[2]], [start, start + width, 0], rtol=0, atol=1e-4):
            return [f'{name}: wrong hinge/rail pivot or leaf width; expected X [{start}, {start + width}], Zmin=0.']
        if name == 'UBX' and (abs(lo[1] + hi[1]) > 1e-4 or abs(hi[2] - settings['clearHeightCm'] / 100) > 1e-4):
            return ['UBX not centred on pivot plane or wrong door clearance height.']
    return []


def check_building_clearance(ext, stem):
    """Probe walkable space directly against the architectural UBX collision.

    Flood from the exterior with a doorway-sized swept footprint. Require a
    connected full-height corridor in the core, not just a large exterior AABB.
    Axis-aligned bounds conservatively enclose any rotated boxes. Open-air
    wall/rail pieces have no enclosed room; still inspect their stair runs.
    """
    if not ext.render_verts_m or not ext.collision_hulls or ext.transformed_nodes:
        return ['Missing geometry, missing structural collision or unapplied transforms.']
    boxes = []
    for verts, _ in ext.collision_hulls.values():
        if len(verts) < 4 or not np.isfinite(verts).all():
            return ['Invalid structural hull.']
        boxes.append((np.min(verts, axis=0), np.max(verts, axis=0)))
    lo, hi = np.array(boxes).transpose(1, 0, 2)
    size = hi - lo
    errors = []
    # Consecutive, parallel, rising treads with abutting noses. Exclude isolated
    # plinths and floor slabs; check the transverse width of each step in a run.
    for axis in (0, 1):
        across = 1 - axis
        steps = np.flatnonzero((size[:, axis] >= 0.15) & (size[:, axis] <= 0.65) & (size[:, across] >= 0.7))
        for i in steps:
            rise = np.abs(hi[steps, 2] - hi[i, 2])
            adjacent = np.abs(lo[steps, axis] - hi[i, axis]) < 0.05
            aligned = np.abs(lo[steps, across] - lo[i, across]) < 0.05
            run = steps[adjacent & aligned & (rise >= 0.08) & (rise <= 0.3)]
            if run.size and min(size[i, across], size[run, across].min()) < 2 - 1e-5:
                errors.append('Stair tread clear width below 2 m.')
                break
    # A retaining wall or balcony is not an enclosed room. Archways still
    # need a through-route between the supporting piers.
    if any(k in stem for k in ('Balcony', 'TerraceWall')):
        return errors
    if 'CourtyardWall' in stem or 'AlleyWall' in stem:
        across = int(np.argmax(np.ptp(np.vstack((lo, hi))[:, :2], axis=0)))
        spans = sorted((a[across], b[across]) for a, b in boxes if a[2] < 2.45 - 1e-5 and b[2] > 0.05)
        edge = lo[:, across].min()
        widest = 0.0
        for start, end in spans:
            widest = max(widest, start - edge)
            edge = max(edge, end)
        if widest < 1.6 - 1e-5:
            errors.append('No clear 1.6 x 2.45 m gateway through wall.')
        return errors
    left, right = lo[:, :2].min(axis=0), hi[:, :2].max(axis=0)
    if (right - left > 50).any() or (right - left < 2).any():
        return errors + ['Invalid room footprint.']
    axes = [np.arange(a - 1, b + 1.05, 0.05) for a, b in zip(left, right)]
    # Use the top of the actual ground slab when it is raised above the pivot.
    slabs = (size[:, 0] >= 2) & (size[:, 1] >= 2) & (hi[:, 2] <= 0.5)
    floor = hi[slabs, 2].max(initial=0)

    def clear(width, height):
        free = np.ones(tuple(map(len, axes)), dtype=bool)
        for i in np.flatnonzero((hi[:, 2] > floor + 1e-5) & (lo[:, 2] < floor + height - 1e-5)):
            spans = []
            for axis, coords in enumerate(axes):
                a = np.searchsorted(coords, lo[i, axis] - width / 2 + 1e-5)
                b = np.searchsorted(coords, hi[i, axis] + width / 2 - 1e-5)
                spans.append(slice(a, b))
            free[tuple(spans)] = False
        return free

    paths, _ = label(clear(1.6, 2.45))
    core = tuple(slice(len(a) // 3, 2 * len(a) // 3) for a in axes)
    reachable = paths[core] == paths[0, 0]
    if not reachable.any():
        errors.append('No 1.6 x 2.45 m doorway route to interior.')
    elif not (reachable & clear(2, 3.2)[core]).any():
        errors.append('No connected 2 m corridor with 3.2 m ceiling.')
    return errors


def check_catalog_mesh(ext, row, rule):
    """Use render vertices only, in authored XYZ. No compensation for a bad pivot."""
    verts = np.asarray(ext.render_verts_m, dtype=float)*100
    if verts.ndim != 2 or verts.shape[1] != 3 or not len(verts) or not np.isfinite(verts).all():
        return ['Missing or non-finite render bounds']
    errors = []
    span = np.ptp(verts,axis=0)
    nominal = np.asarray(row['spanCm'])
    tol = np.maximum(1,nominal*0.01)
    if np.any(span > np.asarray(rule.max_span_xyz_m)*100+0.01):
        errors.append(f'Span ceiling exceeded: {span} cm')
    if np.any(abs(span-nominal)>tol):
        errors.append(f'Catalog span {nominal} cm, measured {span} cm')
    bounds = np.stack((verts.min(axis=0),verts.max(axis=0)))
    if ext.transformed_nodes or np.any(abs(bounds-np.reshape(row['boundsCm'],(2,3)))>tol):
        errors.append(f"Catalog pivot/bounds mismatch ({row['pivot']})")
    if row['artId']=='ART-021' and np.max(abs(verts[:,2]))>0.01:
        errors.append('Water not at datum')
    if ext.material_names != row['slots']:
        errors.append(f"Expected ordered slots {row['slots']}, got {ext.material_names}")
    expected = {f"SOCKET_{row['variant']}_{k}":v for k,v in row['sockets'].items()}
    if expected.keys()!=ext.sockets_cm.keys() or any(not np.isfinite(ext.sockets_cm[k]).all() or
            math.dist(ext.sockets_cm[k],v)>1 for k,v in expected.items()):
        errors.append('Missing, unexpected or displaced catalog socket')
    if row['collision']=='UBX':
        for key,(points,_) in ext.collision_hulls.items():
            # A true oriented box has eight combinations of three orthogonal
            # edges at a corner, not merely a convex hull named UBX.
            if not is_oriented_box(points):
                errors.append(f'{key}: not an oriented box')
    return errors


def is_oriented_box(points):
    from itertools import combinations, product
    if len(points)!=8 or not np.isfinite(points).all():
        return False
    p = np.asarray(points)-points[0]
    for edges in combinations(p[1:],3):
        e = np.array(edges)
        lengths = np.linalg.norm(e,axis=1)
        if min(lengths)<=1e-6:
            continue
        unit = e/lengths[:,None]
        if not np.allclose(unit@unit.T,np.eye(3),atol=1e-4):
            continue
        corners = np.array(list(product((0,1),repeat=3)))@e
        if np.max(np.min(np.linalg.norm(corners[:,None]-p,axis=2),axis=1))<1e-4:
            return True
    return False


def check_water_join(repo, models):
    """Compare actual boundary edges, including subdivisions, on each submerged reach."""
    sheets = [d for d in models if d.art_id=='ART-021']
    if len(sheets)!=2:
        return []
    x = sj.SEAM_X_CM/100
    with Image.open(repo/'Staging/Terrain/T_Shuangjin_H16.png') as image:
        column = np.asarray(image)[:,504+int(x)]
    wet = {i-504 for i in range(404,604) if min(column[i:i+2])<=32768}
    errors = []
    seams = []
    for d in sheets:
        ext = inspect_fbx_extended(repo/d.rel_path)
        verts = np.asarray(ext.render_verts_m)
        if not ext.render_polys or any(len(f)!=3 for f in ext.render_polys):
            return [f'{d.filename}: missing triangular sheet']
        faces = verts[np.asarray(ext.render_polys)]
        normals = np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        if np.any(normals[:,2]<=0) or abs(verts[:,2]).max()>0.0001:
            errors.append(f'{d.filename}: invalid water winding or datum')
        intervals = []
        for tri in faces[(abs(faces[:,:,0]-x)<0.01).sum(axis=1)==2]:
            a,b = sorted(tri[abs(tri[:,0]-x)<0.01,1])
            if any(i<b and i+1>a for i in wet):
                intervals.append((a,b))
        intervals.sort()
        for i in wet:
            end = i
            for a,b in intervals:
                if a<=end+0.01:
                    end = max(end,b)
            if end < i+0.99:
                errors.append(f'{d.filename}: open seam near {x},{i}')
                break
        seams.append(intervals)
    if len(seams[0])!=len(seams[1]) or not np.allclose(*seams,rtol=0,atol=0.01):
        errors.append('Unmatched water boundary vertices at estuary/canal join')
    return errors


def passage_blocked(ext, center, width, height, *, along_x=False):
    """Open swept rectangle at a local threshold, dimensions in cm."""
    half = np.array([1, width/2, height/2] if along_x else [width/2, 1, height/2])
    middle = np.asarray(center) + [0, 0, height/2]
    for vertices, _ in ext.collision_hulls.values():
        lo, hi = np.min(vertices,axis=0)*100, np.max(vertices,axis=0)*100
        if np.all(lo < middle+half-0.001) and np.all(hi > middle-half+0.001):
            return True
    return False


def check_connective(ext, row, layout):
    if row['category'] not in ('Paifang','OverheadSpan','MarketArcade'):
        return []
    placement = next(r for r in layout['Connectives'] if r['design']==row['id'])
    link = next(r for r in layout['Links'] if r['id']==placement['linkId'])
    clear = max(placement['headroomClearCm'], link['headroomMinCm'], 260 if link['widthCm']<500 else 320)
    if row['headroomClearCm'] < clear or passage_blocked(ext, (0,0,0), 200, clear, along_x=True):
        return [f'Blocked ART-033 passage below {clear} cm']
    vertices = np.asarray(ext.render_verts_m)*100
    if np.any((abs(vertices[:,1]) < 100) & (vertices[:,2] > 5) & (vertices[:,2] < clear-0.001)):
        return [f'Render intrusion in ART-033 passage below {clear} cm']
    return []


def check_apertures(ext, stem, layout):
    """Evaluate each mounted sill at its local position, not a substitute opening."""
    issues = []
    design = stem.removesuffix('_Ext').removesuffix('_Int')
    if not stem.endswith('_Int'):
        # Measure the stone footing, not an arbitrary low outlier or socket.
        verts = np.asarray(ext.render_verts_m)
        stone = ext.material_names.index('StoneWrap')
        faces = np.asarray(ext.render_polys)[np.asarray(ext.poly_material_indices)==stone]
        if not faces.size or verts[faces,2].min() > -0.24+1e-5 or verts[faces,2].max() < -1e-5:
            issues.append('Missing 24 cm overlapping stone plinth')
    for lot in layout['Lots']:
        if lot['design']!=design:
            continue
        if lot['apertureKind']=='OpenStorefront':
            sill = [0, min(p[1] for p in lot['footprintCm']), 0]
            if passage_blocked(ext, sill, 240, 280):
                issues.append(f"{lot['id']}: blocked 240x280 cm storefront")
        for door in layout['Doors']:
            if door['buildingId']!=lot['id']:
                continue
            key = door['doorId'].removeprefix(lot['id']+'_')
            if (stem.endswith('_Int') and key=='Door_01') or (stem.endswith('_Ext') and key!='Door_01'):
                continue
            p = sj.local_cm(door['locationCm'],lot['centerCm'],lot['yawDeg'])
            socket = ext.sockets_cm.get(f'SOCKET_{stem}_{key}')
            if socket is None or math.dist(socket,p)>1:
                issues.append(f"{door['doorId']}: sill/socket mismatch")
                continue
            if passage_blocked(ext, p, 160, 250):
                issues.append(f"{door['doorId']}: collision across 160x250 cm sill")
    return issues


def connection_errors(ext, stem, targets, tolerance):
    """A socket alone is not a walkable join: probe render and collision surfaces."""
    if not ext.collision_hulls or not ext.render_polys or any(len(f)!=3 for f in ext.render_polys):
        return [f'{stem}: missing deck or collision']
    render = np.asarray(ext.render_verts_m)[np.asarray(ext.render_polys)] * 100
    # Fan triangulation is exact for convex hull faces, including quad box sides.
    collision = np.asarray([[verts[face[0]], verts[b], verts[c]]
                            for verts, faces in ext.collision_hulls.values() for face in faces
                            for b, c in zip(face[1:], face[2:])]) * 100
    if not len(collision):
        return [f'{stem}: missing collision faces']
    errors = []
    for key, target in targets.items():
        socket = ext.sockets_cm.get(f'SOCKET_{stem}_{key}')
        if socket is None or not math.dist(socket, target) <= 1:
            errors.append(f'{stem}: displaced {key}')
        for name, triangles in (('render', render), ('collision', collision)):
            if not touches_surface(triangles, target, tolerance):
                errors.append(f'{stem}: no {name} contact at {key}')
    return errors


def check_port_connections(repo, models, layout):
    errors = []
    for d in models:
        fp = repo / d.rel_path
        if d.art_id == 'ART-020' and fp.stem.startswith('SM_Street_'):
            district = int(fp.stem.split('_')[2][1:])
            targets = {f"Sill_{r['id']}": sj.transform_cm((0, min(p[1] for p in r['footprintCm']), 0),
                                                         r['centerCm'], r['yawDeg'])
                       for r in layout['Lots'] if r['kind']!='OpenAir' and layout['DistrictById'][r['id']]==district}
            errors.extend(connection_errors(inspect_fbx_extended(fp), fp.stem, targets, 1))
        elif d.art_id == 'ART-023' and 'BoatShed' not in d.filename:
            link = next(r for r in layout['Links'] if r['design'] == fp.stem)
            a, b = link['pointsCm']
            length = math.dist(a[:2], b[:2])
            repeats = math.ceil(length / 4800)
            targets = {'Approach': (0, 0, a[2]), 'Exit': (length / repeats, 0, b[2])}
            errors.extend(connection_errors(inspect_fbx_extended(fp), fp.stem, targets, 2))
    return errors


def touches_surface(triangles, target, tolerance):
    t = triangles-target
    t = t[(t.min(axis=1)<=tolerance).all(axis=1)&(t.max(axis=1)>=-tolerance).all(axis=1)]
    if not len(t):
        return False
    e = np.roll(t,-1,axis=1)-t
    fractions = np.clip(-(t*e).sum(axis=2)/np.maximum((e*e).sum(axis=2),1e-12),0,1)
    if (np.linalg.norm(t+fractions[:,:,None]*e,axis=2)<=tolerance).any():
        return True
    normal = np.cross(e[:,0],e[:,1])
    size = np.linalg.norm(normal,axis=1)
    inside = (np.sum(np.cross(t,e)*normal[:,None],axis=2)>=0).all(axis=1)
    return bool(np.any(inside & (size>1e-8) & (abs((normal*t[:,0]).sum(axis=1))<=tolerance*size)))


def check_protected(repo, terrain_items):
    protected = ['ArtSource/Terrain/HomeValley*','Content/*HomeValley*',
                 'ArtSource/Concepts_2D/Environment/', 'Staging/Textures/Ground/', 'Staging/Textures/Water/',
                 'Staging/Meshes/Water/', 'Staging/Meshes/Terrain/', 'ArtSource/Terrain/Shuangjin.terrain',
                 'Content/Environment/Assets/','Staging/Terrain/T_HomeValley*',
                 'Staging/Terrain/T_Water_FlowMap.png','Staging/Meshes/Shuangjin/Terrain/',
                 'Staging/Meshes/Shuangjin/Vista/','Staging/Textures/Shuangjin/Vista/',
                 'ArtSource/Concepts_2D/Shuangjin/Vista/', 'Content/Environment/Shuangjin/Vista/',
                 'Content/*SM_YunchuanDeltaHorizon*','Content/*SM_LanternWard_Skyline*']
    changed = _git_lines(repo,'diff','--name-only',shuangjin.BASELINE,'--',*protected)
    errors = [f'{p}: protected v0.2.0 asset changed' for p in changed]
    for d in terrain_items:
        name = Path(d.filename).stem.removeprefix('T_Shuangjin_')
        if name in ('ContactMap','Mask_PavingExclude'):
            continue
        with Image.open(repo/d.rel_path) as im:
            data = np.array(im)
        baseline = shuangjin.baseline_map(name,repo)
        outside = shuangjin.outside(name,len(baseline))
        if data.shape!=baseline.shape or not np.array_equal(data[outside],baseline[outside]):
            errors.append(f'{name}: changes on or beyond playable perimeter')
    return errors


def geometry_signature(ext):
    """Triangle invariants after whitening remove translation, rotation and scale.

    Keep a separate motif digest so a UV-only edit cannot launder a clone.
    Corner and triangle ordering, object labels, material tints are immaterial.
    """
    vertices = np.asarray(ext.render_verts_m,dtype=float)
    faces = np.asarray(ext.render_polys,dtype=int)
    if not len(vertices) or not len(faces) or faces.shape[1]!=3 or not np.isfinite(vertices).all():
        raise ValueError('missing finite triangular mesh')
    v = vertices[faces].reshape(-1,3)
    v -= v.mean(axis=0)
    values, axes = np.linalg.eigh(v.T@v/len(v))
    v = (v@axes)/np.sqrt(np.maximum(values,1e-10))
    triangles = v.reshape(-1,3,3)
    radial = np.linalg.norm(triangles,axis=2)
    lengths = np.linalg.norm(triangles-np.roll(triangles,1,axis=1),axis=2)
    shape = np.column_stack((np.sort(radial,axis=1),np.sort(lengths,axis=1)))
    def digest(a):
        quantized = np.rint(a*1000).astype('<i8')
        return hashlib.sha256(quantized[np.lexsort(quantized.T)].tobytes()).digest()
    uv = np.asarray(ext.uv0_per_corner,dtype=float).reshape(-1,2)
    if len(uv)!=len(v) or not np.isfinite(uv).all():
        raise ValueError('invalid UV motif')
    return digest(shape),digest(uv-uv.mean(axis=0)),np.percentile(shape,[10,25,50,75,90],axis=0)


def arrangement_signature(items, catalog):
    """Canonical support graph + distances, ignoring world frame, tint and IDs."""
    if not items:
        raise ValueError('empty arrangement')
    lookup = {item['id']:item for item in items}
    if len(lookup)!=len(items) or 'Ground' in lookup:
        raise ValueError('duplicate or reserved support ID')
    labels, positions = [], []
    for item in items:
        current, chain, seen = item, [], set()
        while True:
            key = current['id']
            if key in seen:
                raise ValueError('cyclic support graph')
            seen.add(key)
            chain.append((catalog[current['variant']]['category'],current.get('layer','')))
            parent = current['supportId']
            if parent=='Ground':
                break
            current = lookup[parent]
        labels.append(tuple(chain))
        positions.append(item['offsetCm'] if 'offsetCm' in item else item['locationCm'])
    xyz = np.asarray(positions,dtype=float)
    if xyz.shape!=(len(items),3) or not np.isfinite(xyz).all():
        raise ValueError('invalid arrangement positions')
    ds = np.linalg.norm(xyz[:,None]-xyz,axis=2)
    ds = np.rint(ds/max(1,ds.max())*20).astype(int)
    return tuple(sorted((label,tuple(sorted(zip(labels,dists)))) for label,dists in zip(labels,ds)))


def neighbor_pairs(lots):
    """Nearest consecutive / facing frontages, common courts and touching lots."""
    result = set()
    boxes = {l['id']:sj.footprint_bounds(l) for l in lots}
    for lot in lots:
        key = lot['id']
        x,y,u,v = boxes[key]
        nearest = {}
        for other in lots:
            oid = other['id']
            if oid==key:
                continue
            a,b,c,d = boxes[oid]
            gap_x, gap_y = max(a-u,x-c),max(b-v,y-d)
            if (gap_x<=0 and gap_y<=0) or (lot.get('courtId') and lot['courtId']==other.get('courtId')):
                result.add(tuple(sorted((key,oid))))
            if gap_x>0 and gap_y>0:
                continue
            direction = (a>=u,c<=x,b>=v,d<=y)
            candidate = (max(gap_x,gap_y),oid)
            nearest[direction] = min(candidate,nearest.get(direction,candidate))
        result.update(tuple(sorted((key,oid))) for _,oid in nearest.values())
    return sorted(result)


def check_assignments(folder, catalog, layout):
    errors, placed, rooms = [], set(), defaultdict(list)
    seen, owners = set(), {}
    for district in range(1,7):
        for r in sj.read_table(folder/f'Placement_D{district}.json'):
            key, variant = r['id'],r['variant']
            if key in seen or variant not in catalog:
                raise ValueError(f'{key}: duplicate placement or unknown variant')
            seen.add(key)
            owners[key] = r
            placed.add(variant)
            if r.get('spaceId') and catalog[variant]['counted']:
                rooms[r['spaceId']].append(r)
    if placed != set(catalog):
        errors.append(f'Catalog/placement mismatch: {len(set(catalog)-placed)} unplaced designs')
    for key,item in owners.items():
        chain = {key}
        while item['supportId']!='Ground':
            parent = item['supportId']
            if parent in chain or parent not in owners:
                raise ValueError(f'{key}: cyclic or missing support')
            chain.add(parent)
            item = owners[parent]
    signatures = defaultdict(list)
    for space in layout['Spaces']:
        items = rooms[space['id']]
        if not {'Primary','Functional','Incidental'} <= {r['layer'] for r in items}:
            errors.append(f"{space['id']}: incomplete dressing")
            continue
        # A structural floor below a primary furnishing is its ground plane.
        local = {r['id'] for r in items}
        rows = [dict(r,supportId=r['supportId'] if r['supportId'] in local else 'Ground') for r in items]
        signatures[space['buildingId']].append((space['floor'],arrangement_signature(rows,catalog)))
    lots = [l for l in layout['Lots'] if l['kind']!='OpenAir']
    for a,b in neighbor_pairs(lots):
        if sorted(signatures[a])==sorted(signatures[b]):
            errors.append(f'{a}, {b}: duplicate neighboring room arrangement')
    return errors


def street_neighbors(lots, links):
    """Match ARCH-001's v3 same-block check, not world-axis rays across districts."""
    frontages = defaultdict(list)
    for lot in lots:
        frontages[lot['streetLinkId']].append(lot)
    for link in links:
        block = frontages.get(link['id'])
        if not block:
            continue
        line = [p[:2] for p in link['pointsCm']]
        block.sort(key=lambda lot: project_to_polyline(*lot['centerCm'][:2], line)[1])
        for a, b in zip(block, block[1:]):
            if abs((a['yawDeg']-b['yawDeg']+180)%360-180) < 20:
                yield a['id'], b['id']


def check_compositions(repo, catalog, models, full):
    folder = repo/'Staging/City'
    layout = sj.load_layout(repo)
    errors = []
    groups = {Path(d.rel_path).parent.name for d in models}
    lots = {lot['id']:lot for lot in layout['Lots'] if lot['kind']=='Modular'}
    if 'Kits' in groups:
        for a,b in street_neighbors(lots.values(), layout['Links']):
            if lots[a]['design']==lots[b]['design']:
                errors.append(f'{a}, {b}: same neighboring shell composition')
    if 'Interiors' in groups:
        presets = sj.read_table(folder/'Rooms/Rooms.json')
        expected = {(s['purpose'],s['layout']) for s in layout['Spaces'] if s['buildingId'] in lots}
        if len(presets)!=64 or {(p['purpose'],p['layout']) for p in presets}!=expected:
            errors.append('Preset assignments differ from all 64 modular room layouts')
        seen = set()
        for preset in presets:
            items = preset['items']
            if not {'Primary','Functional','Incidental'} <= {i['layer'] for i in items}:
                errors.append(f"{preset['id']}: missing dressing layer")
            sig = (preset['purpose'],arrangement_signature(items,catalog))
            if sig in seen:
                errors.append(f"{preset['id']}: cloned layout")
            seen.add(sig)
    if 'Props' in groups:
        scenes = sj.read_table(folder/'Scenes/Scenes.json')
        source = {s['id']:s for s in layout['Scenes']}
        connectives = {c['id']:c for c in layout['Connectives']}
        if source.keys()!={r['id'] for r in scenes} or len(scenes)!=len(source):
            errors.append('Missing or extra outdoor scenes')
        seen = set()
        for scene in scenes:
            seed = source[scene['id']]
            anchor_ok = (scene.get('lotId') == seed.get('lotId') and scene.get('linkId') == seed.get('linkId'))
            if anchor_ok and seed.get('lotId') in connectives:
                anchor_ok = (
                    connectives[seed['lotId']]['linkId'] == seed['linkId']
                    and layout['DistrictById'].get(scene['id']) in (1, 2, 3, 4, 5, 6)
                )
            if not anchor_ok or not 3<=len(scene['items'])<=24:
                errors.append(f"{scene['id']}: scene detached from its approach")
            sig = arrangement_signature(scene['items'],catalog)
            if sig in seen:
                errors.append(f"{scene['id']}: cloned scene")
            seen.add(sig)
    if full:
        errors.extend(check_assignments(folder,catalog,layout))
    return errors


def check_closed_inventory(repo, deliverables, scoped, prefixes, require_imported):
    """SJ022 checks scoped files against the recipe, never the reverse."""
    errors = []
    for item in scoped:
        path = repo/item.rel_path
        if item.kind == 'font':
            if not path.is_dir() or not any(path.glob('*.ttf')):
                errors.append(f'{item.rel_path}: missing font family')
        elif path.is_symlink() or not path.is_file() or not path.stat().st_size:
            errors.append(f'{item.rel_path}: missing or linked deliverable')
    expected = {d.rel_path for d in deliverables}
    # The protected Home Valley comparator is intentionally not an SJ022
    # deliverable. Allow only its pinned filenames; ART-10 verifies identity.
    retained = _git_lines(repo, 'ls-tree', '-r', '--name-only', shuangjin.BASELINE, '--',
                          'Staging/Terrain',
                          'Staging/Meshes/Terrain', 'Staging/Meshes/Water', 'Staging/Textures/Ground',
                          'Staging/Textures/Water', 'Staging/UI/Fonts')
    expected.update(p for p in retained if not p.startswith('Staging/Terrain/')
                    or p.startswith('Staging/Terrain/T_HomeValley_') or p=='Staging/Terrain/T_Water_FlowMap.png')
    for prefix in prefixes or {'Staging'}:
        for path in (repo/prefix).rglob('*'):
            rel = path.relative_to(repo).as_posix()
            if rel.startswith('Staging/City/') and path.suffix=='.json':
                continue  # paged recipes validated separately by read_table
            if path.is_file() and rel not in expected:
                errors.append(f'{rel}: unexpected staging file')
    if require_imported:
        packages = {ue_asset_path_for(d) for d in deliverables if d.kind!='font'}
        for path in (repo/'Content/Environment/Shuangjin').rglob('*.uasset'):
            # Materials and effects are engine-authored, not staged imports.
            if path.stem.startswith(('M_', 'MI_', 'MF_', 'MPC_', 'NS_')):
                continue
            rel = path.relative_to(repo).as_posix()
            if rel not in packages:
                errors.append(f'{rel}: unexpected imported asset')
    return errors


def check_city_inventory(repo, catalog, models, full):
    errors, seen, shapes = [], {}, defaultdict(list)
    for d in models:
        path = repo/d.rel_path
        if not path.is_file():
            errors.append(f'{d.filename}: missing staged design')
            continue
        row = catalog[path.stem]
        if not row['counted'] and row['category']!='Kit' and row['artId']!='ART-033':
            continue
        ext = inspect_fbx_extended(path)
        shape,motif,summary = geometry_signature(ext)
        if shape in seen:
            other,uv = seen[shape]
            errors.append(f'{other}, {path.stem}: geometry clone (same UV motif: {uv==motif})')
        seen[shape] = path.stem,motif
        for other,previous in shapes[(row['category'],len(ext.render_polys))]:
            if np.allclose(summary,previous,rtol=0.002,atol=0.001):
                errors.append(f'{other}, {path.stem}: near-match; inspect side by side')
        shapes[(row['category'],len(ext.render_polys))].append((path.stem,summary))
    try:
        errors.extend(check_compositions(repo,catalog,models,full))
    except (KeyError,ValueError,TypeError,OSError) as exc:
        errors.append(f'Invalid SJ022 arrangements: {exc}')
    return errors


def run_lint(
    repo: Path,
    spec_path: Path,
    paths: Optional[Sequence[str]] = None,
    filter_expr: Optional[str] = None,
    require_imported: bool = False,
) -> List[LintCheckResult]:
    deliverables, effective_text, linked_baseline = load_effective_contract(repo, spec_path)
    scoped, scope_prefixes = resolve_scoped_deliverables(deliverables, repo, paths)
    city_contract = any(d.filename == 'T_Shuangjin_H16.png' for d in deliverables)
    sj021 = any(d.filename == 'T_Shuangjin_ContactMap.png' for d in deliverables)
    sj022 = any(d.filename == 'T_Shuangjin_Mask_PavingExclude.png' for d in deliverables)
    terrain_items = [d for d in scoped if d.rel_path.startswith('Staging/Terrain/T_Shuangjin_')]
    rebuilt = [d for d in scoped if d.model_rule and d.model_rule.max_span_xyz_m]
    terrain_only = sj021 and len(terrain_items)==len(scoped)
    catalog = sj.load_catalog(repo) if sj021 else {}
    if sj021 and {r['mesh'] for r in catalog.values()} != {
            d.rel_path for d in deliverables if d.model_rule and d.model_rule.max_span_xyz_m}:
        raise ValueError('Catalog and city mesh rules disagree')
    expected_collisions = parse_expected_collisions(effective_text)
    for d in rebuilt:
        stem = Path(d.filename).stem
        collision = catalog[stem]['collision']
        if collision != 'none':
            expected_collisions[d.rel_path] = [f'{collision}_{stem}_01..NN']
    expected_embeds = parse_expected_rock_embeds(linked_baseline) if linked_baseline else {}
    if city_contract:
        # ART-017 is a verbatim v0.1.6 reuse. Its new rows omit the legacy
        # below-origin numbers, not the embedding requirement. Never inherit
        # old material or collision rules over explicit new ones.
        legacy = repo / 'docs/specs/v0.1.6-technical-spec.md'
        if legacy.is_file():
            inherited = parse_expected_rock_embeds(legacy.read_text(encoding='utf-8'))
            expected_embeds.update({d.rel_path: inherited[d.rel_path] for d in scoped
                                    if d.art_id == 'ART-017' and d.rel_path in inherited})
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
            required_ids = range(1,34 if sj022 else 33 if sj021 else 30 if city_contract else 20)
            if terrain_only:
                required_ids = (10,20,21)
            for idx in required_ids:
                aid = f"ART-{idx:03d}"
                if not re.search(rf'\b{aid}\b', readme_txt):
                    errs.append(f"ArtSource/ART_README.md missing entry for {aid}.")
            stock_re = re.compile(
                r"(?:shutterstock|getty\s*images|istockphoto|adobe\s+stock|alamy|depositphotos|dreamstime|(?<!zero\s)(?<!no\s)\bwatermark)",
                re.IGNORECASE,
            )
            if stock_re.search(readme_txt):
                errs.append("ArtSource/ART_README.md contains forbidden watermark/stock-agency text.")

        if sj021:
            for d in scoped:
                path = repo/d.rel_path
                if path.is_symlink() or not path.resolve().is_relative_to(repo.resolve()):
                    raise ValueError(f'{d.rel_path}: unsafe staging path')
                if path.is_file():
                    with path.open('rb') as handle:
                        if handle.read(64).startswith(b'version https://git-lfs.github.com/spec/v1'):
                            errs.append(f'{d.rel_path}: unhydrated LFS pointer')
            allowed = {d.rel_path for d in deliverables}
            for prefix in scope_prefixes or {'Staging/Meshes/Shuangjin','Staging/Textures/Shuangjin','Staging/Terrain'}:
                for path in (repo/prefix).rglob('*'):
                    rel = path.relative_to(repo).as_posix()
                    if (rel.startswith(('Staging/Meshes/Shuangjin/','Staging/Textures/Shuangjin/',
                                        'Staging/Terrain/T_Shuangjin_')) and path.is_file() and rel not in allowed):
                        errs.append(f'{rel}: uncontracted city output')
            if terrain_only:
                # Terrain is procedural; it has no parallel Designer PNG inputs.
                shuangjin.load_inputs(repo/'ArtSource/Terrain/Shuangjin.vars.json',root=repo)
                boards = repo/'docs/references'/('v0.2.2' if sj022 else 'v0.2.1')
                refs = {hashlib.sha256(p.read_bytes()).digest() for p in boards.glob('*.png')}
                if not refs or any((repo/d.rel_path).is_file() and hashlib.sha256((repo/d.rel_path).read_bytes()).digest() in refs for d in scoped):
                    errs.append('Missing look-lock or copied reference PNG')
        if city_contract and not terrain_only:
            try:
                errs.extend(check_source_ledger(repo,sj021=sj021,sj022=sj022))
            except (OSError, ValueError, TypeError, KeyError) as exc:
                errs.append(f'Invalid provenance inputs: {exc}')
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
                elif city_contract:
                    notice = repo / f'Build/Notices/ThirdPartyNotices/{fp.stem}-OFL-1.1.txt'
                    source = repo / 'ArtSource/Concepts_2D/UI/Fonts'
                    if (not notice.is_file() or not (source / lic_file.name).is_file() or not (source / fp.name).is_file()
                            or (source / fp.name).read_bytes() != fp.read_bytes()
                            or lic_file.read_bytes() != (source / lic_file.name).read_bytes()
                            or not notice.read_text(encoding='utf-8').endswith(lic_file.read_text(encoding='utf-8'))
                            or b'SIL OPEN FONT LICENSE Version 1.1' not in lic_file.read_bytes()):
                        errs.append(f'{fp.name}: source, static font or OFL notice parity failure.')

        results.append(
            LintCheckResult(
                check_id="LINT-ART-01",
                title="Provenance, license & static font completeness",
                status="PASS" if not errs else "FAIL",
                summary=f"ART_README; {len(scoped)} scoped contracts; {fonts_checked} staged font(s) checked; {len(errs)} error(s)",
                errors=errs,
            )
        )

    # ------------------------------------------------------------------
    # LINT-ART-02: Texture dimensions, bit depth, channels, height-alpha _D.A, POT & naming
    # ------------------------------------------------------------------
    tex_items = [d for d in scoped if d.kind == "texture"]
    height_alpha_cache: Dict[str, Optional[str]] = {}

    def _check_height_alpha(d: ArtDeliverable, fp: Path) -> Optional[str]:
        if d.rel_path not in height_alpha_cache:
            height_alpha_cache[d.rel_path] = validate_height_alpha(fp, d.rel_path)
        return height_alpha_cache[d.rel_path]

    if should_run("LINT-ART-02", matchers):
        if not tex_items:
            results.append(LintCheckResult("LINT-ART-02", "Texture dimensions, bit depth, channels, POT & naming", "SKIP", "No textures in scope"))
        else:
            errs = []
            if not paths or any("Texture" in p or "Foliage" in p for p in paths):
                for retired_rel in RETIRED_STAGING_TEXTURES:
                    if (repo / retired_rel).is_file():
                        errs.append(f"{retired_rel}: Retired legacy bamboo atlas must be removed in v0.1.4 (DEC-064).")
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
                if max(info.width, info.height) > 8192:
                    errs.append(f'{d.rel_path}: exceeds 8192 texture ceiling')
                if sj022 and d.source_rule_text.startswith(('SJ022 ', 'SJ0212 ', 'SJ0213 ', 'SJ0214 ', 'SJ0216 ', 'SJ0217 ', 'SJ0218A ', 'SJ0218B ', 'SJ0219 ', 'SJ0218C ', 'SJ0220 ', 'SJ0221 ')):
                    settings = rule.import_settings
                    if d.filename.endswith('_D.png'):
                        expected = ('Default', True)
                    elif d.filename.endswith('_N.png'):
                        expected = ('Normalmap', False)
                    elif d.filename.endswith('_ORM.png'):
                        expected = ('Masks', False)
                    elif d.filename.endswith('PavingExclude.png'):
                        expected = ('Grayscale', False)
                        if any(settings.get(k)!=v for k,v in dict(mip_gen='NoMipmaps',filter='Nearest',
                               lod_group='World',address_x='Clamp',address_y='Clamp').items()):
                            errs.append(f'{d.rel_path}: invalid foliage exclusion sampling contract')
                    else:
                        expected = ('VectorDisplacementmap', False)
                    if (settings.get('compression'),settings.get('srgb')) != expected:
                        errs.append(f'{d.rel_path}: wrong compression class or sRGB setting')
                if rule.width and rule.height and (info.width, info.height) != (rule.width, rule.height):
                    errs.append(f"{d.rel_path}: Expected {rule.width}x{rule.height}, got {info.width}x{info.height}.")
                if rule.bit_depth and info.bit_depth != rule.bit_depth:
                    errs.append(f"{d.rel_path}: Expected {rule.bit_depth}-bit, got {info.bit_depth}-bit.")
                if rule.channels and info.channels != rule.channels:
                    errs.append(f"{d.rel_path}: Expected {rule.channels}, got {info.channels}.")
                if is_translucency_alpha_albedo(d) and info.channels == 'RGBA':
                    with Image.open(fp) as screen:
                        a_min, a_max = screen.getchannel('A').getextrema()
                        if a_min == a_max:
                            errs.append(f'{d.rel_path}: Flat paper translucency alpha.')
                if is_height_alpha_albedo(d) and info.channels == "RGBA":
                    alpha_err = _check_height_alpha(d, fp)
                    if alpha_err:
                        errs.append(alpha_err)
                no_mips = (rule.import_settings.get('mipmaps') is False or rule.import_settings.get('mip_gen')=='NoMipmaps'
                           or rule.import_settings.get('compression')=='UserInterface2D')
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
    # LINT-ART-03: Float32 multi-octave normal, horizon-AO _ORM, height-alpha _D.A & dielectric BaseColor delighting
    # ------------------------------------------------------------------
    if should_run("LINT-ART-03", matchers):
        pbr_items = [d for d in tex_items if d.filename.endswith(("_N.png", "_ORM.png"))]
        height_alpha_items = [d for d in tex_items if is_height_alpha_albedo(d)]
        dielectric_albedo_items = [d for d in tex_items if is_dielectric_world_albedo(d)]
        if not pbr_items and not height_alpha_items and not dielectric_albedo_items:
            results.append(
                LintCheckResult(
                    "LINT-ART-03",
                    "Float32 normal, horizon-AO _ORM, height-alpha _D.A & dielectric delighting",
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
                        elif sj021 and d.filename == 'T_SJ_Joinery_ORM.png':
                            # ARCH-005 supplies the mapped bronze mask with its packer.
                            from pack_pbr_maps import _city_metals
                            src = repo/'ArtSource/Concepts_2D/Shuangjin/Detail/T_SJ_Joinery_H.png'
                            with Image.open(src) as im:
                                mapped = np.zeros_like(arr)
                                _city_metals('T_SJ_Joinery',np.array(im),mapped)
                            if not mapped[...,2].any() or not np.array_equal(mapped[...,2],arr[...,2]):
                                errs.append(f'{d.rel_path}: bronze mask differs from mapped fittings')
                        elif d.filename not in METAL_SHEETS:
                            if int(arr[:, :, 2].max()) != 0:
                                errs.append(
                                    f"{d.rel_path}: Opaque dielectric _ORM.B metallic must be 0 (got max={int(arr[:, :, 2].max())})."
                                )
            for d in height_alpha_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing height-alpha albedo.")
                    continue
                alpha_err = _check_height_alpha(d, fp)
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
                    height_in_alpha=is_height_alpha_albedo(d),
                    translucency_in_alpha=is_translucency_alpha_albedo(d),
                )
                errs.extend(d_errs)
            summary = f"Checked {len(pbr_items)} PBR map(s)"
            if dielectric_albedo_items:
                summary += f", {len(dielectric_albedo_items)} dielectric _D map(s)"
            if height_alpha_items:
                summary += f", {len(height_alpha_items)} height-alpha _D map(s)"
            summary += f"; {len(errs)} error(s)"
            results.append(
                LintCheckResult(
                    "LINT-ART-03",
                    "Float32 normal, horizon-AO _ORM, height-alpha _D.A & dielectric delighting",
                    "PASS" if not errs else "FAIL",
                    summary,
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-04: Edge continuity, 64px Laplacian sharpness, 2D autocorr/mirror & strict airy botanical fill
    # ------------------------------------------------------------------
    if should_run("LINT-ART-04", matchers):
        seamless_items = [d for d in tex_items if d.texture_rule and (d.texture_rule.seamless_4way or d.texture_rule.seamless_lr)]
        check_atlas_fill = not paths or any('/Foliage/' in d.rel_path for d in scoped)
        detail_items = [d for d in tex_items if '/Shuangjin/Detail/' in d.rel_path]
        if not seamless_items and not check_atlas_fill and not detail_items:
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
            for d in detail_items:
                if not (repo/d.rel_path).is_file():
                    errs.append(f'{d.rel_path}: missing detail atlas')
                    continue
                with Image.open(repo/d.rel_path) as im:
                    if im.size!=(2048,2048) or im.mode!='RGB':
                        errs.append(f'{d.rel_path}: expected 4x4 RGB detail atlas')
                        continue
                    rgb = np.asarray(im)
                    for axis in (0,1):
                        strips = np.swapaxes(rgb,axis,0)
                        for edge in range(0,2048,512):
                            for gutter in (strips[edge:edge+16],strips[edge+496:edge+512]):
                                if not gutter.any():
                                    errs.append(f'{d.rel_path}: unfilled atlas gutter at {edge}')
            fill_note = ""
            if check_atlas_fill:
                f_errs, fill_note = check_foliage_atlas_fill(repo)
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
    # Stream FBXs: do not retain millions of corner tuples across 92 meshes.
    city_models = [d for d in model_items if d.art_id in ('ART-022', 'ART-024', 'ART-025', 'ART-033')]

    # Shared terrain heightmap/slope/FFT cache for LINT-ART-05 & LINT-ART-10 (avoids 2x 2521x2521 PNG decode + FFT)
    check_terrain_any = not paths or any(d.rel_path.startswith('Staging/Terrain/') for d in scoped)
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
                if city_contract:
                    try:
                        errs.extend(check_city_terrain(repo))
                    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
                        errs.append(f'Invalid Shuangjin terrain: {exc}')

            for d in model_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.art_id}: Missing staged FBX {d.rel_path}.")
                    continue
                fbx, ext = inspect_fbx(fp), inspect_fbx_extended(fp)
                if not fbx.valid or not fbx.is_binary or ext.version < 7400:
                    errs.append(f"{d.rel_path}: Must be valid binary FBX 7.4+ (got valid={fbx.valid}, ver={ext.version}).")
                    continue
                if ext.front_axis != 0:
                    errs.append(f'{d.rel_path}: Expected X-forward (FrontAxis=0), got {ext.front_axis}.')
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
                if d.art_id in ("ART-003", "ART-004", "ART-005", "ART-016") and max_mats == 2 and fbx.material_count != 2:
                    errs.append(
                        f"{d.rel_path}: v0.1.4 2-slot botanical tree must have exactly 2 material slots (Slot 0 Bark Wrap + Slot 1 Foliage Clamp), got {fbx.material_count}."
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
                if req_embed is None and "submerged" in d.filename.lower():
                    req_embed = 0.35
                if req_embed is not None:
                    if fbx.min_up_m is None or (-fbx.min_up_m) + 1e-3 < req_embed:
                        errs.append(f"{d.rel_path}: Mesh must extend >= {req_embed:.2f} m below origin (got {fbx.min_up_m}).")
                elif d.model_rule.max_span_xyz_m:
                    errs.extend(f'{d.rel_path}: {msg}' for msg in check_catalog_mesh(ext,catalog[fp.stem],d.model_rule))
                    if fbx.triangle_count > d.model_rule.max_triangles:
                        errs.append(f'{d.rel_path}: city triangle budget exceeded')
                elif d.filename == 'SM_YunchuanDeltaHorizon.fbx':
                    western = [z for x, _, z in ext.render_verts_m if x < -504]
                    if not western or max(western) >= -8:
                        errs.append(f'{d.rel_path}: western channel must be depressed below -8 m.')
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
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.art_id}: Missing staged FBX {d.rel_path}.")
                    continue
                fbx, ext = inspect_fbx(fp), inspect_fbx_extended(fp)
                rule = d.model_rule
                assert rule is not None

                if rule.max_span_xyz_m:
                    errs.extend(f'{d.rel_path}: {msg}' for msg in check_catalog_mesh(ext,catalog[fp.stem],rule))
                if rule.max_triangles is not None and fbx.triangle_count > rule.max_triangles:
                    errs.append(f"{d.rel_path}: {fbx.triangle_count} tris exceeds max {rule.max_triangles}.")
                if rule.height_m is not None and fbx.max_up_m is not None:
                    tol = rule.height_m * (rule.height_tol_pct / 100.0)
                    if abs(fbx.max_up_m - rule.height_m) > tol + 1e-3:
                        errs.append(f"{d.rel_path}: Height {fbx.max_up_m:.2f} m outside {rule.height_m:.2f} m ±{rule.height_tol_pct:g}%.")
                if rule.max_radius_m is not None and fbx.max_radius_m is not None:
                    if fbx.max_radius_m > rule.max_radius_m + 1e-3:
                        errs.append(f"{d.rel_path}: Radius {fbx.max_radius_m:.2f} m exceeds max {rule.max_radius_m:.2f} m.")

                # Clamp atlas bleed margin and area-weighted Wrap Jacobian metrics.
                errs.extend(
                    validate_fbx_slot_uvs(
                        ext,
                        d.rel_path,
                        spec_row_text=d.source_rule_text or spec_model_rows.get(d.rel_path, ""),
                        allow_wrap_uv0=bool(getattr(rule, "allow_wrap_uv0", False)),
                    )
                )

                # Zero polar UV pinching on SM_Rock_*
                if "SM_Rock_" in d.filename:
                    pinch_err = check_rock_polar_uv_pinching(d.rel_path, ext)
                    if pinch_err:
                        errs.append(pinch_err)

                errs.extend(collision_errors(d.rel_path, expected_collisions.get(d.rel_path, []), ext.collision_hulls))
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
        if not foliage_items and not rebuilt:
            results.append(LintCheckResult("LINT-ART-07", "WindWeights vertex color attribute on botanical meshes", "SKIP", "No botanical FBXs in scope"))
        else:
            errs = []
            for d in rebuilt:
                fp = repo/d.rel_path
                if not fp.is_file():
                    errs.append(f'{d.rel_path}: missing FBX')
                    continue
                ext = inspect_fbx_extended(fp)
                n = len(ext.render_poly_indices)
                if ext.uv_layer_count>1 and (len(ext.uv1_per_corner)!=n or not np.isfinite(ext.uv1_per_corner).all()):
                    errs.append(f'{d.rel_path}: invalid UV1')
                if catalog[fp.stem].get('fabric') or 'WindWeights' in ext.color_layers:
                    colors = np.asarray(ext.color_layers.get('WindWeights',[]))
                    if (not n or colors.shape!=(n,4) or not np.isfinite(colors).all() or colors.min()<0
                            or colors.max()>1 or colors[:,0].min()!=0 or colors[:,0].max()<=0):
                        errs.append(f'{d.rel_path}: missing or invalid fabric anchor/free-end channels')
            for d in foliage_items:
                if not (repo / d.rel_path).is_file():
                    errs.append(f"{d.rel_path}: Missing botanical FBX.")
                    continue
                ext = inspect_fbx_extended(repo / d.rel_path)
                if "WindWeights" not in ext.color_layers:
                    errs.append(f"{d.rel_path}: Missing WindWeights vertex color attribute (found {list(ext.color_layers.keys())}).")
                    continue
                cols = ext.color_layers["WindWeights"]
                if not cols:
                    errs.append(f"{d.rel_path}: WindWeights attribute has 0 entries.")
                    continue
                errs.extend(check_wind_channels(d.rel_path, ext))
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
                    "WindWeights and UV1 wind-pivot/AO on botanical meshes",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(foliage_items)} botanical and {len(rebuilt)} city FBX(s); {len(errs)} error(s)",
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
            if sj021:
                aq = run_art_quality_gate(spec_path,repo,paths=paths,require_imported=True)
                if aq.exit_code:
                    errs.append(f'AQ --require-imported: {aq.decision} ({len(aq.findings)} findings)')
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
                elif sj021:
                    with uasset.open('rb') as asset:
                        if asset.read(4)!=b'\xc1\x83\x2a\x9e':
                            errs.append(f'{uasset_rel}: invalid package header or LFS pointer')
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
                if not (repo / d.rel_path).is_file():
                    errs.append(f"{d.rel_path}: Missing botanical FBX.")
                    continue
                ext = inspect_fbx_extended(repo / d.rel_path)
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
    # LINT-ART-10: Aggregate and per-pad flatness/setbacks, relief, SI, PCHIP Z and pool confluence.
    # ------------------------------------------------------------------
    if should_run("LINT-ART-10", matchers):
        check_terrain_10 = check_terrain_any or sj021
        if not check_terrain_10:
            results.append(
                LintCheckResult(
                    "LINT-ART-10",
                    "Clearing flatness, gully relief, river sinuosity SI & poly_smin confluence smoothness",
                    "SKIP",
                    "No terrain paths in scope",
                )
            )
        else:
            t10_errs, t10_summary = [], ''
            if check_terrain_any:
                t10_errs, t10_summary = check_clearing_slopes_and_gullies(repo, terrain_cache=terrain_cache)
            if sj021:
                t10_errs.extend(check_protected(repo,terrain_items))
                t10_summary += f'; protected baseline + {len(terrain_items)-sum(d.filename.endswith(("ContactMap.png", "PavingExclude.png")) for d in terrain_items)} perimeter checks'
            results.append(
                LintCheckResult(
                    "LINT-ART-10",
                    "Clearing flatness, gully relief, river sinuosity SI & poly_smin confluence smoothness",
                    "PASS" if not t10_errs else "FAIL",
                    f"{t10_summary}; {len(t10_errs)} error(s)",
                    t10_errs,
                )
            )

    if city_contract and should_run('LINT-ART-11', matchers):
        errs = []
        check_city = check_terrain_any or bool(rebuilt) or any('Shuangjin' in p for p in scope_prefixes)
        try:
            if check_city:
                errs.extend(check_city_terrain(repo, dry=True))
            if rebuilt:
                layout = sj.load_layout(repo)
                errs.extend(check_water_join(repo,rebuilt))
                errs.extend(check_port_connections(repo,rebuilt,layout))
            if city_models:
                variants = shuangjin.read_json(repo / 'Content/Data/ShuangjinDoors.json')['variants']
            for d in city_models:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f'{d.art_id}: Missing staged FBX {d.rel_path}.')
                    continue
                ext = inspect_fbx_extended(fp)
                if d.art_id == 'ART-033':
                    issues = check_connective(ext, catalog[fp.stem], layout)
                elif fp.stem.startswith('SM_Storefront_'):
                    issues = ['Blocked 240x280 cm storefront'] if passage_blocked(ext, (0,0,0), 240, 280) else []
                elif d.art_id == 'ART-024':
                    variant = fp.stem.split('_')[2]
                    issues = check_door_pivot(ext, variant, variants[variant])
                else:
                    issues = check_building_clearance(ext, fp.stem)
                    if sj021:
                        issues.extend(check_apertures(ext,fp.stem,layout))
                errs.extend(f'{fp.name}: {issue}' for issue in issues)
        except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
            errs.append(f'Invalid Shuangjin inputs: {exc}')
        status = 'PASS' if check_city or city_models else 'SKIP'
        sj0221 = any(d.source_rule_text.startswith("SJ0221 ") for d in deliverables)
        sj0220 = any(d.source_rule_text.startswith("SJ0220 ") for d in deliverables)
        sj0218c = any(d.source_rule_text.startswith("SJ0218C ") for d in deliverables)
        sj0219 = any(d.source_rule_text.startswith('SJ0219 ') for d in deliverables)
        sj0218b = any(d.source_rule_text.startswith('SJ0218B ') for d in deliverables)
        sj0218a = any(d.source_rule_text.startswith('SJ0218A ') for d in deliverables)
        sj0216 = any(d.source_rule_text.startswith(('SJ0216 ', 'SJ0217 ')) for d in deliverables)
        sj0214 = any(d.source_rule_text.startswith('SJ0214 ') for d in deliverables)
        sj0213 = any(d.source_rule_text.startswith('SJ0213 ') for d in deliverables)
        sj0212 = any(d.source_rule_text.startswith('SJ0212 ') for d in deliverables)
        city_summary = (
            "531 standing + 237 open fronts + covered works"
            if sj0221
            else "463 standing + 186 open fronts + covered works"
            if sj0220
            else "444 standing + 175 open fronts + covered works"
            if sj0218c
            else "459 standing + 184 open fronts + covered works"
            if sj0219
            else "451 standing + 178 open fronts + covered works"
            if sj0218b
            else "448 standing + 179 open fronts + covered works"
            if sj0218a
            else "440 standing + 173 open fronts + covered works"
            if sj0216
            else "432 standing + 167 open fronts + covered works"
            if sj0214
            else "374 standing + 133 open fronts + covered works"
            if sj0213
            else "356 standing + 123 open fronts + covered works"
            if sj0212
            else "340 standing + 114 open fronts + covered works"
        )
        results.append(LintCheckResult('LINT-ART-11', 'Shuangjin H16, dry mask, clearances and door pivots',
                                       'FAIL' if errs else status,
                                       f'{city_summary if check_city else "No terrain"}, {len(city_models)} building/door FBXs; {len(errs)} error(s)', errs))
    if sj021 and should_run('LINT-ART-12',matchers):
        errs = check_city_inventory(repo,catalog,rebuilt,len(scoped)==len(deliverables)) if rebuilt else []
        if sj022:
            errs.extend(check_closed_inventory(repo, deliverables, scoped, scope_prefixes, require_imported))
        summary = f'{len(scoped)}/{len(deliverables)} rules in scope, {len(rebuilt)} meshes, {len(errs)} error(s)'
        results.append(LintCheckResult('LINT-ART-12','Closed inventory, support graph, neighbors and clones',
                                       'FAIL' if errs else 'PASS' if sj022 or rebuilt else 'SKIP',summary,errs))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Staging & Asset Pipeline Linter (LINT-ART-01..12, SJ022).")
    parser.add_argument("--spec", default="docs/specs/v0.2.2-technical-spec.md", help="Technical spec path")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="Repository root")
    parser.add_argument("--paths", nargs="+", default=None, help="Optional scoped paths/directories")
    parser.add_argument("--filter", default=None, help="Optional regex or comma-separated filter on check IDs")
    parser.add_argument("--require-imported", action="store_true", help="Enforce LINT-ART-08 Content/ .uasset checks")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    spec_path = Path(args.spec) if Path(args.spec).is_absolute() else (repo / args.spec)
    if not spec_path.is_file():
        print(f"ERROR: Spec file not found: {spec_path}", file=sys.stderr)
        return 2

    try:
        results = run_lint(repo, spec_path, args.paths, args.filter, args.require_imported)
        if not results or not any(r.status!='SKIP' for r in results):
            raise ValueError('No applicable checks for selected scope/filter')
    except (ValueError, KeyError, TypeError, IndexError, OSError, subprocess.SubprocessError, re.error) as exc:
        print(f'ERROR: Invalid staging inputs: {exc}', file=sys.stderr)
        return 2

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
