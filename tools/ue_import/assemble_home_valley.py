#!/usr/bin/env python3
"""Headless UE 5.8 Home Valley World Assembly Script (ARCH-015 / DEC-045 Remediation).

Idempotently builds and saves (100% inside ARCH-015 Owns boundaries):
  - WorldPartition OFPA Level /Game/Maps/L_HomeValley
    (Content/Maps/L_HomeValley.umap, Content/__ExternalActors__/Maps/L_HomeValley/,
     Content/__ExternalObjects__/Maps/L_HomeValley/)
  - Native 2521x2521 (1.0 m XY, ZScale=100.0, 20x20 components, 5x5 proxies)
    WorldPartition ALandscape imported via
    unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(...)
    from Staging/Terrain/T_HomeValley_H16.png and all 5 biome weightmasks
    (Meadow, Bench, Rock, Woodland, Streambed), bound to /Game/Core/M_MurimLandscape
    and MurimTerrain collision profile (ECC_MurimTerrain).
  - Permanently removes legacy SM_HomeValleyTerrain, M_HomeValleyTerrain, and
    SM_HomeValleyStream workarounds.
  - DataLayerAsset definitions under /Game/Maps/L_HomeValley/DataLayers/:
    DL_TerrainWater, DL_FoliageRocks, DL_LightingVFX
  - Exact 1:1 world-aligned imported water & horizon meshes:
    SM_StreamRibbon_01 (MI_Water_Stream), SM_NaturalPool_01 (MI_Water_Pool),
    SM_HorizonRidgeRing (MI_HorizonRidge), zero terrain poke-through.
  - 5 PCG biome scatter graphs under /Game/Environment/PCG/
  - Recalibrated deterministic biome-masked HISMC instances sampled directly
    from the 2521x2521 T_HomeValley_H16.png heightmap:
      * SM_Tree_Deciduous_01-03 (0.85-1.35x, 2,800-5,200 <= 6,000, 900 m cull,
        CPD[0] random [0..1] -> [0.85..1.15] autumn/luminance grading,
        CPD[1]=1.0 strictly on _03 for Spring pink peach blossoms)
      * SM_Tree_Pine_01-02 (0.90-1.35x, 1,600-3,000 <= 3,500, 1100 m cull)
      * SM_Bamboo_Grove_01-02 (0.95-1.30x, 1,800-3,400 <= 4,000, 550 m cull)
      * SM_Groundcover_Grass_01 (0.85-1.35x, cast_shadow=False, 160 m cull),
        SM_Groundcover_Reed_01 (0.90-1.25x waterline 1-6 m),
        SM_Groundcover_Shrub_01 (0.85-1.30x rock/woodland skirts),
        combined groundcover <= 12,000
      * SM_Rock_Cliff_01-02 & SM_Rock_Boulder_01-02 (MurimTerrain collision,
        embedded flat-grounded bases, CPD[2] slope snow bias)
  - Calibrated SkyAtmosphere, Movable Sun/Moon DirectionalLights, Movable SkyLight,
    VolumetricCloud (M_MurimSkyCloud), ExponentialHeightFog (start >= 180 m,
    max opacity <= 0.58), unbound PostProcessVolume (EV100 [-1.40, +2.80], bias 0.0),
    and 4 tagged native Niagara weather systems (NS_ValleyMist, NS_RainPrecipitation,
    NS_SnowPrecipitation, NS_AutumnLeaves).

Execution (from repo root via .env.local — requires GPU RHI without -nullrhi
so UE 5.8 Landscape edit-layer heightmap/weightmap GPU merge executes cleanly):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/assemble_home_valley.py" \
    -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import json
import math
import random
import shutil
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Tuple

import unreal

_SCRIPT_DIR = Path(__file__).resolve().parent
for _p in (_SCRIPT_DIR, _SCRIPT_DIR.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from terrain_spline import catmull_rom_samples as _catmull_rom_samples  # noqa: E402
from ue_common import ensure_dir as _ensure_dir, load_or_create_asset as _load_or_create, save_asset as _save_asset  # noqa: E402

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

# Legacy workaround assets that MUST NOT exist under DEC-045
LEGACY_WORKAROUND_ASSETS = [
    f"{MAP_ASSETS_DIR}/SM_HomeValleyTerrain",
    f"{MAP_ASSETS_DIR}/M_HomeValleyTerrain",
    f"{MAP_ASSETS_DIR}/SM_HomeValleyStream",
]

# Exact MurimSceneTags from Source/MurimGame/Public/Core/MurimConstants.h
TAG_SUN_LIGHT = "MurimSun"
TAG_MOON_LIGHT = "MurimMoon"
TAG_HEIGHT_FOG = "MurimHeightFog"
TAG_LOCAL_FOG = "MurimLocalFog"
TAG_VALLEY_MIST_VFX = "MurimValleyMist"
TAG_RAIN_VFX = "MurimRainVfx"
TAG_SNOW_VFX = "MurimSnowVfx"
TAG_AUTUMN_LEAVES_VFX = "MurimAutumnLeavesVfx"
TAG_SPRING_PETALS_VFX = "MurimSpringPetalsVfx"
TAG_WIND_GUSTS_VFX = "MurimWindGustsVfx"
TAG_FIREFLIES_VFX = "MurimFirefliesVfx"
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
    """Exact 1:1 sampler for native 2521x2521 T_HomeValley_H16.png, 5 biome masks, stream & pool."""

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
        # Unpack all 2521x2521 big-endian uint16 heights once for fast exact bilinear queries
        self.heights_u16 = struct.unpack(f">{self.res * self.res}H", hbytes)

        self.masks: Dict[str, bytes] = {}
        for zone in BIOME_LAYERS:
            mw, mh, mbd, mbytes = _read_png_grayscale(terrain_dir / f"T_HomeValley_Mask_{zone}.png")
            if mw != self.res or mh != self.res or mbd != 8:
                raise RuntimeError(f"Unexpected mask {zone}: {mw}x{mh}x{mbd}")
            self.masks[zone] = mbytes

        # Optional erosion analysis masks (Flow, Cavity, Talus) emitted by generate_home_valley.py
        self.aux_masks: Dict[str, bytes] = {}
        for aux_zone in ("Flow", "Cavity", "Talus"):
            aux_path = terrain_dir / f"T_HomeValley_Mask_{aux_zone}.png"
            if aux_path.is_file():
                mw, mh, mbd, mbytes = _read_png_grayscale(aux_path)
                if mw == self.res and mh == self.res and mbd == 8:
                    self.aux_masks[aux_zone] = mbytes

        pool_cfg = vars_cfg["naturalPoolMeters"]
        self.pool_cx = float(pool_cfg["centerX"]) * 100.0
        self.pool_cy = float(pool_cfg["centerY"]) * 100.0
        self.pool_rx = float(pool_cfg["radiusX"]) * 100.0
        self.pool_ry = float(pool_cfg["radiusY"]) * 100.0
        self.pool_water_z = float(pool_cfg["waterSurfaceZ"]) * 100.0
        pang = math.radians(float(pool_cfg["rotationDeg"]))
        self._pool_cos = math.cos(pang)
        self._pool_sin = math.sin(pang)

        # Precompute stream polyline segments in cm for exact bank/waterline queries
        dense = _catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=12)
        self.stream_segs: List[Tuple[float, float, float, float, float, float, float, float, float]] = []
        for i in range(len(dense) - 1):
            ax, ay, az, aw = (v * 100.0 for v in dense[i])
            bx, by, bz, bw = (v * 100.0 for v in dense[i + 1])
            vx, vy = bx - ax, by - ay
            l2 = vx * vx + vy * vy + 1e-6
            self.stream_segs.append((ax, ay, az, aw, vx, vy, bz - az, bw - aw, l2))

    def _pixel_height_cm(self, col: int, row: int) -> float:
        u16 = self.heights_u16[row * self.res + col]
        return ((float(u16) - self.u16_zero) / self.u16_per_m) * 100.0

    def height_cm(self, x_cm: float, y_cm: float) -> float:
        """Exact bilinear-interpolated elevation matching UE5 native 2521x2521 ALandscape 1:1."""
        fx = max(0.0, min(float(self.res - 1), (x_cm + self.half_extent_cm) / self.spacing_cm))
        fy = max(0.0, min(float(self.res - 1), (y_cm + self.half_extent_cm) / self.spacing_cm))
        x0 = min(self.res - 2, int(fx))
        y0 = min(self.res - 2, int(fy))
        tx = fx - float(x0)
        ty = fy - float(y0)
        z00 = self._pixel_height_cm(x0, y0)
        z10 = self._pixel_height_cm(x0 + 1, y0)
        z01 = self._pixel_height_cm(x0, y0 + 1)
        z11 = self._pixel_height_cm(x0 + 1, y0 + 1)
        top = z00 + (z10 - z00) * tx
        bot = z01 + (z11 - z01) * tx
        return top + (bot - top) * ty

    def slope_deg(self, x_cm: float, y_cm: float, step: float = 150.0) -> float:
        hx0 = self.height_cm(x_cm - step, y_cm)
        hx1 = self.height_cm(x_cm + step, y_cm)
        hy0 = self.height_cm(x_cm, y_cm - step)
        hy1 = self.height_cm(x_cm, y_cm + step)
        gx = (hx1 - hx0) / (2.0 * step)
        gy = (hy1 - hy0) / (2.0 * step)
        return math.degrees(math.atan(math.hypot(gx, gy)))

    def mask_weight(self, zone: str, x_cm: float, y_cm: float) -> float:
        col = max(0, min(self.res - 1, int(round((x_cm + self.half_extent_cm) / self.spacing_cm))))
        row = max(0, min(self.res - 1, int(round((y_cm + self.half_extent_cm) / self.spacing_cm))))
        return self.masks[zone][row * self.res + col] / 255.0

    def aux_weight(self, zone: str, x_cm: float, y_cm: float) -> float:
        buf = self.aux_masks.get(zone)
        if buf is None:
            return 0.0
        col = max(0, min(self.res - 1, int(round((x_cm + self.half_extent_cm) / self.spacing_cm))))
        row = max(0, min(self.res - 1, int(round((y_cm + self.half_extent_cm) / self.spacing_cm))))
        return buf[row * self.res + col] / 255.0

    def grove_noise(self, x_cm: float, y_cm: float) -> float:
        """Smooth deterministic macro patch field in [0, 1] grouping trees & bank boulders organically."""
        xm = x_cm * 0.01
        ym = y_cm * 0.01
        v = (
            0.46 * math.sin(xm * 0.017 + ym * 0.011 + 0.7)
            + 0.34 * math.cos(xm * 0.012 - ym * 0.021 + 1.9)
            + 0.20 * math.sin(xm * 0.031 + ym * 0.027 - 1.2)
        )
        return max(0.0, min(1.0, 0.5 + 0.5 * v))

    def pool_norm_radius(self, x_cm: float, y_cm: float) -> float:
        """Exact normalized pool radius matching generate_home_valley.py (<= 1.0 inside pool water)."""
        dx = x_cm - self.pool_cx
        dy = y_cm - self.pool_cy
        rxp = dx * self._pool_cos - dy * self._pool_sin
        ryp = dx * self._pool_sin + dy * self._pool_cos
        ang = math.atan2(ryp / self.pool_ry, rxp / self.pool_rx)
        wobble = 1.0 + 0.05 * math.sin(ang * 3.0 + 0.5) + 0.03 * math.cos(ang * 5.0 - 0.8)
        return math.hypot(rxp / self.pool_rx, ryp / self.pool_ry) / wobble

    def stream_query(self, x_cm: float, y_cm: float) -> Tuple[float, float, float]:
        """Return (distance_to_centerline_cm, local_half_width_cm, water_z_cm)."""
        best_d2 = 1e24
        best_hw = 1500.0
        best_wz = 400.0
        for ax, ay, az, aw, vx, vy, dz, dw, l2 in self.stream_segs:
            t = max(0.0, min(1.0, ((x_cm - ax) * vx + (y_cm - ay) * vy) / l2))
            dx = x_cm - (ax + t * vx)
            dy = y_cm - (ay + t * vy)
            d2 = dx * dx + dy * dy
            if d2 < best_d2:
                best_d2 = d2
                best_hw = aw + t * dw
                best_wz = az + t * dz
        return math.sqrt(best_d2), best_hw, best_wz

    def in_waterway(self, x_cm: float, y_cm: float, bank_margin_cm: float = 300.0) -> bool:
        """True if (x_cm, y_cm) lies inside the stream channel or Natural Pool plus bank_margin_cm."""
        if self.pool_norm_radius(x_cm, y_cm) <= 1.0 + (bank_margin_cm / max(1.0, self.pool_ry)):
            return True
        dist_cm, hw_cm, _ = self.stream_query(x_cm, y_cm)
        return dist_cm <= (hw_cm + bank_margin_cm)

    def in_open_clearing(self, x_cm: float, y_cm: float) -> bool:
        """Keep DEC-044 Future Village Clearing, East Poolside Meadow & Home sightline cleanly open."""
        # 1. Immediate Home vantage sightline clearing (-150 m, 0 m)
        if math.hypot(x_cm - (-15000.0), y_cm) < 4200.0:
            return True
        # 2. Future Village Clearing interior (-250 m, -245 m)
        if math.hypot((x_cm + 25000.0) / 26500.0, (y_cm + 24500.0) / 24500.0) < 1.0:
            return True
        # 3. East Poolside Meadow interior (-265 m, +435 m)
        if math.hypot((x_cm + 26500.0) / 23500.0, (y_cm - 43500.0) / 17000.0) < 1.0:
            return True
        return False

    def in_bench_flat_interior(self, x_cm: float, y_cm: float) -> bool:
        """Keep flat buildable centers of Upper & Lower Sect Benches unobstructed per DEC-044."""
        return self.mask_weight("Bench", x_cm, y_cm) > 0.56 and self.slope_deg(x_cm, y_cm) < 12.5


# ---------------------------------------------------------------------------
# Asset & World Helpers
# ---------------------------------------------------------------------------


def _load_required(path: str):
    obj = EAL.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required asset missing: {path} (run ARCH-014 import & build_materials_vfx first)")
    return obj


def _set_always_loaded(actor: unreal.Actor) -> None:
    """Keep actor always loaded in WorldPartition so overview cameras never stream out terrain or horizon."""
    if actor is None:
        return
    try:
        if hasattr(actor, "set_is_spatially_loaded"):
            actor.set_is_spatially_loaded(False)
        else:
            actor.set_editor_property("is_spatially_loaded", False)
    except Exception:  # noqa: BLE001
        pass


def _mesh_unit_scale(sm: unreal.StaticMesh, expected_height_m: float) -> float:
    """Compensate 100x FBX unit-conversion scale on imported meshes cleanly."""
    bounds = sm.get_bounds()
    full_h_m = (2.0 * float(bounds.box_extent.z)) / 100.0
    if expected_height_m > 0.0 and full_h_m > expected_height_m * 10.0:
        return 0.01
    return 1.0


def purge_legacy_workarounds() -> None:
    """Permanently delete legacy SM_HomeValleyTerrain / M_HomeValleyTerrain / SM_HomeValleyStream hacks."""
    removed: List[str] = []
    for asset_path in LEGACY_WORKAROUND_ASSETS:
        if EAL.does_asset_exist(asset_path):
            if EAL.delete_asset(asset_path):
                removed.append(asset_path)
            else:
                raise RuntimeError(f"Failed to delete legacy workaround asset: {asset_path}")

    # Also purge any leftover physical .uasset files on disk if unreferenced
    map_disk_dir = REPO_ROOT / "Content" / "Maps" / "L_HomeValley"
    for stem in ("SM_HomeValleyTerrain", "M_HomeValleyTerrain", "SM_HomeValleyStream"):
        f = map_disk_dir / f"{stem}.uasset"
        if f.is_file():
            f.unlink()
            removed.append(str(f.relative_to(REPO_ROOT).as_posix()))

    # Delete existing map package BEFORE removing OFPA dirs so UE cleans references cleanly (zero handled ensure)
    if EAL.does_asset_exist(MAP_PATH):
        EAL.delete_asset(MAP_PATH)

    # Remove stale OFPA directories prior to clean WorldPartition rebuild so zero ghost actors survive
    for ofpa_rel in (
        Path("Content/__ExternalActors__/Maps/L_HomeValley"),
        Path("Content/__ExternalObjects__/Maps/L_HomeValley"),
    ):
        ofpa_dir = REPO_ROOT / ofpa_rel
        if ofpa_dir.is_dir():
            shutil.rmtree(ofpa_dir, ignore_errors=True)
            removed.append(ofpa_rel.as_posix())

    unreal.log(f"[ARCH-015] Legacy cleanup complete (removed={removed}).")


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
        except Exception:  # noqa: BLE001
            pass
        _save_asset(dl_asset, f"{DATA_LAYERS_DIR}/{dl_name}")
    unreal.log(f"[ARCH-015] Built Data Layer assets under {DATA_LAYERS_DIR}.")


# ---------------------------------------------------------------------------
# 2. Native 2521x2521 WorldPartition ALandscape & Horizon Ridge (DL_TerrainWater)
# ---------------------------------------------------------------------------

def build_native_landscape_and_horizon(
    world: unreal.World,
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
) -> unreal.Landscape:
    if not hasattr(unreal, "MurimLandscapeImportLibrary"):
        raise RuntimeError(
            "unreal.MurimLandscapeImportLibrary unavailable! Ensure TheWindsOfMurimEditor (ARCH-011) is built."
        )

    h16_path = str((REPO_ROOT / "Staging" / "Terrain" / "T_HomeValley_H16.png").resolve())
    layer_mask_map = {
        zone: str((REPO_ROOT / "Staging" / "Terrain" / f"T_HomeValley_Mask_{zone}.png").resolve())
        for zone in BIOME_LAYERS
    }
    _load_required("/Game/Core/M_MurimLandscape")

    landscape = unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(
        world,
        h16_path,
        layer_mask_map,
        "/Game/Core/M_MurimLandscape",
        COLLISION_PROFILE_TERRAIN,
    )
    if landscape is None:
        raise RuntimeError("MurimLandscapeImportLibrary.import_home_valley_landscape returned None!")

    landscape.set_folder_path("DL_TerrainWater")
    _set_always_loaded(landscape)

    # Mark all 5x5 LandscapeStreamingProxy actors always-loaded AND enable terrain self-shadowing +
    # Far Shadows so ridges cast dramatic Where Winds Meet mountain-on-valley chiaroscuro!
    proxy_count = 0
    max_proxy_z_ext = 0.0
    for actor in eas.get_all_level_actors():
        cls_name = actor.get_class().get_name()
        if cls_name in ("Landscape", "LandscapeStreamingProxy"):
            actor.set_folder_path("DL_TerrainWater")
            _set_always_loaded(actor)
            for prop, val in (
                ("cast_shadow", True),
                ("cast_dynamic_shadow", True),
                ("cast_far_shadow", True),
                ("affect_distance_field_lighting", True),
            ):
                try:
                    actor.set_editor_property(prop, val)
                except Exception:  # noqa: BLE001
                    pass
            for lcomp in actor.get_components_by_class(unreal.LandscapeComponent):
                for prop, val in (
                    ("cast_shadow", True),
                    ("cast_dynamic_shadow", True),
                    ("cast_far_shadow", True),
                    ("cast_contact_shadow", False),
                    ("affect_distance_field_lighting", True),
                ):
                    try:
                        lcomp.set_editor_property(prop, val)
                    except Exception:  # noqa: BLE001
                        pass
            if cls_name == "LandscapeStreamingProxy":
                proxy_count += 1
                _org, ext = actor.get_actor_bounds(False)
                max_proxy_z_ext = max(max_proxy_z_ext, float(ext.z))

    # Bind Runtime Virtual Textures (RVT_HomeValley_Surface & RVT_HomeValley_Height) to ALandscape
    # and spawn aligned RuntimeVirtualTextureVolume bounds covering the 2520 m valley
    rvt_assets = [
        EAL.load_asset(p)
        for p in ("/Game/Core/RVT_HomeValley_Surface", "/Game/Core/RVT_HomeValley_Height")
        if EAL.does_asset_exist(p)
    ]
    rvt_assets = [a for a in rvt_assets if a is not None]
    if rvt_assets:
        try:
            landscape.set_editor_property("runtime_virtual_textures", rvt_assets)
        except Exception:  # noqa: BLE001
            pass
        if hasattr(unreal, "RuntimeVirtualTextureVolume"):
            for rvt_asset in rvt_assets:
                rvt_vol = eas.spawn_actor_from_class(
                    unreal.RuntimeVirtualTextureVolume,
                    unreal.Vector(-126000.0, -126000.0, -5000.0),
                    unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0),
                )
                rvt_vol.set_actor_label(f"RVTVolume_{rvt_asset.get_name()}")
                rvt_vol.set_folder_path("DL_TerrainWater")
                rvt_vol.set_actor_scale3d(unreal.Vector(252000.0, 252000.0, 32000.0))
                _set_always_loaded(rvt_vol)
                try:
                    rvt_comp = rvt_vol.get_editor_property("virtual_texture_component")
                    if rvt_comp is not None:
                        rvt_comp.set_editor_property("virtual_texture", rvt_asset)
                except Exception:  # noqa: BLE001
                    pass
            unreal.log(f"[WWM] Bound {len(rvt_assets)} RuntimeVirtualTexture volumes across Home Valley.")

    if max_proxy_z_ext < 500.0:
        raise RuntimeError(
            f"Native ALandscape heightmap merged flat (max_proxy_z_ext={max_proxy_z_ext:.1f} cm < 500 cm). "
            f"Run assemble_home_valley.py with GPU RHI (omit -nullrhi) so UE 5.8 Landscape edit layers composite."
        )

    # Also disable WorldPartition spatial streaming if exposed on WorldPartition/WorldSettings
    try:
        ws = world.get_world_settings()
        wp = ws.get_editor_property("world_partition") if ws is not None else None
        if wp is not None and hasattr(wp, "set_editor_property"):
            try:
                wp.set_editor_property("enable_streaming", False)
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass

    unreal.log(
        f"[ARCH-015] Imported native 2521x2521 WorldPartition ALandscape ({landscape.get_actor_label()}, "
        f"{proxy_count} LandscapeStreamingProxy actors, M_MurimLandscape, {COLLISION_PROFILE_TERRAIN}, always-loaded)."
    )

    # Mount imported SM_HorizonRidgeRing at (0, 0, 0) enclosing the +-1260 m valley rim seamlessly.
    # Scale Z by 0.55x (~369 m dramatic peaks rising ~149 m above the 220 m valley rim) and shift yaw +26 deg
    # so layered 3-tier shanshui mountain silhouettes, saddles, blue sky & VolumetricClouds all read clearly
    # inside legal management pitches [-72, -22] deg (VR-P0-03).
    sm_horizon = _load_required("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing")
    mi_horizon = _load_required("/Game/Environment/Assets/Ground/MI_HorizonRidge")
    h_scale = _mesh_unit_scale(sm_horizon, 670.0)
    h_yaw = (-90.0 + 26.0) if h_scale < 0.5 else 26.0
    horizon_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(pitch=0.0, yaw=h_yaw, roll=0.0),
    )
    horizon_actor.set_actor_label("SM_HorizonRidgeRing")
    horizon_actor.set_folder_path("DL_TerrainWater")
    horizon_actor.set_actor_scale3d(unreal.Vector(h_scale, -h_scale if h_scale < 0.5 else h_scale, h_scale * 0.55))
    _set_always_loaded(horizon_actor)
    hc = horizon_actor.static_mesh_component
    hc.set_static_mesh(sm_horizon)
    hc.set_material(0, mi_horizon)
    hc.set_collision_profile_name("NoCollision")
    hc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    hc.set_editor_property("cast_shadow", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            hc.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # Second staggered outer Shanshui atmospheric silhouette tier (cool celadon-indigo depth plane)
    mi_horizon_far = (
        EAL.load_asset("/Game/Environment/Assets/Ground/MI_HorizonRidge_Far")
        if EAL.does_asset_exist("/Game/Environment/Assets/Ground/MI_HorizonRidge_Far")
        else mi_horizon
    )
    horizon_far = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, -4000.0),
        unreal.Rotator(pitch=0.0, yaw=h_yaw + 112.0, roll=0.0),
    )
    horizon_far.set_actor_label("SM_HorizonRidgeRing_Far")
    horizon_far.set_folder_path("DL_TerrainWater")
    horizon_far.set_actor_scale3d(
        unreal.Vector(h_scale * 1.65, (-h_scale if h_scale < 0.5 else h_scale) * 1.65, h_scale * 0.90)
    )
    _set_always_loaded(horizon_far)
    hfc = horizon_far.static_mesh_component
    hfc.set_static_mesh(sm_horizon)
    hfc.set_material(0, mi_horizon_far)
    hfc.set_collision_profile_name("NoCollision")
    hfc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    hfc.set_editor_property("cast_shadow", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            hfc.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # PlayerStart above Home vantage (-150 m, 0 m)
    home_z = sampler.height_cm(-15000.0, 0.0)
    player_start = eas.spawn_actor_from_class(
        unreal.PlayerStart,
        unreal.Vector(-15000.0, 0.0, home_z + 300.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    player_start.set_actor_label("PlayerStart_HomeValley")
    player_start.set_folder_path("DL_TerrainWater")
    _set_always_loaded(player_start)

    unreal.log(
        f"[ARCH-015] Placed SM_HorizonRidgeRing (loc=(0,0,0), scale={h_scale}, NoCollision) "
        f"& PlayerStart_HomeValley (home_z={home_z:.1f} cm)."
    )
    return landscape


# ---------------------------------------------------------------------------
# 3. Imported Water Meshes (DL_TerrainWater — Zero Terrain Poke-Through)
# ---------------------------------------------------------------------------

def _verify_water_clearance(
    label: str,
    sm: unreal.StaticMesh,
    actor: unreal.Actor,
    sampler: TerrainFieldSampler,
    is_pool: bool,
) -> None:
    """Verify imported water mesh world vertices align with carved trough and have zero interior pokes."""
    if not hasattr(unreal, "ProceduralMeshLibrary"):
        return
    verts, _tris, _norms, _uvs, _tangs = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(sm, 0, 0)
    if not verts:
        return
    xf = actor.get_actor_transform()
    interior_checked = 0
    interior_pokes = 0
    min_clearance_cm = 1e9
    max_z_world = -1e9
    max_z_xy = (0.0, 0.0)
    min_z_world = 1e9
    min_z_xy = (0.0, 0.0)

    for v in verts:
        wp = xf.transform_location(v)
        if wp.z > max_z_world:
            max_z_world = wp.z
            max_z_xy = (wp.x, wp.y)
        if wp.z < min_z_world:
            min_z_world = wp.z
            min_z_xy = (wp.x, wp.y)

        if is_pool:
            # Interior pool check: flat surface vertices strictly inside 0.88 * pool radius
            if wp.z >= sampler.pool_water_z - 5.0 and sampler.pool_norm_radius(wp.x, wp.y) <= 0.88:
                tz = sampler.height_cm(wp.x, wp.y)
                clear = wp.z - tz
                interior_checked += 1
                min_clearance_cm = min(min_clearance_cm, clear)
                if clear <= 0.0:
                    interior_pokes += 1
        else:
            # Interior stream check: visible stream vertices outside Natural Pool (pr >= 1.00) within 0.78 * hw.
            # (Inside pr < 1.00, Wave 2A intentionally narrows and tucks SM_StreamRibbon_01 -0.22..-0.37 m beneath
            # flat Z=4.0m SM_NaturalPool_01 so there is zero Z-fighting and zero confluence seam!)
            if -95000.0 <= wp.x <= 56000.0 and sampler.pool_norm_radius(wp.x, wp.y) >= 1.00:
                dist_cm, hw_cm, _wz = sampler.stream_query(wp.x, wp.y)
                if dist_cm <= 0.78 * hw_cm:
                    tz = sampler.height_cm(wp.x, wp.y)
                    clear = wp.z - tz
                    interior_checked += 1
                    min_clearance_cm = min(min_clearance_cm, clear)
                    if clear <= 0.0:
                        interior_pokes += 1

    unreal.log(
        f"[ARCH-015] Water alignment audit ({label}): checked={interior_checked}, "
        f"interior_pokes={interior_pokes}, min_clearance={min_clearance_cm:.1f} cm, "
        f"maxZ={max_z_world:.1f}cm@({max_z_xy[0]:.0f},{max_z_xy[1]:.0f}), "
        f"minZ={min_z_world:.1f}cm@({min_z_xy[0]:.0f},{min_z_xy[1]:.0f})."
    )
    if interior_checked == 0:
        raise RuntimeError(f"Water alignment audit failed for {label}: 0 interior vertices fell inside carved channel!")
    if interior_pokes > 0:
        raise RuntimeError(
            f"Water alignment audit failed for {label}: {interior_pokes} interior vertices pierced by terrain "
            f"(min_clearance={min_clearance_cm:.1f} cm)!"
        )


def mount_water_meshes(
    eas: unreal.EditorActorSubsystem,
    vars_cfg: dict,
    sampler: TerrainFieldSampler,
) -> None:
    # Compute exact SM_StreamRibbon_01 pivot matching build_water_meshes.py: (-19500.0, 26242.97, 140.0) cm
    full_dense = _catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=18)
    cropped = [p for p in full_dense if -955.0 <= p[0] <= 565.0]
    stream_cx_cm = 0.5 * (min(p[0] for p in cropped) + max(p[0] for p in cropped)) * 100.0
    stream_cy_cm = 0.5 * (min(p[1] for p in cropped) + max(p[1] for p in cropped)) * 100.0
    stream_z_cm = min(p[2] for p in cropped) * 100.0

    sm_stream = _load_required("/Game/Environment/Assets/Water/SM_StreamRibbon_01")
    mi_stream = _load_required("/Game/Environment/Assets/Water/MI_Water_Stream")
    s_scale = _mesh_unit_scale(sm_stream, 133.6)

    # ARCH-012/ARCH-014 Blender FBX -> UE5 import applies 100x scale and (x_ue=-y_b, y_ue=-x_b, z_ue=+z_b).
    # Compensate cleanly via Scale=(s, -s, s), Yaw=-90 deg when imported with 100x swapped axes;
    # otherwise mount directly at Rot(0,0,0), Scale(1,1,1).
    s_ext = sm_stream.get_bounds().box_extent
    stream_swapped_xy = float(s_ext.y) > float(s_ext.x) * 2.0
    stream_rot = unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0) if stream_swapped_xy else unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    stream_vec_scale = (
        unreal.Vector(s_scale, -s_scale, s_scale)
        if stream_swapped_xy
        else unreal.Vector(s_scale, s_scale, s_scale)
    )

    stream_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(stream_cx_cm, stream_cy_cm, stream_z_cm),
        stream_rot,
    )
    stream_actor.set_actor_label("SM_StreamRibbon_01")
    stream_actor.set_folder_path("DL_TerrainWater")
    stream_actor.set_actor_scale3d(stream_vec_scale)
    _set_always_loaded(stream_actor)
    sc = stream_actor.static_mesh_component
    sc.set_static_mesh(sm_stream)
    sc.set_material(0, mi_stream)
    sc.set_collision_profile_name("NoCollision")
    sc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    sc.set_editor_property("cast_shadow", False)
    sc.set_editor_property("reverse_culling", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            sc.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # Mount imported SM_NaturalPool_01 at exact (-34000.0, 21000.0, 200.0) cm
    pool_cfg = vars_cfg["naturalPoolMeters"]
    pool_loc = unreal.Vector(
        float(pool_cfg["centerX"]) * 100.0,
        float(pool_cfg["centerY"]) * 100.0,
        (float(pool_cfg["waterSurfaceZ"]) - 2.0) * 100.0,
    )
    sm_pool = _load_required("/Game/Environment/Assets/Water/SM_NaturalPool_01")
    mi_pool = _load_required("/Game/Environment/Assets/Water/MI_Water_Pool")
    p_scale = _mesh_unit_scale(sm_pool, 2.0)
    p_ext = sm_pool.get_bounds().box_extent
    pool_swapped_xy = float(p_ext.y) > float(p_ext.x)
    pool_rot = unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0) if pool_swapped_xy else unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    pool_vec_scale = (
        unreal.Vector(p_scale, -p_scale, p_scale)
        if pool_swapped_xy
        else unreal.Vector(p_scale, p_scale, p_scale)
    )

    pool_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        pool_loc,
        pool_rot,
    )
    pool_actor.set_actor_label("SM_NaturalPool_01")
    pool_actor.set_folder_path("DL_TerrainWater")
    pool_actor.set_actor_scale3d(pool_vec_scale)
    _set_always_loaded(pool_actor)
    pc = pool_actor.static_mesh_component
    pc.set_static_mesh(sm_pool)
    pc.set_material(0, mi_pool)
    pc.set_collision_profile_name("NoCollision")
    pc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    pc.set_editor_property("cast_shadow", False)
    pc.set_editor_property("reverse_culling", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            pc.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    _verify_water_clearance("SM_StreamRibbon_01", sm_stream, stream_actor, sampler, is_pool=False)
    _verify_water_clearance("SM_NaturalPool_01", sm_pool, pool_actor, sampler, is_pool=True)

    unreal.log(
        f"[ARCH-015] Mounted SM_StreamRibbon_01@({stream_cx_cm:.1f},{stream_cy_cm:.1f},{stream_z_cm:.1f}) "
        f"& SM_NaturalPool_01@({pool_loc.x:.1f},{pool_loc.y:.1f},{pool_loc.z:.1f}) (NoCollision, SingleLayerWater)."
    )


# ---------------------------------------------------------------------------
# 4. PCG Biome Scatter Graphs (Content/Environment/PCG/)
# ---------------------------------------------------------------------------

def build_pcg_graphs() -> Dict[str, unreal.PCGGraph]:
    specs = {
        "PCG_ValleyDeciduous": (
            [
                "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01",
                "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02",
                "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03",
            ],
            (0.85, 1.35),
            0.018,
        ),
        "PCG_MountainPines": (
            [
                "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01",
                "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02",
            ],
            (0.90, 1.35),
            0.012,
        ),
        "PCG_BambooGroves": (
            [
                "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01",
                "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02",
            ],
            (0.95, 1.30),
            0.024,
        ),
        "PCG_ValleyGroundcover": (
            [
                "/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01",
                "/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01",
                "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01",
            ],
            (0.85, 1.35),
            0.085,
        ),
        "PCG_RocksOutcrops": (
            [
                "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01",
                "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02",
                "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01",
                "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02",
            ],
            (0.90, 1.45),
            0.008,
        ),
    }

    graphs: Dict[str, unreal.PCGGraph] = {}
    for graph_name, (mesh_paths, (s_lo, s_hi), density) in specs.items():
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
                sampler_settings.set_editor_property("points_per_squared_meter", density)
                filter_settings.set_editor_property("lower_bound", 0.35)
                xform_settings.set_editor_property("rotation_max", unreal.Rotator(pitch=0.0, yaw=360.0, roll=0.0))
                xform_settings.set_editor_property("scale_min", unreal.Vector(s_lo, s_lo, s_lo))
                xform_settings.set_editor_property("scale_max", unreal.Vector(s_hi, s_hi, s_hi))
            except Exception:  # noqa: BLE001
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
            except Exception:  # noqa: BLE001
                pass

            graph.add_edge(in_node, "In", sampler_node, "Surface")
            graph.add_edge(sampler_node, "Out", filter_node, "In")
            graph.add_edge(filter_node, "Out", xform_node, "In")
            graph.add_edge(xform_node, "Out", spawner_node, "In")
            graph.add_edge(spawner_node, "Out", out_node, "Out")
        except Exception as exc:  # noqa: BLE001
            unreal.log_warning(f"[ARCH-015] PCG graph wiring note ({graph_name}): {exc}")

        _save_asset(graph, full_path)
        graphs[graph_name] = graph

    unreal.log(f"[ARCH-015] Built {len(graphs)} PCG graphs under {PCG_DIR}.")
    return graphs


# ---------------------------------------------------------------------------
# 5. Recalibrated Biome-Masked HISMC Scatter (DL_FoliageRocks)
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
    use_ism: bool = False,
    affect_indirect: bool = True,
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
    _set_always_loaded(actor)

    comp_cls = unreal.InstancedStaticMeshComponent if use_ism else unreal.HierarchicalInstancedStaticMeshComponent
    hism = unreal.new_object(
        comp_cls,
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
    for prop, val in (
        ("cast_far_shadow", False),
        ("cast_contact_shadow", False),
        ("affect_distance_field_lighting", False),
        ("affect_dynamic_indirect_lighting", affect_indirect),
    ):
        try:
            hism.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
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
    vars_cfg: dict,
) -> Dict[str, int]:
    rng = random.Random(20260415)
    counts: Dict[str, int] = {}

    # Precompute Upper-Stream Gorge & NE Springhead dressing transforms (merged directly into parent
    # species ISM actors below to avoid 6 duplicate draw-call actors).
    gorge_specs: Dict[str, Tuple[List[unreal.Transform], List[Tuple[float, float, float]]]] = {
        "SM_Rock_Cliff_01": ([], []),
        "SM_Rock_Cliff_02": ([], []),
        "SM_Rock_Boulder_01": ([], []),
        "SM_Rock_Boulder_02": ([], []),
        "SM_Tree_Pine_01": ([], []),
        "SM_Tree_Pine_02": ([], []),
    }
    gorge_rng = random.Random(20260416)
    upper_wps = [w for w in vars_cfg.get("streamWaypointsMeters", []) if 140.0 <= float(w[0]) <= 575.0]
    if len(upper_wps) >= 2:
        gorge_pts = _catmull_rom_samples(upper_wps, samples_per_seg=10)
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
                if i % 4 == 0:
                    off = hw_cm + gorge_rng.uniform(1200.0, 2500.0)
                    ox = cx_cm + rx * side * off + gorge_rng.uniform(-300.0, 300.0)
                    oy = cy_cm + ry * side * off + gorge_rng.uniform(-300.0, 300.0)
                    oz = sampler.height_cm(ox, oy) - 120.0
                    s = gorge_rng.uniform(0.95, 1.40)
                    key = "SM_Rock_Cliff_01" if gorge_rng.random() < 0.5 else "SM_Rock_Cliff_02"
                    gorge_specs[key][0].append(
                        unreal.Transform(
                            location=unreal.Vector(ox, oy, oz),
                            rotation=unreal.Rotator(
                                pitch=gorge_rng.uniform(-4.0, 4.0),
                                yaw=gorge_rng.uniform(0.0, 360.0),
                                roll=gorge_rng.uniform(-4.0, 4.0),
                            ),
                            scale=unreal.Vector(s, s, s * gorge_rng.uniform(0.90, 1.08)),
                        )
                    )
                    gorge_specs[key][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.14, 0.06)))

                off_b = hw_cm + gorge_rng.uniform(140.0, 900.0)
                bx = cx_cm + rx * side * off_b + gorge_rng.uniform(-220.0, 220.0)
                by = cy_cm + ry * side * off_b + gorge_rng.uniform(-220.0, 220.0)
                bz = sampler.height_cm(bx, by) - 32.0
                sb = gorge_rng.uniform(0.90, 1.45)
                bkey = "SM_Rock_Boulder_01" if gorge_rng.random() < 0.5 else "SM_Rock_Boulder_02"
                gorge_specs[bkey][0].append(
                    unreal.Transform(
                        location=unreal.Vector(bx, by, bz),
                        rotation=unreal.Rotator(
                            pitch=gorge_rng.uniform(-5.0, 5.0),
                            yaw=gorge_rng.uniform(0.0, 360.0),
                            roll=gorge_rng.uniform(-5.0, 5.0),
                        ),
                        scale=unreal.Vector(sb, sb, sb * gorge_rng.uniform(0.90, 1.10)),
                    )
                )
                gorge_specs[bkey][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.12, 0.08)))

                if i % 4 == 2:
                    off_t = hw_cm + gorge_rng.uniform(1600.0, 3200.0)
                    tx_cm = cx_cm + rx * side * off_t + gorge_rng.uniform(-350.0, 350.0)
                    ty_cm = cy_cm + ry * side * off_t + gorge_rng.uniform(-350.0, 350.0)
                    tz_cm = sampler.height_cm(tx_cm, ty_cm) - 45.0
                    st = gorge_rng.uniform(0.92, 1.32)
                    tkey = "SM_Tree_Pine_01" if gorge_rng.random() < 0.55 else "SM_Tree_Pine_02"
                    gorge_specs[tkey][0].append(
                        unreal.Transform(
                            location=unreal.Vector(tx_cm, ty_cm, tz_cm),
                            rotation=unreal.Rotator(
                                pitch=gorge_rng.uniform(-3.0, 3.0),
                                yaw=gorge_rng.uniform(0.0, 360.0),
                                roll=gorge_rng.uniform(-3.0, 3.0),
                            ),
                            scale=unreal.Vector(st, st, st * gorge_rng.uniform(0.94, 1.06)),
                        )
                    )
                    gorge_specs[tkey][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.10, 0.10)))

        # Natural springhead boulders & cliffs framing NE Slope Spring (560 m, 460 m, 135 m)
        for sx_off, sy_off, sc_s, key_s in [
            (250.0, 220.0, 1.30, "SM_Rock_Cliff_02"),
            (650.0, -450.0, 1.25, "SM_Rock_Cliff_02"),
            (400.0, 950.0, 1.15, "SM_Rock_Cliff_01"),
            (100.0, 40.0, 1.40, "SM_Rock_Boulder_01"),
            (-250.0, -520.0, 1.35, "SM_Rock_Boulder_01"),
            (-180.0, 560.0, 1.30, "SM_Rock_Boulder_02"),
        ]:
            rx_s = 56000.0 + sx_off
            ry_s = 46000.0 + sy_off
            emb = -110.0 if "Cliff" in key_s else -35.0
            rz_s = sampler.height_cm(rx_s, ry_s) + emb
            gorge_specs[key_s][0].append(
                unreal.Transform(
                    location=unreal.Vector(rx_s, ry_s, rz_s),
                    rotation=unreal.Rotator(pitch=0.0, yaw=gorge_rng.uniform(0.0, 360.0), roll=0.0),
                    scale=unreal.Vector(sc_s, sc_s, sc_s),
                )
            )
            gorge_specs[key_s][1].append((gorge_rng.random(), 0.0, -0.05))

    outer_xy = 110000.0
    inner_xy = 72000.0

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
        inner_fraction: float = 0.80,
        tilt_max_deg: float = 3.2,
        snow_bias_range: Tuple[float, float] = (-0.10, 0.10),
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
                    rad = rng.uniform(0.24 * cluster_radius_cm, cluster_radius_cm)
                    x = max(-outer_xy, min(outer_xy, sx + math.cos(ang) * rad))
                    y = max(-outer_xy, min(outer_xy, sy + math.sin(ang) * rad))
                    if not predicate(x, y):
                        continue
                z = sampler.height_cm(x, y) + z_offset_cm
                yaw = rng.uniform(0.0, 360.0)
                tilt_p = rng.uniform(-tilt_max_deg, tilt_max_deg)
                tilt_r = rng.uniform(-tilt_max_deg, tilt_max_deg)
                s = rng.uniform(scale_range[0], scale_range[1])
                z_s = s * rng.uniform(0.94, 1.06)
                t = unreal.Transform(
                    location=unreal.Vector(x, y, z),
                    rotation=unreal.Rotator(pitch=tilt_p, yaw=yaw, roll=tilt_r),
                    scale=unreal.Vector(s, s, z_s),
                )
                xforms.append(t)
                # Note: M_MurimFoliage maps CPD[0] in [0..1] via Lerp(0.85, 1.15, CPD[0]) + Autumn vermilion..gold + wind phase
                cpds.append((rng.random(), blossom_flag, rng.uniform(snow_bias_range[0], snow_bias_range[1])))
        return xforms, cpds

    # ------------------------------------------------------------------
    # 1. ART-003 Deciduous Broad-Leaf Trees (target ~4,200 in [2,800..5,200] <= 6,000, 900 m cull)
    #    Scale 0.85-1.35x; CPD[1]=1.0 strictly on _03 (Spring pink peach blossoms).
    #    Keeps Future Village Clearing, East Poolside Meadow & Upper Sect Benches open per DEC-044.
    # ------------------------------------------------------------------
    def _is_deciduous(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=550.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        if not (450.0 <= z <= 11200.0):
            return False
        sl = sampler.slope_deg(x, y)
        if sl >= 33.5:
            return False
        w_wood = sampler.mask_weight("Woodland", x, y)
        w_bench = sampler.mask_weight("Bench", x, y)
        if w_bench > 0.42:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        near_stream_grove = (hw_s + 550.0 <= dist_s <= hw_s + 3600.0) and z <= 7500.0
        gully_moist = sampler.aux_weight("Flow", x, y) + 0.6 * sampler.aux_weight("Cavity", x, y)
        in_forest_belt = sampler.grove_noise(x, y) > 0.42 or gully_moist > 0.30
        return (w_wood > 0.28 and in_forest_belt) or near_stream_grove

    for variant, target_n, blossom, exp_h in [
        ("SM_Tree_Deciduous_01", 2020, 0.0, 14.0),
        ("SM_Tree_Deciduous_02", 1860, 0.0, 11.5),
        ("SM_Tree_Deciduous_03", 1560, 1.0, 10.5),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 22,
            _is_deciduous,
            (0.85, 1.35),
            -35.0,
            blossom,
            cluster_min=5,
            cluster_max=9,
            cluster_radius_cm=1380.0,
            inner_fraction=0.84,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous",
            exp_h,
            xf,
            cpd,
            78000,
            90000,
            "NoCollision",
            True,
            use_ism=True,
        )

    # ------------------------------------------------------------------
    # 2. ART-004 Mountain Pines (target ~2,350 in [1,600..3,000] <= 3,500, 1100 m cull)
    #    Scale 0.90-1.35x; prominent clustered ridge & upper-bench sentinel groves visible in PT-10 & PT-03-bench.
    # ------------------------------------------------------------------
    def _is_pine_ridge(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=600.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        sl = sampler.slope_deg(x, y)
        w = sampler.mask_weight("Woodland", x, y) + sampler.mask_weight("Rock", x, y) + sampler.mask_weight("Bench", x, y)
        in_pine_belt = sampler.grove_noise(x * 1.15, y * 1.15) > 0.44 or sampler.aux_weight("Flow", x, y) > 0.25
        return z >= 2600.0 and w > 0.45 and sl < 40.0 and in_pine_belt

    def _is_pine_bench_rim(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=600.0) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        w_bench = sampler.mask_weight("Bench", x, y)
        sl = sampler.slope_deg(x, y)
        # Cluster along NW upper/lower sect bench edges & escarpment rims (frames PT-03-bench & PT-10)
        in_nw_rim = (-5000.0 <= x <= 68000.0 and -68000.0 <= y <= 12000.0)
        return in_nw_rim and z >= 2800.0 and (0.08 <= w_bench <= 0.56 or (z >= 4500.0 and sl >= 11.0)) and sl < 38.0

    for variant, ridge_n, rim_n, exp_h in [
        ("SM_Tree_Pine_01", 1340, 420, 16.0),
        ("SM_Tree_Pine_02", 1160, 360, 12.5),
    ]:
        xf1, cpd1 = _collect_clustered(
            ridge_n,
            ridge_n * 28,
            _is_pine_ridge,
            (0.90, 1.35),
            -45.0,
            0.0,
            cluster_min=5,
            cluster_max=9,
            cluster_radius_cm=1550.0,
            inner_fraction=0.65,
        )
        xf2, cpd2 = _collect_clustered(
            rim_n,
            rim_n * 35,
            _is_pine_bench_rim,
            (0.90, 1.35),
            -45.0,
            0.0,
            cluster_min=3,
            cluster_max=5,
            cluster_radius_cm=1100.0,
            inner_fraction=0.95,
            xy_box=(-5000.0, 68000.0, -68000.0, 12000.0),
        )
        xf_g, cpd_g = gorge_specs[variant]
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Pine",
            exp_h,
            xf1 + xf2 + xf_g,
            cpd1 + cpd2 + cpd_g,
            95000,
            110000,
            "NoCollision",
            True,
            use_ism=True,
        )

    # ------------------------------------------------------------------
    # 3. ART-005 Bamboo Groves (target ~2,550 in [1,800..3,400] <= 4,000, 550 m cull)
    #    Scale 0.95-1.30x; dense interlocking stream-bend & shaded lower-slope thickets.
    # ------------------------------------------------------------------
    def _is_bamboo_slope(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=450.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        if not (480.0 <= z <= 6400.0):
            return False
        return sampler.mask_weight("Woodland", x, y) > 0.36 and sampler.slope_deg(x, y) < 30.0

    def _is_bamboo_stream_bend(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=380.0) or sampler.in_open_clearing(x, y):
            return False
        z = sampler.height_cm(x, y)
        if z > 6200.0 or sampler.slope_deg(x, y) >= 31.0:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        pr = sampler.pool_norm_radius(x, y)
        near_stream = (hw_s + 380.0 <= dist_s <= hw_s + 3200.0)
        near_pool = (1.10 <= pr <= 1.55)
        return near_stream or near_pool

    for variant, slope_n, bank_n, exp_h in [
        ("SM_Bamboo_Grove_01", 900, 600, 11.5),
        ("SM_Bamboo_Grove_02", 800, 550, 9.0),
    ]:
        xf1, cpd1 = _collect_clustered(
            slope_n,
            slope_n * 18,
            _is_bamboo_slope,
            (0.95, 1.30),
            -25.0,
            0.0,
            cluster_min=4,
            cluster_max=7,
            cluster_radius_cm=720.0,
            inner_fraction=0.86,
        )
        xf2, cpd2 = _collect_clustered(
            bank_n,
            bank_n * 50,
            _is_bamboo_stream_bend,
            (0.95, 1.30),
            -25.0,
            0.0,
            cluster_min=4,
            cluster_max=6,
            cluster_radius_cm=600.0,
            inner_fraction=0.96,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo",
            exp_h,
            xf1 + xf2,
            cpd1 + cpd2,
            46000,
            55000,
            "NoCollision",
            True,
            use_ism=True,
        )

    # ------------------------------------------------------------------
    # 4. ART-006 Valley Groundcover (combined <= 12,000; cast_shadow=False; 160 m cull)
    #    * Grass: 0.85-1.35x on 0.45 m tufted mesh (0.38-0.61 m natural height! ZERO giant blobs!)
    #    * Reed:  0.90-1.25x tightly along 1-6 m stream/pool bank waterline ribbon
    #    * Shrub: 0.85-1.30x clustering around rock bases & woodland skirts
    # ------------------------------------------------------------------
    def _is_grass(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=220.0):
            return False
        if sampler.slope_deg(x, y) >= 24.0:
            return False
        w_m = sampler.mask_weight("Meadow", x, y)
        w_w = sampler.mask_weight("Woodland", x, y)
        w_b = sampler.mask_weight("Bench", x, y)
        # Prefer organic meadow-border, woodland-edge, and stream-bank patches rather than noisy center turf
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        near_bank = (hw_s + 220.0 <= dist_s <= hw_s + 2600.0)
        border_patch = (w_m > 0.25 and (w_w > 0.12 or near_bank or not sampler.in_open_clearing(x, y)))
        wood_edge = (0.28 <= w_w <= 0.85 and sampler.height_cm(x, y) <= 8500.0)
        bench_edge = (0.25 <= w_b <= 0.72)
        return border_patch or wood_edge or bench_edge

    def _is_reed(x: float, y: float) -> bool:
        # Tight 1-6 m bank ribbon outside stream & Natural Pool waterline (never submerged in center!)
        z = sampler.height_cm(x, y)
        if z > 5800.0 or sampler.slope_deg(x, y) >= 34.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        if pr < 0.99:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        if dist_s < hw_s + 70.0 and pr >= 1.02:
            return False
        on_stream_ribbon = (hw_s + 80.0 <= dist_s <= hw_s + 600.0)
        on_pool_ribbon = (1.005 <= pr <= 1.11)
        return on_stream_ribbon or on_pool_ribbon

    def _is_shrub(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=320.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        sl = sampler.slope_deg(x, y)
        if sl >= 34.0:
            return False
        w_w = sampler.mask_weight("Woodland", x, y)
        w_r = sampler.mask_weight("Rock", x, y)
        w_b = sampler.mask_weight("Bench", x, y)
        return (w_w > 0.30 or w_r > 0.25 or (0.15 <= w_b <= 0.56)) and sampler.height_cm(x, y) <= 11000.0

    for variant, target_n, pred, srange, exp_h, z_off, cmin, cmax, crad, att_mul in [
        ("SM_Groundcover_Grass_01", 7200, _is_grass, (0.85, 1.35), 0.45, -4.0, 5, 9, 340.0, 14),
        ("SM_Groundcover_Reed_01", 2200, _is_reed, (0.90, 1.25), 1.45, -10.0, 4, 8, 280.0, 90),
        ("SM_Groundcover_Shrub_01", 2200, _is_shrub, (0.85, 1.30), 1.15, -10.0, 3, 6, 420.0, 18),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * att_mul,
            pred,
            srange,
            z_off,
            0.0,
            cluster_min=cmin,
            cluster_max=cmax,
            cluster_radius_cm=crad,
            inner_fraction=0.94,
            tilt_max_deg=4.0,
        )
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover",
            exp_h,
            xf,
            cpd,
            12500,
            16000,
            "NoCollision",
            False,
            use_ism=True,
            affect_indirect=False,
        )

    # ------------------------------------------------------------------
    # 5. ART-007 Mountain Cliff Outcrops & Stream Boulders (MurimTerrain collision, CPD[2] snow bias)
    # ------------------------------------------------------------------
    def _is_cliff(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=750.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.mask_weight("Meadow", x, y) > 0.30:
            return False
        sl = sampler.slope_deg(x, y)
        return sl >= 17.0 or (sampler.mask_weight("Rock", x, y) > 0.35 and sl >= 13.0)

    def _is_bank_boulder(x: float, y: float) -> bool:
        z = sampler.height_cm(x, y)
        if z > 8500.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        if pr < 0.98:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        if dist_s < hw_s - 40.0:
            return False
        # Anchor waterline & lower sloped banks in organic rocky outcrop pockets (avoid uniform picket rows!)
        on_stream_bank = (hw_s - 40.0 <= dist_s <= hw_s + 900.0) and pr >= 1.02
        on_pool_bank = (0.98 <= pr <= 1.14) and dist_s >= hw_s + 200.0
        in_outcrop_pocket = sampler.grove_noise(x * 1.85, y * 1.85) > 0.46
        return (on_stream_bank or on_pool_bank) and in_outcrop_pocket

    def _is_slope_boulder(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=450.0) or sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        return (
            sampler.mask_weight("Rock", x, y) > 0.28
            or sampler.aux_weight("Talus", x, y) > 0.30
            or (sampler.mask_weight("Bench", x, y) > 0.15 and sampler.slope_deg(x, y) >= 12.5)
        )

    for variant, target_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Cliff_01", 250, -110.0, (0.95, 1.45), 18.0),
        ("SM_Rock_Cliff_02", 250, -95.0, (0.95, 1.45), 12.0),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 32,
            _is_cliff,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=3,
            cluster_radius_cm=1400.0,
            inner_fraction=0.86,
            tilt_max_deg=4.5,
            snow_bias_range=(-0.14, 0.06),
        )
        xf_g, cpd_g = gorge_specs[variant]
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf + xf_g,
            cpd + cpd_g,
            110000,
            140000,
            COLLISION_PROFILE_TERRAIN,
            True,
            use_ism=True,
            affect_indirect=True,
        )

    for variant, bank_n, slope_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Boulder_01", 220, 140, -32.0, (0.90, 1.45), 3.2),
        ("SM_Rock_Boulder_02", 220, 140, -24.0, (0.90, 1.45), 1.8),
    ]:
        xf_st, cpd_st = _collect_clustered(
            bank_n,
            bank_n * 95,
            _is_bank_boulder,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=4,
            cluster_radius_cm=480.0,
            inner_fraction=0.98,
            tilt_max_deg=6.0,
            snow_bias_range=(-0.10, 0.08),
        )
        xf_sl, cpd_sl = _collect_clustered(
            slope_n,
            slope_n * 28,
            _is_slope_boulder,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=3,
            cluster_radius_cm=700.0,
            inner_fraction=0.86,
            tilt_max_deg=6.0,
            snow_bias_range=(-0.12, 0.08),
        )
        xf_g, cpd_g = gorge_specs[variant]
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf_st + xf_sl + xf_g,
            cpd_st + cpd_sl + cpd_g,
            95000,
            125000,
            COLLISION_PROFILE_TERRAIN,
            False,
            use_ism=True,
            affect_indirect=False,
        )

    # Strict DEC-043 / DEC-045 budget validation
    total_decid = counts.get("SM_Tree_Deciduous_01", 0) + counts.get("SM_Tree_Deciduous_02", 0) + counts.get("SM_Tree_Deciduous_03", 0)
    total_pine = counts.get("SM_Tree_Pine_01", 0) + counts.get("SM_Tree_Pine_02", 0)
    total_bamboo = counts.get("SM_Bamboo_Grove_01", 0) + counts.get("SM_Bamboo_Grove_02", 0)
    total_gc = (
        counts.get("SM_Groundcover_Grass_01", 0)
        + counts.get("SM_Groundcover_Reed_01", 0)
        + counts.get("SM_Groundcover_Shrub_01", 0)
    )
    total_rocks = (
        counts.get("SM_Rock_Cliff_01", 0)
        + counts.get("SM_Rock_Cliff_02", 0)
        + counts.get("SM_Rock_Boulder_01", 0)
        + counts.get("SM_Rock_Boulder_02", 0)
    )
    total_foliage = total_decid + total_pine + total_bamboo + total_gc
    total_all = total_foliage + total_rocks

    if (
        total_decid > 6000
        or total_pine > 3500
        or total_bamboo > 4000
        or total_gc > 12000
        or total_foliage > 45000
    ):
        raise RuntimeError(
            f"Foliage budget exceeded: decid={total_decid} (<=6000), pine={total_pine} (<=3500), "
            f"bamboo={total_bamboo} (<=4000), groundcover={total_gc} (<=12000), total_foliage={total_foliage} (<=45000)"
        )

    unreal.log(
        f"[ARCH-015] Scattered biome HISMCs: deciduous={total_decid}, pines={total_pine}, "
        f"bamboo={total_bamboo}, groundcover={total_gc} "
        f"(grass={counts.get('SM_Groundcover_Grass_01', 0)}, reed={counts.get('SM_Groundcover_Reed_01', 0)}, "
        f"shrub={counts.get('SM_Groundcover_Shrub_01', 0)}), rocks={total_rocks}, total={total_all}."
    )
    return counts


# ---------------------------------------------------------------------------
# 6. Sky, Clouds, Fog, EV100 Exposure & Native Niagara Weather Rig (DL_LightingVFX)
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
    unreal.log(f"[ARCH-015] Saved lighting assets under {LIGHTING_DIR}.")
    return mi_cloud


def configure_lighting_and_vfx(
    eas: unreal.EditorActorSubsystem,
    mi_cloud: unreal.MaterialInstanceConstant,
) -> None:
    # 1. Sun DirectionalLight (tagged MurimSun — §2.3 Day baseline: warm-white (1.00, 0.96, 0.89), 8.2)
    sun = eas.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0.0, 0.0, 5000.0),
        unreal.Rotator(pitch=-38.0, yaw=-35.0, roll=0.0),
    )
    sun.set_actor_label("DirectionalLight_MurimSun")
    sun.set_folder_path("DL_LightingVFX")
    sun.tags = [TAG_SUN_LIGHT]
    _set_always_loaded(sun)
    sun_c = sun.light_component
    sun_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sun_c.set_intensity(8.2)
    sun_c.set_light_color(unreal.LinearColor(1.00, 0.96, 0.89, 1.0))
    sun_c.set_editor_property("atmosphere_sun_light", True)
    sun_c.set_editor_property("atmosphere_sun_light_index", 0)
    sun_c.set_editor_property("cast_shadows", True)
    for prop, val in (
        ("cast_volumetric_shadow", True),
        ("volumetric_scattering_intensity", 1.6),
        ("dynamic_shadow_cascades", 3),
        ("dynamic_shadow_distance_movable_light", 45000.0),
        ("far_shadow_cascade_count", 2),
        ("far_shadow_distance", 180000.0),
        ("enable_light_shaft_occlusion", True),
        ("enable_light_shaft_bloom", True),
        ("bloom_scale", 0.12),
        ("bloom_threshold", 3.5),
    ):
        try:
            sun_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 2. Moon DirectionalLight (tagged MurimMoon — VR-P0-01: pale-silver (0.70, 0.82, 1.00), NEVER atmosphere sun!)
    moon = eas.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0.0, 0.0, 5000.0),
        unreal.Rotator(pitch=38.0, yaw=145.0, roll=0.0),
    )
    moon.set_actor_label("DirectionalLight_MurimMoon")
    moon.set_folder_path("DL_LightingVFX")
    moon.tags = [TAG_MOON_LIGHT]
    _set_always_loaded(moon)
    moon_c = moon.light_component
    moon_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    moon_c.set_intensity(0.0)
    moon_c.set_light_color(unreal.LinearColor(0.70, 0.82, 1.00, 1.0))
    moon_c.set_editor_property("atmosphere_sun_light", False)
    moon_c.set_editor_property("atmosphere_sun_light_index", 1)
    moon_c.set_editor_property("cast_shadows", False)
    for prop, val in (
        ("cast_volumetric_shadow", False),
        ("dynamic_shadow_cascades", 2),
        ("dynamic_shadow_distance_movable_light", 18000.0),
    ):
        try:
            moon_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 3. SkyAtmosphere (Crisp High-Altitude Clarity per DEC-042 Family 3 Option C + blue-silver 3-tier ridge depth)
    sky_atmo = eas.spawn_actor_from_class(
        unreal.SkyAtmosphere,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    sky_atmo.set_actor_label("SkyAtmosphere_HomeValley")
    sky_atmo.set_folder_path("DL_LightingVFX")
    _set_always_loaded(sky_atmo)
    atmo_c = sky_atmo.get_component_by_class(unreal.SkyAtmosphereComponent)
    if atmo_c is not None:
        atmo_c.set_editor_property("mie_scattering_scale", 0.0024)
        atmo_c.set_editor_property("rayleigh_scattering_scale", 0.036)
        try:
            atmo_c.set_editor_property("aerial_pespective_view_distance_scale", 3.4)
        except Exception:  # noqa: BLE001
            pass

    # 4. SkyLight (Day baseline: neutral-cool azure (0.78, 0.86, 0.98), intensity 1.22).
    #    CRITICAL (VR-P0-01): real_time_capture = False so the SkyLight retains its bright neutral sky cubemap
    #    captured during Day startup rather than re-capturing 0.000 black SkyAtmosphere when SunLight turns off
    #    at Night! That allows UMurimTimeWeatherSubsystem's runtime SkyLight->SetIntensity(0.22) &
    #    SetLightColor(0.28, 0.38, 0.62) to bathe Night terrain, trees, and water in true pale-moonlit indigo!
    sky_light = eas.spawn_actor_from_class(
        unreal.SkyLight,
        unreal.Vector(0.0, 0.0, 4000.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    sky_light.set_actor_label("SkyLight_HomeValley")
    sky_light.set_folder_path("DL_LightingVFX")
    _set_always_loaded(sky_light)
    sl_c = sky_light.light_component
    sl_c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sl_c.set_editor_property("real_time_capture", False)
    sl_c.set_intensity(1.22)
    sl_c.set_light_color(unreal.LinearColor(0.78, 0.86, 0.98, 1.0))
    sl_c.set_editor_property("lower_hemisphere_is_black", False)
    sl_c.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.10, 0.14, 0.22, 1.0))
    if hasattr(sl_c, "recapture_sky"):
        sl_c.recapture_sky()

    # 5. VolumetricCloud (bound to /Game/Core/M_MurimSkyCloud via MI_SkyCloud_HomeValley)
    #    Positioned at 0.85 km bottom altitude with 120 km tracing range so sculpted cumulus silhouettes
    #    frame the ~369 m horizon peaks cleanly inside legal management pitches [-72, -22] deg (VR-P0-03).
    clouds = eas.spawn_actor_from_class(
        unreal.VolumetricCloud,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    clouds.set_actor_label("VolumetricCloud_HomeValley")
    clouds.set_folder_path("DL_LightingVFX")
    _set_always_loaded(clouds)
    vc_c = clouds.get_component_by_class(unreal.VolumetricCloudComponent)
    if vc_c is not None:
        vc_c.set_editor_property("material", mi_cloud)
        vc_c.set_editor_property("layer_bottom_altitude", 0.85)
        vc_c.set_editor_property("layer_height", 2.8)
        vc_c.set_editor_property("tracing_max_distance", 120.0)
        try:
            vc_c.set_editor_property("view_sample_count_scale", 0.90)
            vc_c.set_editor_property("shadow_view_sample_count_scale", 0.5)
        except Exception:  # noqa: BLE001
            pass

    # 6. ExponentialHeightFog (tagged MurimHeightFog; start >= 18000 cm, low height falloff for 3-tier ridge depth)
    fog = eas.spawn_actor_from_class(
        unreal.ExponentialHeightFog,
        unreal.Vector(0.0, 0.0, 2000.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    fog.set_actor_label("ExponentialHeightFog_HomeValley")
    fog.set_folder_path("DL_LightingVFX")
    fog.tags = [TAG_HEIGHT_FOG]
    _set_always_loaded(fog)
    fog_c = fog.component
    fog_c.set_editor_property("fog_density", 0.0028)
    fog_c.set_editor_property("fog_height_falloff", 0.055)
    fog_c.set_editor_property("start_distance", 18000.0)
    fog_c.set_editor_property("fog_max_opacity", 0.44)
    fog_c.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.72, 0.80, 0.90, 1.0))
    for prop, val in (
        ("enable_volumetric_fog", True),
        ("volumetric_fog_scattering_distribution", 0.55),
        ("volumetric_fog_extinction_scale", 0.85),
        ("volumetric_fog_distance", 90000.0),
    ):
        try:
            fog_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 6b. Localized UE 5.8 LocalFogVolume valley mist pockets (Natural Pool, NE Gorge, South Outflow, NW Flank)
    if hasattr(unreal, "LocalFogVolume"):
        local_fog_pockets = [
            ("LocalFog_NaturalPool", unreal.Vector(-34000.0, 21000.0, 1100.0), unreal.Vector(240.0, 220.0, 48.0), 0.0045, 0.0022),
            ("LocalFog_UpperGorge", unreal.Vector(32000.0, 26500.0, 6200.0), unreal.Vector(210.0, 190.0, 65.0), 0.0052, 0.0026),
            ("LocalFog_SouthSaddle", unreal.Vector(-78000.0, 36000.0, 1800.0), unreal.Vector(320.0, 260.0, 72.0), 0.0048, 0.0024),
            ("LocalFog_SectFlank", unreal.Vector(16000.0, -14000.0, 4800.0), unreal.Vector(220.0, 200.0, 56.0), 0.0038, 0.0018),
        ]
        for label, loc, scale_v, rad_ext, h_ext in local_fog_pockets:
            lfv = eas.spawn_actor_from_class(unreal.LocalFogVolume, loc, unreal.Rotator(0.0, 0.0, 0.0))
            lfv.set_actor_label(label)
            lfv.set_folder_path("DL_LightingVFX")
            lfv.tags = [TAG_LOCAL_FOG]
            lfv.set_actor_scale3d(scale_v)
            _set_always_loaded(lfv)
            lfc = lfv.get_component_by_class(unreal.LocalFogVolumeComponent) if hasattr(unreal, "LocalFogVolumeComponent") else None
            if lfc is not None:
                for prop, val in (
                    ("radial_fog_extinction", rad_ext),
                    ("height_fog_extinction", h_ext),
                    ("height_fog_falloff", 0.35),
                    ("fog_albedo", unreal.LinearColor(0.76, 0.84, 0.92, 1.0)),
                    ("fog_phase_g", 0.45),
                ):
                    try:
                        lfc.set_editor_property(prop, val)
                    except Exception:  # noqa: BLE001
                        pass

    # 7. Unbound PostProcessVolume: calibrated EV100 [+0.35, +2.80] + Where Winds Meet ACES film curve,
    #    warm-gold / cool-celadon split grading, soft Bloom, restrained AO, Vignette & Shanshui LUT
    ppv = eas.spawn_actor_from_class(
        unreal.PostProcessVolume,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    ppv.set_actor_label("PostProcessVolume_HomeValley")
    ppv.set_folder_path("DL_LightingVFX")
    ppv.set_editor_property("unbound", True)
    ppv.set_editor_property("enabled", True)
    _set_always_loaded(ppv)
    settings = ppv.get_editor_property("settings")
    if settings is not None:
        pp_props = [
            ("override_auto_exposure_min_brightness", True),
            ("auto_exposure_min_brightness", 0.35),
            ("override_auto_exposure_max_brightness", True),
            ("auto_exposure_max_brightness", 2.80),
            ("override_auto_exposure_bias", True),
            ("auto_exposure_bias", 0.00),
            ("override_auto_exposure_speed_up", True),
            ("auto_exposure_speed_up", 20.0),
            ("override_auto_exposure_speed_down", True),
            ("auto_exposure_speed_down", 20.0),
            # ACES Film painterly contrast curve
            ("override_film_slope", True),
            ("film_slope", 0.86),
            ("override_film_toe", True),
            ("film_toe", 0.52),
            ("override_film_shoulder", True),
            ("film_shoulder", 0.24),
            # Subtle warm-key / cool-shadow split
            ("override_color_contrast", True),
            ("color_contrast", unreal.Vector4(1.04, 1.04, 1.04, 1.0)),
            ("override_color_saturation_shadows", True),
            ("color_saturation_shadows", unreal.Vector4(0.94, 0.98, 1.06, 1.0)),
            ("override_color_gain_highlights", True),
            ("color_gain_highlights", unreal.Vector4(1.03, 1.00, 0.95, 1.0)),
            # Soft golden sunlight & water glint bloom
            ("override_bloom_intensity", True),
            ("bloom_intensity", 0.35),
            ("override_bloom_threshold", True),
            ("bloom_threshold", 1.40),
            # Grounded crevice AO & subtle painterly vignette
            ("override_ambient_occlusion_intensity", True),
            ("ambient_occlusion_intensity", 0.45),
            ("override_ambient_occlusion_radius", True),
            ("ambient_occlusion_radius", 120.0),
            ("override_vignette_intensity", True),
            ("vignette_intensity", 0.22),
        ]
        for prop, val in pp_props:
            try:
                settings.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass
        if EAL.does_asset_exist("/Game/VFX/T_LUT_MurimShanshui"):
            lut_tex = EAL.load_asset("/Game/VFX/T_LUT_MurimShanshui")
            if lut_tex is not None:
                for prop, val in (
                    ("override_color_grading_lut", True),
                    ("color_grading_lut", lut_tex),
                    ("override_color_grading_intensity", True),
                    ("color_grading_intensity", 0.36),
                ):
                    try:
                        settings.set_editor_property(prop, val)
                    except Exception:  # noqa: BLE001
                        pass
        ppv.set_editor_property("settings", settings)

    # 8. Native Niagara Weather & Living Ambient VFX Actors tagged with exact MurimSceneTags
    vfx_defs = [
        ("NS_ValleyMist", "/Game/VFX/NS_ValleyMist", TAG_VALLEY_MIST_VFX, unreal.Vector(-15000.0, 0.0, 1600.0)),
        ("NS_RainPrecipitation", "/Game/VFX/NS_RainPrecipitation", TAG_RAIN_VFX, unreal.Vector(-15000.0, 0.0, 2400.0)),
        ("NS_SnowPrecipitation", "/Game/VFX/NS_SnowPrecipitation", TAG_SNOW_VFX, unreal.Vector(-15000.0, 0.0, 2400.0)),
        ("NS_AutumnLeaves", "/Game/VFX/NS_AutumnLeaves", TAG_AUTUMN_LEAVES_VFX, unreal.Vector(-15000.0, 0.0, 1800.0)),
        ("NS_SpringPetals", "/Game/VFX/NS_SpringPetals", TAG_SPRING_PETALS_VFX, unreal.Vector(-15000.0, 0.0, 1400.0)),
        ("NS_WindGusts", "/Game/VFX/NS_WindGusts", TAG_WIND_GUSTS_VFX, unreal.Vector(-15000.0, 0.0, 1200.0)),
        ("NS_DuskFireflies", "/Game/VFX/NS_DuskFireflies", TAG_FIREFLIES_VFX, unreal.Vector(-34000.0, 21000.0, 620.0)),
    ]
    for label, asset_path, tag, loc in vfx_defs:
        ns_asset = _load_required(asset_path)
        n_actor = eas.spawn_actor_from_class(unreal.NiagaraActor, loc, unreal.Rotator(0.0, 0.0, 0.0))
        n_actor.set_actor_label(label)
        n_actor.set_folder_path("DL_LightingVFX")
        n_actor.tags = [tag]
        _set_always_loaded(n_actor)
        nc = n_actor.niagara_component
        nc.set_asset(ns_asset)
        nc.set_editor_property("auto_activate", True)

    unreal.log(
        "[REM2-TA-LEVEL] Configured SkyAtmosphere (aerialScale=3.4), Sun (atmo=True)/Moon (atmo=False), "
        "SkyLight (real_time_capture=False), VolumetricCloud (bottom=0.85km, height=2.8km, maxDist=120km), "
        "ExponentialHeightFog (start=18000 cm, falloff=0.055, maxOpacity=0.44), "
        "PostProcessVolume (EV100 [+0.35, +2.80]), and 4 tagged native Niagara weather actors."
    )


# ---------------------------------------------------------------------------
# Main Entry
# ---------------------------------------------------------------------------

def main() -> int:
    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))

    unreal.log("[ARCH-015] Starting DEC-045 Native 2521x2521 WorldPartition Home Valley assembly...")
    purge_legacy_workarounds()

    sampler = TerrainFieldSampler(bounds_cfg, vars_cfg)
    build_data_layer_assets()
    build_pcg_graphs()
    mi_cloud = build_lighting_assets()

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

    if not les.new_level(MAP_PATH, is_partitioned_world=True):
        raise RuntimeError(f"Failed to create WorldPartition level {MAP_PATH}")

    world = ues.get_editor_world()
    if world is None:
        raise RuntimeError("Failed to obtain editor UWorld after creating WorldPartition level!")

    build_native_landscape_and_horizon(world, eas, sampler)
    mount_water_meshes(eas, vars_cfg, sampler)
    scatter_valley_biomes(eas, sampler, vars_cfg)
    configure_lighting_and_vfx(eas, mi_cloud)

    if not les.save_current_level():
        raise RuntimeError(f"Failed to save level {MAP_PATH}")
    les.save_all_dirty_levels()

    # Verify zero legacy assets or actors remain
    for legacy in LEGACY_WORKAROUND_ASSETS:
        if EAL.does_asset_exist(legacy):
            raise RuntimeError(f"Legacy workaround asset still exists after assembly: {legacy}")

    all_actors = eas.get_all_level_actors()
    landscapes = [a for a in all_actors if a.get_class().get_name() == "Landscape"]
    proxies = [a for a in all_actors if a.get_class().get_name() == "LandscapeStreamingProxy"]
    if not landscapes:
        raise RuntimeError("No native ALandscape actor found in assembled L_HomeValley!")

    unreal.log(
        f"[ARCH-015] SUCCESS: Assembled & saved WorldPartition {MAP_PATH} "
        f"(actors={len(all_actors)}, landscapes={len(landscapes)}, proxies={len(proxies)})."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[ARCH-015] FATAL: {exc}")
        raise
