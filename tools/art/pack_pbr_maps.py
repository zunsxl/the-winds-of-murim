#!/usr/bin/env python3
"""Deterministic PBR Normal/_ORM Packer & Staged UI/VFX/Font Prep (ARCH-005).

Reads Designer-authored 2D sources under ``ArtSource/Concepts_2D/`` and
deterministically produces all contracted deliverables under ``Staging/Textures/``
and ``Staging/UI/`` per ``docs/specs/v0.1.0-technical-spec.md`` (ART-001..ART-015):

  - DirectX (-Y green channel) tangent-space normal maps (``*_N.png``) using
    periodic-wrap Sobel derivatives for seamless tiles and clamp-edge Sobel
    derivatives for cutout cards/atlases.
  - Linear 8-bit RGB ``*_ORM.png`` maps (R = Ambient Occlusion, G = Roughness,
    B = Metallic) calibrated per grounded wuxia material family.
  - Procedural atmosphere, precipitation, and weather breakup textures:
      * ``Staging/Textures/VFX/T_Sky_CloudNoise.png`` (1024x1024 RGBA seamless)
      * ``Staging/Textures/VFX/T_Weather_SnowBreakup_ORM.png`` (1024x1024 RGB seamless)
      * ``Staging/Textures/VFX/T_VFX_RainStreak_D.png`` (256x512 RGBA)
      * ``Staging/Textures/VFX/T_VFX_Snowflake_D.png`` (256x256 RGBA)
      * ``Staging/Textures/VFX/T_VFX_WaterRipple_N.png`` (512x512 RGB DirectX -Y)
  - Validated staging of Designer albedo/VFX/UI PNGs and static SIL OFL 1.1
    ``.ttf`` fonts + ``-LICENSE.txt`` sidecars.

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
# Material & Staging Specifications (v0.1.0-technical-spec.md)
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


PBR_SPECS: Sequence[PbrMaterialSpec] = (
    # ART-001: Home Valley Ground Layers (5 seamless 2048x2048 sets)
    PbrMaterialSpec(
        name="T_Ground_Meadow",
        src_subdir="Environment/Ground",
        dst_subdir="Ground",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=2.5,
        ao_strength=0.45,
        ao_min=0.42,
        rough_min=0.76,
        rough_max=0.94,
    ),
    PbrMaterialSpec(
        name="T_Ground_Bench",
        src_subdir="Environment/Ground",
        dst_subdir="Ground",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=2.6,
        ao_strength=0.45,
        ao_min=0.44,
        rough_min=0.72,
        rough_max=0.90,
    ),
    PbrMaterialSpec(
        name="T_Ground_Rock",
        src_subdir="Environment/Ground",
        dst_subdir="Ground",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=3.2,
        ao_strength=0.55,
        ao_min=0.38,
        rough_min=0.64,
        rough_max=0.88,
    ),
    PbrMaterialSpec(
        name="T_Ground_Woodland",
        src_subdir="Environment/Ground",
        dst_subdir="Ground",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=2.7,
        ao_strength=0.52,
        ao_min=0.38,
        rough_min=0.74,
        rough_max=0.92,
    ),
    PbrMaterialSpec(
        name="T_Ground_Streambed",
        src_subdir="Environment/Ground",
        dst_subdir="Ground",
        size=(2048, 2048),
        albedo_mode="RGB",
        emit_albedo=True,
        emit_normal=True,
        emit_orm=True,
        seamless=True,
        normal_strength=3.1,
        ao_strength=0.55,
        ao_min=0.36,
        rough_min=0.42,
        rough_max=0.72,
    ),
    # ART-002: Flowing Mountain Stream & Natural Pool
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
    # ART-003: Deciduous Broad-Leaf Trees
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
        normal_strength=1.8,
        ao_strength=0.38,
        ao_min=0.50,
        rough_min=0.46,
        rough_max=0.72,
    ),
    # ART-004: Mountain Evergreen / Pine Trees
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
        normal_strength=1.9,
        ao_strength=0.42,
        ao_min=0.46,
        rough_min=0.50,
        rough_max=0.76,
    ),
    # ART-005: Bamboo Groves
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
        normal_strength=1.9,
        ao_strength=0.40,
        ao_min=0.48,
        rough_min=0.46,
        rough_max=0.72,
        bamboo_culm_gloss=True,
    ),
    # ART-006: Valley Groundcover & Understory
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
        normal_strength=1.8,
        ao_strength=0.40,
        ao_min=0.48,
        rough_min=0.52,
        rough_max=0.78,
    ),
    # ART-007: Mountain Cliff Outcrops & Stream Boulders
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
)

DESIGNER_VFX_SPECS: Sequence[Tuple[str, Tuple[int, int], str]] = (
    ("T_VFX_AutumnLeaf_D.png", (512, 512), "RGBA"),
    ("T_VFX_MistWisp_D.png", (512, 512), "RGBA"),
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


def derive_orm(
    height: np.ndarray,
    albedo_rgb: Optional[np.ndarray],
    spec: PbrMaterialSpec,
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
        # Darker crevices/moss slightly rougher; highlights slightly smoother
        lum_norm = np.clip((lum - float(np.mean(lum))) * 0.6 + 0.5, 0.0, 1.0)
        rough_t = np.clip(0.68 * h_term + 0.32 * (1.0 - lum_norm), 0.0, 1.0)
    else:
        rough_t = np.clip(h_term, 0.0, 1.0)

    rough = spec.rough_min + (spec.rough_max - spec.rough_min) * rough_t

    # Bamboo culm region U in [0.00, 0.25] has smoother waxy culm sheen
    if spec.bamboo_culm_gloss:
        w = height.shape[1]
        culm_end = int(round(w * 0.25))
        culm_rough = 0.38 + 0.18 * rough_t[:, :culm_end]
        rough[:, :culm_end] = culm_rough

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


def _periodic_worley(
    shape: Tuple[int, int],
    cells: int,
    seed: int,
) -> np.ndarray:
    """Inverted periodic Worley (billow) field normalized to [0, 1]."""
    rng = np.random.default_rng(seed)
    h, w = shape
    pts_y = (np.arange(cells, dtype=np.float32)[:, None] + rng.random((cells, cells), dtype=np.float32)) / cells
    pts_x = (np.arange(cells, dtype=np.float32)[None, :] + rng.random((cells, cells), dtype=np.float32)) / cells

    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)

    cell_y = np.floor(yy * cells).astype(np.int32) % cells
    cell_x = np.floor(xx * cells).astype(np.int32) % cells

    min_d2 = np.full((h, w), 10.0, dtype=np.float32)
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
            min_d2 = np.minimum(min_d2, d2)

    dist = np.sqrt(min_d2)
    billow = np.clip(1.0 - dist / 1.15, 0.0, 1.0)
    lo, hi = float(billow.min()), float(billow.max())
    if hi > lo + 1e-6:
        billow = (billow - lo) / (hi - lo)
    return billow


# ---------------------------------------------------------------------------
# Procedural Texture Generators (ART-008, ART-009, ART-010)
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


def generate_snow_breakup_orm(dst_path: Path) -> None:
    """ART-010: 1024x1024 8-bit RGB seamless linear macro snow-breakup _ORM."""
    shape = (1024, 1024)
    # Anisotropic wind-swept snow drift macro mask (R)
    drift_macro = _periodic_fbm(shape, (4, 8), octaves=5, persistence=0.54, seed=100101)
    drift_worley = _periodic_worley(shape, cells=10, seed=100102)
    snow_mask = np.clip(0.72 * drift_macro + 0.28 * drift_worley, 0.0, 1.0)

    # Snow/frost roughness breakup (G): sparkling compacted crust to powdery snow
    rough_detail = _periodic_fbm(shape, (12, 12), octaves=4, persistence=0.55, seed=100103)
    rough = np.clip(0.32 + 0.52 * (0.55 * rough_detail + 0.45 * (1.0 - snow_mask)), 0.0, 1.0)

    # Frost crystal crevice breakup (B)
    frost_crystal = _periodic_fbm(shape, (16, 16), octaves=4, persistence=0.58, seed=100104)
    frost = np.clip(0.06 + 0.86 * (0.50 * frost_crystal + 0.50 * drift_worley), 0.0, 1.0)

    rgb = np.stack(
        [
            np.rint(snow_mask * 255.0),
            np.rint(rough * 255.0),
            np.rint(frost * 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgb, dst_path, mode="RGB")


def generate_rain_streak(dst_path: Path) -> None:
    """ART-009: 256x512 8-bit RGBA rain streak sprite (strictly transparent outer border)."""
    w, h = 256, 512
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]

    # Tapered droplet streak: narrow at top tail (y~0.12), fuller near bottom head (y~0.82)
    y_norm = np.clip((yy - 0.08) / 0.82, 0.0, 1.0)
    half_width = 0.045 + 0.095 * (y_norm ** 1.35)
    # Softly round off bottom tip
    tip_taper = np.clip((0.92 - yy) / 0.10, 0.0, 1.0)
    half_width = np.maximum(half_width * np.sqrt(tip_taper + 1e-4), 1e-3)

    x_profile = np.exp(-((xx / half_width) ** 2) * 2.4)
    y_fade_top = np.clip((yy - 0.06) / 0.30, 0.0, 1.0) ** 1.6
    y_fade_bot = np.clip((0.93 - yy) / 0.11, 0.0, 1.0) ** 1.3
    alpha = x_profile * y_fade_top * y_fade_bot

    # Crisp specular core near bottom-center
    core = np.exp(-((xx / 0.065) ** 2 + ((yy - 0.78) / 0.14) ** 2))
    alpha = np.clip(alpha * 0.85 + core * 0.35, 0.0, 1.0)

    # Guarantee strict 0 alpha on outer 12px border
    alpha[:12, :] = 0.0
    alpha[-12:, :] = 0.0
    alpha[:, :12] = 0.0
    alpha[:, -12:] = 0.0
    alpha = np.where(alpha < 0.008, 0.0, alpha)

    # Cool silver-ivory crisp rain tint (Family 3 Option C)
    r = np.clip(218.0 + 34.0 * core, 0.0, 255.0)
    g = np.clip(229.0 + 24.0 * core, 0.0, 255.0)
    b = np.clip(240.0 + 15.0 * core, 0.0, 255.0)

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


def generate_snowflake(dst_path: Path) -> None:
    """ART-009: 256x256 8-bit RGBA soft crystalline snowflake sprite."""
    w, h = 256, 256
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]

    r = np.sqrt(xx * xx + yy * yy)
    theta = np.arctan2(yy, xx)

    # Soft central puff + delicate 6-fold crystal star arms
    core = np.exp(-((r / 0.34) ** 2))
    six_fold = 0.5 + 0.5 * np.cos(6.0 * theta)
    arms = np.exp(-((r / 0.62) ** 2)) * (six_fold ** 4.0) * 0.55
    # Fine dendritic twigs along the 6 arms
    twigs = np.exp(-(((r - 0.38) / 0.14) ** 2)) * ((0.5 + 0.5 * np.cos(12.0 * theta)) ** 3.0) * 0.28

    radial_cut = np.clip((0.86 - r) / 0.22, 0.0, 1.0)
    radial_cut = radial_cut * radial_cut * (3.0 - 2.0 * radial_cut)

    alpha = np.clip((core + arms + twigs) * radial_cut, 0.0, 1.0)
    alpha = np.where(alpha < 0.008, 0.0, alpha)

    # Crisp cool-white Winter snow color
    cr = np.clip(240.0 + 15.0 * core, 0.0, 255.0)
    cg = np.clip(245.0 + 10.0 * core, 0.0, 255.0)
    cb = np.clip(252.0 + 3.0 * core, 0.0, 255.0)

    rgba = np.stack(
        [
            np.rint(cr),
            np.rint(cg),
            np.rint(cb),
            np.rint(alpha * 255.0),
        ],
        axis=-1,
    ).astype(np.uint8)
    _save_png(rgba, dst_path, mode="RGBA")


def generate_water_ripple_normal(dst_path: Path) -> None:
    """ART-009: 512x512 8-bit RGB DirectX (-Y) concentric water ripple normal map."""
    w, h = 512, 512
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r = np.sqrt(xx * xx + yy * yy)

    # 3 concentric damped wave crests fading smoothly to exact flat 0 before border
    envelope = np.exp(-((r / 0.44) ** 2))
    edge_mask = np.clip((0.88 - r) / 0.18, 0.0, 1.0)
    edge_mask = edge_mask * edge_mask * (3.0 - 2.0 * edge_mask)

    wave = np.cos(2.0 * math.pi * 3.5 * r) * envelope * edge_mask
    # Normalize height into [0, 1] centered at 0.5
    height = np.clip(0.5 + 0.45 * wave, 0.0, 1.0).astype(np.float32)

    normal_rgb = height_to_directx_normal(height, strength=16.0, seamless=False)
    _save_png(normal_rgb, dst_path, mode="RGB")


# ---------------------------------------------------------------------------
# Validation & I/O Helpers
# ---------------------------------------------------------------------------


def _save_png(arr: np.ndarray, dst_path: Path, mode: str) -> None:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.fromarray(arr, mode=mode)
    img.save(dst_path, format="PNG", optimize=False, compress_level=6)


def _edge_seam_diff(arr: np.ndarray) -> Tuple[float, float]:
    """Return (left_right_mean_abs_diff, top_bottom_mean_abs_diff) across RGB channels."""
    rgb = arr[..., :3].astype(np.float32)
    lr = float(np.mean(np.abs(rgb[:, 0, :] - rgb[:, -1, :])))
    tb = float(np.mean(np.abs(rgb[0, :, :] - rgb[-1, :, :])))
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
    return lr, tb


def _validate_and_copy_png(
    src: Path,
    dst: Path,
    expected_size: Tuple[int, int],
    expected_mode: str,
    seamless: bool = False,
) -> None:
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
    shutil.copy2(src, dst)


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


# ---------------------------------------------------------------------------
# Main Pipeline Execution
# ---------------------------------------------------------------------------


def run_packer(repo_root: Path) -> Dict[str, int]:
    art_src = repo_root / "ArtSource" / "Concepts_2D"
    stg_tex = repo_root / "Staging" / "Textures"
    stg_ui = repo_root / "Staging" / "UI"

    counts = {
        "pbr_albedo": 0,
        "pbr_normal": 0,
        "pbr_orm": 0,
        "vfx_staged": 0,
        "vfx_procedural": 0,
        "ui_pngs": 0,
        "fonts_and_licenses": 0,
    }

    # 1. Environment PBR sets (ART-001..ART-007)
    for spec in PBR_SPECS:
        src_folder = art_src / spec.src_subdir
        dst_folder = stg_tex / spec.dst_subdir
        dst_folder.mkdir(parents=True, exist_ok=True)

        albedo_arr: Optional[np.ndarray] = None
        if spec.emit_albedo:
            assert spec.albedo_mode is not None
            d_src = src_folder / f"{spec.name}_D.png"
            d_dst = dst_folder / f"{spec.name}_D.png"
            _validate_and_copy_png(d_src, d_dst, spec.size, spec.albedo_mode, seamless=spec.seamless)
            with Image.open(d_src) as im_d:
                albedo_arr = np.asarray(im_d, dtype=np.float32)[..., :3] / 255.0
            counts["pbr_albedo"] += 1

        h_src = src_folder / f"{spec.name}_H.png"
        if not h_src.is_file():
            raise FileNotFoundError(f"Missing height source: {h_src}")
        with Image.open(h_src) as im_h:
            if im_h.size != spec.size:
                raise ValueError(f"{h_src.name}: size {im_h.size} != expected {spec.size}")
            height = np.asarray(im_h.convert("L"), dtype=np.float32) / 255.0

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
            orm_rgb = derive_orm(height, albedo_arr, spec)
            orm_dst = dst_folder / f"{spec.name}_ORM.png"
            seam_note = ""
            if spec.seamless:
                lr, tb = _validate_seamless(orm_rgb, orm_dst.relative_to(repo_root).as_posix())
                seam_note = f" (seam LR={lr:.2f} TB={tb:.2f})"
            _save_png(orm_rgb, orm_dst, mode="RGB")
            counts["pbr_orm"] += 1
            print(f"[PACK] {orm_dst.relative_to(repo_root).as_posix()}{seam_note}")

    # 2. Designer VFX sprites (ART-009)
    vfx_dst_dir = stg_tex / "VFX"
    vfx_dst_dir.mkdir(parents=True, exist_ok=True)
    for fname, size, mode in DESIGNER_VFX_SPECS:
        _validate_and_copy_png(art_src / "VFX" / fname, vfx_dst_dir / fname, size, mode, seamless=False)
        counts["vfx_staged"] += 1
        print(f"[STAGE] {(vfx_dst_dir / fname).relative_to(repo_root).as_posix()}")

    # 3. Procedural VFX / Atmosphere / Weather textures (ART-008, ART-009, ART-010)
    cloud_path = vfx_dst_dir / "T_Sky_CloudNoise.png"
    generate_sky_cloud_noise(cloud_path)
    with Image.open(cloud_path) as im_c:
        lr, tb = _validate_seamless(np.asarray(im_c), cloud_path.relative_to(repo_root).as_posix())
    print(f"[PROC] {cloud_path.relative_to(repo_root).as_posix()} (seam LR={lr:.2f} TB={tb:.2f})")

    snow_path = vfx_dst_dir / "T_Weather_SnowBreakup_ORM.png"
    generate_snow_breakup_orm(snow_path)
    with Image.open(snow_path) as im_s:
        lr, tb = _validate_seamless(np.asarray(im_s), snow_path.relative_to(repo_root).as_posix())
    print(f"[PROC] {snow_path.relative_to(repo_root).as_posix()} (seam LR={lr:.2f} TB={tb:.2f})")

    rain_path = vfx_dst_dir / "T_VFX_RainStreak_D.png"
    generate_rain_streak(rain_path)
    print(f"[PROC] {rain_path.relative_to(repo_root).as_posix()}")

    flake_path = vfx_dst_dir / "T_VFX_Snowflake_D.png"
    generate_snowflake(flake_path)
    print(f"[PROC] {flake_path.relative_to(repo_root).as_posix()}")

    ripple_path = vfx_dst_dir / "T_VFX_WaterRipple_N.png"
    generate_water_ripple_normal(ripple_path)
    with Image.open(ripple_path) as im_r:
        b_mean = _validate_normal_map(np.asarray(im_r), ripple_path.relative_to(repo_root).as_posix())
    print(f"[PROC] {ripple_path.relative_to(repo_root).as_posix()} (B_mean={b_mean:.1f})")

    counts["vfx_procedural"] = 5

    # 4. Designer UI PNGs (ART-011..ART-014)
    for rel_ui, size in UI_PNG_SPECS:
        src_p = art_src / "UI" / rel_ui
        dst_p = stg_ui / rel_ui
        _validate_and_copy_png(src_p, dst_p, size, "RGBA", seamless=False)
        counts["ui_pngs"] += 1
    print(f"[STAGE] {counts['ui_pngs']} UI PNGs -> Staging/UI/{{Title,HUD,Panels,States}}/")

    # 5. Static Fonts & License Sidecars (ART-015)
    staged_fonts = _validate_and_stage_fonts(art_src / "UI" / "Fonts", stg_ui / "Fonts")
    counts["fonts_and_licenses"] = len(staged_fonts)
    print(f"[STAGE] {len(staged_fonts)} font/license files -> Staging/UI/Fonts/: {', '.join(staged_fonts)}")

    total = sum(counts.values())
    print(
        f"[DONE] ARCH-005 staged {total} files "
        f"(albedo={counts['pbr_albedo']}, normal={counts['pbr_normal']}, orm={counts['pbr_orm']}, "
        f"vfx_staged={counts['vfx_staged']}, vfx_proc={counts['vfx_procedural']}, "
        f"ui={counts['ui_pngs']}, fonts+lic={counts['fonts_and_licenses']})."
    )
    return counts


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic PBR normal/_ORM packer and UI/VFX/Font staging script (ARCH-005)."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Repository root directory (defaults to script ancestor).",
    )
    args = parser.parse_args(argv)
    run_packer(args.repo_root.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
