#!/usr/bin/env python3
"""Staging & Asset Pipeline Linter (LINT-ART-01 through LINT-ART-10) for The Winds of Murim.

Usage:
  python tools/art/lint_art.py [--spec docs/specs/v0.1.2-technical-spec.md]
                               [--paths Staging/Terrain Staging/Meshes]
                               [--filter LINT-ART-02,LINT-ART-05,LINT-ART-06,LINT-ART-07,LINT-ART-09,LINT-ART-10]
                               [--require-imported] [--format text|json]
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
from scipy.ndimage import gaussian_filter

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
for _p in (GATES_ROOT, REPO_ROOT / "tools", REPO_ROOT / "tools" / "terrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from generate_home_valley import compute_steep_slope_fft_ratio  # noqa: E402
from terrain_spline import catmull_rom_samples  # noqa: E402

from gates.art_quality_gate import (  # noqa: E402
    FBX_MAGIC,
    ArtDeliverable,
    _parse_fbx_nodes,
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


def inspect_fbx_extended(path: Path) -> FbxExtendedInfo:
    """Parse binary FBX for UV0/UV1, WindWeights vertex colors, corner normals, and UCX_/UCP_ hulls."""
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

            for sub in obj.children:
                if sub.name == "LayerElementUV":
                    raw_uv: List[float] = []
                    uv_idx: Optional[List[int]] = None
                    for c in sub.children:
                        if c.name == "UV" and c.props and isinstance(c.props[0], list) and len(c.props[0]) >= 2:
                            raw_uv = [float(v) for v in c.props[0]]
                        elif c.name == "UVIndex" and c.props and isinstance(c.props[0], list):
                            uv_idx = [int(v) for v in c.props[0]]
                    if raw_uv:
                        ext.uv_layer_count += 1
                        us = [raw_uv[i] for i in range(0, len(raw_uv) - 1, 2)]
                        vs = [raw_uv[i + 1] for i in range(0, len(raw_uv) - 1, 2)]
                        ext.uv_layers_bounds.append((min(us), max(us), min(vs), max(vs)))
                        if ext.uv_layer_count == 1:
                            pairs = [(raw_uv[i], raw_uv[i + 1]) for i in range(0, len(raw_uv) - 1, 2)]
                            if uv_idx is not None:
                                ext.uv0_per_corner = [pairs[ui] for ui in uv_idx if 0 <= ui < len(pairs)]
                            else:
                                ext.uv0_per_corner = pairs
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


def check_foliage_atlas_fill(repo: Path) -> Tuple[List[str], str]:
    """LINT-ART-04 foliage atlas opaque-fill checks (T_Leaf_Pine_D >= 55%, T_Bamboo_CulmLeaf_D >= 50%)."""
    errs: List[str] = []
    notes: List[str] = []

    def _find_tex(staged_rel: str, src_rel: str) -> Optional[Path]:
        for rel in (staged_rel, src_rel):
            p = repo / rel
            if p.is_file():
                return p
        return None

    pine_p = _find_tex(
        "Staging/Textures/Foliage/T_Leaf_Pine_D.png",
        "ArtSource/Concepts_2D/Environment/Foliage/T_Leaf_Pine_D.png",
    )
    if pine_p is not None:
        with Image.open(pine_p) as im_pine:
            arr = np.asarray(im_pine.convert("RGBA"))
        h, w, _ = arr.shape
        alpha = arr[:, :, 3] > 128
        qh, qw = h // 2, w // 2
        q_fills = [
            float(alpha[:qh, :qw].mean() * 100.0),
            float(alpha[:qh, qw:].mean() * 100.0),
            float(alpha[qh:, :qw].mean() * 100.0),
            float(alpha[qh:, qw:].mean() * 100.0),
        ]
        min_q = min(q_fills)
        notes.append(f"T_Leaf_Pine_D min_quad={min_q:.1f}%")
        if min_q < 55.0:
            errs.append(
                f"{pine_p.relative_to(repo).as_posix()}: Pine bough opaque quadrant fill {min_q:.1f}% < 55.0% "
                f"(quads={[round(x, 1) for x in q_fills]})."
            )

    bam_p = _find_tex(
        "Staging/Textures/Foliage/T_Bamboo_CulmLeaf_D.png",
        "ArtSource/Concepts_2D/Environment/Foliage/T_Bamboo_CulmLeaf_D.png",
    )
    if bam_p is not None:
        with Image.open(bam_p) as im_bam:
            arr = np.asarray(im_bam.convert("RGBA"))
        h, w, _ = arr.shape
        alpha = arr[:, :, 3] > 128
        u_start = int(round(w * 0.25))
        bands = [
            (0, int(round(h * 0.34))),
            (int(round(h * 0.34)), int(round(h * 0.67))),
            (int(round(h * 0.67)), h),
        ]
        s_fills = [float(alpha[r0:r1, u_start:].mean() * 100.0) for r0, r1 in bands]
        min_s = min(s_fills)
        notes.append(f"T_Bamboo_CulmLeaf_D min_spray={min_s:.1f}%")
        if min_s < 50.0:
            errs.append(
                f"{bam_p.relative_to(repo).as_posix()}: Bamboo leaf-spray opaque fill {min_s:.1f}% < 50.0% "
                f"(sprays={[round(x, 1) for x in s_fills]})."
            )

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
) -> List[LintCheckResult]:
    deliverables, effective_text, linked_baseline = load_effective_contract(repo, spec_path)
    scoped, scope_prefixes = resolve_scoped_deliverables(deliverables, repo, paths)
    expected_collisions = parse_expected_collisions(effective_text)
    expected_embeds = parse_expected_rock_embeds(linked_baseline) if linked_baseline else {}
    expected_embeds.update(parse_expected_rock_embeds(effective_text))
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
    # LINT-ART-03: Normal map, _ORM & Ground height-alpha integrity
    # ------------------------------------------------------------------
    if should_run("LINT-ART-03", matchers):
        pbr_items = [d for d in tex_items if d.filename.endswith(("_N.png", "_ORM.png"))]
        ground_height_items = [d for d in tex_items if is_ground_height_albedo(d)]
        if not pbr_items and not ground_height_items:
            results.append(LintCheckResult("LINT-ART-03", "Normal map, _ORM & Ground height-alpha integrity", "SKIP", "No _N, _ORM, or Ground _D.A textures in scope"))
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
                    b_mean = float(arr[:, :, 2].mean())
                    if b_mean < 180.0:
                        errs.append(f"{d.rel_path}: Normal map blue mean {b_mean:.1f} < 180 (invalid tangent space).")
                elif d.filename.endswith("_ORM.png"):
                    if arr.shape[2] != 3:
                        errs.append(f"{d.rel_path}: _ORM must be 3-channel RGB.")
                    if float(arr[:, :, 0].max()) == 0.0 and float(arr[:, :, 1].max()) == 0.0:
                        errs.append(f"{d.rel_path}: _ORM channels are degenerate (all zero).")
            for d in ground_height_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing Ground height-blend albedo.")
                    continue
                alpha_err = _check_ground_alpha(d, fp)
                if alpha_err:
                    errs.append(alpha_err)
            summary = f"Checked {len(pbr_items)} PBR map(s)"
            if ground_height_items:
                summary += f" and {len(ground_height_items)} Ground height-alpha map(s)"
            summary += f"; {len(errs)} error(s)"
            results.append(
                LintCheckResult(
                    "LINT-ART-03",
                    "Normal map, _ORM & Ground height-alpha integrity",
                    "PASS" if not errs else "FAIL",
                    summary,
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-04: Seamless 4-way / left-right edge continuity (RGB + Alpha) & foliage atlas fill
    # ------------------------------------------------------------------
    if should_run("LINT-ART-04", matchers):
        seamless_items = [d for d in tex_items if d.texture_rule and (d.texture_rule.seamless_4way or d.texture_rule.seamless_lr)]
        check_atlas_fill = not paths or any("Texture" in p or "Foliage" in p or "Concepts_2D" in p for p in paths)
        if not seamless_items and not check_atlas_fill:
            results.append(LintCheckResult("LINT-ART-04", "Seamless edge continuity & foliage atlas fill", "SKIP", "No seamless/foliage textures in scope"))
        else:
            errs = []
            for d in seamless_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing seamless texture.")
                    continue
                with Image.open(fp) as im_seamless:
                    arr_raw = np.asarray(im_seamless)
                arr_rgb = arr_raw[..., :3] if arr_raw.ndim == 3 else arr_raw
                lr_diff = float(np.abs(arr_rgb[:, 0].astype(np.float32) - arr_rgb[:, -1].astype(np.float32)).mean())
                has_alpha = arr_raw.ndim == 3 and arr_raw.shape[2] == 4
                lr_a = (
                    float(np.abs(arr_raw[:, 0, 3].astype(np.float32) - arr_raw[:, -1, 3].astype(np.float32)).mean())
                    if has_alpha
                    else 0.0
                )
                if d.texture_rule and d.texture_rule.seamless_4way:
                    tb_diff = float(np.abs(arr_rgb[0, :].astype(np.float32) - arr_rgb[-1, :].astype(np.float32)).mean())
                    tb_a = (
                        float(np.abs(arr_raw[0, :, 3].astype(np.float32) - arr_raw[-1, :, 3].astype(np.float32)).mean())
                        if has_alpha
                        else 0.0
                    )
                    if lr_diff > 12.0 or tb_diff > 12.0:
                        errs.append(f"{d.rel_path}: Seamless edge delta exceeds 12.0 (LR={lr_diff:.2f}, TB={tb_diff:.2f}).")
                    if has_alpha and (lr_a > 12.0 or tb_a > 12.0):
                        errs.append(f"{d.rel_path}: Seamless alpha edge delta exceeds 12.0 (LR_A={lr_a:.2f}, TB_A={tb_a:.2f}).")
                else:
                    if lr_diff > 12.0:
                        errs.append(f"{d.rel_path}: Seamless left-right edge delta exceeds 12.0 (LR={lr_diff:.2f}).")
                    if has_alpha and lr_a > 12.0:
                        errs.append(f"{d.rel_path}: Seamless left-right alpha edge delta exceeds 12.0 (LR_A={lr_a:.2f}).")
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
                    "Seamless edge continuity & foliage atlas fill",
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
                if fbx.material_count > 1:
                    errs.append(f"{d.rel_path}: Expected <= 1 material slot, got {fbx.material_count}.")
                if fbx.non_tri_polygon_count > 0:
                    errs.append(f"{d.rel_path}: Found {fbx.non_tri_polygon_count} non-triangular polygon(s).")
                if not fbx.has_normals:
                    errs.append(f"{d.rel_path}: Missing vertex normals.")
                if ext.uv_layer_count < 2:
                    errs.append(f"{d.rel_path}: Expected both UV0 and UV1 layers, found {ext.uv_layer_count}.")
                for idx_uv, (u0, u1, v0, v1) in enumerate(ext.uv_layers_bounds):
                    if u0 < -1e-4 or v0 < -1e-4 or u1 > 1.0 + 1e-4 or v1 > 1.0 + 1e-4:
                        errs.append(f"{d.rel_path}: UV{idx_uv} bounds ({u0:.3f}..{u1:.3f}, {v0:.3f}..{v1:.3f}) exceed [0, 1].")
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
    parser.add_argument("--spec", default="docs/specs/v0.1.2-technical-spec.md", help="Technical spec path")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="Repository root")
    parser.add_argument("--paths", nargs="*", default=None, help="Optional scoped paths/directories")
    parser.add_argument("--filter", default=None, help="Optional regex or comma-separated filter on check IDs")
    parser.add_argument("--require-imported", action="store_true", help="Enforce LINT-ART-08 Content/ .uasset checks")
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
