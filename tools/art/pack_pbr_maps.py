#!/usr/bin/env python3
"""Deterministic PBR Normal/_ORM Packer & Procedural Weather/VFX Prep (v0.1.2 ARCH-002).

Reads Designer-authored 2D sources under ``ArtSource/Concepts_2D/`` and
deterministically produces all 71 contracted deliverables under
``Staging/Textures/`` per ``docs/specs/v0.1.2-technical-spec.md``
(ART-001..ART-010, ART-016..ART-019, DEC-055, DEC-056, DEC-058, DEC-059):

  - Ground height-blend RGBA packing (PA-03, ART-001): packs linear 8-bit height
    from ``ArtSource/Concepts_2D/Environment/Ground/*_H.png`` into the Alpha
    channel (A) of ``Staging/Textures/Ground/T_Ground_*_D.png`` (8-bit RGBA,
    2048x2048, 4-way seamless across RGB and Alpha) for zero-extra-sampler
    ``LB_HEIGHT_BLEND`` in ``M_MurimLandscape``.
  - DirectX (-Y green channel) tangent-space normal maps (``*_N.png``) using
    periodic-wrap Sobel derivatives for seamless tiles and alpha-dilated
    clamp-edge Sobel derivatives for cutout botanical/debris/aquatic atlases.
  - Linear 8-bit RGB ``*_ORM.png`` maps (R = Ambient Occlusion, G = Roughness,
    B = Metallic; strict B=0 dielectric on natural ground/water/foliage/rocks/
    debris/aquatic maps, with per-quadrant roughness calibration on mixed
    ``T_Woodland_Debris`` and waxy internode gloss on ``T_Bamboo_CulmLeaf``).
  - Alpha-cutout transparent RGB dilation on cutout atlases so UE5 mipmaps
    never pick up light parchment canvas fringes along slender leaf silhouettes.
  - Validated staging of all 4 Designer VFX sprites (``T_VFX_AutumnLeaf_D``,
    ``T_VFX_MistWisp_D``, ``T_VFX_BlossomPetal_D``, ``T_VFX_WindStreak_D``)
    and seamless ``T_Water_BoulderFoam_D``.
  - Deterministic procedural atmosphere, weather & VFX textures aligned to
    DEC-055 Family 3 Option B (Crisp High-Altitude Alpine Clarity) and Family 4
    Option A (Whisper-Subtle Wuxia Atmosphere):
      * ``Staging/Textures/VFX/T_Sky_CloudNoise.png`` (1024x1024 RGBA seamless)
      * ``Staging/Textures/VFX/T_VFX_RidgeCloud_D.png`` (1024x512 RGBA LR seamless)
      * ``Staging/Textures/VFX/T_LUT_MurimShanshui.png`` (256x16 RGB LUT, retained 45a5062)
      * ``Staging/Textures/VFX/T_VFX_RainStreak_D.png`` (256x512 RGBA)
      * ``Staging/Textures/VFX/T_VFX_Snowflake_D.png`` (256x256 RGBA)
      * ``Staging/Textures/VFX/T_VFX_WaterRipple_N.png`` (512x512 RGB DirectX -Y)
      * ``Staging/Textures/VFX/T_VFX_SunlitMote_D.png`` (128x128 RGBA)
      * ``Staging/Textures/VFX/T_VFX_FireflyGlow_D.png`` (128x128 RGBA, retained 45a5062)
      * ``Staging/Textures/VFX/T_Weather_SnowBreakup_ORM.png`` (1024x1024 RGB seamless)
      * ``Staging/Textures/VFX/T_Weather_PuddleNoise_ORM.png`` (1024x1024 RGB seamless)
      * ``Staging/Textures/VFX/T_Weather_SnowSparkle_N.png`` (512x512 RGB seamless DirectX -Y)
  - Removes legacy/uncontracted files inside ``Staging/Textures/`` per DEC-056
    (``T_VFX_WindRibbon_D.png``, ``Water/T_Water_FlowMap.png``,
    ``Weather/T_Weather_SnowBreakup.png``) and leaves ``Staging/UI/`` untouched
    verbatim from v0.1.0 unless ``--include-ui`` is explicitly passed.

Zero hardcoded machine/user paths (SP-2). Deterministic across repeated runs.
"""

from __future__ import annotations

import argparse
import math
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image
from scipy import ndimage


# ---------------------------------------------------------------------------
# Material & Staging Specifications (docs/specs/v0.1.2-technical-spec.md)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PbrMaterialSpec:
    """Contracted PBR texture set derived from ArtSource height/albedo maps."""

    name: str
    src_subdir: str
    dst_subdir: str
    size: Tuple[int, int]
    albedo_mode: Optional[str]  # "RGB" | "RGBA" | None (normal-only water maps)
    emit_albedo: bool
    emit_normal: bool
    emit_orm: bool
    seamless: bool
    normal_strength: float
    ao_strength: float
    ao_min: float
    rough_min: float
    rough_max: float
    rough_invert_height: bool = True
    metallic_val: float = 0.0
    bamboo_culm_gloss: bool = False
    albedo_height_mode: Optional[str] = None  # "pine_atlas" | "bamboo_atlas" | None
    dilate_cutout_rgb: bool = False
    debris_quadrant_roughness: bool = False
    pack_height_in_alpha: bool = False


def _ground_pbr_spec(
    name: str,
    normal_strength: float,
    ao_strength: float,
    ao_min: float,
    rough_min: float,
    rough_max: float,
) -> PbrMaterialSpec:
    """Build an ART-001 2048x2048 seamless ground spec packing linear _H into _D.A."""
    return PbrMaterialSpec(
        name=name,
        src_subdir="Environment/Ground",
        dst_subdir="Ground",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=normal_strength,
        ao_strength=ao_strength,
        ao_min=ao_min,
        rough_min=rough_min,
        rough_max=rough_max,
        pack_height_in_alpha=True,
    )


PBR_SPECS: Sequence[PbrMaterialSpec] = (
    # ART-001: Home Valley Ground Layers (5 seamless 2048x2048 sets — 15 files; _D is RGBA with linear _H in Alpha)
    _ground_pbr_spec("T_Ground_Meadow", normal_strength=2.5, ao_strength=0.45, ao_min=0.42, rough_min=0.76, rough_max=0.94),
    _ground_pbr_spec("T_Ground_Bench", normal_strength=2.6, ao_strength=0.45, ao_min=0.44, rough_min=0.72, rough_max=0.90),
    _ground_pbr_spec("T_Ground_Rock", normal_strength=3.2, ao_strength=0.55, ao_min=0.38, rough_min=0.64, rough_max=0.88),
    _ground_pbr_spec("T_Ground_Woodland", normal_strength=2.7, ao_strength=0.52, ao_min=0.38, rough_min=0.74, rough_max=0.92),
    _ground_pbr_spec("T_Ground_Streambed", normal_strength=3.1, ao_strength=0.55, ao_min=0.36, rough_min=0.42, rough_max=0.72),
    # ART-002: Flowing Mountain Stream, Natural Pool & Boulder Foam (5 files)
    PbrMaterialSpec(
        name="T_Water_Flow",
        src_subdir="Environment/Water",
        dst_subdir="Water",
        size=(1024, 1024),
        albedo_mode=None,
        emit_albedo=False,
        emit_normal=True,
        emit_orm=False,
        seamless=True,
        normal_strength=14.0,
        ao_strength=0.0,
        ao_min=1.0,
        rough_min=0.05,
        rough_max=0.15,
    ),
    PbrMaterialSpec(
        name="T_Water_RippleDetail",
        src_subdir="Environment/Water",
        dst_subdir="Water",
        size=(1024, 1024),
        albedo_mode=None,
        emit_albedo=False,
        emit_normal=True,
        emit_orm=False,
        seamless=True,
        normal_strength=12.0,
        ao_strength=0.0,
        ao_min=1.0,
        rough_min=0.05,
        rough_max=0.15,
    ),
    PbrMaterialSpec(
        name="T_Water_BankFrost",
        src_subdir="Environment/Water",
        dst_subdir="Water",
        size=(1024, 1024),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=False,
        emit_orm=True,
        seamless=True,
        normal_strength=2.0,
        ao_strength=0.35,
        ao_min=0.55,
        rough_min=0.22,
        rough_max=0.58,
    ),
    PbrMaterialSpec(
        name="T_Water_BoulderFoam",
        src_subdir="Environment/Water",
        dst_subdir="Water",
        size=(1024, 1024),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=False,
        emit_orm=False,
        seamless=True,
        normal_strength=0.0,
        ao_strength=0.0,
        ao_min=1.0,
        rough_min=0.45,
        rough_max=0.65,
    ),
    # ART-003: Deciduous Broad-Leaf Trees (6 files)
    PbrMaterialSpec(
        name="T_Bark_Deciduous",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(1024, 1024),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=3.0,
        ao_strength=0.55,
        ao_min=0.36,
        rough_min=0.78,
        rough_max=0.95,
    ),
    PbrMaterialSpec(
        name="T_Leaf_Deciduous",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(2048, 2048),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.1,
        ao_strength=0.38,
        ao_min=0.50,
        rough_min=0.46,
        rough_max=0.72,
        dilate_cutout_rgb=True,
    ),
    # ART-004: Mountain Evergreen / Pine Trees (6 files)
    PbrMaterialSpec(
        name="T_Bark_Pine",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(1024, 1024),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=3.1,
        ao_strength=0.56,
        ao_min=0.35,
        rough_min=0.78,
        rough_max=0.95,
    ),
    PbrMaterialSpec(
        name="T_Leaf_Pine",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(2048, 2048),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.6,
        ao_strength=0.46,
        ao_min=0.46,
        rough_min=0.50,
        rough_max=0.76,
        albedo_height_mode="pine_atlas",
    ),
    # ART-005: Bamboo Groves (3 files)
    PbrMaterialSpec(
        name="T_Bamboo_CulmLeaf",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(2048, 2048),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.4,
        ao_strength=0.44,
        ao_min=0.48,
        rough_min=0.44,
        rough_max=0.72,
        bamboo_culm_gloss=True,
        albedo_height_mode="bamboo_atlas",
    ),
    # ART-006: Valley Meadow Grass, Wildflowers, Reeds & Understory Shrubs (6 files)
    PbrMaterialSpec(
        name="T_Groundcover_Atlas",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(2048, 2048),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.0,
        ao_strength=0.40,
        ao_min=0.48,
        rough_min=0.52,
        rough_max=0.78,
        dilate_cutout_rgb=True,
    ),
    PbrMaterialSpec(
        name="T_Wildflower_Atlas",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(1024, 1024),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=1.9,
        ao_strength=0.34,
        ao_min=0.56,
        rough_min=0.48,
        rough_max=0.74,
        dilate_cutout_rgb=True,
    ),
    # ART-007: Layered Mountain Cliff Walls, Outcrops, Scree & Stream Boulders (3 files)
    PbrMaterialSpec(
        name="T_Rock_Mountain",
        src_subdir="Environment/Rocks",
        dst_subdir="Rocks",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=3.4,
        ao_strength=0.58,
        ao_min=0.34,
        rough_min=0.62,
        rough_max=0.88,
    ),
    # ART-016: Riverside Weeping Willow Trees (6 files)
    PbrMaterialSpec(
        name="T_Bark_Willow",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(1024, 1024),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=3.2,
        ao_strength=0.56,
        ao_min=0.35,
        rough_min=0.76,
        rough_max=0.94,
    ),
    PbrMaterialSpec(
        name="T_Leaf_Willow",
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(2048, 2048),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.0,
        ao_strength=0.36,
        ao_min=0.52,
        rough_min=0.44,
        rough_max=0.70,
        dilate_cutout_rgb=True,
    ),
    # ART-017: Woodland Floor Debris & Shoreline Cobble Scatter (3 files)
    PbrMaterialSpec(
        name="T_Woodland_Debris",
        src_subdir="Environment/Debris",
        dst_subdir="Debris",
        size=(2048, 2048),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.8,
        ao_strength=0.50,
        ao_min=0.38,
        rough_min=0.50,
        rough_max=0.88,
        dilate_cutout_rgb=True,
        debris_quadrant_roughness=True,
    ),
    # ART-018: Calm-Pool Aquatic Flora (3 files)
    PbrMaterialSpec(
        name="T_Aquatic_Flora",
        src_subdir="Environment/Aquatic",
        dst_subdir="Aquatic",
        size=(1024, 1024),
        albedo_mode="RGBA",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=False,
        normal_strength=2.0,
        ao_strength=0.36,
        ao_min=0.52,
        rough_min=0.34,
        rough_max=0.64,
        dilate_cutout_rgb=True,
    ),
)

