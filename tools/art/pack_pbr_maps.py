#!/usr/bin/env python3
"""Deterministic Float32 4-Octave PBR Packer & UI Stager.

Use --shuangjin for the SJ022 city-only build; legacy world builds also
stage current UI unless --skip-ui is supplied.

Reads Designer-authored 2D sources under ``ArtSource/Concepts_2D/`` and
deterministically stages contracted deliverables under ``Staging/Textures/``
and ``Staging/UI/`` per ``docs/specs/v0.1.4-technical-spec.md``
(PC-01..PC-05, ART-001..ART-019, DEC-055..DEC-065):

  - Float32 4-octave Gaussian-pyramid DirectX (-Y) normal solver
    (sigma in {0.8, 2.5, 8.5, 26.0} px, weights (0.38, 0.30, 0.20, 0.12)),
    eliminating 8-bit 3x3 Sobel contour terracing across terrain, rocks,
    bark, foliage, debris, aquatic flora, and water waves.
  - Multi-radius 8-direction horizon-integrated AO (_ORM.R), micro-cavity
    roughness modulation (_ORM.G), strict dielectric/metallic accuracy
    (_ORM.B = 0 on opaque dielectrics), Ground linear height packed into
    ``T_Ground_*_D.png`` Alpha (8-bit RGBA for zero-extra-sampler
    ``LB_HEIGHT_BLEND``), and botanical leaf-lamina subsurface transmission
    encoding (_ORM.B on masked foliage/leaf cutout atlases distinguishing thin
    translucent leaves/petals from opaque woody twigs & culms).
  - Frequency-separation shadow-to-AO delighting: transfers narrow dark crevice
    luminance dips (< 32 sRGB) into _ORM.R horizon AO while preserving midtone
    chromatic variation, meeting p05 >= 32 sRGB, p95 <= 238 sRGB, and <= 8%
    top-vs-bottom directional bias on seamless Wrap tiles.
  - Joint _D/_H seamless repair: DP minimum-error seam re-tiling eliminating
    64px cross-fade blur bands (laplacian variance >= 0.65x interior) and
    odd-harmonic periodic warp + height-guided organic patch synthesis breaking
    2x2 / half-period tile repeats (autocorrelation <= 0.42, mirror <= 0.45).
  - Alpha-cutout transparent RGB dilation on cutout atlases so UE5 mipmaps
    never pick up light parchment canvas fringes along slender leaf silhouettes.
  - Validated staging of all 4 Designer VFX sprites (``T_VFX_AutumnLeaf_D``,
    ``T_VFX_MistWisp_D``, ``T_VFX_BlossomPetal_D``, ``T_VFX_WindStreak_D``),
    seamless ``T_Water_BoulderFoam_D``, and all 11 procedural atmosphere,
    weather & VFX textures.
  - Optional ``--write-previews`` writes non-committed visual inspection sheets
    to gitignored ``Saved/Previews/Textures/``.

Zero hardcoded machine/user paths (SP-2). Deterministic across repeated runs.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import math
import os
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
# Material & Staging Specifications (docs/specs/v0.1.3-technical-spec.md)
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
    encode_lamina_transmission: bool = False
    is_vertical_bark: bool = False
    repair_seed: int = 0
    bright_white_surface: bool = False


def _ground_pbr_spec(
    name: str,
    normal_strength: float,
    ao_strength: float,
    ao_min: float,
    rough_min: float,
    rough_max: float,
    repair_seed: int,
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
        repair_seed=repair_seed,
    )


def _bark_pbr_spec(
    name: str,
    repair_seed: int,
    normal_strength: float = 11.5,
    rough_min: float = 0.78,
    rough_max: float = 0.95,
) -> PbrMaterialSpec:
    """Build a 1024x1024 seamless vertical bark PBR spec."""
    return PbrMaterialSpec(
        name=name,
        src_subdir="Environment/Foliage",
        dst_subdir="Foliage",
        size=(1024, 1024),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=normal_strength,
        ao_strength=0.62,
        ao_min=0.34,
        rough_min=rough_min,
        rough_max=rough_max,
        is_vertical_bark=True,
        repair_seed=repair_seed,
    )


PBR_SPECS: Sequence[PbrMaterialSpec] = (
    # ART-001: Home Valley Ground Layers (5 seamless 2048x2048 sets — 15 files; _D is RGBA with linear _H in Alpha)
    _ground_pbr_spec("T_Ground_Meadow", normal_strength=10.5, ao_strength=0.54, ao_min=0.40, rough_min=0.76, rough_max=0.94, repair_seed=13011),
    _ground_pbr_spec("T_Ground_Bench", normal_strength=10.5, ao_strength=0.54, ao_min=0.42, rough_min=0.72, rough_max=0.90, repair_seed=13012),
    _ground_pbr_spec("T_Ground_Rock", normal_strength=12.5, ao_strength=0.62, ao_min=0.36, rough_min=0.64, rough_max=0.88, repair_seed=13013),
    _ground_pbr_spec("T_Ground_Woodland", normal_strength=11.0, ao_strength=0.58, ao_min=0.36, rough_min=0.74, rough_max=0.92, repair_seed=13014),
    _ground_pbr_spec("T_Ground_Streambed", normal_strength=12.0, ao_strength=0.62, ao_min=0.35, rough_min=0.42, rough_max=0.72, repair_seed=13015),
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
        normal_strength=18.0,
        ao_strength=0.0,
        ao_min=1.0,
        rough_min=0.05,
        rough_max=0.15,
        repair_seed=13021,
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
        normal_strength=16.0,
        ao_strength=0.0,
        ao_min=1.0,
        rough_min=0.05,
        rough_max=0.15,
        repair_seed=13022,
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
        normal_strength=5.0,
        ao_strength=0.40,
        ao_min=0.52,
        rough_min=0.22,
        rough_max=0.58,
        repair_seed=13023,
        bright_white_surface=True,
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
        is_vertical_bark=True,
        repair_seed=13024,
        bright_white_surface=True,
    ),
    # ART-003: Deciduous Broad-Leaf Trees (6 files)
    _bark_pbr_spec("T_Bark_Deciduous", repair_seed=13031),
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
        normal_strength=5.6,
        ao_strength=0.44,
        ao_min=0.48,
        rough_min=0.46,
        rough_max=0.72,
        dilate_cutout_rgb=True,
        encode_lamina_transmission=True,
    ),
    # ART-004: Mountain Evergreen / Pine Trees (6 files)
    _bark_pbr_spec("T_Bark_Pine", repair_seed=13041),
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
        normal_strength=6.8,
        ao_strength=0.50,
        ao_min=0.44,
        rough_min=0.50,
        rough_max=0.76,
        albedo_height_mode="pine_atlas",
        encode_lamina_transmission=True,
    ),
    # ART-005: Bamboo Groves — Separated seamless waxy jade culm Wrap bark (3 files; T_Leaf_Bamboo_* is 3D-baked by bake_botanical_atlases.py)
    _bark_pbr_spec(
        "T_Bark_Bamboo",
        repair_seed=13051,
        normal_strength=9.5,
        rough_min=0.34,
        rough_max=0.60,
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
        normal_strength=5.4,
        ao_strength=0.44,
        ao_min=0.46,
        rough_min=0.52,
        rough_max=0.78,
        dilate_cutout_rgb=True,
        encode_lamina_transmission=True,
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
        normal_strength=5.2,
        ao_strength=0.38,
        ao_min=0.54,
        rough_min=0.48,
        rough_max=0.74,
        dilate_cutout_rgb=True,
        encode_lamina_transmission=True,
    ),
    # ART-007: Layered Mountain Cliff Walls, Outcrops, Scree & Stream Boulders (3 files; _D is RGBA with linear Nanite displacement _H in Alpha)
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
        normal_strength=14.0,
        ao_strength=0.66,
        ao_min=0.32,
        rough_min=0.62,
        rough_max=0.88,
        pack_height_in_alpha=True,
        repair_seed=13071,
    ),
    # ART-016: Riverside Weeping Willow Trees (6 files)
    _bark_pbr_spec(
        "T_Bark_Willow",
        repair_seed=13161,
        normal_strength=11.8,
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
        normal_strength=5.4,
        ao_strength=0.40,
        ao_min=0.50,
        rough_min=0.44,
        rough_max=0.70,
        dilate_cutout_rgb=True,
        encode_lamina_transmission=True,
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
        normal_strength=7.4,
        ao_strength=0.54,
        ao_min=0.36,
        rough_min=0.50,
        rough_max=0.88,
        dilate_cutout_rgb=True,
        debris_quadrant_roughness=True,
        encode_lamina_transmission=True,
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
        normal_strength=5.4,
        ao_strength=0.40,
        ao_min=0.50,
        rough_min=0.34,
        rough_max=0.64,
        dilate_cutout_rgb=True,
        encode_lamina_transmission=True,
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

# Legacy / interim files inside Staging/Textures/ explicitly retired by DEC-056, DEC-064 & ARCH-004
LEGACY_STAGING_TEXTURES_TO_REMOVE: Sequence[str] = (
    "VFX/T_VFX_WindRibbon_D.png",
    "Water/T_Water_FlowMap.png",
    "Weather/T_Weather_SnowBreakup.png",
    "Foliage/T_Bamboo_CulmLeaf_D.png",
    "Foliage/T_Bamboo_CulmLeaf_N.png",
    "Foliage/T_Bamboo_CulmLeaf_ORM.png",
)

# 3D-baked Cycles botanical atlases authored directly into Staging/Textures/ by tools/dcc/bake_botanical_atlases.py
CYCLES_BAKED_ATLAS_NAMES: Sequence[str] = (
    "T_Leaf_Deciduous",
    "T_Leaf_Pine",
    "T_Leaf_Willow",
    "T_Wildflower_Atlas",
    "T_Aquatic_Flora",
)

CITY_UI = {
    'HUD/T_UI_HudBarFrame.png': (512, 96),
    'HUD/T_UI_Reticle_Idle.png': (64, 64),
    'HUD/T_UI_Reticle_Target.png': (64, 64),
    'HUD/T_UI_InteractPromptFrame.png': (256, 64),
    'HUD/T_UI_PassTimeDial.png': (256, 256),
    'Panels/T_UI_CompassRibbonFrame.png': (1024, 64),
    'Panels/T_UI_CompassTicks.png': (1024, 32),
    'Panels/T_UI_CompassCenterMark.png': (32, 32),
}
RETIRED_UI = (
    *(f'HUD/T_UI_Icon_Clock_{speed}.png' for speed in ('Pause', 'Normal', 'Fast', 'Fastest')),
    'HUD/T_UI_Icon_Menu.png', 'Panels/T_UI_CompassBase.png',
    'Panels/T_UI_CompassNeedle.png', 'Panels/T_UI_Cursor_CameraDrag.png',
)

UI_PNG_SPECS: Sequence[Tuple[str, Tuple[int, int]]] = (
    # ART-011: Title
    ("Title/T_UI_TitleWordmark.png", (1024, 256)),
    ("Title/T_UI_TitlePanel.png", (512, 512)),
    ("Title/T_UI_PrimaryBtnFrame.png", (512, 128)),
    # ART-012: HUD
    *CITY_UI.items(),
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
    # ART-013: retained panels & pointer
    ("Panels/T_UI_ModalFrame.png", (512, 512)),
    ("Panels/T_UI_DividerLine.png", (512, 32)),
    ("Panels/T_UI_KeycapBadge.png", (128, 128)),
    ("Panels/T_UI_Cursor_Default.png", (64, 64)),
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
# Core Float32 Signal-Processing, Delighting & Seamless Repair Helpers (PB-02/PB-03)
# ---------------------------------------------------------------------------

NORMAL_PYRAMID_SIGMAS: Tuple[float, ...] = (0.8, 2.5, 8.5, 26.0)
NORMAL_PYRAMID_WEIGHTS: Tuple[float, ...] = (0.38, 0.30, 0.20, 0.12)
HORIZON_AO_RADII: Tuple[int, ...] = (2, 5, 11, 22, 42)
HORIZON_AO_DIRS: Tuple[Tuple[int, int], ...] = (
    (0, 1),
    (1, 1),
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, -1),
    (-1, 0),
    (-1, 1),
)


def _linear_extrapolate_pad(field: np.ndarray, pad: int) -> np.ndarray:
    """Pad a 2D float32 array by linearly extrapolating boundary slopes.

    Preserves exact constant gradients across continuous height ramps (zero
    boundary attenuation for sigma=26 px Gaussian derivatives) while staying
    identical to edge-clamping on flat cutout margins where edge slope is 0.
    """
    h, w = field.shape
    out = np.empty((h + 2 * pad, w + 2 * pad), dtype=np.float32)
    out[pad : pad + h, pad : pad + w] = field

    step = min(4, max(1, w - 1))
    slope_l = (field[:, 0] - field[:, step]) / float(step)
    slope_r = (field[:, -1] - field[:, -1 - step]) / float(step)
    k_l = np.arange(pad, 0, -1, dtype=np.float32)[None, :]
    k_r = np.arange(1, pad + 1, dtype=np.float32)[None, :]
    out[pad : pad + h, :pad] = field[:, :1] + slope_l[:, None] * k_l
    out[pad : pad + h, pad + w :] = field[:, -1:] + slope_r[:, None] * k_r

    step_y = min(4, max(1, h - 1))
    slope_t = (out[pad, :] - out[pad + step_y, :]) / float(step_y)
    slope_b = (out[pad + h - 1, :] - out[pad + h - 1 - step_y, :]) / float(step_y)
    k_t = np.arange(pad, 0, -1, dtype=np.float32)[:, None]
    k_b = np.arange(1, pad + 1, dtype=np.float32)[:, None]
    out[:pad, :] = out[pad : pad + 1, :] + slope_t[None, :] * k_t
    out[pad + h :, :] = out[pad + h - 1 : pad + h, :] + slope_b[None, :] * k_b
    return out


def height_to_directx_normal(
    height: np.ndarray,
    strength: float,
    seamless: bool,
    sigmas: Sequence[float] = NORMAL_PYRAMID_SIGMAS,
    weights: Sequence[float] = NORMAL_PYRAMID_WEIGHTS,
) -> np.ndarray:
    """Derive 8-bit RGB DirectX (-Y) tangent-space normal map via float32 4-octave Gaussian pyramid.

    Computes analytical float32 Gaussian first derivatives across
    ``sigma in {0.8, 2.5, 8.5, 26.0} px`` blended with weights
    ``(0.38, 0.30, 0.20, 0.12)``, eliminating 8-bit 3x3 Sobel stair-stepping
    while capturing broad bevels alongside crisp micro-grain.
    """
    h_f32 = np.asarray(height, dtype=np.float32)
    w_sum = float(sum(weights))
    norm_weights = [float(w) / max(w_sum, 1e-8) for w in weights]

    gx = np.zeros_like(h_f32, dtype=np.float32)
    gy = np.zeros_like(h_f32, dtype=np.float32)

    if seamless:
        for sigma, weight in zip(sigmas, norm_weights):
            gx += weight * ndimage.gaussian_filter(h_f32, sigma=float(sigma), order=(0, 1), mode="wrap")
            gy += weight * ndimage.gaussian_filter(h_f32, sigma=float(sigma), order=(1, 0), mode="wrap")
    else:
        max_sigma = max(float(s) for s in sigmas)
        pad = min(int(math.ceil(3.0 * max_sigma)), max(h_f32.shape))
        padded = _linear_extrapolate_pad(h_f32, pad)
        for sigma, weight in zip(sigmas, norm_weights):
            gx_p = ndimage.gaussian_filter(padded, sigma=float(sigma), order=(0, 1), mode="nearest")
            gy_p = ndimage.gaussian_filter(padded, sigma=float(sigma), order=(1, 0), mode="nearest")
            gx += weight * gx_p[pad : pad + h_f32.shape[0], pad : pad + h_f32.shape[1]]
            gy += weight * gy_p[pad : pad + h_f32.shape[0], pad : pad + h_f32.shape[1]]

    # DirectX (-Y) convention for UE5:
    # +X right -> nx = -dh/dx; +Y down -> ny = -dh/dy_img (top of bump has G < 128)
    nx = -gx * float(strength)
    ny = -gy * float(strength)
    nz = np.ones_like(h_f32, dtype=np.float32)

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
    if seamless:
        lr_e, tb_e = _edge_seam_rmse(rgb)
        if max(lr_e, tb_e) > 9.0:
            n_stack = _polish_periodic_edge(np.stack([nx, ny, nz], axis=-1), half_width=2)
            n_len = np.sqrt(np.sum(n_stack * n_stack, axis=-1, keepdims=True) + 1e-12)
            n_stack /= n_len
            rgb = np.clip(np.rint((n_stack * 0.5 + 0.5) * 255.0), 0.0, 255.0).astype(np.uint8)
    return rgb


def _shift_2d(field: np.ndarray, dy: int, dx: int, seamless: bool) -> np.ndarray:
    """Shift a 2D float32 array by (dy, dx) pixels using periodic wrap or edge clamping."""
    if seamless:
        return np.roll(np.roll(field, -dy, axis=0), -dx, axis=1)
    h, w = field.shape
    ys = np.clip(np.arange(h, dtype=np.int32) + dy, 0, h - 1)
    xs = np.clip(np.arange(w, dtype=np.int32) + dx, 0, w - 1)
    return field[ys[:, None], xs[None, :]]


def compute_horizon_ao(
    height: np.ndarray,
    seamless: bool,
    height_scale: float = 18.0,
    radii: Sequence[int] = HORIZON_AO_RADII,
) -> np.ndarray:
    """Compute vectorized 8-direction multi-radius horizon-integrated AO in [0, 1]."""
    h_f = np.asarray(height, dtype=np.float32)
    occ_acc = np.zeros_like(h_f, dtype=np.float32)

    for dir_y, dir_x in HORIZON_AO_DIRS:
        dir_len = math.hypot(dir_y, dir_x)
        max_tan = np.zeros_like(h_f, dtype=np.float32)
        for rad in radii:
            step_y = int(round(dir_y * rad / dir_len))
            step_x = int(round(dir_x * rad / dir_len))
            dist_px = max(math.hypot(step_y, step_x), 1.0)
            sampled = _shift_2d(h_f, step_y, step_x, seamless=seamless)
            slope = (sampled - h_f) * (height_scale / float(dist_px))
            np.maximum(max_tan, slope, out=max_tan)
        # Horizon elevation integral: sin(alpha) = tan(alpha) / sqrt(1 + tan^2(alpha))
        sin_alpha = max_tan / np.sqrt(1.0 + max_tan * max_tan + 1e-8)
        occ_acc += sin_alpha

    ao = 1.0 - (occ_acc / float(len(HORIZON_AO_DIRS)))
    return np.clip(ao, 0.0, 1.0).astype(np.float32)


def compute_leaf_lamina_transmission(
    rgb_01: np.ndarray,
    opaque_mask: Optional[np.ndarray],
    height: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Compute per-texel botanical leaf-lamina subsurface transmission weight in [0, 1].

    Distinguishes thin translucent leaves, pine needles, grass blades, fern fronds,
    and blossom/wildflower petals (high transmission 0.45..0.92) from opaque woody
    twigs, branches, and dark stems (transmission ~ 0.0).
    """
    r = rgb_01[..., 0].astype(np.float32)
    g = rgb_01[..., 1].astype(np.float32)
    b = rgb_01[..., 2].astype(np.float32)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b

    # 1. Chlorophyll / green leaf blade dominance (positive on green/chartreuse/olive leaves & needles)
    green_dom = np.clip((g - 0.86 * r) * 4.5 + (g - 0.94 * b) * 2.5, 0.0, 1.0)
    # 2. Bright translucent blossom / wildflower petals (pastel pink, cream, buttercup gold, soft lilac)
    petal_bright = np.clip((lum - 0.42) / 0.28, 0.0, 1.0) * np.clip((np.maximum(r, b) - 0.36) / 0.28, 0.0, 1.0)
    # 3. Woody twig / dark bark stem suppression (warm brown/dark grey low-green stems)
    woody_raw = np.clip((r - g * 0.94) * 5.2, 0.0, 1.0) * np.clip((0.50 - lum) / 0.24, 0.0, 1.0)
    dark_stem = np.clip((0.20 - lum) / 0.10, 0.0, 1.0)
    woody_suppress = np.clip(1.0 - np.maximum(woody_raw, dark_stem), 0.0, 1.0)

    # Combine thin lamina response
    lamina_base = np.maximum(green_dom, petal_bright) * woody_suppress
    # Subtle thickness modulation: bright/thin lamina transmits more than thick shadowed midribs
    thin_mod = np.clip(0.55 + 0.45 * np.clip((lum - 0.14) / 0.55, 0.0, 1.0), 0.0, 1.0)
    if height is not None:
        # Raised central midribs/stems slightly thicker than flat blade lamina
        midrib_atten = np.clip(1.08 - 0.22 * np.asarray(height, dtype=np.float32), 0.72, 1.0)
        thin_mod = thin_mod * midrib_atten

    trans = np.clip(lamina_base * thin_mod * 0.92, 0.0, 0.95).astype(np.float32)
    trans = ndimage.gaussian_filter(trans, sigma=0.8, mode="nearest")
    # Zero out unambiguously woody/dark stem texels cleanly
    trans = np.where(trans < 0.08, 0.0, trans).astype(np.float32)

    if opaque_mask is not None and not np.all(opaque_mask) and np.any(opaque_mask):
        trans = _dilate_nearest_2d(trans, opaque_mask)
    return np.clip(trans, 0.0, 1.0).astype(np.float32)


