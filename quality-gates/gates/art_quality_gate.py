"""Deterministic Art Quality Gate (AQ-1 .. AQ-8) for the Unreal Engine 5 project.

Compares supplied source art (PNG textures, seamless tiles and sprites, binary FBX
static or skeletal meshes, TTF/OTF fonts) under ``ArtSource/`` against an Art
Delivery Contract using Python 3 standard library only, and checks Unreal import
readiness: UE naming prefixes, power-of-two textures for mipmapped/streamed
textures, maximum texture size, and (with ``--require-imported``) that each source
file has its imported ``.uasset`` under ``Content/``.

``.uasset`` files are binary, so import settings stored inside them (compression,
sRGB, texture group, Nanite) are not read; the contract still records them for the
importer and the gate checks every rule that is observable from the source files.

Two contract styles are understood:

* Contracts that describe **Seamless tile rules** and **Sprite rules** separately
  and state that no 3D model file is accepted. Any model file found in the art
  tree is then a finding.
* Contracts with one set of common texture rules and FBX models.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .common import (
    GateReport,
    Section,
    TableRow,
    find_section,
    git_changed_files,
    git_rev_parse,
    is_git_repo,
    load_waivers,
    parse_sections,
    parse_tables,
    strip_fenced_code_blocks,
)

ART_ID_RE = re.compile(r"\b(ART-\d{3})\b")
ASSET_TOKEN_RE = re.compile(r"`([^`]+?\.(?:png|fbx|ttf|otf))`", re.IGNORECASE)
DIM_RE = re.compile(r"(\d{1,5})\s*[×x]\s*(\d{1,5})", re.IGNORECASE)
HEX_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")
WATERMARK_TEXT_RE = re.compile(
    r"(?:shutterstock|getty\s*images|istockphoto|adobe\s+stock|alamy|depositphotos|dreamstime|watermark)",
    re.IGNORECASE,
)

TEXTURE_EXTS = {".png"}
MODEL_EXTS = {".fbx"}
# Every 3D interchange format Unreal can import; scanned for when a contract forbids 3D models.
MODEL_SCAN_EXTS = {".fbx", ".obj", ".blend", ".dae", ".gltf", ".glb", ".3ds"}
PAIR_RE = re.compile(r"\(\s*(\d{1,5})\s*,\s*(\d{1,5})\s*\)")
PX_RANGE_RE = re.compile(r"(\d{1,5})\s*[–\-]\s*(\d{1,5})")
SPRITE_SEG_RE = re.compile(r"\bsprite\b[^|.;]{0,12}\bcanvas\b", re.IGNORECASE)
OPAQUE_ALPHA = 128  # alpha >= 0.5 counts as opaque
PIVOT_CONTACT_RADIUS_PX = 16
FONT_EXTS = {".ttf", ".otf"}
ALL_ART_EXTS = TEXTURE_EXTS | MODEL_EXTS | FONT_EXTS


# ---------------------------------------------------------------------------
# Contract Data Model
# ---------------------------------------------------------------------------

@dataclass
class TextureRule:
    width: Optional[int] = None
    height: Optional[int] = None
    channels: Optional[str] = None  # "RGB" | "RGBA"
    bit_depth: Optional[int] = 8
    srgb: Optional[bool] = True
    seamless_4way: bool = False
    seamless_lr: bool = False
    require_alpha_variation: bool = False
    exact_bottom_hex: Optional[str] = None
    exact_top_hex: Optional[str] = None
    top_transparent_pct: Optional[float] = None
    outer_lr_fade_pct: Optional[float] = None
    ring_inner_transparent_pct: Optional[float] = None
    ring_outer_transparent_pct: Optional[float] = None
    ring_vertical_scale: Optional[float] = None
    outer_lr_fade_px: Optional[int] = None
    # 2D sprite rules
    is_sprite: bool = False
    pivot_px: Optional[Tuple[int, int]] = None  # from the bottom-left corner
    top_px_min: Optional[int] = None  # highest opaque pixel above the pivot row
    top_px_max: Optional[int] = None
    margin_px: Optional[int] = None  # outer band that must be fully transparent
    max_alpha: Optional[float] = None  # 0..1
    # Airy botanical silhouette fill window & interior sky-gap perforations (PB-01, DEC-061)
    opaque_fill_min_pct: Optional[float] = None
    opaque_fill_max_pct: Optional[float] = None
    min_sky_gap_pct: Optional[float] = None
    import_settings: Dict[str, object] = field(default_factory=dict)

    def needs_pixels(self) -> bool:
        return any(
            (
                self.seamless_4way,
                self.seamless_lr,
                self.require_alpha_variation,
                self.exact_bottom_hex is not None,
                self.exact_top_hex is not None,
                self.top_transparent_pct is not None,
                self.outer_lr_fade_pct is not None,
                self.ring_inner_transparent_pct is not None,
                self.ring_outer_transparent_pct is not None,
                self.outer_lr_fade_px is not None,
                self.pivot_px is not None,
                self.top_px_min is not None,
                self.margin_px is not None,
                self.max_alpha is not None,
                self.opaque_fill_min_pct is not None,
                self.opaque_fill_max_pct is not None,
                self.min_sky_gap_pct is not None,
            )
        )

    def clone_format(self) -> "TextureRule":
        return replace(self, import_settings=dict(self.import_settings))


@dataclass
class ModelRule:
    binary_fbx: bool = True
    up_axis: str = "Z"  # Unreal Engine is Z-up; a contract may state "Y-up" to accept Y-up exports
    allow_rig: bool = False  # skeletal meshes (SK_) may carry a skeleton and skin deformers
    one_mesh: bool = True
    one_material: bool = True
    max_materials: int = 1
    max_materials_explicit: bool = False
    uv0_in_0_1: bool = True
    uv0_tolerance: float = 0.005  # [-0.005, 1.005] strict bound on Clamp/cutout slots
    uv0_wrap_slots: Optional[Tuple[int, ...]] = None
    allow_wrap_uv0: bool = False
    require_uv1: bool = False  # Optional when static lighting is disabled (r.AllowStaticLighting=False)
    require_normals: bool = True
    triangulated: bool = True
    no_rig_anim_cam_light: bool = True
    height_m: Optional[float] = None
    height_tol_pct: float = 10.0
    max_span_xyz_m: Optional[Tuple[float, float, float]] = None
    max_radius_m: Optional[float] = None
    max_triangles: Optional[int] = None
    below_origin_m: Optional[float] = None
    below_origin_pct: Optional[float] = None
    import_settings: Dict[str, object] = field(default_factory=dict)


@dataclass
class FontRule:
    allowed_exts: Tuple[str, ...] = (".ttf", ".otf")
    exact_count: Optional[int] = 1
    static_only: bool = True
    unicode_min: Optional[int] = None
    unicode_max: Optional[int] = None
    license_suffix: Optional[str] = "-LICENSE.txt"


@dataclass
class ArtDeliverable:
    art_id: str
    kind: str  # "texture" | "model" | "font"
    rel_path: str  # POSIX path relative to repo (for font, directory path)
    filename: str
    source_line: int
    texture_rule: Optional[TextureRule] = None
    model_rule: Optional[ModelRule] = None
    font_rule: Optional[FontRule] = None
    companion_of: Optional[str] = None
    ue_package_dir: str = ""  # e.g. "/Game/Environment/Rocks" when the contract names it
    source_rule_text: str = ""


@dataclass
class ParsedArtContract:
    base_dir: str = ""
    require_art_readme_credits: bool = False
    forbid_models: bool = False
    deliverables: List[ArtDeliverable] = field(default_factory=list)
    ue_dirs: Dict[str, str] = field(default_factory=dict)
    skipped_non_file_items: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Contract Parsing
# ---------------------------------------------------------------------------

def _norm_rel(path_str: str) -> str:
    return path_str.strip().strip("`").replace("\\", "/").rstrip("/")


def _resolve_rel_path(token: str, sub_dest: str, base_dir: str) -> str:
    tok = _norm_rel(token)
    if tok.startswith(("ArtSource/", "Staging/", "Content/")):
        return tok
    if sub_dest:
        dest_clean = _norm_rel(sub_dest)
        # Avoid doubling trailing segment if token already starts with subfolder name
        dest_tail = dest_clean.split("/")[-1]
        if tok.startswith(dest_tail + "/"):
            parent = dest_clean.rsplit("/", 1)[0] if "/" in dest_clean else ""
            return f"{parent}/{tok}" if parent else tok
        if "/" not in tok:
            return f"{dest_clean}/{tok}"
        if base_dir and not tok.startswith(base_dir + "/"):
            return f"{_norm_rel(base_dir)}/{tok}"
        return f"{dest_clean}/{tok}"
    if base_dir:
        base_clean = _norm_rel(base_dir)
        base_tail = base_clean.split("/")[-1]
        if tok.startswith(base_tail + "/"):
            parent = base_clean.rsplit("/", 1)[0] if "/" in base_clean else ""
            return f"{parent}/{tok}" if parent else tok
        return f"{base_clean}/{tok}"
    return tok


UE_COMPRESSION_NAMES = {
    "default": "Default",
    "normalmap": "Normalmap",
    "masks": "Masks",
    "grayscale": "Grayscale",
    "hdr": "HDR",
    "userinterface2d": "UserInterface2D",
    "alpha": "Alpha",
    "bc7": "BC7",
    "displacementmap": "DisplacementMap",
    "vectordisplacementmap": "VectorDisplacementmap",
    "distancefieldfont": "DistanceFieldFont",
}


def _parse_import_clause(text: str, base_import: Dict[str, object]) -> Dict[str, object]:
    """Read Unreal texture/mesh import settings named in contract prose.

    Recognised: `compression <Default|Normalmap|Masks|Grayscale|HDR|UserInterface2D|BC7|...>`,
    `sRGB on/off`, `no mipmaps`/`NoMipmaps`/`mipmaps on`, `texture group <Name>`,
    `filter <Nearest|Bilinear|Trilinear|Default>`, `address Wrap|Clamp|Mirror` (or
    `address X Wrap / Y Clamp`), `max size N`, and for meshes `Nanite on/off`.
    """
    imp = dict(base_import)
    comp_m = re.search(r"\bcompression(?:\s+settings?)?\s+`?(?:TC_)?([A-Za-z0-9]+)`?", text, re.IGNORECASE)
    if comp_m and comp_m.group(1).lower() in UE_COMPRESSION_NAMES:
        imp["compression"] = UE_COMPRESSION_NAMES[comp_m.group(1).lower()]
    if re.search(r"\bno\s+mipmaps?\b|\bmipmaps?\s+off\b|\bNoMipmaps\b", text, re.IGNORECASE):
        imp["mipmaps"] = False
    elif re.search(r"\bmipmaps?\s+on\b|\bFromTextureGroup\b", text, re.IGNORECASE):
        imp["mipmaps"] = True
    group_m = re.search(r"\btexture\s+group\s+`?(?:TEXTUREGROUP_)?([A-Za-z0-9_]+)`?", text, re.IGNORECASE)
    if group_m:
        imp["texture_group"] = group_m.group(1)
    filt_m = re.search(r"\bfilter\s+`?(?:TF_)?(Nearest|Bilinear|Trilinear|Default)\b", text, re.IGNORECASE)
    if filt_m:
        imp["filter"] = filt_m.group(1).capitalize()
    max_m = re.search(r"\bmax(?:imum)?\s+(?:texture\s+)?size\s+(\d{2,5})\b", text, re.IGNORECASE)
    if max_m:
        imp["max_texture_size"] = int(max_m.group(1))
    if re.search(r"\bsRGB\s+on\b", text, re.IGNORECASE):
        imp["srgb"] = True
    elif re.search(r"\bsRGB\s+off\b", text, re.IGNORECASE):
        imp["srgb"] = False
    if re.search(r"\bNanite\s+(?:on|enabled)\b", text, re.IGNORECASE):
        imp["nanite"] = True
    elif re.search(r"\bNanite\s+(?:off|disabled)\b", text, re.IGNORECASE):
        imp["nanite"] = False

    # Address (tiling) mode: handle "address X Wrap / Y Clamp" before generic "address Wrap"
    xy_m = re.search(r"\baddress\s+X\s+(Wrap|Clamp|Mirror)\s*/\s*Y\s+(Wrap|Clamp|Mirror)\b", text, re.IGNORECASE)
    if xy_m:
        imp["address_x"] = xy_m.group(1).capitalize()
        imp["address_y"] = xy_m.group(2).capitalize()
    else:
        a_m = re.search(r"\baddress\s+(Wrap|Clamp|Mirror)\b", text, re.IGNORECASE)
        if a_m and not re.search(r"for\s+seamless\s+textures", text, re.IGNORECASE):
            imp["address_x"] = a_m.group(1).capitalize()
            imp["address_y"] = a_m.group(1).capitalize()
    return imp


def _apply_format_clauses(rule: TextureRule, text: str) -> None:
    """Read dimensions, channels, bit depth, and tiling direction."""
    dm = DIM_RE.search(text)
    if dm:
        rule.width = int(dm.group(1))
        rule.height = int(dm.group(2))

    if re.search(r"\bRGBA\b", text, re.IGNORECASE):
        rule.channels = "RGBA"
    elif re.search(r"\bRGB\b", text, re.IGNORECASE):
        rule.channels = "RGB"
    elif re.search(r"\bGrayscale\b", text, re.IGNORECASE):
        rule.channels = "Grayscale"

    bd_m = re.search(r"(\d+)\s*[-\s]?bits?(?:\s+per\s+channel)?\b", text, re.IGNORECASE)
    if bd_m:
        rule.bit_depth = int(bd_m.group(1))

    if re.search(r"\bseamless\s+left[- ]right\b", text, re.IGNORECASE):
        rule.seamless_lr = True
    elif re.search(r"\bseamless\b", text, re.IGNORECASE):
        rule.seamless_4way = True


def _apply_transparent_region_clauses(rule: TextureRule, text: str) -> None:
    """Read where a texture must be transparent: top band, side fade, ring, and canvas margin."""
    top_trans_m = re.search(r"top\s+(\d+(?:\.\d+)?)\s*%\s+fully\s+transparent\b", text, re.IGNORECASE)
    if top_trans_m:
        rule.top_transparent_pct = float(top_trans_m.group(1))

    outer_fade_m = re.search(
        r"outer\s+(\d+(?:\.\d+)?)\s*(%|px|pixels?)\s+"
        r"(?:on\s+each\s+side|at\s+the\s+left\s+and\s+right(?:\s+ends)?)\s+"
        r"(?:fading|fades?)\s+to\s+alpha\s+0\b",
        text,
        re.IGNORECASE,
    )
    if outer_fade_m:
        if outer_fade_m.group(2) == "%":
            rule.outer_lr_fade_pct = float(outer_fade_m.group(1))
        else:
            rule.outer_lr_fade_px = int(float(outer_fade_m.group(1)))

    ring_m = re.search(
        r"fully\s+transparent\s+inside\s+(\d+(?:\.\d+)?)\s*%\s+and\s+outside\s+(\d+(?:\.\d+)?)\s*%",
        text,
        re.IGNORECASE,
    )
    if ring_m:
        rule.ring_inner_transparent_pct = float(ring_m.group(1))
        rule.ring_outer_transparent_pct = float(ring_m.group(2))
        # An obliquely viewed ring is an ellipse: "(scaled by 0.6 vertically)".
        ring_scale_m = re.search(r"scaled\s+by\s+(\d(?:\.\d+)?)\s+vertically", text, re.IGNORECASE)
        if ring_scale_m and float(ring_scale_m.group(1)) > 0:
            rule.ring_vertical_scale = float(ring_scale_m.group(1))

    margin_m = re.search(
        r"outer\s+(\d{1,3})\s*(?:px|pixels?)(?:\s+of\s+the\s+canvas)?\s+(?:are|is)\s+fully\s+transparent"
        r"|\b0\s+on\s+the\s+outer\s+(\d{1,3})\s*(?:px|pixels?)",
        text,
        re.IGNORECASE,
    )
    if margin_m:
        rule.margin_px = int(margin_m.group(1) or margin_m.group(2))


def _apply_alpha_clauses(rule: TextureRule, text: str) -> None:
    """Read alpha ceiling, cutout, and botanical fill rules. Needs ``rule.channels`` to be set."""
    max_alpha_m = re.search(r"\balpha\s+(?:at\s+most|≤|<=)\s*(\d(?:\.\d+)?)", text, re.IGNORECASE)
    if max_alpha_m and 0.0 < float(max_alpha_m.group(1)) <= 1.0:
        rule.max_alpha = float(max_alpha_m.group(1))

    if rule.channels == "RGBA" and re.search(
        r"alpha\s*(?:=|is)|transparent|cut-?out|translucent|fading|fade|ring|aura",
        text,
        re.IGNORECASE,
    ):
        rule.require_alpha_variation = True

    fill_m = re.search(
        r"\b(?:airy|opaque)\s+fill(?:\s+window)?\s*(?:\[|\()?\s*(\d+(?:\.\d+)?)\s*%?\s*[–\-,]\s*(\d+(?:\.\d+)?)\s*%\s*(?:\]|\))?",
        text,
        re.IGNORECASE,
    )
    if fill_m:
        lo_f, hi_f = float(fill_m.group(1)), float(fill_m.group(2))
        rule.opaque_fill_min_pct, rule.opaque_fill_max_pct = min(lo_f, hi_f), max(lo_f, hi_f)

    gap_m = re.search(
        r"\bsky[- ]gaps?(?:\s+perforations?)?\s*(?:>=|≥|at\s+least)\s*(\d+(?:\.\d+)?)\s*%",
        text,
        re.IGNORECASE,
    )
    if gap_m:
        rule.min_sky_gap_pct = float(gap_m.group(1))


def _apply_texture_clauses(rule: TextureRule, text: str, default_seamless_wrap: bool) -> None:
    _apply_format_clauses(rule, text)

    bot_hex_m = re.search(r"bottom\s+row\s+(?:is\s+)?(?:exactly\s+)?`?#([0-9A-Fa-f]{6})`?", text, re.IGNORECASE)
    if bot_hex_m:
        rule.exact_bottom_hex = bot_hex_m.group(1).upper()

    top_hex_m = re.search(r"top\s+row\s+(?:is\s+)?(?:exactly\s+)?`?#([0-9A-Fa-f]{6})`?", text, re.IGNORECASE)
    if top_hex_m:
        rule.exact_top_hex = top_hex_m.group(1).upper()

    _apply_transparent_region_clauses(rule, text)
    _apply_alpha_clauses(rule, text)
    rule.import_settings = _parse_import_clause(text, rule.import_settings)

    # Apply common default wrap policy if wrap wasn't explicitly set in this clause/subsection
    if default_seamless_wrap and "address_x" not in rule.import_settings:
        rule.import_settings["address_x"] = "Wrap" if rule.seamless_4way or rule.seamless_lr else "Clamp"
        rule.import_settings["address_y"] = "Wrap" if rule.seamless_4way else "Clamp"


def _parse_model_metrics(rule: ModelRule, row_map: Dict[str, str], full_row_text: str) -> None:
    # Height
    h_cell = next((v for k, v in row_map.items() if "height" in k), "")
    if h_cell:
        hm = re.search(r"(\d+(?:\.\d+)?)\s*m\b", h_cell, re.IGNORECASE)
        if hm:
            rule.height_m = float(hm.group(1))
    else:
        hm = re.search(r"\bheight\s+(\d+(?:\.\d+)?)\s*m\b", full_row_text, re.IGNORECASE)
        if hm:
            rule.height_m = float(hm.group(1))

    # Radius (canopy radius or footprint radius)
    r_cell = next((v for k, v in row_map.items() if "radius" in k), "")
    rm = re.search(r"(\d+(?:\.\d+)?)\s*m\b", r_cell) if r_cell else None
    if rm:
        rule.max_radius_m = float(rm.group(1))

    # Triangles
    t_cell = next((v for k, v in row_map.items() if "triangle" in k), "")
    t_text = t_cell or full_row_text
    tm = re.search(r"(?:≤|<=)?\s*([\d,]+)(?:\s*triangles?)?", t_text, re.IGNORECASE)
    if tm and (t_cell or re.search(r"\btriangles?\b", full_row_text, re.IGNORECASE)):
        if t_cell:
            rule.max_triangles = int(tm.group(1).replace(",", ""))
        else:
            tm2 = re.search(r"(?:≤|<=)\s*([\d,]+)\s*triangles?", full_row_text, re.IGNORECASE)
            if tm2:
                rule.max_triangles = int(tm2.group(1).replace(",", ""))


def _parse_max_materials(text: str) -> Optional[int]:
    """Parse explicit material slot cap from contract prose or table row."""
    if not text:
        return None
    m_attr = re.search(r"\bmax_materials\s*(?:<=|≤|=|:)?\s*(\d+)\b", text, re.IGNORECASE)
    if m_attr:
        return int(m_attr.group(1))
    m_cap = re.search(
        r"\b(?:up\s+to|at\s+most|<=|≤)\s*(\d+)\s+materials?(?:\s+slots?)?\b",
        text,
        re.IGNORECASE,
    )
    if m_cap:
        return int(m_cap.group(1))
    m_num = re.search(r"\b(\d+)\s+materials?(?:\s+slots?)?\b", text, re.IGNORECASE)
    if m_num:
        return int(m_num.group(1))
    if re.search(r"\b(?:single|one)\s+materials?(?:\s+slots?)?\b", text, re.IGNORECASE):
        return 1
    return None


def _default_max_materials(rel_path: str, filename: str, context_text: str) -> int:
    """Return DEC-061 per-category default material slot cap (trees<=2, arch<=6, rocks/props<=1)."""
    combined = f"{rel_path} {filename} {context_text}".lower()
    is_non_tree_flora = bool(
        re.search(r"\b(?:groundcover|grass|wildflower|reed|shrub|fern|aquatic|debris|log)\b", combined)
    )
    if not is_non_tree_flora and (
        filename.upper().startswith(("SM_TREE_", "SM_BAMBOO_"))
        or bool(re.search(r"\b(?:tree|willow|pine|deciduous|bamboo)\b", combined))
    ):
        return 2
    if filename.upper().startswith(("SM_ARCH_", "SM_BLDG_", "SM_BUILDING_", "SM_KIT_", "SM_MODULAR_")) or bool(
        re.search(
            r"(?:/architecture/|/buildings/|/modular/|/kits/|\b(?:architectural|modular)\s+kits?\b)",
            combined,
        )
    ):
        return 6
    return 1


def _parse_require_uv1(text: str, default: bool = False) -> bool:
    """Return True only when static lighting / LightmapUV is explicitly required."""
    if re.search(
        r"\br\.AllowStaticLighting\s*=\s*False\b|\bUV1\s+optional\b|\bdynamic\s+lighting\b",
        text,
        re.IGNORECASE,
    ):
        return False
    if re.search(
        r"\br\.AllowStaticLighting\s*=\s*True\b|\bLightmapUV\s+required\b|\bUV1\s+required\b",
        text,
        re.IGNORECASE,
    ):
        return True
    return default


def _build_model_rule(
    common_model: ModelRule,
    rel_path: str,
    filename: str,
    row_text: str,
    sub_ctx: Optional[Tuple[str, Optional[float], Optional[float]]] = None,
) -> ModelRule:
    """Build a ModelRule with per-row/per-category max_materials, scoped Wrap UV0, and UV1 policy."""
    sub_title, sub_below_m, sub_below_pct = sub_ctx or ("", None, None)
    explicit_mats = _parse_max_materials(row_text)
    if explicit_mats is None:
        max_mats = _default_max_materials(rel_path, filename, f"{sub_title} {row_text}")
    else:
        max_mats = explicit_mats

    has_wrap_clause = bool(re.search(r"\bWrap\b|\bunconfined\s+UV0\b", row_text, re.IGNORECASE))
    clamp_only_clause = bool(re.search(r"\bClamp\b", row_text, re.IGNORECASE)) and not has_wrap_clause
    allow_wrap = (has_wrap_clause or max_mats >= 2) and not clamp_only_clause

    return ModelRule(
        binary_fbx=common_model.binary_fbx,
        up_axis=common_model.up_axis,
        one_mesh=common_model.one_mesh,
        one_material=(max_mats == 1),
        max_materials=max_mats,
        max_materials_explicit=(explicit_mats is not None),
        uv0_in_0_1=common_model.uv0_in_0_1,
        uv0_tolerance=common_model.uv0_tolerance,
        uv0_wrap_slots=common_model.uv0_wrap_slots,
        allow_wrap_uv0=allow_wrap or common_model.allow_wrap_uv0,
        require_uv1=_parse_require_uv1(row_text, default=common_model.require_uv1),
        require_normals=common_model.require_normals,
        triangulated=common_model.triangulated,
        no_rig_anim_cam_light=common_model.no_rig_anim_cam_light,
        height_tol_pct=common_model.height_tol_pct,
        below_origin_m=sub_below_m,
        below_origin_pct=sub_below_pct,
        import_settings=dict(common_model.import_settings),
    )


def _apply_skeletal(rule: ModelRule, filename: str, text: str) -> None:
    """Skeletal meshes (`SK_` prefix or described as skeletal/rigged) may carry a skeleton and skinning."""
    if filename.upper().startswith("SK_") or re.search(r"\bskeletal\b|\brigged\b", text, re.IGNORECASE):
        rule.allow_rig = True


def _apply_sprite_metrics(rule: TextureRule, row_map: Dict[str, str], text: str) -> None:
    """Read canvas, pivot, and "Top" range of a 2D sprite from table columns or inline text."""
    canvas_cell = next((v for k, v in row_map.items() if "canvas" in k), "")
    cm = DIM_RE.search(canvas_cell) if canvas_cell else None
    if cm:
        rule.width = int(cm.group(1))
        rule.height = int(cm.group(2))

    pivot_cell = next((v for k, v in row_map.items() if "pivot" in k), "")
    pm = (
        PAIR_RE.search(pivot_cell)
        if pivot_cell
        else re.search(r"\bpivot\s*`?\(\s*(\d{1,5})\s*,\s*(\d{1,5})\s*\)", text, re.IGNORECASE)
    )
    if pm:
        rule.pivot_px = (int(pm.group(1)), int(pm.group(2)))

    top_cell = next((v for k, v in row_map.items() if re.match(r"top\b", k)), "")
    tm = PX_RANGE_RE.search(top_cell) if top_cell else None
    if tm:
        lo, hi = int(tm.group(1)), int(tm.group(2))
        rule.top_px_min, rule.top_px_max = min(lo, hi), max(lo, hi)


def _split_rule_paragraphs(preamble: str) -> Tuple[str, str, str]:
    """Split a contract preamble into (generic, seamless-tile, sprite) rule text.

    Paragraphs are recognised by their bold label (``**Seamless tile rules.**``,
    ``**Sprite rules.**``). The sprite-atlas paragraph describes an integration
    asset, not delivered art, and is dropped.
    """
    generic: List[str] = []
    tile: List[str] = []
    sprite: List[str] = []
    for para in re.split(r"\n\s*\n", preamble):
        flat = " ".join(para.split())
        if not flat:
            continue
        label_m = re.match(r"\*\*([^*]+?)\.?\*\*", flat)
        label = label_m.group(1).lower() if label_m else ""
        if re.search(r"\bsprite\s+atlas\b", label):
            continue
        if re.search(r"\bseamless\b|\btile\s+rules\b", label):
            tile.append(flat)
        elif re.search(r"\bsprite\s+rules\b", label):
            sprite.append(flat)
        else:
            generic.append(flat)
    return "\n\n".join(generic), "\n\n".join(tile), "\n\n".join(sprite)


_SJ021_FOLDER_TO_UE: Dict[str, str] = {
    "Kits": "Architecture",
    "Streets": "Ground",
    "Vessels": "Props",
}

_SJ022_FOLDER_TO_UE: Dict[str, str] = {
    "Kits": "Architecture",
    "Streets": "Ground",
    "Vessels": "Props",
    "Connectives": "Connectives",
}

_SJ021_MESH_FAMILIES: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...] = (
    ("ART-020", "Streets/SM_Street_D{d}_Connections", 6, 180000, (490.0, 560.0, 40.0), 6, "UBX"),
    ("ART-021", "Water/SM_Shuangjin{EstuaryWater,CanalNetwork}", 2, 320000, (13000.0, 13000.0, 0.0), 1, "none"),
    ("ART-022", "Kits/SM_Kit_D{d}_{i}", 48, 145000, (24.0, 26.0, 22.0), 6, "UBX"),
    (
        "ART-023",
        "Waterfront/SM_Port_{StoneArch:4,TimberBridge:3,FreightPier:4,Landing:4,Embankment:4,WaterStair:3,BoatShed:3}",
        25,
        85000,
        (48.0, 32.0, 18.0),
        6,
        "UBX",
    ),
    ("ART-024", "Doors/SM_Door_{SingleHinged,DoubleHinged,SlidingLattice,CourtyardGate}_01", 4, 12000, (1.75, 0.18, 3.10), 3, "UBX"),
    (
        "ART-025",
        "Landmarks/SM_Landmark_{BlackMarketDen,CanalWarehouse,PortGuildhall,CustomsHouse,GrandTeahouse,MartialHall,HarborShrine,SignalTower}_{Ext,Int}",
        16,
        320000,
        (55.0, 55.0, 40.0),
        6,
        "UBX",
    ),
    ("ART-026", "Interiors/SM_Int_{Furniture:48,Decor:48}", 96, 18000, (5.0, 5.0, 4.0), 4, "UBX"),
    (
        "ART-027",
        "Props/SM_Trade_{Stall:24,Goods:48,Freight:32,Fishing:24,Amenity:20,Sign:30,Domestic:24,Garden:24,Ritual:16}",
        242,
        24000,
        (10.0, 10.0, 14.0),
        4,
        "UBX",
    ),
    ("ART-027", "Vessels/SM_Vessel_{Junk:4,Merchant:4,Fishing:4,Sampan:4,Utility:2}", 18, 65000, (30.0, 9.0, 24.0), 6, "UCX"),
    ("ART-028", "Lighting/SM_Light_{StreetLantern:4,InteriorLamp:4,HearthEmbers:4,SignalBeacon:4}", 16, 16000, (4.0, 4.0, 6.0), 4, "UBX"),
    (
        "ART-030",
        "Details/SM_Trace_{Ceramic:32,Document:24,Textile:24,Personal:24,Meal:20,Medicine:20,Wear:32}",
        176,
        5500,
        (3.0, 3.0, 2.0),
        2,
        "none",
    ),
)

_SJ022_MESH_FAMILIES: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...] = (
    ("ART-020", "Streets/SM_Street_D{d}_Connections", 6, 210000, (490.0, 560.0, 40.0), 6, "UBX"),
    ("ART-021", "Water/SM_Shuangjin{EstuaryWater,CanalNetwork}", 2, 320000, (13000.0, 13000.0, 0.0), 1, "none"),
    ("ART-022", "Kits/SM_Kit_D{d}_{i}", 60, 165000, (28.0, 28.0, 24.0), 6, "UBX"),
    (
        "ART-023",
        "Waterfront/SM_Port_{StoneArch:4,TimberBridge:3,FreightPier:4,Landing:4,Embankment:4,WaterStair:3,BoatShed:3}",
        25,
        95000,
        (48.0, 32.0, 18.0),
        6,
        "UBX",
    ),
    ("ART-024", "Doors/SM_Door_{SingleHinged,DoubleHinged,SlidingLattice,CourtyardGate}_01", 4, 14000, (1.75, 0.18, 3.10), 3, "UBX"),
    ("ART-024", "Doors/SM_Storefront_{ArcadeBay,FoldedShutter}_01", 2, 14000, (4.20, 0.90, 3.60), 3, "UBX"),
    (
        "ART-025",
        "Landmarks/SM_Landmark_{BlackMarketDen,CanalWarehouse,PortGuildhall,CustomsHouse,GrandTeahouse,MartialHall,HarborShrine,SignalTower}_{Ext,Int}",
        16,
        360000,
        (56.0, 56.0, 44.0),
        6,
        "UBX",
    ),
    ("ART-026", "Interiors/SM_Int_{Furniture:48,Decor:48}", 96, 20000, (5.0, 5.0, 4.0), 4, "UBX"),
    (
        "ART-027",
        "Props/SM_Trade_{Stall:36,Goods:56,Freight:40,Fishing:26,Amenity:30,Sign:42,Domestic:28,Garden:30,Ritual:22}",
        310,
        28000,
        (10.0, 10.0, 14.0),
        4,
        "UBX",
    ),
    ("ART-027", "Vessels/SM_Vessel_{Junk:4,Merchant:4,Fishing:4,Sampan:4,Utility:2}", 18, 68000, (30.0, 9.0, 24.0), 6, "UCX"),
    ("ART-028", "Lighting/SM_Light_{StreetLantern:6,LanternGarland:4,InteriorLamp:6,HearthEmbers:4,SignalBeacon:4}", 24, 18000, (12.0, 4.0, 6.0), 4, "UBX"),
    (
        "ART-030",
        "Details/SM_Trace_{Ceramic:32,Document:24,Textile:24,Personal:24,Meal:20,Medicine:20,Wear:32}",
        176,
        5500,
        (3.0, 3.0, 2.0),
        2,
        "none",
    ),
    (
        "ART-033",
        "Connectives/SM_Conn_{Paifang:6,CourtyardWall:12,MarketArcade:8,OverheadSpan:12,MasonryRetain:10,CivicFocal:12}",
        60,
        110000,
        (24.0, 16.0, 14.0),
        6,
        "UBX",
    ),
)

_SJ0212_MESH_FAMILIES: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...] = (
    ("ART-020", "Streets/SM_Street_D{d}_Connections", 6, 280000, (490.0, 560.0, 40.0), 6, "UBX"),
    *_SJ022_MESH_FAMILIES[1:-1],
    (
        "ART-033",
        "Connectives/SM_Conn_{Paifang:6,CourtyardWall:12,MarketArcade:9,OverheadSpan:12,MasonryRetain:10,CivicFocal:12}",
        61,
        110000,
        (24.0, 16.0, 14.0),
        6,
        "UBX",
    ),
)

_SJ0213_MESH_FAMILIES: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...] = (
    ("ART-020", "Streets/SM_Street_D{d}_Connections", 6, 280000, (490.0, 560.0, 40.0), 6, "UBX"),
    *_SJ022_MESH_FAMILIES[1:-1],
    (
        "ART-033",
        "Connectives/SM_Conn_{Paifang:6,CourtyardWall:12,MarketArcade:10,OverheadSpan:12,MasonryRetain:11,CivicFocal:12}",
        63,
        110000,
        (24.0, 16.0, 14.0),
        6,
        "UBX",
    ),
)

_SJ0214_MESH_FAMILIES: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...] = (
    ("ART-020", "Streets/SM_Street_D{d}_Connections", 6, 280000, (490.0, 560.0, 40.0), 6, "UBX"),
    *_SJ022_MESH_FAMILIES[1:-1],
    (
        "ART-033",
        "Connectives/SM_Conn_{Paifang:7,CourtyardWall:12,MarketArcade:11,OverheadSpan:13,MasonryRetain:12,CivicFocal:13}",
        68,
        110000,
        (24.0, 16.0, 14.0),
        6,
        "UBX",
    ),
)

_SJ0217_MESH_FAMILIES = (
    *_SJ0214_MESH_FAMILIES,
    ("ART-026", "Interiors/SM_Int_Furniture_{49,50,51}", 3, 18000, (1.8, 0.9, 1.0), 3, "UBX"),
)

_SJ0218A_MESH_FAMILIES = (
    *_SJ0217_MESH_FAMILIES,
    ("ART-027", "Props/SM_Trade_Sign_43", 1, 28000, (5.8, 1.2, 1.8), 4, "UBX"),
    ("ART-027", "Props/SM_Trade_Domestic_29", 1, 28000, (.6, .6, 1.3), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Furniture_{52,53,54,55,56}", 5, 18000, (1.8, .9, 2.4), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Decor_{49,50,51,52,53}", 5, 18000, (.7, .65, .65), 3, "UBX"),
    ("ART-027", "Props/SM_Trade_Freight_{41,42,43}", 3, 28000, (10.0, 10.0, 14.0), 3, "UBX"),
    ("ART-022", "Kits/SM_Kit_D2_{11,12,13}", 3, 65000, (7.1, 10.6, 10.3), 6, "UBX"),
    ("ART-026", "Interiors/SM_Int_Furniture_{57,58,59}", 3, 18000, (1.75, 1.3, 2.4), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Decor_{54,55,56}", 3, 18000, (1.05, .68, .8), 3, "UBX"),
    ("ART-027", "Props/SM_Trade_Sign_{44,45,46}", 3, 28000, (4.6, 1.1, 1.5), 4, "UBX"),
    ("ART-022", "Kits/SM_Kit_D1_{14,15,16,17,18}", 5, 65000, (8.7, 10.6, 10.8), 6, "UBX"),
    ("ART-026", "Interiors/SM_Int_Furniture_{60,61,62,63,64,65}", 6, 18000, (2.35, 1.05, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Decor_{57,58,59,60,61,62}", 6, 18000, (1.2, .6, .55), 3, "UBX"),
    ("ART-027", "Props/SM_Trade_Sign_{47,48,49,50,51}", 5, 28000, (4.8, .9, 1.6), 4, "UBX"),
    ("ART-027", "Props/SM_Trade_Freight_44", 1, 28000, (5.6, 2.5, 1.9), 3, "UBX"),
    ("ART-027", "Props/SM_Trade_Freight_45", 1, 28000, (5.2, 1.5, 6.5), 3, "UBX"),
)

_SJ0218B_DISTRICT_MODELS = (
    ("ART-022", "Kits/SM_Kit_D3_{11,12,13}", 3, 65000, (28.0, 28.0, 24.0), 6, "UBX"),
    ("ART-022", "Kits/SM_Kit_D4_{11,12,13,14,15,16}", 6, 165000, (28.0, 28.0, 24.0), 6, "UBX"),
    ("ART-026", "Interiors/SM_Int_Registry_{01,02,03,04,05,06,07,08,09}", 9, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Registry_{10,11,12,13,14,15,16,17,18,19,20,21,22,23}", 14, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Registry_{24,25,26,27,28,29,30,31,32,33,34,35}", 12, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Atelier_{01,02,03,04,05,06,07,08,09,10}", 10, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Atelier_{11,12,13,14,15,16,17,18,19,20}", 10, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Atelier_{21,22,23,24,25,26,27,28,29,30,31}", 11, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Atelier_{32,33,34,35,36,37,38,39,40,41}", 10, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-026", "Interiors/SM_Int_Atelier_{42,43,44,45}", 4, 18000, (2.0, 1.0, 2.0), 3, "UBX"),
    ("ART-030", "Details/SM_Trace_Wear_33", 1, 5500, (1.92, 5.26, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_34", 1, 5500, (1.58, 2.64, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_35", 1, 5500, (1.74, 3.42, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_36", 1, 5500, (1.86, 3.42, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_37", 1, 5500, (1.92, 5.78, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_38", 1, 5500, (1.68, 4.60, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_39", 1, 5500, (1.94, 5.80, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_40", 1, 5500, (1.94, 5.00, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_41", 1, 5500, (1.80, 3.14, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_42", 1, 5500, (1.92, 3.30, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_43", 1, 5500, (1.86, 4.92, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_44", 1, 5500, (1.92, 5.28, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_45", 1, 5500, (1.40, 5.92, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_46", 1, 5500, (1.32, 5.54, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_47", 1, 5500, (1.32, 5.76, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_48", 1, 5500, (1.42, 6.16, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_49", 1, 5500, (1.74, 3.08, 0.01), 1, "none"),
    ("ART-030", "Details/SM_Trace_Wear_50", 1, 5500, (1.88, 3.32, 0.01), 1, "none"),
)

_SJ0218B_MESH_FAMILIES = (
    *_SJ0217_MESH_FAMILIES,
    ("ART-027", "Props/SM_Trade_Sign_{43,44,45,46,47,48,49,50,51,52,53}", 11, 12000, (1.6, .2, 1.7), 4, "UBX"),
    *_SJ0218B_DISTRICT_MODELS,
)

_SJ0219_MESH_FAMILIES = (
    *_SJ0218A_MESH_FAMILIES,
    ("ART-027", "Props/SM_Trade_Sign_{52,53,54,55,56,57,58,59,60,61,62}", 11, 12000, (1.6, .2, 1.7), 4, "UBX"),
    *_SJ0218B_DISTRICT_MODELS,
)

_SJ0218C_DISTRICT_MODELS = (
    ("ART-022","Kits/SM_Kit_D6_{11,12,13,14}",4,165000,(28.,28.,24.),6,"UBX"),
    ("ART-026","Interiors/SM_Int_{CrestCraft:13,SilkShop:7,Weaving:6}",26,20000,(5.,5.,4.),4,"UBX"),
    ("ART-027","Props/SM_Trade_{CrestSign:3,CrestWork:7,Harvest:6,Orchard:5,Persimmon:4,SilkBanner:2}",27,28000,(10.,10.,14.),4,"UBX"),
)

_SJ021_DETAIL_FAMILIES: Tuple[str, ...] = ("Joinery", "Trade", "Household", "Textile", "Lettering", "Contact")
_SJ022_CONNECTIVE_FAMILIES: Tuple[str, ...] = ("ConnectiveStone", "WeatheredPlaster", "BazaarCloth", "CurvedFlagstone")
_CLOSED_INVENTORY_RE = re.compile(r"\*\*Closed inventory\s+`([A-Za-z0-9_-]+)`\*\*")


def _expand_sj021_pattern(pattern: str, kit_count: int = 8) -> List[str]:
    """Deterministically expand a single SJ021/SJ022 folder/stem pattern into relative .fbx paths."""
    m = re.search(r"\{([^{}]+)\}", pattern)
    if not m:
        return [pattern]
    prefix = pattern[: m.start()]
    suffix = pattern[m.end() :]
    inner = m.group(1)
    if inner == "d":
        choices = [str(d) for d in range(1, 7)]
    elif inner == "i":
        choices = [f"{i:02d}" for i in range(1, kit_count + 1)]
    else:
        choices = []
        for token in inner.split(","):
            tok = token.strip()
            if ":" in tok:
                name, count_s = tok.split(":", 1)
                count = int(count_s)
                for idx in range(1, count + 1):
                    choices.append(f"{name}_{idx:02d}")
            else:
                choices.append(tok)
    results: List[str] = []
    for ch in choices:
        results.extend(_expand_sj021_pattern(f"{prefix}{ch}{suffix}", kit_count=kit_count))
    return results


def _preserve_v020_parent_rules(recipe: str, parent_spec_path: Optional[Path] = None) -> Tuple[ParsedArtContract, List[ArtDeliverable]]:
    """Load pinned v0.2.0 parent spec and return its 209 preserved deliverables."""
    if parent_spec_path is None:
        parent_spec_path = Path(__file__).resolve().parents[2] / "docs" / "specs" / "v0.2.0-technical-spec.md"
    if not parent_spec_path.is_file():
        raise ValueError(f"{recipe} expansion failed: pinned parent spec missing at {parent_spec_path}")

    parent_text = parent_spec_path.read_text(encoding="utf-8", errors="replace")
    parent_lines = parent_text.splitlines()
    parent_parsed = parse_art_contract(parent_text)
    if len(parent_parsed.deliverables) != 272:
        raise ValueError(f"{recipe} parent spec expected 272 deliverables, got {len(parent_parsed.deliverables)}")

    preserved: List[ArtDeliverable] = []
    for d in parent_parsed.deliverables:
        if d.kind == "model" and d.rel_path.startswith("Staging/Meshes/Shuangjin/"):
            if not (
                d.rel_path.startswith("Staging/Meshes/Shuangjin/Terrain/")
                or d.rel_path.startswith("Staging/Meshes/Shuangjin/Vista/")
            ):
                continue
        src_text = (
            parent_lines[d.source_line - 1].strip()
            if 1 <= d.source_line <= len(parent_lines)
            else f"inherited:{d.rel_path}"
        )
        preserved.append(
            ArtDeliverable(
                art_id=d.art_id,
                kind=d.kind,
                rel_path=d.rel_path,
                filename=d.filename,
                source_line=0,
                texture_rule=d.texture_rule,
                model_rule=d.model_rule,
                font_rule=d.font_rule,
                companion_of=d.companion_of,
                ue_package_dir=d.ue_package_dir,
                source_rule_text=src_text,
            )
        )
    if len(preserved) != 209:
        raise ValueError(f"{recipe} expected 209 preserved parent deliverables, got {len(preserved)}")
    return parent_parsed, preserved


def _build_sj_mesh_deliverables(
    recipe: str,
    families: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...],
    folder_to_ue: Dict[str, str],
    kit_count: int,
    expected_count: int,
    urban_street_uv: bool = False,
) -> List[ArtDeliverable]:
    """Expand SJ021/SJ022 mesh family definitions into ArtDeliverable rules."""
    models: List[ArtDeliverable] = []
    for art_id, pat, fam_count, max_tris, span_xyz, max_slots, coll in families:
        expanded = _expand_sj021_pattern(pat, kit_count=kit_count)
        if len(expanded) != fam_count:
            raise ValueError(f"{recipe} family {art_id} ({pat}) expected {fam_count} files, got {len(expanded)}")
        for item in expanded:
            folder, stem = item.split("/", 1)
            ue_folder = folder_to_ue.get(folder, folder)
            rel_path = f"Staging/Meshes/Shuangjin/{folder}/{stem}.fbx"
            ue_dir = f"/Game/Environment/Shuangjin/{ue_folder}"
            is_water = art_id == "ART-021"
            m_rule = ModelRule(
                binary_fbx=True,
                up_axis="Z",
                allow_rig=False,
                one_mesh=True,
                one_material=(max_slots == 1),
                max_materials=max_slots,
                max_materials_explicit=True,
                uv0_in_0_1=False,
                allow_wrap_uv0=True,
                require_uv1=False,
                require_normals=True,
                triangulated=True,
                no_rig_anim_cam_light=True,
                height_m=0.0 if is_water else None,
                height_tol_pct=0.0 if is_water else 10.0,
                max_span_xyz_m=span_xyz,
                max_triangles=65000 if recipe in ("SJ0216", "SJ0217", "SJ0218A", "SJ0218B", "SJ0218C", "SJ0219", "SJ0220") and stem.startswith("SM_Kit_D3_") else max_tris,
            )
            uv_note = "; 256-1024 px/m" if (urban_street_uv and art_id == "ART-020") else ""
            models.append(
                ArtDeliverable(
                    art_id=art_id,
                    kind="model",
                    rel_path=rel_path,
                    filename=f"{stem}.fbx",
                    source_line=0,
                    model_rule=m_rule,
                    ue_package_dir=ue_dir,
                    source_rule_text=(
                        f"{recipe} {art_id} {rel_path} -> {ue_dir} "
                        f"(tris<={max_tris}; span<={span_xyz[0]}x{span_xyz[1]}x{span_xyz[2]}m; "
                        f"slots<={max_slots}; collision={coll}{uv_note})"
                    ),
                )
            )
    if len(models) != expected_count:
        raise ValueError(f"{recipe} expected {expected_count} models, got {len(models)}")
    return models


def _build_sj_pbr_triplet_deliverables(
    recipe: str,
    label: str,
    families: Tuple[str, ...],
    staging_subdir: str,
    ue_dir: str,
    art_id: str,
) -> List[ArtDeliverable]:
    """Expand 2048x2048 RGB8 _D/_N/_ORM texture triplets for SJ021 Detail and SJ022 Connectives."""
    texs: List[ArtDeliverable] = []
    comp_map = {
        "D": (True, "Default"),
        "N": (False, "Normalmap"),
        "ORM": (False, "Masks"),
    }
    for fam in families:
        # ART_README: repeat trim horizontally, never sample the adjacent
        # vertical band. Only the continuous flagstone field wraps both axes.
        x_mode = "Wrap" if staging_subdir == "Connectives" else "Clamp"
        y_mode = "Wrap" if fam == "CurvedFlagstone" and staging_subdir == "Connectives" else "Clamp"
        for suffix in ("D", "N", "ORM"):
            srgb_flag, compression = comp_map[suffix]
            fname = f"T_SJ_{fam}_{suffix}.png"
            rel_path = f"Staging/Textures/Shuangjin/{staging_subdir}/{fname}"
            t_rule = TextureRule(
                width=2048,
                height=2048,
                channels="RGB",
                bit_depth=8,
                srgb=srgb_flag,
                seamless_4way=False,
                import_settings={
                    "srgb": srgb_flag,
                    "compression": compression,
                    "mip_gen": "Full",
                    "lod_group": "World",
                    "address_x": x_mode,
                    "address_y": y_mode,
                },
            )
            texs.append(
                ArtDeliverable(
                    art_id=art_id,
                    kind="texture",
                    rel_path=rel_path,
                    filename=fname,
                    source_line=0,
                    texture_rule=t_rule,
                    ue_package_dir=ue_dir,
                    source_rule_text=f"{recipe} {label} {rel_path} -> {ue_dir} (2048x2048 RGB8 address X {x_mode} / Y {y_mode} Full)",
                )
            )
    return texs


def _build_sj_contact_map_deliverable(recipe: str) -> ArtDeliverable:
    return ArtDeliverable(
        art_id="ART-021",
        kind="texture",
        rel_path="Staging/Terrain/T_Shuangjin_ContactMap.png",
        filename="T_Shuangjin_ContactMap.png",
        source_line=0,
        texture_rule=TextureRule(
            width=2048,
            height=2048,
            channels="RGBA",
            bit_depth=8,
            srgb=False,
            seamless_4way=False,
            import_settings={
                "srgb": False,
                "compression": "VectorDisplacementmap",
                "mip_gen": "NoMipmaps",
                "mipmaps": False,
                "lod_group": "World",
                "address_x": "Clamp",
                "address_y": "Clamp",
            },
        ),
        ue_package_dir="/Game/Environment/Shuangjin/Water",
        source_rule_text=(
            f"{recipe} ART-021 Staging/Terrain/T_Shuangjin_ContactMap.png -> "
            "/Game/Environment/Shuangjin/Water (2048x2048 RGBA8 linear VectorDisplacementmap NoMipmaps Clamp)"
        ),
    )


def _finalize_closed_sj_contract(
    recipe: str,
    expected_total: int,
    parent_parsed: ParsedArtContract,
    all_deliverables: List[ArtDeliverable],
) -> ParsedArtContract:
    seen_paths: Set[str] = set()
    for d in all_deliverables:
        if d.rel_path in seen_paths:
            raise ValueError(f"{recipe} duplicate deliverable path: {d.rel_path}")
        seen_paths.add(d.rel_path)
    if len(all_deliverables) != expected_total:
        raise ValueError(f"{recipe} expected {expected_total} total deliverables, got {len(all_deliverables)}")

    ue_dirs: Dict[str, str] = dict(parent_parsed.ue_dirs)
    for d in all_deliverables:
        if d.ue_package_dir and d.art_id not in ue_dirs:
            ue_dirs[d.art_id] = d.ue_package_dir

    return ParsedArtContract(
        base_dir=parent_parsed.base_dir or "Staging",
        require_art_readme_credits=True,
        forbid_models=False,
        deliverables=all_deliverables,
        ue_dirs=ue_dirs,
    )


def _expand_sj021_contract(text: str, parent_spec_path: Optional[Path] = None) -> ParsedArtContract:
    """Expand the closed SJ021 v0.2.1 art contract from pinned v0.2.0 parent + SJ021 recipes (877 rules)."""
    parent_parsed, preserved = _preserve_v020_parent_rules("SJ021", parent_spec_path)
    rebuilt_models = _build_sj_mesh_deliverables(
        "SJ021", _SJ021_MESH_FAMILIES, _SJ021_FOLDER_TO_UE, kit_count=8, expected_count=649
    )
    detail_textures = _build_sj_pbr_triplet_deliverables(
        "SJ021", "Detail", _SJ021_DETAIL_FAMILIES, "Detail", "/Game/Environment/Shuangjin/Detail", "ART-030"
    )
    contact_map = _build_sj_contact_map_deliverable("SJ021")
    return _finalize_closed_sj_contract(
        "SJ021", 877, parent_parsed, [*preserved, *rebuilt_models, *detail_textures, contact_map]
    )


def _expand_sj_v3_contract(
    recipe: str,
    families: Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...],
    expected_models: int,
    expected_total: int,
    parent_spec_path: Optional[Path] = None,
) -> ParsedArtContract:
    """Expand a closed SJ022/SJ0212 Shuangjin v3 art contract from pinned v0.2.0 parent."""
    parent_parsed, preserved = _preserve_v020_parent_rules(recipe, parent_spec_path)
    city_models = _build_sj_mesh_deliverables(
        recipe,
        families,
        _SJ022_FOLDER_TO_UE,
        kit_count=10,
        expected_count=expected_models,
        urban_street_uv=True,
    )
    detail_textures = _build_sj_pbr_triplet_deliverables(
        recipe, "Detail", _SJ021_DETAIL_FAMILIES, "Detail", "/Game/Environment/Shuangjin/Detail", "ART-030"
    )
    connective_textures = _build_sj_pbr_triplet_deliverables(
        recipe,
        "Connectives",
        _SJ022_CONNECTIVE_FAMILIES,
        "Connectives",
        "/Game/Environment/Shuangjin/Connectives",
        "ART-033",
    )
    contact_map = _build_sj_contact_map_deliverable(recipe)
    paving_exclude_mask = ArtDeliverable(
        art_id="ART-020",
        kind="texture",
        rel_path="Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png",
        filename="T_Shuangjin_Mask_PavingExclude.png",
        source_line=0,
        texture_rule=TextureRule(
            width=1009,
            height=1009,
            channels="Grayscale",
            bit_depth=8,
            srgb=False,
            seamless_4way=False,
            import_settings={
                "srgb": False,
                "compression": "Grayscale",
                "mip_gen": "NoMipmaps",
                "mipmaps": False,
                "lod_group": "World",
                "filter": "Nearest",
                "address_x": "Clamp",
                "address_y": "Clamp",
            },
        ),
        ue_package_dir="/Game/Environment/Shuangjin/Ground",
        source_rule_text=(
            f"{recipe} ART-020 Staging/Terrain/T_Shuangjin_Mask_PavingExclude.png -> "
            "/Game/Environment/Shuangjin/Ground (1009x1009 Grayscale8 linear Grayscale NoMipmaps Nearest Clamp)"
        ),
    )
    return _finalize_closed_sj_contract(
        recipe,
        expected_total,
        parent_parsed,
        [*preserved, *city_models, *detail_textures, *connective_textures, contact_map, paving_exclude_mask],
    )


def _expand_sj022_contract(text: str, parent_spec_path: Optional[Path] = None) -> ParsedArtContract:
    """Expand the closed SJ022 v0.2.2 art contract from pinned v0.2.0 parent + SJ022 recipes (1,040 rules)."""
    return _expand_sj_v3_contract("SJ022", _SJ022_MESH_FAMILIES, 799, 1040, parent_spec_path)


def _expand_sj0212_contract(text: str, parent_spec_path: Optional[Path] = None) -> ParsedArtContract:
    """Expand the closed SJ0212 v0.2.12 art contract from pinned v0.2.0 parent + SJ0212 recipes (1,041 rules)."""
    return _expand_sj_v3_contract("SJ0212", _SJ0212_MESH_FAMILIES, 800, 1041, parent_spec_path)


def _expand_sj0213_contract(text: str, parent_spec_path: Optional[Path] = None) -> ParsedArtContract:
    """Expand the closed SJ0213 v0.2.13 art contract from pinned v0.2.0 parent + SJ0213 recipes (1,043 rules)."""
    return _expand_sj_v3_contract("SJ0213", _SJ0213_MESH_FAMILIES, 802, 1043, parent_spec_path)


def _expand_sj0214_contract(text: str, parent_spec_path: Optional[Path] = None) -> ParsedArtContract:
    """Expand the closed SJ0214 v0.2.14 art contract from pinned v0.2.0 parent + SJ0214 recipes (1,048 rules)."""
    return _expand_sj_v3_contract("SJ0214", _SJ0214_MESH_FAMILIES, 807, 1048, parent_spec_path)


def _expand_sj0216_contract(text: str, parent_spec_path: Optional[Path] = None) -> ParsedArtContract:
    """Expand the closed SJ0216 v0.2.16 art contract from pinned v0.2.0 parent + SJ0216 recipes (1,048 rules)."""
    return _expand_sj_v3_contract("SJ0216", _SJ0214_MESH_FAMILIES, 807, 1048, parent_spec_path)


# Closed inventories expanded straight from (mesh families, expected models, expected total).
_CLOSED_V3_RECIPES: Dict[
    str, Tuple[Tuple[Tuple[str, str, int, int, Tuple[float, float, float], int, str], ...], int, int]
] = {
    "SJ0217": (_SJ0217_MESH_FAMILIES, 810, 1051),
    "SJ0218A": (_SJ0218A_MESH_FAMILIES, 861, 1102),
    "SJ0218B": (_SJ0218B_MESH_FAMILIES, 928, 1169),
    "SJ0218C": (_SJ0217_MESH_FAMILIES + _SJ0218C_DISTRICT_MODELS, 867, 1108),
    "SJ0219": (_SJ0219_MESH_FAMILIES, 979, 1220),
    "SJ0220": (_SJ0219_MESH_FAMILIES + _SJ0218C_DISTRICT_MODELS, 1036, 1277),
}

_CLOSED_RECIPE_EXPANDERS: Dict[str, Callable[[str], ParsedArtContract]] = {
    "SJ021": _expand_sj021_contract,
    "SJ022": _expand_sj022_contract,
    "SJ0212": _expand_sj0212_contract,
    "SJ0213": _expand_sj0213_contract,
    "SJ0214": _expand_sj0214_contract,
    "SJ0216": _expand_sj0216_contract,
}

_NO_ASSET_FILE_RE = re.compile(r"\bno\s+(?:image|asset)\s+file\b", re.IGNORECASE)


def _expand_closed_inventory(recipe: str, text: str) -> ParsedArtContract:
    expander = _CLOSED_RECIPE_EXPANDERS.get(recipe)
    if expander is not None:
        return expander(text)
    if recipe in _CLOSED_V3_RECIPES:
        families, expected_models, expected_total = _CLOSED_V3_RECIPES[recipe]
        return _expand_sj_v3_contract(recipe, families, expected_models, expected_total)
    raise ValueError(f"Unknown closed inventory recipe: {recipe}")


@dataclass
class _ContractDefaults:
    """Rules stated in the contract preamble that every ART-NNN subsection starts from."""

    texture: TextureRule
    tile: Optional[TextureRule]
    sprite: Optional[TextureRule]
    model: ModelRule
    seamless_wrap: bool
    companion_albedo: bool


@dataclass
class _ArtSection:
    """One ART-NNN subsection while its deliverables are read."""

    parsed: ParsedArtContract
    defaults: _ContractDefaults
    seen_paths: Set[str]
    art_id: str
    section: Section
    dest: str
    texture_base: TextureRule
    as_texture_clause: str
    albedo_rule: TextureRule
    below_m: Optional[float]
    below_pct: Optional[float]

    def add(self, deliverable: ArtDeliverable) -> bool:
        """Append a deliverable unless its path is already contracted."""
        if deliverable.rel_path in self.seen_paths:
            return False
        self.seen_paths.add(deliverable.rel_path)
        self.parsed.deliverables.append(deliverable)
        return True

    def texture_defaults(self, seg_text: str, header_keys: Iterable[str]) -> TextureRule:
        """Pick sprite, seamless-tile, or plain texture defaults for one deliverable."""
        sprite, tile = self.defaults.sprite, self.defaults.tile
        if sprite is not None and (
            SPRITE_SEG_RE.search(seg_text) or any("pivot" in k or "canvas" in k for k in header_keys)
        ):
            return sprite.clone_format()
        if tile is not None and re.search(r"\bseamless\b(?!\s+left[- ]right)", seg_text, re.IGNORECASE):
            base = tile.clone_format()
            if self.as_texture_clause:
                base.import_settings = _parse_import_clause(self.as_texture_clause, base.import_settings)
            return base
        return self.texture_base.clone_format()

    def model_deliverable(
        self, rel_path: str, line_no: int, row_map: Dict[str, str], row_text: str
    ) -> ArtDeliverable:
        filename = Path(rel_path).name
        rule = _build_model_rule(
            self.defaults.model, rel_path, filename, row_text, (self.section.title, self.below_m, self.below_pct)
        )
        _parse_model_metrics(rule, row_map, row_text)
        _apply_skeletal(rule, filename, row_text)
        return ArtDeliverable(
            art_id=self.art_id,
            kind="model",
            rel_path=rel_path,
            filename=filename,
            source_line=line_no,
            model_rule=rule,
        )


def _split_contract_sections(text: str) -> Tuple[List[Section], str]:
    """Return the ART-NNN subsections of the contract and the preamble before the first one."""
    sections = parse_sections(text)
    contract_sec = find_section(sections, r"\bart\s+delivery\s+contracts?\b", r"\basset\s+pipeline\b", r"\bart\s+contracts?\b")
    lines = text.splitlines()
    if contract_sec is None:
        subsecs = [s for s in sections if ART_ID_RE.search(s.title)]
        first_sub_line = subsecs[0].start_line if subsecs else 1
        return subsecs, "\n".join(lines[: max(0, first_sub_line - 1)])

    subsecs = [
        s
        for s in sections
        if s.start_line > contract_sec.start_line
        and s.end_line <= contract_sec.end_line
        and ART_ID_RE.search(s.title)
    ]
    first_sub_line = subsecs[0].start_line if subsecs else contract_sec.end_line + 1
    preamble = "\n".join(
        line for idx, line in enumerate(lines, start=1) if contract_sec.start_line < idx < first_sub_line
    )
    return subsecs, preamble


def _parse_common_model_rule(preamble: str) -> ModelRule:
    rule = ModelRule()
    tol_m = re.search(r"±\s*(\d+(?:\.\d+)?)\s*%", preamble)
    if tol_m:
        rule.height_tol_pct = float(tol_m.group(1))
    if re.search(r"\bY-up\b", preamble) and not re.search(r"\bZ-up\b", preamble):
        rule.up_axis = "Y"
    pre_mats = _parse_max_materials(preamble)
    if pre_mats is not None:
        rule.max_materials = pre_mats
        rule.one_material = pre_mats == 1
    rule.require_uv1 = _parse_require_uv1(preamble, default=False)
    rule.import_settings = {k: v for k, v in _parse_import_clause(preamble, {}).items() if k == "nanite"}
    if re.search(r"materials\s+not\s+imported|import\s+materials\s+off", preamble, re.IGNORECASE):
        rule.import_settings["import_materials"] = False
    return rule


def _parse_contract_defaults(preamble: str) -> _ContractDefaults:
    # A strictly 2D contract states seamless-tile and sprite rules separately; keep their
    # import settings apart instead of reading one mixed set from the whole preamble.
    generic_text, tile_text, sprite_text = _split_rule_paragraphs(preamble)
    class_mode = bool(tile_text or sprite_text)

    common = TextureRule()
    bd_m = re.search(r"(\d+)\s*[-\s]?bits?\s+per\s+channel", preamble, re.IGNORECASE)
    common.bit_depth = int(bd_m.group(1)) if bd_m else 8
    common.srgb = True
    common.import_settings = _parse_import_clause(generic_text if class_mode else preamble, {})

    tile: Optional[TextureRule] = None
    if tile_text:
        tile = common.clone_format()
        _apply_texture_clauses(tile, tile_text, False)
        tile.seamless_4way = True

    sprite: Optional[TextureRule] = None
    if sprite_text:
        sprite = common.clone_format()
        _apply_texture_clauses(sprite, sprite_text, False)
        sprite.is_sprite = True
        sprite.channels = "RGBA"
        sprite.require_alpha_variation = True

    return _ContractDefaults(
        texture=common,
        tile=tile,
        sprite=sprite,
        model=_parse_common_model_rule(preamble),
        seamless_wrap=bool(re.search(r"address\s+Wrap\s+for\s+seamless", preamble, re.IGNORECASE)),
        companion_albedo=bool(re.search(r"<model>_albedo\.png", preamble, re.IGNORECASE)),
    )


def _parse_section_dest(body: str) -> str:
    dest_m = re.search(
        r"^\s*-\s*(?:\*{0,2}(?:Destination(?:\s+path)?|Path)\s*:?\*{0,2}\s*:?\s*)`([^`]+)`",
        body,
        re.IGNORECASE | re.MULTILINE,
    )
    cand = _norm_rel(dest_m.group(1)) if dest_m else ""
    return "" if cand.endswith((".png", ".fbx", ".ttf", ".otf")) or "..." in cand else cand


def _parse_below_origin(body: str) -> Tuple[Optional[float], Optional[float]]:
    """Return the (metres, percent of height) a model must extend below its origin."""
    abs_m = re.search(
        r"(?:extend|extends|continue|continues)\s+(\d+(?:\.\d+)?)\s*m\s+below\s+the\s+origin",
        body,
        re.IGNORECASE,
    )
    pct_m = re.search(
        r"below\s+the\s+origin\s+by\s+(?:at\s+least\s+)?(\d+(?:\.\d+)?)\s*%",
        body,
        re.IGNORECASE,
    )
    return float(abs_m.group(1)) if abs_m else None, float(pct_m.group(1)) if pct_m else None


def _open_art_section(
    parsed: ParsedArtContract, defaults: _ContractDefaults, seen_paths: Set[str], art_id: str, sub: Section
) -> _ArtSection:
    """Read the subsection-level destination, Unreal folder, and import overrides."""
    ue_dir_m = re.search(
        r"^\s*-\s*\*{0,2}(?:Unreal|UE|Content)\s*(?:asset\s*|package\s*)?(?:path|folder)\s*:?\*{0,2}\s*:?\s*`(/Game/[^`]+?)/?`",
        sub.body,
        re.IGNORECASE | re.MULTILINE,
    )
    if ue_dir_m:
        parsed.ue_dirs[art_id] = ue_dir_m.group(1).rstrip("/")

    texture_base = defaults.texture.clone_format()
    # The bullet may wrap onto indented continuation lines.
    imp_line_m = re.search(
        r"^\s*-\s*\*{0,2}Import[^:\n]*:\*{0,2}\s*(.+(?:\n[ \t]+\S.*)*)",
        sub.body,
        re.IGNORECASE | re.MULTILINE,
    )
    if imp_line_m:
        texture_base.import_settings = _parse_import_clause(
            " ".join(imp_line_m.group(1).split()), texture_base.import_settings
        )
    # Prose form: "... import as textures (type Default, mipmaps on, Trilinear)".
    as_tex_m = re.search(r"\bimport(?:ed|s)?\s+as\s+textures?\s*\(([^)]*)\)", sub.body, re.IGNORECASE)
    as_texture_clause = " ".join(as_tex_m.group(1).split()) if as_tex_m else ""
    if as_texture_clause:
        texture_base.import_settings = _parse_import_clause(as_texture_clause, texture_base.import_settings)

    # Subsection-level albedo spec (e.g., "albedo 2048 × 2048 RGBA" or "albedo RGB")
    albedo_rule = texture_base.clone_format()
    alb_line_m = re.search(r"\balbedo\b([^\n.]*)", sub.body, re.IGNORECASE)
    if alb_line_m:
        _apply_texture_clauses(albedo_rule, alb_line_m.group(1), defaults.seamless_wrap)

    below_m, below_pct = _parse_below_origin(sub.body)
    return _ArtSection(
        parsed=parsed,
        defaults=defaults,
        seen_paths=seen_paths,
        art_id=art_id,
        section=sub,
        dest=_parse_section_dest(sub.body),
        texture_base=texture_base,
        as_texture_clause=as_texture_clause,
        albedo_rule=albedo_rule,
        below_m=below_m,
        below_pct=below_pct,
    )


def _is_font_section(body: str) -> bool:
    return bool(
        re.search(r"\.(?:ttf|otf)\b", body, re.IGNORECASE) and re.search(r"\btypeface\b|\bfont\b", body, re.IGNORECASE)
    )


def _read_font_section(ctx: _ArtSection) -> None:
    body = ctx.section.body
    rule = FontRule()
    rule.exact_count = 1 if re.search(r"exactly\s+one\b", body, re.IGNORECASE) else None
    rule.static_only = bool(re.search(r"\bstatic\s*\(non-variable\)|\bnon-variable\b", body, re.IGNORECASE))
    uni_m = re.search(r"U\+([0-9A-Fa-f]{4,6})\s*[–\-]\s*U\+([0-9A-Fa-f]{4,6})", body)
    if uni_m:
        rule.unicode_min = int(uni_m.group(1), 16)
        rule.unicode_max = int(uni_m.group(2), 16)
    lic_m = re.search(r"`<[^>]+>(-LICENSE\.txt)`|(-LICENSE\.txt)", body)
    if lic_m:
        rule.license_suffix = lic_m.group(1) or lic_m.group(2)
    ctx.add(
        ArtDeliverable(
            art_id=ctx.art_id,
            kind="font",
            rel_path=ctx.dest or ctx.parsed.base_dir or "ArtSource/UI/Fonts",
            filename="*.ttf|*.otf",
            source_line=ctx.section.start_line,
            font_rule=rule,
        )
    )


def _place_beside_model(raw_tok: str, rel_path: str, row_models: Sequence[ArtDeliverable]) -> str:
    """Put a bare `<model>_albedo.png` token next to the model listed in the same row."""
    if "/" in _norm_rel(raw_tok):
        return rel_path
    filename = Path(rel_path).name
    for md in row_models:
        model_path = Path(md.rel_path)
        if filename == f"{model_path.stem}_albedo.png":
            parent = model_path.parent.as_posix()
            return f"{parent}/{filename}" if parent != "." else rel_path
    return rel_path


def _row_texture_rule(
    ctx: _ArtSection, seg: str, row_map: Dict[str, str], prev_rule: Optional[TextureRule]
) -> TextureRule:
    wrap = ctx.defaults.seamless_wrap
    if prev_rule is not None and re.search(r"\bsame(?:\s+format|\s+rules)?\b", seg, re.IGNORECASE):
        rule = prev_rule.clone_format()
    else:
        rule = ctx.texture_defaults(seg, row_map.keys())
    _apply_texture_clauses(rule, seg, wrap)
    if rule.is_sprite:
        _apply_sprite_metrics(rule, row_map, seg)
    # If multiple tokens existed and seg lacked dimensions, check row-level Size column
    if rule.width is None and "size" in row_map:
        _apply_texture_clauses(rule, row_map["size"], wrap)
    return rule


def _add_companion_albedos(
    ctx: _ArtSection, row_map: Dict[str, str], row_models: Sequence[ArtDeliverable], row_textures: Set[str]
) -> int:
    """Synthesize the `<model>_albedo.png` deliverables that common model rules require."""
    albedo_cell = next((v for k, v in row_map.items() if "albedo" in k), "")
    added = 0
    for md in row_models:
        stem = Path(md.rel_path).stem
        parent = Path(md.rel_path).parent.as_posix()
        alb_rel = f"{parent}/{stem}_albedo.png" if parent != "." else f"{stem}_albedo.png"
        if alb_rel in row_textures:
            continue
        rule = ctx.albedo_rule.clone_format()
        if albedo_cell:
            _apply_texture_clauses(rule, albedo_cell, ctx.defaults.seamless_wrap)
        added += ctx.add(
            ArtDeliverable(
                art_id=ctx.art_id,
                kind="texture",
                rel_path=alb_rel,
                filename=f"{stem}_albedo.png",
                source_line=md.source_line,
                texture_rule=rule,
                companion_of=md.rel_path,
            )
        )
    return added


def _read_table_row(
    ctx: _ArtSection, row: TableRow, prev_rule: Optional[TextureRule]
) -> Tuple[int, Optional[TextureRule]]:
    """Add one table row's deliverables. Returns (number added, last texture rule for "same" rows)."""
    row_text = " | ".join(row.cells)
    if _NO_ASSET_FILE_RE.search(row_text):
        ctx.parsed.skipped_non_file_items.append(f"{ctx.art_id}: line {row.line_no}")
        return 0, prev_rule

    tokens = list(ASSET_TOKEN_RE.finditer(row_text))
    # Each file's rules run from its own token up to the next one.
    seg_ends = [tm.start() for tm in tokens[1:]] + [len(row_text)]
    row_models: List[ArtDeliverable] = []
    row_textures: Set[str] = set()
    added = 0
    for tm, seg_end in zip(tokens, seg_ends):
        rel_path = _resolve_rel_path(tm.group(1), ctx.dest, ctx.parsed.base_dir)
        ext = Path(rel_path).suffix.lower()
        if ext in TEXTURE_EXTS:
            rel_path = _place_beside_model(tm.group(1), rel_path, row_models)
            seg = row_text if len(tokens) == 1 else row_text[tm.end() : seg_end]
            rule = _row_texture_rule(ctx, seg, row.by_header, prev_rule)
            prev_rule = rule.clone_format()
            row_textures.add(rel_path)
            added += ctx.add(
                ArtDeliverable(
                    art_id=ctx.art_id,
                    kind="texture",
                    rel_path=rel_path,
                    filename=Path(rel_path).name,
                    source_line=row.line_no,
                    texture_rule=rule,
                )
            )
        elif ext in MODEL_EXTS:
            model = ctx.model_deliverable(rel_path, row.line_no, row.by_header, row_text)
            if ctx.add(model):
                row_models.append(model)
                added += 1

    if ctx.defaults.companion_albedo:
        added += _add_companion_albedos(ctx, row.by_header, row_models, row_textures)
    return added, prev_rule