# Designer VFX sprites staged from ArtSource/Concepts_2D/VFX/ -> Staging/Textures/VFX/
# (filename, expected_size, expected_mode, dilate_cutout_rgb)
DESIGNER_VFX_SPECS: Sequence[Tuple[str, Tuple[int, int], str, bool]] = (
    ("T_VFX_AutumnLeaf_D.png", (512, 512), "RGBA", False),
    ("T_VFX_MistWisp_D.png", (512, 512), "RGBA", False),
    ("T_VFX_BlossomPetal_D.png", (512, 512), "RGBA", False),
    ("T_VFX_WindStreak_D.png", (512, 256), "RGBA", False),
)

# Legacy / interim files inside Staging/Textures/ explicitly retired by DEC-056 & ARCH-005
LEGACY_STAGING_TEXTURES_TO_REMOVE: Sequence[str] = (
    "VFX/T_VFX_WindRibbon_D.png",
    "Water/T_Water_FlowMap.png",
    "Weather/T_Weather_SnowBreakup.png",
)

UI_PNG_SPECS: Sequence[Tuple[str, Tuple[int, int]]] = (
    # ART-011: Title
    ("Title/T_UI_TitleWordmark.png", (1024, 256)),
    ("Title/T_UI_TitlePanel.png", (512, 512)),
    ("Title/T_UI_PrimaryBtnFrame.png", (512, 128)),
    # ART-012: HUD
    ("HUD/T_UI_HudBarFrame.png", (1024, 128)),
    ("HUD/T_UI_SunMoonDialBg.png", (256, 256)),
    ("HUD/T_UI_SunMoonDialNeedle.png", (256, 256)),
    ("HUD/T_UI_Icon_Season_Spring.png", (128, 128)),
    ("HUD/T_UI_Icon_Season_Summer.png", (128, 128)),
    ("HUD/T_UI_Icon_Season_Autumn.png", (128, 128)),
    ("HUD/T_UI_Icon_Season_Winter.png", (128, 128)),
    ("HUD/T_UI_Icon_Weather_Clear.png", (128, 128)),
    ("HUD/T_UI_Icon_Weather_Mist.png", (128, 128)),
    ("HUD/T_UI_Icon_Weather_Rain.png", (128, 128)),
    ("HUD/T_UI_Icon_Weather_Snow.png", (128, 128)),
    ("HUD/T_UI_Icon_Clock_Pause.png", (128, 128)),
    ("HUD/T_UI_Icon_Clock_Normal.png", (128, 128)),
    ("HUD/T_UI_Icon_Clock_Fast.png", (128, 128)),
    ("HUD/T_UI_Icon_Clock_Fastest.png", (128, 128)),
    ("HUD/T_UI_Icon_Menu.png", (128, 128)),
    # ART-013: Panels & Cursors
    ("Panels/T_UI_CompassBase.png", (256, 256)),
    ("Panels/T_UI_CompassNeedle.png", (256, 256)),
    ("Panels/T_UI_ModalFrame.png", (512, 512)),
    ("Panels/T_UI_DividerLine.png", (512, 32)),
    ("Panels/T_UI_KeycapBadge.png", (128, 128)),
    ("Panels/T_UI_Cursor_Default.png", (64, 64)),
    ("Panels/T_UI_Cursor_CameraDrag.png", (64, 64)),
    # ART-014: Interactive Control States
    ("States/T_UI_State_Idle.png", (256, 128)),
    ("States/T_UI_State_Hover.png", (256, 128)),
    ("States/T_UI_State_Pressed.png", (256, 128)),
    ("States/T_UI_State_Selected.png", (256, 128)),
    ("States/T_UI_State_Disabled.png", (256, 128)),
    ("States/T_UI_Checkbox_Off.png", (64, 64)),
    ("States/T_UI_Checkbox_On.png", (64, 64)),
    ("States/T_UI_DropdownArrow.png", (64, 64)),
    ("States/T_UI_SliderTrack.png", (256, 32)),
    ("States/T_UI_SliderThumb.png", (64, 64)),
)

FONT_STEMS: Sequence[str] = ("MurimDisplay", "MurimBody")
REQUIRED_EXTRA_CODEPOINTS: Sequence[int] = (0x00B7, 0x2014, 0x00D7)  # ·, —, ×


# ---------------------------------------------------------------------------
# Core Signal-Processing Helpers
# ---------------------------------------------------------------------------

SOBEL_X = np.array(
    [
        [-1.0, 0.0, 1.0],
        [-2.0, 0.0, 2.0],
        [-1.0, 0.0, 1.0],
    ],
    dtype=np.float32,
) / 8.0

SOBEL_Y = np.array(
    [
        [-1.0, -2.0, -1.0],
        [0.0, 0.0, 0.0],
        [1.0, 2.0, 1.0],
    ],
    dtype=np.float32,
) / 8.0


