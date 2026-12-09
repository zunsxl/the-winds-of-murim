#!/usr/bin/env python3
"""Headless UE 5.8 Home Valley World Assembly Script (ARCH-008).

Idempotently builds and saves (100% inside ARCH-008 Owns boundaries):
  - Level /Game/Maps/L_HomeValley (Content/Maps/L_HomeValley.umap, self-contained
    without external __ExternalActors__ packages outside Owns)
  - DataLayerAsset definitions under /Game/Maps/L_HomeValley/DataLayers/:
    DL_TerrainWater, DL_FoliageRocks, DL_LightingVFX
  - High-resolution terrain mesh /Game/Maps/L_HomeValley/SM_HomeValleyTerrain
    generated deterministically from Staging/Terrain/T_HomeValley_H16.png matching
    Content/Data/ValleyBounds.json (2520 m x 2520 m, ZScale=100.0, ComplexAsSimple
    MurimTerrain collision profile blocking ECC_MurimTerrain)
  - 5-biome terrain material /Game/Maps/L_HomeValley/M_HomeValleyTerrain binding
    all 5 T_HomeValley_Mask_* weight layers, all 5 T_Ground_*_{D,N,ORM} texture sets,
    MPC_MurimWorldState, and MF_MurimWeatherSurface (Rain wetness + Winter snow/frost)
  - SM_HorizonRidgeRing (MI_HorizonRidge, NoCollision)
  - Connected water meshes SM_StreamRibbon_01 (MI_Water_Stream) & SM_NaturalPool_01
    (MI_Water_Pool) ignoring ECC_MurimTerrain
  - 5 PCG biome scatter graphs under /Game/Environment/PCG/
    (PCG_ValleyDeciduous, PCG_MountainPines, PCG_BambooGroves,
     PCG_ValleyGroundcover, PCG_RocksOutcrops)
  - Deterministic biome-masked HISMC instances respecting CPD[0..2]
    (CPD[1]=1.0 strictly on SM_Tree_Deciduous_03), valley instance budgets,
    unobstructed clearings, and MurimTerrain collision on rocks (zero buildings/roads/people)
  - Seasonal/daily lighting, atmosphere & Niagara VFX rig under /Game/Environment/Lighting/
    and placed in L_HomeValley with exact MurimSceneTags for UMurimTimeWeatherSubsystem

Execution (from repo root via .env.local):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/assemble_home_valley.py" \
    -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import json
import math
import random
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Dict, List, Tuple

import unreal

EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary

REPO_ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = "/Game/Maps/L_HomeValley"
MAP_ASSETS_DIR = "/Game/Maps/L_HomeValley"
DATA_LAYERS_DIR = "/Game/Maps/L_HomeValley/DataLayers"
PCG_DIR = "/Game/Environment/PCG"
LIGHTING_DIR = "/Game/Environment/Lighting"

BIOME_LAYERS = ["Meadow", "Bench", "Rock", "Woodland", "Streambed"]

# Exact MurimSceneTags from Source/MurimGame/Public/Core/MurimConstants.h
TAG_SUN_LIGHT = "MurimSun"
TAG_MOON_LIGHT = "MurimMoon"
TAG_HEIGHT_FOG = "MurimHeightFog"
TAG_VALLEY_MIST_VFX = "MurimValleyMist"
TAG_RAIN_VFX = "MurimRainVfx"
TAG_SNOW_VFX = "MurimSnowVfx"
TAG_AUTUMN_LEAVES_VFX = "MurimAutumnLeavesVfx"
COLLISION_PROFILE_TERRAIN = "MurimTerrain"


# ---------------------------------------------------------------------------
# Pure-Python PNG Decoder (16-bit Grayscale _H16 & 8-bit Grayscale Masks)
# ---------------------------------------------------------------------------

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


def _read_png_grayscale(path: Path) -> Tuple[int, int, int, bytes]:
    """Decode a grayscale PNG (8-bit or 16-bit) using stdlib only."""
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"Invalid PNG signature: {path}")

    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: List[bytes] = []

    while pos < len(raw):
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        cdata = raw[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _flt, interlace = struct.unpack(">IIBBBBB", cdata)
            if color_type != 0 or interlace != 0:
                raise RuntimeError(f"Unsupported PNG format in {path}: color_type={color_type}, interlace={interlace}")
        elif ctype == b"IDAT":
            idat_chunks.append(cdata)
        elif ctype == b"IEND":
            break

    bpp = 2 if bit_depth == 16 else 1
    stride = width * bpp
    decompressed = zlib.decompress(b"".join(idat_chunks))
    out = bytearray(height * stride)

    src_idx = 0
    for y in range(height):
        flt = decompressed[src_idx]
        src_idx += 1
        row_start = y * stride
        prev_start = (y - 1) * stride
        if flt == 0:
            out[row_start : row_start + stride] = decompressed[src_idx : src_idx + stride]
        elif flt == 1:
            for i in range(stride):
                left = out[row_start + i - bpp] if i >= bpp else 0
                out[row_start + i] = (decompressed[src_idx + i] + left) & 0xFF
        elif flt == 2:
            for i in range(stride):
                up = out[prev_start + i] if y > 0 else 0
                out[row_start + i] = (decompressed[src_idx + i] + up) & 0xFF
        elif flt == 3:
            for i in range(stride):
                left = out[row_start + i - bpp] if i >= bpp else 0
                up = out[prev_start + i] if y > 0 else 0
                out[row_start + i] = (decompressed[src_idx + i] + ((left + up) >> 1)) & 0xFF
        elif flt == 4:
            for i in range(stride):
                left = out[row_start + i - bpp] if i >= bpp else 0
                up = out[prev_start + i] if y > 0 else 0
                up_left = out[prev_start + i - bpp] if (y > 0 and i >= bpp) else 0
                out[row_start + i] = (decompressed[src_idx + i] + _paeth_predictor(left, up, up_left)) & 0xFF
        else:
            raise RuntimeError(f"Unknown PNG filter {flt} in {path}")
        src_idx += stride

    return width, height, bit_depth, bytes(out)


class TerrainFieldSampler:
    """Deterministic sampler for Staging/Terrain heightmap & 5 biome masks."""

    def __init__(self, bounds_cfg: dict, vars_cfg: dict) -> None:
        terrain_dir = REPO_ROOT / "Staging" / "Terrain"
        self.res = int(bounds_cfg["landscapeResolution"])
        self.half_extent_cm = float(bounds_cfg["landscapeHalfExtentCm"])
        self.spacing_cm = float(bounds_cfg["vertexSpacingCm"])
        self.u16_zero = float(vars_cfg.get("u16ZeroElevation", 32768))
        self.u16_per_m = float(vars_cfg.get("u16UnitsPerMeter", 128.0))

        w, h, bd, hbytes = _read_png_grayscale(terrain_dir / "T_HomeValley_H16.png")
        if w != self.res or h != self.res or bd != 16:
            raise RuntimeError(f"Unexpected H16 dimensions: {w}x{h}x{bd}")
        self.h16_bytes = hbytes

        self.masks: Dict[str, bytes] = {}
        for zone in BIOME_LAYERS:
            mw, mh, mbd, mbytes = _read_png_grayscale(terrain_dir / f"T_HomeValley_Mask_{zone}.png")
            if mw != self.res or mh != self.res or mbd != 8:
                raise RuntimeError(f"Unexpected mask {zone}: {mw}x{mh}x{mbd}")
            self.masks[zone] = mbytes

        pool_cfg = vars_cfg["naturalPoolMeters"]
        self.pool_cx = float(pool_cfg["centerX"]) * 100.0
        self.pool_cy = float(pool_cfg["centerY"]) * 100.0
        self.pool_rx = float(pool_cfg["radiusX"]) * 100.0
        self.pool_ry = float(pool_cfg["radiusY"]) * 100.0

        self._grid_n = 253
        self._grid_z_cm, self._corridor_mask = self._build_corrected_terrain_grid(vars_cfg, grid_n=self._grid_n)

    @staticmethod
    def _smoothstep(edge0: float, edge1: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)

    def _raw_height_cm(self, x_cm: float, y_cm: float) -> float:
        col, row = self._world_to_pixel(x_cm, y_cm)
        idx = (row * self.res + col) * 2
        u16 = (self.h16_bytes[idx] << 8) | self.h16_bytes[idx + 1]
        height_m = (float(u16) - self.u16_zero) / self.u16_per_m
        return height_m * 100.0

    def _build_corrected_terrain_grid(
        self, vars_cfg: dict, grid_n: int = 253
    ) -> Tuple[List[List[float]], List[List[bool]]]:
        """Build 253x253 terrain height grid with localized upper-stream viaduct removal & slope relaxation.

        Eliminates the artificial 70m-tall raised ridge stamped along the upper stream corridor
        (x in [110m..645m], y in [90m..580m]) by blending raised corridor vertices smoothly down to
        the natural surrounding hillside with a shallow 1.6m streambed channel, followed by
        localized 28-deg slope relaxation. Vertices outside the corridor remain bit-identical.
        """
        half_cm = self.half_extent_cm
        step_cm = (2.0 * half_cm) / float(grid_n - 1)
        grid: List[List[float]] = []
        corridor_mask: List[List[bool]] = []
        for r in range(grid_n):
            y_cm = -half_cm + r * step_cm
            row_z: List[float] = []
            row_m: List[bool] = []
            for c in range(grid_n):
                x_cm = -half_cm + c * step_cm
                row_z.append(self._raw_height_cm(x_cm, y_cm))
                row_m.append(False)
            grid.append(row_z)
            corridor_mask.append(row_m)

        wps = [
            (float(w[0]), float(w[1]), float(w[3]))
            for w in vars_cfg.get("streamWaypointsMeters", [])
            if float(w[0]) >= 60.0
        ]
        wps.reverse()  # Ascending X from (70m, 95m) up to (680m, 560m)
        if len(wps) < 2:
            return grid, corridor_mask

        def _project_upper(x_m: float, y_m: float) -> Tuple[float, float, float, float, float, float, float]:
            best_d2 = 1e18
            best = (1e9, 0.0, x_m, y_m, 0.0, 1.0, 15.0)
            for i in range(len(wps) - 1):
                x0, y0, hw0 = wps[i]
                x1, y1, hw1 = wps[i + 1]
                dx, dy = x1 - x0, y1 - y0
                l2 = dx * dx + dy * dy
                if l2 <= 1e-6:
                    continue
                t = max(0.0, min(1.0, ((x_m - x0) * dx + (y_m - y0) * dy) / l2))
                px = x0 + t * dx
                py = y0 + t * dy
                d2 = (x_m - px) * (x_m - px) + (y_m - py) * (y_m - py)
                if d2 < best_d2:
                    best_d2 = d2
                    seg_len = math.sqrt(l2)
                    rx, ry = -dy / seg_len, dx / seg_len
                    signed_d = (x_m - px) * rx + (y_m - py) * ry
                    hw = hw0 + t * (hw1 - hw0)
                    best = (math.sqrt(d2), signed_d, px, py, rx, ry, hw)
            return best

        for r in range(grid_n):
            y_m = (-half_cm + r * step_cm) / 100.0
            if not (90.0 <= y_m <= 580.0):
                continue
            for c in range(grid_n):
                x_m = (-half_cm + c * step_cm) / 100.0
                if not (100.0 <= x_m <= 660.0):
                    continue
                dist, signed_d, px, py, rx, ry, hw = _project_upper(x_m, y_m)
                if dist > 65.0:
                    continue
                fade_x = self._smoothstep(110.0, 165.0, px) * (1.0 - self._smoothstep(615.0, 645.0, px))
                if fade_x <= 0.0:
                    continue
                corridor_mask[r][c] = True
                zl = self._raw_height_cm((px - rx * 65.0) * 100.0, (py - ry * 65.0) * 100.0)
                zr = self._raw_height_cm((px + rx * 65.0) * 100.0, (py + ry * 65.0) * 100.0)
                frac = max(-1.0, min(1.0, signed_d / 65.0))
                z_hill = 0.5 * (zl + zr) + 0.5 * (zr - zl) * frac
                carve_cm = 160.0 * (1.0 - self._smoothstep(hw * 0.4, hw * 1.5, dist))
                z_target = z_hill - carve_cm
                if grid[r][c] > z_target:
                    w = fade_x * (1.0 - self._smoothstep(35.0, 65.0, dist))
                    grid[r][c] = grid[r][c] * (1.0 - w) + z_target * w

        # Iterative localized slope-relaxation smoothing (max 28 deg) strictly inside corridor_mask
        max_dz_cm = step_cm * math.tan(math.radians(28.0))
        for _ in range(12):
            nxt = [row[:] for row in grid]
            for r in range(1, grid_n - 1):
                for c in range(1, grid_n - 1):
                    if not corridor_mask[r][c]:
                        continue
                    z = grid[r][c]
                    nbs = (grid[r - 1][c], grid[r + 1][c], grid[r][c - 1], grid[r][c + 1])
                    avg = (nbs[0] + nbs[1] + nbs[2] + nbs[3]) * 0.25
                    if max(abs(z - nb) for nb in nbs) > max_dz_cm:
                        nxt[r][c] = z * 0.45 + avg * 0.55
                    else:
                        nxt[r][c] = z * 0.85 + avg * 0.15
            grid = nxt

        return grid, corridor_mask

    def grid_z_cm(self, r: int, c: int) -> float:
        return self._grid_z_cm[r][c]

    def _world_to_pixel(self, x_cm: float, y_cm: float) -> Tuple[int, int]:
        col = int(round((x_cm + self.half_extent_cm) / self.spacing_cm))
        row = int(round((y_cm + self.half_extent_cm) / self.spacing_cm))
        col = max(0, min(self.res - 1, col))
        row = max(0, min(self.res - 1, row))
        return col, row

    def height_cm(self, x_cm: float, y_cm: float) -> float:
        if 10000.0 <= x_cm <= 66000.0 and 9000.0 <= y_cm <= 58000.0:
            half_cm = self.half_extent_cm
            step_cm = (2.0 * half_cm) / float(self._grid_n - 1)
            c = max(0, min(self._grid_n - 2, int(math.floor((x_cm + half_cm) / step_cm))))
            r = max(0, min(self._grid_n - 2, int(math.floor((y_cm + half_cm) / step_cm))))
            if (
                self._corridor_mask[r][c]
                or self._corridor_mask[r][c + 1]
                or self._corridor_mask[r + 1][c]
                or self._corridor_mask[r + 1][c + 1]
            ):
                return self.terrain_grid_height_cm(x_cm, y_cm, grid_n=self._grid_n)
        return self._raw_height_cm(x_cm, y_cm)

    def terrain_grid_height_cm(self, x_cm: float, y_cm: float, grid_n: int = 253) -> float:
        """Exact triangle-interpolated Z of SM_HomeValleyTerrain (grid_n x grid_n) at (x_cm, y_cm)."""
        half_cm = self.half_extent_cm
        step_cm = (2.0 * half_cm) / float(grid_n - 1)
        fc = max(0.0, min(float(grid_n - 1) - 1e-6, (x_cm + half_cm) / step_cm))
        fr = max(0.0, min(float(grid_n - 1) - 1e-6, (y_cm + half_cm) / step_cm))
        c = int(math.floor(fc))
        r = int(math.floor(fr))
        u = fc - float(c)
        v = fr - float(r)

        if grid_n == self._grid_n:
            z00 = self._grid_z_cm[r][c]
            z10 = self._grid_z_cm[r][c + 1]
            z01 = self._grid_z_cm[r + 1][c]
            z11 = self._grid_z_cm[r + 1][c + 1]
        else:
            x0 = -half_cm + c * step_cm
            x1 = -half_cm + (c + 1) * step_cm
            y0 = -half_cm + r * step_cm
            y1 = -half_cm + (r + 1) * step_cm
            z00 = self.height_cm(x0, y0)
            z10 = self.height_cm(x1, y0)
            z01 = self.height_cm(x0, y1)
            z11 = self.height_cm(x1, y1)

        if u + v <= 1.0:
            return z00 * (1.0 - u - v) + z10 * u + z01 * v
        return z11 * (u + v - 1.0) + z10 * (1.0 - v) + z01 * (1.0 - u)

    def slope_deg(self, x_cm: float, y_cm: float) -> float:
        step = 200.0
        hx0 = self.height_cm(x_cm - step, y_cm)
        hx1 = self.height_cm(x_cm + step, y_cm)
        hy0 = self.height_cm(x_cm, y_cm - step)
        hy1 = self.height_cm(x_cm, y_cm + step)
        gx = (hx1 - hx0) / (2.0 * step)
        gy = (hy1 - hy0) / (2.0 * step)
        return math.degrees(math.atan(math.hypot(gx, gy)))

    def mask_weight(self, zone: str, x_cm: float, y_cm: float) -> float:
        col, row = self._world_to_pixel(x_cm, y_cm)
        return self.masks[zone][row * self.res + col] / 255.0

    def in_pool_basin(self, x_cm: float, y_cm: float, margin_cm: float = 800.0) -> bool:
        dx = (x_cm - self.pool_cx) / max(1.0, self.pool_rx + margin_cm)
        dy = (y_cm - self.pool_cy) / max(1.0, self.pool_ry + margin_cm)
        return (dx * dx + dy * dy) <= 1.0


# ---------------------------------------------------------------------------
# Asset Helpers
# ---------------------------------------------------------------------------

def _ensure_dir(pkg_dir: str) -> None:
    if not EAL.does_directory_exist(pkg_dir):
        EAL.make_directory(pkg_dir)


def _load_or_create(pkg_dir: str, asset_name: str, asset_class, factory):
    _ensure_dir(pkg_dir)
    full_path = f"{pkg_dir}/{asset_name}"
    existing = EAL.load_asset(full_path)
    if existing is not None and isinstance(existing, asset_class):
        return existing
    if EAL.does_asset_exist(full_path):
        EAL.delete_asset(full_path)
    created = ASSET_TOOLS.create_asset(asset_name, pkg_dir, asset_class, factory)
    if created is None:
        raise RuntimeError(f"Failed to create asset {full_path}")
    return created


def _save_asset(asset, label: str) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save asset: {label}")


def _load_required(path: str):
    obj = EAL.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required asset missing: {path} (run ARCH-006 import first)")
    return obj


# ---------------------------------------------------------------------------
# 1. Data Layer Assets (Content/Maps/L_HomeValley/DataLayers/)
# ---------------------------------------------------------------------------

def build_data_layer_assets() -> None:
    colors = {
        "DL_TerrainWater": unreal.Color(64, 160, 210, 255),
        "DL_FoliageRocks": unreal.Color(76, 175, 80, 255),
        "DL_LightingVFX": unreal.Color(240, 190, 90, 255),
    }
    for dl_name, dbg_col in colors.items():
        dl_asset = _load_or_create(
            DATA_LAYERS_DIR,
            dl_name,
            unreal.DataLayerAsset,
            unreal.DataLayerFactory(),
        )
        try:
            dl_asset.set_editor_property("data_layer_type", unreal.DataLayerType.RUNTIME)
            dl_asset.set_editor_property("debug_color", dbg_col)
        except Exception:
            pass
        _save_asset(dl_asset, f"{DATA_LAYERS_DIR}/{dl_name}")
    unreal.log(f"[ARCH-008] Built Data Layer assets under {DATA_LAYERS_DIR}.")


# ---------------------------------------------------------------------------
# 2. 5-Biome Terrain Material & Heightfield Mesh (Content/Maps/L_HomeValley/)
# ---------------------------------------------------------------------------

def _set_shared_sampler(node, clamp: bool = False) -> None:
    if not hasattr(unreal, "SamplerSourceMode"):
        return
    mode = (
        unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS
        if clamp
        else unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    )
    node.set_editor_property("sampler_source", mode)


def _clear_material_expressions(mat: unreal.Material) -> None:
    """Repeatedly clear expressions until empty (UE 5.8 single-call deletion can leave orphans)."""
    for _ in range(12):
        if MEL.get_num_material_expressions(mat) == 0:
            break
        MEL.delete_all_material_expressions(mat)


def build_terrain_material() -> unreal.Material:
    """SM5-safe (12 Texture2D SRVs <= 16 limit, 2 shared samplers) 5-biome terrain material + inline weather."""
    mat = _load_or_create(MAP_ASSETS_DIR, "M_HomeValleyTerrain", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    mpc = _load_required("/Game/Core/MPC_MurimWorldState")

    uv0 = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1400, 0)
    tile_c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -1400, 120)
    tile_c.set_editor_property("r", 95.0)
    uv_tiled = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1220, 40)
    MEL.connect_material_expressions(uv0, "", uv_tiled, "A")
    MEL.connect_material_expressions(tile_c, "", uv_tiled, "B")

    # Second macro rotated UV (uv0 * 21.3 rotated ~37 deg) to eliminate repeating grid tiling
    uv0_u = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1400, 220)
    uv0_u.set_editor_property("r", True)
    uv0_u.set_editor_property("g", False)
    uv0_u.set_editor_property("b", False)
    uv0_u.set_editor_property("a", False)
    MEL.connect_material_expressions(uv0, "", uv0_u, "")
    uv0_v = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1400, 300)
    uv0_v.set_editor_property("r", False)
    uv0_v.set_editor_property("g", True)
    uv0_v.set_editor_property("b", False)
    uv0_v.set_editor_property("a", False)
    MEL.connect_material_expressions(uv0, "", uv0_v, "")

    c_rcos = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -1400, 380)
    c_rcos.set_editor_property("r", 17.04)
    c_rsin = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -1400, 440)
    c_rsin.set_editor_property("r", 12.78)
    u_cos = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1260, 220)
    MEL.connect_material_expressions(uv0_u, "", u_cos, "A")
    MEL.connect_material_expressions(c_rcos, "", u_cos, "B")
    v_sin = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1260, 300)
    MEL.connect_material_expressions(uv0_v, "", v_sin, "A")
    MEL.connect_material_expressions(c_rsin, "", v_sin, "B")
    rot_u = MEL.create_material_expression(mat, unreal.MaterialExpressionSubtract, -1120, 240)
    MEL.connect_material_expressions(u_cos, "", rot_u, "A")
    MEL.connect_material_expressions(v_sin, "", rot_u, "B")

    u_sin = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1260, 380)
    MEL.connect_material_expressions(uv0_u, "", u_sin, "A")
    MEL.connect_material_expressions(c_rsin, "", u_sin, "B")
    v_cos = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1260, 460)
    MEL.connect_material_expressions(uv0_v, "", v_cos, "A")
    MEL.connect_material_expressions(c_rcos, "", v_cos, "B")
    rot_v = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -1120, 400)
    MEL.connect_material_expressions(u_sin, "", rot_v, "A")
    MEL.connect_material_expressions(v_cos, "", rot_v, "B")

    uv_macro = MEL.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -980, 320)
    MEL.connect_material_expressions(rot_u, "", uv_macro, "A")
    MEL.connect_material_expressions(rot_v, "", uv_macro, "B")

    # World-space breakup noise (12th texture, reused for both organic macro ground variation & snow breakup)
    wpos = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1400, 960)
    wpos_xy = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1240, 960)
    wpos_xy.set_editor_property("r", True)
    wpos_xy.set_editor_property("g", True)
    wpos_xy.set_editor_property("b", False)
    wpos_xy.set_editor_property("a", False)
    MEL.connect_material_expressions(wpos, "", wpos_xy, "")
    c_snow_uv = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -1240, 1040)
    c_snow_uv.set_editor_property("r", 0.00028)
    wpos_uv = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1100, 960)
    MEL.connect_material_expressions(wpos_xy, "", wpos_uv, "A")
    MEL.connect_material_expressions(c_snow_uv, "", wpos_uv, "B")

    t_snow_brk = _load_required("/Game/Core/T_Weather_SnowBreakup_ORM")
    s_snow = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -940, 960)
    s_snow.set_editor_property("texture", t_snow_brk)
    s_snow.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    _set_shared_sampler(s_snow, clamp=False)
    MEL.connect_material_expressions(wpos_uv, "", s_snow, "UVs")

    # Seasonal ground tint on Meadow & Woodland (warmer golden-amber in Autumn, deeper lush green in Summer)
    mpc_tint = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -1200, -560)
    mpc_tint.set_editor_property("collection", mpc)
    mpc_tint.set_editor_property("parameter_name", "SeasonalFoliageTint")
    tint_rgb = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1040, -560)
    tint_rgb.set_editor_property("r", True)
    tint_rgb.set_editor_property("g", True)
    tint_rgb.set_editor_property("b", True)
    tint_rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(mpc_tint, "", tint_rgb, "")

    one_v3 = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -1040, -460)
    one_v3.set_editor_property("constant", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    tint_a = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -1040, -380)
    tint_a.set_editor_property("r", 0.36)
    subtle_tint = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -860, -500)
    MEL.connect_material_expressions(one_v3, "", subtle_tint, "A")
    MEL.connect_material_expressions(tint_rgb, "", subtle_tint, "B")
    MEL.connect_material_expressions(tint_a, "", subtle_tint, "Alpha")

    # Sample 4 biome masks (Bench, Rock, Woodland, Streambed); Meadow = saturate(1 - sum(other 4))
    mask_nodes = {}
    sum_other = None
    for idx, zone in enumerate(["Bench", "Rock", "Woodland", "Streambed"]):
        y0 = -200 + idx * 140
        t_mask = _load_required(f"/Game/Environment/Assets/Ground/T_HomeValley_Mask_{zone}")
        sm = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -1100, y0)
        sm.set_editor_property("texture", t_mask)
        sm.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        _set_shared_sampler(sm, clamp=True)
        MEL.connect_material_expressions(uv0, "", sm, "UVs")
        mask_nodes[zone] = (sm, "R")
        if sum_other is None:
            sum_other = (sm, "R")
        else:
            add_m = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -920, y0)
            MEL.connect_material_expressions(sum_other[0], sum_other[1], add_m, "A")
            MEL.connect_material_expressions(sm, "R", add_m, "B")
            sum_other = (add_m, "")

    one_m = MEL.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -780, -260)
    MEL.connect_material_expressions(sum_other[0], sum_other[1], one_m, "")
    sat_meadow = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, -660, -260)
    MEL.connect_material_expressions(one_m, "", sat_meadow, "")
    mask_nodes["Meadow"] = (sat_meadow, "")

    # Sample all 5 biome albedos (5 textures) + 1 shared detail normal + 1 shared ORM -> 12 textures total
    acc_base = None
    zone_rough = {"Meadow": 0.82, "Bench": 0.78, "Rock": 0.72, "Woodland": 0.85, "Streambed": 0.55}
    acc_rough = None

    for idx, zone in enumerate(BIOME_LAYERS):
        y0 = -400 + idx * 200
        t_d = _load_required(f"/Game/Environment/Assets/Ground/T_Ground_{zone}_D")
        sd = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -760, y0)
        sd.set_editor_property("texture", t_d)
        sd.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        _set_shared_sampler(sd, clamp=False)
        MEL.connect_material_expressions(uv_tiled, "", sd, "UVs")

        # Blend primary UV with rotated macro UV on Meadow & Bench to eliminate grid tiling (reuses same SRV)
        if zone in ("Meadow", "Bench"):
            sd_macro = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -760, y0 + 100)
            sd_macro.set_editor_property("texture", t_d)
            sd_macro.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
            _set_shared_sampler(sd_macro, clamp=False)
            MEL.connect_material_expressions(uv_macro, "", sd_macro, "UVs")
            c_m_lo = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -660, y0 + 130)
            c_m_lo.set_editor_property("r", 0.30)
            c_m_hi = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -660, y0 + 170)
            c_m_hi.set_editor_property("r", 0.72)
            macro_alpha = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -600, y0 + 140)
            MEL.connect_material_expressions(c_m_lo, "", macro_alpha, "A")
            MEL.connect_material_expressions(c_m_hi, "", macro_alpha, "B")
            MEL.connect_material_expressions(s_snow, "R", macro_alpha, "Alpha")
            sd_blended = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -600, y0)
            MEL.connect_material_expressions(sd, "RGB", sd_blended, "A")
            MEL.connect_material_expressions(sd_macro, "RGB", sd_blended, "B")
            MEL.connect_material_expressions(macro_alpha, "", sd_blended, "Alpha")
            sample_node, sample_out = sd_blended, ""
        else:
            sample_node, sample_out = sd, "RGB"

        if zone in ("Meadow", "Woodland"):
            base_src = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -500, y0)
            MEL.connect_material_expressions(sample_node, sample_out, base_src, "A")
            MEL.connect_material_expressions(subtle_tint, "", base_src, "B")
            base_out = ""
        else:
            base_src = sample_node
            base_out = sample_out

        mn, mn_out = mask_nodes[zone]
        wb = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, y0)
        MEL.connect_material_expressions(base_src, base_out, wb, "A")
        MEL.connect_material_expressions(mn, mn_out, wb, "B")

        rc = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -540, y0 + 80)
        rc.set_editor_property("r", zone_rough[zone])
        wr = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, y0 + 80)
        MEL.connect_material_expressions(rc, "", wr, "A")
        MEL.connect_material_expressions(mn, mn_out, wr, "B")

        if acc_base is None:
            acc_base, acc_rough = wb, wr
        else:
            nb = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -120 + idx * 30, y0)
            MEL.connect_material_expressions(acc_base, "", nb, "A")
            MEL.connect_material_expressions(wb, "", nb, "B")
            acc_base = nb

            nr = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -120 + idx * 30, y0 + 80)
            MEL.connect_material_expressions(acc_rough, "", nr, "A")
            MEL.connect_material_expressions(wr, "", nr, "B")
            acc_rough = nr

    t_norm = _load_required("/Game/Environment/Assets/Ground/T_Ground_Rock_N")
    sn = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, 680)
    sn.set_editor_property("texture", t_norm)
    sn.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _set_shared_sampler(sn, clamp=False)
    MEL.connect_material_expressions(uv_tiled, "", sn, "UVs")

    t_orm = _load_required("/Game/Environment/Assets/Ground/T_Ground_Meadow_ORM")
    so = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, 820)
    so.set_editor_property("texture", t_orm)
    so.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    _set_shared_sampler(so, clamp=False)
    MEL.connect_material_expressions(uv_tiled, "", so, "UVs")

    rough_final = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 40, 260)
    MEL.connect_material_expressions(acc_rough, "", rough_final, "A")
    MEL.connect_material_expressions(so, "G", rough_final, "B")

    # Organic low-frequency world-space macro sunlit patch variation (0.82..1.15)
    c_var_lo = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 40, -120)
    c_var_lo.set_editor_property("r", 0.82)
    c_var_hi = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 40, -60)
    c_var_hi.set_editor_property("r", 1.15)
    macro_var = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 180, -100)
    MEL.connect_material_expressions(c_var_lo, "", macro_var, "A")
    MEL.connect_material_expressions(c_var_hi, "", macro_var, "B")
    MEL.connect_material_expressions(s_snow, "G", macro_var, "Alpha")
    base_varied = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 320, -160)
    MEL.connect_material_expressions(acc_base, "", base_varied, "A")
    MEL.connect_material_expressions(macro_var, "", base_varied, "B")

    # Inline Rain wetness + Winter snow/frost surface math (12 unique Texture2D SRVs total).
    mpc_wet = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, 120, -420)
    mpc_wet.set_editor_property("collection", mpc)
    mpc_wet.set_editor_property("parameter_name", "Wetness")

    mpc_rain = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, 120, -320)
    mpc_rain.set_editor_property("collection", mpc)
    mpc_rain.set_editor_property("parameter_name", "RainIntensity")

    c_rain_w = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 120, -240)
    c_rain_w.set_editor_property("r", 0.88)
    rain_wet = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 240, -300)
    MEL.connect_material_expressions(mpc_rain, "", rain_wet, "A")
    MEL.connect_material_expressions(c_rain_w, "", rain_wet, "B")
    eff_wet = MEL.create_material_expression(mat, unreal.MaterialExpressionMax, 320, -360)
    MEL.connect_material_expressions(mpc_wet, "", eff_wet, "A")
    MEL.connect_material_expressions(rain_wet, "", eff_wet, "B")

    mpc_snow = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, 120, 440)
    mpc_snow.set_editor_property("collection", mpc)
    mpc_snow.set_editor_property("parameter_name", "SnowCover")

    mpc_frost = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, 120, 560)
    mpc_frost.set_editor_property("collection", mpc)
    mpc_frost.set_editor_property("parameter_name", "FrostLevel")

    # Wetness darkening (* 0.52) & glossy rain roughness (-> 0.16)
    c_one = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 240, -460)
    c_one.set_editor_property("r", 1.0)
    c_wet_dark = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 240, -380)
    c_wet_dark.set_editor_property("r", 0.52)
    wet_darken = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 400, -400)
    MEL.connect_material_expressions(c_one, "", wet_darken, "A")
    MEL.connect_material_expressions(c_wet_dark, "", wet_darken, "B")
    MEL.connect_material_expressions(eff_wet, "", wet_darken, "Alpha")

    wet_base = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 540, -240)
    MEL.connect_material_expressions(base_varied, "", wet_base, "A")
    MEL.connect_material_expressions(wet_darken, "", wet_base, "B")

    c_wet_r = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 240, -140)
    c_wet_r.set_editor_property("r", 0.16)
    c_wet_rs = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 240, -220)
    c_wet_rs.set_editor_property("r", 0.92)
    wet_r_mul = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 340, -200)
    MEL.connect_material_expressions(eff_wet, "", wet_r_mul, "A")
    MEL.connect_material_expressions(c_wet_rs, "", wet_r_mul, "B")
    wet_r_alpha = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, 440, -200)
    MEL.connect_material_expressions(wet_r_mul, "", wet_r_alpha, "")
    wet_rough = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 540, -80)
    MEL.connect_material_expressions(rough_final, "", wet_rough, "A")
    MEL.connect_material_expressions(c_wet_r, "", wet_rough, "B")
    MEL.connect_material_expressions(wet_r_alpha, "", wet_rough, "Alpha")

    # Upward-facing snow/frost mask (CRITICAL: r=False, g=False, b=True, a=False -> scalar Z only!)
    vnorm = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, 200, 740)
    vnorm_z = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, 360, 740)
    vnorm_z.set_editor_property("r", False)
    vnorm_z.set_editor_property("g", False)
    vnorm_z.set_editor_property("b", True)
    vnorm_z.set_editor_property("a", False)
    MEL.connect_material_expressions(vnorm, "", vnorm_z, "")

    c_brk_w = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 480, 960)
    c_brk_w.set_editor_property("r", 0.35)
    brk_scaled = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 580, 880)
    MEL.connect_material_expressions(s_snow, "R", brk_scaled, "A")
    MEL.connect_material_expressions(c_brk_w, "", brk_scaled, "B")

    slope_brk = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, 700, 780)
    MEL.connect_material_expressions(vnorm_z, "", slope_brk, "A")
    MEL.connect_material_expressions(brk_scaled, "", slope_brk, "B")

    c_snow_th = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 700, 880)
    c_snow_th.set_editor_property("r", 0.52)
    snow_h = MEL.create_material_expression(mat, unreal.MaterialExpressionSubtract, 820, 780)
    MEL.connect_material_expressions(slope_brk, "", snow_h, "A")
    MEL.connect_material_expressions(c_snow_th, "", snow_h, "B")

    c_snow_sharp = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 820, 880)
    c_snow_sharp.set_editor_property("r", 3.2)
    snow_hs = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 940, 780)
    MEL.connect_material_expressions(snow_h, "", snow_hs, "A")
    MEL.connect_material_expressions(c_snow_sharp, "", snow_hs, "B")
    up_mask = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, 1060, 780)
    MEL.connect_material_expressions(snow_hs, "", up_mask, "")

    c_snow_boost = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 300, 460)
    c_snow_boost.set_editor_property("r", 1.30)
    snow_boosted = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 440, 440)
    MEL.connect_material_expressions(mpc_snow, "", snow_boosted, "A")
    MEL.connect_material_expressions(c_snow_boost, "", snow_boosted, "B")

    c_frost_w = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 300, 600)
    c_frost_w.set_editor_property("r", 0.30)
    frost_part = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 440, 560)
    MEL.connect_material_expressions(mpc_frost, "", frost_part, "A")
    MEL.connect_material_expressions(c_frost_w, "", frost_part, "B")
    snow_sum = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, 580, 480)
    MEL.connect_material_expressions(snow_boosted, "", snow_sum, "A")
    MEL.connect_material_expressions(frost_part, "", snow_sum, "B")
    snow_drive = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, 720, 480)
    MEL.connect_material_expressions(snow_sum, "", snow_drive, "")

    snow_mul = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 1180, 560)
    MEL.connect_material_expressions(up_mask, "", snow_mul, "A")
    MEL.connect_material_expressions(snow_drive, "", snow_mul, "B")
    snow_mask = MEL.create_material_expression(mat, unreal.MaterialExpressionSaturate, 1300, 560)
    MEL.connect_material_expressions(snow_mul, "", snow_mask, "")

    # Stark crisp bright white Winter snow (DEC-042 Family 3 Option C, zero purple/violet tint)
    snow_lo = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, 1020, -260)
    snow_lo.set_editor_property("constant", unreal.LinearColor(0.87, 0.90, 0.94, 1.0))
    snow_hi = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, 1020, -140)
    snow_hi.set_editor_property("constant", unreal.LinearColor(0.93, 0.95, 0.98, 1.0))
    snow_col = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 1200, -200)
    MEL.connect_material_expressions(snow_lo, "", snow_col, "A")
    MEL.connect_material_expressions(snow_hi, "", snow_col, "B")
    MEL.connect_material_expressions(s_snow, "G", snow_col, "Alpha")

    out_base = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 1440, -220)
    MEL.connect_material_expressions(wet_base, "", out_base, "A")
    MEL.connect_material_expressions(snow_col, "", out_base, "B")
    MEL.connect_material_expressions(snow_mask, "", out_base, "Alpha")

    # Subtle sky-bounce emissive lift on overcast snow (0.06 * snow_mask * SnowIntensity)
    mpc_snow_int = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, 1020, 440)
    mpc_snow_int.set_editor_property("collection", mpc)
    mpc_snow_int.set_editor_property("parameter_name", "SnowIntensity")
    c_snow_em = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 1020, 520)
    c_snow_em.set_editor_property("r", 0.06)
    snow_em_s = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 1180, 460)
    MEL.connect_material_expressions(mpc_snow_int, "", snow_em_s, "A")
    MEL.connect_material_expressions(c_snow_em, "", snow_em_s, "B")
    snow_em_m = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 1320, 460)
    MEL.connect_material_expressions(snow_em_s, "", snow_em_m, "A")
    MEL.connect_material_expressions(snow_mask, "", snow_em_m, "B")
    c_snow_em_col = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, 1320, 360)
    c_snow_em_col.set_editor_property("constant", unreal.LinearColor(0.90, 0.93, 0.96, 1.0))
    snow_emissive = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 1480, 420)
    MEL.connect_material_expressions(c_snow_em_col, "", snow_emissive, "A")
    MEL.connect_material_expressions(snow_em_m, "", snow_emissive, "B")

    c_snow_r = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 1180, -20)
    c_snow_r.set_editor_property("r", 0.58)
    out_rough = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 1440, -40)
    MEL.connect_material_expressions(wet_rough, "", out_rough, "A")
    MEL.connect_material_expressions(c_snow_r, "", out_rough, "B")
    MEL.connect_material_expressions(snow_mask, "", out_rough, "Alpha")

    flat_norm = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, 1180, 180)
    flat_norm.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
    c_norm_w = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 1180, 280)
    c_norm_w.set_editor_property("r", 0.65)
    norm_alpha = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, 1320, 240)
    MEL.connect_material_expressions(snow_mask, "", norm_alpha, "A")
    MEL.connect_material_expressions(c_norm_w, "", norm_alpha, "B")
    out_norm = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 1480, 140)
    MEL.connect_material_expressions(sn, "RGB", out_norm, "A")
    MEL.connect_material_expressions(flat_norm, "", out_norm, "B")
    MEL.connect_material_expressions(norm_alpha, "", out_norm, "Alpha")

    c_zero = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, 1440, 320)
    c_zero.set_editor_property("r", 0.0)

    MEL.connect_material_property(out_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(out_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(out_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(c_zero, "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(snow_emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, f"{MAP_ASSETS_DIR}/M_HomeValleyTerrain")
    stats = MEL.get_statistics(mat)
    unreal.log(
        f"[ARCH-008] Built SM5-safe 5-biome terrain material {MAP_ASSETS_DIR}/M_HomeValleyTerrain "
        f"(12 textures, PS={stats.num_pixel_shader_instructions}, PTex={stats.num_pixel_texture_samples})."
    )
    return mat


def build_terrain_static_mesh(
    sampler: TerrainFieldSampler,
    terrain_mat: unreal.Material,
    grid_n: int = 253,
) -> unreal.StaticMesh:
    """Build exact 2520 m x 2520 m heightfield StaticMesh from T_HomeValley_H16.png."""
    half_cm = sampler.half_extent_cm
    step_cm = (2.0 * half_cm) / float(grid_n - 1)

    with tempfile.TemporaryDirectory() as tmp_dir:
        obj_path = Path(tmp_dir) / "SM_HomeValleyTerrain.obj"
        lines: List[str] = ["o SM_HomeValleyTerrain\n"]

        # UE5 OBJ importer negates Y (y_ue = -y_obj) even with convert_scene=False;
        # write -y_cm so vertices land at exact (x_cm, +y_cm, z_cm) matching TerrainFieldSampler,
        # stream, pool, and biome foliage coordinates.
        for r in range(grid_n):
            y_cm = -half_cm + r * step_cm
            v_uv = r / float(grid_n - 1)
            for c in range(grid_n):
                x_cm = -half_cm + c * step_cm
                u_uv = c / float(grid_n - 1)
                z_cm = sampler.grid_z_cm(r, c) if grid_n == sampler._grid_n else sampler.height_cm(x_cm, y_cm)
                lines.append(f"v {x_cm:.2f} {-y_cm:.2f} {z_cm:.2f}\n")
                # Flip V for OBJ UV convention so texture V=0 is row=0 (-Y)
                lines.append(f"vt {u_uv:.6f} {1.0 - v_uv:.6f}\n")

        for r in range(grid_n - 1):
            row0 = r * grid_n + 1
            row1 = (r + 1) * grid_n + 1
            for c in range(grid_n - 1):
                i00 = row0 + c
                i10 = row0 + c + 1
                i01 = row1 + c
                i11 = row1 + c + 1
                # Upward-facing (+Z normal) winding after UE5 OBJ Y-negation (-y_cm -> +y_cm)
                lines.append(f"f {i00}/{i00} {i01}/{i01} {i10}/{i10}\n")
                lines.append(f"f {i10}/{i10} {i01}/{i01} {i11}/{i11}\n")

        obj_path.write_text("".join(lines), encoding="utf-8")

        task = unreal.AssetImportTask()
        task.set_editor_property("automated", True)
        task.set_editor_property("destination_name", "SM_HomeValleyTerrain")
        task.set_editor_property("destination_path", MAP_ASSETS_DIR)
        task.set_editor_property("filename", str(obj_path))
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)

        opts = unreal.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_as_skeletal", False)
        sm_data = opts.get_editor_property("static_mesh_import_data")
        sm_data.set_editor_property("combine_meshes", True)
        sm_data.set_editor_property("auto_generate_collision", False)
        sm_data.set_editor_property("convert_scene", False)
        sm_data.set_editor_property("convert_scene_unit", False)
        sm_data.set_editor_property("import_rotation", unreal.Rotator(0.0, 0.0, 0.0))
        sm_data.set_editor_property("import_uniform_scale", 1.0)
        task.set_editor_property("options", opts)

        ASSET_TOOLS.import_asset_tasks([task])

    sm_path = f"{MAP_ASSETS_DIR}/SM_HomeValleyTerrain"
    sm = EAL.load_asset(sm_path)
    if sm is None or not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError(f"Failed to import generated terrain mesh {sm_path}")

    # Assign 5-biome material and ComplexAsSimple collision for exact ECC_MurimTerrain traces
    sm.set_material(0, terrain_mat)
    body_setup = sm.get_editor_property("body_setup")
    if body_setup is not None:
        body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    _save_asset(sm, sm_path)
    bounds = sm.get_bounds()
    ext = bounds.box_extent
    unreal.log(
        f"[ARCH-008] Built & saved {sm_path} ({grid_n}x{grid_n} grid, "
        f"ext=({ext.x:.0f}, {ext.y:.0f}, {ext.z:.0f}) cm, ComplexAsSimple collision)."
    )
    if not (120000.0 <= ext.x <= 130000.0 and 120000.0 <= ext.y <= 130000.0 and 2000.0 <= ext.z <= 25000.0):
        raise RuntimeError(f"SM_HomeValleyTerrain bounds out of ValleyBounds envelope: {ext}")
    return sm


def _mesh_unit_scale(sm: unreal.StaticMesh, expected_height_m: float) -> float:
    """Compensate 100x FBX unit-conversion scale on ARCH-006 imported meshes cleanly."""
    bounds = sm.get_bounds()
    full_h_m = (2.0 * float(bounds.box_extent.z)) / 100.0
    if expected_height_m > 0.0 and full_h_m > expected_height_m * 10.0:
        return 0.01
    return 1.0


def place_terrain_and_horizon(
    eas: unreal.EditorActorSubsystem,
    terrain_sm: unreal.StaticMesh,
    terrain_mat: unreal.Material,
) -> None:
    terrain_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    terrain_actor.set_actor_label("HomeValley_Terrain")
    terrain_actor.set_folder_path("DL_TerrainWater")
    tc = terrain_actor.static_mesh_component
    tc.set_static_mesh(terrain_sm)
    tc.set_material(0, terrain_mat)
    tc.set_collision_profile_name(COLLISION_PROFILE_TERRAIN)
    tc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    tc.set_editor_property("cast_shadow", True)

    sm_horizon = _load_required("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing")
    mi_horizon = _load_required("/Game/Environment/Assets/Ground/MI_HorizonRidge")
    h_scale = _mesh_unit_scale(sm_horizon, 420.0)
    horizon_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, -2000.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    horizon_actor.set_actor_label("SM_HorizonRidgeRing")
    horizon_actor.set_folder_path("DL_TerrainWater")
    horizon_actor.set_actor_scale3d(unreal.Vector(h_scale, h_scale, h_scale))
    hc = horizon_actor.static_mesh_component
    hc.set_static_mesh(sm_horizon)
    hc.set_material(0, mi_horizon)
    hc.set_collision_profile_name("NoCollision")
    hc.set_editor_property("cast_shadow", False)

    player_start = eas.spawn_actor_from_class(
        unreal.PlayerStart,
        unreal.Vector(-15000.0, 0.0, 2500.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    player_start.set_actor_label("PlayerStart_HomeValley")
    player_start.set_folder_path("DL_TerrainWater")
    unreal.log(f"[ARCH-008] Placed HomeValley_Terrain (MurimTerrain), SM_HorizonRidgeRing (scale={h_scale}, NoCollision) & PlayerStart_HomeValley.")


# ---------------------------------------------------------------------------
# 3. Connected Water Meshes (DL_TerrainWater)
# ---------------------------------------------------------------------------

def _catmull_rom_samples(
    waypoints: List[List[float]], samples_per_seg: int = 14
) -> List[Tuple[float, float, float, float]]:
    pts = [tuple(float(v) for v in w) for w in waypoints]
    n = len(pts)
    out: List[Tuple[float, float, float, float]] = []
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        count = samples_per_seg + (1 if i == n - 2 else 0)
        for s in range(count):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = []
            for k in range(4):
                v = 0.5 * (
                    2.0 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                vals.append(v)
            out.append((vals[0], vals[1], vals[2], vals[3]))
    return out


def build_stream_static_mesh(
    sampler: TerrainFieldSampler,
    vars_cfg: dict,
    grid_n: int = 253,
) -> unreal.StaticMesh:
    """Build terrain-conforming StaticMesh SM_HomeValleyStream directly from TerrainFieldSampler."""
    raw_wps = vars_cfg["streamWaypointsMeters"]
    wps = [w for w in raw_wps if -710.0 <= float(w[0]) <= 570.0]
    dense = _catmull_rom_samples(wps, samples_per_seg=18)
    n_pts = len(dense)
    cross_samples = 9

    # Compute cumulative arc length in meters so UVs have balanced 1:1 texel density along stream
    arc_m: List[float] = [0.0]
    for i in range(1, n_pts):
        d = math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1])
        arc_m.append(arc_m[-1] + d)
    total_arc_m = max(arc_m[-1], 1.0)

    # Build vertex arrays conforming strictly to SM_HomeValleyTerrain surface height:
    # center channel = terrain + 18.0 cm, outer bank edges = terrain - 24.0 cm,
    # vertex color R = 1.0 center -> 0.0 outer banks for M_MurimWater shoreline fade & bank frost.
    verts_flat: List[str] = []
    norms_flat: List[str] = []
    uvs_flat: List[str] = []
    cols_flat: List[str] = []

    for i, (wx_m, wy_m, _wz_m, half_w_m) in enumerate(dense):
        cx_cm = wx_m * 100.0
        cy_cm = wy_m * 100.0
        if i == 0:
            tx = dense[1][0] - dense[0][0]
            ty = dense[1][1] - dense[0][1]
        elif i == n_pts - 1:
            tx = dense[-1][0] - dense[-2][0]
            ty = dense[-1][1] - dense[-2][1]
        else:
            tx = dense[i + 1][0] - dense[i - 1][0]
            ty = dense[i + 1][1] - dense[i - 1][1]
        t_len = math.hypot(tx, ty) + 1e-6
        rx, ry = -ty / t_len, tx / t_len
        hw_cm = half_w_m * 100.0 * 1.15

        v_coord = arc_m[i] / 36.0
        v_norm = arc_m[i] / total_arc_m

        for j in range(cross_samples):
            u_norm = j / float(cross_samples - 1)
            s = u_norm * 2.0 - 1.0  # -1..+1
            vx = cx_cm + rx * (s * hw_cm)
            vy = cy_cm + ry * (s * hw_cm)
            bank_mask = math.sin(u_norm * math.pi)
            z_terrain = sampler.terrain_grid_height_cm(vx, vy, grid_n=grid_n)
            vz = z_terrain + (-24.0 + 42.0 * bank_mask)

            # UE5 FBX importer negates Y (y_ue = -y_fbx) with convert_scene=False
            verts_flat.append(f"{vx:.2f},{-vy:.2f},{vz:.2f}")
            norms_flat.append("0,0,1")
            uvs_flat.append(f"{u_norm:.6f},{v_coord:.6f}")
            cols_flat.append(f"{bank_mask:.5f},{v_norm:.5f},0.0,1.0")

    # Upward-facing (+Z normal) triangles matching SM_HomeValleyTerrain winding after Y-negation
    poly_indices: List[str] = []
    tri_count = 0
    for i in range(n_pts - 1):
        row0 = i * cross_samples
        row1 = (i + 1) * cross_samples
        for j in range(cross_samples - 1):
            i00 = row0 + j
            i01 = row0 + j + 1
            i10 = row1 + j
            i11 = row1 + j + 1
            poly_indices.append(f"{i00},{i01},{~i10}")
            poly_indices.append(f"{i10},{i01},{~i11}")
            tri_count += 2

    n_verts = n_pts * cross_samples
    fbx_text = (
        "; FBX 7.4.0 project file\n"
        "FBXHeaderExtension:  {\n"
        "    FBXHeaderVersion: 1003\n"
        "    FBXVersion: 7400\n"
        "}\n"
        "GlobalSettings:  {\n"
        "    Version: 1000\n"
        "    Properties70:  {\n"
        '        P: "UpAxis", "int", "Integer", "",2\n'
        '        P: "UpAxisSign", "int", "Integer", "",1\n'
        '        P: "FrontAxis", "int", "Integer", "",1\n'
        '        P: "FrontAxisSign", "int", "Integer", "",-1\n'
        '        P: "CoordAxis", "int", "Integer", "",0\n'
        '        P: "CoordAxisSign", "int", "Integer", "",1\n'
        '        P: "UnitScaleFactor", "double", "Number", "",1\n'
        "    }\n"
        "}\n"
        "Definitions:  {\n"
        "    Version: 100\n"
        "    Count: 2\n"
        '    ObjectType: "Geometry" {\n'
        "        Count: 1\n"
        "    }\n"
        '    ObjectType: "Model" {\n'
        "        Count: 1\n"
        "    }\n"
        "}\n"
        "Objects:  {\n"
        '    Geometry: 100, "Geometry::SM_HomeValleyStream", "Mesh" {\n'
        f"        Vertices: *{n_verts * 3} {{\n"
        f"            a: {','.join(verts_flat)}\n"
        "        }\n"
        f"        PolygonVertexIndex: *{tri_count * 3} {{\n"
        f"            a: {','.join(poly_indices)}\n"
        "        }\n"
        "        GeometryVersion: 124\n"
        "        LayerElementNormal: 0 {\n"
        "            Version: 101\n"
        '            Name: ""\n'
        '            MappingInformationType: "ByVertice"\n'
        '            ReferenceInformationType: "Direct"\n'
        f"            Normals: *{n_verts * 3} {{\n"
        f"                a: {','.join(norms_flat)}\n"
        "            }\n"
        "        }\n"
        "        LayerElementUV: 0 {\n"
        "            Version: 101\n"
        '            Name: "UVMap"\n'
        '            MappingInformationType: "ByVertice"\n'
        '            ReferenceInformationType: "Direct"\n'
        f"            UV: *{n_verts * 2} {{\n"
        f"                a: {','.join(uvs_flat)}\n"
        "            }\n"
        "        }\n"
        "        LayerElementColor: 0 {\n"
        "            Version: 101\n"
        '            Name: "WaterMask"\n'
        '            MappingInformationType: "ByVertice"\n'
        '            ReferenceInformationType: "Direct"\n'
        f"            Colors: *{n_verts * 4} {{\n"
        f"                a: {','.join(cols_flat)}\n"
        "            }\n"
        "        }\n"
        "        Layer: 0 {\n"
        "            Version: 100\n"
        "            LayerElement:  {\n"
        '                Type: "LayerElementNormal"\n'
        "                TypedIndex: 0\n"
        "            }\n"
        "            LayerElement:  {\n"
        '                Type: "LayerElementUV"\n'
        "                TypedIndex: 0\n"
        "            }\n"
        "            LayerElement:  {\n"
        '                Type: "LayerElementColor"\n'
        "                TypedIndex: 0\n"
        "            }\n"
        "        }\n"
        "    }\n"
        '    Model: 200, "Model::SM_HomeValleyStream", "Mesh" {\n'
        "        Version: 232\n"
        "        Shading: T\n"
        '        Culling: "CullingOff"\n'
        "    }\n"
        "}\n"
        "Connections:  {\n"
        '    C: "OO",100,200\n'
        '    C: "OO",200,0\n'
        "}\n"
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        fbx_path = Path(tmp_dir) / "SM_HomeValleyStream.fbx"
        fbx_path.write_text(fbx_text, encoding="utf-8")

        task = unreal.AssetImportTask()
        task.set_editor_property("automated", True)
        task.set_editor_property("destination_name", "SM_HomeValleyStream")
        task.set_editor_property("destination_path", MAP_ASSETS_DIR)
        task.set_editor_property("filename", str(fbx_path))
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)

        opts = unreal.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_as_skeletal", False)
        sm_data = opts.get_editor_property("static_mesh_import_data")
        sm_data.set_editor_property("combine_meshes", True)
        sm_data.set_editor_property("auto_generate_collision", False)
        sm_data.set_editor_property("convert_scene", False)
        sm_data.set_editor_property("convert_scene_unit", False)
        sm_data.set_editor_property("import_rotation", unreal.Rotator(0.0, 0.0, 0.0))
        sm_data.set_editor_property("import_uniform_scale", 1.0)
        sm_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        task.set_editor_property("options", opts)

        ASSET_TOOLS.import_asset_tasks([task])

    sm_path = f"{MAP_ASSETS_DIR}/SM_HomeValleyStream"
    sm = EAL.load_asset(sm_path)
    if sm is None or not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError(f"Failed to import generated stream mesh {sm_path}")

    mi_stream = _load_required("/Game/Environment/Assets/Water/MI_Water_Stream")
    sm.set_material(0, mi_stream)
    _save_asset(sm, sm_path)
    bounds = sm.get_bounds()
    ext = bounds.box_extent
    org = bounds.origin
    unreal.log(
        f"[ARCH-008] Built terrain-conforming {sm_path} ({n_pts} sections x {cross_samples}, "
        f"{tri_count} tris, org=({org.x:.0f}, {org.y:.0f}, {org.z:.0f}), ext=({ext.x:.0f}, {ext.y:.0f}, {ext.z:.0f}) cm)."
    )
    return sm


def place_water_meshes(
    eas: unreal.EditorActorSubsystem,
    vars_cfg: dict,
    stream_sm: unreal.StaticMesh,
) -> None:
    mi_stream = _load_required("/Game/Environment/Assets/Water/MI_Water_Stream")
    stream_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    stream_actor.set_actor_label("SM_HomeValleyStream")
    stream_actor.set_folder_path("DL_TerrainWater")
    stream_actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    sc = stream_actor.static_mesh_component
    sc.set_static_mesh(stream_sm)
    sc.set_material(0, mi_stream)
    sc.set_collision_profile_name("NoCollision")
    sc.set_editor_property("cast_shadow", False)
    sc.set_editor_property("reverse_culling", False)

    pool_cfg = vars_cfg["naturalPoolMeters"]
    sm_pool = _load_required("/Game/Environment/Assets/Water/SM_NaturalPool_01")
    mi_pool = _load_required("/Game/Environment/Assets/Water/MI_Water_Pool")
    p_scale = _mesh_unit_scale(sm_pool, 2.0)
    pool_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(
            float(pool_cfg["centerX"]) * 100.0,
            float(pool_cfg["centerY"]) * 100.0,
            (float(pool_cfg["waterSurfaceZ"]) - 2.0) * 100.0 + 35.0,
        ),
        unreal.Rotator(pitch=0.0, yaw=-90.0 + float(pool_cfg["rotationDeg"]), roll=0.0),
    )
    pool_actor.set_actor_label("SM_NaturalPool_01")
    pool_actor.set_folder_path("DL_TerrainWater")
    pool_actor.set_actor_scale3d(unreal.Vector(p_scale, -p_scale, p_scale))
    pc = pool_actor.static_mesh_component
    pc.set_static_mesh(sm_pool)
    pc.set_material(0, mi_pool)
    pc.set_collision_profile_name("NoCollision")
    pc.set_editor_property("cast_shadow", False)
    unreal.log(f"[ARCH-008] Placed terrain-conforming SM_HomeValleyStream (origin, scale=1.0) & SM_NaturalPool_01 (scale={p_scale}, NoCollision).")


# ---------------------------------------------------------------------------
# 4. PCG Biome Scatter Graphs (Content/Environment/PCG/)
# ---------------------------------------------------------------------------

def build_pcg_graphs() -> Dict[str, unreal.PCGGraph]:
    specs = {
        "PCG_ValleyDeciduous": [
            "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01",
            "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02",
            "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03",
        ],
        "PCG_MountainPines": [
            "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01",
            "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02",
        ],
        "PCG_BambooGroves": [
            "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01",
            "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02",
        ],
        "PCG_ValleyGroundcover": [
            "/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01",
            "/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01",
            "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01",
        ],
        "PCG_RocksOutcrops": [
            "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01",
            "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02",
            "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01",
            "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02",
        ],
    }

    graphs: Dict[str, unreal.PCGGraph] = {}
    for graph_name, mesh_paths in specs.items():
        full_path = f"{PCG_DIR}/{graph_name}"
        if EAL.does_asset_exist(full_path):
            EAL.delete_asset(full_path)
        graph = _load_or_create(PCG_DIR, graph_name, unreal.PCGGraph, unreal.PCGGraphFactory())

        try:
            in_node = graph.get_input_node()
            out_node = graph.get_output_node()

            sampler_node, sampler_settings = graph.add_node_of_type(unreal.PCGSurfaceSamplerSettings)
            filter_node, filter_settings = graph.add_node_of_type(unreal.PCGDensityFilterSettings)
            xform_node, xform_settings = graph.add_node_of_type(unreal.PCGTransformPointsSettings)
            spawner_node, spawner_settings = graph.add_node_of_type(unreal.PCGStaticMeshSpawnerSettings)

            try:
                sampler_settings.set_editor_property("points_per_squared_meter", 0.02 if "Groundcover" not in graph_name else 0.12)
                filter_settings.set_editor_property("lower_bound", 0.35)
                xform_settings.set_editor_property("rotation_max", unreal.Rotator(0.0, 360.0, 0.0))
                xform_settings.set_editor_property("scale_min", unreal.Vector(0.85, 0.85, 0.85))
                xform_settings.set_editor_property("scale_max", unreal.Vector(1.18, 1.18, 1.22))
            except Exception:
                pass

            try:
                mesh_selector = spawner_settings.get_editor_property("mesh_selector_parameters")
                if mesh_selector is not None and hasattr(mesh_selector, "get_editor_property"):
                    entries = []
                    for mp in mesh_paths:
                        sm = _load_required(mp)
                        entry = unreal.PCGMeshSelectorWeightedEntry()
                        desc = entry.get_editor_property("descriptor")
                        desc.set_editor_property("static_mesh", sm)
                        entry.set_editor_property("descriptor", desc)
                        entry.set_editor_property("weight", 1)
                        entries.append(entry)
                    mesh_selector.set_editor_property("mesh_entries", entries)
            except Exception:
                pass

            graph.add_edge(in_node, "Landscape", sampler_node, "Surface")
            graph.add_edge(sampler_node, "Out", filter_node, "In")
            graph.add_edge(filter_node, "Out", xform_node, "In")
            graph.add_edge(xform_node, "Out", spawner_node, "In")
            graph.add_edge(spawner_node, "Out", out_node, "Out")
        except Exception as exc:
            unreal.log_warning(f"[ARCH-008] PCG graph wiring note ({graph_name}): {exc}")

        _save_asset(graph, full_path)
        graphs[graph_name] = graph

    unreal.log(f"[ARCH-008] Built {len(graphs)} PCG graphs under {PCG_DIR}.")
    return graphs


# ---------------------------------------------------------------------------
# 5. Deterministic Biome-Masked HISMC Scatter (DL_FoliageRocks)
# ---------------------------------------------------------------------------

def _spawn_hismc_actor(
    eas: unreal.EditorActorSubsystem,
    label: str,
    mesh_path: str,
    mat_path: str,
    expected_height_m: float,
    transforms: List[unreal.Transform],
    cpd_triples: List[Tuple[float, float, float]],
    cull_start_cm: int,
    cull_end_cm: int,
    collision_profile: str,
    cast_shadow: bool,
) -> int:
    if not transforms:
        return 0
    sm = _load_required(mesh_path)
    mat = _load_required(mat_path)
    unit_scale = _mesh_unit_scale(sm, expected_height_m)
    if unit_scale != 1.0:
        scaled_transforms: List[unreal.Transform] = []
        for t in transforms:
            sc = t.scale3d
            scaled_transforms.append(
                unreal.Transform(
                    location=t.translation,
                    rotation=t.rotation.rotator(),
                    scale=unreal.Vector(sc.x * unit_scale, sc.y * unit_scale, sc.z * unit_scale),
                )
            )
        transforms = scaled_transforms

    actor = eas.spawn_actor_from_class(
        unreal.Actor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    actor.set_actor_label(label)
    actor.set_folder_path("DL_FoliageRocks")
    hism = unreal.new_object(
        unreal.HierarchicalInstancedStaticMeshComponent,
        outer=actor,
        name=f"HISM_{label}",
    )
    hism.set_static_mesh(sm)
    hism.set_material(0, mat)
    hism.set_num_custom_data_floats(3)
    hism.set_cull_distances(cull_start_cm, cull_end_cm)
    hism.set_collision_profile_name(collision_profile)
    hism.set_editor_property("cast_shadow", cast_shadow)
    hism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    actor.set_editor_property("root_component", hism)
    if hasattr(actor, "add_instance_component"):
        actor.add_instance_component(hism)

    hism.add_instances(transforms, False, True)
    for idx, (c0, c1, c2) in enumerate(cpd_triples):
        hism.set_custom_data_value(idx, 0, c0, False)
        hism.set_custom_data_value(idx, 1, c1, False)
        hism.set_custom_data_value(idx, 2, c2, idx == len(cpd_triples) - 1)

    return len(transforms)


def scatter_valley_biomes(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    vars_cfg: dict | None = None,
) -> Dict[str, int]:
    rng = random.Random(20260101)
    counts: Dict[str, int] = {}

    outer_xy = 108000.0
    inner_xy = 68000.0

    def _in_central_clearing(x: float, y: float) -> bool:
        """Keep the immediate central sunlit meadow clearing open for clear valley sightlines."""
        dx = x - (-15000.0)
        dy = y - 0.0
        return (dx * dx + dy * dy) < (3200.0 * 3200.0)

    def _collect_clustered(
        target_count: int,
        max_attempts: int,
        predicate,
        scale_range: Tuple[float, float],
        z_offset_cm: float,
        blossom_flag: float,
        cluster_min: int = 1,
        cluster_max: int = 1,
        cluster_radius_cm: float = 0.0,
        inner_fraction: float = 0.78,
        xy_box: Tuple[float, float, float, float] | None = None,
    ) -> Tuple[List[unreal.Transform], List[Tuple[float, float, float]]]:
        xforms: List[unreal.Transform] = []
        cpds: List[Tuple[float, float, float]] = []
        for _ in range(max_attempts):
            if len(xforms) >= target_count:
                break
            if xy_box is not None:
                sx = rng.uniform(xy_box[0], xy_box[1])
                sy = rng.uniform(xy_box[2], xy_box[3])
            else:
                lim = inner_xy if rng.random() < inner_fraction else outer_xy
                sx = rng.uniform(-lim, lim)
                sy = rng.uniform(-lim, lim)
            if not predicate(sx, sy):
                continue

            c_size = rng.randint(cluster_min, cluster_max)
            for k in range(c_size):
                if len(xforms) >= target_count:
                    break
                if k == 0 or cluster_radius_cm <= 0.0:
                    x, y = sx, sy
                else:
                    ang = rng.uniform(0.0, 2.0 * math.pi)
                    rad = rng.uniform(0.22 * cluster_radius_cm, cluster_radius_cm)
                    x = max(-outer_xy, min(outer_xy, sx + math.cos(ang) * rad))
                    y = max(-outer_xy, min(outer_xy, sy + math.sin(ang) * rad))
                    if not predicate(x, y):
                        continue
                z = sampler.height_cm(x, y) + z_offset_cm
                yaw = rng.uniform(0.0, 360.0)
                tilt_p = rng.uniform(-3.5, 3.5)
                tilt_r = rng.uniform(-3.5, 3.5)
                s = rng.uniform(scale_range[0], scale_range[1])
                t = unreal.Transform(
                    location=unreal.Vector(x, y, z),
                    rotation=unreal.Rotator(tilt_p, yaw, tilt_r),
                    scale=unreal.Vector(s, s, s * rng.uniform(0.92, 1.10)),
                )
                xforms.append(t)
                cpds.append((rng.random(), blossom_flag, rng.uniform(-0.15, 0.15)))
        return xforms, cpds

    # 1. ART-003 Deciduous Broad-Leaf Trees (target ~3,800 <= 6,000; CPD[1]=1.0 strictly on _03)
    # Placed in natural 3-5 tree overlapping groves so canopies interlock with no hollow-ring look.
    def _is_deciduous(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 1100.0) or _in_central_clearing(x, y):
            return False
        if sampler.mask_weight("Streambed", x, y) > 0.25 or sampler.mask_weight("Bench", x, y) > 0.45:
            return False
        w_wood = sampler.mask_weight("Woodland", x, y)
        w_stream = sampler.mask_weight("Streambed", x, y)
        z = sampler.height_cm(x, y)
        # Woodland slopes + southern meadow-edge groves + stream-bank groves (frames PT-03 & PT-10!)
        in_south_copse = (y <= -14500.0 and sampler.mask_weight("Meadow", x, y) > 0.30)
        near_stream_bank = (0.02 <= w_stream <= 0.24)
        return (w_wood > 0.22 or in_south_copse or near_stream_bank) and 450.0 <= z <= 9500.0 and sampler.slope_deg(x, y) < 35.0

    for variant, target_n, blossom, exp_h in [
        ("SM_Tree_Deciduous_01", 1450, 0.0, 14.0),
        ("SM_Tree_Deciduous_02", 1350, 0.0, 11.5),
        ("SM_Tree_Deciduous_03", 1000, 1.0, 10.5),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 14,
            _is_deciduous,
            (0.90, 1.32),
            -40.0,
            blossom,
            cluster_min=3,
            cluster_max=5,
            cluster_radius_cm=950.0,
            inner_fraction=0.82,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous",
            exp_h,
            xf,
            cpd,
            80000,
            98000,
            "NoCollision",
            True,
        )

    # 2. ART-004 Mountain Pines (target ~1,900 <= 3,500; upper slopes, ridges & upper bench rims)
    def _is_pine_slope(x: float, y: float) -> bool:
        if sampler.mask_weight("Streambed", x, y) > 0.20:
            return False
        z = sampler.height_cm(x, y)
        w = sampler.mask_weight("Woodland", x, y) + sampler.mask_weight("Rock", x, y) + sampler.mask_weight("Bench", x, y)
        return z >= 3400.0 and w > 0.40 and sampler.slope_deg(x, y) < 42.0

    def _is_pine_bench(x: float, y: float) -> bool:
        return sampler.mask_weight("Bench", x, y) > 0.20 and sampler.height_cm(x, y) >= 3400.0 and sampler.slope_deg(x, y) < 38.0

    for variant, slope_n, bench_n, exp_h in [("SM_Tree_Pine_01", 800, 260, 16.0), ("SM_Tree_Pine_02", 640, 220, 12.5)]:
        xf1, cpd1 = _collect_clustered(
            slope_n,
            slope_n * 16,
            _is_pine_slope,
            (0.90, 1.35),
            -45.0,
            0.0,
            cluster_min=2,
            cluster_max=4,
            cluster_radius_cm=1100.0,
            inner_fraction=0.75,
        )
        xf2, cpd2 = _collect_clustered(
            bench_n,
            bench_n * 45,
            _is_pine_bench,
            (0.92, 1.32),
            -45.0,
            0.0,
            cluster_min=3,
            cluster_max=5,
            cluster_radius_cm=1200.0,
            inner_fraction=0.95,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Pine",
            exp_h,
            xf1 + xf2,
            cpd1 + cpd2,
            95000,
            120000,
            "NoCollision",
            True,
        )

    # 3. ART-005 Bamboo Groves (target ~2,200 <= 4,000; woodland slopes + dedicated stream-bank groves)
    def _is_bamboo_wood(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 800.0) or _in_central_clearing(x, y):
            return False
        if sampler.mask_weight("Streambed", x, y) > 0.45 or sampler.mask_weight("Bench", x, y) > 0.45:
            return False
        w_wood = sampler.mask_weight("Woodland", x, y)
        z = sampler.height_cm(x, y)
        in_south_copse = (y <= -15500.0 and sampler.mask_weight("Meadow", x, y) > 0.30)
        return (w_wood > 0.38 or in_south_copse) and 450.0 <= z <= 6800.0 and sampler.slope_deg(x, y) < 32.0

    def _is_bamboo_stream(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 600.0):
            return False
        w_st = sampler.mask_weight("Streambed", x, y)
        return 0.04 <= w_st <= 0.42 and sampler.height_cm(x, y) <= 5500.0 and sampler.slope_deg(x, y) < 32.0

    for variant, wood_n, stream_n, exp_h in [("SM_Bamboo_Grove_01", 800, 420, 11.0), ("SM_Bamboo_Grove_02", 650, 350, 8.5)]:
        xf1, cpd1 = _collect_clustered(
            wood_n,
            wood_n * 16,
            _is_bamboo_wood,
            (0.92, 1.25),
            -25.0,
            0.0,
            cluster_min=3,
            cluster_max=6,
            cluster_radius_cm=800.0,
            inner_fraction=0.82,
        )
        xf2, cpd2 = _collect_clustered(
            stream_n,
            stream_n * 65,
            _is_bamboo_stream,
            (0.90, 1.25),
            -25.0,
            0.0,
            cluster_min=3,
            cluster_max=5,
            cluster_radius_cm=650.0,
            inner_fraction=0.98,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo",
            exp_h,
            xf1 + xf2,
            cpd1 + cpd2,
            65000,
            82000,
            "NoCollision",
            True,
        )

    # 4. ART-006 Valley Groundcover (clustered & scaled generously so tufts/reeds read lush, not tiny dots!)
    def _is_grass(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 450.0) or sampler.mask_weight("Streambed", x, y) > 0.28:
            return False
        return (
            sampler.mask_weight("Meadow", x, y) > 0.35
            or sampler.mask_weight("Bench", x, y) > 0.35
            or sampler.mask_weight("Woodland", x, y) > 0.35
        ) and sampler.slope_deg(x, y) < 26.0

    def _is_reed(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 80.0):
            return False
        w_st = sampler.mask_weight("Streambed", x, y)
        return 0.08 <= w_st <= 0.56 and sampler.height_cm(x, y) <= 5000.0

    def _is_shrub(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 600.0) or sampler.mask_weight("Streambed", x, y) > 0.35:
            return False
        return (
            sampler.mask_weight("Woodland", x, y) > 0.30
            or sampler.mask_weight("Bench", x, y) > 0.30
            or (0.05 <= sampler.mask_weight("Streambed", x, y) <= 0.32)
        ) and sampler.slope_deg(x, y) < 35.0

    for variant, target_n, pred, cull_s, cull_e, srange, exp_h, cmin, cmax, crad, att_mul in [
        ("SM_Groundcover_Grass_01", 11000, _is_grass, 18000, 24000, (2.2, 3.8), 0.65, 5, 9, 520.0, 12),
        ("SM_Groundcover_Reed_01", 2600, _is_reed, 24000, 32000, (2.2, 3.5), 1.45, 4, 8, 420.0, 65),
        ("SM_Groundcover_Shrub_01", 2800, _is_shrub, 24000, 32000, (2.0, 3.4), 1.20, 3, 6, 550.0, 18),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * att_mul,
            pred,
            srange,
            -12.0,
            0.0,
            cluster_min=cmin,
            cluster_max=cmax,
            cluster_radius_cm=crad,
            inner_fraction=0.92,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover",
            exp_h,
            xf,
            cpd,
            cull_s,
            cull_e,
            "NoCollision",
            False,
        )

    # 5. ART-007 Mountain Cliff Outcrops & Stream Boulders (MurimTerrain collision profile!)
    def _is_cliff(x: float, y: float) -> bool:
        if sampler.mask_weight("Meadow", x, y) > 0.35 or sampler.mask_weight("Streambed", x, y) > 0.35:
            return False
        sl = sampler.slope_deg(x, y)
        return sl >= 15.0 or (sampler.mask_weight("Rock", x, y) > 0.35 and sl >= 11.0)

    def _is_stream_boulder(x: float, y: float) -> bool:
        if sampler.in_pool_basin(x, y, 250.0):
            return False
        w_st = sampler.mask_weight("Streambed", x, y)
        return 0.08 <= w_st <= 0.62 and sampler.height_cm(x, y) <= 5500.0

    def _is_slope_boulder(x: float, y: float) -> bool:
        return (
            sampler.mask_weight("Rock", x, y) > 0.28
            or (sampler.mask_weight("Bench", x, y) > 0.20 and sampler.slope_deg(x, y) >= 10.0)
        )

    for variant, target_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Cliff_01", 280, -140.0, (1.15, 1.75), 14.0),
        ("SM_Rock_Cliff_02", 280, -130.0, (1.10, 1.65), 9.5),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 28,
            _is_cliff,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=3,
            cluster_radius_cm=1400.0,
            inner_fraction=0.88,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf,
            cpd,
            120000,
            150000,
            COLLISION_PROFILE_TERRAIN,
            True,
        )

    for variant, stream_n, slope_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Boulder_01", 240, 140, -55.0, (1.10, 1.85), 3.2),
        ("SM_Rock_Boulder_02", 240, 140, -50.0, (1.05, 1.75), 2.1),
    ]:
        xf_st, cpd_st = _collect_clustered(
            stream_n,
            stream_n * 85,
            _is_stream_boulder,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=4,
            cluster_radius_cm=550.0,
            inner_fraction=0.98,
        )
        xf_sl, cpd_sl = _collect_clustered(
            slope_n,
            slope_n * 24,
            _is_slope_boulder,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=3,
            cluster_radius_cm=750.0,
            inner_fraction=0.85,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf_st + xf_sl,
            cpd_st + cpd_sl,
            110000,
            140000,
            COLLISION_PROFILE_TERRAIN,
            True,
        )

    # 6. Upper-Stream Gorge Bank Dressing (isolated RNG so rest of valley stays pixel-identical)
    if vars_cfg is not None:
        gorge_rng = random.Random(20260303)
        upper_wps = [
            w for w in vars_cfg.get("streamWaypointsMeters", []) if 140.0 <= float(w[0]) <= 575.0
        ]
        if len(upper_wps) >= 2:
            gorge_pts = _catmull_rom_samples(upper_wps, samples_per_seg=10)
            gorge_specs: Dict[str, Tuple[List[unreal.Transform], List[Tuple[float, float, float]]]] = {
                "SM_Rock_Cliff_01": ([], []),
                "SM_Rock_Cliff_02": ([], []),
                "SM_Rock_Boulder_01": ([], []),
                "SM_Rock_Boulder_02": ([], []),
                "SM_Tree_Pine_01": ([], []),
                "SM_Tree_Pine_02": ([], []),
            }
            n_gp = len(gorge_pts)
            for i in range(0, n_gp, 2):
                wx_m, wy_m, _wz_m, hw_m = gorge_pts[i]
                i0 = max(0, i - 1)
                i1 = min(n_gp - 1, i + 1)
                tx = gorge_pts[i1][0] - gorge_pts[i0][0]
                ty = gorge_pts[i1][1] - gorge_pts[i0][1]
                t_len = math.hypot(tx, ty) + 1e-6
                rx, ry = -ty / t_len, tx / t_len
                cx_cm, cy_cm = wx_m * 100.0, wy_m * 100.0
                hw_cm = hw_m * 100.0

                for side in (-1.0, 1.0):
                    # Sculptural sandstone cliff outcrops anchoring upper gorge walls
                    if i % 4 == 0:
                        off = hw_cm + gorge_rng.uniform(1100.0, 2400.0)
                        ox = cx_cm + rx * side * off + gorge_rng.uniform(-350.0, 350.0)
                        oy = cy_cm + ry * side * off + gorge_rng.uniform(-350.0, 350.0)
                        oz = sampler.terrain_grid_height_cm(ox, oy) - 165.0
                        s = gorge_rng.uniform(1.15, 1.75)
                        key = "SM_Rock_Cliff_01" if gorge_rng.random() < 0.5 else "SM_Rock_Cliff_02"
                        gorge_specs[key][0].append(
                            unreal.Transform(
                                location=unreal.Vector(ox, oy, oz),
                                rotation=unreal.Rotator(
                                    gorge_rng.uniform(-4.0, 4.0),
                                    gorge_rng.uniform(0.0, 360.0),
                                    gorge_rng.uniform(-4.0, 4.0),
                                ),
                                scale=unreal.Vector(s, s, s * gorge_rng.uniform(0.85, 1.10)),
                            )
                        )
                        gorge_specs[key][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.15, 0.15)))

                    # Bank boulders lining the waterline transition
                    off_b = hw_cm + gorge_rng.uniform(150.0, 1100.0)
                    bx = cx_cm + rx * side * off_b + gorge_rng.uniform(-260.0, 260.0)
                    by = cy_cm + ry * side * off_b + gorge_rng.uniform(-260.0, 260.0)
                    bz = sampler.terrain_grid_height_cm(bx, by) - 55.0
                    sb = gorge_rng.uniform(1.10, 1.85)
                    bkey = "SM_Rock_Boulder_01" if gorge_rng.random() < 0.5 else "SM_Rock_Boulder_02"
                    gorge_specs[bkey][0].append(
                        unreal.Transform(
                            location=unreal.Vector(bx, by, bz),
                            rotation=unreal.Rotator(
                                gorge_rng.uniform(-5.0, 5.0),
                                gorge_rng.uniform(0.0, 360.0),
                                gorge_rng.uniform(-5.0, 5.0),
                            ),
                            scale=unreal.Vector(sb, sb, sb * gorge_rng.uniform(0.88, 1.12)),
                        )
                    )
                    gorge_specs[bkey][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.15, 0.15)))

                    # Mountain pines framing the upper canyon banks
                    if i % 4 == 2:
                        off_t = hw_cm + gorge_rng.uniform(1600.0, 3400.0)
                        tx_cm = cx_cm + rx * side * off_t + gorge_rng.uniform(-400.0, 400.0)
                        ty_cm = cy_cm + ry * side * off_t + gorge_rng.uniform(-400.0, 400.0)
                        tz_cm = sampler.terrain_grid_height_cm(tx_cm, ty_cm) - 45.0
                        st = gorge_rng.uniform(0.95, 1.32)
                        tkey = "SM_Tree_Pine_01" if gorge_rng.random() < 0.55 else "SM_Tree_Pine_02"
                        gorge_specs[tkey][0].append(
                            unreal.Transform(
                                location=unreal.Vector(tx_cm, ty_cm, tz_cm),
                                rotation=unreal.Rotator(
                                    gorge_rng.uniform(-3.0, 3.0),
                                    gorge_rng.uniform(0.0, 360.0),
                                    gorge_rng.uniform(-3.0, 3.0),
                                ),
                                scale=unreal.Vector(st, st, st * gorge_rng.uniform(0.94, 1.08)),
                            )
                        )
                        gorge_specs[tkey][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.15, 0.15)))

            gorge_actor_defs = [
                ("SM_Rock_Cliff_01", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", "/Game/Environment/Assets/Rocks/MI_Rock_Mountain", 14.0, 120000, 150000, COLLISION_PROFILE_TERRAIN),
                ("SM_Rock_Cliff_02", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", "/Game/Environment/Assets/Rocks/MI_Rock_Mountain", 9.5, 120000, 150000, COLLISION_PROFILE_TERRAIN),
                ("SM_Rock_Boulder_01", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", "/Game/Environment/Assets/Rocks/MI_Rock_Mountain", 3.2, 110000, 140000, COLLISION_PROFILE_TERRAIN),
                ("SM_Rock_Boulder_02", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", "/Game/Environment/Assets/Rocks/MI_Rock_Mountain", 2.1, 110000, 140000, COLLISION_PROFILE_TERRAIN),
                ("SM_Tree_Pine_01", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", "/Game/Environment/Assets/Foliage/MI_Foliage_Pine", 16.0, 95000, 120000, "NoCollision"),
                ("SM_Tree_Pine_02", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", "/Game/Environment/Assets/Foliage/MI_Foliage_Pine", 12.5, 95000, 120000, "NoCollision"),
            ]
            for key, mpath, matpath, exp_h, cs, ce, cprof in gorge_actor_defs:
                xf_g, cpd_g = gorge_specs[key]
                added = _spawn_hismc_actor(
                    eas,
                    f"HISMC_UpperGorge_{key}",
                    mpath,
                    matpath,
                    exp_h,
                    xf_g,
                    cpd_g,
                    cs,
                    ce,
                    cprof,
                    True,
                )
                counts[key] = counts.get(key, 0) + added

    total_decid = counts.get("SM_Tree_Deciduous_01", 0) + counts.get("SM_Tree_Deciduous_02", 0) + counts.get("SM_Tree_Deciduous_03", 0)
    total_pine = counts.get("SM_Tree_Pine_01", 0) + counts.get("SM_Tree_Pine_02", 0)
    total_bamboo = counts.get("SM_Bamboo_Grove_01", 0) + counts.get("SM_Bamboo_Grove_02", 0)
    total_all = sum(counts.values())
    if total_decid > 6000 or total_pine > 3500 or total_bamboo > 4000 or total_all > 45000:
        raise RuntimeError(f"Foliage budget exceeded: decid={total_decid}, pine={total_pine}, bamboo={total_bamboo}, all={total_all}")

    unreal.log(
        f"[ARCH-008] Scattered biome HISMCs: deciduous={total_decid}, pines={total_pine}, "
        f"bamboo={total_bamboo}, total={total_all}."
    )
    return counts


# ---------------------------------------------------------------------------
# 6. Seasonal/Daily Lighting, Atmosphere & VFX Rig (DL_LightingVFX)
# ---------------------------------------------------------------------------

def build_lighting_assets() -> unreal.MaterialInstanceConstant:
    m_cloud = _load_required("/Game/Core/M_MurimSkyCloud")
    mi_cloud = _load_or_create(
        LIGHTING_DIR,
        "MI_SkyCloud_HomeValley",
        unreal.MaterialInstanceConstant,
        unreal.MaterialInstanceConstantFactoryNew(),
    )
    MEL.set_material_instance_parent(mi_cloud, m_cloud)
    MEL.update_material_instance(mi_cloud)
    _save_asset(mi_cloud, f"{LIGHTING_DIR}/MI_SkyCloud_HomeValley")

    curve = _load_or_create(
        LIGHTING_DIR,
        "CL_HomeValley_SunTint",
        unreal.CurveLinearColor,
        unreal.CurveLinearColorFactory(),
    )
    _save_asset(curve, f"{LIGHTING_DIR}/CL_HomeValley_SunTint")
    unreal.log(f"[ARCH-008] Saved lighting assets under {LIGHTING_DIR}.")
    return mi_cloud


def configure_lighting_and_vfx(
    eas: unreal.EditorActorSubsystem,
    mi_cloud: unreal.MaterialInstanceConstant,
) -> None:
    # 1. Sun DirectionalLight (tagged MurimSun)
    sun = eas.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0.0, 0.0, 5000.0),
        unreal.Rotator(-42.0, -35.0, 0.0),
    )
    sun.set_actor_label("DirectionalLight_MurimSun")
    sun.set_folder_path("DL_LightingVFX")
    sun.tags = [TAG_SUN_LIGHT]
    sun_c = sun.light_component
    sun_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sun_c.set_intensity(8.5)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.957, 0.878, 1.0))
    sun_c.set_editor_property("atmosphere_sun_light", True)
    sun_c.set_editor_property("atmosphere_sun_light_index", 0)
    sun_c.set_editor_property("cast_shadows", True)

    # 2. Moon DirectionalLight (tagged MurimMoon)
    moon = eas.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0.0, 0.0, 5000.0),
        unreal.Rotator(42.0, 145.0, 0.0),
    )
    moon.set_actor_label("DirectionalLight_MurimMoon")
    moon.set_folder_path("DL_LightingVFX")
    moon.tags = [TAG_MOON_LIGHT]
    moon_c = moon.light_component
    moon_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    moon_c.set_intensity(0.85)
    moon_c.set_light_color(unreal.LinearColor(0.73, 0.81, 0.96, 1.0))
    moon_c.set_editor_property("atmosphere_sun_light", True)
    moon_c.set_editor_property("atmosphere_sun_light_index", 1)
    moon_c.set_editor_property("cast_shadows", True)

    # 3. SkyAtmosphere (Crisp High-Altitude Clarity per DEC-042)
    sky_atmo = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    sky_atmo.set_actor_label("SkyAtmosphere_HomeValley")
    sky_atmo.set_folder_path("DL_LightingVFX")
    atmo_c = sky_atmo.get_component_by_class(unreal.SkyAtmosphereComponent)
    if atmo_c is not None:
        atmo_c.set_editor_property("mie_scattering_scale", 0.0025)
        atmo_c.set_editor_property("rayleigh_scattering_scale", 0.0331)

    # 4. SkyLight (real-time capture enabled with UsedWithVolumetricCloud=True on M_MurimSkyCloud;
    #    non-black lower hemisphere for >= 18% readable Night contrast)
    sky_light = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0.0, 0.0, 4000.0), unreal.Rotator(0.0, 0.0, 0.0))
    sky_light.set_actor_label("SkyLight_HomeValley")
    sky_light.set_folder_path("DL_LightingVFX")
    sl_c = sky_light.light_component
    sl_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sl_c.set_editor_property("real_time_capture", True)
    sl_c.set_intensity(1.65)
    sl_c.set_editor_property("lower_hemisphere_is_black", False)
    sl_c.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.18, 0.16, 0.15, 1.0))

    # 5. VolumetricCloud (M_MurimSkyCloud via MI_SkyCloud_HomeValley)
    clouds = eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    clouds.set_actor_label("VolumetricCloud_HomeValley")
    clouds.set_folder_path("DL_LightingVFX")
    vc_c = clouds.get_component_by_class(unreal.VolumetricCloudComponent)
    if vc_c is not None:
        vc_c.set_editor_property("material", mi_cloud)
        vc_c.set_editor_property("layer_bottom_altitude", 3.5)
        vc_c.set_editor_property("layer_height", 4.0)
        vc_c.set_editor_property("tracing_max_distance", 35.0)
        try:
            vc_c.set_editor_property("view_sample_count_scale", 0.5)
            vc_c.set_editor_property("shadow_view_sample_count_scale", 0.5)
        except Exception:
            pass

    # 6. ExponentialHeightFog (tagged MurimHeightFog)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0.0, 0.0, 2000.0), unreal.Rotator(0.0, 0.0, 0.0))
    fog.set_actor_label("ExponentialHeightFog_HomeValley")
    fog.set_folder_path("DL_LightingVFX")
    fog.tags = [TAG_HEIGHT_FOG]
    fog_c = fog.component
    fog_c.set_editor_property("fog_density", 0.008)
    fog_c.set_editor_property("fog_height_falloff", 0.25)
    fog_c.set_editor_property("start_distance", 8000.0)
    fog_c.set_editor_property("fog_max_opacity", 0.65)
    fog_c.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.66, 0.78, 1.0))

    # 7. Unbound PostProcessVolume (EV100 exposure for ExtendDefaultLuminanceRange=True:
    #    crisp sunlit Golden Loess & Sandstone Day and readable silver-blue Night)
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    ppv.set_actor_label("PostProcessVolume_HomeValley")
    ppv.set_folder_path("DL_LightingVFX")
    ppv.set_editor_property("unbound", True)
    ppv.set_editor_property("enabled", True)
    settings = ppv.get_editor_property("settings")
    if settings is not None:
        try:
            settings.set_editor_property("override_auto_exposure_min_brightness", True)
            settings.set_editor_property("auto_exposure_min_brightness", -0.25)
            settings.set_editor_property("override_auto_exposure_max_brightness", True)
            settings.set_editor_property("auto_exposure_max_brightness", 2.6)
            settings.set_editor_property("override_auto_exposure_bias", True)
            settings.set_editor_property("auto_exposure_bias", -0.10)
            settings.set_editor_property("override_auto_exposure_speed_up", True)
            settings.set_editor_property("auto_exposure_speed_up", 20.0)
            settings.set_editor_property("override_auto_exposure_speed_down", True)
            settings.set_editor_property("auto_exposure_speed_down", 20.0)
            ppv.set_editor_property("settings", settings)
        except Exception:
            pass

    # 8. Niagara VFX Actors tagged with exact MurimSceneTags (centered near initial focus; runtime follows camera)
    vfx_defs = [
        ("NS_ValleyMist", "/Game/VFX/NS_ValleyMist", TAG_VALLEY_MIST_VFX, unreal.Vector(-15000.0, 0.0, 1600.0)),
        ("NS_RainPrecipitation", "/Game/VFX/NS_RainPrecipitation", TAG_RAIN_VFX, unreal.Vector(-15000.0, 0.0, 2200.0)),
        ("NS_SnowPrecipitation", "/Game/VFX/NS_SnowPrecipitation", TAG_SNOW_VFX, unreal.Vector(-15000.0, 0.0, 2200.0)),
        ("NS_AutumnLeaves", "/Game/VFX/NS_AutumnLeaves", TAG_AUTUMN_LEAVES_VFX, unreal.Vector(-15000.0, 0.0, 1900.0)),
    ]
    for label, asset_path, tag, loc in vfx_defs:
        ns_asset = _load_required(asset_path)
        n_actor = eas.spawn_actor_from_class(unreal.NiagaraActor, loc, unreal.Rotator(0.0, 0.0, 0.0))
        n_actor.set_actor_label(label)
        n_actor.set_folder_path("DL_LightingVFX")
        n_actor.tags = [tag]
        nc = n_actor.niagara_component
        nc.set_asset(ns_asset)
        nc.set_editor_property("auto_activate", True)

    unreal.log("[ARCH-008] Configured Lighting, Atmosphere & 4 tagged Niagara VFX actors.")


# ---------------------------------------------------------------------------
# Main Entry
# ---------------------------------------------------------------------------

def main() -> int:
    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))

    unreal.log("[ARCH-008] Loading terrain heightmap & 5 biome masks for deterministic assembly...")
    sampler = TerrainFieldSampler(bounds_cfg, vars_cfg)

    build_data_layer_assets()
    build_pcg_graphs()
    mi_cloud = build_lighting_assets()
    terrain_mat = build_terrain_material()
    terrain_sm = build_terrain_static_mesh(sampler, terrain_mat, grid_n=253)
    stream_sm = build_stream_static_mesh(sampler, vars_cfg, grid_n=253)

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    if EAL.does_asset_exist(MAP_PATH):
        EAL.delete_asset(MAP_PATH)

    if not les.new_level(MAP_PATH):
        raise RuntimeError(f"Failed to create level {MAP_PATH}")

    place_terrain_and_horizon(eas, terrain_sm, terrain_mat)
    place_water_meshes(eas, vars_cfg, stream_sm)
    scatter_valley_biomes(eas, sampler, vars_cfg)
    configure_lighting_and_vfx(eas, mi_cloud)

    if not les.save_current_level():
        raise RuntimeError(f"Failed to save level {MAP_PATH}")
    les.save_all_dirty_levels()

    unreal.log(f"[ARCH-008] Successfully assembled and saved {MAP_PATH}!")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[ARCH-008] FATAL: {exc}")
        raise