def delight_dielectric_albedo(
    rgb_u8: np.ndarray,
    seamless: bool,
    opaque_mask: Optional[np.ndarray] = None,
    bright_white_surface: bool = False,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    """Frequency-separation shadow-to-AO delighter meeting LINT-ART-03 dielectric bounds.

    - Removes low-frequency top-vs-bottom directional illumination gradients on
      seamless Wrap tiles (keeping top/bottom bias <= 8%).
    - Transfers only narrow dark-crevice luminance dips (< 46 sRGB soft knee ->
      >= 34 sRGB floor) into ``shadow_ao_transfer`` for ``_ORM.R``, leaving
      midtone chromatic pigment contrast ([46, 226] sRGB) untouched.
    - Soft-clamps diffuse highlights smoothly below 238 sRGB (p95 <= 238 sRGB).
    """
    rgb_f = rgb_u8[..., :3].astype(np.float32)
    h, w, _ = rgb_f.shape
    lum_orig = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]
    valid = opaque_mask if (opaque_mask is not None and np.any(opaque_mask)) else np.ones((h, w), dtype=bool)

    # 1. Low-frequency directional illumination flattening on seamless Wrap tiles
    if seamless and not bright_white_surface:
        sigma_lf = max(float(min(h, w)) * 0.18, 32.0)
        lf = ndimage.gaussian_filter(lum_orig, sigma=sigma_lf, mode="wrap")
        mean_lum = float(np.mean(lum_orig))
        # Gently neutralize slow top-vs-bottom lighting bias without killing macro biome variation
        top_m = float(np.mean(lum_orig[: h // 2, :]))
        bot_m = float(np.mean(lum_orig[h // 2 :, :]))
        tb_bias = abs(top_m - bot_m) / max(0.5 * (top_m + bot_m), 1.0)
        eq_strength = 0.85 if tb_bias > 0.04 else 0.45
        gain = np.clip(mean_lum / np.maximum(lf, 12.0), 0.78, 1.28)
        gain = 1.0 + eq_strength * (gain - 1.0)
        rgb_f = np.clip(rgb_f * gain[..., None], 0.0, 255.0)

    lum_pre = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]

    # 2. Frequency-separation narrow dark-crevice toe lift (strictly < soft_knee)
    #    Midtones [46, 226] sRGB pass through with gain == 1.0 (zero over-flattening!).
    soft_knee = 46.0
    floor_srgb = 34.5
    t_dark = np.clip(lum_pre / soft_knee, 0.0, 1.0)
    # C1 Hermite-like smooth toe mapping [0, soft_knee] -> [floor_srgb, soft_knee] with slope 1 at soft_knee
    # f(t) = floor + (soft_knee - floor) * (t^2 * (1 - 0) ...): use smooth blend matching value & slope at t=1
    toe_range = soft_knee - floor_srgb
    lum_lifted = np.where(
        lum_pre < soft_knee,
        floor_srgb + toe_range * (t_dark * t_dark * (2.0 - t_dark) * 0.45 + t_dark * 0.55),
        lum_pre,
    )

    # 3. Highlight dielectric ceiling soft-knee (p95 <= 238 sRGB)
    if bright_white_surface:
        # Preserve crisp alpine frost/foam contrast inside [224, 236] sRGB (physically accurate white PBR albedo)
        lo_w = float(np.percentile(lum_lifted[valid], 2.0))
        hi_w = float(np.percentile(lum_lifted[valid], 99.0))
        if hi_w > 235.0:
            norm_w = np.clip((lum_lifted - lo_w) / max(hi_w - lo_w, 1.0), 0.0, 1.0)
            lum_target = 224.0 + 12.0 * norm_w
        else:
            lum_target = np.minimum(lum_lifted, 236.0)
    else:
        hi_knee = 224.0
        hi_cap = 236.5
        t_hi = np.clip((lum_lifted - hi_knee) / max(255.0 - hi_knee, 1.0), 0.0, 1.0)
        lum_target = np.where(
            lum_lifted > hi_knee,
            hi_knee + (hi_cap - hi_knee) * (1.0 - (1.0 - t_hi) ** 2),
            lum_lifted,
        )

    # Scale RGB proportionally to preserve chromatic hue; guard near-black pixels from channel clipping
    scale = np.where(lum_pre > 1.5, lum_target / np.maximum(lum_pre, 1.5), 1.0)
    # For ultra-dark (< 6 sRGB) baked-black crevices, blend toward local mid-scale chromaticity so they don't turn grey
    if np.any((lum_pre < 12.0) & valid):
        mode = "wrap" if seamless else "nearest"
        rgb_local = np.stack(
            [ndimage.gaussian_filter(rgb_f[..., c], sigma=12.0, mode=mode) for c in range(3)],
            axis=-1,
        )
        loc_lum = np.maximum(
            0.2126 * rgb_local[..., 0] + 0.7152 * rgb_local[..., 1] + 0.0722 * rgb_local[..., 2],
            1.0,
        )
        loc_chroma = rgb_local / loc_lum[..., None]
        scaled_rgb = rgb_f * scale[..., None]
        chroma_fill = loc_chroma * lum_target[..., None]
        black_w = np.clip((14.0 - lum_pre) / 14.0, 0.0, 1.0)[..., None]
        rgb_out = scaled_rgb * (1.0 - black_w) + chroma_fill * black_w
    else:
        rgb_out = rgb_f * scale[..., None]

    # Softly clamp RGB while maintaining target luminance
    rgb_out = np.clip(rgb_out, 0.0, 255.0)
    # If p05 on opaque texels is still slightly below 33.5 due to high-saturation dark hues, apply minimal uniform lift
    lum_after = 0.2126 * rgb_out[..., 0] + 0.7152 * rgb_out[..., 1] + 0.0722 * rgb_out[..., 2]
    p05_after = float(np.percentile(lum_after[valid], 5.0))
    if p05_after < 33.5:
        boost = 34.0 - p05_after
        dark_mask = np.clip((52.0 - lum_after) / 22.0, 0.0, 1.0)[..., None]
        rgb_out = np.clip(rgb_out + boost * dark_mask, 0.0, 255.0)
        lum_after = 0.2126 * rgb_out[..., 0] + 0.7152 * rgb_out[..., 1] + 0.0722 * rgb_out[..., 2]

    # Exact shadow ratio transferred out of BaseColor into _ORM.R horizon AO
    shadow_ao_transfer = np.where(
        lum_pre < soft_knee,
        np.clip(lum_pre / np.maximum(lum_after, 1.0), 0.35, 1.0),
        1.0,
    ).astype(np.float32)

    out_u8 = np.clip(np.rint(rgb_out), 0.0, 255.0).astype(np.uint8)
    op_lum = lum_after[valid]
    top_f = float(np.mean(lum_after[: h // 2, :]))
    bot_f = float(np.mean(lum_after[h // 2 :, :]))
    stats = {
        "p05": float(np.percentile(op_lum, 5.0)),
        "p50": float(np.percentile(op_lum, 50.0)),
        "p95": float(np.percentile(op_lum, 95.0)),
        "tb_bias_pct": abs(top_f - bot_f) / max(0.5 * (top_f + bot_f), 1.0) * 100.0,
    }
    return out_u8, shadow_ao_transfer, stats


def _compute_tile_diagnostics(lum: np.ndarray) -> Tuple[float, float, float, float]:
    """Return (border_lap_ratio, min_edge_lap_ratio, ac_peak, mirror_corr) for a 2D seamless tile."""
    h, w = lum.shape
    b = min(64, h // 4, w // 4)
    lap = ndimage.laplace(lum.astype(np.float32))
    var_i = float(np.var(lap[b:-b, b:-b]))
    border_vals = np.concatenate(
        [lap[:b, :].ravel(), lap[-b:, :].ravel(), lap[b:-b, :b].ravel(), lap[b:-b, -b:].ravel()]
    )
    var_b = float(np.var(border_vals))
    lap_ratio = var_b / max(var_i, 1e-6)
    min_edge = min(
        float(np.var(lap[:b, :])) / max(var_i, 1e-6),
        float(np.var(lap[-b:, :])) / max(var_i, 1e-6),
        float(np.var(lap[:, :b])) / max(var_i, 1e-6),
        float(np.var(lap[:, -b:])) / max(var_i, 1e-6),
    )

    ac_peak, mirror = compute_autocorr_and_mirror(lum)
    return lap_ratio, min_edge, ac_peak, mirror


def compute_autocorr_and_mirror(sig_2d: np.ndarray, size: int = 256) -> Tuple[float, float]:
    """Compute off-origin (>= 12.5% shift) 2D normalized cross-correlation peak and mirror-symmetry peak."""
    sig_u8 = np.clip(np.rint(sig_2d), 0.0, 255.0).astype(np.uint8)
    sm = np.asarray(
        Image.fromarray(sig_u8, mode="L").resize((size, size), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    s0 = sm - float(sm.mean())
    denom = float(np.sum(s0 * s0))
    if denom <= 1e-4:
        return 0.0, 0.0

    fft_s = np.fft.rfft2(s0)
    ac = np.fft.irfft2(fft_s * np.conj(fft_s), s=(size, size)) / denom
    yy, xx = np.mgrid[0:size, 0:size]
    off_origin = np.maximum(np.minimum(xx, size - xx), np.minimum(yy, size - yy)) >= (size // 8)
    ac_peak = float(ac[off_origin].max())

    mh = abs(float(np.sum(s0 * s0[:, ::-1]) / denom))
    mv = abs(float(np.sum(s0 * s0[::-1, :]) / denom))
    s_rx = np.roll(s0, size // 2, axis=1)
    s_ry = np.roll(s0, size // 2, axis=0)
    mh_s = abs(float(np.sum(s_rx * s_rx[:, ::-1]) / denom))
    mv_s = abs(float(np.sum(s_ry * s_ry[::-1, :]) / denom))
    return ac_peak, max(mh, mv, mh_s, mv_s)


def _dp_vertical_min_cut(cost: np.ndarray) -> np.ndarray:
    """Compute a periodic minimum-cost vertical seam cut across a (H, ov) overlap strip."""
    h, ov = cost.shape
    dp = np.empty_like(cost, dtype=np.float64)
    back = np.zeros((h, ov), dtype=np.int32)
    # Bias start and end near center of overlap so the cut closes periodically from row H-1 -> row 0
    center = ov // 2
    x_idx = np.arange(ov, dtype=np.float64)
    end_pen = ((x_idx - center) / max(ov * 0.25, 1.0)) ** 2 * float(np.mean(cost) + 1e-4) * 4.0
    dp[0] = cost[0].astype(np.float64) + end_pen

    col_idx = np.arange(ov, dtype=np.int32)
    stacked = np.empty((3, ov), dtype=np.float64)
    stacked[0, 0] = 1e30
    stacked[2, -1] = 1e30

    for r in range(1, h):
        prev = dp[r - 1]
        stacked[0, 1:] = prev[:-1]
        stacked[1, :] = prev
        stacked[2, :-1] = prev[1:]
        best_dir = np.argmin(stacked, axis=0)
        dp[r] = cost[r] + stacked[best_dir, col_idx]
        back[r] = col_idx + (best_dir - 1)

    dp[-1] += end_pen
    path = np.empty(h, dtype=np.int32)
    path[-1] = int(np.argmin(dp[-1]))
    for r in range(h - 2, -1, -1):
        path[r] = int(np.clip(back[r + 1, path[r + 1]], 0, ov - 1))
    return path


def _quilt_axis_seamless(stack: np.ndarray, cost_weights: Sequence[float], overlap: int, feather_px: float = 3.0) -> np.ndarray:
    """Make a (H, W, C) float32 stack horizontally seamless via DP minimum-error seam quilting."""
    h, w, c = stack.shape
    ov = min(overlap, w // 4)
    new_w = w - ov
    left_strip = stack[:, :ov, :]
    right_strip = stack[:, w - ov :, :]

    # Joint error energy across RGB + height channels
    diff_sq = np.zeros((h, ov), dtype=np.float32)
    for ch, wt in enumerate(cost_weights[:c]):
        d = left_strip[..., ch] - right_strip[..., ch]
        diff_sq += float(wt) * (d * d)
    # Slight Gaussian smoothing of cost stabilizes the seam along natural rock crevices
    cost = ndimage.gaussian_filter(diff_sq, sigma=1.5, mode="wrap")
    cut = _dp_vertical_min_cut(cost)

    xs = np.arange(ov, dtype=np.float32)[None, :]
    # Mask transitions from 0 (right_strip, continuing left half) to 1 (left_strip, continuing right half)
    mask = np.clip((xs - cut[:, None] + feather_px) / max(2.0 * feather_px, 1.0), 0.0, 1.0)
    mask = mask * mask * (3.0 - 2.0 * mask)

    blended_ov = right_strip * (1.0 - mask[..., None]) + left_strip * mask[..., None]
    out = np.concatenate([blended_ov, stack[:, ov:new_w, :]], axis=1)
    # Roll half the overlap so the healed seam sits cleanly inside the tile and borders match periodically
    return np.roll(out, -(ov // 2), axis=1).astype(np.float32)


def _repair_border_seam_blur_quilt(
    rgb_f: np.ndarray,
    height_f: Optional[np.ndarray],
    crop_px: int = 76,
    overlap_px: int = 160,
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Eliminate 64-80px linear cross-fade blur bands via joint DP minimum-error seam re-tiling."""
    orig_h, orig_w, _ = rgb_f.shape
    channels = [rgb_f[..., 0], rgb_f[..., 1], rgb_f[..., 2]]
    weights = [0.25, 0.45, 0.15]
    if height_f is not None:
        channels.append(height_f * 255.0)
        weights.append(0.35)
    stack = np.stack(channels, axis=-1).astype(np.float32)

    # 1. Crop out the blurry outer linear cross-fade border band
    cropped = stack[crop_px : orig_h - crop_px, crop_px : orig_w - crop_px, :]
    # 2. Stitch horizontally with a sharp 3px DP crack-following cut
    q_h = _quilt_axis_seamless(cropped, weights, overlap=overlap_px, feather_px=3.0)
    # 3. Stitch vertically via transpose -> horizontal quilt -> transpose back
    q_hv = np.transpose(
        _quilt_axis_seamless(np.transpose(q_h, (1, 0, 2)), weights, overlap=overlap_px, feather_px=3.0),
        (1, 0, 2),
    )

    # 4. Resample smoothly back to original exact power-of-two size via Lanczos
    res_channels: List[np.ndarray] = []
    for ch in range(q_hv.shape[2]):
        ch_img = Image.fromarray(q_hv[..., ch], mode="F").resize((orig_w, orig_h), Image.Resampling.LANCZOS)
        res_channels.append(np.asarray(ch_img, dtype=np.float32))
    res_stack = _polish_periodic_edge(np.stack(res_channels, axis=-1), half_width=2)

    rgb_out = np.clip(res_stack[..., :3], 0.0, 255.0)
    h_out = np.clip(res_stack[..., 3] / 255.0, 0.0, 1.0) if height_f is not None else None
    return rgb_out, h_out


def _edge_seam_rmse(arr: np.ndarray) -> Tuple[float, float]:
    """Return (left_right_rmse, top_bottom_rmse) across RGB or 2D scalar channels."""
    data = arr[..., :3] if arr.ndim == 3 else arr
    d_lr = data[:, 0].astype(np.float32) - data[:, -1].astype(np.float32)
    d_tb = data[0, :].astype(np.float32) - data[-1, :].astype(np.float32)
    return float(np.sqrt(np.mean(d_lr * d_lr))), float(np.sqrt(np.mean(d_tb * d_tb)))


def _polish_periodic_edge(stack: np.ndarray, half_width: int = 3) -> np.ndarray:
    """Apply a tiny 3px periodic seam-continuity polish on row/col 0..-1 without blurring the 64px border."""
    out = stack.copy()
    for k in range(half_width):
        # Symmetric raised-cosine ramp: w=0.85 at exact wrap seam (k=0), tapering to 0 at k=half_width
        w_blend = 0.85 * (1.0 - (k + 0.25) / float(half_width + 0.25))
        r_top = out[k, :, :].copy()
        r_bot = out[-(k + 1), :, :].copy()
        avg_tb = 0.5 * (r_top + r_bot)
        out[k, :, :] = r_top * (1.0 - w_blend) + avg_tb * w_blend
        out[-(k + 1), :, :] = r_bot * (1.0 - w_blend) + avg_tb * w_blend

        c_left = out[:, k, :].copy()
        c_right = out[:, -(k + 1), :].copy()
        avg_lr = 0.5 * (c_left + c_right)
        out[:, k, :] = c_left * (1.0 - w_blend) + avg_lr * w_blend
        out[:, -(k + 1), :] = c_right * (1.0 - w_blend) + avg_lr * w_blend
    return out


def _rigid_multipatch_anti_repeat(
    stack: np.ndarray,
    height_idx: Optional[int],
    alpha_idx: Optional[int],
    seed: int,
    is_vertical_bark: bool,
) -> np.ndarray:
    """Zero-distortion rigid multi-patch height-guided synthesis breaking 2x2 / half-period repeats.

    Combines 4 strictly rigid (unwarped, unstretched) copies of the tile across
    organic anti-symmetric periodic Voronoi patches using sharp LB_HEIGHT_BLEND
    crevice-following transitions so every cobble, leaf, and bark furrow retains
    100% native geometry and pixel sharpness.
    """
    h, w, _ = stack.shape
    if is_vertical_bark:
        # Keep bark strictly vertical (0 deg) with prime non-half-period shifts
        copies = [
            stack,
            np.roll(np.roll(stack, int(h * 0.29), axis=0), int(w * 0.37), axis=1),
            np.roll(np.roll(stack, int(h * 0.67), axis=0), int(w * 0.19), axis=1),
            np.roll(np.roll(stack, int(h * 0.41), axis=0), int(w * 0.73), axis=1),
        ]
    else:
        # Rigid 0/90/180/270-degree rotations + prime shifts destroy all 2x2 / (H/2, W/2) lags
        copies = [
            stack,
            np.roll(np.roll(np.rot90(stack, k=1, axes=(0, 1)), int(h * 0.29), axis=0), int(w * 0.63), axis=1),
            np.roll(np.roll(np.rot90(stack, k=2, axes=(0, 1)), int(h * 0.67), axis=0), int(w * 0.23), axis=1),
            np.roll(np.roll(np.rot90(stack, k=3, axes=(0, 1)), int(h * 0.43), axis=0), int(w * 0.81), axis=1),
        ]

    # Build 12 jittered periodic Voronoi sites on [0, 1)^2 with anti-symmetric copy assignments:
    # sites are arranged in 6 non-overlapping half-offset pairs where (y, x) and (y+0.5, x+0.5)
    # ALWAYS map to distinct rigid copies, eliminating (H/2, W/2) & 2x2 autocorrelation cleanly!
    rng = np.random.default_rng(seed + 41)
    base_sites = [
        (0.11, 0.14, 0, 1),
        (0.14, 0.44, 2, 3),
        (0.39, 0.19, 3, 2),
        (0.37, 0.46, 1, 0),
        (0.24, 0.76, 0, 2),
        (0.73, 0.22, 1, 3),
    ]
    sites_y: List[float] = []
    sites_x: List[float] = []
    sites_c: List[int] = []
    for by, bx, c_a, c_b in base_sites:
        jy = float(rng.uniform(-0.04, 0.04))
        jx = float(rng.uniform(-0.04, 0.04))
        y1, x1 = (by + jy) % 1.0, (bx + jx) % 1.0
        # Antipodal partner with independent jitter and guaranteed different copy label
        jy2 = float(rng.uniform(-0.05, 0.05))
        jx2 = float(rng.uniform(-0.05, 0.05))
        y2, x2 = (by + 0.50 + jy2) % 1.0, (bx + 0.50 + jx2) % 1.0
        sites_y.extend([y1, y2])
        sites_x.extend([x1, x2])
        sites_c.extend([c_a, c_b])

    # Organic period-1 domain wobble applied ONLY to patch boundaries (never to texture pixels!)
    wob_y = (_periodic_fbm((h, w), (2, 2), octaves=3, persistence=0.52, seed=seed + 53) - 0.5) * 0.075
    wob_x = (_periodic_fbm((h, w), (2, 2), octaves=3, persistence=0.52, seed=seed + 59) - 0.5) * 0.075
    yy = (np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None] + wob_y) % 1.0
    xx = (np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :] + wob_x) % 1.0

    # Per-copy proximity score (-nearest torus distance to a site owned by copy k)
    min_d = [np.full((h, w), 10.0, dtype=np.float32) for _ in range(4)]
    for sy, sx, cid in zip(sites_y, sites_x, sites_c):
        dy = np.abs(yy - sy)
        dx = np.abs(xx - sx)
        dy = np.minimum(dy, 1.0 - dy)
        dx = np.minimum(dx, 1.0 - dx)
        # Elongate bark patches vertically so seams run naturally along vertical furrows
        if is_vertical_bark:
            dist = np.sqrt((dy * 0.65) ** 2 + (dx * 1.25) ** 2)
        else:
            dist = np.sqrt(dy * dy + dx * dx)
        np.minimum(min_d[cid], dist, out=min_d[cid])

    # Height-guided sharp seam selection (LB_HEIGHT_BLEND routes seams strictly through crevices!)
    logits: List[np.ndarray] = []
    for cid in range(4):
        cp = copies[cid]
        if height_idx is not None:
            hk = cp[..., height_idx] / 255.0
        elif alpha_idx is not None:
            hk = cp[..., alpha_idx] / 255.0
        else:
            hk = (0.2126 * cp[..., 0] + 0.7152 * cp[..., 1] + 0.0722 * cp[..., 2]) / 255.0
        logits.append(-min_d[cid] + 0.085 * hk)

    logit_arr = np.stack(logits, axis=0)  # (4, H, W)
    max_l = np.max(logit_arr, axis=0, keepdims=True)
    # Sharp temperature tau=0.008 produces ~4-6px crevice-following seams with zero ghosting!
    exps = np.exp(np.clip((logit_arr - max_l) / 0.008, -40.0, 0.0))
    weights = exps / np.maximum(np.sum(exps, axis=0, keepdims=True), 1e-8)

    out = np.zeros_like(stack, dtype=np.float32)
    for cid in range(4):
        out += weights[cid][..., None] * copies[cid]
    return out


def _pack_tile_stack(
    rgb_f: np.ndarray,
    height_f: Optional[np.ndarray],
    alpha_u8: Optional[np.ndarray],
) -> Tuple[np.ndarray, Optional[int], Optional[int]]:
    channels = [rgb_f[..., 0], rgb_f[..., 1], rgb_f[..., 2]]
    h_idx: Optional[int] = None
    a_idx: Optional[int] = None
    if height_f is not None:
        h_idx = len(channels)
        channels.append(height_f * 255.0)
    if alpha_u8 is not None:
        a_idx = len(channels)
        channels.append(alpha_u8.astype(np.float32))
    return np.stack(channels, axis=-1).astype(np.float32), h_idx, a_idx


def _unpack_tile_stack(
    stack: np.ndarray,
    h_idx: Optional[int],
    a_idx: Optional[int],
) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray]]:
    rgb_f = stack[..., :3]
    height_f = np.clip(stack[..., h_idx] / 255.0, 0.0, 1.0).astype(np.float32) if h_idx is not None else None
    alpha_u8 = np.clip(np.rint(stack[..., a_idx]), 0.0, 255.0).astype(np.uint8) if a_idx is not None else None
    return rgb_f, height_f, alpha_u8


def repair_seamless_tile_pair(
    rgb_u8: np.ndarray,
    height_f: Optional[np.ndarray],
    alpha_u8: Optional[np.ndarray],
    spec: PbrMaterialSpec,
) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray], str]:
    """Jointly repair border seam blur, 2x2 / half-period repeats, mirror symmetry & edge RMSE.

    Operates identically across RGB, linear height, and optional Alpha so all maps
    stay 100% pixel-registered and 4-way seamless with zero geometric distortion.
    """
    rgb_f = rgb_u8[..., :3].astype(np.float32)
    lum0 = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]
    lap_r, min_edge, ac_p, mir = _compute_tile_diagnostics(lum0)
    notes: List[str] = []

    # Check height map border sharpness too (T_Rock_Mountain_H had lap=0.63 while _D had 0.69)
    h_lap_r, h_min_edge = 1.0, 1.0
    if height_f is not None:
        h_lap_r, h_min_edge, _, _ = _compute_tile_diagnostics(height_f * 255.0)

    # 1. Repair blurry 64px cross-fade border bands via joint DP minimum-error seam re-tiling
    if lap_r < 0.75 or min_edge < 0.70 or h_lap_r < 0.75 or h_min_edge < 0.70:
        rgb_f, height_f = _repair_border_seam_blur_quilt(rgb_f, height_f, crop_px=76, overlap_px=160)
        notes.append(f"dp_quilt(lap {lap_r:.2f}/{h_lap_r:.2f})")

    # Recompute diagnostics after border repair
    lum1 = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]
    lap_r, min_edge, ac_p, mir = _compute_tile_diagnostics(lum1)
    if alpha_u8 is not None:
        _, _, ac_a, mir_a = _compute_tile_diagnostics(alpha_u8.astype(np.float32))
        ac_p = max(ac_p, ac_a)
        mir = max(mir, mir_a)

    # 2. Break internal 2x2 / half-period repetition via zero-distortion rigid multi-patch synthesis
    if ac_p > 0.36 or mir > 0.40:
        stack, h_idx, a_idx = _pack_tile_stack(rgb_f, height_f, alpha_u8)
        seed = spec.repair_seed or 13001
        stack = _rigid_multipatch_anti_repeat(
            stack,
            height_idx=h_idx,
            alpha_idx=a_idx,
            seed=seed,
            is_vertical_bark=spec.is_vertical_bark,
        )
        stack = np.clip(_polish_periodic_edge(stack, half_width=3), 0.0, 255.0)
        rgb_f, height_f, alpha_u8 = _unpack_tile_stack(stack, h_idx, a_idx)

        lum2 = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]
        lap_f, _, ac_f, mir_f = _compute_tile_diagnostics(lum2)
        notes.append(f"rigid_multipatch(ac {ac_p:.2f}->{ac_f:.2f}, mir->{mir_f:.2f}, lap={lap_f:.2f})")

    # 3. Guarantee tight opposite-edge RMSE <= 9.0 across RGB, Height, and Alpha (prevents > 12 RMSE on _D/_N/_ORM)
    lr_rgb, tb_rgb = _edge_seam_rmse(rgb_f)
    lr_h, tb_h = _edge_seam_rmse(height_f * 255.0) if height_f is not None else (0.0, 0.0)
    lr_a, tb_a = _edge_seam_rmse(alpha_u8.astype(np.float32)) if alpha_u8 is not None else (0.0, 0.0)
    if max(lr_rgb, tb_rgb, lr_h, tb_h, lr_a, tb_a) > 8.5:
        stack_e, h_idx_e, a_idx_e = _pack_tile_stack(rgb_f, height_f, alpha_u8)
        p_stack = np.clip(_polish_periodic_edge(stack_e, half_width=3), 0.0, 255.0)
        rgb_f, height_f, alpha_u8 = _unpack_tile_stack(p_stack, h_idx_e, a_idx_e)
        notes.append("edge_polish")

    rgb_out_u8 = np.clip(np.rint(rgb_f), 0.0, 255.0).astype(np.uint8)
    return rgb_out_u8, height_f, alpha_u8, ", ".join(notes)


def _prepare_cutout_height(height: np.ndarray, opaque: np.ndarray) -> np.ndarray:
    """Nearest-neighbor dilate opaque height across a 6px mip gutter, then fade to 0.5.

    Prevents sharp cliff artifacts in Gaussian normals and horizon AO along alpha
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
    shadow_ao_transfer: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Derive linear 8-bit RGB _ORM (R=Horizon AO, G=Cavity Roughness, B=Metallic/Lamina)."""
    mode = "wrap" if spec.seamless else "nearest"
    h_f = np.asarray(height, dtype=np.float32)

    # 1. Multi-radius 8-direction horizon-integrated AO combined with micro/meso cavity
    ao_horizon = compute_horizon_ao(h_f, seamless=spec.seamless, height_scale=18.0)
    h_micro = ndimage.gaussian_filter(h_f, sigma=1.6, mode=mode)
    h_meso = ndimage.gaussian_filter(h_f, sigma=9.0, mode=mode)
    cav_micro = np.clip(h_micro - h_f, 0.0, 1.0)
    cav_meso = np.clip(h_meso - h_f, 0.0, 1.0)

    ao = 1.0 - spec.ao_strength * (0.72 * (1.0 - ao_horizon) + 1.45 * cav_micro + 1.10 * cav_meso)
    # Multiply in crevice shadow depth transferred out of _D by the delighter (PB-03)
    if shadow_ao_transfer is not None:
        ao = ao * (0.45 + 0.55 * shadow_ao_transfer)
    ao = np.clip(ao, spec.ao_min, 1.0)

    # 2. Micro-cavity roughness modulation: recessed micro-cavities read rougher; worn crests smoother
    h_term = (1.0 - h_f) if spec.rough_invert_height else h_f
    cavity_rough_boost = np.clip(2.4 * cav_micro + 1.2 * cav_meso + 0.35 * (1.0 - ao_horizon), 0.0, 1.0)
    if albedo_rgb is not None:
        lum = (
            0.2126 * albedo_rgb[..., 0]
            + 0.7152 * albedo_rgb[..., 1]
            + 0.0722 * albedo_rgb[..., 2]
        )
        ref_lum = float(np.mean(lum[opaque_mask])) if (opaque_mask is not None and np.any(opaque_mask)) else float(np.mean(lum))
        lum_norm = np.clip((lum - ref_lum) * 0.6 + 0.5, 0.0, 1.0)
        rough_t = np.clip(0.50 * h_term + 0.28 * cavity_rough_boost + 0.22 * (1.0 - lum_norm), 0.0, 1.0)
    else:
        rough_t = np.clip(0.65 * h_term + 0.35 * cavity_rough_boost, 0.0, 1.0)

    rough = spec.rough_min + (spec.rough_max - spec.rough_min) * rough_t

    # Per-quadrant roughness calibration for ART-017 mixed T_Woodland_Debris 2x2 atlas:
    # TL = woodland fern, TR = mossy timber bark/endgrain, BL = mossy limestone, BR = water-worn river cobbles
    if spec.debris_quadrant_roughness:
        hh, ww = h_f.shape
        hy, hx = hh // 2, ww // 2
        rough = np.empty_like(h_f, dtype=np.float32)
        rough[:hy, :hx] = 0.50 + 0.24 * rough_t[:hy, :hx]  # TL: fern frond
        rough[:hy, hx:] = 0.74 + 0.20 * rough_t[:hy, hx:]  # TR: mossy timber log
        rough[hy:, :hx] = 0.64 + 0.24 * rough_t[hy:, :hx]  # BL: mossy limestone stone
        rough[hy:, hx:] = 0.42 + 0.28 * rough_t[hy:, hx:]  # BR: smooth river cobbles

    # Bamboo culm region U in [0.00, 0.25] has smoother waxy culm sheen
    if spec.bamboo_culm_gloss:
        w = h_f.shape[1]
        culm_end = int(round(w * 0.25))
        culm_rough = 0.38 + 0.18 * rough_t[:, :culm_end]
        rough[:, :culm_end] = culm_rough

    if opaque_mask is not None and not np.all(opaque_mask) and np.any(opaque_mask):
        ao = _dilate_nearest_2d(ao.astype(np.float32), opaque_mask)
        rough = _dilate_nearest_2d(rough.astype(np.float32), opaque_mask)

    rough = np.clip(rough, 0.04, 0.99)

    # 3. Channel B: strict dielectric metallic (0) on opaque surfaces; leaf-lamina transmission on botanical cutouts
    if spec.encode_lamina_transmission and albedo_rgb is not None:
        if spec.debris_quadrant_roughness:
            # T_Woodland_Debris: ONLY TL fern cutout quadrant carries lamina transmission; TR/BL/BR solids stay B=0!
            hh, ww = h_f.shape
            hy, hx = hh // 2, ww // 2
            b_chan = np.zeros_like(h_f, dtype=np.float32)
            tl_mask = opaque_mask[:hy, :hx] if opaque_mask is not None else None
            b_chan[:hy, :hx] = compute_leaf_lamina_transmission(albedo_rgb[:hy, :hx], tl_mask, h_f[:hy, :hx])
        else:
            b_chan = compute_leaf_lamina_transmission(albedo_rgb, opaque_mask, h_f)
    else:
        b_chan = np.full_like(h_f, np.clip(spec.metallic_val, 0.0, 1.0), dtype=np.float32)

    orm = np.stack(
        [
            np.clip(np.rint(ao * 255.0), 0.0, 255.0),
            np.clip(np.rint(rough * 255.0), 0.0, 255.0),
            np.clip(np.rint(b_chan * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    if spec.seamless:
        lr_o, tb_o = _edge_seam_rmse(orm)
        if max(lr_o, tb_o) > 9.0:
            orm = np.clip(
                np.rint(_polish_periodic_edge(orm.astype(np.float32), half_width=2)),
                0.0,
                255.0,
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
    shadow_ao_transfer: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Derive float32 4-octave DirectX -Y _N and horizon-AO/lamina _ORM for T_Leaf_Pine_D."""
    rgb = rgba_u8[..., :3].astype(np.float32) / 255.0
    alpha = rgba_u8[..., 3].astype(np.float32) / 255.0

    height, opaque = _derive_cutout_foliage_height(
        rgb, alpha, pillow_radius_px=38.0, hi_sigma=3.0, mid_sigma=22.0
    )
    normal_rgb = height_to_directx_normal(height, spec.normal_strength, seamless=False)

    # Multi-radius horizon AO & calibrated needle vs woody-twig roughness
    ao_horizon = compute_horizon_ao(height, seamless=False, height_scale=16.0)
    h_small = ndimage.gaussian_filter(height, sigma=2.0, mode="nearest")
    h_large = ndimage.gaussian_filter(height, sigma=14.0, mode="nearest")
    cav_fine = np.clip(h_small - height, 0.0, 1.0)
    cav_broad = np.clip(h_large - height, 0.0, 1.0)

    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    lo, hi = (float(v) for v in np.percentile(lum[opaque], (5.0, 95.0))) if np.any(opaque) else (0.0, 1.0)
    lum_norm = np.clip((lum - lo) / max(hi - lo, 1e-4), 0.0, 1.0)

    ao = 1.0 - spec.ao_strength * (0.68 * (1.0 - ao_horizon) + 1.45 * cav_fine + 1.15 * cav_broad + 0.22 * (1.0 - lum_norm))
    if shadow_ao_transfer is not None:
        ao = ao * (0.45 + 0.55 * shadow_ao_transfer)
    ao = np.clip(ao, spec.ao_min, 1.0)

    cavity_r = np.clip(2.0 * cav_fine + 1.0 * cav_broad + 0.30 * (1.0 - ao_horizon), 0.0, 1.0)
    rough_t = np.clip(0.46 * (1.0 - height) + 0.24 * cavity_r + 0.30 * (1.0 - lum_norm), 0.0, 1.0)
    rough = spec.rough_min + (spec.rough_max - spec.rough_min) * rough_t

    # Warm brown woody pine branches inside boughs read rougher and opaque (zero lamina transmission)
    woody = opaque & (rgb[..., 0] > rgb[..., 1] * 0.92) & (rgb[..., 0] > rgb[..., 2] * 1.15)
    woody_mask = ndimage.gaussian_filter(woody.astype(np.float32), sigma=1.2, mode="nearest")
    rough = rough * (1.0 - woody_mask) + np.clip(0.76 + 0.10 * rough_t, 0.74, 0.88) * woody_mask

    lamina = compute_leaf_lamina_transmission(rgb, opaque, height) * np.clip(1.0 - woody_mask, 0.0, 1.0)

    # Nearest-neighbor dilate AO, roughness, and lamina transmission into transparent gutter
    ao_dil = _dilate_nearest_2d(ao.astype(np.float32), opaque)
    rough_dil = _dilate_nearest_2d(np.clip(rough, 0.04, 0.99).astype(np.float32), opaque)
    lamina_dil = _dilate_nearest_2d(np.clip(lamina, 0.0, 1.0).astype(np.float32), opaque)

    orm_rgb = np.stack(
        [
            np.clip(np.rint(ao_dil * 255.0), 0.0, 255.0),
            np.clip(np.rint(rough_dil * 255.0), 0.0, 255.0),
            np.clip(np.rint(lamina_dil * 255.0), 0.0, 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    return normal_rgb, orm_rgb


def pack_bamboo_atlas_maps(
    rgba_u8: np.ndarray,
    spec: PbrMaterialSpec,
    shadow_ao_transfer: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Derive float32 4-octave DirectX -Y _N and horizon-AO/lamina _ORM for T_Bamboo_CulmLeaf_D.

    Left strip U in [0.00, 0.25] (x < 512): seamless vertical culm with 6 buff-ivory
    nodal rings and fine vertical bamboo fiber striations (opaque culm -> B=0).
    Right region U in [0.25, 1.00] (x >= 512): 3 lance-leaf cutout sprays with
    leaf-lamina transmission encoded in B.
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
    culm_normal = height_to_directx_normal(culm_height, strength=7.8, seamless=True)

    culm_ao_h = compute_horizon_ao(culm_height, seamless=True, height_scale=15.0)
    c_small = ndimage.gaussian_filter(culm_height, sigma=2.5, mode="wrap")
    c_broad = ndimage.gaussian_filter(culm_height, sigma=12.0, mode="wrap")
    culm_cav = np.clip(c_small - culm_height, 0.0, 1.0) + 0.7 * np.clip(c_broad - culm_height, 0.0, 1.0)
    culm_ao = np.clip(1.0 - 0.42 * (1.0 - culm_ao_h) - 0.35 * culm_cav - 0.12 * (1.0 - culm_lum_norm), 0.50, 1.0)
    if shadow_ao_transfer is not None:
        culm_ao = np.clip(culm_ao * (0.45 + 0.55 * shadow_ao_transfer[:, :culm_w]), 0.48, 1.0)
    culm_rough = np.clip(
        (0.34 + 0.12 * (1.0 - culm_lum_norm)) * (1.0 - node_ridge)
        + (0.60 + 0.14 * (1.0 - culm_lum_norm)) * node_ridge,
        0.30,
        0.78,
    )
    culm_b = np.zeros((h, culm_w), dtype=np.float32)

    # --- 2. Lance-leaf sprays (x in [culm_w, w)) ---
    leaf_rgb = rgb[:, culm_w:]
    leaf_alpha = alpha[:, culm_w:]
    leaf_height, leaf_opaque = _derive_cutout_foliage_height(
        leaf_rgb, leaf_alpha, pillow_radius_px=26.0, hi_sigma=2.6, mid_sigma=18.0
    )
    leaf_normal = height_to_directx_normal(leaf_height, strength=spec.normal_strength, seamless=False)

    leaf_ao_h = compute_horizon_ao(leaf_height, seamless=False, height_scale=15.0)
    l_small = ndimage.gaussian_filter(leaf_height, sigma=2.0, mode="nearest")
    l_large = ndimage.gaussian_filter(leaf_height, sigma=12.0, mode="nearest")
    l_cav_f = np.clip(l_small - leaf_height, 0.0, 1.0)
    l_cav_b = np.clip(l_large - leaf_height, 0.0, 1.0)

    leaf_lum = 0.2126 * leaf_rgb[..., 0] + 0.7152 * leaf_rgb[..., 1] + 0.0722 * leaf_rgb[..., 2]
    llo, lhi = (float(v) for v in np.percentile(leaf_lum[leaf_opaque], (5.0, 95.0))) if np.any(leaf_opaque) else (0.0, 1.0)
    leaf_lum_norm = np.clip((leaf_lum - llo) / max(lhi - llo, 1e-4), 0.0, 1.0)

    leaf_ao = 1.0 - spec.ao_strength * (0.68 * (1.0 - leaf_ao_h) + 1.40 * l_cav_f + 1.10 * l_cav_b + 0.22 * (1.0 - leaf_lum_norm))
    if shadow_ao_transfer is not None:
        leaf_ao = leaf_ao * (0.45 + 0.55 * shadow_ao_transfer[:, culm_w:])
    leaf_ao = np.clip(leaf_ao, spec.ao_min, 1.0)

    leaf_cav_r = np.clip(2.0 * l_cav_f + 1.0 * l_cav_b + 0.30 * (1.0 - leaf_ao_h), 0.0, 1.0)
    leaf_rough_t = np.clip(0.45 * (1.0 - leaf_height) + 0.25 * leaf_cav_r + 0.30 * (1.0 - leaf_lum_norm), 0.0, 1.0)
    leaf_rough = spec.rough_min + (spec.rough_max - spec.rough_min) * leaf_rough_t

    leaf_lamina = compute_leaf_lamina_transmission(leaf_rgb, leaf_opaque, leaf_height)

    leaf_ao_dil = _dilate_nearest_2d(leaf_ao.astype(np.float32), leaf_opaque)
    leaf_rough_dil = _dilate_nearest_2d(np.clip(leaf_rough, 0.04, 0.99).astype(np.float32), leaf_opaque)
    leaf_lamina_dil = _dilate_nearest_2d(np.clip(leaf_lamina, 0.0, 1.0).astype(np.float32), leaf_opaque)

    # --- 3. Combine culm & leaf regions ---
    normal_rgb = np.concatenate([culm_normal, leaf_normal], axis=1)
    ao_full = np.concatenate([culm_ao, leaf_ao_dil], axis=1)
    rough_full = np.concatenate([culm_rough, leaf_rough_dil], axis=1)
    b_full = np.concatenate([culm_b, leaf_lamina_dil], axis=1)

    orm_rgb = np.stack(
        [
            np.clip(np.rint(ao_full * 255.0), 0.0, 255.0),
            np.clip(np.rint(rough_full * 255.0), 0.0, 255.0),
            np.clip(np.rint(b_full * 255.0), 0.0, 255.0),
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
    opaque = alpha >= 128
    h, w = opaque.shape
    if name == "T_Leaf_Pine":
        quads = {
            "TL": float(opaque[: h // 2, : w // 2].mean() * 100.0),
            "TR": float(opaque[: h // 2, w // 2 :].mean() * 100.0),
            "BL": float(opaque[h // 2 :, : w // 2].mean() * 100.0),
            "BR": float(opaque[h // 2 :, w // 2 :].mean() * 100.0),
        }
        min_q = min(quads.values())
        if min_q < 28.0:
            raise ValueError(f"T_Leaf_Pine_D.png: quadrant opaque fill {quads} below 28% airy minimum.")
        return f"fill TL={quads['TL']:.1f}% TR={quads['TR']:.1f}% BL={quads['BL']:.1f}% BR={quads['BR']:.1f}%"
    if name == "T_Bamboo_CulmLeaf":
        culm_w = int(round(w * 0.25))
        culm_fill = float(opaque[:, :culm_w].mean() * 100.0)
        if culm_fill < 99.5:
            raise ValueError(f"T_Bamboo_CulmLeaf_D.png: culm strip fill {culm_fill:.1f}% < 99.5%.")
        s1 = float(opaque[: int(h * 0.34), culm_w:].mean() * 100.0)
        s2 = float(opaque[int(h * 0.34) : int(h * 0.67), culm_w:].mean() * 100.0)
        s3 = float(opaque[int(h * 0.67) :, culm_w:].mean() * 100.0)
        if min(s1, s2, s3) < 22.0:
            raise ValueError(
                f"T_Bamboo_CulmLeaf_D.png: spray opaque fill S1={s1:.1f}% S2={s2:.1f}% S3={s3:.1f}% below 22% airy minimum."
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

    # --- R: Macro snow accumulation breakup (mid-scale non-harmonic prime periods -> autocorr << 0.42 & mirror << 0.45) ---
    snow_macro = _periodic_fbm(shape, (5, 7), octaves=5, persistence=0.56, seed=101203)
    snow_med = _periodic_fbm(shape, (9, 11), octaves=4, persistence=0.56, seed=101204)
    snow_worley = _periodic_worley(shape, cells=9, seed=101205)
    wy_idx = np.rint((yy + 0.085 * warp_y + 0.13) * h).astype(np.int32) % h
    wx_idx = np.rint((xx + 0.085 * warp_x + 0.29) * w).astype(np.int32) % w
    snow_warped = snow_macro[wy_idx, wx_idx]
    r_raw = 0.44 * snow_warped + 0.30 * np.roll(snow_med, 193, axis=1) + 0.26 * np.roll(snow_worley, 311, axis=0)
    r = 0.02 + 0.96 * _normalize_01(r_raw, 0.5, 99.5)

    # --- G: Wet variation for Rain surface sheen ---
    puddle_fbm = _periodic_fbm(shape, (5, 7), octaves=5, persistence=0.55, seed=101206)
    puddle_cells = 1.0 - _periodic_worley(shape, cells=9, seed=101207)
    puddle_detail = _periodic_fbm(shape, (13, 15), octaves=3, persistence=0.55, seed=101208)
    g_raw = 0.46 * puddle_fbm[wy_idx, wx_idx] + 0.32 * np.roll(puddle_cells, 251, axis=1) + 0.22 * puddle_detail
    g_norm = _normalize_01(g_raw, 1.0, 99.0)
    g_curved = g_norm * g_norm * (3.0 - 2.0 * g_norm)
    g = 0.03 + 0.94 * (0.65 * g_curved + 0.35 * g_norm)

    # --- B: Crisp organic wind-sculpted snow micro-drift relief height field ---
    dw_x1 = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=101209) - 0.5
    dw_y1 = _periodic_fbm(shape, (3, 3), octaves=4, persistence=0.52, seed=101210) - 0.5
    dw_x2 = _periodic_fbm(shape, (5, 7), octaves=3, persistence=0.50, seed=101211) - 0.5
    dw_y2 = _periodic_fbm(shape, (7, 5), octaves=3, persistence=0.50, seed=101212) - 0.5

    sastrugi_base = _periodic_fbm(shape, (5, 11), octaves=5, persistence=0.54, seed=101213)
    ux1 = xx + 0.14 * dw_x1 + 0.045 * dw_x2 + 0.19
    uy1 = yy + 0.12 * dw_y1 + 0.040 * dw_y2 + 0.07
    drift_primary = _warp_sample_periodic(sastrugi_base, ux1, uy1)
    ridge_primary = (1.0 - np.abs(2.0 * drift_primary - 1.0)) ** 1.35

    ripple_base = _periodic_fbm(shape, (9, 23), octaves=4, persistence=0.52, seed=101214)
    ux2 = xx + 0.09 * dw_y1 - 0.05 * dw_x2 + 0.37
    uy2 = yy - 0.09 * dw_x1 + 0.05 * dw_y2 + 0.23
    drift_secondary = _warp_sample_periodic(ripple_base, ux2, uy2)
    ridge_secondary = (1.0 - np.abs(2.0 * drift_secondary - 1.0)) ** 1.25

    bank_pillow = _periodic_fbm(shape, (3, 5), octaves=4, persistence=0.52, seed=101215)
    crust_fine = _periodic_fbm(shape, (27, 29), octaves=4, persistence=0.55, seed=101216)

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


def _periodic_gaussian_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Exact 4-way periodic 2D Gaussian low-pass filter via rfft2 (zero edge seams)."""
    if sigma <= 0.0:
        return arr.astype(np.float32, copy=True)
    h, w = arr.shape
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :]
    g_hat = np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (fy * fy + fx * fx))
    return np.fft.irfft2(np.fft.rfft2(arr.astype(np.float32)) * g_hat, s=(h, w)).astype(np.float32)


def generate_puddle_noise_map(dst_path: Path) -> None:
    """ART-010 (REM1): 1024x1024 8-bit RGB seamless smooth low-frequency rain-puddle basin mask.

    Pass 1 Remediation (AR-P1-01):
      - Replaces high-frequency 14-18 cell Worley/fBM speckle noise (which created flat paint-drop
        dots across grass and slopes in rain) with smooth, low-frequency broad organic puddle
        basins while staying strictly 4-way seamless and passing LINT-ART-03/04 autocorrelation.

    Channels (linear, sRGB off, Masks compression, 4-way seamless):
      - R: Smooth broad organic macro puddle depression/pooling basins (low-freq domain-warped)
           so shallow reflective rain puddles form coherent natural depressions and shrink smoothly
           inward during post-rain drying (EC-18, AC-034).
      - G: Broad smooth damp capillary margin & gentle wet-runoff sheen around puddle basins.
      - B: Soft low-mid frequency secondary pooling catchment variation (zero speckle dots).
    """
    shape = (1024, 1024)
    h, w = shape
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    # Gentle low-frequency periodic domain warp (broad organic puddle shapes, zero speckles, low autocorr)
    warp_x = _periodic_fbm(shape, (3, 4), octaves=3, persistence=0.45, seed=102101) - 0.5
    warp_y = _periodic_fbm(shape, (4, 3), octaves=3, persistence=0.45, seed=102102) - 0.5

    # R: Smooth broad organic puddle basins (~160-240 px depressions, zero high-freq paint-drop speckles!)
    macro_a = _periodic_fbm(shape, (4, 5), octaves=3, persistence=0.44, seed=102103)
    macro_b = _periodic_fbm(shape, (5, 4), octaves=3, persistence=0.42, seed=102104)
    basin_soft = _periodic_worley(shape, cells=5, seed=102105)

    warped_a = _warp_sample_periodic(macro_a, xx + 0.085 * warp_x, yy + 0.085 * warp_y)
    warped_b = _warp_sample_periodic(macro_b, xx - 0.070 * warp_y, yy + 0.070 * warp_x)
    warped_basin = _warp_sample_periodic(basin_soft, xx + 0.060 * warp_x, yy - 0.060 * warp_y)

    r_raw = 0.42 * warped_a + 0.30 * warped_b + 0.28 * warped_basin
    # Low-pass periodic blur removes any fine-grain speckle from the puddle pooling mask
    r_smooth_lp = _periodic_gaussian_blur(r_raw, sigma=4.5)
    r_norm = _normalize_01(r_smooth_lp, 1.5, 98.5)
    # Broad smooth basin plateau with clean gradual drying slope (zero dotted speckles!)
    r_curve = r_norm * r_norm * (3.0 - 2.0 * r_norm)
    r = 0.02 + 0.96 * (0.68 * r_curve + 0.32 * r_norm)

    # G: Organic asymmetric wet-runoff sheen & capillary damp rim (independent frequencies -> low autocorr/mirror)
    runoff_a = _periodic_fbm(shape, (7, 9), octaves=4, persistence=0.50, seed=102116)
    runoff_b = _periodic_worley(shape, cells=7, seed=102127)
    runoff_w = _warp_sample_periodic(runoff_a, xx + 0.08 * warp_x, yy + 0.09 * warp_y)
    g_raw = _periodic_gaussian_blur(0.68 * runoff_w + 0.32 * runoff_b, sigma=1.6)
    g = 0.04 + 0.92 * _normalize_01(g_raw, 1.5, 98.5)

    # B: Gentle low-mid frequency secondary pooling catchment (cells=8 instead of speckled 14..18)
    sec_worley = _periodic_worley(shape, cells=8, seed=102108)
    sec_fbm = _periodic_fbm(shape, (8, 9), octaves=3, persistence=0.48, seed=102109)
    b_raw = _periodic_gaussian_blur(0.50 * sec_worley + 0.50 * sec_fbm, sigma=1.8)
    b = 0.04 + 0.92 * _normalize_01(b_raw, 1.5, 98.5)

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

    # Blend subtle fine crystalline snow-grain float32 Gaussian derivative so facets sit in natural snow crust
    grain_h = _periodic_fbm(shape, (32, 32), octaves=3, persistence=0.55, seed=103302)
    gx = ndimage.gaussian_filter(grain_h, sigma=1.0, order=(0, 1), mode="wrap")
    gy = ndimage.gaussian_filter(grain_h, sigma=1.0, order=(1, 0), mode="wrap")
    nx_mix = 0.84 * nx_f + 0.16 * (-gx * 4.5)
    ny_mix = 0.84 * ny_f + 0.16 * (-gy * 4.5)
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
    lr, tb = _edge_seam_rmse(arr)
    if lr > max_diff or tb > max_diff:
        raise ValueError(
            f"{rel_path}: seamless edge RMSE exceeds {max_diff} (LR={lr:.2f}, TB={tb:.2f})"
        )
    if arr.ndim == 3 and arr.shape[2] == 4:
        lr_a, tb_a = _edge_seam_rmse(arr[..., 3])
        if lr_a > max_diff or tb_a > max_diff:
            raise ValueError(
                f"{rel_path}: seamless alpha edge RMSE exceeds {max_diff} (LR_A={lr_a:.2f}, TB_A={tb_a:.2f})"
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


def _load_albedo_source(d_src: Path, expected_size: Tuple[int, int], expected_mode: str) -> np.ndarray:
    """Load and verify a Designer source albedo texture."""
    if not d_src.is_file():
        raise FileNotFoundError(f"Missing Designer source texture: {d_src}")
    with Image.open(d_src) as im_d:
        if im_d.size != expected_size:
            raise ValueError(f"{d_src.name}: size {im_d.size} != expected {expected_size}")
        if im_d.mode != expected_mode:
            raise ValueError(f"{d_src.name}: mode {im_d.mode} != expected {expected_mode}")
        return np.asarray(im_d, dtype=np.uint8)


def _render_raking_light_normal(normal_rgb: np.ndarray) -> np.ndarray:
    """Render a neutral clay raking-light Lambert shade from a DirectX (-Y) normal map."""
    n = (normal_rgb.astype(np.float32) / 255.0) * 2.0 - 1.0
    # Convert DirectX (-Y) to shading frame (+Y up)
    nx, ny, nz = n[..., 0], -n[..., 1], n[..., 2]
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx, ny, nz = nx * inv, ny * inv, nz * inv
    # Raking warm-key light from upper-left (-0.65, 0.50, 0.57) + soft sky fill
    lx, ly, lz = -0.65, 0.50, 0.57
    ndotl = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    shade = 0.22 + 0.78 * ndotl
    clay = np.stack([shade * 232.0, shade * 224.0, shade * 212.0], axis=-1)
    return np.clip(np.rint(clay), 0.0, 255.0).astype(np.uint8)


def _write_pbr_preview_sheet(
    preview_dir: Path,
    name: str,
    src_rgb: Optional[np.ndarray],
    delighted_u8: Optional[np.ndarray],
    normal_rgb: Optional[np.ndarray],
    orm_rgb: Optional[np.ndarray],
    seamless: bool,
) -> Path:
    """Write a non-committed 3x2 look-dev inspection sheet into gitignored Saved/Previews/Textures/."""
    from PIL import ImageDraw

    preview_dir.mkdir(parents=True, exist_ok=True)
    tile_sz = 384
    header_h = 26
    pad = 8
    cols, rows = 3, 2
    canvas_w = pad + cols * (tile_sz + pad)
    canvas_h = pad + rows * (tile_sz + header_h + pad)
    canvas = Image.new("RGB", (canvas_w, canvas_h), (24, 24, 26))
    draw = ImageDraw.Draw(canvas)

    def _to_rgb(arr: Optional[np.ndarray], checker: bool = False) -> Image.Image:
        if arr is None:
            return Image.new("RGB", (tile_sz, tile_sz), (42, 42, 46))
        if arr.ndim == 2:
            im = Image.fromarray(arr, mode="L").convert("RGB")
        elif arr.shape[2] == 4:
            if checker:
                a = arr[..., 3:4].astype(np.float32) / 255.0
                bg = np.full((arr.shape[0], arr.shape[1], 3), (48.0, 56.0, 68.0), dtype=np.float32)
                comp = arr[..., :3].astype(np.float32) * a + bg * (1.0 - a)
                im = Image.fromarray(np.clip(np.rint(comp), 0, 255).astype(np.uint8), mode="RGB")
            else:
                im = Image.fromarray(arr[..., :3], mode="RGB")
        else:
            im = Image.fromarray(arr[..., :3], mode="RGB")
        return im.resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)

    def _tile_2x2(arr: Optional[np.ndarray]) -> Image.Image:
        if arr is None:
            return Image.new("RGB", (tile_sz, tile_sz), (42, 42, 46))
        half = tile_sz // 2
        small = _to_rgb(arr, checker=False).resize((half, half), Image.Resampling.LANCZOS)
        out = Image.new("RGB", (tile_sz, tile_sz))
        for ry in range(2):
            for rx in range(2):
                out.paste(small, (rx * half, ry * half))
        return out

    is_cutout = (delighted_u8 is not None and delighted_u8.ndim == 3 and delighted_u8.shape[2] == 4 and not seamless)
    panels: List[Tuple[str, Image.Image]] = [
        ("1. ArtSource _D", _to_rgb(src_rgb, checker=is_cutout)),
        ("2. v0.1.3 Delighted/Repaired _D", _to_rgb(delighted_u8, checker=is_cutout)),
        (
            "3. 2x2 Tiled _D (Seam & Repeat Check)" if seamless else "3. Cutout Alpha / Lamina B",
            _tile_2x2(delighted_u8)
            if seamless
            else _to_rgb(orm_rgb[..., 2] if orm_rgb is not None else None),
        ),
        ("4. Float32 4-Octave _N (DX -Y)", _to_rgb(normal_rgb)),
        (
            "5. Raking-Light Shaded 4-Octave _N",
            _to_rgb(_render_raking_light_normal(normal_rgb)) if normal_rgb is not None else _to_rgb(None),
        ),
        (
            "6. _ORM (R=HorizonAO, G=Rough, B=Met/Lam)",
            _to_rgb(orm_rgb),
        ),
    ]

    for idx, (label, pim) in enumerate(panels):
        c = idx % cols
        r = idx // cols
        x0 = pad + c * (tile_sz + pad)
        y0 = pad + r * (tile_sz + header_h + pad)
        draw.text((x0 + 4, y0 + 5), f"{name} | {label}", fill=(232, 226, 212))
        canvas.paste(pim, (x0, y0 + header_h))

    out_path = preview_dir / f"{name}-preview.png"
    canvas.save(out_path, format="PNG", optimize=False, compress_level=6)
    return out_path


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


def _pbr_spec_expected_outputs(spec: PbrSpec, stg_tex: Path) -> List[Path]:
    dst_folder = stg_tex / spec.dst_subdir
    outs: List[Path] = []
    if spec.emit_albedo:
        outs.append(dst_folder / f"{spec.name}_D.png")
    if spec.emit_normal:
        outs.append(dst_folder / f"{spec.name}_N.png")
    if spec.emit_orm:
        outs.append(dst_folder / f"{spec.name}_ORM.png")
    return outs


def _compute_pbr_spec_fingerprint(spec: PbrSpec, art_src: Path, script_sha: str, write_previews: bool) -> str:
    hasher = hashlib.sha256()
    hasher.update(f"{script_sha}|{spec.name}|{write_previews}\n".encode("utf-8"))
    src_folder = art_src / spec.src_subdir
    for suffix in ("_D.png", "_H.png"):
        cand = src_folder / f"{spec.name}{suffix}"
        if cand.is_file():
            hasher.update(cand.name.encode("utf-8"))
            hasher.update(b"\x00")
            hasher.update(cand.read_bytes())
            hasher.update(b"\x00")
    return hasher.hexdigest()


def _load_pbr_cache(cache_path: Path) -> Dict[str, str]:
    if not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_pbr_cache(cache_path: Path, data: Dict[str, str]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(f".json.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, cache_path)


def _process_single_pbr_spec(
    spec: PbrSpec,
    repo_root: Path,
    write_previews: bool,
) -> Tuple[str, Dict[str, int], List[str]]:
    """Process one independent PbrSpec deterministically and return (name, counts, log_lines)."""
    art_src = repo_root / "ArtSource" / "Concepts_2D"
    stg_tex = repo_root / "Staging" / "Textures"
    preview_dir = repo_root / "Saved" / "Previews" / "Textures"
    src_folder = art_src / spec.src_subdir
    dst_folder = stg_tex / spec.dst_subdir
    dst_folder.mkdir(parents=True, exist_ok=True)

    local_counts = {"pbr_albedo": 0, "pbr_normal": 0, "pbr_orm": 0, "previews_written": 0}
    logs: List[str] = []

    src_albedo_orig: Optional[np.ndarray] = None
    albedo_u8: Optional[np.ndarray] = None
    albedo_arr: Optional[np.ndarray] = None
    opaque_mask: Optional[np.ndarray] = None
    shadow_ao_transfer: Optional[np.ndarray] = None
    height_f: Optional[np.ndarray] = None
    n_rgb_out: Optional[np.ndarray] = None
    orm_rgb_out: Optional[np.ndarray] = None

    needs_h_file = (
        spec.pack_height_in_alpha
        or ((spec.emit_normal or spec.emit_orm) and spec.albedo_height_mode is None)
    )
    if needs_h_file:
        h_src = src_folder / f"{spec.name}_H.png"
        height_f = _load_height_u8(h_src, spec.size).astype(np.float32) / 255.0

    if spec.emit_albedo:
        assert spec.albedo_mode is not None
        d_src = src_folder / f"{spec.name}_D.png"
        d_dst = dst_folder / f"{spec.name}_D.png"
        src_albedo_orig = _load_albedo_source(d_src, spec.size, spec.albedo_mode)

        rgb_work = src_albedo_orig[..., :3].copy()
        alpha_work: Optional[np.ndarray] = src_albedo_orig[..., 3].copy() if spec.albedo_mode == "RGBA" else None

        repair_note = ""
        if spec.seamless:
            rgb_work, height_f, alpha_work, repair_note = repair_seamless_tile_pair(
                rgb_work, height_f, alpha_work, spec
            )

        if spec.albedo_mode == "RGBA" and alpha_work is not None:
            opaque_mask = alpha_work >= 128
        rgb_delighted, shadow_ao_transfer, d_stats = delight_dielectric_albedo(
            rgb_work,
            seamless=spec.seamless,
            opaque_mask=opaque_mask,
            bright_white_surface=spec.bright_white_surface,
        )

        if spec.pack_height_in_alpha:
            assert height_f is not None
            h_u8 = np.clip(np.rint(height_f * 255.0), 0.0, 255.0).astype(np.uint8)
            h_min, h_max = int(h_u8.min()), int(h_u8.max())
            h_std = float(h_u8.astype(np.float32).std())
            if (h_max - h_min) < GROUND_HEIGHT_MIN_SPAN or h_std < GROUND_HEIGHT_MIN_STD:
                raise ValueError(
                    f"{spec.name}_H.png: linear height is flat/degenerate "
                    f"(min={h_min}, max={h_max}, std={h_std:.2f})"
                )
            albedo_u8 = np.dstack([rgb_delighted, h_u8])
            lr_rgb, tb_rgb = _edge_seam_diff(albedo_u8)
            lr_a, tb_a = _edge_seam_diff(h_u8)
            _validate_seamless(albedo_u8, d_dst.name)
            _save_png(albedo_u8, d_dst, mode="RGBA")
            logs.append(
                f"[PACK] {d_dst.relative_to(repo_root).as_posix()} "
                f"(RGBA height-in-A [{h_min}..{h_max}] std={h_std:.1f}, "
                f"p05={d_stats['p05']:.1f} p95={d_stats['p95']:.1f} tb={d_stats['tb_bias_pct']:.1f}%, "
                f"seam RGB={lr_rgb:.2f}/{tb_rgb:.2f} A={lr_a:.2f}/{tb_a:.2f}"
                f"{', ' + repair_note if repair_note else ''})"
            )
        elif spec.albedo_mode == "RGBA":
            assert alpha_work is not None
            rgba_out = np.dstack([rgb_delighted, alpha_work])
            if spec.dilate_cutout_rgb or spec.albedo_height_mode is not None:
                rgba_out, _ = _dilate_cutout_transparent_rgb(rgba_out)
            if spec.seamless:
                _validate_seamless(rgba_out, d_dst.name)
            _save_png(rgba_out, d_dst, mode="RGBA")
            albedo_u8 = rgba_out
            logs.append(
                f"[PACK] {d_dst.relative_to(repo_root).as_posix()} "
                f"(RGBA delighted p05={d_stats['p05']:.1f} p95={d_stats['p95']:.1f} "
                f"tb={d_stats['tb_bias_pct']:.1f}%{', ' + repair_note if repair_note else ''})"
            )
        else:
            if spec.seamless:
                _validate_seamless(rgb_delighted, d_dst.name)
            _save_png(rgb_delighted, d_dst, mode="RGB")
            albedo_u8 = rgb_delighted
            logs.append(
                f"[PACK] {d_dst.relative_to(repo_root).as_posix()} "
                f"(RGB delighted p05={d_stats['p05']:.1f} p95={d_stats['p95']:.1f} "
                f"tb={d_stats['tb_bias_pct']:.1f}%{', ' + repair_note if repair_note else ''})"
            )

        albedo_arr = albedo_u8.astype(np.float32)[..., :3] / 255.0
        opaque_mask = (albedo_u8[..., 3] >= 128) if (spec.albedo_mode == "RGBA" and not spec.seamless) else None
        local_counts["pbr_albedo"] += 1
        if not (spec.emit_normal or spec.emit_orm):
            if write_previews:
                _write_pbr_preview_sheet(
                    preview_dir, spec.name, src_albedo_orig, albedo_u8, None, None, spec.seamless
                )
                local_counts["previews_written"] += 1
            return spec.name, local_counts, logs

    if spec.albedo_height_mode is not None:
        assert albedo_u8 is not None and albedo_u8.shape[2] == 4
        fill_report = _validate_remediated_foliage_atlas(spec.name, albedo_u8)
        logs.append(f"[STAGE] {(dst_folder / f'{spec.name}_D.png').relative_to(repo_root).as_posix()} ({fill_report})")
        if spec.albedo_height_mode == "pine_atlas":
            n_rgb, orm_rgb = pack_pine_atlas_maps(albedo_u8, spec, shadow_ao_transfer=shadow_ao_transfer)
        elif spec.albedo_height_mode == "bamboo_atlas":
            n_rgb, orm_rgb = pack_bamboo_atlas_maps(albedo_u8, spec, shadow_ao_transfer=shadow_ao_transfer)
        else:
            raise ValueError(f"Unsupported albedo_height_mode: {spec.albedo_height_mode}")

        n_rgb_out = n_rgb
        orm_rgb_out = orm_rgb
        if spec.emit_normal:
            n_dst = dst_folder / f"{spec.name}_N.png"
            b_mean = _validate_normal_map(n_rgb, n_dst.relative_to(repo_root).as_posix())
            _save_png(n_rgb, n_dst, mode="RGB")
            local_counts["pbr_normal"] += 1
            logs.append(f"[PACK] {n_dst.relative_to(repo_root).as_posix()} (4-oct albedo-derived, B_mean={b_mean:.1f})")
        if spec.emit_orm:
            orm_dst = dst_folder / f"{spec.name}_ORM.png"
            _save_png(orm_rgb, orm_dst, mode="RGB")
            local_counts["pbr_orm"] += 1
            logs.append(
                f"[PACK] {orm_dst.relative_to(repo_root).as_posix()} "
                f"(horizon-AO/lamina, AO={orm_rgb[...,0].mean():.1f}, "
                f"Rough={orm_rgb[...,1].mean():.1f}, Lamina={orm_rgb[...,2].mean():.1f})"
            )
        if write_previews:
            _write_pbr_preview_sheet(
                preview_dir, spec.name, src_albedo_orig, albedo_u8, n_rgb_out, orm_rgb_out, spec.seamless
            )
            local_counts["previews_written"] += 1
        return spec.name, local_counts, logs

    assert height_f is not None
    height = _prepare_cutout_height(height_f, opaque_mask) if opaque_mask is not None else height_f

    if spec.emit_normal:
        n_rgb = height_to_directx_normal(height, spec.normal_strength, seamless=spec.seamless)
        n_dst = dst_folder / f"{spec.name}_N.png"
        b_mean = _validate_normal_map(n_rgb, n_dst.relative_to(repo_root).as_posix())
        seam_note = ""
        if spec.seamless:
            lr, tb = _validate_seamless(n_rgb, n_dst.relative_to(repo_root).as_posix())
            seam_note = f", seam LR={lr:.2f} TB={tb:.2f}"
        _save_png(n_rgb, n_dst, mode="RGB")
        n_rgb_out = n_rgb
        local_counts["pbr_normal"] += 1
        logs.append(f"[PACK] {n_dst.relative_to(repo_root).as_posix()} (4-oct B_mean={b_mean:.1f}{seam_note})")

    if spec.emit_orm:
        orm_rgb = derive_orm(
            height,
            albedo_arr,
            spec,
            opaque_mask=opaque_mask,
            shadow_ao_transfer=shadow_ao_transfer,
        )
        orm_dst = dst_folder / f"{spec.name}_ORM.png"
        if not spec.encode_lamina_transmission and spec.metallic_val == 0.0 and int(orm_rgb[..., 2].max()) != 0:
            raise ValueError(f"{orm_dst.name}: dielectric _ORM must have B=0 metallic.")
        seam_note = ""
        if spec.seamless:
            lr, tb = _validate_seamless(orm_rgb, orm_dst.relative_to(repo_root).as_posix())
            seam_note = f" (seam LR={lr:.2f} TB={tb:.2f})"
        _save_png(orm_rgb, orm_dst, mode="RGB")
        orm_rgb_out = orm_rgb
        local_counts["pbr_orm"] += 1
        b_label = f"Lamina={orm_rgb[...,2].mean():.1f}" if spec.encode_lamina_transmission else f"Met={orm_rgb[...,2].max()}"
        logs.append(
            f"[PACK] {orm_dst.relative_to(repo_root).as_posix()}"
            f"{seam_note} [AO={orm_rgb[...,0].mean():.1f}, Rough={orm_rgb[...,1].mean():.1f}, {b_label}]"
        )

    if write_previews:
        _write_pbr_preview_sheet(
            preview_dir, spec.name, src_albedo_orig, albedo_u8, n_rgb_out, orm_rgb_out, spec.seamless
        )
        local_counts["previews_written"] += 1
    return spec.name, local_counts, logs


def run_packer(
    repo_root: Path,
    include_ui: bool = True,
    only_names: Optional[Sequence[str]] = None,
    write_previews: bool = False,
    skip_baked_atlases: bool = False,
    workers: int = 1,
    incremental: bool = False,
) -> Dict[str, int]:
    art_src = repo_root / "ArtSource" / "Concepts_2D"
    stg_tex = repo_root / "Staging" / "Textures"
    stg_ui = repo_root / "Staging" / "UI"
    name_filter = set(only_names) if only_names else None
    baked_skip_set = set(CYCLES_BAKED_ATLAS_NAMES) if skip_baked_atlases else set()

    counts = {
        "pbr_albedo": 0,
        "pbr_normal": 0,
        "pbr_orm": 0,
        "vfx_staged": 0,
        "vfx_procedural": 0,
        "legacy_removed": 0,
        "ui_pngs": 0,
        "fonts_and_licenses": 0,
        "previews_written": 0,
    }

    # 0. Remove legacy / uncontracted Staging/Textures files per DEC-056 (skipped when filtering specific names)
    if name_filter is None:
        counts["legacy_removed"] = _cleanup_legacy_textures(stg_tex, repo_root)

    # 1. Environment PBR sets (ART-001..ART-007, ART-016..ART-018)
    cache_path = repo_root / "Saved" / "Logs" / "pbr_cache.json"
    pbr_cache = _load_pbr_cache(cache_path) if incremental else {}
    script_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16] if incremental else ""

    active_specs: List[Tuple[PbrSpec, str]] = []
    for spec in PBR_SPECS:
        if name_filter is not None and spec.name not in name_filter:
            continue
        if spec.name in baked_skip_set:
            print(f"[SKIP] {spec.name} (preserved 3D-baked Cycles atlas)")
            continue
        fp = _compute_pbr_spec_fingerprint(spec, art_src, script_sha, write_previews) if incremental else ""
        if incremental and pbr_cache.get(spec.name) == fp and all(p.is_file() for p in _pbr_spec_expected_outputs(spec, stg_tex)):
            print(f"[SKIP] {spec.name} (unchanged SHA-256 fingerprint)")
            continue
        active_specs.append((spec, fp))

    eff_workers = max(1, min(workers, len(active_specs))) if active_specs else 1
    spec_results: Dict[str, Tuple[Dict[str, int], List[str]]] = {}
    if eff_workers > 1:
        with ThreadPoolExecutor(max_workers=eff_workers) as pool:
            fmap = {pool.submit(_process_single_pbr_spec, sp, repo_root, write_previews): (sp, fp) for sp, fp in active_specs}
            for fut in as_completed(fmap):
                sp, fp = fmap[fut]
                name, local_counts, logs = fut.result()
                spec_results[name] = (local_counts, logs)
                if incremental:
                    pbr_cache[sp.name] = fp
    else:
        for sp, fp in active_specs:
            name, local_counts, logs = _process_single_pbr_spec(sp, repo_root, write_previews)
            spec_results[name] = (local_counts, logs)
            if incremental:
                pbr_cache[sp.name] = fp

    for sp, _ in active_specs:
        local_counts, logs = spec_results[sp.name]
        for k, v in local_counts.items():
            counts[k] += v
        for line in logs:
            print(line)

    if incremental and active_specs:
        _save_pbr_cache(cache_path, pbr_cache)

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

    # 4. UI & Font staging (enabled by default in v0.1.4 per DEC-064 PC-05 Song-dynasty UI & Kaisei Tokumin font)
    if include_ui:
        for rel_ui, size in UI_PNG_SPECS:
            src_p = _ui_source(art_src, rel_ui)
            dst_p = stg_ui / rel_ui
            _validate_and_copy_png(src_p, dst_p, size, "RGBA", seamless=False)
            if rel_ui == "Panels/T_UI_ModalFrame.png":
                with Image.open(dst_p) as im_m:
                    center = np.asarray(im_m, dtype=np.float32)[64:448, 64:448, :]
                    rgb_std = float(center[..., :3].std(axis=(0, 1)).max())
                    alpha_std = float(center[..., 3].std())
                    if rgb_std > 8.0 or alpha_std > 0.5:
                        raise ValueError(
                            f"{rel_ui}: 9-slice center stretch zone exceeds subtle xuan-paper micro-grain ceiling "
                            f"(rgb_std={rgb_std:.2f} > 8.0 or alpha_std={alpha_std:.2f} > 0.5)."
                        )
            counts["ui_pngs"] += 1
        print(f"[STAGE] {counts['ui_pngs']} UI PNGs -> Staging/UI/{{Title,HUD,Panels,States}}/")

        _remove_retired_ui(stg_ui)
        staged_fonts = _validate_and_stage_fonts(art_src / "UI" / "Fonts", stg_ui / "Fonts")
        counts["fonts_and_licenses"] = len(staged_fonts)
        print(f"[STAGE] {len(staged_fonts)} font/license files -> Staging/UI/Fonts/: {', '.join(staged_fonts)}")

    tex_total = counts["pbr_albedo"] + counts["pbr_normal"] + counts["pbr_orm"] + counts["vfx_staged"] + counts["vfx_procedural"]
    print(
        f"[DONE] v0.1.4 ARCH-004 staged {tex_total} texture files into Staging/Textures/ "
        f"(albedo={counts['pbr_albedo']}, normal={counts['pbr_normal']}, orm={counts['pbr_orm']}, "
        f"vfx_staged={counts['vfx_staged']}, vfx_proc={counts['vfx_procedural']}, "
        f"legacy_removed={counts['legacy_removed']}, previews={counts['previews_written']}; "
        f"ui={counts['ui_pngs']}, fonts+lic={counts['fonts_and_licenses']})."
    )
    return counts


def _ui_source(src, rel):
    return src / 'UI' / ('Shuangjin/' + Path(rel).name if rel in CITY_UI else rel)


def _remove_retired_ui(dst):
    for rel in RETIRED_UI:
        (dst / rel).unlink(missing_ok=True)


# Image-space regions per ArtSource/ART_README.md. Never infer metal from
# luminance: the hardware atlas includes lacquer and timber behind the pulls.
def _city_metals(name, height, orm):
    metal = orm[..., 2]
    if name == 'T_SJ_Joinery':
        metal[512:1024] = 225  # Complete second row, including fitting gutters.
    elif name == 'T_Door_HardwareTrim':
        # Raised bronze plates, iron bosses and the two solid stock swatches.
        y, x = np.ogrid[:2048, :2048]
        plates = (x < 1024) & (abs(x % 512 - 256) <= 126) & (y >= 118) & (y < 1940)
        metal[plates & ndimage.binary_fill_holes(height > 135)] = 225
        bosses = (x - 1280)**2 + (y - 196 - 330 * np.rint((y - 196) / 330))**2 < 94**2
        metal[bosses] = 213
        metal[1536:, 1536:1792] = 225
        metal[1536:, 1792:] = 213
    elif name == 'T_Arch_SongJoineryTrim':
        y, x = np.ogrid[:2048, :2048]
        metal[(x % 256 - 128)**2 + (y - 1280)**2 <= 37**2] = 220
        metal[1536:] = 225
    elif name == 'T_Landmark_CenterpieceProps':
        metal[1024:, 1024:] = 230
    elif name in ('T_Interior_TextilesCeramics', 'T_Props_StreetDressing'):
        metal[1536:, 1024:1536] = 225
        metal[1536:, 1536:] = 213
    elif name == 'T_Light_LanternFixtures':
        metal[:512, 512:768] = 225
        metal[:512, 768:] = 213
        metal[:256, 704:832] = 0
    else:
        return
    # Preserve cavity variation on rubbed metal, with a lower roughness floor.
    rough = orm[..., 1]
    rough[metal > 0] = np.rint(rough[metal > 0] * .65)


def _detail_maps(height, color, spec):
    """Derive each island independently. Re-extend the filtered 480 px core."""
    normal = np.empty(color.shape, np.uint8)
    orm = np.empty_like(normal)
    for y in range(0, 2048, 512):
        for x in range(0, 2048, 512):
            cell = np.s_[y:y+512, x:x+512]
            n = height_to_directx_normal(height[cell], spec.normal_strength, False)
            packed = derive_orm(height[cell], color[cell], spec)
            if spec.name == 'T_SJ_Household' and not y and x < 1536:
                # Glaze retains cavity breakup but has a much smoother finish than wicker.
                packed[..., 1] = np.rint(packed[..., 1] * .48)
            for target, data in ((normal, n), (orm, packed)):
                target[cell] = np.pad(data[16:-16, 16:-16], ((16, 16), (16, 16), (0, 0)), mode='edge')
    return normal, orm


def _verify_vista(path, expected):
    if not np.array_equal(_load_albedo_source(path, expected.shape[:2], 'RGB'), expected):
        raise ValueError(f'{path.name}: protected Vista differs from source derivation')


# ART_README: horizontal trim bands wrap in U only. Row ranges include
# the 16-pixel edge extensions; curved paving instead wraps on both axes.
CITY_BANDS = {
    'T_SJ_ConnectiveStone': (0, 512, 1024, 2048),
    'T_SJ_WeatheredPlaster': (0, 256, 2048),
    'T_SJ_BazaarCloth': (0, 1024, 2048),
}


def _band_maps(height, color, spec):
    """Isolate height filtering and material-specific roughness statistics."""
    normal = np.empty(color.shape, np.uint8)
    orm = np.empty_like(normal)
    pad = math.ceil(4 * max(NORMAL_PYRAMID_SIGMAS))
    bounds = CITY_BANDS[spec.name]
    for start, end in zip(bounds, bounds[1:]):
        core = slice(start + 16, end - 16)
        hf = np.pad(height[core], ((pad, pad), (0, 0)), mode='edge')
        rgb = np.pad(color[core], ((pad, pad), (0, 0), (0, 0)), mode='edge')
        n = height_to_directx_normal(hf, spec.normal_strength, True)
        packed = derive_orm(hf, rgb, spec)
        for target, data in ((normal, n), (orm, packed)):
            target[start:end] = np.pad(data[pad:-pad], ((16, 16), (0, 0), (0, 0)), mode='edge')
    return normal, orm


def _check_city_color(name, albedo, wrap):
    lum = albedo[..., :3].astype(np.float32) @ np.array([.2126, .7152, .0722], np.float32)
    p05, p95 = np.percentile(lum, (5, 95))
    if p05 < 32 or p95 > 238:
        raise ValueError(f'{name}: sRGB luminance p05={p05:.2f}, p95={p95:.2f}')
    # Comparing different materials above/below a trim join is not a lighting test.
    if wrap:
        top, bottom = np.split(lum, 2)
        bias = abs(top.mean() - bottom.mean()) / lum.mean()
        lap, edge, ac, mirror = _compute_tile_diagnostics(lum)
        if bias > .08 or min(lap, edge) < .65 or ac > .42 or mirror > .45:
            raise ValueError(f'{name}: {bias=:.3f} {lap=:.3f} {edge=:.3f} {ac=:.3f} {mirror=:.3f}')


def _city_triplet(src, dst, rel):
    name = rel.name.removesuffix('_H.png')
    size = (1024, 1024) if rel.parent.name == 'Lighting' else (2048, 2048)
    displacement = rel.parent.name == 'Ground' or name in {
        'T_Arch_RoofClayTile', 'T_Arch_StoneAshlar', 'T_Arch_PaleShrineStone', 'T_Waterfront_CanalMasonry'}
    alpha = displacement or name in ('T_Arch_LatticeScreen', 'T_Props_StreetDressing')
    trim = name == 'T_Arch_SongJoineryTrim' or name in CITY_BANDS
    wrap = displacement or name in {'T_SJ_CurvedFlagstone', 'T_Arch_TimberWeathered', 'T_Arch_TimberLacquered',
                                    'T_Arch_PlasterLimewash', 'T_Waterfront_WharfTimber', 'T_Interior_FurnitureWood'}
    polished = name in ('T_Interior_FurnitureWood', 'T_Arch_TimberLacquered', 'T_Interior_TextilesCeramics')
    spec = PbrMaterialSpec(name, str(rel.parent), str(rel.parent), size, 'RGBA' if alpha else 'RGB',
                           True, True, True, wrap or trim, normal_strength=11 if displacement else 8,
                           ao_strength=.62, ao_min=.34, rough_min=.34 if polished else .55,
                           rough_max=.69 if polished else .93)
    albedo = rel.with_name(name + '_D.png')
    d = _load_albedo_source(src / albedo, size, spec.albedo_mode)
    h = _load_albedo_source(src / rel, size, 'L')
    _check_city_color(name, d, wrap)
    if displacement and not np.array_equal(h, d[..., 3]):
        raise ValueError(f'{name}: mismatched displacement alpha')
    # Replicate the clamped trim rows beyond the largest Gaussian and AO
    # footprints; sampling stays periodic along X only.
    hf = h.astype(np.float32) / 255
    color = d[..., :3].astype(np.float32) / 255
    if name == 'T_Arch_SongJoineryTrim':
        pad = math.ceil(4 * max(NORMAL_PYRAMID_SIGMAS))
        hf = np.pad(hf, ((pad, pad), (0, 0)), mode='edge')
        color = np.pad(color, ((pad, pad), (0, 0), (0, 0)), mode='edge')
    if name in CITY_BANDS:
        normal, orm = _band_maps(hf, color, spec)
    elif rel.parent.name == 'Detail':
        normal, orm = _detail_maps(hf, color, spec)
    else:
        normal = height_to_directx_normal(hf, spec.normal_strength, spec.seamless)
        orm = derive_orm(hf, color, spec)
    if name == 'T_Arch_SongJoineryTrim':
        normal, orm = normal[pad:-pad], orm[pad:-pad]
    _city_metals(name, h, orm)
    _validate_normal_map(normal, name)
    if wrap or trim:
        for arr in (d, normal, orm):
            (_validate_seamless_lr if trim else _validate_seamless)(arr, name)
    folder = dst / rel.parent
    if rel.parent.name == 'Vista':
        for suffix, data in (('D', d), ('N', normal), ('ORM', orm)):
            _verify_vista(folder / f'{name}_{suffix}.png', data)
        return name + ' (read-only)'
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / albedo, dst / albedo)
    _save_png(normal, folder / (name + '_N.png'), 'RGB')
    _save_png(orm, folder / (name + '_ORM.png'), 'RGB')
    return name


def pack_shuangjin(root, ui, workers):
    src, staging = root / 'ArtSource/Concepts_2D', root / 'Staging'
    dst = staging / 'Textures/Shuangjin'
    city = src / 'Shuangjin'
    pairs = sorted(p.relative_to(city) for p in city.glob('*/*_H.png'))
    details = {f'T_SJ_{family}_H.png' for family in ('Joinery', 'Trade', 'Household', 'Textile', 'Lettering', 'Contact')}
    connectives = {f'{name}_H.png' for name in (*CITY_BANDS, 'T_SJ_CurvedFlagstone')}
    if (len(pairs) != 35 or {p.name for p in pairs if p.parent.name == 'Detail'} != details
            or {p.name for p in pairs if p.parent.name == 'Connectives'} != connectives
            or [p.name for p in pairs if p.parent.name == 'Vista'] != ['T_LanternWard_Vista_H.png']):
        raise ValueError('Expected 35 Shuangjin pairs including six details, four connectives and one vista')
    if ui:
        for rel, size in UI_PNG_SPECS:
            if rel.startswith(('HUD/', 'Panels/')):
                _validate_and_copy_png(_ui_source(src, rel), staging / 'UI' / rel, size, 'RGBA')
        _remove_retired_ui(staging / 'UI')
    glow = 'Vista/T_LanternWard_Glow_MSK.png'
    _verify_vista(dst / glow, _load_albedo_source(city / glow, (1024, 1024), 'RGB'))
    mask = 'Lighting/T_Light_LanternEmissive_MSK.png'
    _validate_and_copy_png(city / mask, dst / mask, (1024, 1024), 'RGB')
    flame = 'T_VFX_FlameFlipbook_D.png'
    _validate_and_copy_png(src / 'VFX' / flame, dst / 'Lighting' / flame, (512, 512), 'RGBA')
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(_city_triplet, city, dst, p) for p in pairs]
        for job in as_completed(jobs):
            print('[PBR]', job.result(), flush=True)
    print('[DONE] Shuangjin: 35 triplets, 2 masks (Vista read-only), 1 flame flipbook; UI:', 'staged' if ui else 'skipped')


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic float32 4-octave PBR normal/horizon-AO/delighting & UI/Font packer (v0.1.4 ARCH-004)."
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
        default=True,
        help="Restage Staging/UI/ and Fonts (enabled by default in v0.1.4 per DEC-064).",
    )
    parser.add_argument(
        "--skip-ui",
        action="store_true",
        help="Skip Staging/UI/ and Fonts restaging.",
    )
    parser.add_argument(
        "--skip-baked-atlases",
        action="store_true",
        help="Skip overwriting 3D-baked Cycles botanical atlases (T_Leaf_*, T_Wildflower_Atlas, T_Aquatic_Flora).",
    )
    parser.add_argument(
        "--only-names",
        nargs="+",
        default=None,
        help="Optional list of PBR_SPECS names to repack exclusively (e.g., T_Ground_Rock T_Rock_Mountain).",
    )
    parser.add_argument(
        "--write-previews",
        action="store_true",
        help="Write non-committed look-dev comparison sheets into gitignored Saved/Previews/Textures/.",
    )
    default_workers = min(4, max(1, os.cpu_count() or 2))
    parser.add_argument(
        "--workers",
        type=int,
        default=default_workers,
        help=f"Parallel PBR worker threads (default: {default_workers}; pass 1 for sequential).",
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Skip PBR specs whose SHA-256 input fingerprint is unchanged and outputs exist.",
    )
    parser.add_argument('--shuangjin', action='store_true', help='Pack only SJ022 city maps and HUD/panels.')
    args = parser.parse_args(argv)
    if args.shuangjin:
        if args.only_names or args.incremental or args.write_previews:
            parser.error('Shuangjin builds always pack the complete city without legacy previews')
        pack_shuangjin(args.repo_root.resolve(), not args.skip_ui, args.workers)
        return 0
    run_packer(
        args.repo_root.resolve(),
        include_ui=(not args.skip_ui),
        only_names=args.only_names,
        write_previews=args.write_previews,
        skip_baked_atlases=args.skip_baked_atlases,
        workers=args.workers,
        incremental=args.incremental,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