def height_to_directx_normal(
    height: np.ndarray,
    strength: float,
    seamless: bool,
) -> np.ndarray:
    """Derive 8-bit RGB DirectX (-Y) tangent-space normal map from [0, 1] height."""
    mode = "wrap" if seamless else "nearest"
    gx = ndimage.convolve(height, SOBEL_X, mode=mode)
    gy = ndimage.convolve(height, SOBEL_Y, mode=mode)

    # DirectX (-Y) convention for UE5:
    # +X right -> nx = -dh/dx; +Y down -> ny = -dh/dy_img (top of bump has G < 128)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height, dtype=np.float32)

    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    rgb = np.stack(
        [
            np.clip(np.rint((nx * 0.5 + 0.5) * 255.0), 0.0, 255.0),
            np.clip(np.rint((ny * 0.5 + 0.5) * 255.0), 0.0, 255.0),
            np.clip(np.rint((nz * 0.5 + 0.5) * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    return rgb


def _prepare_cutout_height(height: np.ndarray, opaque: np.ndarray) -> np.ndarray:
    """Nearest-neighbor dilate opaque height across a 6px mip gutter, then fade to 0.5.

    Prevents sharp cliff artifacts in Sobel normals and Gaussian AO along alpha
    cutout silhouettes where Designer source ``_H.png`` stores 0 in alpha==0 areas.
    """
    if np.all(opaque) or not np.any(opaque):
        return height
    h_dil = _dilate_nearest_2d(height.astype(np.float32), opaque)
    dist_out = ndimage.distance_transform_edt(~opaque).astype(np.float32)
    fade = np.exp(-((np.maximum(dist_out - 6.0, 0.0) / 10.0) ** 2)).astype(np.float32)
    return np.where(opaque, height, 0.5 + (h_dil - 0.5) * fade).astype(np.float32)


def derive_orm(
    height: np.ndarray,
    albedo_rgb: Optional[np.ndarray],
    spec: PbrMaterialSpec,
    opaque_mask: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Derive linear 8-bit RGB _ORM (R=AO, G=Roughness, B=Metallic)."""
    mode = "wrap" if spec.seamless else "nearest"
    h_small = ndimage.gaussian_filter(height, sigma=2.5, mode=mode)
    h_large = ndimage.gaussian_filter(height, sigma=14.0, mode=mode)

    # Cavity depression: positive where pixel is recessed below neighborhood
    cav_fine = np.clip(h_small - height, 0.0, 1.0)
    cav_broad = np.clip(h_large - height, 0.0, 1.0)
    ao = 1.0 - spec.ao_strength * (2.6 * cav_fine + 1.8 * cav_broad + 0.25 * (1.0 - height))
    ao = np.clip(ao, spec.ao_min, 1.0)

    # Roughness: base variation from height + subtle albedo luminance modulation
    h_term = (1.0 - height) if spec.rough_invert_height else height
    if albedo_rgb is not None:
        lum = (
            0.2126 * albedo_rgb[..., 0]
            + 0.7152 * albedo_rgb[..., 1]
            + 0.0722 * albedo_rgb[..., 2]
        )
        ref_lum = float(np.mean(lum[opaque_mask])) if (opaque_mask is not None and np.any(opaque_mask)) else float(np.mean(lum))
        # Darker crevices/moss slightly rougher; highlights slightly smoother
        lum_norm = np.clip((lum - ref_lum) * 0.6 + 0.5, 0.0, 1.0)
        rough_t = np.clip(0.68 * h_term + 0.32 * (1.0 - lum_norm), 0.0, 1.0)
    else:
        rough_t = np.clip(h_term, 0.0, 1.0)

    rough = spec.rough_min + (spec.rough_max - spec.rough_min) * rough_t

    # Per-quadrant roughness calibration for ART-017 mixed T_Woodland_Debris 2x2 atlas:
    # TL = woodland fern, TR = mossy timber bark/endgrain, BL = mossy limestone, BR = water-worn river cobbles
    if spec.debris_quadrant_roughness:
        hh, ww = height.shape
        hy, hx = hh // 2, ww // 2
        rough = np.empty_like(height, dtype=np.float32)
        rough[:hy, :hx] = 0.50 + 0.24 * rough_t[:hy, :hx]  # TL: fern frond
        rough[:hy, hx:] = 0.74 + 0.20 * rough_t[:hy, hx:]  # TR: mossy timber log
        rough[hy:, :hx] = 0.64 + 0.24 * rough_t[hy:, :hx]  # BL: mossy limestone stone
        rough[hy:, hx:] = 0.42 + 0.28 * rough_t[hy:, hx:]  # BR: smooth river cobbles

    # Bamboo culm region U in [0.00, 0.25] has smoother waxy culm sheen
    if spec.bamboo_culm_gloss:
        w = height.shape[1]
        culm_end = int(round(w * 0.25))
        culm_rough = 0.38 + 0.18 * rough_t[:, :culm_end]
        rough[:, :culm_end] = culm_rough

    if opaque_mask is not None and not np.all(opaque_mask) and np.any(opaque_mask):
        ao = _dilate_nearest_2d(ao.astype(np.float32), opaque_mask)
        rough = _dilate_nearest_2d(rough.astype(np.float32), opaque_mask)

    rough = np.clip(rough, 0.04, 0.99)
    metallic = np.full_like(height, np.clip(spec.metallic_val, 0.0, 1.0), dtype=np.float32)

    orm = np.stack(
        [
            np.clip(np.rint(ao * 255.0), 0.0, 255.0),
            np.clip(np.rint(rough * 255.0), 0.0, 255.0),
            np.clip(np.rint(metallic * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    return orm


# ---------------------------------------------------------------------------
# Albedo-Derived Foliage PBR Packing & Cutout RGB Edge Dilation
# ---------------------------------------------------------------------------


def _dilate_nearest_2d(field: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    """Nearest-neighbor dilate a 2D float/uint8 field from valid_mask across invalid pixels."""
    if np.all(valid_mask) or not np.any(valid_mask):
        return field.copy()
    indices = ndimage.distance_transform_edt(~valid_mask, return_distances=False, return_indices=True)
    return field[indices[0], indices[1]]


def _dilate_cutout_transparent_rgb(arr: np.ndarray) -> Tuple[np.ndarray, bool]:
    """Nearest-neighbor dilate opaque foliage RGB strictly into alpha==0 pixels.

    Prevents bright canvas fringes when UE5 builds mipmaps for masked botanical
    cards while keeping 100% of alpha > 0 pixels and the entire alpha channel
    bit-for-bit intact.
    """
    if arr.ndim != 3 or arr.shape[2] != 4:
        return arr, False
    alpha = arr[..., 3]
    trans = alpha == 0
    opaque = alpha >= 128
    if not np.any(trans) or not np.any(opaque):
        return arr, False
    out = arr.copy()
    indices = ndimage.distance_transform_edt(~opaque, return_distances=False, return_indices=True)
    for ch in range(3):
        dilated = arr[..., ch][indices[0], indices[1]]
        out[..., ch] = np.where(trans, dilated, arr[..., ch])
    return out, True


def _dilate_transparent_rgb_if_blue_bleed(arr: np.ndarray) -> Tuple[np.ndarray, bool]:
    """Fix cobalt-blue alpha==0 chroma backgrounds via nearest-neighbor RGB edge dilation.

    Leaves 100% of pixels with alpha > 0 untouched and preserves warm-dilated
    sources untouched.
    """
    if arr.ndim != 3 or arr.shape[2] != 4:
        return arr, False
    trans = arr[..., 3] == 0
    if not np.any(trans):
        return arr, False
    trans_rgb = arr[trans, :3].astype(np.float32)
    mean_g = float(trans_rgb[:, 1].mean())
    mean_b = float(trans_rgb[:, 2].mean())
    if mean_b <= mean_g + 25.0:
        return arr, False
    return _dilate_cutout_transparent_rgb(arr)


def _derive_cutout_foliage_height(
    rgb: np.ndarray,
    alpha: np.ndarray,
    pillow_radius_px: float = 34.0,
    hi_sigma: float = 3.2,
    mid_sigma: float = 20.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Synthesize a crisp [0, 1] relief height map from an RGBA foliage cutout.

    Returns (height_for_normal, opaque_mask) where transparent pixels receive
    nearest-neighbor height dilation that fades gently to neutral 0.5 outside
    a 10px gutter so mipmaps never produce harsh silhouette rim halos.
    """
    opaque = alpha >= 0.5
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    if np.any(opaque):
        lo, hi = (float(v) for v in np.percentile(lum[opaque], (3.0, 97.0)))
    else:
        lo, hi = 0.0, 1.0
    lum_norm = np.clip((lum - lo) / max(hi - lo, 1e-4), 0.0, 1.0)

    # Dilate luminance before filtering so transparent margins never darken borders
    lum_dil = _dilate_nearest_2d(lum_norm, opaque)
    blur_hi = ndimage.gaussian_filter(lum_dil, sigma=hi_sigma, mode="nearest")
    blur_mid = ndimage.gaussian_filter(lum_dil, sigma=mid_sigma, mode="nearest")
    fine_detail = lum_dil - blur_hi
    pad_detail = blur_hi - blur_mid

    dist_in = ndimage.distance_transform_edt(opaque).astype(np.float32)
    pillow = np.sqrt(np.clip(dist_in / pillow_radius_px, 0.0, 1.0))
    pillow = ndimage.gaussian_filter(pillow, sigma=1.8, mode="nearest")

    h_raw = 0.30 * pillow + 0.42 * lum_dil + 1.05 * fine_detail + 0.55 * pad_detail
    if np.any(opaque):
        h_lo, h_hi = (float(v) for v in np.percentile(h_raw[opaque], (1.5, 98.5)))
        h_norm = np.clip((h_raw - h_lo) / max(h_hi - h_lo, 1e-4), 0.0, 1.0)
    else:
        h_norm = np.full_like(lum, 0.5)
    h_opaque = 0.08 + 0.88 * h_norm

    h_dil = _dilate_nearest_2d(h_opaque, opaque)
    dist_out = ndimage.distance_transform_edt(~opaque).astype(np.float32)
    # Keep full dilated relief across a 6px mip border, then fade smoothly to neutral 0.5
    fade = np.exp(-((np.maximum(dist_out - 6.0, 0.0) / 10.0) ** 2)).astype(np.float32)
    height = np.where(opaque, h_opaque, 0.5 + (h_dil - 0.5) * fade)
    return np.clip(height, 0.0, 1.0).astype(np.float32), opaque


def pack_pine_atlas_maps(
    rgba_u8: np.ndarray,
    spec: PbrMaterialSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """Derive crisp DirectX -Y _N and dielectric _ORM for T_Leaf_Pine_D."""
    rgb = rgba_u8[..., :3].astype(np.float32) / 255.0
    alpha = rgba_u8[..., 3].astype(np.float32) / 255.0

    height, opaque = _derive_cutout_foliage_height(
        rgb, alpha, pillow_radius_px=38.0, hi_sigma=3.0, mid_sigma=22.0
    )
    normal_rgb = height_to_directx_normal(height, spec.normal_strength, seamless=False)

    # Cavity AO & calibrated needle vs woody-twig roughness
    h_small = ndimage.gaussian_filter(height, sigma=2.5, mode="nearest")
    h_large = ndimage.gaussian_filter(height, sigma=16.0, mode="nearest")
    cav_fine = np.clip(h_small - height, 0.0, 1.0)
    cav_broad = np.clip(h_large - height, 0.0, 1.0)

    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    lo, hi = (float(v) for v in np.percentile(lum[opaque], (5.0, 95.0)))
    lum_norm = np.clip((lum - lo) / max(hi - lo, 1e-4), 0.0, 1.0)

    ao = 1.0 - spec.ao_strength * (2.5 * cav_fine + 1.8 * cav_broad + 0.34 * (1.0 - lum_norm))
    ao = np.clip(ao, spec.ao_min, 1.0)

    rough_t = np.clip(0.58 * (1.0 - height) + 0.42 * (1.0 - lum_norm), 0.0, 1.0)
    rough = spec.rough_min + (spec.rough_max - spec.rough_min) * rough_t

    # Warm brown woody pine branches inside boughs read slightly rougher than waxy needles
    woody = opaque & (rgb[..., 0] > rgb[..., 1] * 0.92) & (rgb[..., 0] > rgb[..., 2] * 1.15)
    woody_mask = ndimage.gaussian_filter(woody.astype(np.float32), sigma=1.2, mode="nearest")
    rough = rough * (1.0 - woody_mask) + np.clip(0.76 + 0.10 * rough_t, 0.74, 0.88) * woody_mask

    # Nearest-neighbor dilate AO and roughness into transparent pixels to prevent mip bleed
    ao_dil = _dilate_nearest_2d(ao.astype(np.float32), opaque)
    rough_dil = _dilate_nearest_2d(np.clip(rough, 0.04, 0.99).astype(np.float32), opaque)
    metallic = np.zeros_like(ao_dil, dtype=np.float32)

    orm_rgb = np.stack(
        [
            np.clip(np.rint(ao_dil * 255.0), 0.0, 255.0),
            np.clip(np.rint(rough_dil * 255.0), 0.0, 255.0),
            np.clip(np.rint(metallic * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    return normal_rgb, orm_rgb


def pack_bamboo_atlas_maps(
    rgba_u8: np.ndarray,
    spec: PbrMaterialSpec,
) -> Tuple[np.ndarray, np.ndarray]:
    """Derive crisp DirectX -Y _N and dielectric _ORM for T_Bamboo_CulmLeaf_D.

    Left strip U in [0.00, 0.25] (x < 512): seamless vertical culm with 6 buff-ivory
    nodal rings and fine vertical bamboo fiber striations.
    Right region U in [0.25, 1.00] (x >= 512): 3 dense lance-leaf cutout sprays.
    """
    h, w, _ = rgba_u8.shape
    culm_w = int(round(w * 0.25))
    rgb = rgba_u8[..., :3].astype(np.float32) / 255.0
    alpha = rgba_u8[..., 3].astype(np.float32) / 255.0

    # --- 1. Seamless vertical bamboo culm (x in [0, culm_w)) ---
    culm_rgb = rgb[:, :culm_w]
    culm_lum = 0.2126 * culm_rgb[..., 0] + 0.7152 * culm_rgb[..., 1] + 0.0722 * culm_rgb[..., 2]
    warm_node = np.clip((culm_rgb[..., 0] - culm_rgb[..., 1] * 0.78) * 3.8 + (culm_rgb[..., 2] - 0.18) * 1.4, 0.0, 1.0)
    node_band = ndimage.gaussian_filter(warm_node, sigma=(2.2, 6.0), mode="wrap")
    node_lo, node_hi = (float(v) for v in np.percentile(node_band, (55.0, 98.5)))
    node_ridge = np.clip((node_band - node_lo) / max(node_hi - node_lo, 1e-4), 0.0, 1.0) ** 1.35

    fiber_hi = culm_lum - ndimage.gaussian_filter(culm_lum, sigma=(10.0, 3.0), mode="wrap")
    cl_lo, cl_hi = (float(v) for v in np.percentile(culm_lum, (3.0, 97.0)))
    culm_lum_norm = np.clip((culm_lum - cl_lo) / max(cl_hi - cl_lo, 1e-4), 0.0, 1.0)
    culm_height = np.clip(0.28 * culm_lum_norm + 0.56 * node_ridge + 0.90 * fiber_hi + 0.12, 0.0, 1.0).astype(np.float32)
    culm_normal = height_to_directx_normal(culm_height, strength=3.0, seamless=True)

    c_small = ndimage.gaussian_filter(culm_height, sigma=3.0, mode="wrap")
    c_broad = ndimage.gaussian_filter(culm_height, sigma=14.0, mode="wrap")
    culm_cav = np.clip(c_small - culm_height, 0.0, 1.0) + 0.7 * np.clip(c_broad - culm_height, 0.0, 1.0)
    culm_ao = np.clip(1.0 - 0.55 * culm_cav - 0.14 * (1.0 - culm_lum_norm), 0.52, 1.0)
    culm_rough = np.clip(
        (0.34 + 0.12 * (1.0 - culm_lum_norm)) * (1.0 - node_ridge)
        + (0.60 + 0.14 * (1.0 - culm_lum_norm)) * node_ridge,
        0.30,
        0.78,
    )

    # --- 2. Dense lance-leaf sprays (x in [culm_w, w)) ---
    leaf_rgb = rgb[:, culm_w:]
    leaf_alpha = alpha[:, culm_w:]
    leaf_height, leaf_opaque = _derive_cutout_foliage_height(
        leaf_rgb, leaf_alpha, pillow_radius_px=26.0, hi_sigma=2.6, mid_sigma=18.0
    )
    leaf_normal = height_to_directx_normal(leaf_height, strength=spec.normal_strength, seamless=False)

    l_small = ndimage.gaussian_filter(leaf_height, sigma=2.2, mode="nearest")
    l_large = ndimage.gaussian_filter(leaf_height, sigma=14.0, mode="nearest")
    l_cav_f = np.clip(l_small - leaf_height, 0.0, 1.0)
    l_cav_b = np.clip(l_large - leaf_height, 0.0, 1.0)

    leaf_lum = 0.2126 * leaf_rgb[..., 0] + 0.7152 * leaf_rgb[..., 1] + 0.0722 * leaf_rgb[..., 2]
    llo, lhi = (float(v) for v in np.percentile(leaf_lum[leaf_opaque], (5.0, 95.0)))
    leaf_lum_norm = np.clip((leaf_lum - llo) / max(lhi - llo, 1e-4), 0.0, 1.0)

    leaf_ao = np.clip(
        1.0 - spec.ao_strength * (2.4 * l_cav_f + 1.7 * l_cav_b + 0.30 * (1.0 - leaf_lum_norm)),
        spec.ao_min,
        1.0,
    )
    leaf_rough_t = np.clip(0.55 * (1.0 - leaf_height) + 0.45 * (1.0 - leaf_lum_norm), 0.0, 1.0)
    leaf_rough = spec.rough_min + (spec.rough_max - spec.rough_min) * leaf_rough_t

    leaf_ao_dil = _dilate_nearest_2d(leaf_ao.astype(np.float32), leaf_opaque)
    leaf_rough_dil = _dilate_nearest_2d(np.clip(leaf_rough, 0.04, 0.99).astype(np.float32), leaf_opaque)

    # --- 3. Combine culm & leaf regions ---
    normal_rgb = np.concatenate([culm_normal, leaf_normal], axis=1)
    ao_full = np.concatenate([culm_ao, leaf_ao_dil], axis=1)
    rough_full = np.concatenate([culm_rough, leaf_rough_dil], axis=1)
    metallic_full = np.zeros((h, w), dtype=np.float32)

    orm_rgb = np.stack(
        [
            np.clip(np.rint(ao_full * 255.0), 0.0, 255.0),
            np.clip(np.rint(rough_full * 255.0), 0.0, 255.0),
            np.clip(np.rint(metallic_full * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    return normal_rgb, orm_rgb


def _validate_remediated_foliage_atlas(name: str, rgba_u8: np.ndarray) -> str:
    """Verify LINT-ART-04 fill density and warm dilated transparent RGB."""
    alpha = rgba_u8[..., 3]
    trans = alpha == 0
    if np.any(trans):
        trgb = rgba_u8[trans, :3].astype(np.float32)
        mean_r, mean_g, mean_b = float(trgb[:, 0].mean()), float(trgb[:, 1].mean()), float(trgb[:, 2].mean())
        if mean_g < 25.0 or mean_b > mean_g:
            raise ValueError(
                f"{name}_D.png: transparent RGB ({mean_r:.1f},{mean_g:.1f},{mean_b:.1f}) "
                "shows dark or blue-fringe bleed; warm green dilation required."
            )
    opaque = alpha > 128
    h, w = opaque.shape
    if name == "T_Leaf_Pine":
        quads = {
            "TL": float(opaque[: h // 2, : w // 2].mean() * 100.0),
            "TR": float(opaque[: h // 2, w // 2 :].mean() * 100.0),
            "BL": float(opaque[h // 2 :, : w // 2].mean() * 100.0),
            "BR": float(opaque[h // 2 :, w // 2 :].mean() * 100.0),
        }
        min_q = min(quads.values())
        if min_q < 55.0:
            raise ValueError(f"T_Leaf_Pine_D.png: quadrant opaque fill {quads} below 55% minimum.")
        return f"fill TL={quads['TL']:.1f}% TR={quads['TR']:.1f}% BL={quads['BL']:.1f}% BR={quads['BR']:.1f}%"
    if name == "T_Bamboo_CulmLeaf":
        culm_w = int(round(w * 0.25))
        culm_fill = float(opaque[:, :culm_w].mean() * 100.0)
        if culm_fill < 99.5:
            raise ValueError(f"T_Bamboo_CulmLeaf_D.png: culm strip fill {culm_fill:.1f}% < 99.5%.")
        s1 = float(opaque[: int(h * 0.34), culm_w:].mean() * 100.0)
        s2 = float(opaque[int(h * 0.34) : int(h * 0.67), culm_w:].mean() * 100.0)
        s3 = float(opaque[int(h * 0.67) :, culm_w:].mean() * 100.0)
        if min(s1, s2, s3) < 50.0:
            raise ValueError(
                f"T_Bamboo_CulmLeaf_D.png: spray opaque fill S1={s1:.1f}% S2={s2:.1f}% S3={s3:.1f}% below 50%."
            )
        return f"culm={culm_fill:.1f}% sprays S1={s1:.1f}% S2={s2:.1f}% S3={s3:.1f}%"
    return "ok"


# ---------------------------------------------------------------------------
# Deterministic Periodic Procedural Noise Helpers
# ---------------------------------------------------------------------------


def _periodic_value_noise(
    shape: Tuple[int, int],
    grid_y: int,
    grid_x: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Bilinear-quintic periodic 2D value noise tiled seamlessly over shape."""
    h, w = shape
    grid = rng.random((grid_y, grid_x), dtype=np.float32)

    y_coords = np.linspace(0.0, float(grid_y), h, endpoint=False, dtype=np.float32)
    x_coords = np.linspace(0.0, float(grid_x), w, endpoint=False, dtype=np.float32)

    y0 = np.floor(y_coords).astype(np.int32) % grid_y
    x0 = np.floor(x_coords).astype(np.int32) % grid_x
    y1 = (y0 + 1) % grid_y
    x1 = (x0 + 1) % grid_x

    ty = y_coords - np.floor(y_coords)
    tx = x_coords - np.floor(x_coords)
    # Quintic smoothstep for C2 continuity across tile boundaries
    sy = (ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0))[:, None]
    sx = (tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0))[None, :]

    c00 = grid[y0[:, None], x0[None, :]]
    c10 = grid[y0[:, None], x1[None, :]]
    c01 = grid[y1[:, None], x0[None, :]]
    c11 = grid[y1[:, None], x1[None, :]]

    top = c00 + (c10 - c00) * sx
    bot = c01 + (c11 - c01) * sx
    return top + (bot - top) * sy


def _periodic_fbm(
    shape: Tuple[int, int],
    base_freq: Tuple[int, int],
    octaves: int,
    persistence: float,
    seed: int,
) -> np.ndarray:
    """Multi-octave periodic fBm normalized to [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros(shape, dtype=np.float32)
    amp = 1.0
    amp_sum = 0.0
    fy, fx = base_freq
    for _ in range(octaves):
        acc += amp * _periodic_value_noise(shape, fy, fx, rng)
        amp_sum += amp
        amp *= persistence
        fy *= 2
        fx *= 2
    acc /= max(amp_sum, 1e-6)
    lo, hi = float(acc.min()), float(acc.max())
    if hi > lo + 1e-6:
        acc = (acc - lo) / (hi - lo)
    return acc


def _periodic_worley_nearest(
    shape: Tuple[int, int],
    cells: int,
    pts_y: np.ndarray,
    pts_x: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute periodic 3x3 Worley nearest-feature squared distance and cell indices."""
    h, w = shape
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)
    cell_y = np.floor(yy * cells).astype(np.int32) % cells
    cell_x = np.floor(xx * cells).astype(np.int32) % cells

    min_d2 = np.full(shape, 10.0, dtype=np.float32)
    best_ny = np.zeros(shape, dtype=np.int32)
    best_nx = np.zeros(shape, dtype=np.int32)

    for dy in (-1, 0, 1):
        ny = (cell_y + dy) % cells
        for dx in (-1, 0, 1):
            nx = (cell_x + dx) % cells
            py = pts_y[ny[:, None], nx[None, :]]
            px = pts_x[ny[:, None], nx[None, :]]
            diff_y = np.abs(yy[:, None] - py)
            diff_x = np.abs(xx[None, :] - px)
            diff_y = np.minimum(diff_y, 1.0 - diff_y)
            diff_x = np.minimum(diff_x, 1.0 - diff_x)
            d2 = (diff_y * cells) ** 2 + (diff_x * cells) ** 2
            closer = d2 < min_d2
            min_d2 = np.where(closer, d2, min_d2)
            best_ny = np.where(closer, ny[:, None], best_ny)
            best_nx = np.where(closer, nx[None, :], best_nx)

    return min_d2, best_ny, best_nx


def _periodic_worley(
    shape: Tuple[int, int],
    cells: int,
    seed: int,
) -> np.ndarray:
    """Inverted periodic Worley (billow) field normalized to [0, 1]."""
    rng = np.random.default_rng(seed)
    pts_y = (np.arange(cells, dtype=np.float32)[:, None] + rng.random((cells, cells), dtype=np.float32)) / cells
    pts_x = (np.arange(cells, dtype=np.float32)[None, :] + rng.random((cells, cells), dtype=np.float32)) / cells

    min_d2, _, _ = _periodic_worley_nearest(shape, cells, pts_y, pts_x)

    dist = np.sqrt(min_d2)
    billow = np.clip(1.0 - dist / 1.15, 0.0, 1.0)
    lo, hi = float(billow.min()), float(billow.max())
    if hi > lo + 1e-6:
        billow = (billow - lo) / (hi - lo)
    return billow


def _warp_sample_periodic(field: np.ndarray, ux: np.ndarray, uy: np.ndarray) -> np.ndarray:
    """Bilinear periodic lookup for smooth, artifact-free domain warping."""
    h, w = field.shape
    fx = (ux % 1.0) * w
    fy = (uy % 1.0) * h
    x0 = np.floor(fx).astype(np.int32) % w
    y0 = np.floor(fy).astype(np.int32) % h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)
    c00 = field[y0, x0]
    c10 = field[y0, x1]
    c01 = field[y1, x0]
    c11 = field[y1, x1]
    return (c00 * (1.0 - tx) + c10 * tx) * (1.0 - ty) + (c01 * (1.0 - tx) + c11 * tx) * ty


def _normalize_01(arr: np.ndarray, p_lo: float = 0.5, p_hi: float = 99.5) -> np.ndarray:
    """Robustly stretch a float32 field to [0, 1] for full dynamic range."""
    lo, hi = (float(v) for v in np.percentile(arr, (p_lo, p_hi)))
    if hi <= lo + 1e-6:
        return np.full_like(arr, 0.5, dtype=np.float32)
    return np.clip((arr - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)


# ---------------------------------------------------------------------------
# Procedural Texture Generators (ART-008, ART-009, ART-010, ART-019)
# ---------------------------------------------------------------------------


def generate_sky_cloud_noise(dst_path: Path) -> None:
    """ART-008: 1024x1024 8-bit RGBA seamless linear cloud noise."""
    shape = (1024, 1024)
    macro_fbm = _periodic_fbm(shape, (4, 4), octaves=5, persistence=0.52, seed=80101)
    worley_med = _periodic_worley(shape, cells=8, seed=80102)
    worley_fine = _periodic_worley(shape, cells=16, seed=80103)
    detail_fbm = _periodic_fbm(shape, (16, 16), octaves=4, persistence=0.55, seed=80104)

    # R: broad billowy cumulus macro coverage
    r = np.clip(0.58 * macro_fbm + 0.42 * worley_med, 0.0, 1.0)
    # G: medium-scale cellular billow erosion
    g = np.clip(0.65 * worley_med + 0.35 * worley_fine, 0.0, 1.0)
    # B: high-frequency wispy edge erosion
    b = np.clip(0.55 * detail_fbm + 0.45 * worley_fine, 0.0, 1.0)
    # A: cloud density/height variation (explicit alpha variation for Masks sampling)
    a = np.clip(0.08 + 0.88 * (0.65 * macro_fbm + 0.35 * detail_fbm), 0.0, 1.0)

    rgba = np.stack(
        [
            np.rint(r * 255.0),
            np.rint(g * 255.0),
            np.rint(b * 255.0),
            np.rint(a * 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgba, dst_path, mode="RGBA")


def generate_ridge_cloud_ribbon(dst_path: Path) -> None:
    """ART-008: 1024x512 8-bit RGBA seamless left-right alpine ridge cloud-bank ribbon.

    Calibrated to DEC-055 Family 3 Option B (Crisp High-Altitude Alpine Clarity):
    clean white sunlit mountain-saddle cloud billows with soft cool-pearl underside
    shading, airy horizontal shan-shui breaks so distant peaks show through, exact
    horizontal periodicity (X Wrap), and smooth alpha fade to 0 on top/bottom edges
    (Y Clamp) so SM_RidgeCloudBank_01 never displays hard edge cuts.
    """
    h, w = 512, 1024
    shape = (h, w)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    # Periodic horizontal domain warp (exact LR wrap continuity)
    warp_x = _periodic_fbm(shape, (2, 4), octaves=4, persistence=0.52, seed=80801) - 0.5
    warp_y = _periodic_fbm(shape, (2, 4), octaves=4, persistence=0.52, seed=80802) - 0.5

    # Stratified alpine cloud billows + wispy fine edges
    strata_macro = _periodic_fbm(shape, (4, 3), octaves=5, persistence=0.54, seed=80803)
    strata_wisp = _periodic_fbm(shape, (12, 6), octaves=4, persistence=0.55, seed=80804)
    billow_cells = _periodic_worley(shape, cells=8, seed=80805)

    ux = xx + 0.075 * warp_x
    uy = yy + 0.055 * warp_y
    warped_macro = _warp_sample_periodic(strata_macro, ux, uy)
    warped_wisp = _warp_sample_periodic(strata_wisp, xx + 0.04 * warp_y, yy - 0.03 * warp_x)

    # Periodic 1D crest profile along X so cloud-bank height rises & dips organically
    theta = 2.0 * math.pi * xx
    bank_mod = (
        0.52
        + 0.22 * np.sin(theta * 2.0 + 0.4)
        + 0.16 * np.sin(theta * 3.0 + 2.1)
        + 0.10 * np.cos(theta * 5.0 - 0.8)
    )
    # Soft vertical band peaking around y=0.52, modulated by bank_mod & billowing tops
    y_center = 0.54 - 0.10 * (bank_mod - 0.5)
    y_top_width = 0.24 + 0.12 * bank_mod + 0.08 * (billow_cells - 0.5)
    y_bot_width = 0.22 + 0.07 * warped_macro
    dy = yy - y_center
    vert_env = np.where(
        dy < 0.0,
        np.exp(-((dy / np.maximum(y_top_width, 0.10)) ** 2) * 2.2),
        np.exp(-((dy / np.maximum(y_bot_width, 0.10)) ** 2) * 2.5),
    )

    # Hard smooth fade to strict 0 at top & bottom borders (Y Clamp safe margin)
    top_fade = np.clip((yy - 0.06) / 0.14, 0.0, 1.0)
    bot_fade = np.clip((0.94 - yy) / 0.14, 0.0, 1.0)
    top_fade = top_fade * top_fade * (3.0 - 2.0 * top_fade)
    bot_fade = bot_fade * bot_fade * (3.0 - 2.0 * bot_fade)

    cloud_density = (
        0.48 * warped_macro
        + 0.28 * billow_cells
        + 0.24 * warped_wisp
    )
    cloud_density = _normalize_01(cloud_density, 2.0, 98.0)

    # Carve airy mountain-peak breaks while keeping dense billowy alpine cloud cores
    raw_alpha = vert_env * top_fade * bot_fade * (0.20 + 0.80 * bank_mod) * (0.35 + 0.85 * cloud_density)
    alpha = np.clip((raw_alpha - 0.10) / 0.72, 0.0, 1.0)
    alpha = alpha * alpha * (3.0 - 2.0 * alpha) * 0.92
    alpha[:20, :] = 0.0
    alpha[-20:, :] = 0.0
    alpha = np.where(alpha < 0.006, 0.0, alpha)

    # Clean alpine sunlit white crown -> soft cool silver-pearl underside (DEC-055 Option B)
    sunlit_t = np.clip(1.0 - (yy - 0.18) / 0.68, 0.0, 1.0) * 0.65 + 0.35 * billow_cells
    sunlit_t = np.clip(sunlit_t, 0.0, 1.0)
    r = 228.0 + 27.0 * sunlit_t
    g = 235.0 + 20.0 * sunlit_t
    b = 244.0 + 11.0 * sunlit_t

    rgba = np.stack(
        [
            np.clip(np.rint(r), 0.0, 255.0),
            np.clip(np.rint(g), 0.0, 255.0),
            np.clip(np.rint(b), 0.0, 255.0),
            np.clip(np.rint(alpha * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgba, dst_path, mode="RGBA")


def generate_snow_breakup_map(dst_path: Path) -> None:
    """ART-010: 1024x1024 8-bit RGB seamless weather/snow micro-drift mask.

    Channels (linear, sRGB off, Masks compression):
      - R: Macro snow accumulation breakup (domain-warped organic multi-octave noise,
           full dynamic range for natural slope/patch snow transitions).
      - G: Wet surface roughness breakup variation for Rain surface sheen.
      - B: Crisp snow micro-drift relief height field (mathematically periodic
           multi-scale wind-sculpted sastrugi snow ripples + fine crystalline crust).
    """
    shape = (1024, 1024)
    h, w = shape
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    warp_x = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=101201) - 0.5
    warp_y = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=101202) - 0.5

    # --- R: Macro snow accumulation breakup ---
    snow_macro = _periodic_fbm(shape, (4, 6), octaves=5, persistence=0.54, seed=101203)
    snow_med = _periodic_fbm(shape, (8, 12), octaves=4, persistence=0.55, seed=101204)
    snow_worley = _periodic_worley(shape, cells=8, seed=101205)
    wy_idx = np.rint((yy + 0.055 * warp_y) * h).astype(np.int32) % h
    wx_idx = np.rint((xx + 0.055 * warp_x) * w).astype(np.int32) % w
    snow_warped = snow_macro[wy_idx, wx_idx]
    r_raw = 0.52 * snow_warped + 0.24 * snow_med + 0.24 * snow_worley
    r = 0.02 + 0.96 * _normalize_01(r_raw, 0.5, 99.5)

    # --- G: Wet variation for Rain surface sheen ---
    puddle_fbm = _periodic_fbm(shape, (4, 4), octaves=5, persistence=0.50, seed=101206)
    puddle_cells = 1.0 - _periodic_worley(shape, cells=7, seed=101207)
    puddle_detail = _periodic_fbm(shape, (12, 12), octaves=3, persistence=0.50, seed=101208)
    g_raw = 0.56 * puddle_fbm[wy_idx, wx_idx] + 0.30 * puddle_cells + 0.14 * puddle_detail
    g_norm = _normalize_01(g_raw, 1.0, 99.0)
    g_curved = g_norm * g_norm * (3.0 - 2.0 * g_norm)
    g = 0.03 + 0.94 * (0.65 * g_curved + 0.35 * g_norm)

    # --- B: Crisp organic wind-sculpted snow micro-drift relief height field ---
    dw_x1 = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=101209) - 0.5
    dw_y1 = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=101210) - 0.5
    dw_x2 = _periodic_fbm(shape, (6, 6), octaves=3, persistence=0.50, seed=101211) - 0.5
    dw_y2 = _periodic_fbm(shape, (6, 6), octaves=3, persistence=0.50, seed=101212) - 0.5

    sastrugi_base = _periodic_fbm(shape, (5, 13), octaves=5, persistence=0.54, seed=101213)
    ux1 = xx + 0.14 * dw_x1 + 0.045 * dw_x2
    uy1 = yy + 0.12 * dw_y1 + 0.040 * dw_y2
    drift_primary = _warp_sample_periodic(sastrugi_base, ux1, uy1)
    ridge_primary = (1.0 - np.abs(2.0 * drift_primary - 1.0)) ** 1.35

    ripple_base = _periodic_fbm(shape, (10, 24), octaves=4, persistence=0.52, seed=101214)
    ux2 = xx + 0.09 * dw_y1 - 0.05 * dw_x2
    uy2 = yy - 0.09 * dw_x1 + 0.05 * dw_y2
    drift_secondary = _warp_sample_periodic(ripple_base, ux2, uy2)
    ridge_secondary = (1.0 - np.abs(2.0 * drift_secondary - 1.0)) ** 1.25

    bank_pillow = _periodic_fbm(shape, (4, 6), octaves=4, persistence=0.52, seed=101215)
    crust_fine = _periodic_fbm(shape, (28, 28), octaves=4, persistence=0.55, seed=101216)

    b_raw = (
        0.38 * ridge_primary
        + 0.24 * drift_primary
        + 0.20 * ridge_secondary
        + 0.10 * bank_pillow
        + 0.14 * crust_fine
    )
    b = 0.01 + 0.98 * _normalize_01(b_raw, 0.4, 99.6)

    rgb = np.stack(
        [
            np.clip(np.rint(r * 255.0), 0.0, 255.0),
            np.clip(np.rint(g * 255.0), 0.0, 255.0),
            np.clip(np.rint(b * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgb, dst_path, mode="RGB")


def generate_puddle_noise_map(dst_path: Path) -> None:
    """ART-010: 1024x1024 8-bit RGB seamless dynamic rain-puddle mask.

    Channels (linear, sRGB off, Masks compression, 4-way seamless):
      - R: Organic macro puddle depression/pooling mask consumed by
           MF_MurimWeatherSurface (T_HomeValley_Mask_Puddle * T_Weather_PuddleNoise_ORM.R)
           so shallow reflective rain puddles form in natural concave basins and
           shrink smoothly inward during post-rain drying (EC-18, AC-034).
      - G: Damp capillary margin & wet-runoff sheen breakup around puddles/earth.
      - B: Fine secondary micro-puddle & gravel-pocket catchment variation.
    """
    shape = (1024, 1024)
    h, w = shape
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    warp_x = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=102101) - 0.5
    warp_y = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=102102) - 0.5

    # R: Domain-warped organic concave puddle pools
    macro_fbm = _periodic_fbm(shape, (4, 4), octaves=5, persistence=0.50, seed=102103)
    basin_worley = _periodic_worley(shape, cells=6, seed=102104)
    med_fbm = _periodic_fbm(shape, (9, 9), octaves=4, persistence=0.52, seed=102105)

    ux = xx + 0.085 * warp_x
    uy = yy + 0.085 * warp_y
    warped_macro = _warp_sample_periodic(macro_fbm, ux, uy)
    warped_basin = _warp_sample_periodic(basin_worley, xx + 0.06 * warp_y, yy - 0.06 * warp_x)

    r_raw = 0.46 * warped_macro + 0.36 * warped_basin + 0.18 * med_fbm
    r_norm = _normalize_01(r_raw, 1.0, 99.0)
    # Gentle S-curve gives crisp organic shoreline contours while keeping smooth drying gradients
    r_smooth = r_norm * r_norm * (3.0 - 2.0 * r_norm)
    r = 0.02 + 0.96 * (0.55 * r_smooth + 0.45 * r_norm)

    # G: Capillary damp rim & wet-runoff sheen variation
    runoff_fbm = _periodic_fbm(shape, (6, 10), octaves=5, persistence=0.54, seed=102106)
    runoff_warped = _warp_sample_periodic(runoff_fbm, xx + 0.07 * warp_x, yy + 0.09 * warp_y)
    damp_fine = _periodic_fbm(shape, (16, 16), octaves=3, persistence=0.52, seed=102107)
    g_raw = 0.68 * runoff_warped + 0.32 * damp_fine
    g = 0.04 + 0.92 * _normalize_01(g_raw, 1.0, 99.0)

    # B: Secondary micro-puddle / gravel-pocket breakup
    micro_worley = _periodic_worley(shape, cells=14, seed=102108)
    micro_fbm = _periodic_fbm(shape, (18, 18), octaves=4, persistence=0.55, seed=102109)
    b_raw = 0.52 * micro_worley + 0.48 * micro_fbm
    b = 0.04 + 0.92 * _normalize_01(b_raw, 1.0, 99.0)

    rgb = np.stack(
        [
            np.clip(np.rint(r * 255.0), 0.0, 255.0),
            np.clip(np.rint(g * 255.0), 0.0, 255.0),
            np.clip(np.rint(b * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgb, dst_path, mode="RGB")


def generate_snow_sparkle_normal(dst_path: Path) -> None:
    """ART-010: 512x512 8-bit RGB 4-way seamless DirectX (-Y) snow micro-sparkle normal map.

    Synthesizes periodic crystalline snow-grain micro-facets so MF_MurimWeatherSurface
    can modulate crisp sunlit Winter snow with subtle view- and sun-dependent
    sparkle glints (DEC-055 Family 3 Option B, AC-034) with zero tiling seams and
    strict tangent-space unit-length normals (mean B >> 180).
    """
    h, w = 512, 512
    shape = (h, w)
    cells = 80  # ~6.4 px mean periodic ice-crystal facet scale (clean wrap & crisp glints)
    rng = np.random.default_rng(103301)

    pts_y = (np.arange(cells, dtype=np.float32)[:, None] + rng.random((cells, cells), dtype=np.float32)) / cells
    pts_x = (np.arange(cells, dtype=np.float32)[None, :] + rng.random((cells, cells), dtype=np.float32)) / cells

    # Per-crystal-facet random orientation: most facets gently tilted (8-24 deg),
    # ~20% sparse crystalline glint facets tilted sharply (30-50 deg) across 360 deg azimuth
    az = rng.uniform(0.0, 2.0 * math.pi, size=(cells, cells)).astype(np.float32)
    is_glint = rng.random((cells, cells)) < 0.20
    tilt_deg = np.where(
        is_glint,
        rng.uniform(30.0, 50.0, size=(cells, cells)),
        rng.uniform(6.0, 22.0, size=(cells, cells)),
    ).astype(np.float32)
    tilt_rad = np.deg2rad(tilt_deg)
    facet_nx_grid = np.sin(tilt_rad) * np.cos(az)
    facet_ny_grid = -np.sin(tilt_rad) * np.sin(az)  # DirectX -Y orientation
    facet_nz_grid = np.cos(tilt_rad)

    _, best_ny, best_nx = _periodic_worley_nearest(shape, cells, pts_y, pts_x)

    nx_f = facet_nx_grid[best_ny, best_nx]
    ny_f = facet_ny_grid[best_ny, best_nx]
    nz_f = facet_nz_grid[best_ny, best_nx]

    # Blend subtle fine crystalline snow-grain height derivative so facets sit in natural snow crust
    grain_h = _periodic_fbm(shape, (32, 32), octaves=3, persistence=0.55, seed=103302)
    gx = ndimage.convolve(grain_h, SOBEL_X, mode="wrap")
    gy = ndimage.convolve(grain_h, SOBEL_Y, mode="wrap")
    nx_mix = 0.84 * nx_f + 0.16 * (-gx * 3.5)
    ny_mix = 0.84 * ny_f + 0.16 * (-gy * 3.5)
    nz_mix = np.maximum(0.84 * nz_f + 0.16, 0.35)

    # Slight periodic smoothing (0.65 px) eliminates pixel aliasing & ensures tight LR/TB seam continuity
    nx_mix = ndimage.gaussian_filter(nx_mix, sigma=0.65, mode="wrap")
    ny_mix = ndimage.gaussian_filter(ny_mix, sigma=0.65, mode="wrap")
    nz_mix = ndimage.gaussian_filter(nz_mix, sigma=0.65, mode="wrap")

    inv_len = 1.0 / np.sqrt(nx_mix * nx_mix + ny_mix * ny_mix + nz_mix * nz_mix + 1e-12)
    nx_u = nx_mix * inv_len
    ny_u = ny_mix * inv_len
    nz_u = nz_mix * inv_len

    normal_rgb = np.stack(
        [
            np.clip(np.rint((nx_u * 0.5 + 0.5) * 255.0), 0.0, 255.0),
            np.clip(np.rint((ny_u * 0.5 + 0.5) * 255.0), 0.0, 255.0),
            np.clip(np.rint((nz_u * 0.5 + 0.5) * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(normal_rgb, dst_path, mode="RGB")


def generate_rain_streak(dst_path: Path) -> None:
    """ART-009: 256x512 8-bit RGBA rain streak sprite (strictly transparent outer border)."""
    w, h = 256, 512
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]

    # Tapered droplet streak: narrow at top tail (y~0.12), fuller near bottom head (y~0.82)
    y_norm = np.clip((yy - 0.08) / 0.82, 0.0, 1.0)
    half_width = 0.045 + 0.095 * (y_norm ** 1.35)
    tip_taper = np.clip((0.92 - yy) / 0.10, 0.0, 1.0)
    half_width = np.maximum(half_width * np.sqrt(tip_taper + 1e-4), 1e-3)

    x_profile = np.exp(-((xx / half_width) ** 2) * 2.4)
    y_fade_top = np.clip((yy - 0.06) / 0.30, 0.0, 1.0) ** 1.6
    y_fade_bot = np.clip((0.93 - yy) / 0.11, 0.0, 1.0) ** 1.3
    alpha = x_profile * y_fade_top * y_fade_bot

    core = np.exp(-((xx / 0.065) ** 2 + ((yy - 0.78) / 0.14) ** 2))
    alpha = np.clip(alpha * 0.85 + core * 0.35, 0.0, 1.0)

    # Guarantee strict 0 alpha on outer 12px border
    alpha[:12, :] = 0.0
    alpha[-12:, :] = 0.0
    alpha[:, :12] = 0.0
    alpha[:, -12:] = 0.0
    alpha = np.where(alpha < 0.008, 0.0, alpha)

    # Crisp cool silver-white alpine rain tint (DEC-055 Family 3 Option B)
    r = np.clip(222.0 + 33.0 * core, 0.0, 255.0)
    g = np.clip(232.0 + 23.0 * core, 0.0, 255.0)
    b = np.clip(242.0 + 13.0 * core, 0.0, 255.0)
    _save_rgba_channels(r, g, b, alpha, dst_path)


def generate_snowflake(dst_path: Path) -> None:
    """ART-009: 256x256 8-bit RGBA crisp crystalline snowflake sprite."""
    w, h = 256, 256
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]

    r = np.sqrt(xx * xx + yy * yy)
    theta = np.arctan2(yy, xx)

    core = np.exp(-((r / 0.34) ** 2))
    six_fold = 0.5 + 0.5 * np.cos(6.0 * theta)
    arms = np.exp(-((r / 0.62) ** 2)) * (six_fold ** 4.0) * 0.55
    twigs = np.exp(-(((r - 0.38) / 0.14) ** 2)) * ((0.5 + 0.5 * np.cos(12.0 * theta)) ** 3.0) * 0.28

    radial_cut = np.clip((0.86 - r) / 0.22, 0.0, 1.0)
    radial_cut = radial_cut * radial_cut * (3.0 - 2.0 * radial_cut)

    alpha = np.clip((core + arms + twigs) * radial_cut, 0.0, 1.0)
    alpha = np.where(alpha < 0.008, 0.0, alpha)

    # Crisp pure alpine white Winter snow color (DEC-055 Family 3 Option B)
    cr = np.clip(242.0 + 13.0 * core, 0.0, 255.0)
    cg = np.clip(246.0 + 9.0 * core, 0.0, 255.0)
    cb = np.clip(252.0 + 3.0 * core, 0.0, 255.0)
    _save_rgba_channels(cr, cg, cb, alpha, dst_path)


def generate_water_ripple_normal(dst_path: Path) -> None:
    """ART-002 / ART-009: 512x512 8-bit RGB DirectX (-Y) rain splash ripple normal map.

    Generates 4 crisp concentric circular capillary wave rings fading smoothly to
    exact neutral (128, 128, 255) across the outer border so SingleLayerWater and
    rain puddles can tile/stagger multi-scale splashes with zero square seams.
    """
    w, h = 512, 512
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r = np.sqrt(xx * xx + yy * yy)

    edge_t = np.clip((0.86 - r) / 0.24, 0.0, 1.0)
    edge_mask = edge_t * edge_t * edge_t * (edge_t * (edge_t * 6.0 - 15.0) + 10.0)

    envelope = np.exp(-((r / 0.56) ** 2.1))
    phase = 2.0 * math.pi * (4.4 * r + 0.75 * r * r)
    wave = (np.cos(phase) - 0.18 * np.cos(2.0 * phase)) * envelope * edge_mask

    height = np.clip(0.5 + 0.42 * wave, 0.0, 1.0).astype(np.float32)
    height = np.where(r >= 0.86, 0.5, height)

    normal_rgb = height_to_directx_normal(height, strength=22.0, seamless=False)
    normal_rgb[:16, :, :] = (128, 128, 255)
    normal_rgb[-16:, :, :] = (128, 128, 255)
    normal_rgb[:, :16, :] = (128, 128, 255)
    normal_rgb[:, -16:, :] = (128, 128, 255)
    _save_png(normal_rgb, dst_path, mode="RGB")


def generate_shanshui_lut(output_path: Path) -> None:
    """ART-008: Retained 45a5062 deterministic UE5 256x16 Color Grading LUT.

    Applies restrained warm-gold highlight lift, cool celadon-slate shadow split,
    and gentle S-curve film contrast compatible with ACES tonemapping.
    """
    n = 16
    lut = np.zeros((n, n * n, 3), dtype=np.float32)
    for b_i in range(n):
        b = b_i / float(n - 1)
        for g_i in range(n):
            g = g_i / float(n - 1)
            for r_i in range(n):
                r = r_i / float(n - 1)
                lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
                sh_w = max(0.0, 1.0 - lum * 2.1) ** 1.6
                hi_w = max(0.0, (lum - 0.42) / 0.58) ** 1.4
                sc = lambda c: c + 0.045 * math.sin(c * 2.0 * math.pi - math.pi)
                rr = sc(r) + 0.028 * hi_w - 0.016 * sh_w
                gg = sc(g) + 0.012 * hi_w + 0.004 * sh_w
                bb = sc(b) - 0.018 * hi_w + 0.030 * sh_w
                lut[g_i, b_i * n + r_i, 0] = rr
                lut[g_i, b_i * n + r_i, 1] = gg
                lut[g_i, b_i * n + r_i, 2] = bb
    rgb_u8 = np.clip(np.rint(lut * 255.0), 0.0, 255.0).astype(np.uint8)
    _save_png(rgb_u8, output_path, mode="RGB")


def generate_sunlit_mote(dst_path: Path) -> None:
    """ART-019: 128x128 8-bit RGBA delicate golden-ivory sunlit canopy mote sprite.

    Calibrated to DEC-055 Family 4 Option A (Whisper-Subtle Wuxia Atmosphere):
    soft luminous golden-ivory pinpoint dust/pollen mote with airy corona and
    strict alpha==0 outer border so Clear canopy shafts never clip harshly.
    """
    sz = 128
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    nx = (xx / float(sz - 1)) * 2.0 - 1.0
    ny = (yy / float(sz - 1)) * 2.0 - 1.0
    rad = np.sqrt(nx * nx + ny * ny)

    # Pinpoint luminous pollen core + soft airy golden-ivory bokeh halo
    core = np.exp(-((rad / 0.19) ** 2.2))
    halo = 0.42 * np.exp(-((rad / 0.48) ** 2.0))
    edge_t = np.clip((0.86 - rad) / 0.24, 0.0, 1.0)
    edge_fade = edge_t * edge_t * (3.0 - 2.0 * edge_t)

    alpha = np.clip((core * 0.92 + halo) * edge_fade, 0.0, 1.0)
    alpha[:8, :] = 0.0
    alpha[-8:, :] = 0.0
    alpha[:, :8] = 0.0
    alpha[:, -8:] = 0.0
    alpha = np.where(alpha < 0.006, 0.0, alpha)

    # Clean golden-ivory RGB everywhere (core #FFFBF0 -> halo #F4DDA8; zero dark rim)
    r = np.clip(244.0 + 11.0 * core, 0.0, 255.0)
    g = np.clip(221.0 + 30.0 * core, 0.0, 255.0)
    b = np.clip(168.0 + 72.0 * core, 0.0, 255.0)
    _save_rgba_channels(r, g, b, alpha, dst_path)


def generate_firefly_glow(dst_path: Path) -> None:
    """ART-019: Retained 45a5062 128x128 8-bit RGBA warm honey-amber firefly glow sprite."""
    sz = 128
    yy_f, xx_f = np.mgrid[0:sz, 0:sz].astype(np.float32)
    rad = np.sqrt(((xx_f / (sz - 1)) * 2.0 - 1.0) ** 2 + ((yy_f / (sz - 1)) * 2.0 - 1.0) ** 2)
    core = np.exp(-((rad / 0.16) ** 2))
    halo = 0.45 * np.exp(-((rad / 0.46) ** 2))
    edge_fade = np.clip((0.96 - rad) / 0.20, 0.0, 1.0)
    alpha_f = np.clip((core + halo) * edge_fade, 0.0, 1.0)
    firefly_rgba = np.zeros((sz, sz, 4), dtype=np.uint8)
    firefly_rgba[..., 0] = np.clip(np.rint((0.96 + 0.04 * core) * 255.0), 0, 255).astype(np.uint8)
    firefly_rgba[..., 1] = np.clip(np.rint((0.76 + 0.20 * core) * 255.0), 0, 255).astype(np.uint8)
    firefly_rgba[..., 2] = np.clip(np.rint((0.28 + 0.44 * core) * 255.0), 0, 255).astype(np.uint8)
    firefly_rgba[..., 3] = np.clip(np.rint(alpha_f * 255.0), 0, 255).astype(np.uint8)
    _save_png(firefly_rgba, dst_path, mode="RGBA")


# ---------------------------------------------------------------------------
# Validation & I/O Helpers
# ---------------------------------------------------------------------------


def _save_png(arr: np.ndarray, dst_path: Path, mode: str) -> None:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.fromarray(arr, mode=mode)
    img.save(dst_path, format="PNG", optimize=False, compress_level=6)


def _save_rgba_channels(
    r: np.ndarray,
    g: np.ndarray,
    b: np.ndarray,
    alpha: np.ndarray,
    dst_path: Path,
) -> None:
    """Stack float RGB [0..255] + alpha [0..1] channels into uint8 RGBA and write PNG."""
    rgba = np.stack(
        [
            np.rint(r),
            np.rint(g),
            np.rint(b),
            np.rint(alpha * 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgba, dst_path, mode="RGBA")


GROUND_HEIGHT_MIN_SPAN = 16
GROUND_HEIGHT_MIN_STD = 5.0


def _edge_seam_diff(arr: np.ndarray) -> Tuple[float, float]:
    """Return (left_right_mean_abs_diff, top_bottom_mean_abs_diff) across RGB or 2D scalar channels."""
    data = arr[..., :3] if arr.ndim == 3 else arr
    lr = float(np.mean(np.abs(data[:, 0].astype(np.float32) - data[:, -1].astype(np.float32))))
    tb = float(np.mean(np.abs(data[0, :].astype(np.float32) - data[-1, :].astype(np.float32))))
    return lr, tb


def _validate_normal_map(arr: np.ndarray, rel_path: str) -> float:
    b_mean = float(np.mean(arr[..., 2]))
    if b_mean < 180.0:
        raise ValueError(f"{rel_path}: normal map blue mean {b_mean:.2f} < 180.0")
    return b_mean


def _validate_seamless(arr: np.ndarray, rel_path: str, max_diff: float = 12.0) -> Tuple[float, float]:
    lr, tb = _edge_seam_diff(arr)
    if lr > max_diff or tb > max_diff:
        raise ValueError(
            f"{rel_path}: seamless edge diff exceeds {max_diff} (LR={lr:.2f}, TB={tb:.2f})"
        )
    if arr.ndim == 3 and arr.shape[2] == 4:
        lr_a, tb_a = _edge_seam_diff(arr[..., 3])
        if lr_a > max_diff or tb_a > max_diff:
            raise ValueError(
                f"{rel_path}: seamless alpha edge diff exceeds {max_diff} (LR_A={lr_a:.2f}, TB_A={tb_a:.2f})"
            )
    return lr, tb


def _load_height_u8(h_src: Path, expected_size: Tuple[int, int]) -> np.ndarray:
    """Load an 8-bit linear grayscale height source and verify exact dimensions."""
    if not h_src.is_file():
        raise FileNotFoundError(f"Missing height source: {h_src}")
    with Image.open(h_src) as im_h:
        if im_h.size != expected_size:
            raise ValueError(f"{h_src.name}: size {im_h.size} != expected {expected_size}")
        return np.asarray(im_h.convert("L"), dtype=np.uint8)


def _pack_albedo_with_height_alpha(
    d_src: Path,
    h_src: Path,
    d_dst: Path,
    spec: PbrMaterialSpec,
) -> Tuple[np.ndarray, np.ndarray, Tuple[int, int, float, float, float, float, float]]:
    """Pack RGB albedo + linear grayscale _H into an 8-bit RGBA PNG for LB_HEIGHT_BLEND."""
    if not d_src.is_file():
        raise FileNotFoundError(f"Missing Designer source texture: {d_src}")
    assert spec.albedo_mode is not None
    with Image.open(d_src) as im_d:
        if im_d.size != spec.size:
            raise ValueError(f"{d_src.name}: size {im_d.size} != expected {spec.size}")
        if im_d.mode != spec.albedo_mode:
            raise ValueError(f"{d_src.name}: mode {im_d.mode} != expected {spec.albedo_mode}")
        rgb_u8 = np.asarray(im_d, dtype=np.uint8)

    h_u8 = _load_height_u8(h_src, spec.size)
    h_min, h_max = int(h_u8.min()), int(h_u8.max())
    h_std = float(h_u8.astype(np.float32).std())
    if (h_max - h_min) < GROUND_HEIGHT_MIN_SPAN or h_std < GROUND_HEIGHT_MIN_STD:
        raise ValueError(
            f"{h_src.name}: linear height source is flat/degenerate "
            f"(min={h_min}, max={h_max}, std={h_std:.2f}; "
            f"require span>={GROUND_HEIGHT_MIN_SPAN}, std>={GROUND_HEIGHT_MIN_STD})"
        )

    rgba_u8 = np.dstack([rgb_u8[..., :3], h_u8])
    lr_rgb, tb_rgb = _edge_seam_diff(rgba_u8)
    lr_a, tb_a = _edge_seam_diff(h_u8)
    if spec.seamless:
        if lr_rgb > 12.0 or tb_rgb > 12.0:
            raise ValueError(f"{d_dst.name}: seamless edge diff exceeds 12.0 (LR={lr_rgb:.2f}, TB={tb_rgb:.2f})")
        if lr_a > 12.0 or tb_a > 12.0:
            raise ValueError(
                f"{d_dst.name}: seamless alpha edge diff exceeds 12.0 (LR_A={lr_a:.2f}, TB_A={tb_a:.2f})"
            )

    _save_png(rgba_u8, d_dst, mode="RGBA")
    return rgb_u8, h_u8, (h_min, h_max, h_std, lr_rgb, tb_rgb, lr_a, tb_a)


def _validate_seamless_lr(arr: np.ndarray, rel_path: str, max_diff: float = 12.0) -> float:
    lr, _ = _edge_seam_diff(arr)
    if arr.ndim == 3 and arr.shape[2] == 4:
        lr_a, _ = _edge_seam_diff(arr[..., 3])
        if lr_a > max_diff:
            raise ValueError(f"{rel_path}: seamless LR alpha diff exceeds {max_diff} (LR_A={lr_a:.2f})")
    if lr > max_diff:
        raise ValueError(f"{rel_path}: seamless LR RGB diff exceeds {max_diff} (LR={lr:.2f})")
    return lr


def _validate_and_copy_png(
    src: Path,
    dst: Path,
    expected_size: Tuple[int, int],
    expected_mode: str,
    seamless: bool = False,
    dilate_cutout_rgb: bool = False,
) -> np.ndarray:
    if not src.is_file():
        raise FileNotFoundError(f"Missing Designer source texture: {src}")
    with Image.open(src) as im:
        if im.size != expected_size:
            raise ValueError(f"{src.name}: size {im.size} != expected {expected_size}")
        if im.mode != expected_mode:
            raise ValueError(f"{src.name}: mode {im.mode} != expected {expected_mode}")
        arr = np.asarray(im)
        if seamless:
            _validate_seamless(arr, dst.name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dilate_cutout_rgb and expected_mode == "RGBA":
        arr_out, dilated = _dilate_cutout_transparent_rgb(arr)
        if dilated:
            _save_png(arr_out, dst, mode="RGBA")
            return arr_out
    shutil.copy2(src, dst)
    return arr


def _validate_and_stage_fonts(src_dir: Path, dst_dir: Path) -> List[str]:
    dst_dir.mkdir(parents=True, exist_ok=True)
    staged: List[str] = []
    for stem in FONT_STEMS:
        ttf_src = src_dir / f"{stem}.ttf"
        lic_src = src_dir / f"{stem}-LICENSE.txt"
        if not ttf_src.is_file():
            raise FileNotFoundError(f"Missing font source: {ttf_src}")
        if not lic_src.is_file() or lic_src.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty font license: {lic_src}")

        with TTFont(ttf_src) as tt:
            if "fvar" in tt:
                raise ValueError(f"{ttf_src.name}: variable font (fvar present); static font required")
            cmap = tt.getBestCmap() or {}
            missing_ascii = [cp for cp in range(0x0020, 0x007F) if cp not in cmap]
            if missing_ascii:
                raise ValueError(f"{ttf_src.name}: missing ASCII codepoints {missing_ascii[:5]}")
            missing_extra = [cp for cp in REQUIRED_EXTRA_CODEPOINTS if cp not in cmap]
            if missing_extra:
                raise ValueError(f"{ttf_src.name}: missing required codepoints {missing_extra}")

        ttf_dst = dst_dir / f"{stem}.ttf"
        lic_dst = dst_dir / f"{stem}-LICENSE.txt"
        shutil.copy2(ttf_src, ttf_dst)
        shutil.copy2(lic_src, lic_dst)
        staged.extend([ttf_dst.name, lic_dst.name])
    return staged


def _cleanup_legacy_textures(stg_tex: Path, repo_root: Path) -> int:
    removed = 0
    for rel in LEGACY_STAGING_TEXTURES_TO_REMOVE:
        cand = stg_tex / rel
        if cand.is_file():
            cand.unlink()
            removed += 1
            print(f"[CLEAN] Removed legacy/uncontracted {cand.relative_to(repo_root).as_posix()}")
    legacy_weather_dir = stg_tex / "Weather"
    if legacy_weather_dir.is_dir() and not any(legacy_weather_dir.iterdir()):
        legacy_weather_dir.rmdir()
        print(f"[CLEAN] Removed empty legacy directory {legacy_weather_dir.relative_to(repo_root).as_posix()}")
    return removed


# ---------------------------------------------------------------------------
# Main Pipeline Execution
# ---------------------------------------------------------------------------


def run_packer(
    repo_root: Path,
    include_ui: bool = False,
    only_names: Optional[Sequence[str]] = None,
) -> Dict[str, int]:
    art_src = repo_root / "ArtSource" / "Concepts_2D"
    stg_tex = repo_root / "Staging" / "Textures"
    stg_ui = repo_root / "Staging" / "UI"
    name_filter = set(only_names) if only_names else None

    counts = {
        "pbr_albedo": 0,
        "pbr_normal": 0,
        "pbr_orm": 0,
        "vfx_staged": 0,
        "vfx_procedural": 0,
        "legacy_removed": 0,
        "ui_pngs": 0,
        "fonts_and_licenses": 0,
    }

    # 0. Remove legacy / uncontracted Staging/Textures files per DEC-056 (skipped when filtering specific names)
    if name_filter is None:
        counts["legacy_removed"] = _cleanup_legacy_textures(stg_tex, repo_root)

    # 1. Environment PBR sets (ART-001..ART-007, ART-016..ART-018)
    for spec in PBR_SPECS:
        if name_filter is not None and spec.name not in name_filter:
            continue
        src_folder = art_src / spec.src_subdir
        dst_folder = stg_tex / spec.dst_subdir
        dst_folder.mkdir(parents=True, exist_ok=True)

        albedo_arr: Optional[np.ndarray] = None
        albedo_u8: Optional[np.ndarray] = None
        opaque_mask: Optional[np.ndarray] = None
        preloaded_height_u8: Optional[np.ndarray] = None
        if spec.emit_albedo:
            assert spec.albedo_mode is not None
            d_src = src_folder / f"{spec.name}_D.png"
            d_dst = dst_folder / f"{spec.name}_D.png"
            if spec.pack_height_in_alpha:
                h_src = src_folder / f"{spec.name}_H.png"
                albedo_u8, preloaded_height_u8, (h_min, h_max, h_std, lr_rgb, tb_rgb, lr_a, tb_a) = (
                    _pack_albedo_with_height_alpha(d_src, h_src, d_dst, spec)
                )
                print(
                    f"[PACK] {d_dst.relative_to(repo_root).as_posix()} "
                    f"(RGBA height-in-A, A=[{h_min}..{h_max}], std={h_std:.1f}, "
                    f"RGB seam LR={lr_rgb:.2f} TB={tb_rgb:.2f}, A seam LR={lr_a:.2f} TB={tb_a:.2f})"
                )
            else:
                albedo_u8 = _validate_and_copy_png(
                    d_src,
                    d_dst,
                    spec.size,
                    spec.albedo_mode,
                    seamless=spec.seamless,
                    dilate_cutout_rgb=spec.dilate_cutout_rgb,
                )
            albedo_arr = albedo_u8.astype(np.float32)[..., :3] / 255.0
            if spec.albedo_mode == "RGBA" and not spec.seamless:
                opaque_mask = albedo_u8[..., 3] >= 128
            counts["pbr_albedo"] += 1
            if not (spec.emit_normal or spec.emit_orm):
                print(f"[STAGE] {d_dst.relative_to(repo_root).as_posix()} (albedo-only)")
                continue

        if spec.albedo_height_mode is not None:
            assert albedo_u8 is not None and albedo_u8.shape[2] == 4
            fill_report = _validate_remediated_foliage_atlas(spec.name, albedo_u8)
            print(f"[STAGE] {(dst_folder / f'{spec.name}_D.png').relative_to(repo_root).as_posix()} ({fill_report})")
            if spec.albedo_height_mode == "pine_atlas":
                n_rgb, orm_rgb = pack_pine_atlas_maps(albedo_u8, spec)
            elif spec.albedo_height_mode == "bamboo_atlas":
                n_rgb, orm_rgb = pack_bamboo_atlas_maps(albedo_u8, spec)
            else:
                raise ValueError(f"Unsupported albedo_height_mode: {spec.albedo_height_mode}")

            if spec.emit_normal:
                n_dst = dst_folder / f"{spec.name}_N.png"
                b_mean = _validate_normal_map(n_rgb, n_dst.relative_to(repo_root).as_posix())
                _save_png(n_rgb, n_dst, mode="RGB")
                counts["pbr_normal"] += 1
                print(f"[PACK] {n_dst.relative_to(repo_root).as_posix()} (albedo-derived, B_mean={b_mean:.1f})")

            if spec.emit_orm:
                orm_dst = dst_folder / f"{spec.name}_ORM.png"
                if int(orm_rgb[..., 2].max()) != 0:
                    raise ValueError(f"{orm_dst.name}: dielectric foliage _ORM must have B=0 metallic.")
                _save_png(orm_rgb, orm_dst, mode="RGB")
                counts["pbr_orm"] += 1
                print(
                    f"[PACK] {orm_dst.relative_to(repo_root).as_posix()} "
                    f"(albedo-derived, AO={orm_rgb[...,0].mean():.1f}, Rough={orm_rgb[...,1].mean():.1f}, Met=0)"
                )
            continue

        if preloaded_height_u8 is not None:
            height = preloaded_height_u8.astype(np.float32) / 255.0
        else:
            h_src = src_folder / f"{spec.name}_H.png"
            height = _load_height_u8(h_src, spec.size).astype(np.float32) / 255.0

        if opaque_mask is not None:
            height = _prepare_cutout_height(height, opaque_mask)

        if spec.emit_normal:
            n_rgb = height_to_directx_normal(height, spec.normal_strength, seamless=spec.seamless)
            n_dst = dst_folder / f"{spec.name}_N.png"
            b_mean = _validate_normal_map(n_rgb, n_dst.relative_to(repo_root).as_posix())
            seam_note = ""
            if spec.seamless:
                lr, tb = _validate_seamless(n_rgb, n_dst.relative_to(repo_root).as_posix())
                seam_note = f", seam LR={lr:.2f} TB={tb:.2f}"
            _save_png(n_rgb, n_dst, mode="RGB")
            counts["pbr_normal"] += 1
            print(f"[PACK] {n_dst.relative_to(repo_root).as_posix()} (B_mean={b_mean:.1f}{seam_note})")

        if spec.emit_orm:
            orm_rgb = derive_orm(height, albedo_arr, spec, opaque_mask=opaque_mask)
            orm_dst = dst_folder / f"{spec.name}_ORM.png"
            if spec.metallic_val == 0.0 and int(orm_rgb[..., 2].max()) != 0:
                raise ValueError(f"{orm_dst.name}: dielectric _ORM must have B=0 metallic.")
            seam_note = ""
            if spec.seamless:
                lr, tb = _validate_seamless(orm_rgb, orm_dst.relative_to(repo_root).as_posix())
                seam_note = f" (seam LR={lr:.2f} TB={tb:.2f})"
            _save_png(orm_rgb, orm_dst, mode="RGB")
            counts["pbr_orm"] += 1
            print(
                f"[PACK] {orm_dst.relative_to(repo_root).as_posix()}"
                f"{seam_note} [AO={orm_rgb[...,0].mean():.1f}, Rough={orm_rgb[...,1].mean():.1f}]"
            )

    # 2. Designer VFX sprites & 3. Procedural VFX/Atmosphere/Weather textures (skipped when --only-names filters PBR specs)
    if name_filter is None:
        vfx_dst_dir = stg_tex / "VFX"
        vfx_dst_dir.mkdir(parents=True, exist_ok=True)
        for fname, size, mode, dilate_cutout in DESIGNER_VFX_SPECS:
            src_vfx = art_src / "VFX" / fname
            dst_vfx = vfx_dst_dir / fname
            if not src_vfx.is_file():
                raise FileNotFoundError(f"Missing Designer VFX source: {src_vfx}")
            with Image.open(src_vfx) as im_v:
                if im_v.size != size or im_v.mode != mode:
                    raise ValueError(f"{fname}: got {im_v.size} {im_v.mode}, expected {size} {mode}")
                arr_v = np.asarray(im_v)
            arr_clean, dilated = (
                _dilate_cutout_transparent_rgb(arr_v)
                if dilate_cutout
                else _dilate_transparent_rgb_if_blue_bleed(arr_v)
            )
            if dilated:
                _save_png(arr_clean, dst_vfx, mode=mode)
                print(f"[STAGE] {dst_vfx.relative_to(repo_root).as_posix()} (dilated transparent RGB)")
            else:
                shutil.copy2(src_vfx, dst_vfx)
                print(f"[STAGE] {dst_vfx.relative_to(repo_root).as_posix()}")
            counts["vfx_staged"] += 1

        # 3. Procedural VFX / Atmosphere / Weather textures (ART-008, ART-009, ART-010, ART-019 — 11 files)
        cloud_path = vfx_dst_dir / "T_Sky_CloudNoise.png"
        generate_sky_cloud_noise(cloud_path)
        with Image.open(cloud_path) as im_c:
            lr, tb = _validate_seamless(np.asarray(im_c), cloud_path.relative_to(repo_root).as_posix())
        print(f"[PROC] {cloud_path.relative_to(repo_root).as_posix()} (seam LR={lr:.2f} TB={tb:.2f})")

        ridge_path = vfx_dst_dir / "T_VFX_RidgeCloud_D.png"
        generate_ridge_cloud_ribbon(ridge_path)
        with Image.open(ridge_path) as im_rc:
            rc_arr = np.asarray(im_rc)
            lr_rc = _validate_seamless_lr(rc_arr, ridge_path.relative_to(repo_root).as_posix())
            if int(rc_arr[0, :, 3].max()) != 0 or int(rc_arr[-1, :, 3].max()) != 0:
                raise ValueError(f"{ridge_path.name}: top/bottom borders must be alpha==0.")
        print(f"[PROC] {ridge_path.relative_to(repo_root).as_posix()} (LR_seam={lr_rc:.2f}, top/bot_alpha=0)")

        lut_path = vfx_dst_dir / "T_LUT_MurimShanshui.png"
        generate_shanshui_lut(lut_path)
        print(f"[PROC] {lut_path.relative_to(repo_root).as_posix()} (256x16 UE5 Color Grading LUT, retained 45a5062)")

        rain_path = vfx_dst_dir / "T_VFX_RainStreak_D.png"
        generate_rain_streak(rain_path)
        print(f"[PROC] {rain_path.relative_to(repo_root).as_posix()}")

        flake_path = vfx_dst_dir / "T_VFX_Snowflake_D.png"
        generate_snowflake(flake_path)
        print(f"[PROC] {flake_path.relative_to(repo_root).as_posix()}")

        ripple_path = vfx_dst_dir / "T_VFX_WaterRipple_N.png"
        generate_water_ripple_normal(ripple_path)
        with Image.open(ripple_path) as im_r:
            r_arr = np.asarray(im_r)
            b_mean = _validate_normal_map(r_arr, ripple_path.relative_to(repo_root).as_posix())
            border_ok = (
                np.all(r_arr[0, :, :] == (128, 128, 255))
                and np.all(r_arr[-1, :, :] == (128, 128, 255))
                and np.all(r_arr[:, 0, :] == (128, 128, 255))
                and np.all(r_arr[:, -1, :] == (128, 128, 255))
            )
            if not border_ok:
                raise ValueError(f"{ripple_path.name}: border is not strictly neutral (128,128,255).")
        print(f"[PROC] {ripple_path.relative_to(repo_root).as_posix()} (B_mean={b_mean:.1f}, neutral_border=True)")

        snow_path = vfx_dst_dir / "T_Weather_SnowBreakup_ORM.png"
        generate_snow_breakup_map(snow_path)
        with Image.open(snow_path) as im_s:
            s_arr = np.asarray(im_s)
            lr, tb = _validate_seamless(s_arr, snow_path.relative_to(repo_root).as_posix())
        print(
            f"[PROC] {snow_path.relative_to(repo_root).as_posix()} "
            f"(seam LR={lr:.2f} TB={tb:.2f}, "
            f"R=[{s_arr[...,0].min()}..{s_arr[...,0].max()}], "
            f"G=[{s_arr[...,1].min()}..{s_arr[...,1].max()}], "
            f"B=[{s_arr[...,2].min()}..{s_arr[...,2].max()}])"
        )

        puddle_path = vfx_dst_dir / "T_Weather_PuddleNoise_ORM.png"
        generate_puddle_noise_map(puddle_path)
        with Image.open(puddle_path) as im_p:
            p_arr = np.asarray(im_p)
            lr, tb = _validate_seamless(p_arr, puddle_path.relative_to(repo_root).as_posix())
        print(
            f"[PROC] {puddle_path.relative_to(repo_root).as_posix()} "
            f"(seam LR={lr:.2f} TB={tb:.2f}, "
            f"R=[{p_arr[...,0].min()}..{p_arr[...,0].max()}], "
            f"G=[{p_arr[...,1].min()}..{p_arr[...,1].max()}], "
            f"B=[{p_arr[...,2].min()}..{p_arr[...,2].max()}])"
        )

        sparkle_path = vfx_dst_dir / "T_Weather_SnowSparkle_N.png"
        generate_snow_sparkle_normal(sparkle_path)
        with Image.open(sparkle_path) as im_sp:
            sp_arr = np.asarray(im_sp)
            b_mean_sp = _validate_normal_map(sp_arr, sparkle_path.relative_to(repo_root).as_posix())
            lr_sp, tb_sp = _validate_seamless(sp_arr, sparkle_path.relative_to(repo_root).as_posix())
        print(
            f"[PROC] {sparkle_path.relative_to(repo_root).as_posix()} "
            f"(B_mean={b_mean_sp:.1f}, seam LR={lr_sp:.2f} TB={tb_sp:.2f})"
        )

        mote_path = vfx_dst_dir / "T_VFX_SunlitMote_D.png"
        generate_sunlit_mote(mote_path)
        print(f"[PROC] {mote_path.relative_to(repo_root).as_posix()}")

        firefly_path = vfx_dst_dir / "T_VFX_FireflyGlow_D.png"
        generate_firefly_glow(firefly_path)
        print(f"[PROC] {firefly_path.relative_to(repo_root).as_posix()} (retained 45a5062)")

        counts["vfx_procedural"] = 11

    # 4. Optional UI & Font staging (disabled by default in v0.1.1 — ART-011..015 reused verbatim)
    if include_ui:
        for rel_ui, size in UI_PNG_SPECS:
            src_p = art_src / "UI" / rel_ui
            dst_p = stg_ui / rel_ui
            _validate_and_copy_png(src_p, dst_p, size, "RGBA", seamless=False)
            if rel_ui == "Panels/T_UI_ModalFrame.png":
                with Image.open(dst_p) as im_m:
                    center = np.asarray(im_m, dtype=np.float32)[64:448, 64:448, :]
                    ch_std = float(center.std(axis=(0, 1)).max())
                    if ch_std > 0.5:
                        raise ValueError(f"{rel_ui}: 9-slice center stretch zone not uniform (max_ch_std={ch_std:.2f}).")
            counts["ui_pngs"] += 1
        print(f"[STAGE] {counts['ui_pngs']} UI PNGs -> Staging/UI/{{Title,HUD,Panels,States}}/")

        staged_fonts = _validate_and_stage_fonts(art_src / "UI" / "Fonts", stg_ui / "Fonts")
        counts["fonts_and_licenses"] = len(staged_fonts)
        print(f"[STAGE] {len(staged_fonts)} font/license files -> Staging/UI/Fonts/: {', '.join(staged_fonts)}")

    tex_total = counts["pbr_albedo"] + counts["pbr_normal"] + counts["pbr_orm"] + counts["vfx_staged"] + counts["vfx_procedural"]
    print(
        f"[DONE] v0.1.2 ARCH-002 staged {tex_total} texture files into Staging/Textures/ "
        f"(albedo={counts['pbr_albedo']}, normal={counts['pbr_normal']}, orm={counts['pbr_orm']}, "
        f"vfx_staged={counts['vfx_staged']}, vfx_proc={counts['vfx_procedural']}, "
        f"legacy_removed={counts['legacy_removed']}; "
        f"ui={counts['ui_pngs']}, fonts+lic={counts['fonts_and_licenses']})."
    )
    return counts


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic PBR normal/_ORM & Ground height-alpha packer (v0.1.2 ARCH-002)."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Repository root directory (defaults to script ancestor).",
    )
    parser.add_argument(
        "--include-ui",
        action="store_true",
        help="Also restage Staging/UI/ (disabled by default in v0.1.1 where ART-011..015 are reused verbatim).",
    )
    parser.add_argument(
        "--only-names",
        nargs="+",
        default=None,
        help="Optional list of PBR_SPECS names to repack exclusively (e.g., T_Ground_Rock T_Ground_Bench).",
    )
    args = parser.parse_args(argv)
    run_packer(args.repo_root.resolve(), include_ui=args.include_ui, only_names=args.only_names)
    return 0


if __name__ == "__main__":
    sys.exit(main())