def _read_section_bullets(ctx: _ArtSection, table_lines: Set[int]) -> None:
    """Read the non-table bullet format (e.g., ART-001 in v0.1.0-technical-spec.md or VALID_TECH_SPEC)."""
    sub = ctx.section
    numbered = [
        (line_no, line)
        for line_no, line in enumerate(sub.body.splitlines(), start=sub.start_line + 1)
        if line_no not in table_lines
    ]
    text = "\n".join(line for _, line in numbered)
    if _NO_ASSET_FILE_RE.search(text) and not ASSET_TOKEN_RE.search(text):
        ctx.parsed.skipped_non_file_items.append(f"{ctx.art_id}: line {sub.start_line}")
        return

    section_rule = ctx.texture_defaults(text, ())
    _apply_texture_clauses(section_rule, text, ctx.defaults.seamless_wrap)
    if section_rule.is_sprite:
        _apply_sprite_metrics(section_rule, {}, text)

    for line_no, line in numbered:
        if _NO_ASSET_FILE_RE.search(line):
            continue
        for tm in ASSET_TOKEN_RE.finditer(line):
            if "..." in tm.group(1):
                continue
            rel_path = _resolve_rel_path(tm.group(1), ctx.dest, ctx.parsed.base_dir)
            ext = Path(rel_path).suffix.lower()
            if ext in TEXTURE_EXTS:
                rule = section_rule.clone_format()
                _apply_texture_clauses(rule, line, ctx.defaults.seamless_wrap)
                ctx.add(
                    ArtDeliverable(
                        art_id=ctx.art_id,
                        kind="texture",
                        rel_path=rel_path,
                        filename=Path(rel_path).name,
                        source_line=line_no,
                        texture_rule=rule,
                    )
                )
            elif ext in MODEL_EXTS:
                ctx.add(ctx.model_deliverable(rel_path, line_no, {}, line))


