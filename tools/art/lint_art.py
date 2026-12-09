#!/usr/bin/env python3
"""Staging & Asset Pipeline Linter (LINT-ART-01 through LINT-ART-09) for The Winds of Murim.

Usage:
  python tools/art/lint_art.py [--spec docs/specs/v0.1.0-art-remediation-technical-spec.md]
                               [--paths Staging/Terrain Staging/Meshes]
                               [--filter LINT-ART-05,LINT-ART-06,LINT-ART-07,LINT-ART-09]
                               [--require-imported] [--format text|json]
"""

from __future__ import annotations

import argparse
import json
import math
import os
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
if str(GATES_ROOT) not in sys.path:
    sys.path.insert(0, str(GATES_ROOT))

from gates.art_quality_gate import (  # noqa: E402
    ART_ID_RE,
    FBX_MAGIC,
    WATERMARK_TEXT_RE,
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

# DEC-045 Remediation model overrides (superseding v0.1.0-technical-spec.md where updated)
REMEDIATION_MODEL_OVERRIDES: Dict[str, Dict[str, object]] = {
    "Staging/Meshes/Terrain/SM_HorizonRidgeRing.fbx": {
        "max_triangles": 24000,
        "height_min_m": 420.0,
        "height_max_m": 680.0,
        "max_radius_m": 6000.0,
    },
    "Staging/Meshes/Foliage/SM_Bamboo_Grove_01.fbx": {
        "max_triangles": 6500,
        "height_m": 11.5,
        "max_radius_m": 3.2,
    },
    "Staging/Meshes/Foliage/SM_Bamboo_Grove_02.fbx": {
        "max_triangles": 6500,
        "height_m": 9.0,
        "max_radius_m": 3.4,
    },
    "Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx": {
        "max_triangles": 320,
        "height_m": 0.45,
        "max_radius_m": 0.65,
    },
    "Staging/Meshes/Foliage/SM_Groundcover_Reed_01.fbx": {
        "max_triangles": 420,
        "height_m": 1.45,
        "max_radius_m": 0.85,
    },
    "Staging/Meshes/Foliage/SM_Groundcover_Shrub_01.fbx": {
        "max_triangles": 850,
        "height_m": 1.15,
        "max_radius_m": 1.35,
    },
    "Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx": {
        "max_triangles": 4500,
        "height_m": 18.0,
        "max_radius_m": 12.0,
    },
    "Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx": {
        "max_triangles": 4500,
        "height_m": 12.0,
        "max_radius_m": 8.5,
    },
    "Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx": {
        "max_triangles": 1800,
        "height_m": 3.2,
        "max_radius_m": 3.4,
    },
    "Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx": {
        "max_triangles": 1800,
        "height_m": 1.8,
        "max_radius_m": 2.5,
    },
}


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
                                pass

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


def load_effective_contract(repo: Path, spec_path: Path) -> Tuple[List[ArtDeliverable], str, bool]:
    """Load deliverables from spec_path; if companion remediation spec, merge baseline table + overrides."""
    spec_text = spec_path.read_text(encoding="utf-8", errors="replace")
    is_remediation = "remediation" in spec_path.name.lower() or "DEC-045" in spec_text

    baseline_text = spec_text
    if is_remediation:
        m_base = re.search(r"\*\*Baseline Technical Spec:\*\*\s*\[[^\]]+\]\(([^)]+)\)", spec_text)
        if m_base:
            cand = (spec_path.parent / m_base.group(1)).resolve()
            if cand.is_file():
                baseline_text = cand.read_text(encoding="utf-8", errors="replace")

    contract = parse_art_contract(baseline_text)
    deliverables = list(contract.deliverables)

    # Apply DEC-045 remediation overrides when linting against remediation spec (or whenever DEC-045 active)
    if is_remediation or (repo / "docs/specs/v0.1.0-art-remediation-technical-spec.md").is_file():
        for d in deliverables:
            ov = REMEDIATION_MODEL_OVERRIDES.get(d.rel_path)
            if ov and d.model_rule is not None:
                if "max_triangles" in ov:
                    d.model_rule.max_triangles = int(ov["max_triangles"])  # type: ignore[arg-type]
                if "height_m" in ov:
                    d.model_rule.height_m = float(ov["height_m"])  # type: ignore[arg-type]
                if "max_radius_m" in ov:
                    d.model_rule.max_radius_m = float(ov["max_radius_m"])  # type: ignore[arg-type]

    return deliverables, baseline_text, is_remediation


def _sample_polyline_centerline(
    waypoints: List[List[float]], samples_per_seg: int = 16
) -> List[Tuple[float, float, float, float]]:
    pts = [tuple(float(v) for v in w) for w in waypoints]
    n = len(pts)
    out: List[Tuple[float, float, float, float]] = []
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        cnt = samples_per_seg + (1 if i == n - 2 else 0)
        for s in range(cnt):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = [
                0.5
                * (
                    2.0 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                for k in range(4)
            ]
            out.append((vals[0], vals[1], vals[2], vals[3]))
    return out


def check_terrain_destriping_and_troughs(repo: Path) -> Tuple[List[str], str]:
    """LINT-ART-05 terrain extension: verify 2521x2521 H16 & masks, <3.0x 6-14m FFT ratio, >=160cm stream, >=220cm pool."""
    errs: List[str] = []
    h16_path = repo / "Staging/Terrain/T_HomeValley_H16.png"
    vars_path = repo / "ArtSource/Terrain/HomeValley.vars.json"
    if not h16_path.is_file():
        return [f"Missing staged terrain heightmap {h16_path.relative_to(repo).as_posix()}."], "missing H16"
    if not vars_path.is_file():
        return [f"Missing terrain vars {vars_path.relative_to(repo).as_posix()}."], "missing vars"

    vars_cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    u16 = np.asarray(Image.open(h16_path), dtype=np.float32)
    if u16.shape != (2521, 2521):
        errs.append(f"Staging/Terrain/T_HomeValley_H16.png: Expected 2521x2521, got {u16.shape}.")
        return errs, f"bad shape {u16.shape}"
    if not np.all(np.isfinite(u16)) or float(u16.max() - u16.min()) < 100.0:
        errs.append("Staging/Terrain/T_HomeValley_H16.png: Heightmap contains NaN/Inf or flatline elevation.")

    for mname in (
        "T_HomeValley_Mask_Meadow.png",
        "T_HomeValley_Mask_Bench.png",
        "T_HomeValley_Mask_Rock.png",
        "T_HomeValley_Mask_Woodland.png",
        "T_HomeValley_Mask_Streambed.png",
    ):
        mp = repo / "Staging/Terrain" / mname
        if not mp.is_file():
            errs.append(f"Staging/Terrain/{mname}: Missing biome weightmask.")
        else:
            marr = np.asarray(Image.open(mp))
            if marr.shape[:2] != (2521, 2521):
                errs.append(f"Staging/Terrain/{mname}: Expected 2521x2521, got {marr.shape}.")

    u16_zero = float(vars_cfg["u16ZeroElevation"])
    u16_per_m = float(vars_cfg["u16UnitsPerMeter"])
    spacing_m = float(vars_cfg["vertexSpacingCm"]) / 100.0
    half_ext_m = float(vars_cfg["landscapeHalfExtentCm"]) / 100.0
    height_m = (u16 - u16_zero) / u16_per_m

    # 1. Steep-slope (25-55 deg) continuum-detrended FFT power ratio across 6-14 m wavelengths (< 3.0x)
    gy, gx = np.gradient(height_m, spacing_m)
    slope_deg = np.degrees(np.arctan(np.sqrt(gx * gx + gy * gy)))
    highpass = height_m - gaussian_filter(height_m, sigma=6.0)
    steep_mask = (slope_deg >= 25.0) & (slope_deg <= 55.0)

    tile = 128
    stride = 96
    h, w = height_m.shape
    hann_1d = np.hanning(tile).astype(np.float32)
    win = np.outer(hann_1d, hann_1d)
    fy = np.fft.fftfreq(tile, d=spacing_m)
    fx = np.fft.fftfreq(tile, d=spacing_m)
    fxx, fyy = np.meshgrid(fx, fy)
    freq_mag = np.sqrt(fxx * fxx + fyy * fyy)
    bin_edges = np.linspace(1.0 / 32.0, 1.0 / 4.0, 48)
    bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])
    radial_accum = np.zeros(len(bin_centers), dtype=np.float64)
    tile_count = 0

    for r0 in range(0, h - tile + 1, stride):
        for c0 in range(0, w - tile + 1, stride):
            sm = steep_mask[r0 : r0 + tile, c0 : c0 + tile]
            if float(sm.mean()) < 0.25:
                continue
            patch = highpass[r0 : r0 + tile, c0 : c0 + tile] * sm.astype(np.float32)
            patch = (patch - patch.mean()) * win
            power = np.abs(np.fft.fft2(patch)) ** 2
            for bi in range(len(bin_centers)):
                bmask = (freq_mag >= bin_edges[bi]) & (freq_mag < bin_edges[bi + 1])
                if np.any(bmask):
                    radial_accum[bi] += float(power[bmask].mean())
            tile_count += 1

    fft_ratio = 1.0
    peak_wl = 10.0
    if tile_count > 0:
        radial_power = radial_accum / float(tile_count)
        wavelengths = 1.0 / bin_centers
        log_f = np.log(bin_centers)
        log_p = np.log(np.maximum(radial_power, 1e-18))
        slope_fit, intercept_fit = np.polyfit(log_f, log_p, 1)
        continuum = np.exp(slope_fit * log_f + intercept_fit)
        norm_power = radial_power / np.maximum(continuum, 1e-18)
        band_mask = (wavelengths >= 6.0) & (wavelengths <= 14.0)
        band_p = norm_power[band_mask]
        band_wl = wavelengths[band_mask]
        med = max(float(np.median(band_p)), 1e-12)
        pk_i = int(np.argmax(band_p))
        fft_ratio = float(band_p[pk_i] / med)
        peak_wl = float(band_wl[pk_i])
        if fft_ratio >= 3.0:
            errs.append(
                f"Staging/Terrain/T_HomeValley_H16.png: Steep-slope 6-14m FFT ratio {fft_ratio:.3f}x "
                f"(at {peak_wl:.2f}m) exceeds < 3.0x de-striping limit."
            )

    # 2. Carved streambed depth >= 160 cm along playable centerline (X in [-700, 560])
    dense = _sample_polyline_centerline(vars_cfg["streamWaypointsMeters"], samples_per_seg=14)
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
        f"terrain FFT_6_14m={fft_ratio:.3f}x (<3.0x), "
        f"stream_depth={min_stream_cm:.1f}..{mean_stream_cm:.1f}cm (>=160cm), "
        f"pool_depth={pool_depth_cm:.1f}cm (>=220cm)"
    )
    return errs, info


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
        arr = np.asarray(Image.open(pine_p).convert("RGBA"))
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
        arr = np.asarray(Image.open(bam_p).convert("RGBA"))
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
    deliverables, baseline_text, is_remediation = load_effective_contract(repo, spec_path)
    scoped, scope_prefixes = resolve_scoped_deliverables(deliverables, repo, paths)
    expected_collisions = parse_expected_collisions(baseline_text)
    expected_embeds = parse_expected_rock_embeds(baseline_text)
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
            for idx in range(1, 16):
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
                summary=f"ART_README verified (ART-001..ART-015); {fonts_checked} staged font(s) checked; {len(errs)} error(s)",
                errors=errs,
            )
        )

    # ------------------------------------------------------------------
    # LINT-ART-02: Texture dimensions, bit depth, channels, POT & naming
    # ------------------------------------------------------------------
    tex_items = [d for d in scoped if d.kind == "texture"]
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
    # LINT-ART-03: Normal map & _ORM channel integrity
    # ------------------------------------------------------------------
    if should_run("LINT-ART-03", matchers):
        pbr_items = [d for d in tex_items if d.filename.endswith(("_N.png", "_ORM.png"))]
        if not pbr_items:
            results.append(LintCheckResult("LINT-ART-03", "Normal map & _ORM channel integrity", "SKIP", "No _N or _ORM textures in scope"))
        else:
            errs = []
            for d in pbr_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing PBR map.")
                    continue
                arr = np.asarray(Image.open(fp))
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
            results.append(
                LintCheckResult(
                    "LINT-ART-03",
                    "Normal map & _ORM channel integrity",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(pbr_items)} PBR map(s); {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-04: Seamless 4-way edge continuity & foliage atlas opaque fill
    # ------------------------------------------------------------------
    if should_run("LINT-ART-04", matchers):
        seamless_items = [d for d in tex_items if d.texture_rule and d.texture_rule.seamless_4way]
        check_atlas_fill = not paths or any("Texture" in p or "Foliage" in p or "Concepts_2D" in p for p in paths)
        if not seamless_items and not check_atlas_fill:
            results.append(LintCheckResult("LINT-ART-04", "Seamless 4-way edge continuity & foliage atlas fill", "SKIP", "No seamless/foliage textures in scope"))
        else:
            errs = []
            for d in seamless_items:
                fp = repo / d.rel_path
                if not fp.is_file():
                    errs.append(f"{d.rel_path}: Missing seamless texture.")
                    continue
                arr = np.asarray(Image.open(fp).convert("RGB"), dtype=np.float32)
                lr_diff = float(np.abs(arr[:, 0, :] - arr[:, -1, :]).mean())
                tb_diff = float(np.abs(arr[0, :, :] - arr[-1, :, :]).mean())
                if lr_diff > 12.0 or tb_diff > 12.0:
                    errs.append(f"{d.rel_path}: Seamless edge delta exceeds 12.0 (LR={lr_diff:.2f}, TB={tb_diff:.2f}).")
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
                    "Seamless 4-way edge continuity & foliage atlas fill",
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
    for d in model_items:
        fp = repo / d.rel_path
        if fp.is_file():
            fbx_cache[d.rel_path] = (inspect_fbx(fp), inspect_fbx_extended(fp))

    if should_run("LINT-ART-05", matchers):
        check_terrain = not paths or any("Terrain" in p for p in paths)
        if not model_items and not check_terrain:
            results.append(LintCheckResult("LINT-ART-05", "Terrain de-striping/troughs & binary FBX 7.4+ invariants", "SKIP", "No terrain or FBX meshes in scope"))
        else:
            errs = []
            terrain_summary = ""
            if check_terrain:
                t_errs, terrain_summary = check_terrain_destriping_and_troughs(repo)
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
                        errs.append(f"{d.rel_path}: Rock must extend >= {req_embed:.2f} m below origin (got {fbx.min_up_m}).")
                else:
                    if fbx.min_up_m is not None and fbx.min_up_m < -0.05:
                        errs.append(f"{d.rel_path}: Non-rock pivot extends below origin (min Z={fbx.min_up_m:.3f} m).")

            summary = f"Checked {len(model_items)} FBX model(s)"
            if terrain_summary:
                summary += f"; {terrain_summary}"
            summary += f"; {len(errs)} error(s)"
            results.append(
                LintCheckResult(
                    "LINT-ART-05",
                    "Terrain de-striping/troughs & binary FBX 7.4+ invariants",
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
                ov = REMEDIATION_MODEL_OVERRIDES.get(d.rel_path, {})

                if rule.max_triangles is not None and fbx.triangle_count > rule.max_triangles:
                    errs.append(f"{d.rel_path}: {fbx.triangle_count} tris exceeds max {rule.max_triangles}.")
                if "height_min_m" in ov and "height_max_m" in ov and fbx.max_up_m is not None:
                    h_lo = float(ov["height_min_m"])  # type: ignore[arg-type]
                    h_hi = float(ov["height_max_m"])  # type: ignore[arg-type]
                    if not (h_lo - 1e-3 <= fbx.max_up_m <= h_hi + 1e-3):
                        errs.append(f"{d.rel_path}: Height {fbx.max_up_m:.2f} m outside [{h_lo:.1f}, {h_hi:.1f}] m.")
                elif rule.height_m is not None and fbx.max_up_m is not None:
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
                    # Accept either UCP_ or UCX_ prefix on Bamboo Groves per DEC-045 remediation spec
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
    # LINT-ART-07: WindWeights vertex color attribute on foliage FBXs
    # ------------------------------------------------------------------
    foliage_items = [d for d in model_items if "Staging/Meshes/Foliage/" in d.rel_path]
    if should_run("LINT-ART-07", matchers):
        if not foliage_items:
            results.append(LintCheckResult("LINT-ART-07", "WindWeights vertex color attribute on foliage", "SKIP", "No foliage FBXs in scope"))
        else:
            errs = []
            for d in foliage_items:
                if d.rel_path not in fbx_cache:
                    errs.append(f"{d.rel_path}: Missing foliage FBX.")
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
                if d.art_id in ("ART-003", "ART-004", "ART-005"):
                    has_bark = any(b <= 0.02 for b in bs)
                    has_leaf = any(b >= 0.98 for b in bs)
                    if not (has_bark and has_leaf):
                        errs.append(f"{d.rel_path}: Expected both B=0 (bark/culm) and B=1 (leaf cards) in WindWeights.")
            results.append(
                LintCheckResult(
                    "LINT-ART-07",
                    "WindWeights vertex color attribute on foliage",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(foliage_items)} foliage FBX(s); {len(errs)} error(s)",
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
    # LINT-ART-09: Outward/upward leaf-card normals on all foliage FBXs (DEC-045)
    # ------------------------------------------------------------------
    if should_run("LINT-ART-09", matchers):
        if not foliage_items:
            results.append(LintCheckResult("LINT-ART-09", "Foliage leaf-card outward/upward normal orientation", "SKIP", "No foliage FBXs in scope"))
        else:
            errs = []
            metrics: List[str] = []
            for d in foliage_items:
                if d.rel_path not in fbx_cache:
                    errs.append(f"{d.rel_path}: Missing foliage FBX.")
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
                    "Foliage leaf-card outward/upward normal orientation",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(foliage_items)} foliage FBX(s) [{', '.join(metrics)}]; {len(errs)} error(s)",
                    errs,
                )
            )

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Staging & Asset Pipeline Linter (LINT-ART-01..09).")
    parser.add_argument("--spec", default="docs/specs/v0.1.0-technical-spec.md", help="Technical spec path")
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
