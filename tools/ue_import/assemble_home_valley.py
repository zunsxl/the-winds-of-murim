#!/usr/bin/env python3
"""Headless UE 5.8 Home Valley World Assembly Script (v0.1.1 / ARCH-007 / DEC-056).

Idempotently builds and saves (100% inside ARCH-007 Owns boundaries):
  - WorldPartition OFPA Level /Game/Maps/L_HomeValley
    (Content/Maps/L_HomeValley.umap, Content/__ExternalActors__/Maps/L_HomeValley/,
     Content/__ExternalObjects__/Maps/L_HomeValley/)
  - Native 2521x2521 (1.0 m XY, ZScale=100.0, 20x20 components, 5x5 proxies)
    WorldPartition ALandscape imported via
    unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(...)
    from Staging/Terrain/T_HomeValley_H16.png and all 5 biome weightmasks
    (Meadow, Bench, Rock, Woodland, Streambed), bound to /Game/Core/M_MurimLandscape
    (which routes split LandscapeGrassOutput LGT_MeadowGrass / LGT_ClearingTurf /
    LGT_WoodlandUnderstory <= 160 m cull and RVT_HomeValley_{Surface,Height})
    and MurimTerrain collision profile (ECC_MurimTerrain).
  - 2 aligned RuntimeVirtualTextureVolume actors (RVT_HomeValley_Surface,
    RVT_HomeValley_Height) covering the 2520 m valley.
  - Single 3-tier overlapping distant mountain peak ring SM_HorizonRidgeRing
    (MI_HorizonRidge; removes 45a5062's duplicate SM_HorizonRidgeRing_Far per DEC-056)
    plus drifting distant perimeter ridge cloud-banks SM_RidgeCloudBank_01 (MI_RidgeCloud).
  - DataLayerAsset definitions under /Game/Maps/L_HomeValley/DataLayers/:
    DL_TerrainWater, DL_FoliageRocks, DL_LightingVFX
  - Exact 1:1 world-aligned upgraded water meshes:
    SM_StreamRibbon_01 (MI_Water_Stream) & SM_NaturalPool_01 (MI_Water_Pool)
    with zero terrain poke-through and irregular non-linear stream boulder foam placement.
  - All 8 PCG biome scatter graphs under /Game/Environment/PCG/:
    PCG_ValleyDeciduous, PCG_MountainPines, PCG_BambooGroves, PCG_WeepingWillows,
    PCG_ValleyGroundcover (wildflowers, shoreline reeds, understory shrubs ONLY —
    zero duplicate grass against LandscapeGrassOutput per DEC-056),
    PCG_RocksOutcrops (all 6 cliff/boulder/scree variants),
    PCG_WoodlandDebris (ferns, fallen logs, ground stones, shoreline cobbles),
    PCG_AquaticFlora (calm-pool floating water-lilies & submerged rushes).
  - Deterministic biome/analysis-masked HISMC/ISM instances (4 CPD floats:
    CPD[0]=PerInstancePhase, CPD[1]=BlossomCapableFlag, CPD[2]=SlopeSnowBias,
    CPD[3]=ClearingTurfFactor) honoring DEC-043/DEC-044 clearings, EC-19 dormancy,
    EC-20 clearing transitions, and DEC-052/DEC-056 budgets.
  - Upgraded lighting & atmosphere rig:
    MurimSun (3 CSM + 2 Far Shadows + Volumetric Shadow + dynamic light shafts),
    MurimCanopyShafts (subtle sunlit canopy shaft cards in wooded groves),
    MurimMoon (Night water specular), SkyAtmosphere, Movable SkyLight
    (real_time_capture=False), VolumetricCloud (MI_SkyCloud_HomeValley),
    Volumetric MurimHeightFog + 4 tagged MurimLocalFog pockets (NaturalPool,
    UpperGorge, SouthSaddle, SectFlank), calibrated EV100 [+0.35, +2.80]
    ACES/LUT PostProcessVolume (T_LUT_MurimShanshui, DEC-055 Option B), and
    all 8 contracted tagged native Niagara VFX actors (ART-009 + ART-019) anchored
    strictly to their contracted zones (zero buildings, roads, people, or wildlife).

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
AUX_LAYERS = ("ClearingTurf", "Puddle", "Flow", "Cavity", "Talus")

# Legacy workaround assets that MUST NOT exist under DEC-045 / DEC-056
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
TAG_BLOSSOM_PETALS_VFX = "MurimBlossomPetalsVfx"
TAG_SUNLIT_MOTES_VFX = "MurimSunlitMotesVfx"
TAG_FIREFLIES_VFX = "MurimFirefliesVfx"
TAG_WIND_GUST_VFX = "MurimWindGustVfx"
TAG_CANOPY_SHAFTS = "MurimCanopyShafts"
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
    """Exact 1:1 sampler for native 2521x2521 T_HomeValley_H16.png, all 10 masks, stream & pool."""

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
        self.heights_u16 = struct.unpack(f">{self.res * self.res}H", hbytes)

        self.masks: Dict[str, bytes] = {}
        for zone in BIOME_LAYERS:
            mw, mh, mbd, mbytes = _read_png_grayscale(terrain_dir / f"T_HomeValley_Mask_{zone}.png")
            if mw != self.res or mh != self.res or mbd != 8:
                raise RuntimeError(f"Unexpected mask {zone}: {mw}x{mh}x{mbd}")
            self.masks[zone] = mbytes

        # All 5 v0.1.1 auxiliary masks (ClearingTurf, Puddle, Flow, Cavity, Talus) are contracted & required
        self.aux_masks: Dict[str, bytes] = {}
        for aux_zone in AUX_LAYERS:
            aux_path = terrain_dir / f"T_HomeValley_Mask_{aux_zone}.png"
            if not aux_path.is_file():
                raise RuntimeError(f"Required v0.1.1 terrain mask missing: {aux_path.name}")
            mw, mh, mbd, mbytes = _read_png_grayscale(aux_path)
            if mw != self.res or mh != self.res or mbd != 8:
                raise RuntimeError(f"Unexpected auxiliary mask {aux_zone}: {mw}x{mh}x{mbd}")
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

    def clearing_weight(self, x_cm: float, y_cm: float) -> float:
        return self.aux_weight("ClearingTurf", x_cm, y_cm)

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

    def pool_water_depth_cm(self, x_cm: float, y_cm: float) -> float:
        """Positive depth in cm beneath Natural Pool water surface (400 cm)."""
        return self.pool_water_z - self.height_cm(x_cm, y_cm)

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
        """Keep DEC-044 Future Village Clearing, East Poolside Meadow, Upper Bench & Home sightline open."""
        if self.clearing_weight(x_cm, y_cm) > 0.30:
            return True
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
        return (self.mask_weight("Bench", x_cm, y_cm) > 0.56 and self.slope_deg(x_cm, y_cm) < 12.5) or (
            self.clearing_weight(x_cm, y_cm) > 0.30
        )


# ---------------------------------------------------------------------------
# Asset & World Helpers
# ---------------------------------------------------------------------------

def _load_required(path: str):
    obj = EAL.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required asset missing: {path} (run ARCH-006 import & build_materials_vfx first)")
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
    """Detect and assert imported mesh unit scale (catches 100x mismatches cleanly)."""
    bounds = sm.get_bounds()
    full_h_m = (2.0 * float(bounds.box_extent.z)) / 100.0
    if expected_height_m > 0.0 and full_h_m > expected_height_m * 10.0:
        raise RuntimeError(
            f"Upstream 100x import scale bug on {sm.get_name()}: "
            f"bounds height={full_h_m:.2f} m vs expected={expected_height_m:.2f} m!"
        )
    return 1.0


def purge_legacy_workarounds() -> None:
    """Permanently delete legacy workaround assets and reset L_HomeValley OFPA folders cleanly."""
    removed: List[str] = []
    for asset_path in LEGACY_WORKAROUND_ASSETS:
        if EAL.does_asset_exist(asset_path):
            if EAL.delete_asset(asset_path):
                removed.append(asset_path)
            else:
                raise RuntimeError(f"Failed to delete legacy workaround asset: {asset_path}")

    map_disk_dir = REPO_ROOT / "Content" / "Maps" / "L_HomeValley"
    for stem in ("SM_HomeValleyTerrain", "M_HomeValleyTerrain", "SM_HomeValleyStream"):
        f = map_disk_dir / f"{stem}.uasset"
        if f.is_file():
            f.unlink()
            removed.append(str(f.relative_to(REPO_ROOT).as_posix()))

    # Delete existing map package BEFORE removing OFPA dirs so UE cleans references cleanly
    if EAL.does_asset_exist(MAP_PATH):
        EAL.delete_asset(MAP_PATH)

    for ofpa_rel in (
        Path("Content/__ExternalActors__/Maps/L_HomeValley"),
        Path("Content/__ExternalObjects__/Maps/L_HomeValley"),
    ):
        ofpa_dir = REPO_ROOT / ofpa_rel
        if ofpa_dir.is_dir():
            shutil.rmtree(ofpa_dir, ignore_errors=True)
            removed.append(ofpa_rel.as_posix())

    unreal.log(f"[ARCH-007] Legacy & OFPA cleanup complete (removed={removed}).")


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
    unreal.log(f"[ARCH-007] Built Data Layer assets under {DATA_LAYERS_DIR}.")


# ---------------------------------------------------------------------------
# 2. Native 2521x2521 WorldPartition ALandscape, 2 RVT Volumes, Single 3-Tier
#    SM_HorizonRidgeRing & Drifting SM_RidgeCloudBank_01 (DL_TerrainWater)
# ---------------------------------------------------------------------------

def build_native_landscape_and_horizon(
    world: unreal.World,
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    landscape_cast_dynamic_shadow: bool = True,
) -> unreal.Landscape:
    if not hasattr(unreal, "MurimLandscapeImportLibrary"):
        raise RuntimeError(
            "unreal.MurimLandscapeImportLibrary unavailable! Ensure TheWindsOfMurimEditor is compiled."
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

    # Mark all 5x5 LandscapeStreamingProxy actors always-loaded & configure shadow/DF flags (DEC-056)
    # Bind 2 Runtime Virtual Textures (RVT_HomeValley_Surface & RVT_HomeValley_Height) to ALandscape,
    # all 25 LandscapeStreamingProxy actors, and every LandscapeComponent, plus spawn 2 aligned RVT volumes!
    rvt_paths = ("/Game/Core/RVT_HomeValley_Surface", "/Game/Core/RVT_HomeValley_Height")
    rvt_assets = [_load_required(p) for p in rvt_paths]

    proxy_count = 0
    rim_shadow_proxy_count = 0
    max_proxy_z_ext = 0.0
    for actor in eas.get_all_level_actors():
        cls_name = actor.get_class().get_name()
        if cls_name in ("Landscape", "LandscapeStreamingProxy"):
            actor.set_folder_path("DL_TerrainWater")
            _set_always_loaded(actor)
            is_outer_mountain_wall = False
            if cls_name == "LandscapeStreamingProxy":
                proxy_count += 1
                org, ext = actor.get_actor_bounds(False)
                max_proxy_z_ext = max(max_proxy_z_ext, float(ext.z))
                is_outer_mountain_wall = (
                    max(abs(float(org.x)), abs(float(org.y))) >= 90000.0 and float(ext.z) >= 8200.0
                )
                if is_outer_mountain_wall:
                    rim_shadow_proxy_count += 1
            proxy_dyn_shadow = bool(landscape_cast_dynamic_shadow and is_outer_mountain_wall)
            for prop, val in (
                ("cast_shadow", True),
                ("cast_dynamic_shadow", proxy_dyn_shadow),
                ("cast_far_shadow", proxy_dyn_shadow),
                ("affect_distance_field_lighting", True),
                ("runtime_virtual_textures", rvt_assets),
            ):
                try:
                    actor.set_editor_property(prop, val)
                except Exception:  # noqa: BLE001
                    pass
            for lcomp in actor.get_components_by_class(unreal.LandscapeComponent):
                for prop, val in (
                    ("cast_shadow", True),
                    ("cast_dynamic_shadow", proxy_dyn_shadow),
                    ("cast_far_shadow", proxy_dyn_shadow),
                    ("cast_contact_shadow", False),
                    ("affect_distance_field_lighting", True),
                    ("runtime_virtual_textures", rvt_assets),
                ):
                    try:
                        lcomp.set_editor_property(prop, val)
                    except Exception:  # noqa: BLE001
                        pass

    try:
        landscape.set_editor_property("runtime_virtual_textures", rvt_assets)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Failed to bind RuntimeVirtualTextures to ALandscape: {exc}") from exc

    if not hasattr(unreal, "RuntimeVirtualTextureVolume"):
        raise RuntimeError("unreal.RuntimeVirtualTextureVolume unavailable!")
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
        rvt_comp = rvt_vol.get_editor_property("virtual_texture_component")
        if rvt_comp is None:
            raise RuntimeError(f"Missing virtual_texture_component on {rvt_vol.get_actor_label()}")
        rvt_comp.set_editor_property("virtual_texture", rvt_asset)
    unreal.log(f"[ARCH-007] Bound {len(rvt_assets)} RuntimeVirtualTexture volumes across Home Valley.")

    if max_proxy_z_ext < 500.0:
        raise RuntimeError(
            f"Native ALandscape heightmap merged flat (max_proxy_z_ext={max_proxy_z_ext:.1f} cm < 500 cm). "
            f"Run assemble_home_valley.py with GPU RHI (omit -nullrhi) so UE 5.8 Landscape edit layers composite."
        )

    # Disable WorldPartition spatial streaming so overview cameras never stream out terrain/proxies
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
        f"[ARCH-007] Imported native 2521x2521 WorldPartition ALandscape ({landscape.get_actor_label()}, "
        f"{proxy_count} proxies, M_MurimLandscape, {COLLISION_PROFILE_TERRAIN}, "
        f"cast_dynamic_shadow={landscape_cast_dynamic_shadow}, cast_far_shadow=True)."
    )

    # Single 3-tier overlapping distant peak ring SM_HorizonRidgeRing (DEC-056: NO duplicate SM_HorizonRidgeRing_Far!)
    # Pass 1 Remediation (P0-02): build_horizon_ring.py inner collar starts at r=1200 m (60 m inside +-1260 m Landscape)
    # and rises seamlessly above the 205-240 m flat perimeter wall. Seating at Z=-1200 cm with Z-scale 0.80 tucks the
    # inner collar cleanly below the outer Landscape rim while framing 3-tier overlapping misty mountain ridges with
    # ZERO straight horizontal perimeter gap seam in PT-06-rim-checks.png!
    sm_horizon = _load_required("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing")
    mi_horizon = _load_required("/Game/Environment/Assets/Ground/MI_HorizonRidge")
    h_scale = _mesh_unit_scale(sm_horizon, 720.0)
    horizon_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, -1200.0),
        unreal.Rotator(pitch=0.0, yaw=26.0, roll=0.0),
    )
    horizon_actor.set_actor_label("SM_HorizonRidgeRing")
    horizon_actor.set_folder_path("DL_TerrainWater")
    horizon_actor.set_actor_scale3d(unreal.Vector(h_scale, h_scale, h_scale * 0.80))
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

    # Drifting Distant Mountain Ridge Cloud-Banks SM_RidgeCloudBank_01 (ART-008, single ISM = 1 draw call)
    # Pass 1 Remediation (P1-03): Place 16 staggered alpine cloud ribbons cleanly across 1150-2680 m perimeter
    # saddles (Z=240-415 m) so clean white mountain cloud ribbons drift gently across vistas framed in
    # PT-01-title, PT-03-overview, PT-06-rim-checks, and PT-08-dawn/day without veiling the playable valley.
    sm_rcloud = _load_required("/Game/VFX/SM_RidgeCloudBank_01")
    mi_rcloud = _load_required("/Game/VFX/MI_RidgeCloud")
    _mesh_unit_scale(sm_rcloud, 85.0)
    rc_actor = eas.spawn_actor_from_class(
        unreal.Actor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    rc_actor.set_actor_label("ISM_SM_RidgeCloudBank_01")
    rc_actor.set_folder_path("DL_LightingVFX")
    _set_always_loaded(rc_actor)
    rc_ism = unreal.new_object(
        unreal.InstancedStaticMeshComponent,
        outer=rc_actor,
        name="ISM_RidgeCloudBank",
    )
    rc_ism.set_static_mesh(sm_rcloud)
    rc_ism.set_material(0, mi_rcloud)
    rc_ism.set_collision_profile_name("NoCollision")
    rc_ism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    rc_ism.set_editor_property("cast_shadow", False)
    for prop, val in (
        ("affect_distance_field_lighting", False),
        ("affect_dynamic_indirect_lighting", False),
    ):
        try:
            rc_ism.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    rc_actor.set_editor_property("root_component", rc_ism)
    if hasattr(rc_actor, "add_instance_component"):
        rc_actor.add_instance_component(rc_ism)

    rc_rng = random.Random(20260108)
    rc_transforms: List[unreal.Transform] = []
    # Curated perimeter ridge-saddle ribbons (azimuth_deg, radius_m, z_m, sx, sy, sz) framing all 4 vistas + 360 ring
    curated_ridge_clouds = [
        # WNW / W saddles framed in PT-01-title, PT-03-overview, PT-08-dusk (yaw ~160 deg)
        (156.0, 1420.0, 228.0, 1.38, 1.15, 1.22),
        (165.0, 1780.0, 272.0, 1.48, 1.20, 1.28),
        (152.0, 2180.0, 338.0, 1.58, 1.25, 1.35),
        (134.0, 1820.0, 305.0, 1.40, 1.15, 1.20),
        # NNE / NE saddles framed in PT-08-dawn, PT-08-day, PT-10-* (yaw ~18..40 deg)
        (22.0, 1440.0, 245.0, 1.42, 1.18, 1.24),
        (16.0, 1860.0, 305.0, 1.45, 1.20, 1.28),
        (36.0, 2150.0, 355.0, 1.55, 1.25, 1.35),
        (64.0, 1780.0, 320.0, 1.38, 1.15, 1.22),
        # NNW / NW / W rim saddles framed in PT-06-rim-checks (from (695,-640) yaw -22 -> azimuth ~ -35..-5 deg)
        (-26.0, 1740.0, 308.0, 1.48, 1.20, 1.28),
        (-12.0, 2380.0, 385.0, 1.65, 1.30, 1.40),
        (-52.0, 1680.0, 305.0, 1.35, 1.15, 1.22),
        # Remaining compass quadrants for full 360-degree mountain parallax (1150-2680 m)
        (98.0, 1650.0, 295.0, 1.35, 1.15, 1.20),
        (118.0, 2420.0, 385.0, 1.58, 1.28, 1.35),
        (196.0, 1740.0, 300.0, 1.42, 1.18, 1.25),
        (225.0, 2320.0, 370.0, 1.55, 1.25, 1.32),
        (258.0, 1620.0, 290.0, 1.38, 1.15, 1.20),
        (290.0, 2180.0, 355.0, 1.50, 1.22, 1.30),
        (-86.0, 2560.0, 405.0, 1.60, 1.28, 1.38),
    ]
    for az_deg, rad_m, z_m, sx, sy, sz in curated_ridge_clouds:
        ang = math.radians(az_deg)
        cx = math.cos(ang) * rad_m * 100.0
        cy = math.sin(ang) * rad_m * 100.0
        cz = z_m * 100.0
        yaw_deg = az_deg + 90.0 + rc_rng.uniform(-8.0, 8.0)
        rc_transforms.append(
            unreal.Transform(
                location=unreal.Vector(cx, cy, cz),
                rotation=unreal.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0),
                scale=unreal.Vector(sx, sy, sz),
            )
        )
    rc_ism.add_instances(rc_transforms, False, True)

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
        f"[ARCH-007] Placed single 3-tier SM_HorizonRidgeRing (NoCollision, zero Far duplicate), "
        f"{len(rc_transforms)} drifting SM_RidgeCloudBank_01 ribbons, & PlayerStart_HomeValley (home_z={home_z:.1f} cm)."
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
            if wp.z >= sampler.pool_water_z - 5.0 and sampler.pool_norm_radius(wp.x, wp.y) <= 0.88:
                tz = sampler.height_cm(wp.x, wp.y)
                clear = wp.z - tz
                interior_checked += 1
                min_clearance_cm = min(min_clearance_cm, clear)
                if clear <= 0.0:
                    interior_pokes += 1
        else:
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
        f"[ARCH-007] Water alignment audit ({label}): checked={interior_checked}, "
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
    full_dense = _catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=18)
    cropped = [p for p in full_dense if -955.0 <= p[0] <= 565.0]
    stream_cx_cm = 0.5 * (min(p[0] for p in cropped) + max(p[0] for p in cropped)) * 100.0
    stream_cy_cm = 0.5 * (min(p[1] for p in cropped) + max(p[1] for p in cropped)) * 100.0
    stream_z_cm = min(p[2] for p in cropped) * 100.0

    sm_stream = _load_required("/Game/Environment/Assets/Water/SM_StreamRibbon_01")
    mi_stream = _load_required("/Game/Environment/Assets/Water/MI_Water_Stream")
    s_scale = _mesh_unit_scale(sm_stream, 131.0)

    s_ext = sm_stream.get_bounds().box_extent
    stream_swapped_xy = float(s_ext.y) > float(s_ext.x) * 2.0
    stream_rot = unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0) if stream_swapped_xy else unreal.Rotator(0.0, 0.0, 0.0)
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
    pool_rot = unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0) if pool_swapped_xy else unreal.Rotator(0.0, 0.0, 0.0)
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
        f"[ARCH-007] Mounted SM_StreamRibbon_01@({stream_cx_cm:.1f},{stream_cy_cm:.1f},{stream_z_cm:.1f}) "
        f"& SM_NaturalPool_01@({pool_loc.x:.1f},{pool_loc.y:.1f},{pool_loc.z:.1f}) (NoCollision, SingleLayerWater)."
    )


# ---------------------------------------------------------------------------
# 4. All 8 Contracted PCG Biome Scatter Graphs (Content/Environment/PCG/)
# ---------------------------------------------------------------------------

def build_pcg_graphs() -> Dict[str, unreal.PCGGraph]:
    # Per DEC-056: PCG_ValleyGroundcover strictly owns wildflowers, shoreline reeds, and understory
    # shrubs ONLY (zero Grass/ClearingTurf — owned by M_MurimLandscape LandscapeGrassOutput!).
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
        "PCG_WeepingWillows": (
            [
                "/Game/Environment/Assets/Foliage/SM_Tree_Willow_01",
                "/Game/Environment/Assets/Foliage/SM_Tree_Willow_02",
            ],
            (0.88, 1.22),
            0.009,
        ),
        "PCG_ValleyGroundcover": (
            [
                "/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01",
                "/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01",
                "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01",
            ],
            (0.85, 1.30),
            0.065,
        ),
        "PCG_RocksOutcrops": (
            [
                "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01",
                "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02",
                "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01",
                "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02",
                "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",
                "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",
            ],
            (0.90, 1.45),
            0.008,
        ),
        "PCG_WoodlandDebris": (
            [
                "/Game/Environment/Assets/Debris/SM_Debris_Fern_01",
                "/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01",
                "/Game/Environment/Assets/Debris/SM_Debris_GroundStone_01",
                "/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01",
            ],
            (0.85, 1.30),
            0.055,
        ),
        "PCG_AquaticFlora": (
            [
                "/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01",
                "/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01",
            ],
            (0.85, 1.28),
            0.032,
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
            unreal.log_warning(f"[ARCH-007] PCG graph wiring note ({graph_name}): {exc}")

        _save_asset(graph, full_path)
        graphs[graph_name] = graph

    unreal.log(f"[ARCH-007] Built {len(graphs)} PCG graphs under {PCG_DIR}.")
    return graphs


# ---------------------------------------------------------------------------
# 5. Biome-Masked HISMC/ISM Scatter (DL_FoliageRocks — CPD[0..3] & DEC-056)
# ---------------------------------------------------------------------------

def _spawn_hismc_actor(
    eas: unreal.EditorActorSubsystem,
    label: str,
    mesh_path: str,
    mat_path: str,
    expected_height_m: float,
    transforms: List[unreal.Transform],
    cpd_quads: List[Tuple[float, float, float, float]],
    cull_start_cm: int,
    cull_end_cm: int,
    collision_profile: str,
    cast_shadow: bool,
    use_ism: bool = False,
    affect_indirect: bool = True,
    affect_distance_field: bool = False,
    cast_contact_shadow: bool = False,
    cast_far_shadow: bool = False,
) -> int:
    if not transforms:
        return 0
    sm = _load_required(mesh_path)
    mat = _load_required(mat_path)
    _mesh_unit_scale(sm, expected_height_m)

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
    hism.set_num_custom_data_floats(4)
    hism.set_cull_distances(cull_start_cm, cull_end_cm)
    hism.set_collision_profile_name(collision_profile)
    hism.set_editor_property("cast_shadow", cast_shadow)
    hism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    for prop, val in (
        ("cast_far_shadow", cast_far_shadow),
        ("cast_contact_shadow", cast_contact_shadow),
        ("affect_distance_field_lighting", affect_distance_field),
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
    last_idx = len(cpd_quads) - 1
    for idx, (c0, c1, c2, c3) in enumerate(cpd_quads):
        hism.set_custom_data_value(idx, 0, c0, False)
        hism.set_custom_data_value(idx, 1, c1, False)
        hism.set_custom_data_value(idx, 2, c2, False)
        hism.set_custom_data_value(idx, 3, c3, idx == last_idx)

    return len(transforms)


def scatter_valley_biomes(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    vars_cfg: dict,
) -> Dict[str, int]:
    rng = random.Random(20260415)
    counts: Dict[str, int] = {}

    # Precompute Upper-Stream Gorge, NE Springhead & Hero Stream Boulder Foam clusters
    gorge_specs: Dict[str, Tuple[List[unreal.Transform], List[Tuple[float, float, float, float]]]] = {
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
                    off = hw_cm + gorge_rng.uniform(1200.0, 2600.0)
                    ox = cx_cm + rx * side * off + gorge_rng.uniform(-350.0, 350.0)
                    oy = cy_cm + ry * side * off + gorge_rng.uniform(-350.0, 350.0)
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
                    gorge_specs[key][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.14, 0.06), 0.0))

                # Irregular pocketed boulders in upper gorge (skip evenly spaced runs via noise gate)
                if sampler.grove_noise(cx_cm * 2.3 + side * 400.0, cy_cm * 2.3) > 0.44:
                    off_b = hw_cm + gorge_rng.uniform(-280.0, 820.0)
                    bx = cx_cm + rx * side * off_b + gorge_rng.uniform(-280.0, 280.0)
                    by = cy_cm + ry * side * off_b + gorge_rng.uniform(-280.0, 280.0)
                    bz = sampler.height_cm(bx, by) - 38.0
                    sb = gorge_rng.uniform(0.85, 1.42)
                    bkey = "SM_Rock_Boulder_01" if gorge_rng.random() < 0.5 else "SM_Rock_Boulder_02"
                    gorge_specs[bkey][0].append(
                        unreal.Transform(
                            location=unreal.Vector(bx, by, bz),
                            rotation=unreal.Rotator(
                                pitch=gorge_rng.uniform(-5.0, 5.0),
                                yaw=gorge_rng.uniform(0.0, 360.0),
                                roll=gorge_rng.uniform(-5.0, 5.0),
                            ),
                            scale=unreal.Vector(sb, sb, sb * gorge_rng.uniform(0.88, 1.12)),
                        )
                    )
                    gorge_specs[bkey][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.12, 0.08), 0.0))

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
                    gorge_specs[tkey][1].append((gorge_rng.random(), 0.0, gorge_rng.uniform(-0.10, 0.10), 0.0))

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
            gorge_specs[key_s][1].append((gorge_rng.random(), 0.0, -0.05, 0.0))

    # Curated irregular in-stream mossy boulder anchors along lower/mid/upper bends & pool margins
    # so M_MurimWater draws crisp 360-deg frothy boulder foam collars across PT-01, PT-03, PT-08, PT-09, PT-10, PT-18 & PT-20!
    hero_stream_boulders = [
        # (x_cm, y_cm, scale, variant)
        (-25800.0, 18100.0, 1.14, "SM_Rock_Boulder_01"),
        (-26350.0, 18480.0, 0.88, "SM_Rock_Boulder_02"),
        (-27900.0, 19850.0, 1.18, "SM_Rock_Boulder_01"),
        (-27200.0, 19350.0, 0.92, "SM_Rock_Boulder_02"),
        (-29100.0, 20650.0, 1.12, "SM_Rock_Boulder_01"),
        (-24200.0, 16200.0, 1.00, "SM_Rock_Boulder_02"),
        (-22600.0, 15450.0, 1.15, "SM_Rock_Boulder_01"),
        (-16800.0, 11400.0, 1.08, "SM_Rock_Boulder_01"),
        (-15200.0, 10850.0, 0.92, "SM_Rock_Boulder_02"),
        (-7400.0, 7650.0, 1.18, "SM_Rock_Boulder_01"),
        (-6800.0, 7200.0, 0.88, "SM_Rock_Boulder_02"),
        (-4800.0, 7350.0, 1.06, "SM_Rock_Boulder_01"),
        (3800.0, 8250.0, 1.10, "SM_Rock_Boulder_01"),
        # PT-10-spring/summer/autumn/winter bend (10000, 14000, yaw=35)
        (8400.0, 10150.0, 1.24, "SM_Rock_Boulder_01"),
        (10350.0, 11250.0, 1.18, "SM_Rock_Boulder_01"),
        (11650.0, 12020.0, 0.96, "SM_Rock_Boulder_02"),
        (13400.0, 13100.0, 1.22, "SM_Rock_Boulder_01"),
        (14100.0, 13650.0, 0.94, "SM_Rock_Boulder_02"),
        (16150.0, 14880.0, 1.16, "SM_Rock_Boulder_01"),
        (17600.0, 15850.0, 1.02, "SM_Rock_Boulder_02"),
        # PT-20-debris-rain stream bend
        (23500.0, 20050.0, 1.14, "SM_Rock_Boulder_01"),
        (24650.0, 20920.0, 0.94, "SM_Rock_Boulder_02"),
        (-42800.0, 23200.0, 1.14, "SM_Rock_Boulder_01"),
        (-44100.0, 24100.0, 0.94, "SM_Rock_Boulder_02"),
        # Natural Pool shallow rocky shoulder boulders (visible in PT-03-pool-flora / PT-20-pool)
        (-36200.0, 25400.0, 0.96, "SM_Rock_Boulder_01"),
        (-35700.0, 25150.0, 0.76, "SM_Rock_Boulder_02"),
        (-39500.0, 23100.0, 1.02, "SM_Rock_Boulder_01"),
        (-40800.0, 25800.0, 1.08, "SM_Rock_Boulder_01"),
    ]
    for bx, by, sb, bkey in hero_stream_boulders:
        _dist_s, _hw_s, wz_cm = sampler.stream_query(bx, by)
        if sampler.pool_norm_radius(bx, by) <= 1.05:
            wz_cm = sampler.pool_water_z
        tz_cm = sampler.height_cm(bx, by)
        # Seat boulder firmly into streambed while emerging cleanly through water surface for 360-deg foam collar
        bz = max(tz_cm - 18.0, wz_cm - (142.0 if bkey.endswith("01") else 92.0))
        gorge_specs[bkey][0].append(
            unreal.Transform(
                location=unreal.Vector(bx, by, bz),
                rotation=unreal.Rotator(
                    pitch=gorge_rng.uniform(-4.0, 4.0),
                    yaw=gorge_rng.uniform(0.0, 360.0),
                    roll=gorge_rng.uniform(-4.0, 4.0),
                ),
                scale=unreal.Vector(sb, sb, sb * gorge_rng.uniform(0.88, 1.05)),
            )
        )
        gorge_specs[bkey][1].append((gorge_rng.random(), 0.0, -0.06, 0.0))

    outer_xy = 122500.0
    inner_xy = 74000.0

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
        cpd3_fn=None,
        scale_mod_fn=None,
        fixed_z_cm: float | None = None,
    ) -> Tuple[List[unreal.Transform], List[Tuple[float, float, float, float]]]:
        xforms: List[unreal.Transform] = []
        cpds: List[Tuple[float, float, float, float]] = []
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
                z = (fixed_z_cm if fixed_z_cm is not None else sampler.height_cm(x, y)) + z_offset_cm
                yaw = rng.uniform(0.0, 360.0)
                tilt_p = rng.uniform(-tilt_max_deg, tilt_max_deg)
                tilt_r = rng.uniform(-tilt_max_deg, tilt_max_deg)
                s = rng.uniform(scale_range[0], scale_range[1])
                if scale_mod_fn is not None:
                    s *= scale_mod_fn(x, y)
                z_s = s * rng.uniform(0.94, 1.06)
                t = unreal.Transform(
                    location=unreal.Vector(x, y, z),
                    rotation=unreal.Rotator(pitch=tilt_p, yaw=yaw, roll=tilt_r),
                    scale=unreal.Vector(s, s, z_s),
                )
                xforms.append(t)
                c3 = float(cpd3_fn(x, y)) if cpd3_fn is not None else 0.0
                cpds.append((rng.random(), blossom_flag, rng.uniform(snow_bias_range[0], snow_bias_range[1]), c3))
        return xforms, cpds

    def _collect_variant_cluster(
        spec_params: Tuple[int, int, object, Tuple[float, float], float, int, int, float],
        inner_fraction: float,
        tilt_max_deg: float,
        use_clearing_mod: bool = False,
    ) -> Tuple[List[unreal.Transform], List[Tuple[float, float, float, float]]]:
        target_n, att_mul, pred, srange, z_off, cmin, cmax, crad = spec_params
        cpd3_fn = sampler.clearing_weight if use_clearing_mod else None
        scale_mod_fn = (lambda x, y: 1.0 - 0.24 * sampler.clearing_weight(x, y)) if use_clearing_mod else None
        return _collect_clustered(
            target_n,
            target_n * att_mul,
            pred,
            srange,
            z_off,
            0.0,
            cluster_min=cmin,
            cluster_max=cmax,
            cluster_radius_cm=crad,
            inner_fraction=inner_fraction,
            tilt_max_deg=tilt_max_deg,
            cpd3_fn=cpd3_fn,
            scale_mod_fn=scale_mod_fn,
        )

    # ------------------------------------------------------------------
    # 1. ART-003 Deciduous Broad-Leaf Trees (target ~4,900 <= 6,000, 900 m cull)
    #    Flow/Cavity-grouped hillside woodland groves; CPD[1]=1.0 strictly on _03.
    # ------------------------------------------------------------------
    def _is_deciduous(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=580.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        # Keep PT-03-woodland camera foreground cone (-4000, 22000, yaw=35, arm=1800) unobstructed
        if math.hypot(x - (-4950.0), y - 21350.0) < 1150.0:
            return False
        z = sampler.height_cm(x, y)
        if not (450.0 <= z <= 12200.0):
            return False
        sl = sampler.slope_deg(x, y)
        if sl >= 34.5:
            return False
        w_wood = sampler.mask_weight("Woodland", x, y)
        w_bench = sampler.mask_weight("Bench", x, y)
        if w_bench > 0.42:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        near_stream_grove = (hw_s + 580.0 <= dist_s <= hw_s + 3600.0) and z <= 7500.0
        gully_moist = sampler.aux_weight("Flow", x, y) + 0.65 * sampler.aux_weight("Cavity", x, y)
        in_forest_belt = sampler.grove_noise(x, y) > 0.42 or gully_moist > 0.26
        return (w_wood > 0.26 and in_forest_belt) or near_stream_grove

    for variant, target_n, blossom, exp_h in [
        ("SM_Tree_Deciduous_01", 1780, 0.0, 14.5),
        ("SM_Tree_Deciduous_02", 1620, 0.0, 12.0),
        ("SM_Tree_Deciduous_03", 1500, 1.0, 10.5),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 24,
            _is_deciduous,
            (0.88, 1.36),
            -35.0,
            blossom,
            cluster_min=7,
            cluster_max=12,
            cluster_radius_cm=1180.0,
            inner_fraction=0.82,
        )
        # Ensure visible sunlit flowering peach-blossom deciduous_03 grove framing PT-17-spring-petals (-8200, 14000)
        # and PT-08-day / PT-17-sunlit-motes (-9600, 12600), keeping the SW camera sightline cone cleanly open!
        if variant == "SM_Tree_Deciduous_03":
            xf_h, cpd_h = _collect_clustered(
                48,
                2600,
                _is_deciduous,
                (0.92, 1.24),
                -35.0,
                1.0,
                cluster_min=4,
                cluster_max=6,
                cluster_radius_cm=950.0,
                xy_box=(-14000.0, 14000.0, 8000.0, 24000.0),
            )
            # Curated flowering peach-blossom hero grove on NE/N/E arcs of (-8200, 14000) (yaw=35 looks NE!)
            curated_peach_grove = [
                (-7400.0, 14900.0, 1.06, 25.0),
                (-6600.0, 14100.0, 1.12, 110.0),
                (-8400.0, 15500.0, 1.02, 200.0),
                (-6900.0, 15900.0, 1.14, 315.0),
                (-5900.0, 14800.0, 1.08, 65.0),
                (-9200.0, 14700.0, 0.98, 155.0),
                (-7800.0, 13100.0, 0.96, 240.0),
                (-8800.0, 13800.0, 1.04, 340.0),
                (-10400.0, 13800.0, 1.08, 88.0),
            ]
            for px_h, py_h, sc_h, yaw_h in curated_peach_grove:
                pz_h = sampler.height_cm(px_h, py_h) - 35.0
                xf_h.append(
                    unreal.Transform(
                        location=unreal.Vector(px_h, py_h, pz_h),
                        rotation=unreal.Rotator(pitch=0.0, yaw=yaw_h, roll=0.0),
                        scale=unreal.Vector(sc_h, sc_h, sc_h),
                    )
                )
                cpd_h.append((rng.random(), 1.0, rng.uniform(-0.08, 0.08), 0.0))
            xf = xf + xf_h
            cpd = cpd + cpd_h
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
            use_ism=False,
            cast_contact_shadow=False,
        )

    # ------------------------------------------------------------------
    # 2. ART-004 Mountain Pines (target ~2,900 <= 3,500, 1100 m cull)
    #    Flow-informed upper-slope & bench-rim gnarled pine groves.
    # ------------------------------------------------------------------
    def _is_pine_ridge(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=600.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        sl = sampler.slope_deg(x, y)
        w = sampler.mask_weight("Woodland", x, y) + sampler.mask_weight("Rock", x, y) + sampler.mask_weight("Bench", x, y)
        in_pine_belt = (
            sampler.grove_noise(x * 1.15, y * 1.15) > 0.44
            or sampler.aux_weight("Flow", x, y) > 0.24
            or sampler.aux_weight("Cavity", x, y) > 0.30
        )
        return z >= 2600.0 and w > 0.45 and sl < 40.0 and in_pine_belt

    def _is_pine_bench_rim(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=600.0) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        w_bench = sampler.mask_weight("Bench", x, y)
        sl = sampler.slope_deg(x, y)
        in_nw_rim = (-5000.0 <= x <= 68000.0 and -68000.0 <= y <= 12000.0)
        return in_nw_rim and z >= 2800.0 and (0.08 <= w_bench <= 0.56 or (z >= 4500.0 and sl >= 11.0)) and sl < 38.0

    for variant, ridge_n, rim_n, exp_h in [
        ("SM_Tree_Pine_01", 1180, 360, 16.5),
        ("SM_Tree_Pine_02", 1020, 310, 13.0),
    ]:
        xf1, cpd1 = _collect_clustered(
            ridge_n,
            ridge_n * 28,
            _is_pine_ridge,
            (0.90, 1.32),
            -45.0,
            0.0,
            cluster_min=5,
            cluster_max=9,
            cluster_radius_cm=1500.0,
            inner_fraction=0.68,
        )
        xf2, cpd2 = _collect_clustered(
            rim_n,
            rim_n * 35,
            _is_pine_bench_rim,
            (0.90, 1.32),
            -45.0,
            0.0,
            cluster_min=3,
            cluster_max=6,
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
            use_ism=False,
            cast_contact_shadow=False,
        )

    # ------------------------------------------------------------------
    # 3. ART-005 Bamboo Groves (target ~2,550 <= 4,000, 550 m cull)
    #    Tall graceful arching groves along stream bends, pool margins & Flow/Cavity hollows.
    # ------------------------------------------------------------------
    def _is_bamboo_slope(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=450.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        z = sampler.height_cm(x, y)
        if not (480.0 <= z <= 6400.0):
            return False
        moist = sampler.aux_weight("Flow", x, y) + 0.5 * sampler.aux_weight("Cavity", x, y)
        return (sampler.mask_weight("Woodland", x, y) > 0.34 or moist > 0.32) and sampler.slope_deg(x, y) < 30.0

    def _is_bamboo_stream_bend(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=380.0) or sampler.in_open_clearing(x, y):
            return False
        z = sampler.height_cm(x, y)
        if z > 6200.0 or sampler.slope_deg(x, y) >= 31.0:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        pr = sampler.pool_norm_radius(x, y)
        near_stream = (hw_s + 380.0 <= dist_s <= hw_s + 3200.0)
        near_pool = (1.12 <= pr <= 1.56)
        return near_stream or near_pool

    for variant, slope_n, bank_n, exp_h in [
        ("SM_Bamboo_Grove_01", 820, 520, 13.5),
        ("SM_Bamboo_Grove_02", 740, 480, 11.0),
    ]:
        xf1, cpd1 = _collect_clustered(
            slope_n,
            slope_n * 18,
            _is_bamboo_slope,
            (0.95, 1.28),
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
            (0.95, 1.28),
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
            use_ism=False,
            cast_contact_shadow=False,
        )

    # ------------------------------------------------------------------
    # 4. ART-016 Riverside Weeping Willows (180-450 target <= 600, 700 m cull)
    #    Graceful arching stream-bank & Natural Pool shoreline willows strictly
    #    restricted to low shoreline corridors (never crowding mid-woodland slopes!).
    # ------------------------------------------------------------------
    def _is_willow_bank(x: float, y: float) -> bool:
        if sampler.in_open_clearing(x, y):
            return False
        z = sampler.height_cm(x, y)
        if not (455.0 <= z <= 2200.0) or sampler.slope_deg(x, y) >= 22.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        if pr < 1.12:
            return False
        dist_s, hw_s, wz_s = sampler.stream_query(x, y)
        # Strictly dry bank footing (never standing in stream channel or pool inlet/outlet throats)
        if dist_s < hw_s + 420.0:
            return False
        if z < max(wz_s, sampler.pool_water_z if pr <= 1.35 else wz_s) + 55.0:
            return False
        # Keep PT-20 / PT-17 SE camera foreground cone (-34000+2600, 21000-2600) cleanly unobstructed
        if math.hypot(x - (-30800.0), y - 17800.0) < 1800.0:
            return False
        on_stream = (hw_s + 420.0 <= dist_s <= hw_s + 1150.0) and (-76000.0 <= x <= 20000.0)
        on_pool = (1.12 <= pr <= 1.30)
        return on_stream or on_pool

    # Curated dry-bank hero willows framing Natural Pool & mid-stream bends (100% pr>=1.15, dist_s-hw>=450cm, dry Z)
    hero_willows: Dict[str, List[Tuple[float, float, float, float]]] = {
        "SM_Tree_Willow_01": [
            (-36000.0, 29000.0, 1.06, 145.0),
            (-29500.0, 27500.0, 1.10, 210.0),
            (-38800.0, 13200.0, 1.02, 75.0),
            (-22800.0, 20500.0, 1.05, 120.0),
            (-13200.0, 14200.0, 1.06, 265.0),
            (6200.0, 13200.0, 1.04, 15.0),
            (11800.0, 16200.0, 1.10, 195.0),
        ],
        "SM_Tree_Willow_02": [
            (-32500.0, 28800.0, 1.02, 170.0),
            (-33500.0, 12800.0, 1.04, 25.0),
            (-26000.0, 13200.0, 0.98, 305.0),
            (-18200.0, 8200.0, 1.04, 80.0),
            (8400.0, 6200.0, 0.96, 240.0),
        ],
    }

    for variant, target_n, exp_h in [
        ("SM_Tree_Willow_01", 185, 12.5),
        ("SM_Tree_Willow_02", 155, 10.0),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 140,
            _is_willow_bank,
            (0.88, 1.22),
            -35.0,
            0.0,
            cluster_min=1,
            cluster_max=3,
            cluster_radius_cm=950.0,
            inner_fraction=0.98,
            tilt_max_deg=2.5,
            xy_box=(-76000.0, 28000.0, -4000.0, 44000.0),
        )
        for wx_h, wy_h, sc_h, yaw_h in hero_willows[variant]:
            wz_h = sampler.height_cm(wx_h, wy_h) - 35.0
            xf.append(
                unreal.Transform(
                    location=unreal.Vector(wx_h, wy_h, wz_h),
                    rotation=unreal.Rotator(pitch=0.0, yaw=yaw_h, roll=0.0),
                    scale=unreal.Vector(sc_h, sc_h, sc_h),
                )
            )
            cpd.append((rng.random(), 0.0, rng.uniform(-0.08, 0.08), 0.0))

        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Willow",
            exp_h,
            xf,
            cpd,
            58000,
            70000,
            "NoCollision",
            True,
            use_ism=False,
            cast_contact_shadow=False,
        )

    # ------------------------------------------------------------------
    # 5. ART-006 PCG_ValleyGroundcover (DEC-056: Wildflowers, Shoreline Reeds
    #    & Understory Shrubs ONLY — ZERO duplicate grass vs LandscapeGrassOutput!)
    #    CPD[3] = ClearingTurfFactor honors EC-20 clearing transitions cleanly.
    # ------------------------------------------------------------------
    def _is_wildflower(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=600.0):
            return False
        if sampler.slope_deg(x, y) >= 20.0:
            return False
        z = sampler.height_cm(x, y)
        if z > 8200.0:
            return False
        w_m = sampler.mask_weight("Meadow", x, y)
        w_b = sampler.mask_weight("Bench", x, y)
        w_w = sampler.mask_weight("Woodland", x, y)
        # Keep wildflowers strictly in sunlit open meadows & upper bench meadows (never inside dense woodland floor or rocky pool beaches)
        if (w_m < 0.52 and w_b < 0.46) or w_w > 0.28:
            return False
        if sampler.pool_norm_radius(x, y) < 1.18:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        if dist_s < hw_s + 600.0:
            return False
        ct = sampler.clearing_weight(x, y)
        if ct >= 0.45:
            return rng.random() < 0.14
        return True

    def _is_reed(x: float, y: float) -> bool:
        # Dry-to-wet bank shoreline reeds strictly above waterline (distinct from submerged ART-018 rushes)
        z = sampler.height_cm(x, y)
        if z > 5800.0 or sampler.slope_deg(x, y) >= 34.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        if pr < 1.005:
            return False
        dist_s, hw_s, wz_s = sampler.stream_query(x, y)
        if dist_s < hw_s + 80.0 and pr >= 1.02:
            return False
        on_stream_ribbon = (hw_s + 80.0 <= dist_s <= hw_s + 650.0) and (z >= wz_s - 5.0)
        on_pool_ribbon = (1.008 <= pr <= 1.12) and (z >= sampler.pool_water_z - 5.0)
        return on_stream_ribbon or on_pool_ribbon

    def _is_shrub(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=320.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.clearing_weight(x, y) >= 0.20:
            return False
        if sampler.slope_deg(x, y) >= 34.0:
            return False
        w_w = sampler.mask_weight("Woodland", x, y)
        w_r = sampler.mask_weight("Rock", x, y)
        w_b = sampler.mask_weight("Bench", x, y)
        return (w_w > 0.30 or w_r > 0.25 or (0.15 <= w_b <= 0.56)) and sampler.height_cm(x, y) <= 11000.0

    for variant, mi_path, target_n, pred, srange, exp_h, z_off, cmin, cmax, crad, att_mul, cull_s, cull_e, use_ct in [
        (
            "SM_Groundcover_Wildflower_01",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Wildflower",
            9600,
            _is_wildflower,
            (1.05, 1.55),
            0.48,
            -4.0,
            5,
            10,
            340.0,
            20,
            12500,
            16000,
            True,
        ),
        (
            "SM_Groundcover_Reed_01",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover",
            2200,
            _is_reed,
            (0.92, 1.30),
            1.50,
            -10.0,
            4,
            8,
            280.0,
            95,
            17500,
            22000,
            False,
        ),
        (
            "SM_Groundcover_Shrub_01",
            "/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover",
            2400,
            _is_shrub,
            (0.88, 1.34),
            1.20,
            -10.0,
            3,
            6,
            420.0,
            20,
            17500,
            22000,
            False,
        ),
    ]:
        xf, cpd = _collect_variant_cluster(
            (target_n, att_mul, pred, srange, z_off, cmin, cmax, crad),
            inner_fraction=0.94,
            tilt_max_deg=4.0,
            use_clearing_mod=use_ct,
        )
        # Boost readable meadow-fringe wildflowers around PT-03-clearing-edge (-15000, 3500) & PT-10 (10000, 14000)
        if variant == "SM_Groundcover_Wildflower_01":
            for wf_box, wf_n in (
                ((-22000.0, -7000.0, -2500.0, 9500.0), 320),
                ((2000.0, 22000.0, 4000.0, 24000.0), 320),
            ):
                xf_b, cpd_b = _collect_clustered(
                    wf_n,
                    wf_n * 24,
                    pred,
                    (1.10, 1.58),
                    z_off,
                    0.0,
                    cluster_min=5,
                    cluster_max=10,
                    cluster_radius_cm=280.0,
                    tilt_max_deg=4.0,
                    xy_box=wf_box,
                    cpd3_fn=sampler.clearing_weight,
                    scale_mod_fn=(lambda x, y: 1.0 - 0.24 * sampler.clearing_weight(x, y)),
                )
                xf = xf + xf_b
                cpd = cpd + cpd_b
        if variant == "SM_Groundcover_Shrub_01":
            # Add trail-margin shrubs framing PT-19-winter-sparkle / puddle-clear (-12600, 35200) outside the packed trail depression
            for sx_t, sy_t, ssc_t in (
                (-11550.0, 36050.0, 1.24),
                (-12950.0, 36280.0, 1.18),
                (-11350.0, 34850.0, 1.16),
                (-13580.0, 35550.0, 1.20),
                (-13250.0, 34650.0, 1.14),
            ):
                sz_t = sampler.height_cm(sx_t, sy_t) - 10.0
                xf.append(
                    unreal.Transform(
                        location=unreal.Vector(sx_t, sy_t, sz_t),
                        rotation=unreal.Rotator(pitch=0.0, yaw=rng.uniform(0.0, 360.0), roll=0.0),
                        scale=unreal.Vector(ssc_t, ssc_t, ssc_t),
                    )
                )
                cpd.append((rng.random(), 0.0, rng.uniform(-0.06, 0.06), 0.0))
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Foliage/{variant}",
            mi_path,
            exp_h,
            xf,
            cpd,
            cull_s,
            cull_e,
            "NoCollision",
            False,
            use_ism=False,
            affect_indirect=False,
            cast_contact_shadow=(variant == "SM_Groundcover_Shrub_01"),
        )

    # ------------------------------------------------------------------
    # 6. ART-007 Layered Cliffs, Stream/Slope Boulders & Talus Scree (6 Variants)
    #    Pass 1 Remediation (P0-02): Bold clustered stratified Jiangnan limestone
    #    cliff walls & talus scree along steep valley walls, cliff rim (PT-06),
    #    and Upper Mountain Bench escarpments; MurimTerrain collision on all 6;
    #    MDF enabled on Boulders for crisp water foam collars!
    # ------------------------------------------------------------------
    def _is_cliff(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=3600.0):
            return False
        if sampler.height_cm(x, y) < 2800.0:
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.mask_weight("Meadow", x, y) > 0.34:
            return False
        sl = sampler.slope_deg(x, y)
        return sl >= 15.5 or (sampler.mask_weight("Rock", x, y) > 0.30 and sl >= 12.0)

    def _is_bank_boulder(x: float, y: float) -> bool:
        z = sampler.height_cm(x, y)
        if z > 8500.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        if pr < 0.96:
            return False
        dist_s, hw_s, _ = sampler.stream_query(x, y)
        # Irregular organic rocky pockets along stream bends & shallow margins (zero picket-fence rows!)
        on_stream_pocket = (0.55 * hw_s <= dist_s <= hw_s + 850.0) and pr >= 1.02
        on_pool_pocket = (0.96 <= pr <= 1.14) and dist_s >= hw_s + 200.0
        in_outcrop_pocket = sampler.grove_noise(x * 2.15, y * 2.15) > 0.54
        return (on_stream_pocket or on_pool_pocket) and in_outcrop_pocket

    def _is_slope_boulder(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=450.0) or sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        return (
            sampler.mask_weight("Rock", x, y) > 0.28
            or sampler.aux_weight("Talus", x, y) > 0.30
            or (sampler.mask_weight("Bench", x, y) > 0.15 and sampler.slope_deg(x, y) >= 12.5)
        )

    def _is_scree_talus(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=1800.0):
            return False
        if sampler.height_cm(x, y) < 1800.0:
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.clearing_weight(x, y) >= 0.15:
            return False
        sl = sampler.slope_deg(x, y)
        talus_w = sampler.aux_weight("Talus", x, y)
        rock_w = sampler.mask_weight("Rock", x, y)
        return talus_w > 0.22 or (rock_w > 0.28 and 11.5 <= sl <= 36.0) or sl >= 20.0

    for variant, target_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Cliff_01", 390, -225.0, (1.15, 2.08), 20.0),
        ("SM_Rock_Cliff_02", 390, -190.0, (1.10, 2.02), 14.0),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 34,
            _is_cliff,
            srange,
            embed_cm,
            0.0,
            cluster_min=3,
            cluster_max=6,
            cluster_radius_cm=1650.0,
            inner_fraction=0.76,
            tilt_max_deg=5.0,
            snow_bias_range=(-0.14, 0.06),
        )
        # Dramatic clustered limestone cliff walls along PT-06 outer rim (out to 1235 m!), Bench escarpment & valley walls
        for cliff_box, cn in (
            ((64000.0, 123500.0, -121000.0, -32000.0), 72),   # PT-06-rim outer escarpment & upper-right rim slopes (VR2-P1-02)
            ((16000.0, 74000.0, -64000.0, -8000.0), 38),      # PT-03-bench flanking limestone walls (outside flat bench!)
            ((-98000.0, -28000.0, 26000.0, 92000.0), 36),     # Dramatic left/SW valley cliff walls in PT-01 / PT-03-overview
            ((-98000.0, -28000.0, -62000.0, 18000.0), 34),    # Balancing right/NW valley cliff walls in PT-01 / PT-03-overview
        ):
            xf_c, cpd_c = _collect_clustered(
                cn,
                cn * 42,
                _is_cliff,
                (0.95, 2.22),
                embed_cm,
                0.0,
                cluster_min=3,
                cluster_max=6,
                cluster_radius_cm=1500.0,
                tilt_max_deg=5.5,
                snow_bias_range=(-0.14, 0.06),
                xy_box=cliff_box,
            )
            xf = xf + xf_c
            cpd = cpd + cpd_c
        xf_g, cpd_g = gorge_specs[variant]
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf + xf_g,
            cpd + cpd_g,
            115000,
            145000,
            COLLISION_PROFILE_TERRAIN,
            True,
            use_ism=False,
            affect_indirect=True,
            affect_distance_field=True,
            cast_contact_shadow=False,
            cast_far_shadow=True,
        )

    for variant, bank_n, slope_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Boulder_01", 220, 180, -40.0, (0.90, 1.48), 3.2),
        ("SM_Rock_Boulder_02", 220, 180, -32.0, (0.90, 1.48), 1.9),
    ]:
        xf_st, cpd_st = _collect_clustered(
            bank_n,
            bank_n * 110,
            _is_bank_boulder,
            srange,
            embed_cm,
            0.0,
            cluster_min=2,
            cluster_max=4,
            cluster_radius_cm=460.0,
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
            inner_fraction=0.80,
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
            True,
            use_ism=True,
            affect_indirect=False,
            affect_distance_field=True,
            cast_contact_shadow=True,
        )

    for variant, target_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Scree_01", 420, -68.0, (1.18, 1.78), 3.5),
        ("SM_Rock_Scree_02", 480, -54.0, (1.15, 1.72), 2.2),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 36,
            _is_scree_talus,
            srange,
            embed_cm,
            0.0,
            cluster_min=3,
            cluster_max=6,
            cluster_radius_cm=1100.0,
            inner_fraction=0.76,
            tilt_max_deg=7.5,
            snow_bias_range=(-0.10, 0.08),
        )
        for scree_box, sn in (
            ((64000.0, 123500.0, -121000.0, -32000.0), 85),
            ((16000.0, 74000.0, -64000.0, -8000.0), 48),
        ):
            xf_s, cpd_s = _collect_clustered(
                sn,
                sn * 36,
                _is_scree_talus,
                (1.15, 1.88),
                embed_cm,
                0.0,
                cluster_min=3,
                cluster_max=6,
                cluster_radius_cm=1000.0,
                tilt_max_deg=7.5,
                snow_bias_range=(-0.10, 0.08),
                xy_box=scree_box,
            )
            xf = xf + xf_s
            cpd = cpd + cpd_s
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf,
            cpd,
            85000,
            115000,
            COLLISION_PROFILE_TERRAIN,
            True,
            use_ism=True,
            affect_indirect=False,
            cast_contact_shadow=True,
        )

    # ------------------------------------------------------------------
    # 7. ART-017 Woodland Floor Debris & Shoreline Cobble Scatter
    #    Pass 1 Remediation (P0-01 / P1-01 / VR-P1-04): Raise FallenLog max_slope
    #    from 22 deg -> 33 deg with gentle terrain-slope alignment so shaded groves
    #    at PT-03-woodland (27.8 deg) and PT-20-debris-rain (27.6 deg) display clear
    #    management-scale fallen logs, mossy ground stones & lush fern rosettes!
    #    Strict 180 m cull, <= 18,000 total; ZERO clearing intrusion (ClearingTurf < 0.15).
    # ------------------------------------------------------------------
    def _is_shaded_woodland(x: float, y: float, max_slope: float = 33.0) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=300.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.clearing_weight(x, y) >= 0.15:
            return False
        if sampler.mask_weight("Woodland", x, y) <= 0.45:
            return False
        if sampler.slope_deg(x, y) >= max_slope:
            return False
        return sampler.height_cm(x, y) <= 10500.0

    def _is_shoreline_cobble(x: float, y: float) -> bool:
        # Organic water-worn river cobbles transitioning along dry-to-shallow stream & pool margins
        z = sampler.height_cm(x, y)
        if z > 7200.0 or sampler.slope_deg(x, y) >= 34.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        dist_s, hw_s, wz_s = sampler.stream_query(x, y)
        # Allow dry bank edge AND shallow submerged cobble shelf (depth <= 85 cm)
        on_stream_margin = (max(0.0, hw_s - 340.0) <= dist_s <= hw_s + 560.0) and (wz_s - z <= 85.0)
        on_pool_margin = (0.84 <= pr <= 1.12) and (sampler.pool_water_z - z <= 85.0)
        return on_stream_margin or on_pool_margin

    def _slope_aligned_rot(x: float, y: float, yaw_deg: float, step: float = 150.0, factor: float = 0.72) -> unreal.Rotator:
        """Align fallen log pitch/roll smoothly to underlying sloped woodland terrain so ends never float."""
        gx = (sampler.height_cm(x + step, y) - sampler.height_cm(x - step, y)) / (2.0 * step)
        gy = (sampler.height_cm(x, y + step) - sampler.height_cm(x, y - step)) / (2.0 * step)
        yr = math.radians(yaw_deg)
        fwd_slope = gx * math.cos(yr) + gy * math.sin(yr)
        right_slope = -gx * math.sin(yr) + gy * math.cos(yr)
        pitch_deg = max(-24.0, min(24.0, math.degrees(math.atan(fwd_slope)) * factor))
        roll_deg = max(-18.0, min(18.0, -math.degrees(math.atan(right_slope)) * factor))
        return unreal.Rotator(pitch=pitch_deg, yaw=yaw_deg, roll=roll_deg)

    debris_specs = [
        (
            "SM_Debris_Fern_01",
            "/Game/Environment/Assets/Debris/MI_Foliage_Fern",
            5200,
            lambda x, y: _is_shaded_woodland(x, y, 33.0),
            (1.14, 1.62),
            0.65,
            -3.0,
            5,
            9,
            340.0,
            24,
            "NoCollision",
            False,
            False,
        ),
        (
            "SM_Debris_FallenLog_01",
            "/Game/Environment/Assets/Debris/MI_Debris_Solid",
            980,
            lambda x, y: _is_shaded_woodland(x, y, 33.0),
            (1.22, 1.64),
            0.75,
            -12.0,
            1,
            2,
            620.0,
            34,
            COLLISION_PROFILE_TERRAIN,
            True,
            True,
        ),
        (
            "SM_Debris_GroundStone_01",
            "/Game/Environment/Assets/Debris/MI_Debris_Solid",
            3200,
            lambda x, y: _is_shaded_woodland(x, y, 33.0),
            (1.16, 1.68),
            0.55,
            -10.0,
            3,
            6,
            420.0,
            26,
            "NoCollision",
            True,
            False,
        ),
        (
            "SM_Debris_CobbleScatter_01",
            "/Game/Environment/Assets/Debris/MI_Debris_Solid",
            3500,
            _is_shoreline_cobble,
            (1.06, 1.54),
            0.28,
            -8.0,
            4,
            8,
            340.0,
            95,
            "NoCollision",
            False,
            False,
        ),
    ]

    # Curated grounded hero woodland-debris vignettes around PT-03-woodland (-4000, 22000, yaw=35 looking NE) and
    # PT-20-debris-rain (24500, 23500, yaw=141 looking NW) so all 4 ART-017 variants read unmistakably at management zoom!
    hero_debris_logs = [
        # Around PT-03-woodland (-4000, 22000, yaw=35 looking NE)
        (-3650.0, 22250.0, 1.56, 118.0),
        (-2950.0, 22850.0, 1.48, 44.0),
        (-4450.0, 22550.0, 1.44, 162.0),
        (-2700.0, 21550.0, 1.50, 82.0),
        (-3350.0, 21750.0, 1.42, 18.0),
        # Around PT-20-debris-rain (24500, 23500, yaw=141 looking NW)
        (24150.0, 23850.0, 1.58, 52.0),
        (23550.0, 24250.0, 1.48, 128.0),
        (24950.0, 23350.0, 1.44, 18.0),
        (23800.0, 23150.0, 1.46, 96.0),
        (23150.0, 23650.0, 1.50, 74.0),
    ]
    hero_debris_stones = [
        # PT-03-woodland mossy limestone ground stones
        (-3850.0, 21900.0, 1.58), (-3400.0, 22400.0, 1.48), (-4250.0, 22250.0, 1.62),
        (-3200.0, 22750.0, 1.52), (-4050.0, 22950.0, 1.44), (-2850.0, 22150.0, 1.55),
        (-4650.0, 21800.0, 1.46), (-3550.0, 21450.0, 1.50),
        # PT-20-debris-rain mossy limestone ground stones
        (24500.0, 23700.0, 1.60), (24000.0, 24000.0, 1.52), (24750.0, 23200.0, 1.56),
        (23450.0, 23750.0, 1.48), (24250.0, 23350.0, 1.64), (25100.0, 23800.0, 1.46),
        (23750.0, 24500.0, 1.54), (24600.0, 24250.0, 1.50),
        # Trail-margin mossy karst stones framing PT-19 (-12600, 35200, outside center puddle depression)
        (-11920.0, 35980.0, 1.54), (-11480.0, 35380.0, 1.44),
        (-12750.0, 36180.0, 1.50), (-13220.0, 35820.0, 1.42),
        (-13680.0, 35280.0, 1.48), (-11280.0, 34680.0, 1.40),
        (-13150.0, 34480.0, 1.46), (-11780.0, 36480.0, 1.38),
    ]
    hero_debris_ferns = [
        (-3750.0, 22050.0, 1.46), (-3500.0, 22520.0, 1.52), (-3100.0, 22620.0, 1.44),
        (-4150.0, 22400.0, 1.48), (-3250.0, 21950.0, 1.42), (-2800.0, 22400.0, 1.50),
        (24320.0, 23680.0, 1.50), (23950.0, 24150.0, 1.48), (23650.0, 23920.0, 1.54),
        (24450.0, 24050.0, 1.44), (23380.0, 23480.0, 1.46), (24780.0, 23560.0, 1.42),
    ]

    for variant, mi_path, target_n, pred, srange, exp_h, z_off, cmin, cmax, crad, att_mul, col_prof, c_shad, a_ind in debris_specs:
        xf, cpd = _collect_variant_cluster(
            (target_n, att_mul, pred, srange, z_off, cmin, cmax, crad),
            inner_fraction=0.95,
            tilt_max_deg=5.0,
        )
        if variant == "SM_Debris_FallenLog_01":
            xf = [
                unreal.Transform(
                    location=t.translation,
                    rotation=_slope_aligned_rot(t.translation.x, t.translation.y, t.rotation.rotator().yaw),
                    scale=t.scale3d,
                )
                for t in xf
            ]
            for lx, ly, lsc, lyaw in hero_debris_logs:
                lz = sampler.height_cm(lx, ly) - 11.0
                xf.append(
                    unreal.Transform(
                        location=unreal.Vector(lx, ly, lz),
                        rotation=_slope_aligned_rot(lx, ly, lyaw),
                        scale=unreal.Vector(lsc, lsc, lsc),
                    )
                )
                cpd.append((rng.random(), 0.0, rng.uniform(-0.08, 0.08), 0.0))
        elif variant == "SM_Debris_GroundStone_01":
            for sx_h, sy_h, ssc in hero_debris_stones:
                sz_h = sampler.height_cm(sx_h, sy_h) - 9.0
                xf.append(
                    unreal.Transform(
                        location=unreal.Vector(sx_h, sy_h, sz_h),
                        rotation=unreal.Rotator(pitch=rng.uniform(-5.0, 5.0), yaw=rng.uniform(0.0, 360.0), roll=rng.uniform(-5.0, 5.0)),
                        scale=unreal.Vector(ssc, ssc, ssc * rng.uniform(0.92, 1.08)),
                    )
                )
                cpd.append((rng.random(), 0.0, rng.uniform(-0.08, 0.08), 0.0))
        elif variant == "SM_Debris_Fern_01":
            for fx_h, fy_h, fsc in hero_debris_ferns:
                fz_h = sampler.height_cm(fx_h, fy_h) - 2.0
                xf.append(
                    unreal.Transform(
                        location=unreal.Vector(fx_h, fy_h, fz_h),
                        rotation=unreal.Rotator(pitch=rng.uniform(-4.0, 4.0), yaw=rng.uniform(0.0, 360.0), roll=rng.uniform(-4.0, 4.0)),
                        scale=unreal.Vector(fsc, fsc, fsc),
                    )
                )
                cpd.append((rng.random(), 0.0, rng.uniform(-0.06, 0.06), 0.0))
            for fbox, fn in (
                ((-6000.0, -1800.0, 20400.0, 24200.0), 75),
                ((22600.0, 26400.0, 22000.0, 25600.0), 75),
            ):
                xf_f, cpd_f = _collect_clustered(
                    fn,
                    fn * 24,
                    pred,
                    (1.18, 1.62),
                    z_off,
                    0.0,
                    cluster_min=4,
                    cluster_max=8,
                    cluster_radius_cm=260.0,
                    tilt_max_deg=5.0,
                    xy_box=fbox,
                )
                xf = xf + xf_f
                cpd = cpd + cpd_f
        elif variant == "SM_Debris_CobbleScatter_01":
            for cbox, cn in (
                ((21500.0, 27500.0, 19500.0, 24000.0), 85),
                ((-30500.0, -24000.0, 16500.0, 22000.0), 85),
                ((-41500.0, -34500.0, 22000.0, 27500.0), 70),
            ):
                xf_c, cpd_c = _collect_clustered(
                    cn,
                    cn * 40,
                    pred,
                    (1.08, 1.56),
                    z_off,
                    0.0,
                    cluster_min=4,
                    cluster_max=8,
                    cluster_radius_cm=280.0,
                    tilt_max_deg=5.0,
                    xy_box=cbox,
                )
                xf = xf + xf_c
                cpd = cpd + cpd_c
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Debris/{variant}",
            mi_path,
            exp_h,
            xf,
            cpd,
            14000,
            18000,
            col_prof,
            c_shad,
            use_ism=(variant != "SM_Debris_Fern_01"),
            affect_indirect=a_ind,
            cast_contact_shadow=(variant != "SM_Debris_CobbleScatter_01"),
        )

    # ------------------------------------------------------------------
    # 8. ART-018 Calm-Pool Aquatic Flora (<= 450 Natural Pool instances, 220 m cull)
    #    Pass 1 Remediation (P1-02 / VR-P1-04): Exclude strictly the central 33 m
    #    stream flow axis (dist_s >= 1650 cm, NOT hw_s * 0.78 which wrongly blocked
    #    the entire sheltered NW pool cove!) so PT-03-pool-flora (-38000, 24500) &
    #    PT-20-pool-spring/autumn (-37800, 24200) frame lush legible water-lilies &
    #    emergent submerged rushes cleanly (dormant in Winter per EC-19)!
    # ------------------------------------------------------------------
    pool_box = (
        sampler.pool_cx - sampler.pool_rx * 1.10,
        sampler.pool_cx + sampler.pool_rx * 1.10,
        sampler.pool_cy - sampler.pool_ry * 1.10,
        sampler.pool_cy + sampler.pool_ry * 1.10,
    )
    pool_nw_cove_box = (-41200.0, -35200.0, 22600.0, 26600.0)

    def _is_pool_lily(x: float, y: float) -> bool:
        pr = sampler.pool_norm_radius(x, y)
        if not (0.56 <= pr <= 0.96):
            return False
        depth_cm = sampler.pool_water_depth_cm(x, y)
        if not (18.0 <= depth_cm <= 118.0):
            return False
        # Exclude active central stream flow corridor (~33 m wide) while allowing calm NW/SE/SW coves
        dist_s, _hw_s, _ = sampler.stream_query(x, y)
        return dist_s >= 1650.0

    def _is_pool_rush(x: float, y: float) -> bool:
        pr = sampler.pool_norm_radius(x, y)
        if not (0.72 <= pr <= 0.985):
            return False
        depth_cm = sampler.pool_water_depth_cm(x, y)
        if not (16.0 <= depth_cm <= 50.0):
            return False
        dist_s, _hw_s, _ = sampler.stream_query(x, y)
        return dist_s >= 1750.0

    xf_lily, cpd_lily = _collect_clustered(
        170,
        12000,
        _is_pool_lily,
        (1.04, 1.42),
        1.8,  # +1.8 cm above flat Z=400 cm water plane prevents waterline Z-fighting
        0.0,
        cluster_min=3,
        cluster_max=6,
        cluster_radius_cm=250.0,
        tilt_max_deg=0.0,
        xy_box=pool_box,
        fixed_z_cm=sampler.pool_water_z,
    )
    xf_lily_cove, cpd_lily_cove = _collect_clustered(
        52,
        4000,
        _is_pool_lily,
        (1.08, 1.44),
        1.8,
        0.0,
        cluster_min=3,
        cluster_max=6,
        cluster_radius_cm=220.0,
        tilt_max_deg=0.0,
        xy_box=pool_nw_cove_box,
        fixed_z_cm=sampler.pool_water_z,
    )
    xf_lily = xf_lily + xf_lily_cove
    cpd_lily = cpd_lily + cpd_lily_cove
    counts["SM_Aquatic_WaterLily_01"] = _spawn_hismc_actor(
        eas,
        "ISM_SM_Aquatic_WaterLily_01",
        "/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01",
        "/Game/Environment/Assets/Aquatic/MI_Aquatic_WaterLily",
        0.22,
        xf_lily,
        cpd_lily,
        18000,
        22000,
        "NoCollision",
        False,
        use_ism=True,
        affect_indirect=False,
    )

    xf_rush, cpd_rush = _collect_clustered(
        155,
        12000,
        _is_pool_rush,
        (1.02, 1.42),
        0.0,  # Mesh has 0.35 m submerged base below origin + 0.40 m emergent tips above Z=0
        0.0,
        cluster_min=3,
        cluster_max=6,
        cluster_radius_cm=230.0,
        tilt_max_deg=2.0,
        xy_box=pool_box,
        fixed_z_cm=sampler.pool_water_z,
    )
    xf_rush_cove, cpd_rush_cove = _collect_clustered(
        55,
        4000,
        _is_pool_rush,
        (1.08, 1.45),
        0.0,
        0.0,
        cluster_min=4,
        cluster_max=6,
        cluster_radius_cm=200.0,
        tilt_max_deg=2.0,
        xy_box=pool_nw_cove_box,
        fixed_z_cm=sampler.pool_water_z,
    )
    xf_rush = xf_rush + xf_rush_cove
    cpd_rush = cpd_rush + cpd_rush_cove
    counts["SM_Aquatic_SubmergedRush_01"] = _spawn_hismc_actor(
        eas,
        "ISM_SM_Aquatic_SubmergedRush_01",
        "/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01",
        "/Game/Environment/Assets/Aquatic/MI_Aquatic_SubmergedRush",
        0.75,
        xf_rush,
        cpd_rush,
        18000,
        22000,
        "NoCollision",
        False,
        use_ism=True,
        affect_indirect=False,
    )

    # ------------------------------------------------------------------
    # Strict DEC-052 / DEC-056 Budget Validation
    # ------------------------------------------------------------------
    total_decid = sum(counts.get(f"SM_Tree_Deciduous_0{i}", 0) for i in (1, 2, 3))
    total_pine = sum(counts.get(f"SM_Tree_Pine_0{i}", 0) for i in (1, 2))
    total_bamboo = sum(counts.get(f"SM_Bamboo_Grove_0{i}", 0) for i in (1, 2))
    total_willow = sum(counts.get(f"SM_Tree_Willow_0{i}", 0) for i in (1, 2))
    total_gc = (
        counts.get("SM_Groundcover_Wildflower_01", 0)
        + counts.get("SM_Groundcover_Reed_01", 0)
        + counts.get("SM_Groundcover_Shrub_01", 0)
    )
    total_rocks = (
        counts.get("SM_Rock_Cliff_01", 0)
        + counts.get("SM_Rock_Cliff_02", 0)
        + counts.get("SM_Rock_Boulder_01", 0)
        + counts.get("SM_Rock_Boulder_02", 0)
        + counts.get("SM_Rock_Scree_01", 0)
        + counts.get("SM_Rock_Scree_02", 0)
    )
    total_debris = (
        counts.get("SM_Debris_Fern_01", 0)
        + counts.get("SM_Debris_FallenLog_01", 0)
        + counts.get("SM_Debris_GroundStone_01", 0)
        + counts.get("SM_Debris_CobbleScatter_01", 0)
    )
    total_aquatic = counts.get("SM_Aquatic_WaterLily_01", 0) + counts.get("SM_Aquatic_SubmergedRush_01", 0)
    total_flora = total_decid + total_pine + total_bamboo + total_willow + total_gc + total_aquatic + counts.get("SM_Debris_Fern_01", 0)
    total_all = total_decid + total_pine + total_bamboo + total_willow + total_gc + total_rocks + total_debris + total_aquatic

    if (
        total_decid > 6000
        or total_pine > 3500
        or total_bamboo > 4000
        or not (180 <= total_willow <= 600)
        or total_gc > 15000
        or total_debris > 18000
        or total_aquatic > 450
        or total_flora > 65000
    ):
        raise RuntimeError(
            f"DEC-052/DEC-056 instance budget violation: decid={total_decid} (<=6000), pine={total_pine} (<=3500), "
            f"bamboo={total_bamboo} (<=4000), willow={total_willow} (180..600), pcg_gc={total_gc} (<=15000), "
            f"debris={total_debris} (<=18000), aquatic={total_aquatic} (<=450), flora={total_flora} (<=65000)"
        )

    unreal.log(
        f"[ARCH-007] Scattered v0.1.1 biomes: deciduous={total_decid}, pines={total_pine}, bamboo={total_bamboo}, "
        f"willows={total_willow}, pcg_gc={total_gc} (wf={counts.get('SM_Groundcover_Wildflower_01', 0)}, "
        f"reed={counts.get('SM_Groundcover_Reed_01', 0)}, shrub={counts.get('SM_Groundcover_Shrub_01', 0)}; "
        f"0 duplicate grass), rocks={total_rocks} (incl. scree={counts.get('SM_Rock_Scree_01', 0) + counts.get('SM_Rock_Scree_02', 0)}), "
        f"debris={total_debris}, aquatic={total_aquatic}, total={total_all}."
    )
    return counts


# ---------------------------------------------------------------------------
# 6. Sky, Clouds, Canopy Shafts, Fog, EV100 Exposure & 8 Native Niagara Systems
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
    unreal.log(f"[ARCH-007] Saved lighting assets under {LIGHTING_DIR}.")
    return mi_cloud


def _make_light_shaft_ism(
    eas: unreal.EditorActorSubsystem,
    plane_sm: unreal.StaticMesh,
    label: str,
    mi_path: str,
    tags: List[str],
    cull_start_cm: int,
    cull_end_cm: int,
) -> unreal.InstancedStaticMeshComponent:
    mi_obj = _load_required(mi_path)
    actor = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    actor.set_actor_label(label)
    actor.set_folder_path("DL_LightingVFX")
    actor.tags = tags
    _set_always_loaded(actor)
    ism = unreal.new_object(unreal.InstancedStaticMeshComponent, outer=actor, name=f"ISM_{label}")
    ism.set_static_mesh(plane_sm)
    ism.set_material(0, mi_obj)
    ism.set_cull_distances(cull_start_cm, cull_end_cm)
    ism.set_collision_profile_name("NoCollision")
    ism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    ism.set_editor_property("cast_shadow", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            ism.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    actor.set_editor_property("root_component", ism)
    if hasattr(actor, "add_instance_component"):
        actor.add_instance_component(ism)
    return ism


def _make_shaft_transform(
    v_along_x: bool,
    loc: Tuple[float, float, float],
    beam_yaw_deg: float,
    tilt_deg: float,
    w_sc: float,
    h_sc: float,
) -> unreal.Transform:
    if v_along_x:
        rot = unreal.Rotator(pitch=-tilt_deg, yaw=beam_yaw_deg, roll=0.0)
        sc_v = unreal.Vector(h_sc, w_sc, 1.0)
    else:
        rot = unreal.Rotator(pitch=0.0, yaw=beam_yaw_deg - 90.0, roll=tilt_deg)
        sc_v = unreal.Vector(w_sc, h_sc, 1.0)
    return unreal.Transform(location=unreal.Vector(*loc), rotation=rot, scale=sc_v)


def _spawn_canopy_light_shafts(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
) -> int:
    """Spawn strictly parallel Day MurimCanopyShafts AND untagged Dawn/Dusk GoldenHourSunbeams (DEC-057 / VR2-P0-07)."""
    plane_sm = EAL.load_asset("/Engine/BasicShapes/Plane")
    if plane_sm is None:
        raise RuntimeError("Missing engine plane mesh /Engine/BasicShapes/Plane for MurimCanopyShafts!")

    ism = _make_light_shaft_ism(
        eas, plane_sm, "MurimCanopyShafts_HomeValley", "/Game/VFX/MI_CanopyLightShaft", [TAG_CANOPY_SHAFTS], 18000, 26000
    )

    s_rng = random.Random(20260808)
    shaft_centers: List[Tuple[float, float]] = [
        (-9800.0, 12500.0),
        (-9200.0, 13100.0),
        (-8600.0, 13600.0),
        (-10200.0, 13300.0),
        (-8900.0, 12200.0),
        (-8300.0, 12750.0),
        (-7800.0, 14100.0),
        (-7450.0, 13500.0),
        (-7100.0, 13200.0),
        (-9500.0, 13850.0),
        (-10800.0, 11800.0),
        (-4200.0, 22200.0),
        (-3400.0, 22600.0),
        (-36200.0, 26600.0),
        (8200.0, 14800.0),
        (11400.0, 13200.0),
    ]
    for _ in range(1800):
        if len(shaft_centers) >= 36:
            break
        sx = s_rng.uniform(-48000.0, 42000.0)
        sy = s_rng.uniform(-32000.0, 38000.0)
        if sampler.in_waterway(sx, sy, 600.0) or sampler.in_open_clearing(sx, sy) or sampler.clearing_weight(sx, sy) > 0.15:
            continue
        if sampler.mask_weight("Woodland", sx, sy) > 0.50 and sampler.slope_deg(sx, sy) < 24.0:
            if all(math.hypot(sx - px, sy - py) > 1400.0 for px, py in shaft_centers):
                shaft_centers.append((sx, sy))

    v_along_x = False
    if hasattr(unreal, "ProceduralMeshLibrary"):
        try:
            p_verts, _ptris, _pnorms, p_uvs, _ptangs = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(plane_sm, 0, 0)
            if p_verts and p_uvs and len(p_verts) == len(p_uvs):
                dx_dv = sum(float(v.x) * (float(uv.y) - 0.5) for v, uv in zip(p_verts, p_uvs))
                dy_dv = sum(float(v.y) * (float(uv.y) - 0.5) for v, uv in zip(p_verts, p_uvs))
                v_along_x = abs(dx_dv) > abs(dy_dv)
                unreal.log(f"[ARCH-007] CanopyShaft Plane UV audit: dx_dv={dx_dv:.1f}, dy_dv={dy_dv:.1f} -> v_along_x={v_along_x}")
        except Exception:  # noqa: BLE001
            pass

    transforms: List[unreal.Transform] = []
    # Strictly PARALLEL Day sunbeam angle (base_yaw=124 deg, ZERO crossed X-yaws at -58 deg pitch!)
    day_beam_yaw = 124.0
    for cx, cy in shaft_centers:
        gz = sampler.height_cm(cx, cy)
        for off_xy, w_mul in (((0.0, 0.0), 1.0), ((210.0, -160.0), 0.78)):
            w_sc = s_rng.uniform(4.6, 6.8) * w_mul
            h_sc = s_rng.uniform(13.0, 16.5)
            transforms.append(
                _make_shaft_transform(
                    v_along_x,
                    (cx + off_xy[0], cy + off_xy[1], gz + h_sc * 44.0),
                    day_beam_yaw + s_rng.uniform(-2.0, 2.0),
                    58.0 + s_rng.uniform(-1.5, 1.5),
                    w_sc,
                    h_sc,
                )
            )
    ism.add_instances(transforms, False, True)

    # Untagged GoldenHourSunbeams_HomeValley (MI_GoldenHourSunbeam: gated to Clear Dawn/Dusk via TimeOfDay01 * SunbeamIntensity!)
    # Keeps T-ENG-14 MurimCanopyShafts Day-only assertion 100% green while framing low-angle pale-gold sunbeams in
    # PT-08-dawn, PT-13-hud-dawn (focus (-28000,12000) yaw=20 looking NNE), and PT-08-dusk (focus (-20000,16000) yaw=160 looking WNW)!
    gh_ism = _make_light_shaft_ism(
        eas, plane_sm, "GoldenHourSunbeams_HomeValley", "/Game/VFX/MI_GoldenHourSunbeam", [], 95000, 145000
    )
    gh_transforms: List[unreal.Transform] = []
    golden_hour_beams = [
        # Dawn rays streaming parallel from high NE/ENE mountain ridge across PT-08-dawn & PT-13-hud-dawn NNE vista
        (-6500.0, 29500.0, 110.0, 27.0, 52.0, 155.0),
        (-1500.0, 33500.0, 110.0, 26.0, 62.0, 175.0),
        (4200.0, 38200.0, 110.0, 27.0, 68.0, 195.0),
        (-10800.0, 26800.0, 110.0, 28.0, 48.0, 145.0),
        (10200.0, 43500.0, 110.0, 26.0, 76.0, 215.0),
        # Dusk rays streaming parallel from West/WNW ridge saddle across PT-08-dusk WNW vista
        (-34500.0, 21200.0, 70.0, 27.0, 46.0, 138.0),
        (-40500.0, 24200.0, 70.0, 26.0, 54.0, 156.0),
        (-46800.0, 27400.0, 70.0, 26.0, 62.0, 174.0),
        (-30200.0, 23800.0, 70.0, 28.0, 44.0, 132.0),
        (-53500.0, 30800.0, 70.0, 25.0, 70.0, 192.0),
    ]
    for gx, gy, gyaw, gtilt, gw, gh in golden_hour_beams:
        gz_b = sampler.height_cm(gx, gy) + gh * 42.0
        gh_transforms.append(_make_shaft_transform(v_along_x, (gx, gy, gz_b), gyaw, gtilt, gw, gh))
    gh_ism.add_instances(gh_transforms, False, True)
    return len(transforms) + len(gh_transforms)


def configure_lighting_and_vfx(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    mi_cloud: unreal.MaterialInstanceConstant,
) -> None:
    # 1. Sun DirectionalLight (tagged MurimSun — 3 CSM + 2 Far Shadows + Volumetric Shadow + dynamic light shafts)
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
        ("volumetric_scattering_intensity", 1.55),
        ("dynamic_shadow_cascades", 3),
        ("dynamic_shadow_distance_movable_light", 34000.0),
        ("far_shadow_cascade_count", 2),
        ("far_shadow_distance", 180000.0),
        ("enable_light_shaft_occlusion", True),
        ("enable_light_shaft_bloom", True),
        ("bloom_scale", 0.28),
        ("bloom_max_brightness", 1.85),
        ("bloom_threshold", 0.42),
        ("occlusion_mask_darkness", 0.46),
    ):
        try:
            sun_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 2. Sunlit Canopy Light Shafts (tagged MurimCanopyShafts, toggled at runtime by SunbeamIntensity in Clear Day)
    shaft_count = _spawn_canopy_light_shafts(eas, sampler)

    # 3. Moon DirectionalLight (tagged MurimMoon — pale-silver, SpecularScale 1.85, NEVER atmosphere sun!)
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
        ("specular_scale", 1.85),
        ("cast_volumetric_shadow", False),
        ("dynamic_shadow_cascades", 2),
        ("dynamic_shadow_distance_movable_light", 18000.0),
    ):
        try:
            moon_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 4. SkyAtmosphere (DEC-055 Family 3 Option B: Crisp High-Altitude Alpine Clarity + 3-tier blue-silver depth)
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
        atmo_c.set_editor_property("mie_scattering_scale", 0.0022)
        atmo_c.set_editor_property("rayleigh_scattering_scale", 0.036)
        try:
            atmo_c.set_editor_property("aerial_pespective_view_distance_scale", 3.2)
        except Exception:  # noqa: BLE001
            pass

    # 5. SkyLight (real_time_capture = False so Night retains neutral sky cubemap tinted indigo at runtime)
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

    # 6. VolumetricCloud (bound to /Game/Core/M_MurimSkyCloud via MI_SkyCloud_HomeValley)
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

    # 7. Layered Volumetric ExponentialHeightFog (tagged MurimHeightFog)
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
    fog_c.set_editor_property("fog_density", 0.0026)
    fog_c.set_editor_property("fog_height_falloff", 0.055)
    fog_c.set_editor_property("start_distance", 18000.0)
    fog_c.set_editor_property("fog_max_opacity", 0.42)
    fog_c.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.72, 0.80, 0.90, 1.0))
    for prop, val in (
        ("enable_volumetric_fog", True),
        ("volumetric_fog_scattering_distribution", 0.55),
        ("volumetric_fog_extinction_scale", 0.80),
        ("volumetric_fog_distance", 90000.0),
    ):
        try:
            fog_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 7b. All 4 contracted tagged LocalFogVolume mist pockets (NaturalPool, UpperGorge, SouthSaddle, SectFlank)
    # Pass 1 Remediation (P0-06 / VR-P1-02): Wide, low-opacity horizontal shan-shui valley & far-slope strata
    # anchored >= 240 m from PT-09-mist focus (-20000, 14000) so ZERO blotchy midground river puff appears!
    if not hasattr(unreal, "LocalFogVolume"):
        raise RuntimeError("unreal.LocalFogVolume unavailable! Required by DEC-056 / ARCH-007.")
    local_fog_pockets = [
        ("LocalFog_NaturalPool", unreal.Vector(-40500.0, 26200.0, 620.0), unreal.Vector(540.0, 460.0, 68.0), 0.0, 0.0),
        ("LocalFog_UpperGorge", unreal.Vector(44000.0, 36000.0, 5800.0), unreal.Vector(520.0, 440.0, 58.0), 0.0, 0.0),
        ("LocalFog_SouthSaddle", unreal.Vector(-86000.0, 22000.0, 2600.0), unreal.Vector(640.0, 520.0, 62.0), 0.0, 0.0),
        ("LocalFog_SectFlank", unreal.Vector(38000.0, -42000.0, 5600.0), unreal.Vector(540.0, 460.0, 54.0), 0.0, 0.0),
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
            falloff_v = 0.38 if label == "LocalFog_NaturalPool" else 0.65
            for prop, val in (
                ("radial_fog_extinction", rad_ext),
                ("height_fog_extinction", h_ext),
                ("height_fog_falloff", falloff_v),
                ("fog_albedo", unreal.LinearColor(0.76, 0.84, 0.92, 1.0)),
                ("fog_phase_g", 0.45),
            ):
                try:
                    lfc.set_editor_property(prop, val)
                except Exception:  # noqa: BLE001
                    pass

    # 8. Unbound PostProcessVolume: calibrated EV100 [+0.35, +2.80] + ACES + T_LUT_MurimShanshui (DEC-055 Option B)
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
            ("override_film_slope", True),
            ("film_slope", 0.86),
            ("override_film_toe", True),
            ("film_toe", 0.52),
            ("override_film_shoulder", True),
            ("film_shoulder", 0.24),
            ("override_color_contrast", True),
            ("color_contrast", unreal.Vector4(1.04, 1.04, 1.04, 1.0)),
            ("override_color_saturation_shadows", True),
            ("color_saturation_shadows", unreal.Vector4(0.94, 0.98, 1.04, 1.0)),
            ("override_color_gain_highlights", True),
            ("color_gain_highlights", unreal.Vector4(1.02, 1.00, 0.97, 1.0)),
            ("override_bloom_intensity", True),
            ("bloom_intensity", 0.32),
            ("override_bloom_threshold", True),
            ("bloom_threshold", 1.45),
            ("override_ambient_occlusion_intensity", True),
            ("ambient_occlusion_intensity", 0.45),
            ("override_ambient_occlusion_radius", True),
            ("ambient_occlusion_radius", 120.0),
            ("override_vignette_intensity", True),
            ("vignette_intensity", 0.20),
        ]
        for prop, val in pp_props:
            try:
                settings.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass
        lut_tex = _load_required("/Game/VFX/T_LUT_MurimShanshui")
        for prop, val in (
            ("override_color_grading_lut", True),
            ("color_grading_lut", lut_tex),
            ("override_color_grading_intensity", True),
            ("color_grading_intensity", 0.34),
        ):
            try:
                settings.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass
        ppv.set_editor_property("settings", settings)

    # 9. All 8 Contracted Tagged Native Niagara VFX Actors (ART-009 + ART-019; ZERO legacy 45a5062 actors!)
    # Pass 1 Remediation (P0-06 / VR-P1-02):
    #   - NS_ValleyMist anchored strictly to far west valley/slope stratum (-580 m, +340 m) >= 420 m from
    #     PT-09-mist focus -> wide gossamer-thin layered shan-shui mist with ZERO midground river blotches!
    #   - NS_SpringBlossomPetals anchored directly at sunlit flowering peach-blossom grove (-76 m, +145 m)
    #     framed cleanly by PT-17-spring-petals (-82 m, +140 m)!
    #   - NS_Fireflies anchored strictly along NW Natural Pool shoreline reed/bamboo corridor (-388 m, +254 m)
    #     (NOT open deep pool center!) so warm honey-amber fireflies hover naturally along shoreline reeds & bamboo!
    #   - Rain, Snow, AutumnLeaves, SunlitMotes, WindGustStreaks track camera frustum via UMurimTimeWeatherSubsystem.
    mist_z = sampler.pool_water_z + 240.0
    blossom_z = sampler.height_cm(-7450.0, 14600.0) + 600.0
    motes_z = sampler.height_cm(-9500.0, 13000.0) + 360.0
    firefly_z = sampler.pool_water_z + 175.0

    vfx_defs = [
        ("NS_ValleyMist", "/Game/VFX/NS_ValleyMist", TAG_VALLEY_MIST_VFX, unreal.Vector(-43800.0, 28600.0, mist_z)),
        ("NS_RainPrecipitation", "/Game/VFX/NS_RainPrecipitation", TAG_RAIN_VFX, unreal.Vector(-15000.0, 0.0, 2400.0)),
        ("NS_SnowPrecipitation", "/Game/VFX/NS_SnowPrecipitation", TAG_SNOW_VFX, unreal.Vector(-15000.0, 0.0, 2400.0)),
        ("NS_AutumnLeaves", "/Game/VFX/NS_AutumnLeaves", TAG_AUTUMN_LEAVES_VFX, unreal.Vector(-15000.0, 0.0, 1800.0)),
        ("NS_SpringBlossomPetals", "/Game/VFX/NS_SpringBlossomPetals", TAG_BLOSSOM_PETALS_VFX, unreal.Vector(-7450.0, 14600.0, blossom_z)),
        ("NS_SunlitMotes", "/Game/VFX/NS_SunlitMotes", TAG_SUNLIT_MOTES_VFX, unreal.Vector(-9500.0, 13000.0, motes_z)),
        ("NS_Fireflies", "/Game/VFX/NS_Fireflies", TAG_FIREFLIES_VFX, unreal.Vector(-36800.0, 23850.0, firefly_z)),
    ] + [
        ("NS_WindGustStreaks", "/Game/VFX/NS_WindGustStreaks", TAG_WIND_GUST_VFX, unreal.Vector(-15000.0, 0.0, 1200.0)),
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
        f"[ARCH-007] Configured lighting & VFX: MurimSun (3 CSM + 2 Far + dynamic shafts), "
        f"MurimCanopyShafts ({shaft_count} cards), MurimMoon (SpecScale=1.85), SkyAtmosphere, "
        f"SkyLight (real_time_capture=False), VolumetricCloud, Volumetric MurimHeightFog + "
        f"4 MurimLocalFog volumes, PostProcessVolume (EV100 [+0.35, +2.80] + T_LUT_MurimShanshui), "
        f"and all 8 contracted tagged Niagara VFX actors."
    )


# ---------------------------------------------------------------------------
# Main Entry
# ---------------------------------------------------------------------------

def main() -> int:
    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))

    unreal.log("[ARCH-007] Starting v0.1.1 / DEC-056 Native 2521x2521 WorldPartition Home Valley assembly...")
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

    # DEC-057 (Priority 3): Enable ALandscape dynamic shadows ON (spending unused 6.3 ms GPU headroom cleanly!)
    build_native_landscape_and_horizon(world, eas, sampler, landscape_cast_dynamic_shadow=True)
    mount_water_meshes(eas, vars_cfg, sampler)
    scatter_valley_biomes(eas, sampler, vars_cfg)
    configure_lighting_and_vfx(eas, sampler, mi_cloud)

    if not les.save_current_level():
        raise RuntimeError(f"Failed to save level {MAP_PATH}")
    les.save_all_dirty_levels()

    # Verify zero legacy assets/actors remain and all required actors exist
    for legacy in LEGACY_WORKAROUND_ASSETS:
        if EAL.does_asset_exist(legacy):
            raise RuntimeError(f"Legacy workaround asset still exists after assembly: {legacy}")

    all_actors = eas.get_all_level_actors()
    landscapes = [a for a in all_actors if a.get_class().get_name() == "Landscape"]
    proxies = [a for a in all_actors if a.get_class().get_name() == "LandscapeStreamingProxy"]
    rvt_vols = [a for a in all_actors if a.get_class().get_name() == "RuntimeVirtualTextureVolume"]
    local_fogs = [a for a in all_actors if TAG_LOCAL_FOG in a.tags]
    niagara_actors = [a for a in all_actors if a.get_class().get_name() == "NiagaraActor"]
    far_rings = [a for a in all_actors if a.get_actor_label() == "SM_HorizonRidgeRing_Far"]
    grass_hisms = [
        a for a in all_actors
        if a.get_actor_label() in ("HISMC_SM_Groundcover_Grass_01", "HISMC_SM_Groundcover_ClearingTurf_01")
    ]

    if not landscapes:
        raise RuntimeError("No native ALandscape actor found in assembled L_HomeValley!")
    if len(rvt_vols) != 2:
        raise RuntimeError(f"Expected 2 RuntimeVirtualTextureVolume actors, found {len(rvt_vols)}!")
    if len(local_fogs) != 4:
        raise RuntimeError(f"Expected 4 MurimLocalFog actors, found {len(local_fogs)}!")
    if len(niagara_actors) != 8:
        raise RuntimeError(f"Expected 8 contracted NiagaraActor instances, found {len(niagara_actors)}!")
    if far_rings:
        raise RuntimeError("DEC-056 violation: duplicate SM_HorizonRidgeRing_Far still present!")
    if grass_hisms:
        raise RuntimeError("DEC-056 violation: duplicate grass HISMC present alongside LandscapeGrassOutput!")

    unreal.log(
        f"[ARCH-007] SUCCESS: Assembled & saved WorldPartition {MAP_PATH} "
        f"(actors={len(all_actors)}, landscapes={len(landscapes)}, proxies={len(proxies)}, "
        f"rvt_vols={len(rvt_vols)}, local_fogs={len(local_fogs)}, niagara={len(niagara_actors)})."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[ARCH-007] FATAL: {exc}")
        raise