def _read_art_section(ctx: _ArtSection) -> None:
    sub = ctx.section
    if _is_font_section(sub.body):
        _read_font_section(ctx)
        return
    table_lines: Set[int] = set()
    added = 0
    for tbl in parse_tables(sub.body, start_line_offset=sub.start_line + 1):
        prev_rule: Optional[TextureRule] = None
        for row in tbl.rows:
            table_lines.add(row.line_no)
            row_added, prev_rule = _read_table_row(ctx, row, prev_rule)
            added += row_added
    if added == 0:
        _read_section_bullets(ctx, table_lines)


def parse_art_contract(text: str) -> ParsedArtContract:
    """Parse art delivery contracts from a technical spec or standalone contract markdown."""
    closed_m = _CLOSED_INVENTORY_RE.search(text)
    if closed_m:
        return _expand_closed_inventory(closed_m.group(1), text)

    subsecs, preamble = _split_contract_sections(text)
    parsed = ParsedArtContract()
    base_m = re.search(r"under\s+`((?:ArtSource|Staging)(?:/[^`]*)?)`", preamble, re.IGNORECASE)
    if base_m:
        parsed.base_dir = _norm_rel(base_m.group(1))
    parsed.require_art_readme_credits = bool(re.search(r"ART_README", preamble, re.IGNORECASE))
    parsed.forbid_models = bool(
        re.search(
            r"\bno\s+3D\s+model\s+files?\b[^.]*\b(?:delivered|accepted|allowed)\b",
            " ".join(preamble.split()),
            re.IGNORECASE,
        )
    )

    defaults = _parse_contract_defaults(preamble)
    seen_paths: Set[str] = set()
    for sub in subsecs:
        art_m = ART_ID_RE.search(sub.title)
        if art_m:
            _read_art_section(_open_art_section(parsed, defaults, seen_paths, art_m.group(1), sub))

    for d in parsed.deliverables:
        d.ue_package_dir = parsed.ue_dirs.get(d.art_id, "")
    return parsed


