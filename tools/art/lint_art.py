#!/usr/bin/env python3
"""Staging & Asset Pipeline Linter (LINT-ART-01 through LINT-ART-08) for The Winds of Murim.

Usage:
  python tools/art/lint_art.py [--spec docs/specs/v0.1.0-technical-spec.md]
                               [--paths Staging/Terrain Staging/Meshes]
                               [--filter <regex>] [--require-imported] [--format text|json]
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
    collision_hulls: Dict[str, Tuple[List[Tuple[float, float, float]], List[Tuple[int, ...]]]] = field(
        default_factory=dict
    )
    color_layers: Dict[str, List[Tuple[float, float, float, float]]] = field(default_factory=dict)
    render_verts_m: List[Tuple[float, float, float]] = field(default_factory=list)
    render_poly_indices: List[int] = field(default_factory=list)


def inspect_fbx_extended(path: Path) -> FbxExtendedInfo:
    """Parse binary FBX for UV0/UV1, WindWeights vertex colors, and UCX_/UCP_ hulls."""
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
            ext.render_poly_indices = raw_poly_idx

            for sub in obj.children:
                if sub.name == "LayerElementUV":
                    for c in sub.children:
                        if c.name == "UV" and c.props and isinstance(c.props[0], list) and len(c.props[0]) >= 2:
                            ext.uv_layer_count += 1
                            raw_uv = c.props[0]
                            us = [float(raw_uv[i]) for i in range(0, len(raw_uv) - 1, 2)]
                            vs = [float(raw_uv[i + 1]) for i in range(0, len(raw_uv) - 1, 2)]
                            ext.uv_layers_bounds.append((min(us), max(us), min(vs), max(vs)))
                elif sub.name == "LayerElementColor":
                    layer_name = ""
                    raw_colors: List[float] = []
                    color_idx: Optional[List[int]] = None
                    for c in sub.children:
                        if c.name == "Name" and c.props:
                            layer_name = str(c.props[0]).split("\x00", 1)[0].strip()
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
                        ext.color_layers[layer_name or "Color"] = expanded
    return ext


def is_hull_closed_and_convex(
    verts: List[Tuple[float, float, float]],
    polys: List[Tuple[int, ...]],
) -> Tuple[bool, str]:
    if len(verts) < 4 or len(polys) < 4:
        return False, f"degenerate hull ({len(verts)} verts, {len(polys)} polys)"

    # Edge manifoldness / closure check (every undirected edge shared by >= 2 faces)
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

    # Convexity check: all vertices must lie on the same side of every face plane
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
        # Orient normal outward away from centroid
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


def should_run(check_id: str, filter_re: Optional[re.Pattern]) -> bool:
    if filter_re is None:
        return True
    return bool(filter_re.search(check_id))


def resolve_scoped_deliverables(
    deliverables: List[ArtDeliverable],
    repo: Path,
    paths: Optional[Sequence[str]],
) -> Tuple[List[ArtDeliverable], Set[str]]:
    if not paths:
        return deliverables, set()

    prefixes: Set[str] = set()
    explicit_files: Set[str] = set()
    repo_res = repo.resolve()
    for p_str in paths:
        p = Path(p_str)
        full_p = p if p.is_absolute() else (repo / p)
        try:
            rel = full_p.resolve().relative_to(repo_res).as_posix().rstrip("/")
        except ValueError:
            rel = p_str.replace("\\", "/").rstrip("/")
        prefixes.add(rel)
        if full_p.is_file():
            explicit_files.add(rel)
        elif full_p.is_dir():
            for dp, _, fns in os.walk(full_p):
                for fn in fns:
                    fp = (Path(dp) / fn).resolve()
                    try:
                        explicit_files.add(fp.relative_to(repo_res).as_posix())
                    except ValueError:
                        pass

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


def run_lint(
    repo: Path,
    spec_path: Path,
    paths: Optional[Sequence[str]] = None,
    filter_expr: Optional[str] = None,
    require_imported: bool = False,
) -> List[LintCheckResult]:
    spec_text = spec_path.read_text(encoding="utf-8", errors="replace")
    contract = parse_art_contract(spec_text)
    scoped, scope_prefixes = resolve_scoped_deliverables(contract.deliverables, repo, paths)
    expected_collisions = parse_expected_collisions(spec_text)
    expected_embeds = parse_expected_rock_embeds(spec_text)
    filter_re = re.compile(filter_expr, re.IGNORECASE) if filter_expr else None

    results: List[LintCheckResult] = []

    # ------------------------------------------------------------------
    # LINT-ART-01: Provenance, license & static font completeness
    # ------------------------------------------------------------------
    if should_run("LINT-ART-01", filter_re):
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
    if should_run("LINT-ART-02", filter_re):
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
    if should_run("LINT-ART-03", filter_re):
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
    # LINT-ART-04: Seamless 4-way edge continuity
    # ------------------------------------------------------------------
    if should_run("LINT-ART-04", filter_re):
        seamless_items = [d for d in tex_items if d.texture_rule and d.texture_rule.seamless_4way]
        if not seamless_items:
            results.append(LintCheckResult("LINT-ART-04", "Seamless 4-way edge continuity", "SKIP", "No seamless textures in scope"))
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
            results.append(
                LintCheckResult(
                    "LINT-ART-04",
                    "Seamless 4-way edge continuity",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(seamless_items)} seamless texture(s); {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-05 & LINT-ART-06: FBX invariants, bounds & collision hulls
    # ------------------------------------------------------------------
    model_items = [d for d in scoped if d.kind == "model"]
    fbx_cache: Dict[str, Tuple[object, FbxExtendedInfo]] = {}
    for d in model_items:
        fp = repo / d.rel_path
        if fp.is_file():
            fbx_cache[d.rel_path] = (inspect_fbx(fp), inspect_fbx_extended(fp))

    if should_run("LINT-ART-05", filter_re):
        if not model_items:
            results.append(LintCheckResult("LINT-ART-05", "Binary FBX 7.4+ geometry, single-mesh & UV0/UV1 invariants", "SKIP", "No FBX meshes in scope"))
        else:
            errs = []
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
                # Pivot check
                req_embed = expected_embeds.get(d.rel_path)
                if req_embed is not None:
                    if fbx.min_up_m is None or (-fbx.min_up_m) + 1e-3 < req_embed:
                        errs.append(f"{d.rel_path}: Rock must extend >= {req_embed:.2f} m below origin (got {fbx.min_up_m}).")
                else:
                    if fbx.min_up_m is not None and fbx.min_up_m < -0.05:
                        errs.append(f"{d.rel_path}: Non-rock pivot extends below origin (min Z={fbx.min_up_m:.3f} m).")
            results.append(
                LintCheckResult(
                    "LINT-ART-05",
                    "Binary FBX 7.4+ geometry, single-mesh & UV0/UV1 invariants",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(model_items)} FBX model(s); {len(errs)} error(s)",
                    errs,
                )
            )

    if should_run("LINT-ART-06", filter_re):
        if not model_items:
            results.append(LintCheckResult("LINT-ART-06", "Triangle budgets, bounds & UCX_/UCP_ collision hulls", "SKIP", "No FBX meshes in scope"))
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

                req_hulls = expected_collisions.get(d.rel_path, [])
                for hname in req_hulls:
                    if hname not in ext.collision_hulls:
                        errs.append(f"{d.rel_path}: Missing contracted collision hull {hname}.")
                    else:
                        h_verts, h_polys = ext.collision_hulls[hname]
                        ok_hull, reason = is_hull_closed_and_convex(h_verts, h_polys)
                        if not ok_hull:
                            errs.append(f"{d.rel_path}: Collision hull {hname} invalid: {reason}.")
            results.append(
                LintCheckResult(
                    "LINT-ART-06",
                    "Triangle budgets, bounds & UCX_/UCP_ collision hulls",
                    "PASS" if not errs else "FAIL",
                    f"Checked {len(model_items)} FBX model(s); {len(errs)} error(s)",
                    errs,
                )
            )

    # ------------------------------------------------------------------
    # LINT-ART-07: WindWeights vertex color attribute on foliage FBXs
    # ------------------------------------------------------------------
    foliage_items = [d for d in model_items if "Staging/Meshes/Foliage/" in d.rel_path]
    if should_run("LINT-ART-07", filter_re):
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
                # Trees & bamboo must contain BOTH bark/culm (B=0) and leaf cards (B=1)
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
    if should_run("LINT-ART-08", filter_re):
        if not require_imported:
            results.append(
                LintCheckResult(
                    "LINT-ART-08",
                    "Content/ import readiness & zero placeholders",
                    "SKIP",
                    "Pass --require-imported after ARCH-006 UE5 import to verify .uasset presence",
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

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Staging & Asset Pipeline Linter (LINT-ART-01..08).")
    parser.add_argument("--spec", default="docs/specs/v0.1.0-technical-spec.md", help="Technical spec path")
    parser.add_argument("--repo", default=str(REPO_ROOT), help="Repository root")
    parser.add_argument("--paths", nargs="*", default=None, help="Optional scoped paths/directories")
    parser.add_argument("--filter", default=None, help="Optional regex filter on check IDs")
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