# ---------------------------------------------------------------------------
# Pure-Python Binary Parsers (PNG, Binary FBX, SFNT Font)
# ---------------------------------------------------------------------------

PNG_SIG = b"\x89PNG\r\n\x1a\n"
PNG_COLOR_CHANNELS = {
    0: "Grayscale",
    2: "RGB",
    3: "Indexed",
    4: "GrayscaleA",
    6: "RGBA",
}


@dataclass
class PngInfo:
    valid: bool
    error: str = ""
    width: int = 0
    height: int = 0
    bit_depth: int = 0
    color_type: int = -1
    channels: str = ""
    interlace: int = 0
    has_srgb: bool = False
    gamma: Optional[float] = None
    has_trns: bool = False
    text_chunks: List[Tuple[str, str]] = field(default_factory=list)
    rows: Optional[List[bytearray]] = None


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_png(raw: bytes, width: int, height: int, bpp: int) -> List[bytearray]:
    stride = width * bpp
    expected_len = height * (1 + stride)
    if len(raw) < expected_len:
        raise ValueError(f"Decompressed IDAT length {len(raw)} < expected {expected_len}")
    rows: List[bytearray] = []
    prev = bytearray(stride)
    pos = 0
    for _ in range(height):
        ftype = raw[pos]
        pos += 1
        scan = raw[pos : pos + stride]
        pos += stride
        cur = bytearray(stride)
        if ftype == 0:
            cur[:] = scan
        elif ftype == 1:
            cur[:bpp] = scan[:bpp]
            for i in range(bpp, stride):
                cur[i] = (scan[i] + cur[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                cur[i] = (scan[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(bpp):
                cur[i] = (scan[i] + (prev[i] >> 1)) & 0xFF
            for i in range(bpp, stride):
                cur[i] = (scan[i] + ((cur[i - bpp] + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            # For i < bpp, left = 0 and up_left = 0, and Paeth(0, up, 0) == up.
            for i in range(bpp):
                cur[i] = (scan[i] + prev[i]) & 0xFF
            for i in range(bpp, stride):
                cur[i] = (scan[i] + _paeth_predictor(cur[i - bpp], prev[i], prev[i - bpp])) & 0xFF
        else:
            raise ValueError(f"Unsupported PNG filter type: {ftype}")
        rows.append(cur)
        prev = cur
    return rows


def _parse_png_itxt(payload: bytes) -> Optional[Tuple[str, str]]:
    k_raw, sep, rest = payload.partition(b"\x00")
    if not sep or len(rest) < 2:
        return None
    sub = rest[2:].split(b"\x00", 2)
    if len(sub) != 3:
        return None
    k = k_raw.decode("utf-8", "replace")
    raw_txt = sub[2]
    if rest[0] == 1:
        if rest[1] != 0:
            val = ""
        else:
            try:
                val = zlib.decompress(raw_txt).decode("utf-8", "replace")
            except zlib.error:
                val = ""
    else:
        val = raw_txt.decode("utf-8", "replace")
    return (k, val)


def _parse_png_ztxt(payload: bytes) -> Optional[Tuple[str, str]]:
    k, sep, rest = payload.partition(b"\x00")
    if not sep or not rest or rest[0] != 0:
        return None
    try:
        val = zlib.decompress(rest[1:]).decode("latin-1", "replace")
    except zlib.error:
        val = ""
    return (k.decode("latin-1", "replace"), val)


def _parse_png_text(payload: bytes) -> Optional[Tuple[str, str]]:
    k, sep, v = payload.partition(b"\x00")
    return (k.decode("latin-1", "replace"), v.decode("latin-1", "replace")) if sep else None


_PNG_TEXT_PARSERS: Dict[bytes, Callable[[bytes], Optional[Tuple[str, str]]]] = {
    b"tEXt": _parse_png_text,
    b"zTXt": _parse_png_ztxt,
    b"iTXt": _parse_png_itxt,
}


def _read_png_header(info: PngInfo, payload: bytes) -> None:
    if len(payload) != 13:
        raise ValueError("Invalid IHDR length.")
    info.width, info.height, info.bit_depth, info.color_type, _, _, info.interlace = struct.unpack(">IIBBBBB", payload)
    info.channels = PNG_COLOR_CHANNELS.get(info.color_type, f"Unknown({info.color_type})")


def _read_png_metadata(info: PngInfo, ctype: bytes, payload: bytes) -> None:
    """Record colour-space, transparency, and text chunks; ignore every other ancillary chunk."""
    if ctype == b"sRGB":
        info.has_srgb = True
    elif ctype == b"gAMA" and len(payload) == 4:
        g_int = struct.unpack(">I", payload)[0]
        if g_int > 0:
            info.gamma = g_int / 100000.0
    elif ctype == b"tRNS":
        info.has_trns = True
    elif ctype in _PNG_TEXT_PARSERS:
        entry = _PNG_TEXT_PARSERS[ctype](payload)
        if entry is not None:
            info.text_chunks.append(entry)


def _read_png_chunks(data: bytes, info: PngInfo) -> bytes:
    """Fill ``info`` from the chunk stream and return the joined IDAT data. Raises ValueError if malformed."""
    pos = 8
    n = len(data)
    ihdr_seen = False
    iend_seen = False
    idat_parts: List[bytes] = []
    while pos + 8 <= n and not iend_seen:
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        pos += 8
        if pos + length + 4 > n:
            raise ValueError(f"Truncated PNG chunk `{ctype.decode('latin-1', 'replace')}`.")
        payload = data[pos : pos + length]
        pos += length
        crc_read = struct.unpack(">I", data[pos : pos + 4])[0]
        pos += 4
        if (zlib.crc32(ctype + payload) & 0xFFFFFFFF) != crc_read:
            raise ValueError(f"CRC mismatch in PNG chunk `{ctype.decode('latin-1', 'replace')}`.")

        if ctype == b"IHDR":
            _read_png_header(info, payload)
            ihdr_seen = True
        elif ctype == b"IDAT":
            idat_parts.append(payload)
        elif ctype == b"IEND":
            iend_seen = True
        else:
            _read_png_metadata(info, ctype, payload)

    if not ihdr_seen or not iend_seen or not idat_parts:
        raise ValueError("Missing required PNG IHDR, IDAT, or IEND chunk.")
    return b"".join(idat_parts)


def _png_decode_bpp(info: PngInfo, allow_grayscale_pixels: bool) -> Optional[int]:
    """Return bytes per pixel for formats whose scanlines can be decoded, else None."""
    if info.interlace != 0:
        return None
    if info.bit_depth == 8 and info.color_type in (2, 6):
        return 3 if info.color_type == 2 else 4
    if allow_grayscale_pixels and info.color_type == 0 and info.bit_depth in (8, 16):
        return info.bit_depth // 8
    return None


def inspect_png(
    path: Path,
    need_pixels: bool = False,
    *,
    allow_grayscale_pixels: bool = False,
) -> PngInfo:
    try:
        data = path.read_bytes()
    except OSError as exc:
        return PngInfo(valid=False, error=f"Cannot read file: {exc}")

    if len(data) < 8 or data[:8] != PNG_SIG:
        return PngInfo(valid=False, error="Invalid PNG file signature.")

    info = PngInfo(valid=False)
    try:
        idat = _read_png_chunks(data, info)
    except ValueError as exc:
        return PngInfo(valid=False, error=str(exc))

    if info.color_type == 3 and info.has_trns:
        info.channels = "Indexed+tRNS"

    try:
        raw_pixels = zlib.decompress(idat)
    except zlib.error as exc:
        return PngInfo(valid=False, error=f"Corrupt PNG IDAT stream: {exc}")

    bpp = _png_decode_bpp(info, allow_grayscale_pixels) if need_pixels else None
    if bpp is not None:
        try:
            info.rows = _unfilter_png(raw_pixels, info.width, info.height, bpp)
        except ValueError as exc:
            return PngInfo(valid=False, error=str(exc))

    info.valid = True
    return info


def read_grayscale_png(path: Path) -> Tuple[int, int, int, bytes]:
    """Decode an 8-bit or 16-bit non-interlaced grayscale PNG into flat scanline bytes."""
    info = inspect_png(path, need_pixels=True, allow_grayscale_pixels=True)
    if not info.valid:
        raise RuntimeError(f"Invalid PNG {path}: {info.error}")
    if info.color_type != 0 or info.interlace != 0 or info.bit_depth not in (8, 16) or info.rows is None:
        raise RuntimeError(
            f"Unsupported grayscale PNG format in {path}: "
            f"color_type={info.color_type}, bit_depth={info.bit_depth}, interlace={info.interlace}"
        )
    return info.width, info.height, info.bit_depth, b"".join(info.rows)


FBX_MAGIC = b"Kaydara FBX Binary  \x00\x1a\x00"


@dataclass
class FbxInfo:
    valid: bool
    is_binary: bool = False
    error: str = ""
    version: int = 0
    unit_scale_factor: float = 1.0
    up_axis: int = 1  # FBX GlobalSettings UpAxis: 0 = X, 1 = Y, 2 = Z
    mesh_count: int = 0
    material_count: int = 0
    material_names: List[str] = field(default_factory=list)
    triangle_count: int = 0
    non_tri_polygon_count: int = 0
    has_normals: bool = False
    mean_normal_up: Optional[float] = None  # mean normalized normal component along UpAxis
    has_wind_weights: bool = False
    has_uv0: bool = False
    uv_min: Optional[Tuple[float, float]] = None
    uv_max: Optional[Tuple[float, float]] = None
    uv0_bounds_by_slot: Dict[int, Tuple[Tuple[float, float], Tuple[float, float]]] = field(default_factory=dict)
    has_uv1: bool = False
    uv1_min: Optional[Tuple[float, float]] = None
    uv1_max: Optional[Tuple[float, float]] = None
    min_up_m: Optional[float] = None  # extent along the file's UpAxis
    max_up_m: Optional[float] = None
    bbox_min_m: Optional[Tuple[float, float, float]] = None
    bbox_max_m: Optional[Tuple[float, float, float]] = None
    has_nonfinite_verts: bool = False
    max_radius_m: Optional[float] = None
    has_rig_or_anim: bool = False
    has_camera: bool = False
    has_light: bool = False


def _read_fbx_array(data: bytes, pos: int, fmt_char: str, elem_size: int) -> Tuple[List[float], int]:
    arr_len, encoding, comp_len = struct.unpack_from("<III", data, pos)
    pos += 12
    raw_bytes = data[pos : pos + comp_len]
    pos += comp_len
    if encoding == 1:
        raw_bytes = zlib.decompress(raw_bytes)
    expected = arr_len * elem_size
    if len(raw_bytes) < expected:
        raise ValueError("Truncated FBX array property.")
    if arr_len == 0:
        return [], pos
    vals = list(struct.unpack_from(f"<{arr_len}{fmt_char}", raw_bytes, 0))
    return vals, pos


def _read_fbx_prop(data: bytes, pos: int) -> Tuple[object, int]:
    ptype = chr(data[pos])
    pos += 1
    if ptype == "Y":
        val = struct.unpack_from("<h", data, pos)[0]
        return val, pos + 2
    if ptype == "C":
        val = bool(data[pos] & 1)
        return val, pos + 1
    if ptype == "I":
        val = struct.unpack_from("<i", data, pos)[0]
        return val, pos + 4
    if ptype == "F":
        val = struct.unpack_from("<f", data, pos)[0]
        return val, pos + 4
    if ptype == "D":
        val = struct.unpack_from("<d", data, pos)[0]
        return val, pos + 8
    if ptype == "L":
        val = struct.unpack_from("<q", data, pos)[0]
        return val, pos + 8
    if ptype in ("S", "R"):
        slen = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        raw = data[pos : pos + slen]
        pos += slen
        if ptype == "S":
            # Strip null/sub-separator artifacts for readable name matching
            return raw.decode("utf-8", "replace"), pos
        return raw, pos
    if ptype == "f":
        return _read_fbx_array(data, pos, "f", 4)
    if ptype == "d":
        return _read_fbx_array(data, pos, "d", 8)
    if ptype == "i":
        return _read_fbx_array(data, pos, "i", 4)
    if ptype == "l":
        return _read_fbx_array(data, pos, "q", 8)
    if ptype == "b":
        return _read_fbx_array(data, pos, "B", 1)
    raise ValueError(f"Unsupported FBX property type: {ptype!r}")


@dataclass
class _FbxNode:
    name: str
    props: List[object]
    children: List["_FbxNode"]


def _parse_fbx_nodes(data: bytes, start: int, end: int, version: int) -> List[_FbxNode]:
    nodes: List[_FbxNode] = []
    is_64 = version >= 7500
    hdr_fmt = "<QQQB" if is_64 else "<IIIB"
    hdr_size = 25 if is_64 else 13
    pos = start

    while pos + hdr_size <= end:
        end_offset, num_props, prop_list_len, name_len = struct.unpack_from(hdr_fmt, data, pos)
        if end_offset == 0 and num_props == 0 and prop_list_len == 0 and name_len == 0:
            pos += hdr_size
            break
        pos += hdr_size
        name = data[pos : pos + name_len].decode("utf-8", "replace")
        pos += name_len
        props_end = pos + prop_list_len
        props: List[object] = []
        for _ in range(num_props):
            val, pos = _read_fbx_prop(data, pos)
            props.append(val)
        pos = props_end
        children: List[_FbxNode] = []
        if pos < end_offset:
            children = _parse_fbx_nodes(data, pos, end_offset, version)
        pos = end_offset
        nodes.append(_FbxNode(name=name, props=props, children=children))
    return nodes


def _extract_fbx_uv_layer(uv_node: _FbxNode) -> Tuple[List[Tuple[float, float]], Optional[List[int]], str]:
    pairs: List[Tuple[float, float]] = []
    uv_idx: Optional[List[int]] = None
    mapping = ""
    for c in uv_node.children:
        if c.name == "UV" and c.props and isinstance(c.props[0], list) and len(c.props[0]) >= 2:
            raw_uv = c.props[0]
            pairs = [(float(raw_uv[i]), float(raw_uv[i + 1])) for i in range(0, len(raw_uv) - 1, 2)]
        elif c.name == "UVIndex" and c.props and isinstance(c.props[0], list):
            uv_idx = [int(v) for v in c.props[0]]
        elif c.name == "MappingInformationType" and c.props:
            mapping = str(c.props[0]).split("\x00", 1)[0].strip()
    return pairs, uv_idx, mapping


def _append_corner_uvs(
    slot_uvs: Dict[int, List[Tuple[float, float]]],
    slot: int,
    pairs: List[Tuple[float, float]],
    indices: Iterable[int],
) -> None:
    """Add the UV pairs named by ``indices`` to a material slot, skipping out-of-range indices."""
    found = [pairs[idx] for idx in indices if 0 <= idx < len(pairs)]
    if found:
        slot_uvs.setdefault(slot, []).extend(found)


def _map_fbx_uv0_slots(
    polys: List[Tuple[int, ...]],
    poly_slots: List[int],
    num_verts: int,
    uv_data: Tuple[List[Tuple[float, float]], Optional[List[int]], str],
) -> Dict[int, List[Tuple[float, float]]]:
    pairs, uv_idx, mapping = uv_data
    slot_uvs: Dict[int, List[Tuple[float, float]]] = {}
    if not pairs:
        return slot_uvs
    if not polys:
        slot_uvs[0] = list(pairs)
        return slot_uvs

    slots = poly_slots + [0] * (len(polys) - len(poly_slots))
    total_corners = sum(len(p) for p in polys)
    if mapping == "ByVertice":
        for slot, poly in zip(slots, polys):
            corners = [uv_idx[vi] if (uv_idx is not None and 0 <= vi < len(uv_idx)) else vi for vi in poly]
            _append_corner_uvs(slot_uvs, slot, pairs, corners)
        return slot_uvs

    has_corner_index = uv_idx is not None and len(uv_idx) >= total_corners
    if has_corner_index or len(pairs) >= total_corners:
        # One UV per polygon corner, in polygon order: through UVIndex when present, else direct.
        corner_indices: Sequence[int] = uv_idx if has_corner_index and uv_idx is not None else range(total_corners)
        cursor = 0
        for slot, poly in zip(slots, polys):
            _append_corner_uvs(slot_uvs, slot, pairs, corner_indices[cursor : cursor + len(poly)])
            cursor += len(poly)
        return slot_uvs

    if len(pairs) == num_verts:
        for slot, poly in zip(slots, polys):
            _append_corner_uvs(slot_uvs, slot, pairs, poly)
        return slot_uvs

    slot_uvs[poly_slots[0] if poly_slots else 0] = list(pairs)
    return slot_uvs


def _resolve_fbx_material_names(top_nodes: List[_FbxNode], render_model_ids: Set[int]) -> List[str]:
    mat_by_id: Dict[int, str] = {}
    ordered_names: List[str] = []
    for node in top_nodes:
        if node.name != "Objects":
            continue
        for obj in node.children:
            if obj.name == "Material":
                m_name = next((p for p in obj.props if isinstance(p, str)), "")
                clean = m_name.split("\x00", 1)[0].strip()
                ordered_names.append(clean)
                if obj.props and isinstance(obj.props[0], int):
                    mat_by_id[int(obj.props[0])] = clean
    if not mat_by_id or not render_model_ids:
        return ordered_names

    connected: List[str] = []
    for node in top_nodes:
        if node.name != "Connections":
            continue
        for c in node.children:
            if len(c.props) >= 3 and isinstance(c.props[1], int) and isinstance(c.props[2], int):
                src_id, dst_id = int(c.props[1]), int(c.props[2])
                if src_id in mat_by_id and dst_id in render_model_ids:
                    connected.append(mat_by_id[src_id])
    return connected if connected else ordered_names


_FbxUvLayer = Tuple[List[Tuple[float, float]], Optional[List[int]], str]


def _fbx_array(node: _FbxNode) -> Optional[list]:
    """Return a node's first property when it is an array."""
    return node.props[0] if node.props and isinstance(node.props[0], list) else None


def _fbx_label(value: object) -> str:
    """Return an FBX string property without its null-separated class suffix."""
    return str(value).split("\x00", 1)[0].strip()


def _read_fbx_polygons(raw_indices: list, info: FbxInfo) -> List[Tuple[int, ...]]:
    """Split PolygonVertexIndex (each polygon ends on a complemented index) and count triangles."""
    polys: List[Tuple[int, ...]] = []
    cur_poly: List[int] = []
    for idx in raw_indices:
        iv = int(idx)
        if iv >= 0:
            cur_poly.append(iv)
            continue
        cur_poly.append(~iv)
        polys.append(tuple(cur_poly))
        if len(cur_poly) == 3:
            info.triangle_count += 1
        elif len(cur_poly) > 3:
            info.non_tri_polygon_count += 1
            info.triangle_count += len(cur_poly) - 2
        cur_poly = []
    return polys


def _read_fbx_normals(layer: _FbxNode, info: FbxInfo, all_normals: List[Tuple[float, float, float]]) -> None:
    for c in layer.children:
        raw_n = _fbx_array(c) if c.name == "Normals" else None
        if raw_n is None or len(raw_n) < 3:
            continue
        info.has_normals = True
        for i in range(0, len(raw_n) - 2, 3):
            nx, ny, nz = float(raw_n[i]), float(raw_n[i + 1]), float(raw_n[i + 2])
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nlen > 1e-6:
                all_normals.append((nx / nlen, ny / nlen, nz / nlen))


def _is_wind_weight_layer(layer: _FbxNode) -> bool:
    return any(c.name == "Name" and c.props and "windweights" in _fbx_label(c.props[0]).lower() for c in layer.children)


def _assign_poly_slots(material_layers: List[_FbxNode], poly_count: int) -> List[int]:
    """Return the material slot of every polygon."""
    mapping = "AllSame"
    raw_mats: List[int] = []
    for layer in material_layers:
        for c in layer.children:
            slots = _fbx_array(c)
            if c.name == "MappingInformationType" and c.props:
                mapping = _fbx_label(c.props[0])
            elif c.name == "Materials" and slots is not None:
                raw_mats = [int(v) for v in slots]
    if mapping == "ByPolygon" and len(raw_mats) >= poly_count:
        return raw_mats[:poly_count]
    return [raw_mats[0] if raw_mats else 0] * poly_count


def _select_uv_layers(uv_layers: List[Tuple[int, _FbxUvLayer]]) -> Tuple[Optional[_FbxUvLayer], Optional[_FbxUvLayer]]:
    """Pick UV0 and UV1 by layer index, falling back to file order when an index is absent."""
    uv0 = next((uv for idx, uv in uv_layers if idx == 0), None)
    uv1 = next((uv for idx, uv in uv_layers if idx == 1), None)
    if uv0 is None and uv_layers:
        uv0 = uv_layers[0][1]
        if uv1 is None and len(uv_layers) > 1:
            uv1 = uv_layers[1][1]
    elif uv1 is None and len(uv_layers) > 1:
        uv1 = next((uv for idx, uv in uv_layers if idx != 0), None)
    return uv0, uv1


def _parse_fbx_geometry(
    obj: _FbxNode,
    scale_to_m: float,
    info: FbxInfo,
    all_verts: List[Tuple[float, float, float]],
    all_normals: List[Tuple[float, float, float]],
) -> Tuple[Dict[int, List[Tuple[float, float]]], List[Tuple[float, float]]]:
    """Extract geometry bounds, polygons, material slot mapping, UV0 (per-slot), and UV1."""
    num_verts = 0
    polys: List[Tuple[int, ...]] = []
    material_layers: List[_FbxNode] = []
    uv_layers: List[Tuple[int, _FbxUvLayer]] = []

    for sub in obj.children:
        raw = _fbx_array(sub)
        if sub.name == "Vertices" and raw is not None:
            verts = [
                (float(raw[i]) * scale_to_m, float(raw[i + 1]) * scale_to_m, float(raw[i + 2]) * scale_to_m)
                for i in range(0, len(raw) - 2, 3)
            ]
            num_verts += len(verts)
            all_verts.extend(verts)
        elif sub.name == "PolygonVertexIndex" and raw is not None:
            polys.extend(_read_fbx_polygons(raw, info))
        elif sub.name == "LayerElementNormal":
            _read_fbx_normals(sub, info, all_normals)
        elif sub.name == "LayerElementColor":
            info.has_wind_weights = info.has_wind_weights or _is_wind_weight_layer(sub)
        elif sub.name == "LayerElementMaterial":
            material_layers.append(sub)
        elif sub.name == "LayerElementUV":
            uv_parsed = _extract_fbx_uv_layer(sub)
            if uv_parsed[0]:
                has_index = bool(sub.props) and isinstance(sub.props[0], int)
                uv_layers.append((int(sub.props[0]) if has_index else len(uv_layers), uv_parsed))

    poly_slots = _assign_poly_slots(material_layers, len(polys))
    uv0_data, uv1_data = _select_uv_layers(uv_layers)
    slot_uv0s = _map_fbx_uv0_slots(polys, poly_slots, num_verts, uv0_data) if uv0_data else {}
    return slot_uv0s, uv1_data[0] if uv1_data else []


_FBX_COLLISION_NAME_RE = re.compile(r"^(?:UCX|UBX|UCP|USP)_", re.IGNORECASE)
_FBX_RIG_OBJECTS = {"Deformer", "AnimationStack", "AnimationLayer", "AnimationCurve", "AnimationCurveNode"}


@dataclass
class _FbxScene:
    """Render geometry gathered across every mesh of one FBX file."""

    verts: List[Tuple[float, float, float]] = field(default_factory=list)
    normals: List[Tuple[float, float, float]] = field(default_factory=list)
    slot_uv0s: Dict[int, List[Tuple[float, float]]] = field(default_factory=dict)
    uv1s: List[Tuple[float, float]] = field(default_factory=list)
    model_ids: Set[int] = field(default_factory=set)


def _fbx_children(nodes: Iterable[_FbxNode], name: str) -> Iterable[_FbxNode]:
    """Yield the children of every node called ``name``."""
    for node in nodes:
        if node.name == name:
            yield from node.children


def _read_fbx_global_settings(top_nodes: List[_FbxNode], info: FbxInfo) -> None:
    for pnode in _fbx_children(_fbx_children(top_nodes, "GlobalSettings"), "Properties70"):
        if pnode.name != "P" or len(pnode.props) < 5:
            continue
        pname = str(pnode.props[0])
        try:
            if pname == "UnitScaleFactor":
                info.unit_scale_factor = float(pnode.props[4])
            elif pname == "UpAxis":
                info.up_axis = int(pnode.props[4])
        except (TypeError, ValueError):
            continue  # keep the FBX default for an unreadable value


def _read_fbx_mesh(obj: _FbxNode, scale_to_m: float, info: FbxInfo, scene: _FbxScene) -> None:
    geom_name = next((p for p in obj.props if isinstance(p, str) and p != "Mesh"), "")
    if _FBX_COLLISION_NAME_RE.match(_fbx_label(geom_name)):
        return
    info.mesh_count += 1
    slot_uv0s, uv1_pairs = _parse_fbx_geometry(obj, scale_to_m, info, scene.verts, scene.normals)
    for s_idx, pts in slot_uv0s.items():
        scene.slot_uv0s.setdefault(s_idx, []).extend(pts)
    scene.uv1s.extend(uv1_pairs)


def _read_fbx_model(obj: _FbxNode, info: FbxInfo, scene: _FbxScene) -> None:
    """Record a Model/NodeAttribute node: render model IDs, cameras, lights, and bones."""
    if obj.name == "Model" and obj.props and isinstance(obj.props[0], int):
        m_name = next((p for p in obj.props if isinstance(p, str)), "")
        if not _FBX_COLLISION_NAME_RE.match(_fbx_label(m_name)):
            scene.model_ids.add(int(obj.props[0]))
    p_joined = " ".join(str(p) for p in obj.props)
    if re.search(r"\bCamera\b", p_joined):
        info.has_camera = True
    if re.search(r"\bLight\b", p_joined):
        info.has_light = True
    if re.search(r"\b(?:LimbNode|Skeleton)\b", p_joined):
        info.has_rig_or_anim = True


def _set_fbx_vertex_bounds(info: FbxInfo, verts: List[Tuple[float, float, float]], up: int) -> None:
    if not verts:
        return
    if any(not (math.isfinite(v[0]) and math.isfinite(v[1]) and math.isfinite(v[2])) for v in verts):
        info.has_nonfinite_verts = True
        return
    h0, h1 = [a for a in (0, 1, 2) if a != up]
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    info.bbox_min_m = (min(xs), min(ys), min(zs))
    info.bbox_max_m = (max(xs), max(ys), max(zs))
    info.min_up_m = info.bbox_min_m[up]
    info.max_up_m = info.bbox_max_m[up]
    info.max_radius_m = max(math.hypot(v[h0], v[h1]) for v in verts)


def _uv_bounds(pts: List[Tuple[float, float]]) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    us = [uv[0] for uv in pts]
    vs = [uv[1] for uv in pts]
    return (min(us), min(vs)), (max(us), max(vs))


def _set_fbx_uv_bounds(info: FbxInfo, scene: _FbxScene) -> None:
    info.has_uv0 = bool(scene.slot_uv0s)
    flat_uv0: List[Tuple[float, float]] = []
    for s_idx, pts in scene.slot_uv0s.items():
        if pts:
            info.uv0_bounds_by_slot[s_idx] = _uv_bounds(pts)
            flat_uv0.extend(pts)
    if flat_uv0:
        info.uv_min, info.uv_max = _uv_bounds(flat_uv0)
    if scene.uv1s:
        info.has_uv1 = True
        info.uv1_min, info.uv1_max = _uv_bounds(scene.uv1s)


def inspect_fbx(path: Path) -> FbxInfo:
    try:
        data = path.read_bytes()
    except OSError as exc:
        return FbxInfo(valid=False, error=f"Cannot read file: {exc}")

    if len(data) < 27:
        return FbxInfo(valid=False, error="File too small to be an FBX asset.")
    if data[:23] != FBX_MAGIC:
        is_ascii = data.lstrip().startswith((b";", b"FBXHeaderExtension"))
        return FbxInfo(
            valid=False,
            is_binary=False,
            error="FBX file is ASCII or invalid format (binary FBX required)." if is_ascii else "Invalid FBX binary header.",
        )

    version = struct.unpack_from("<I", data, 23)[0]
    info = FbxInfo(valid=False, is_binary=True, version=version)

    try:
        top_nodes = _parse_fbx_nodes(data, 27, len(data), version)
    except Exception as exc:
        return FbxInfo(valid=False, is_binary=True, version=version, error=f"Failed parsing FBX binary tree: {exc}")

    _read_fbx_global_settings(top_nodes, info)
    scale_to_m = info.unit_scale_factor / 100.0 if info.unit_scale_factor > 0 else 1.0
    scene = _FbxScene()
    for obj in _fbx_children(top_nodes, "Objects"):
        if obj.name == "Geometry" and any(isinstance(p, str) and "Mesh" in p for p in obj.props):
            _read_fbx_mesh(obj, scale_to_m, info, scene)
        elif obj.name == "Material":
            info.material_count += 1
        elif obj.name in _FBX_RIG_OBJECTS:
            info.has_rig_or_anim = True
        elif obj.name in ("Model", "NodeAttribute"):
            _read_fbx_model(obj, info, scene)

    info.material_names = _resolve_fbx_material_names(top_nodes, scene.model_ids)
    up = info.up_axis if info.up_axis in (0, 1, 2) else 1
    _set_fbx_vertex_bounds(info, scene.verts, up)
    if scene.normals:
        info.mean_normal_up = sum(n[up] for n in scene.normals) / len(scene.normals)
    _set_fbx_uv_bounds(info, scene)

    info.valid = True
    return info


@dataclass
class FontInfo:
    valid: bool
    error: str = ""
    is_variable: bool = False
    intervals: List[Tuple[int, int]] = field(default_factory=list)

    def missing_codepoints(self, start_cp: int, end_cp: int) -> List[int]:
        missing: List[int] = []
        for cp in range(start_cp, end_cp + 1):
            if not any(a <= cp <= b for a, b in self.intervals):
                missing.append(cp)
        return missing


def _read_cmap_format4(data: bytes, sub_off: int) -> List[Tuple[int, int]]:
    seg_count = struct.unpack_from(">H", data, sub_off + 6)[0] // 2
    end_pos = sub_off + 14
    start_pos = end_pos + seg_count * 2 + 2
    if start_pos + seg_count * 2 > len(data):
        return []
    ends = struct.unpack_from(f">{seg_count}H", data, end_pos)
    starts = struct.unpack_from(f">{seg_count}H", data, start_pos)
    return [(s, e) for s, e in zip(starts, ends) if not (s == 0xFFFF and e == 0xFFFF)]


def _read_cmap_format12(data: bytes, sub_off: int) -> List[Tuple[int, int]]:
    num_groups = struct.unpack_from(">I", data, sub_off + 12)[0]
    grp_off = sub_off + 16
    in_file = min(num_groups, (len(data) - grp_off) // 12)
    groups = (struct.unpack_from(">III", data, grp_off + g * 12) for g in range(in_file))
    return [(s_cp, e_cp) for s_cp, e_cp, _ in groups]


def _read_cmap_intervals(data: bytes, cmap_off: int) -> List[Tuple[int, int]]:
    """Return the codepoint ranges of every format 4 and format 12 `cmap` subtable."""
    intervals: List[Tuple[int, int]] = []
    if cmap_off + 4 > len(data):
        return intervals
    num_sub = struct.unpack_from(">HH", data, cmap_off)[1]
    for i in range(num_sub):
        rec_off = cmap_off + 4 + i * 8
        if rec_off + 8 > len(data):
            break
        sub_off = cmap_off + struct.unpack_from(">HHI", data, rec_off)[2]
        if sub_off + 4 > len(data):
            continue
        fmt = struct.unpack_from(">H", data, sub_off)[0]
        if fmt == 4 and sub_off + 14 <= len(data):
            intervals.extend(_read_cmap_format4(data, sub_off))
        elif fmt == 12 and sub_off + 16 <= len(data):
            intervals.extend(_read_cmap_format12(data, sub_off))
    return intervals


def inspect_font(path: Path) -> FontInfo:
    try:
        data = path.read_bytes()
    except OSError as exc:
        return FontInfo(valid=False, error=f"Cannot read font file: {exc}")

    if len(data) < 12:
        return FontInfo(valid=False, error="File too small to be a valid SFNT font.")
    sfnt_ver = data[:4]
    if sfnt_ver not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        return FontInfo(valid=False, error="Invalid TTF/OTF SFNT header.")

    num_tables = struct.unpack_from(">H", data, 4)[0]
    if len(data) < 12 + num_tables * 16:
        return FontInfo(valid=False, error="Truncated SFNT table directory.")

    tables: Dict[bytes, Tuple[int, int]] = {}
    for i in range(num_tables):
        tag, _, offset, length = struct.unpack_from(">4sIII", data, 12 + i * 16)
        tables[tag] = (offset, length)

    intervals = _read_cmap_intervals(data, tables[b"cmap"][0]) if b"cmap" in tables else []
    return FontInfo(valid=True, is_variable=b"fvar" in tables, intervals=intervals)


# ---------------------------------------------------------------------------
# Pixel / Alpha / Seam Verification Helpers
# ---------------------------------------------------------------------------

def _mean_edge_diff(rows: List[bytearray], bpp: int, vertical_seam: bool) -> Tuple[float, float]:
    h = len(rows)
    w = len(rows[0]) // bpp
    if vertical_seam:
        # Compare left edge (x=0) vs right edge (x=w-1)
        edge_sum = 0
        for y in range(h):
            row = rows[y]
            r0, g0, b0 = row[0], row[1], row[2]
            rx = (w - 1) * bpp
            r1, g1, b1 = row[rx], row[rx + 1], row[rx + 2]
            edge_sum += abs(r0 - r1) + abs(g0 - g1) + abs(b0 - b1)
        edge_mean = edge_sum / (h * 3.0)

        # Sample interior horizontal neighbor diff
        int_sum = 0
        int_cnt = 0
        step_x = max(1, w // 16)
        for y in range(0, h, max(1, h // 32)):
            row = rows[y]
            for x in range(0, w - 1, step_x):
                p0 = x * bpp
                p1 = (x + 1) * bpp
                int_sum += abs(row[p0] - row[p1]) + abs(row[p0 + 1] - row[p1 + 1]) + abs(row[p0 + 2] - row[p1 + 2])
                int_cnt += 3
        int_mean = (int_sum / int_cnt) if int_cnt else 0.0
        return edge_mean, int_mean
    else:
        # Compare top edge (y=0) vs bottom edge (y=h-1)
        top = rows[0]
        bot = rows[h - 1]
        edge_sum = 0
        for x in range(w):
            p = x * bpp
            edge_sum += abs(top[p] - bot[p]) + abs(top[p + 1] - bot[p + 1]) + abs(top[p + 2] - bot[p + 2])
        edge_mean = edge_sum / (w * 3.0)

        int_sum = 0
        int_cnt = 0
        step_y = max(1, h // 16)
        for y in range(0, h - 1, step_y):
            r0 = rows[y]
            r1 = rows[y + 1]
            for x in range(0, w, max(1, w // 32)):
                p = x * bpp
                int_sum += abs(r0[p] - r1[p]) + abs(r0[p + 1] - r1[p + 1]) + abs(r0[p + 2] - r1[p + 2])
                int_cnt += 3
        int_mean = (int_sum / int_cnt) if int_cnt else 0.0
        return edge_mean, int_mean


def compute_alpha_fill_and_sky_gap(alpha_rows: Sequence[bytes], width: int, height: int) -> Tuple[float, float]:
    """Compute opaque alpha coverage (%) and interior sky-gap perforation (%) in pure stdlib."""
    total = max(1, width * height)
    opaque_count = 0
    row_bounds: List[Optional[Tuple[int, int]]] = [None] * height
    col_min_y = [height] * width
    col_max_y = [-1] * width

    for y in range(height):
        ar = alpha_rows[y]
        r_min = width
        r_max = -1
        for x in range(width):
            if ar[x] >= OPAQUE_ALPHA:
                opaque_count += 1
                if x < r_min:
                    r_min = x
                if x > r_max:
                    r_max = x
                if y < col_min_y[x]:
                    col_min_y[x] = y
                if y > col_max_y[x]:
                    col_max_y[x] = y
        if r_max >= r_min:
            row_bounds[y] = (r_min, r_max)

    sky_gap_count = 0
    for y in range(height):
        rb = row_bounds[y]
        if rb is None:
            continue
        r_min, r_max = rb
        ar = alpha_rows[y]
        for x in range(r_min + 1, r_max):
            if ar[x] < OPAQUE_ALPHA and col_min_y[x] < y < col_max_y[x]:
                sky_gap_count += 1

    opaque_fill_pct = 100.0 * opaque_count / float(total)
    envelope = opaque_count + sky_gap_count
    sky_gap_pct = (100.0 * sky_gap_count / float(envelope)) if envelope > 0 else 0.0
    return opaque_fill_pct, sky_gap_pct


@dataclass
class _PixelCheck:
    """Decoded pixels of one texture plus where its AQ-4 findings go."""

    report: GateReport
    d: ArtDeliverable
    rule: TextureRule
    rows: List[bytearray]
    width: int
    height: int
    bpp: int
    alpha_rows: List[bytes] = field(default_factory=list)
    min_alpha: int = 255
    max_alpha: int = 255
    fails: int = 0
    warnings: int = 0

    def fail(self, message: str, remediation: str) -> None:
        self.fails += 1
        self.report.add_finding("AQ-4", "HIGH", self.d.rel_path, f"`{self.d.art_id}` {message}", remediation)

    def warn(self, message: str, remediation: str) -> None:
        self.warnings += 1
        self.report.add_finding("AQ-4", "MEDIUM", self.d.rel_path, f"`{self.d.art_id}` {message}", remediation)


def _mismatched_row_pixels(px: _PixelCheck, row: bytearray, want_hex: str) -> List[Tuple[int, int, int]]:
    exp_rgb = tuple(int(want_hex[i : i + 2], 16) for i in (0, 2, 4))
    colors = ((row[p], row[p + 1], row[p + 2]) for p in range(0, px.width * px.bpp, px.bpp))
    return [rgb for rgb in colors if rgb != exp_rgb]


def _check_exact_edge_rows(px: _PixelCheck) -> None:
    bottom_hex, top_hex = px.rule.exact_bottom_hex, px.rule.exact_top_hex
    if bottom_hex is not None:
        bad = _mismatched_row_pixels(px, px.rows[px.height - 1], bottom_hex)
        if bad:
            first_got = "#{:02X}{:02X}{:02X}".format(*bad[0])
            px.fail(
                f"bottom row has {len(bad)}/{px.width} pixel(s) not matching `#{bottom_hex}` (e.g. `{first_got}`).",
                f"Set every pixel on the bottom row of `{px.d.filename}` to `#{bottom_hex}`.",
            )
    if top_hex is not None:
        bad = _mismatched_row_pixels(px, px.rows[0], top_hex)
        if bad:
            px.fail(
                f"top row has {len(bad)}/{px.width} pixel(s) not matching `#{top_hex}`.",
                f"Set every pixel on the top row of `{px.d.filename}` to `#{top_hex}`.",
            )


def _check_alpha_presence(px: _PixelCheck) -> None:
    if px.max_alpha == 0:
        px.fail(
            "RGBA texture is completely transparent (all alpha values are 0).",
            f"Export `{px.d.filename}` with visible content in the alpha channel.",
        )
    elif px.rule.require_alpha_variation and px.min_alpha == 255:
        px.fail(
            "requires alpha transparency/cutout, but every pixel has alpha 255 (fully opaque).",
            f"Author the contracted alpha channel in `{px.d.filename}`.",
        )


def _check_botanical_fill(px: _PixelCheck) -> None:
    lo, hi, min_gap = px.rule.opaque_fill_min_pct, px.rule.opaque_fill_max_pct, px.rule.min_sky_gap_pct
    if (lo is None or hi is None) and min_gap is None:
        return
    fill_pct, sky_gap_pct = compute_alpha_fill_and_sky_gap(px.alpha_rows, px.width, px.height)
    if lo is not None and hi is not None and (fill_pct < lo - 1e-6 or fill_pct > hi + 1e-6):
        px.fail(
            f"botanical opaque fill {fill_pct:.1f}% is outside airy window [{lo:g}%, {hi:g}%].",
            f"Adjust `{px.d.filename}` silhouette density into [{lo:g}%, {hi:g}%].",
        )
    if min_gap is not None and sky_gap_pct < min_gap - 1e-6:
        px.fail(
            f"botanical interior sky-gap perforations {sky_gap_pct:.1f}% < {min_gap:g}% minimum.",
            f"Preserve open interior sky-gap perforations (>= {min_gap:g}%) in `{px.d.filename}`.",
        )


def _check_top_band(px: _PixelCheck) -> None:
    pct = px.rule.top_transparent_pct
    if pct is None:
        return
    band_rows = int(math.floor(px.height * (pct / 100.0)))
    non_zero = sum(px.width - px.alpha_rows[y].count(0) for y in range(band_rows))
    if non_zero:
        px.fail(
            f"top {pct:g}% band ({band_rows} rows) contains {non_zero} non-transparent pixel(s).",
            f"Keep the top {pct:g}% of `{px.d.filename}` at alpha 0.",
        )


def _check_side_fade(px: _PixelCheck) -> None:
    pct, width_px = px.rule.outer_lr_fade_pct, px.rule.outer_lr_fade_px
    if pct is None and width_px is None:
        return
    fade_desc = f"{pct:g}%" if pct is not None else f"{width_px} px"
    edge_non_zero = sum((ar[0] != 0) + (ar[-1] != 0) for ar in px.alpha_rows)
    if edge_non_zero:
        px.fail(
            f"left/right outer edges contain {edge_non_zero} non-zero alpha pixel(s) (must fade to alpha 0).",
            f"Fade the outer {fade_desc} on both left and right edges to alpha 0.",
        )


def _check_ring(px: _PixelCheck) -> None:
    inner, outer = px.rule.ring_inner_transparent_pct, px.rule.ring_outer_transparent_pct
    if inner is None or outer is None:
        return
    cx = px.width / 2.0
    cy = px.height / 2.0
    r_in = (inner / 100.0) * px.width
    r_out = (outer / 100.0) * px.width
    v_scale = px.rule.ring_vertical_scale or 1.0  # < 1 for a ring seen obliquely (an ellipse)
    bad_ring = 0
    for y, ar in enumerate(px.alpha_rows):
        if max(ar) == 0:
            continue
        dy = ((y + 0.5) - cy) / v_scale
        for x, alpha in enumerate(ar):
            if alpha != 0 and not r_in <= math.hypot((x + 0.5) - cx, dy) <= r_out:
                bad_ring += 1
    if bad_ring:
        px.fail(
            f"radial foam ring has {bad_ring} non-transparent pixel(s) inside {inner:g}% or outside {outer:g}% width radius.",
            "Clear alpha to 0 inside the inner radius and outside the outer radius.",
        )


def _check_margin(px: _PixelCheck) -> None:
    margin = px.rule.margin_px
    if not margin:
        return
    w, h = px.width, px.height
    m = min(margin, w // 2, h // 2)
    bad_margin = 0
    for y, ar in enumerate(px.alpha_rows):
        if y < m or y >= h - m:
            bad_margin += w - ar.count(0)
        else:
            bad_margin += (m - ar[:m].count(0)) + (m - ar[w - m :].count(0))
    if bad_margin:
        px.fail(
            f"outer {margin} px of the canvas contains {bad_margin} non-transparent pixel(s).",
            f"Keep the outer {margin} px of `{px.d.filename}` at alpha 0.",
        )


def _check_alpha_ceiling(px: _PixelCheck) -> None:
    ceiling = px.rule.max_alpha
    if ceiling is not None and px.max_alpha > int(math.ceil(ceiling * 255.0)):
        px.fail(
            f"maximum alpha is {px.max_alpha / 255.0:.2f} (contract allows at most {ceiling:.2f}).",
            f"Lower the opacity of `{px.d.filename}` to at most {ceiling:.2f} everywhere.",
        )


def _check_sprite_pivot(px: _PixelCheck) -> None:
    if px.rule.pivot_px is None:
        return
    pivot_x, pivot_y = px.rule.pivot_px
    w, h = px.width, px.height
    if not (0 <= pivot_x <= w and 0 <= pivot_y <= h):
        px.fail(
            f"contract pivot ({pivot_x}, {pivot_y}) lies outside the {w}x{h} canvas.",
            "Correct the pivot or canvas size in the art contract.",
        )
        return
    top_row = next((y for y, ar in enumerate(px.alpha_rows) if max(ar) >= OPAQUE_ALPHA), None)
    _check_sprite_top(px, top_row, (pivot_x, pivot_y))
    # The subject must stand on its pivot. Not checked for translucent sprites (shadows).
    if px.rule.max_alpha is not None or top_row is None:
        return
    row_px = h - 1 - min(pivot_y, h - 1)  # image row (from the top) containing the pivot
    r = PIVOT_CONTACT_RADIUS_PX
    x0, x1 = max(0, pivot_x - r), min(w, pivot_x + r + 1)
    if not any(max(ar[x0:x1]) >= OPAQUE_ALPHA for ar in px.alpha_rows[max(0, row_px - r) : row_px + r + 1]):
        px.warn(
            f"has no opaque pixel within {r} px of its pivot ({pivot_x}, {pivot_y}).",
            f"Place the subject's ground-contact centre on the pivot in `{px.d.filename}`.",
        )


def _check_sprite_top(px: _PixelCheck, top_row: Optional[int], pivot: Tuple[int, int]) -> None:
    lo, hi = px.rule.top_px_min, px.rule.top_px_max
    if lo is None or hi is None:
        return
    if top_row is None:
        px.fail(
            "sprite has no opaque pixels (alpha >= 0.5), so its height cannot be measured.",
            f"Paint `{px.d.filename}` with an opaque subject on a transparent background.",
        )
        return
    top_px = (px.height - top_row) - pivot[1]
    if not lo <= top_px <= hi:
        px.fail(
            f"highest opaque pixel is {top_px} px above the pivot row (contract requires {lo}-{hi} px).",
            f"Repaint or reposition `{px.d.filename}` so the subject's top lies "
            f"{lo}-{hi} px above the pivot at ({pivot[0]}, {pivot[1]}).",
        )


def _check_seams(px: _PixelCheck) -> None:
    """Seamless edge continuity (MEDIUM warning)."""
    seams = (
        (px.rule.seamless_4way or px.rule.seamless_lr, True, "left-right", "left and right"),
        (px.rule.seamless_4way, False, "top-bottom", "top and bottom"),
    )
    for required, vertical_seam, name, edges in seams:
        if not required:
            continue
        edge, interior = _mean_edge_diff(px.rows, px.bpp, vertical_seam=vertical_seam)
        if edge > 64.0 and edge > (2.5 * interior + 24.0):
            px.warn(
                f"{name} seam discontinuity detected (edge mean diff={edge:.1f} vs interior={interior:.1f}).",
                f"Make `{px.d.filename}` tile cleanly across its {edges} edges.",
            )


# Alpha rules in reporting order.
_ALPHA_CHECKS: Tuple[Callable[[_PixelCheck], None], ...] = (
    _check_alpha_presence,
    _check_botanical_fill,
    _check_top_band,
    _check_side_fade,
    _check_ring,
    _check_margin,
    _check_alpha_ceiling,
    _check_sprite_pivot,
)


def _check_texture_pixels(
    report: GateReport,
    d: ArtDeliverable,
    png: PngInfo,
) -> Tuple[int, int]:
    """Return (aq4_failures, aq4_seam_warnings)."""
    rule = d.texture_rule
    assert rule is not None
    if not png.rows:
        return 0, 0
    px = _PixelCheck(report, d, rule, png.rows, png.width, png.height, 4 if png.color_type == 6 else 3)
    _check_exact_edge_rows(px)
    if px.bpp == 4:
        px.alpha_rows = [bytes(row[3::4]) for row in px.rows]
        px.min_alpha = min(min(ar) for ar in px.alpha_rows)
        px.max_alpha = max(max(ar) for ar in px.alpha_rows)
        for check in _ALPHA_CHECKS:
            check(px)
    _check_seams(px)
    return px.fails, px.warnings


# ---------------------------------------------------------------------------
# Gate Runner
# ---------------------------------------------------------------------------

def _resolve_supplied_path(repo: Path, art_dir: Optional[Path], rel_path: str) -> Path:
    if art_dir is None:
        return repo / rel_path
    # Try direct relative to art_dir, then with the ArtSource/ or Staging/ prefix stripped
    cand = art_dir / rel_path
    if cand.exists():
        return cand
    for prefix in ("ArtSource/", "Staging/"):
        if rel_path.startswith(prefix):
            sub = rel_path[len(prefix) :]
            c2 = art_dir / sub
            if c2.exists():
                return c2
    return cand


UE_MAX_TEXTURE_SIZE = 8192
UE_PREFIX_BY_KIND = {"texture": ("T_",), "model": ("SM_", "SK_")}
UE_NO_MIP_GROUPS = {"ui", "pixels2d", "hierarchicallod"}


def _is_pot(v: int) -> bool:
    return v > 0 and (v & (v - 1)) == 0


def ue_asset_path_for(d: ArtDeliverable) -> str:
    """Repo-relative `.uasset` path the importer creates for a source file.

    Uses the contract's `/Game/...` folder when given; otherwise mirrors `ArtSource/<dir>` or `Staging/<dir>` into `Content/<dir>`.
    """
    stem = Path(d.rel_path).stem
    if d.ue_package_dir:
        folder = d.ue_package_dir[len("/Game/") :].strip("/") if d.ue_package_dir.startswith("/Game/") else ""
        return f"Content/{folder}/{stem}.uasset" if folder else f"Content/{stem}.uasset"
    rel = d.rel_path
    for prefix in ("ArtSource/", "Staging/"):
        if rel.startswith(prefix):
            rel = rel[len(prefix) :]
            break
    parent = Path(rel).parent.as_posix()
    return f"Content/{parent}/{stem}.uasset" if parent != "." else f"Content/{stem}.uasset"


def _check_ue_import(
    report: GateReport,
    d: ArtDeliverable,
    asset_file: Path,
    repo: Path,
    require_imported: bool,
    png: Optional["PngInfo"],
) -> int:
    """Check Unreal import readiness for one texture/model. Returns the number of blocking findings."""
    fails = 0
    stem = Path(d.filename).stem
    prefixes = UE_PREFIX_BY_KIND.get(d.kind, ())
    if prefixes and not stem.upper().startswith(prefixes):
        report.add_finding(
            "AQ-7",
            "MEDIUM",
            d.rel_path,
            f"`{d.art_id}` file `{d.filename}` does not use the Unreal naming prefix ({' / '.join(prefixes)}).",
            f"Name the asset `{prefixes[0]}{stem}` (contract and file) so Content Browser searches and validators find it.",
        )
    if d.kind == "model" and d.model_rule is not None:
        want = "SK_" if d.model_rule.allow_rig else "SM_"
        if stem.upper().startswith(("SM_", "SK_")) and not stem.upper().startswith(want):
            report.add_finding(
                "AQ-7",
                "MEDIUM",
                d.rel_path,
                f"`{d.art_id}` prefix of `{d.filename}` does not match its contracted mesh type (expected `{want}`).",
                "Use `SM_` for static meshes and `SK_` for skeletal meshes.",
            )

    if d.kind == "texture" and d.texture_rule is not None and png is not None and png.valid:
        imp = d.texture_rule.import_settings
        group = str(imp.get("texture_group", "")).lower()
        no_mips = (
            imp.get("mipmaps") is False
            or str(imp.get("mip_gen", "")).lower() == "nomipmaps"
            or group in UE_NO_MIP_GROUPS
            or imp.get("compression") == "UserInterface2D"
        )
        if not no_mips and not (_is_pot(png.width) and _is_pot(png.height)):
            fails += 1
            report.add_finding(
                "AQ-7",
                "HIGH",
                d.rel_path,
                f"`{d.art_id}` texture is {png.width}x{png.height}; Unreal cannot generate mips or stream non-power-of-two textures.",
                "Deliver power-of-two dimensions, or set the contract to `no mipmaps` / texture group `UI` for interface art.",
            )
        limit = int(imp.get("max_texture_size", UE_MAX_TEXTURE_SIZE))
        if max(png.width, png.height) > limit:
            fails += 1
            report.add_finding(
                "AQ-7",
                "HIGH",
                d.rel_path,
                f"`{d.art_id}` texture is {png.width}x{png.height}, above the {limit} px maximum.",
                f"Deliver `{d.filename}` at or below {limit} px on its longest side.",
            )
        if imp.get("compression") == "Normalmap" and not re.search(r"_N(?:ormal)?$", stem, re.IGNORECASE):
            report.add_finding(
                "AQ-7",
                "MEDIUM",
                d.rel_path,
                f"`{d.art_id}` normal map `{d.filename}` lacks the `_N` suffix.",
                "Suffix normal maps with `_N` so the importer applies `Normalmap` compression and sRGB off.",
            )

    if require_imported:
        uasset = ue_asset_path_for(d)
        if not (repo / uasset).is_file():
            fails += 1
            report.add_finding(
                "AQ-7",
                "HIGH",
                uasset,
                f"`{d.art_id}` source `{d.rel_path}` has no imported Unreal asset at `{uasset}`.",
                "Import the source file in the editor with the contract's settings and commit the `.uasset`.",
            )
    return fails


WRAP_TEXEL_DENSITY_MIN_PXM = 128.0
WRAP_TEXEL_DENSITY_MAX_PXM = 512.0
URBAN_WRAP_TEXEL_DENSITY_MIN_PXM = 256.0
URBAN_WRAP_TEXEL_DENSITY_MAX_PXM = 1024.0
WRAP_UV_ANISOTROPY_MAX = 2.2

_URBAN_WRAP_PATH_RE = re.compile(
    r"(?:Shuangjin/(?:Kits|Landmarks|Doors|Interiors|Waterfront|Props|Lighting|Connectives)|256\s*[-–—]\s*1024\s*px/m)",
    re.IGNORECASE,
)


def get_wrap_texel_density_band(rel_path: str = "", notes: str = "") -> Tuple[float, float]:
    """Return contracted Wrap texel density band in px/m (256-1024 urban eye-level, 128-512 macro)."""
    if _URBAN_WRAP_PATH_RE.search(f"{rel_path} {notes}"):
        return URBAN_WRAP_TEXEL_DENSITY_MIN_PXM, URBAN_WRAP_TEXEL_DENSITY_MAX_PXM
    return WRAP_TEXEL_DENSITY_MIN_PXM, WRAP_TEXEL_DENSITY_MAX_PXM

BARK_WRAP_SLOT_PATTERN = (
    r"(?:bark|wrap|trunk|culm|stem|wood|timber|tile|plaster|wall|roof|brick|floor|trim|stone_tile)"
)
FOLIAGE_CLAMP_SLOT_PATTERN = (
    r"(?:foliage|leaf|leaves|needle|frond|clamp|atlas|cutout|card|sprite|decal|blossom|(?:^|[^a-z0-9])ui(?:$|[^a-z0-9]))"
)
BARK_WRAP_SLOT_RE = re.compile(BARK_WRAP_SLOT_PATTERN, re.IGNORECASE)
FOLIAGE_CLAMP_SLOT_RE = re.compile(FOLIAGE_CLAMP_SLOT_PATTERN, re.IGNORECASE)

_UV0_CLAMP_MAT_RE = FOLIAGE_CLAMP_SLOT_RE
_UV0_WRAP_MAT_RE = re.compile(
    rf"(?:{BARK_WRAP_SLOT_PATTERN}|stone|rock|water|stream|tiling)",
    re.IGNORECASE,
)


def triangle_uv_anisotropy(
    e1: Tuple[float, float, float],
    e2: Tuple[float, float, float],
    du1: float,
    dv1: float,
    du2: float,
    dv2: float,
) -> Optional[float]:
    """Compute analytical 2x2 Jacobian SVD singular-value ratio (s_max / s_min) for a 3D triangle."""
    e1x, e1y, e1z = e1
    e2x, e2y, e2z = e2
    x1 = math.sqrt(e1x * e1x + e1y * e1y + e1z * e1z)
    if x1 <= 1e-6:
        return None
    x2 = (e2x * e1x + e2y * e1y + e2z * e1z) / x1
    scale_e1 = x2 / x1
    ryx = e2x - scale_e1 * e1x
    ryy = e2y - scale_e1 * e1y
    ryz = e2z - scale_e1 * e1z
    y2 = math.sqrt(ryx * ryx + ryy * ryy + ryz * ryz)
    if y2 <= 1e-6:
        return None
    j00 = du1 / x1
    j01 = (du2 - du1 * x2 / x1) / y2
    j10 = dv1 / x1
    j11 = (dv2 - dv1 * x2 / x1) / y2
    a = j00 * j00 + j10 * j10
    b = j00 * j01 + j10 * j11
    c = j01 * j01 + j11 * j11
    tr = a + c
    disc = math.sqrt(max(0.0, (a - c) * (a - c) + 4.0 * b * b))
    s_max = math.sqrt(max(0.0, 0.5 * (tr + disc)))
    s_min = math.sqrt(max(0.0, 0.5 * (tr - disc)))
    if s_min <= 1e-9:
        return None
    return s_max / s_min


def weighted_median(pairs: Sequence[Tuple[float, float]]) -> float:
    """Return the non-negative-weight median value from ``(value, weight)`` pairs."""
    if not pairs:
        return 0.0
    ordered = sorted(pairs, key=lambda item: item[0])
    half = 0.5 * sum(w for _, w in ordered)
    acc = 0.0
    for val, w in ordered:
        acc += w
        if acc >= half:
            return val
    return ordered[-1][0]


def _classify_uv0_slot_mode(m_rule: ModelRule, fbx: FbxInfo, slot_idx: int) -> str:
    """Return 'Wrap' or 'Clamp' for a given material slot index per PB-01 / DEC-061."""
    mat_name = fbx.material_names[slot_idx].lower() if slot_idx < len(fbx.material_names) else ""
    if _UV0_CLAMP_MAT_RE.search(mat_name):
        return "Clamp"
    if _UV0_WRAP_MAT_RE.search(mat_name):
        return "Wrap"
    if m_rule.uv0_wrap_slots is not None:
        return "Wrap" if slot_idx in m_rule.uv0_wrap_slots else "Clamp"
    if m_rule.max_materials == 2 and fbx.material_count >= 2:
        return "Wrap" if slot_idx == 0 else "Clamp"
    if m_rule.allow_wrap_uv0 or not m_rule.uv0_in_0_1:
        return "Wrap"
    return "Clamp"


def _check_fbx_uv_rules(report: GateReport, d: ArtDeliverable, m_rule: ModelRule, fbx: FbxInfo) -> int:
    """Enforce UV0 [-0.005, 1.005] strictly on Clamp slots while allowing Wrap tiling and optional UV1."""
    fails = 0
    tol = m_rule.uv0_tolerance

    if m_rule.uv0_in_0_1:
        if not fbx.has_uv0 or fbx.uv_min is None or fbx.uv_max is None:
            fails += 1
            report.add_finding(
                "AQ-5",
                "HIGH",
                d.rel_path,
                f"`{d.art_id}` FBX is missing UV0 coordinates.",
                f"Add UV0 mapping to `{d.filename}`.",
            )
        else:
            slot_bounds = fbx.uv0_bounds_by_slot or {0: (fbx.uv_min, fbx.uv_max)}
            for slot_idx, (s_min, s_max) in sorted(slot_bounds.items()):
                if _classify_uv0_slot_mode(m_rule, fbx, slot_idx) == "Wrap":
                    continue
                if (
                    s_min[0] < -tol
                    or s_min[1] < -tol
                    or s_max[0] > 1.0 + tol
                    or s_max[1] > 1.0 + tol
                ):
                    fails += 1
                    report.add_finding(
                        "AQ-5",
                        "HIGH",
                        d.rel_path,
                        f"`{d.art_id}` FBX Clamp/cutout slot {slot_idx} UV0 bounds "
                        f"({s_min[0]:.3f}..{s_max[0]:.3f}, {s_min[1]:.3f}..{s_max[1]:.3f}) exceed [-{tol:.3f}, {1.0 + tol:.3f}].",
                        f"Pack UV0 coordinates on Clamp/cutout slot {slot_idx} within [-{tol:.3f}, {1.0 + tol:.3f}] in `{d.filename}`.",
                    )

    if m_rule.require_uv1:
        if not fbx.has_uv1 or fbx.uv1_min is None or fbx.uv1_max is None:
            fails += 1
            report.add_finding(
                "AQ-5",
                "HIGH",
                d.rel_path,
                f"`{d.art_id}` FBX is missing required UV1 lightmap coordinates (static lighting enabled).",
                f"Add LightmapUV (UV1) in [0, 1] to `{d.filename}`.",
            )
        elif (
            fbx.uv1_min[0] < -tol
            or fbx.uv1_min[1] < -tol
            or fbx.uv1_max[0] > 1.0 + tol
            or fbx.uv1_max[1] > 1.0 + tol
        ):
            fails += 1
            report.add_finding(
                "AQ-5",
                "HIGH",
                d.rel_path,
                f"`{d.art_id}` FBX UV1 lightmap bounds exceed [-{tol:.3f}, {1.0 + tol:.3f}].",
                f"Pack UV1 lightmap coordinates inside [0, 1] in `{d.filename}`.",
            )
    return fails


_FOLIAGE_PATH_RE = re.compile(
    r"(?:^|/|_)(?:foliage|tree|pine|bamboo|groundcover|grass|bush|shrub|fern|reed|leaf|leaves)(?:$|/|_|[0-9])",
    re.IGNORECASE,
)


@dataclass
class _ArtGateRun:
    """State shared by the AQ-2 .. AQ-8 checks of one gate run."""

    report: GateReport
    contract: ParsedArtContract
    repo: Path
    art_dir: Optional[Path]
    deliverables: List[ArtDeliverable]
    explicit_files: List[Path]
    resolved_assets: Dict[str, Path] = field(default_factory=dict)
    font_files_by_id: Dict[str, List[Path]] = field(default_factory=dict)
    png_cache: Dict[str, PngInfo] = field(default_factory=dict)

    def supplied(self, kind: str) -> List[ArtDeliverable]:
        return [d for d in self.deliverables if d.kind == kind and d.rel_path in self.resolved_assets]


@dataclass
class _Tally:
    """Adds one deliverable's findings under a check ID and counts the ones that fail the check."""

    report: GateReport
    check_id: str
    fails: int = 0

    def fail(self, d: ArtDeliverable, message: str, remediation: str, severity: str = "HIGH", location: str = "") -> None:
        self.fails += 1
        self.report.add_finding(self.check_id, severity, location or d.rel_path, f"`{d.art_id}` {message}", remediation)

    @property
    def status(self) -> str:
        return "PASS" if self.fails == 0 else "FAIL"


def _is_art_file(path: Path) -> bool:
    return path.suffix.lower() in (ALL_ART_EXTS | MODEL_SCAN_EXTS)


def _rel_to(path: Path, root: Path) -> Optional[str]:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return None


def _block_contract(report: GateReport, reason: str, evidence: str) -> None:
    report.add_blocked(reason)
    report.add_check("AQ-1", "Art delivery contract parsed", "BLOCKED", evidence)


def _changed_art_paths(
    report: GateReport, contract: ParsedArtContract, repo: Path, base: Optional[str], head: Optional[str]
) -> List[str]:
    """Return art files changed in the contract's trees. When empty, the report already says why."""
    if not (base and head):
        _block_contract(report, "Both --base and --head are required for git diff mode.", "Missing --base or --head")
        return []
    if not is_git_repo(repo):
        _block_contract(report, f"Not a git repository: {repo}", f"Not a git repository: {repo}")
        return []
    if not git_rev_parse(repo, base) or not git_rev_parse(repo, head):
        _block_contract(
            report, f"Invalid git revision(s): base={base}, head={head}", f"Invalid git revision(s): {base}, {head}"
        )
        return []
    changed = git_changed_files(repo, base, head)
    if changed is None:
        _block_contract(report, f"Failed to compute git diff {base}...{head}", f"Failed git diff {base}...{head}")
        return []

    rel_paths = [d.rel_path.strip("/") for d in contract.deliverables]
    contract_roots = {rel.split("/", 1)[0] for rel in rel_paths if "/" in rel}
    if not contract_roots and contract.base_dir:
        contract_roots = {root for root in [contract.base_dir.strip("/").split("/", 1)[0]] if root}
    changed_art = [
        r
        for r in changed
        if (repo / r).is_file()
        and _is_art_file(Path(r))
        and (not contract_roots or Path(r).as_posix().lstrip("/").split("/", 1)[0] in contract_roots)
    ]
    if not changed_art:
        report.notes.append(f"No contracted-tree art files changed in {base}...{head}.")
        report.add_check("AQ-1", "Art delivery contract parsed", "SKIP", f"No art files changed in {base}...{head}")
    return changed_art


def _expand_explicit_paths(repo: Path, paths: Sequence[str]) -> List[Path]:
    """Resolve explicit files, and every art file below explicit directories."""
    files: List[Path] = []
    for p_str in paths:
        p = Path(p_str)
        full_p = p if p.is_absolute() else (repo / p)
        if full_p.is_file():
            files.append(full_p.resolve())
        elif full_p.is_dir():
            for dirpath, _, filenames in os.walk(full_p):
                found = (Path(dirpath) / fn for fn in sorted(filenames))
                files.extend(fp.resolve() for fp in found if _is_art_file(fp))
    return files


def _select_deliverables(
    contract: ParsedArtContract, repo: Path, art_ids: Optional[Sequence[str]], explicit_files: List[Path]
) -> List[ArtDeliverable]:
    """Filter the contract by --art-id and by the explicit (or git-diff) files."""
    deliverables = list(contract.deliverables)
    if art_ids:
        wanted = {aid.strip().upper() for aid in art_ids if aid.strip()}
        deliverables = [d for d in deliverables if d.art_id.upper() in wanted]
    if not explicit_files:
        return deliverables
    root = repo.resolve()
    rels = {_rel_to(fp, root) or fp.as_posix() for fp in explicit_files}
    return [
        d
        for d in deliverables
        if d.rel_path in rels
        or (d.kind == "font" and any(r.startswith(d.rel_path.rstrip("/") + "/") for r in rels))
    ]


# ------------------------------------------------------------------
# AQ-2: Supplied file presence, naming, path containment & uncontracted checks
# ------------------------------------------------------------------

def _check_supplied_fonts(run: _ArtGateRun, tally: _Tally, d: ArtDeliverable) -> None:
    fdir = _resolve_supplied_path(run.repo, run.art_dir, d.rel_path)
    if not fdir.is_dir():
        tally.fail(
            d,
            f"font destination directory is missing: `{d.rel_path}`.",
            f"Supply the contracted static `.ttf`/`.otf` font inside `{d.rel_path}`.",
        )
        return
    found_fonts = sorted(fp for fp in fdir.iterdir() if fp.is_file() and fp.suffix.lower() in FONT_EXTS)
    if not found_fonts:
        tally.fail(
            d,
            f"has no `.ttf` or `.otf` font file in `{d.rel_path}`.",
            f"Supply one static `.ttf` or `.otf` file in `{d.rel_path}`.",
        )
        return
    if d.font_rule and d.font_rule.exact_count is not None and len(found_fonts) != d.font_rule.exact_count:
        tally.fail(
            d,
            f"requires exactly {d.font_rule.exact_count} font file, found {len(found_fonts)}.",
            f"Keep only the single contracted typeface file in `{d.rel_path}`.",
        )
    run.font_files_by_id[d.art_id] = found_fonts


def _check_supplied_file(run: _ArtGateRun, tally: _Tally, d: ArtDeliverable, art_root: Path) -> None:
    fpath = _resolve_supplied_path(run.repo, run.art_dir, d.rel_path)
    if not fpath.is_file():
        tally.fail(
            d,
            f"missing companion albedo `{d.rel_path}` for `{d.companion_of}`."
            if d.companion_of
            else f"missing contracted deliverable `{d.rel_path}`.",
            f"Supply `{d.rel_path}` matching the contract.",
        )
    elif _rel_to(fpath.resolve(), art_root) is None:
        tally.fail(
            d,
            "resolved path escapes repository/art root.",
            "Keep all supplied art files strictly inside the repository art tree.",
            severity="CRITICAL",
        )
    elif fpath.stat().st_size == 0:
        tally.fail(
            d,
            f"supplied file `{d.filename}` is empty (0 bytes).",
            f"Replace `{d.filename}` with a valid exported asset.",
        )
    else:
        run.resolved_assets[d.rel_path] = fpath


def _check_uncontracted_files(run: _ArtGateRun, tally: _Tally) -> None:
    """Flag explicitly supplied art files that no deliverable names."""
    root = run.repo.resolve()
    contracted = {d.rel_path for d in run.contract.deliverables if d.kind != "font"}
    font_dirs = {d.rel_path.rstrip("/") for d in run.contract.deliverables if d.kind == "font"}
    for fp in run.explicit_files:
        if run.contract.forbid_models and fp.suffix.lower() in MODEL_SCAN_EXTS:
            continue  # reported under AQ-5
        rel = _rel_to(fp, root) or fp.as_posix()
        in_font_dir = fp.suffix.lower() in FONT_EXTS and any(rel.startswith(fd + "/") for fd in font_dirs)
        if rel in contracted or in_font_dir:
            continue
        tally.fails += 1
        run.report.add_finding(
            "AQ-2",
            "HIGH",
            rel,
            f"Supplied art file `{rel}` does not match any deliverable in the art contract.",
            "Rename/move the file to its contracted path or remove the uncontracted asset.",
        )


def _check_supplied_files(run: _ArtGateRun) -> None:
    tally = _Tally(run.report, "AQ-2")
    art_root = (run.art_dir if run.art_dir is not None else run.repo).resolve()
    for d in run.deliverables:
        if d.kind == "font":
            _check_supplied_fonts(run, tally, d)
        else:
            _check_supplied_file(run, tally, d, art_root)
    _check_uncontracted_files(run, tally)
    present = len(run.resolved_assets) + sum(len(v) for v in run.font_files_by_id.values())
    run.report.add_check(
        "AQ-2",
        "Supplied file presence, naming, and path containment",
        tally.status,
        f"{present} present, {tally.fails} issue(s)",
    )


# ------------------------------------------------------------------
# AQ-3 & AQ-4: Texture format, dimensions, channels, pixels, and seams
# ------------------------------------------------------------------

def _check_png_format(tally: _Tally, d: ArtDeliverable, rule: TextureRule, png: PngInfo) -> None:
    has_size = rule.width is not None and rule.height is not None
    if has_size and (png.width, png.height) != (rule.width, rule.height):
        tally.fail(
            d,
            f"dimensions are {png.width}x{png.height} (contract requires {rule.width}x{rule.height}).",
            f"Resize or re-export `{d.filename}` at exactly {rule.width}x{rule.height}.",
        )
    if rule.bit_depth is not None and png.bit_depth != rule.bit_depth:
        tally.fail(
            d,
            f"bit depth is {png.bit_depth}-bit (contract requires {rule.bit_depth}-bit per channel).",
            f"Export `{d.filename}` at {rule.bit_depth} bits per channel.",
        )
    if rule.channels is not None and png.channels != rule.channels:
        tally.fail(
            d,
            f"channel format is `{png.channels}` (contract requires `{rule.channels}`).",
            f"Re-export `{d.filename}` as `{rule.channels}` PNG.",
        )
    if rule.srgb and not png.has_srgb and png.gamma is not None and abs(png.gamma - 0.45455) > 0.05:
        tally.report.add_finding(
            "AQ-3",
            "MEDIUM",
            d.rel_path,
            f"`{d.art_id}` PNG embeds non-sRGB gamma `{png.gamma:.5f}` without an `sRGB` chunk.",
            f"Export `{d.filename}` in standard sRGB color space.",
        )


def _check_textures(run: _ArtGateRun) -> None:
    format_check = "PNG validity, dimensions, bit depth, and channels"
    pixel_check = "Pixel, alpha, sprite, and seamless texture contract rules"
    textures = run.supplied("texture")
    if not textures:
        run.report.add_check("AQ-3", format_check, "SKIP", "No supplied textures to check")
        run.report.add_check("AQ-4", pixel_check, "SKIP", "No supplied textures to check")
        return

    tally = _Tally(run.report, "AQ-3")
    aq4_fail = 0
    aq4_warn = 0
    for d in textures:
        rule = d.texture_rule
        assert rule is not None
        png = inspect_png(run.resolved_assets[d.rel_path], need_pixels=rule.needs_pixels())
        run.png_cache[d.rel_path] = png
        if not png.valid:
            tally.fail(
                d,
                f"invalid PNG `{d.filename}`: {png.error}",
                f"Re-export `{d.filename}` as a valid PNG.",
                severity="CRITICAL",
            )
            continue
        _check_png_format(tally, d, rule, png)
        fails, warnings = _check_texture_pixels(run.report, d, png)
        aq4_fail += fails
        aq4_warn += warnings

    run.report.add_check(
        "AQ-3", format_check, tally.status, f"Checked {len(textures)} PNG(s); {tally.fails} error(s)"
    )
    run.report.add_check(
        "AQ-4",
        pixel_check,
        "PASS" if aq4_fail == 0 else "FAIL",
        f"Checked {len(textures)} PNG(s); {aq4_fail} error(s), {aq4_warn} warning(s)",
    )


# ------------------------------------------------------------------
# AQ-5: 3D FBX model rules
# ------------------------------------------------------------------

def _check_no_models(run: _ArtGateRun) -> None:
    """Strictly 2D contract: no 3D model file may exist anywhere in the art tree."""
    scan_root = run.art_dir
    if scan_root is None and run.contract.base_dir:
        scan_root = run.repo / run.contract.base_dir
    stray: Set[Path] = {fp for fp in run.explicit_files if fp.suffix.lower() in MODEL_SCAN_EXTS}
    if scan_root is not None and scan_root.is_dir():
        for dirpath, _, filenames in os.walk(scan_root):
            stray.update(
                (Path(dirpath) / fn).resolve() for fn in filenames if Path(fn).suffix.lower() in MODEL_SCAN_EXTS
            )
    root = run.repo.resolve()
    for fp in sorted(stray):
        run.report.add_finding(
            "AQ-5",
            "HIGH",
            _rel_to(fp, root) or fp.name,
            f"3D model file `{fp.name}` supplied, but the art contract accepts no 3D model files (strictly 2D art).",
            "Remove the model file and deliver the item as the contracted 2D tile or sprite.",
        )
    run.report.add_check(
        "AQ-5",
        "No 3D model files (strictly 2D art contract)",
        "FAIL" if stray else "PASS",
        f"{len(stray)} model file(s) found",
    )


def _check_fbx_topology(tally: _Tally, d: ArtDeliverable, rule: ModelRule, fbx: FbxInfo) -> None:
    want_axis = {"X": 0, "Y": 1, "Z": 2}.get(rule.up_axis.upper(), 2)
    if fbx.up_axis != want_axis:
        tally.fail(
            d,
            f"FBX UpAxis is `{fbx.up_axis}` (contract requires {rule.up_axis}-up `{want_axis}`).",
            f"Re-export `{d.filename}` {rule.up_axis}-up (Unreal Engine is Z-up, X-forward, centimeters).",
        )
    if rule.one_mesh and fbx.mesh_count != 1:
        tally.fail(
            d,
            f"FBX contains {fbx.mesh_count} mesh(es) (contract requires 1).",
            f"Combine or clean `{d.filename}` to contain a single mesh.",
        )
    max_mats = rule.max_materials if rule.max_materials is not None else (1 if rule.one_material else None)
    if max_mats is not None and fbx.material_count > max_mats:
        tally.fail(
            d,
            f"FBX defines {fbx.material_count} material slot(s) (contract allows at most {max_mats}).",
            f"Assign at most {max_mats} material slot(s) in `{d.filename}`.",
        )
    if rule.triangulated and fbx.non_tri_polygon_count > 0:
        tally.fail(
            d,
            f"FBX contains {fbx.non_tri_polygon_count} non-triangular polygon(s).",
            f"Triangulate `{d.filename}` before export.",
        )
    if rule.max_triangles is not None and fbx.triangle_count > rule.max_triangles:
        tally.fail(
            d,
            f"FBX triangle count is {fbx.triangle_count} (exceeds max {rule.max_triangles}).",
            f"Decimate `{d.filename}` to at most {rule.max_triangles} triangles.",
        )


def _check_fbx_normals(tally: _Tally, d: ArtDeliverable, rule: ModelRule, fbx: FbxInfo) -> None:
    if not fbx.has_normals:
        if rule.require_normals:
            tally.fail(
                d,
                "FBX is missing vertex normals (`LayerElementNormal`).",
                f"Export vertex normals in `{d.filename}`.",
            )
        return
    is_foliage = fbx.has_wind_weights or bool(_FOLIAGE_PATH_RE.search(d.rel_path))
    if is_foliage and fbx.mean_normal_up is not None and fbx.mean_normal_up < -0.15:
        tally.fail(
            d,
            f"foliage FBX has predominantly downward-pointing vertex normals (mean up-axis normal = {fbx.mean_normal_up:.3f} < -0.15).",
            f"Flip/recompute leaf-card normals in `{d.filename}` to point outward/upward (+up-axis) so foliage catches direct sunlight instead of dark SkyLight shadows.",
        )


def _check_fbx_forbidden_nodes(tally: _Tally, d: ArtDeliverable, rule: ModelRule, fbx: FbxInfo) -> None:
    if not rule.no_rig_anim_cam_light:
        return
    if fbx.has_rig_or_anim and not rule.allow_rig:
        tally.fail(
            d,
            "static mesh FBX contains rig/deformer/animation nodes (forbidden by contract).",
            f"Remove rigs, bones, and animation from `{d.filename}`, or contract it as a skeletal mesh (`SK_`).",
        )
    if fbx.has_camera or fbx.has_light:
        tally.fail(
            d,
            "FBX contains embedded cameras or lights (forbidden by contract).",
            f"Strip cameras and lights from `{d.filename}`.",
        )


def _check_fbx_span(tally: _Tally, d: ArtDeliverable, rule: ModelRule, fbx: FbxInfo) -> None:
    if rule.max_span_xyz_m is None:
        return
    if fbx.has_nonfinite_verts or fbx.bbox_min_m is None or fbx.bbox_max_m is None:
        tally.fail(
            d,
            "FBX has missing or non-finite render vertex bounds.",
            f"Re-export `{d.filename}` with finite render geometry vertices.",
        )
        return
    for axis_name, lo, hi, ceil_m in zip("XYZ", fbx.bbox_min_m, fbx.bbox_max_m, rule.max_span_xyz_m):
        if hi - lo > ceil_m + 1e-4:
            tally.fail(
                d,
                f"FBX {axis_name} span is {hi - lo:.4f} m (exceeds max {ceil_m:.4f} m).",
                f"Fit `{d.filename}` render geometry within {axis_name} span <= {ceil_m:.4f} m.",
            )


def _check_fbx_height(tally: _Tally, d: ArtDeliverable, rule: ModelRule, fbx: FbxInfo) -> None:
    if rule.height_m is None or fbx.max_up_m is None:
        return
    if rule.height_m == 0.0 and rule.height_tol_pct == 0.0:
        if abs(fbx.max_up_m) > 1e-4 or (fbx.min_up_m is not None and abs(fbx.min_up_m) > 1e-4):
            tally.fail(
                d,
                f"flat datum mesh Z range [{fbx.min_up_m or 0.0:.4f}, {fbx.max_up_m:.4f}] m deviates from 0.0 m datum.",
                f"Place all pre-displacement vertices of `{d.filename}` at Z=0.0 m within 0.0001 m.",
            )
        return
    tol = rule.height_m * (rule.height_tol_pct / 100.0)
    if abs(fbx.max_up_m - rule.height_m) > tol + 1e-4:
        tally.fail(
            d,
            f"FBX height above origin is {fbx.max_up_m:.2f} m (contract requires {rule.height_m:.2f} m ±{rule.height_tol_pct:g}%).",
            f"Scale `{d.filename}` so height from origin upward matches {rule.height_m:.2f} m ±{rule.height_tol_pct:g}%.",
        )


def _check_fbx_footprint(tally: _Tally, d: ArtDeliverable, rule: ModelRule, fbx: FbxInfo) -> None:
    """Check horizontal radius and the depth required below the pivot."""
    if rule.max_radius_m is not None and fbx.max_radius_m is not None and fbx.max_radius_m > rule.max_radius_m + 1e-4:
        tally.fail(
            d,
            f"FBX horizontal radius is {fbx.max_radius_m:.2f} m (exceeds max {rule.max_radius_m:.2f} m).",
            f"Keep horizontal geometry of `{d.filename}` within radius {rule.max_radius_m:.2f} m of the pivot.",
        )
    if fbx.min_up_m is None:
        return
    req_below = rule.below_origin_m
    if req_below is None and rule.below_origin_pct is not None and rule.height_m is not None:
        req_below = rule.height_m * (rule.below_origin_pct / 100.0)
    if req_below is not None and (-fbx.min_up_m) + 1e-4 < req_below:
        tally.fail(
            d,
            f"FBX extends only {-fbx.min_up_m:.2f} m below origin (contract requires at least {req_below:.2f} m).",
            f"Extend geometry at least {req_below:.2f} m below the pivot plane in `{d.filename}`.",
        )


def _check_models(run: _ArtGateRun) -> None:
    if run.contract.forbid_models:
        _check_no_models(run)
        return
    description = "FBX binary, topology, UVs, bounds, and forbidden elements"
    models = run.supplied("model")
    if not models:
        run.report.add_check("AQ-5", description, "SKIP", "No supplied FBX models to check")
        return
    tally = _Tally(run.report, "AQ-5")
    for d in models:
        rule = d.model_rule
        assert rule is not None
        fbx = inspect_fbx(run.resolved_assets[d.rel_path])
        if not fbx.valid:
            tally.fail(
                d,
                f"invalid FBX `{d.filename}`: {fbx.error}",
                f"Export `{d.filename}` as a valid binary FBX.",
            )
            continue
        _check_fbx_topology(tally, d, rule, fbx)
        _check_fbx_normals(tally, d, rule, fbx)
        tally.fails += _check_fbx_uv_rules(run.report, d, rule, fbx)
        _check_fbx_forbidden_nodes(tally, d, rule, fbx)
        _check_fbx_span(tally, d, rule, fbx)
        _check_fbx_height(tally, d, rule, fbx)
        _check_fbx_footprint(tally, d, rule, fbx)
    run.report.add_check(
        "AQ-5", description, tally.status, f"Checked {len(models)} FBX model(s); {tally.fails} error(s)"
    )


# ------------------------------------------------------------------
# AQ-6: Font rules (static, Unicode coverage, license sidecar)
# ------------------------------------------------------------------

def _check_font_file(tally: _Tally, d: ArtDeliverable, rule: FontRule, fp: Path) -> None:
    font_dir = d.rel_path.rstrip("/")
    rel_fp = f"{font_dir}/{fp.name}"
    finfo = inspect_font(fp)
    if not finfo.valid:
        tally.fail(
            d,
            f"invalid font `{fp.name}`: {finfo.error}",
            f"Supply a valid static `.ttf` or `.otf` file for `{d.art_id}`.",
            location=rel_fp,
        )
        return

    if rule.static_only and finfo.is_variable:
        tally.fail(
            d,
            f"font `{fp.name}` is a variable font (`fvar` table present); contract requires static.",
            f"Replace `{fp.name}` with a static (non-variable) font file.",
            location=rel_fp,
        )

    if rule.unicode_min is not None and rule.unicode_max is not None:
        missing = finfo.missing_codepoints(rule.unicode_min, rule.unicode_max)
        if missing:
            sample = ", ".join(f"U+{cp:04X}" for cp in missing[:5])
            tally.fail(
                d,
                f"font `{fp.name}` is missing {len(missing)} glyph(s) in U+{rule.unicode_min:04X}–U+{rule.unicode_max:04X} (e.g. {sample}).",
                "Choose a font covering the full required Unicode range.",
                location=rel_fp,
            )

    if rule.license_suffix:
        lic_path = fp.parent / f"{fp.stem}{rule.license_suffix}"
        if not lic_path.is_file() or lic_path.stat().st_size == 0:
            tally.fail(
                d,
                f"missing non-empty license file `{lic_path.name}` beside `{fp.name}`.",
                f"Commit the font's license text as `{lic_path.name}`.",
                location=f"{font_dir}/{lic_path.name}",
            )


def _check_fonts(run: _ArtGateRun) -> None:
    description = "Font validity, static requirement, Unicode range, and license sidecar"
    fonts = [d for d in run.deliverables if d.kind == "font" and d.art_id in run.font_files_by_id]
    if not fonts:
        run.report.add_check("AQ-6", description, "SKIP", "No supplied fonts to check")
        return
    tally = _Tally(run.report, "AQ-6")
    for d in fonts:
        rule = d.font_rule
        assert rule is not None
        for fp in run.font_files_by_id[d.art_id]:
            _check_font_file(tally, d, rule, fp)
    checked = sum(len(v) for v in run.font_files_by_id.values())
    run.report.add_check("AQ-6", description, tally.status, f"Checked {checked} font(s); {tally.fails} error(s)")


# ------------------------------------------------------------------
# AQ-7: Unreal import readiness (naming, power-of-two/max size, imported .uasset)
# ------------------------------------------------------------------

def _check_import_readiness(run: _ArtGateRun, require_imported: bool) -> None:
    description = "Unreal import readiness (naming, mips, size, imported asset)"
    checked = 0
    fails = 0
    for d in run.deliverables:
        if d.kind not in ("texture", "model") or d.rel_path not in run.resolved_assets:
            continue
        asset_file = run.resolved_assets[d.rel_path]
        png = run.png_cache.get(d.rel_path)
        if d.kind == "texture" and png is None:
            png = inspect_png(asset_file)
        checked += 1
        fails += _check_ue_import(run.report, d, asset_file, run.repo, require_imported, png)

    if checked == 0:
        run.report.add_check("AQ-7", description, "SKIP", "No supplied textures or models")
        return
    scope = " incl. imported .uasset" if require_imported else ""
    run.report.add_check(
        "AQ-7",
        description,
        "PASS" if fails == 0 else "FAIL",
        f"Checked {checked} asset(s){scope}; {fails} blocking issue(s)",
    )


# ------------------------------------------------------------------
# AQ-8: Sourcing hygiene & ART_README credits
# ------------------------------------------------------------------

def _uncredited_art_ids(run: _ArtGateRun) -> List[str]:
    art_readme = run.repo / "ArtSource" / "ART_README.md"
    if not run.contract.require_art_readme_credits or not art_readme.is_file():
        return []
    readme_txt = art_readme.read_text(encoding="utf-8", errors="replace")
    supplied_ids = {
        d.art_id for d in run.deliverables if d.rel_path in run.resolved_assets or d.art_id in run.font_files_by_id
    }
    return sorted(aid for aid in supplied_ids if aid not in readme_txt)


def _check_sourcing(run: _ArtGateRun) -> None:
    tally = _Tally(run.report, "AQ-8")
    for d in run.deliverables:
        if "docs/references/" in d.rel_path:
            tally.fail(
                d,
                "attempts to ship from `docs/references/` (forbidden by standing rules).",
                "Move shipping source art under `ArtSource/` and import it into `Content/`.",
                severity="CRITICAL",
            )

    for rel_path, png in run.png_cache.items():
        for k, v in png.text_chunks:
            wm = WATERMARK_TEXT_RE.search(f"{k}: {v}")
            if wm:
                tally.fails += 1
                run.report.add_finding(
                    "AQ-8",
                    "CRITICAL",
                    rel_path,
                    f"PNG metadata chunk `{k}` contains watermarked/stock preview marker (`{wm.group(0)}`).",
                    "Replace with clean licensed/authorized production art.",
                )

    uncredited = _uncredited_art_ids(run)
    for aid in uncredited:
        run.report.add_finding(
            "AQ-8",
            "MEDIUM",
            "ArtSource/ART_README.md",
            f"Supplied family `{aid}` has no credit/license entry in `ArtSource/ART_README.md`.",
            f"Add a credit and license row for `{aid}` in `ArtSource/ART_README.md`.",
        )

    run.report.add_check(
        "AQ-8",
        "Sourcing hygiene and ART_README credit coverage",
        tally.status,
        f"{tally.fails} critical sourcing issue(s), {len(uncredited)} credit warning(s)",
    )


def run_art_quality_gate(
    spec_path: Path,
    repo: Path,
    art_dir: Optional[Path] = None,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    art_ids: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    require_imported: bool = False,
) -> GateReport:
    report = GateReport(
        gate="Art Quality",
        target=str(spec_path),
        _finding_prefix="AQ",
    )

    if not spec_path.is_file():
        _block_contract(report, f"Art contract spec not found: {spec_path}", f"Missing file: {spec_path}")
        return report

    if decisions_path is None:
        candidate = repo / "docs" / "decisions.md"
        if candidate.is_file():
            decisions_path = candidate
    waivers = load_waivers(decisions_path)

    contract = parse_art_contract(spec_path.read_text(encoding="utf-8", errors="replace"))

    if (base or head) and not paths:
        paths = _changed_art_paths(report, contract, repo, base, head)
        if not paths:
            return report

    explicit_files = _expand_explicit_paths(repo, paths or ())
    deliverables = _select_deliverables(contract, repo, art_ids, explicit_files)
    if not contract.deliverables or not (deliverables or explicit_files):
        _block_contract(
            report, "No contracted art deliverables found matching the spec/filter.", "0 deliverables extracted"
        )
        return report

    report.add_check(
        "AQ-1",
        "Art delivery contract parsed",
        "PASS",
        f"{len(deliverables)} contracted deliverable(s) ({len(contract.skipped_non_file_items)} non-file item(s) skipped)",
    )

    run = _ArtGateRun(report, contract, repo, art_dir, deliverables, explicit_files)
    _check_supplied_files(run)
    _check_textures(run)
    _check_models(run)
    _check_fonts(run)
    _check_import_readiness(run, require_imported)
    _check_sourcing(run)

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Art Quality Gate")
    parser.add_argument("--spec", required=True, type=Path, help="Path to technical spec or art contract markdown file")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--art-dir", default=None, type=Path, help="Optional root directory of supplied art assets")
    parser.add_argument("--base", default=None, help="Base git revision for diff-scoped art scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff-scoped art scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit supplied art file or directory paths")
    parser.add_argument("--art-id", nargs="*", dest="art_ids", default=None, help="Filter to specific ART-NNN ID(s)")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--require-imported", action="store_true", help="Require each source file's imported .uasset under Content/")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_art_quality_gate(
        spec_path=args.spec.resolve(),
        repo=args.repo.resolve(),
        art_dir=args.art_dir.resolve() if args.art_dir else None,
        base=args.base,
        head=args.head,
        paths=args.paths,
        art_ids=args.art_ids,
        decisions_path=args.decisions.resolve() if args.decisions else None,
        require_imported=args.require_imported,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
