#!/usr/bin/env python3
"""Headless UE 5.8 Home Valley World Assembly Script (v0.1.2 / ARCH-004 / DEC-058..DEC-060).

Idempotently builds and saves (100% inside ARCH-004 Owns boundaries):
  - WorldPartition OFPA Level /Game/Maps/L_HomeValley
    (Content/Maps/L_HomeValley.umap, Content/__ExternalActors__/Maps/L_HomeValley/,
     Content/__ExternalObjects__/Maps/L_HomeValley/)
  - Native 2521x2521 (1.0 m XY, ZScale=100.0, 20x20 components, 5x5 proxies)
    WorldPartition ALandscape (cast_dynamic_shadow=True per ARCH-004 / PA-02)
    imported via unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(...)
    from Staging/Terrain/T_HomeValley_H16.png and all 5 biome weightmasks
    (Meadow, Bench, Rock, Woodland, Streambed), bound to /Game/Core/M_MurimLandscape
    (LB_HEIGHT_BLEND + triplanar steep slopes + LGT_* WPO disable 8500 cm +
    RVT_HomeValley_{Surface,Height} tile_count=9/8) and MurimTerrain collision.
  - 2 aligned RuntimeVirtualTextureVolume actors (RVT_HomeValley_Surface,
    RVT_HomeValley_Height) covering the 2520 m valley.
  - Single 3-tier overlapping distant mountain peak ring SM_HorizonRidgeRing
    (MI_HorizonRidge) plus drifting distant perimeter ridge cloud-banks
    SM_RidgeCloudBank_01 (MI_RidgeCloud).
  - DataLayerAsset definitions under /Game/Maps/L_HomeValley/DataLayers/:
    DL_TerrainWater, DL_FoliageRocks, DL_LightingVFX
  - Exact 1:1 world-aligned upgraded water meshes:
    SM_StreamRibbon_01 (MI_Water_Stream) & SM_NaturalPool_01 (MI_Water_Pool)
    with zero terrain poke-through and irregular non-linear stream boulder foam placement.
  - All 8 PCG biome scatter graphs under /Game/Environment/PCG/:
    PCG_ValleyDeciduous, PCG_MountainPines, PCG_BambooGroves, PCG_WeepingWillows,
    PCG_ValleyGroundcover (wildflowers, shoreline reeds, understory shrubs ONLY),
    PCG_RocksOutcrops (all 6 Nanite cliff/boulder/scree variants),
    PCG_WoodlandDebris (ferns + 3 Nanite solid debris variants),
    PCG_AquaticFlora (calm-pool floating water-lilies & submerged rushes).
  - Deterministic biome/analysis-masked HISMC/ISM instances (4 CPD floats) with
    PA-02 WorldPositionOffsetDisableDistance (11000 cm trees/bamboo/willows,
    8500 cm groundcover/ferns/aquatic) and cast_contact_shadow=True on rocks,
    solid debris, trees, and understory shrubs.
  - Upgraded v0.1.2 lighting & atmosphere rig:
    MurimSun (3 CSM + 2 Far Shadows + Volumetric Shadow + ContactShadowLength=0.045),
    MurimCanopyShafts, MurimMoon (LightSourceAngle=1.8 deg), SkyAtmosphere,
    Movable time-sliced SkyLight (real_time_capture=True, LowerHemisphereIsSolidColor=True),
    VolumetricCloud (MI_SkyCloud_HomeValley), Volumetric MurimHeightFog + 4 tagged
    MurimLocalFog pockets, native floating-point HDR ACES PostProcessVolume
    (ColorGradingIntensity=0.0 retiring 8-bit LUT banding, EV100 [+0.35, +2.80]),
    and all 8 contracted tagged native Niagara VFX actors (ART-009 + ART-019).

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
from ue_common import load_or_create_asset as _load_or_create, save_asset as _save_asset  # noqa: E402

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

def _set_required_editor_property(obj, prop: str, val, label: str) -> None:
    """Set a contracted UE5 editor property and raise immediately if unsupported."""
    try:
        obj.set_editor_property(prop, val)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Failed to set required property '{prop}={val}' on {label}: {exc}") from exc


def _configure_non_shadow_static_mesh(
    comp,
    sm: unreal.StaticMesh,
    mat: unreal.MaterialInterface,
    *,
    reverse_culling: bool | None = None,
) -> None:
    """Configure a non-colliding, non-shadowing static mesh component (horizon, water, sky dome)."""
    comp.set_static_mesh(sm)
    comp.set_material(0, mat)
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    comp.set_editor_property("cast_shadow", False)
    if reverse_culling is not None:
        comp.set_editor_property("reverse_culling", reverse_culling)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            comp.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass


def _set_static_vsm_cache(comp) -> None:
    """Mark static zero-WPO geometry for persistent VSM shadow page caching."""
    if hasattr(unreal, "ShadowCacheInvalidationBehavior"):
        try:
            comp.set_editor_property(
                "shadow_cache_invalidation_behavior",
                unreal.ShadowCacheInvalidationBehavior.STATIC,
            )
        except Exception:  # noqa: BLE001
            pass


def build_night_sky_dome_material() -> unreal.Material:
    """Build unlit masked IsSky material in Content/Environment/Lighting/ for Night real-time SkyLight fill.

    Masked completely out (OpacityMask = 0.0) during Day/Dawn/Dusk (SunDirection.Z >= 0.08) so daytime
    and twilight SkyLight capture pure physical SkyAtmosphere. At Night (SunDirection.Z < 0.08),
    adds a cool silver-slate alpine night sky gradient over SkyAtmosphereViewLuminance so real-time
    SkyLight capture retains readable Night terrain/bank fill (including Overcast Night).
    Uses zero MaterialExpressionTime nodes (T-ENG-17 safe).
    """
    mpc = _load_required("/Game/Core/MPC_MurimWorldState")
    mat = _load_or_create(LIGHTING_DIR, "M_MurimNightSkyDome", unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.01)
    _set_required_editor_property(mat, "is_sky", True, "M_MurimNightSkyDome")

    def _expr(cls, x: int, y: int):
        return MEL.create_material_expression(mat, cls, x, y)

    sun_param = _expr(unreal.MaterialExpressionCollectionParameter, -900, -160)
    sun_param.set_editor_property("collection", mpc)
    sun_param.set_editor_property("parameter_name", "SunDirection")

    sun_z = _expr(unreal.MaterialExpressionComponentMask, -680, -160)
    sun_z.set_editor_property("r", False)
    sun_z.set_editor_property("g", False)
    sun_z.set_editor_property("b", True)
    sun_z.set_editor_property("a", False)
    MEL.connect_material_expressions(sun_param, "", sun_z, "")

    # night_mask = saturate((0.08 - SunDirection.Z) / 0.20)
    c_thresh = _expr(unreal.MaterialExpressionConstant, -680, -260)
    c_thresh.set_editor_property("r", 0.08)
    sub_z = _expr(unreal.MaterialExpressionSubtract, -480, -200)
    MEL.connect_material_expressions(c_thresh, "", sub_z, "A")
    MEL.connect_material_expressions(sun_z, "", sub_z, "B")

    c_inv_span = _expr(unreal.MaterialExpressionConstant, -480, -80)
    c_inv_span.set_editor_property("r", 5.0)
    mul_span = _expr(unreal.MaterialExpressionMultiply, -300, -160)
    MEL.connect_material_expressions(sub_z, "", mul_span, "A")
    MEL.connect_material_expressions(c_inv_span, "", mul_span, "B")

    night_mask = _expr(unreal.MaterialExpressionSaturate, -140, -160)
    MEL.connect_material_expressions(mul_span, "", night_mask, "")

    # Overcast Night compensation (1.0 + 1.25 * CloudCoverage) to balance lower SkyLight/Moon intensity
    cloud_param = _expr(unreal.MaterialExpressionCollectionParameter, -900, 20)
    cloud_param.set_editor_property("collection", mpc)
    cloud_param.set_editor_property("parameter_name", "CloudCoverage")
    c_cloud_boost = _expr(unreal.MaterialExpressionConstant, -680, 100)
    c_cloud_boost.set_editor_property("r", 1.25)
    mul_cloud = _expr(unreal.MaterialExpressionMultiply, -480, 40)
    MEL.connect_material_expressions(cloud_param, "", mul_cloud, "A")
    MEL.connect_material_expressions(c_cloud_boost, "", mul_cloud, "B")
    c_one = _expr(unreal.MaterialExpressionConstant, -480, -20)
    c_one.set_editor_property("r", 1.0)
    overcast_scale = _expr(unreal.MaterialExpressionAdd, -300, 20)
    MEL.connect_material_expressions(c_one, "", overcast_scale, "A")
    MEL.connect_material_expressions(mul_cloud, "", overcast_scale, "B")

    # Sky ray elevation: up_z = saturate(-CameraVectorWS.Z)
    cam_vec = _expr(unreal.MaterialExpressionCameraVectorWS, -900, 240)
    cam_z = _expr(unreal.MaterialExpressionComponentMask, -680, 240)
    cam_z.set_editor_property("r", False)
    cam_z.set_editor_property("g", False)
    cam_z.set_editor_property("b", True)
    cam_z.set_editor_property("a", False)
    MEL.connect_material_expressions(cam_vec, "", cam_z, "")

    c_neg1 = _expr(unreal.MaterialExpressionConstant, -680, 340)
    c_neg1.set_editor_property("r", -1.0)
    neg_z = _expr(unreal.MaterialExpressionMultiply, -480, 260)
    MEL.connect_material_expressions(cam_z, "", neg_z, "A")
    MEL.connect_material_expressions(c_neg1, "", neg_z, "B")
    up_z = _expr(unreal.MaterialExpressionSaturate, -300, 260)
    MEL.connect_material_expressions(neg_z, "", up_z, "")

    # Horizon (cool misty silver-slate) -> Zenith (deep alpine night indigo)
    col_horizon = _expr(unreal.MaterialExpressionConstant3Vector, -520, 420)
    col_horizon.set_editor_property("constant", unreal.LinearColor(0.24, 0.30, 0.42, 1.0))
    col_zenith = _expr(unreal.MaterialExpressionConstant3Vector, -520, 560)
    col_zenith.set_editor_property("constant", unreal.LinearColor(0.11, 0.16, 0.26, 1.0))
    sky_grad = _expr(unreal.MaterialExpressionLinearInterpolate, -140, 440)
    MEL.connect_material_expressions(col_horizon, "", sky_grad, "A")
    MEL.connect_material_expressions(col_zenith, "", sky_grad, "B")
    MEL.connect_material_expressions(up_z, "", sky_grad, "Alpha")

    p_intensity = _expr(unreal.MaterialExpressionScalarParameter, -140, 620)
    p_intensity.set_editor_property("parameter_name", "NightIntensity")
    p_intensity.set_editor_property("default_value", 1.0)

    mul_w1 = _expr(unreal.MaterialExpressionMultiply, 40, -60)
    MEL.connect_material_expressions(night_mask, "", mul_w1, "A")
    MEL.connect_material_expressions(overcast_scale, "", mul_w1, "B")

    mul_w2 = _expr(unreal.MaterialExpressionMultiply, 180, 80)
    MEL.connect_material_expressions(mul_w1, "", mul_w2, "A")
    MEL.connect_material_expressions(p_intensity, "", mul_w2, "B")

    night_emissive = _expr(unreal.MaterialExpressionMultiply, 320, 220)
    MEL.connect_material_expressions(sky_grad, "", night_emissive, "A")
    MEL.connect_material_expressions(mul_w2, "", night_emissive, "B")

    if hasattr(unreal, "MaterialExpressionSkyAtmosphereViewLuminance"):
        atmo_lum = _expr(unreal.MaterialExpressionSkyAtmosphereViewLuminance, 180, 380)
        final_emissive = _expr(unreal.MaterialExpressionAdd, 480, 260)
        MEL.connect_material_expressions(atmo_lum, "", final_emissive, "A")
        MEL.connect_material_expressions(night_emissive, "", final_emissive, "B")
    else:
        final_emissive = night_emissive

    MEL.connect_material_property(final_emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(night_mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)

    MEL.recompile_material(mat)
    _save_asset(mat, f"{LIGHTING_DIR}/M_MurimNightSkyDome")
    return mat


def _load_required(path: str):
    obj = EAL.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required asset missing: {path} (run ARCH-003 import & build_materials_vfx first)")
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

    unreal.log(f"[ARCH-004] Legacy & OFPA cleanup complete (removed={removed}).")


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
    unreal.log(f"[ARCH-004] Built Data Layer assets under {DATA_LAYERS_DIR}.")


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
    proxy_count = 0
    max_proxy_z_ext = 0.0
    for actor in eas.get_all_level_actors():
        cls_name = actor.get_class().get_name()
        if cls_name in ("Landscape", "LandscapeStreamingProxy"):
            actor.set_folder_path("DL_TerrainWater")
            _set_always_loaded(actor)
            for prop, val in (
                ("cast_shadow", True),
                ("cast_dynamic_shadow", landscape_cast_dynamic_shadow),
                ("cast_far_shadow", not landscape_cast_dynamic_shadow),
                ("affect_distance_field_lighting", True),
            ):
                try:
                    actor.set_editor_property(prop, val)
                except Exception:  # noqa: BLE001
                    pass
            for lcomp in actor.get_components_by_class(unreal.LandscapeComponent):
                for prop, val in (
                    ("cast_shadow", True),
                    ("cast_dynamic_shadow", landscape_cast_dynamic_shadow),
                    ("cast_far_shadow", not landscape_cast_dynamic_shadow),
                    ("cast_contact_shadow", False),
                    ("affect_distance_field_lighting", True),
                ):
                    try:
                        lcomp.set_editor_property(prop, val)
                    except Exception:  # noqa: BLE001
                        pass
                _set_static_vsm_cache(lcomp)
            if cls_name == "LandscapeStreamingProxy":
                proxy_count += 1
                _org, ext = actor.get_actor_bounds(False)
                max_proxy_z_ext = max(max_proxy_z_ext, float(ext.z))

    # Bind 2 Runtime Virtual Textures (RVT_HomeValley_Surface & RVT_HomeValley_Height) to ALandscape
    # and spawn 2 aligned RuntimeVirtualTextureVolume actors covering the 2520 m valley
    rvt_paths = ("/Game/Core/RVT_HomeValley_Surface", "/Game/Core/RVT_HomeValley_Height")
    rvt_assets = [_load_required(p) for p in rvt_paths]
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
    unreal.log(f"[ARCH-004] Bound {len(rvt_assets)} RuntimeVirtualTexture volumes across Home Valley.")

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
        f"[ARCH-004] Imported native 2521x2521 WorldPartition ALandscape ({landscape.get_actor_label()}, "
        f"{proxy_count} proxies, M_MurimLandscape, {COLLISION_PROFILE_TERRAIN}, "
        f"cast_dynamic_shadow={landscape_cast_dynamic_shadow}, cast_far_shadow={not landscape_cast_dynamic_shadow})."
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
    _configure_non_shadow_static_mesh(hc, sm_horizon, mi_horizon)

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
        f"[ARCH-004] Placed single 3-tier SM_HorizonRidgeRing (NoCollision, zero Far duplicate), "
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
        f"[ARCH-004] Water alignment audit ({label}): checked={interior_checked}, "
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
    _configure_non_shadow_static_mesh(sc, sm_stream, mi_stream, reverse_culling=False)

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
    _configure_non_shadow_static_mesh(pc, sm_pool, mi_pool, reverse_culling=False)

    _verify_water_clearance("SM_StreamRibbon_01", sm_stream, stream_actor, sampler, is_pool=False)
    _verify_water_clearance("SM_NaturalPool_01", sm_pool, pool_actor, sampler, is_pool=True)

    unreal.log(
        f"[ARCH-004] Mounted SM_StreamRibbon_01@({stream_cx_cm:.1f},{stream_cy_cm:.1f},{stream_z_cm:.1f}) "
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
            unreal.log_warning(f"[ARCH-004] PCG graph wiring note ({graph_name}): {exc}")

        _save_asset(graph, full_path)
        graphs[graph_name] = graph

    unreal.log(f"[ARCH-004] Built {len(graphs)} PCG graphs under {PCG_DIR}.")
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
    wpo_disable_distance_cm: int = 0,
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
    _set_required_editor_property(hism, "cast_contact_shadow", cast_contact_shadow, label)
    if wpo_disable_distance_cm > 0:
        _set_required_editor_property(
            hism,
            "world_position_offset_disable_distance",
            int(wpo_disable_distance_cm),
            label,
        )
    else:
        _set_static_vsm_cache(hism)
    for prop, val in (
        ("cast_far_shadow", False),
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
        "SM_Rock_Scree_02": ([], []),
        "SM_Tree_Pine_01": ([], []),
        "SM_Tree_Pine_02": ([], []),
    }

    def _cliff_grounded_z(
        x_cm: float,
        y_cm: float,
        key: str,
        scale_xy: float,
        scale_z: float,
        extra_embed_cm: float = 160.0,
    ) -> float:
        """AR2-BLK-01: Guarantee ALL 360 deg of cliff base skirts (-4.8m / -3.6m) sink >= 1.6 m below downhill slope!"""
        radius_cm = 1320.0 if key.endswith("01") else 980.0
        skirt_cm = 480.0 if key.endswith("01") else 360.0
        center_z = sampler.height_cm(x_cm, y_cm)
        min_edge_z = center_z
        sample_r = radius_cm * scale_xy * 0.72
        for k_ang in range(8):
            ang = k_ang * (math.pi * 0.25)
            ez = sampler.height_cm(x_cm + math.cos(ang) * sample_r, y_cm + math.sin(ang) * sample_r)
            if ez < min_edge_z:
                min_edge_z = ez
        return min(center_z - extra_embed_cm, min_edge_z + skirt_cm * scale_z - 165.0)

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
                    s = gorge_rng.uniform(0.95, 1.32)
                    sz_c = s * gorge_rng.uniform(0.90, 1.06)
                    key = "SM_Rock_Cliff_01" if gorge_rng.random() < 0.5 else "SM_Rock_Cliff_02"
                    oz = _cliff_grounded_z(ox, oy, key, s, sz_c, extra_embed_cm=150.0)
                    gorge_specs[key][0].append(
                        unreal.Transform(
                            location=unreal.Vector(ox, oy, oz),
                            rotation=unreal.Rotator(
                                pitch=gorge_rng.uniform(-3.0, 3.0),
                                yaw=gorge_rng.uniform(0.0, 360.0),
                                roll=gorge_rng.uniform(-3.0, 3.0),
                            ),
                            scale=unreal.Vector(s, s, sz_c),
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
            if "Cliff" in key_s:
                rz_s = _cliff_grounded_z(rx_s, ry_s, key_s, sc_s, sc_s, extra_embed_cm=150.0)
            else:
                rz_s = sampler.height_cm(rx_s, ry_s) - 35.0
            gorge_specs[key_s][0].append(
                unreal.Transform(
                    location=unreal.Vector(rx_s, ry_s, rz_s),
                    rotation=unreal.Rotator(pitch=0.0, yaw=gorge_rng.uniform(0.0, 360.0), roll=0.0),
                    scale=unreal.Vector(sc_s, sc_s, sc_s),
                )
            )
            gorge_specs[key_s][1].append((gorge_rng.random(), 0.0, -0.05, 0.0))

    # Advisory 2: Interlocking NW gorge-exit foothill cliffs & pine anchors obscuring the distant flat river
    # termination trapezoid behind natural overlapping ridges in PT-01-title, PT-03-overview & PT-08-dusk!
    for ex_x, ex_y, ex_sc, ex_key in [
        (-86500.0, 31500.0, 1.38, "SM_Rock_Cliff_01"),
        (-90500.0, 36800.0, 1.45, "SM_Rock_Cliff_01"),
        (-88500.0, 29200.0, 1.25, "SM_Rock_Cliff_02"),
        (-93500.0, 34200.0, 1.32, "SM_Rock_Cliff_02"),
        (-83800.0, 35400.0, 1.35, "SM_Rock_Cliff_01"),
        (-89200.0, 33600.0, 1.42, "SM_Rock_Cliff_02"),
        (-84000.0, 33500.0, 1.20, "SM_Tree_Pine_01"),
        (-87500.0, 32600.0, 1.15, "SM_Tree_Pine_02"),
        (-91200.0, 35500.0, 1.24, "SM_Tree_Pine_01"),
    ]:
        if "Cliff" in ex_key:
            ex_z = _cliff_grounded_z(ex_x, ex_y, ex_key, ex_sc, ex_sc, extra_embed_cm=160.0)
        else:
            ex_z = sampler.height_cm(ex_x, ex_y) - 45.0
        gorge_specs[ex_key][0].append(
            unreal.Transform(
                location=unreal.Vector(ex_x, ex_y, ex_z),
                rotation=unreal.Rotator(pitch=0.0, yaw=gorge_rng.uniform(0.0, 360.0), roll=0.0),
                scale=unreal.Vector(ex_sc, ex_sc, ex_sc),
            )
        )
        gorge_specs[ex_key][1].append((gorge_rng.random(), 0.0, -0.05, 0.0))

    # AR2-BLK-03(d): Grounded mossy rocky bank headlands & cobble transitions sealing the 4 sharp terrain cusps
    # where the carved Natural Pool ellipse meets the Stream channel (eliminating saw-tooth triangular notches in
    # PT-08-night, PT-08-night-water, PT-09-snow, PT-03-stream, PT-09-rain & PT-18-*)!
    cusp_bank_rocks = [
        # North Inlet Cusp (-26800, 21700) -> (-25600, 20700) + NW bank shoulder (-27150..-27650)
        (-26800.0, 21750.0, 1.25, "SM_Rock_Boulder_01"),
        (-26450.0, 21400.0, 1.12, "SM_Rock_Boulder_02"),
        (-26100.0, 21050.0, 1.18, "SM_Rock_Boulder_01"),
        (-25700.0, 20750.0, 1.05, "SM_Rock_Boulder_02"),
        (-27180.0, 22120.0, 1.18, "SM_Rock_Boulder_01"),
        (-27620.0, 22480.0, 1.06, "SM_Rock_Boulder_02"),
        (-26550.0, 21650.0, 1.08, "SM_Rock_Scree_02"),
        (-26050.0, 21250.0, 0.96, "SM_Rock_Scree_02"),
        (-27350.0, 22320.0, 1.02, "SM_Rock_Scree_02"),
        # South Inlet Cusp (-29600, 16100) -> (-28400, 15600)
        (-29600.0, 16100.0, 1.28, "SM_Rock_Boulder_01"),
        (-29200.0, 15900.0, 1.14, "SM_Rock_Boulder_02"),
        (-29950.0, 15950.0, 1.10, "SM_Rock_Boulder_02"),
        (-28750.0, 15750.0, 1.16, "SM_Rock_Boulder_01"),
        (-29450.0, 15850.0, 1.06, "SM_Rock_Scree_02"),
        (-28950.0, 15680.0, 0.98, "SM_Rock_Scree_02"),
        # North Outlet Cusp (-41600, 25900) -> (-40400, 25700)
        (-41550.0, 25850.0, 1.22, "SM_Rock_Boulder_01"),
        (-41050.0, 25780.0, 1.08, "SM_Rock_Boulder_02"),
        (-40500.0, 25720.0, 1.15, "SM_Rock_Boulder_01"),
        (-41250.0, 25950.0, 1.04, "SM_Rock_Scree_02"),
        # South Outlet Cusp (-41200, 19700) -> (-42400, 20300)
        (-41250.0, 19750.0, 1.20, "SM_Rock_Boulder_01"),
        (-41750.0, 20020.0, 1.10, "SM_Rock_Boulder_02"),
        (-42300.0, 20280.0, 1.16, "SM_Rock_Boulder_01"),
        (-41550.0, 19850.0, 1.02, "SM_Rock_Scree_02"),
        # AR2-BLK-05: Grounded mossy/snow-capped rim rock & scree outcrops framing the outer rim of the
        # PT-19 puddle/snow-sparkle basin (-500, -32000) while leaving the central mirror puddle 100% open!
        (-2280.0, -33320.0, 1.18, "SM_Rock_Boulder_01"),
        (-2020.0, -33120.0, 0.92, "SM_Rock_Boulder_02"),
        (-2560.0, -33480.0, 0.96, "SM_Rock_Scree_02"),
        (-1680.0, -30520.0, 1.14, "SM_Rock_Boulder_01"),
        (-1460.0, -30360.0, 0.88, "SM_Rock_Boulder_02"),
        (-1940.0, -30720.0, 0.94, "SM_Rock_Scree_02"),
        (920.0, -34080.0, 1.12, "SM_Rock_Boulder_01"),
        (1140.0, -33860.0, 0.86, "SM_Rock_Boulder_02"),
        (720.0, -34260.0, 0.92, "SM_Rock_Scree_02"),
        (-3100.0, -32300.0, 1.08, "SM_Rock_Boulder_01"),
        (-2880.0, -32100.0, 0.85, "SM_Rock_Scree_02"),
        (-520.0, -34550.0, 1.04, "SM_Rock_Boulder_02"),
        (-260.0, -34720.0, 0.90, "SM_Rock_Scree_02"),
    ]
    for cx_r, cy_r, cs_r, ck_r in cusp_bank_rocks:
        cz_r = sampler.height_cm(cx_r, cy_r) - (46.0 if ck_r == "SM_Rock_Boulder_01" else 38.0)
        gorge_specs[ck_r][0].append(
            unreal.Transform(
                location=unreal.Vector(cx_r, cy_r, cz_r),
                rotation=unreal.Rotator(
                    pitch=gorge_rng.uniform(-4.0, 4.0),
                    yaw=gorge_rng.uniform(0.0, 360.0),
                    roll=gorge_rng.uniform(-4.0, 4.0),
                ),
                scale=unreal.Vector(cs_r, cs_r, cs_r * gorge_rng.uniform(0.76, 0.92)),
            )
        )
        gorge_specs[ck_r][1].append((gorge_rng.random(), 0.0, -0.05, 0.0))

    # Curated irregular in-stream mossy boulder anchors along lower/mid bends & pool inlet/margins
    # so M_MurimWater MDF DistanceToNearestSurface draws crisp directional boulder foam collars!
    hero_stream_boulders = [
        # (x_cm, y_cm, scale, variant)
        (-25800.0, 18100.0, 1.10, "SM_Rock_Boulder_01"),
        (-26350.0, 18480.0, 0.82, "SM_Rock_Boulder_02"),
        (-27900.0, 19850.0, 1.15, "SM_Rock_Boulder_01"),
        (-27200.0, 19350.0, 0.88, "SM_Rock_Boulder_02"),
        (-24200.0, 16200.0, 0.96, "SM_Rock_Boulder_02"),
        (-22600.0, 15450.0, 1.12, "SM_Rock_Boulder_01"),
        (-16800.0, 11400.0, 1.05, "SM_Rock_Boulder_01"),
        (-15200.0, 10850.0, 0.90, "SM_Rock_Boulder_02"),
        (-7400.0, 7650.0, 1.16, "SM_Rock_Boulder_01"),
        (-6800.0, 7200.0, 0.85, "SM_Rock_Boulder_02"),
        (3800.0, 8250.0, 1.08, "SM_Rock_Boulder_01"),
        (13400.0, 13100.0, 1.18, "SM_Rock_Boulder_01"),
        (14100.0, 13650.0, 0.90, "SM_Rock_Boulder_02"),
        (-42800.0, 23200.0, 1.12, "SM_Rock_Boulder_01"),
        (-44100.0, 24100.0, 0.92, "SM_Rock_Boulder_02"),
        # Natural Pool shallow rocky shoulder boulders (clear of NW lily cove center, visible in PT-03-pool-flora / PT-20-pool)
        (-36200.0, 25400.0, 0.92, "SM_Rock_Boulder_01"),
        (-35700.0, 25150.0, 0.72, "SM_Rock_Boulder_02"),
        (-39500.0, 23100.0, 0.96, "SM_Rock_Boulder_01"),
    ]
    for bx, by, sb, bkey in hero_stream_boulders:
        _dist_s, _hw_s, wz_cm = sampler.stream_query(bx, by)
        if sampler.pool_norm_radius(bx, by) <= 1.05:
            wz_cm = sampler.pool_water_z
        tz_cm = sampler.height_cm(bx, by)
        # Seat boulder firmly into streambed while emerging cleanly through water surface for MDF foam ring
        bz = max(tz_cm - 25.0, wz_cm - (92.0 if bkey.endswith("01") else 58.0))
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

    def _in_woodland_camera_corridor(x: float, y: float) -> bool:
        """Keep PT-03-woodland focus (-3550, 22050) and camera sightline to (-1800, 23800) clear of canopy occlusion."""
        if math.hypot(x - (-3550.0), y - 22050.0) < 640.0:
            return True
        ax, ay = -3550.0, 22050.0
        bx, by = -1800.0, 23800.0
        abx, aby = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * abx + (y - ay) * aby) / (abx * abx + aby * aby)))
        cx, cy = ax + t * abx, ay + t * aby
        return math.hypot(x - cx, y - cy) < 560.0

    # ------------------------------------------------------------------
    # 1. ART-003 Deciduous Broad-Leaf Trees (target ~4,900 <= 6,000, 900 m cull)
    #    Flow/Cavity-grouped hillside woodland groves; CPD[1]=1.0 strictly on _03.
    # ------------------------------------------------------------------
    def _is_deciduous(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=580.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if _in_woodland_camera_corridor(x, y):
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
        near_stream_grove = (hw_s + 580.0 <= dist_s <= hw_s + 3600.0) and z <= 7500.0
        gully_moist = sampler.aux_weight("Flow", x, y) + 0.65 * sampler.aux_weight("Cavity", x, y)
        in_forest_belt = sampler.grove_noise(x, y) > 0.44 or gully_moist > 0.28
        return (w_wood > 0.28 and in_forest_belt) or near_stream_grove

    for variant, target_n, blossom, exp_h in [
        ("SM_Tree_Deciduous_01", 1780, 0.0, 14.5),
        ("SM_Tree_Deciduous_02", 1620, 0.0, 12.0),
        ("SM_Tree_Deciduous_03", 1500, 1.0, 10.5),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 24,
            _is_deciduous,
            (0.85, 1.32),
            -35.0,
            blossom,
            cluster_min=6,
            cluster_max=10,
            cluster_radius_cm=1320.0,
            inner_fraction=0.84,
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
            affect_indirect=False,
            cast_contact_shadow=True,
            wpo_disable_distance_cm=11000,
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
        if _in_woodland_camera_corridor(x, y):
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
            affect_indirect=False,
            cast_contact_shadow=True,
            wpo_disable_distance_cm=11000,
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
        if _in_woodland_camera_corridor(x, y):
            return False
        z = sampler.height_cm(x, y)
        if not (480.0 <= z <= 6400.0):
            return False
        moist = sampler.aux_weight("Flow", x, y) + 0.5 * sampler.aux_weight("Cavity", x, y)
        return (sampler.mask_weight("Woodland", x, y) > 0.34 or moist > 0.32) and sampler.slope_deg(x, y) < 30.0

    def _is_bamboo_stream_bend(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=380.0) or sampler.in_open_clearing(x, y):
            return False
        if _in_woodland_camera_corridor(x, y):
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
            affect_indirect=False,
            cast_contact_shadow=True,
            wpo_disable_distance_cm=11000,
        )

    # ------------------------------------------------------------------
    # 4. ART-016 Riverside Weeping Willows (180-450 target <= 600, 700 m cull)
    #    AR2-BLK-06(d): Organic grouped riverside clusters with varied sunny bank
    #    gaps and asymmetric bank alternation (ZERO uniform marching double rows!).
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
        # Asymmetric organic cluster-pocket wave along stream (alternates left/right bank clusters with 45-75 m open gaps!)
        xm = x * 0.01
        ym = y * 0.01
        bank_phase = 1.65 if (ym > (110.0 + 0.22 * xm)) else 0.0
        pocket_wave = (
            0.55 * math.sin(xm * 0.052 + ym * 0.028 + bank_phase)
            + 0.45 * math.cos(xm * 0.085 - ym * 0.036 + bank_phase * 1.4 + 0.9)
        )
        in_cluster_pocket = pocket_wave > 0.22 or sampler.grove_noise(x * 1.8, y * 1.8) > 0.72
        on_stream = (hw_s + 420.0 <= dist_s <= hw_s + 1550.0) and (-76000.0 <= x <= 20000.0) and in_cluster_pocket
        on_pool = (1.12 <= pr <= 1.32) and (pocket_wave > -0.08)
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
        ("SM_Tree_Willow_01", 122, 12.5),
        ("SM_Tree_Willow_02", 104, 10.0),
    ]:
        xf, cpd = _collect_clustered(
            target_n,
            target_n * 180,
            _is_willow_bank,
            (0.86, 1.24),
            -35.0,
            0.0,
            cluster_min=2,
            cluster_max=4,
            cluster_radius_cm=1050.0,
            inner_fraction=0.98,
            tilt_max_deg=2.8,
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
            affect_indirect=False,
            cast_contact_shadow=True,
            wpo_disable_distance_cm=11000,
        )

    # ------------------------------------------------------------------
    # 5. ART-006 PCG_ValleyGroundcover (DEC-056: Wildflowers, Shoreline Reeds
    #    & Understory Shrubs ONLY — ZERO duplicate grass vs LandscapeGrassOutput!)
    #    CPD[3] = ClearingTurfFactor honors EC-20 clearing transitions cleanly.
    # ------------------------------------------------------------------
    def _is_wildflower(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=340.0):
            return False
        if sampler.aux_weight("Puddle", x, y) > 0.18:
            return False
        if sampler.slope_deg(x, y) >= 24.0:
            return False
        z = sampler.height_cm(x, y)
        if z > 8600.0:
            return False
        dist_s, hw_s, wz_s = sampler.stream_query(x, y)
        if z < wz_s + 45.0:
            return False
        w_m = sampler.mask_weight("Meadow", x, y)
        w_b = sampler.mask_weight("Bench", x, y)
        w_w = sampler.mask_weight("Woodland", x, y)
        if w_m < 0.25 and w_b < 0.25:
            return False
        ct = sampler.clearing_weight(x, y)
        # Lush wildflower fringes along slopes, groves & banks; light sparse scatter inside buildable clearings (EC-20)
        if ct >= 0.45:
            return rng.random() < 0.16
        near_bank = (hw_s + 340.0 <= dist_s <= hw_s + 2600.0)
        return w_w > 0.08 or near_bank or ct < 0.45

    def _is_reed(x: float, y: float) -> bool:
        # VR-P1-02: Strict dry-bank exclusion buffer so zero reeds/grass tufts spill onto open water (PT-20-debris-rain)!
        z = sampler.height_cm(x, y)
        if z > 5800.0 or sampler.slope_deg(x, y) >= 34.0:
            return False
        pr = sampler.pool_norm_radius(x, y)
        if pr < 1.035:
            return False
        dist_s, hw_s, wz_s = sampler.stream_query(x, y)
        if dist_s < hw_s + 220.0 and pr >= 1.035:
            return False
        on_stream_ribbon = (hw_s + 220.0 <= dist_s <= hw_s + 720.0) and (z >= wz_s + 38.0)
        on_pool_ribbon = (1.035 <= pr <= 1.14) and (z >= sampler.pool_water_z + 35.0)
        return on_stream_ribbon or on_pool_ribbon

    def _is_shrub(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=420.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.clearing_weight(x, y) >= 0.20 or sampler.aux_weight("Puddle", x, y) > 0.12:
            return False
        # AR2-BLK-01: Keep PT-19 puddle/snow-sparkle basin & immediate rim free of twiggy shrubs clipping through snow
        if -6000.0 <= x <= 3500.0 and -38000.0 <= y <= -26500.0:
            return False
        if sampler.slope_deg(x, y) >= 34.0:
            return False
        z = sampler.height_cm(x, y)
        _, _, wz_s = sampler.stream_query(x, y)
        if z < wz_s + 50.0:
            return False
        w_w = sampler.mask_weight("Woodland", x, y)
        w_r = sampler.mask_weight("Rock", x, y)
        w_b = sampler.mask_weight("Bench", x, y)
        return (w_w > 0.30 or w_r > 0.25 or (0.15 <= w_b <= 0.56)) and z <= 11000.0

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
            use_ism=True,
            affect_indirect=False,
            cast_contact_shadow=(variant == "SM_Groundcover_Shrub_01"),
            wpo_disable_distance_cm=8500,
        )

    # ------------------------------------------------------------------
    # 6. ART-007 Layered Cliffs, Stream/Slope Boulders & Talus Scree (6 Variants)
    #    Pass 1 Remediation (P0-02): Bold clustered stratified Jiangnan limestone
    #    cliff walls & talus scree along steep valley walls, cliff rim (PT-06),
    #    and Upper Mountain Bench escarpments; MurimTerrain collision on all 6;
    #    MDF enabled on Boulders for crisp water foam collars!
    # ------------------------------------------------------------------
    def _is_cliff(x: float, y: float) -> bool:
        if sampler.in_waterway(x, y, bank_margin_cm=750.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.mask_weight("Meadow", x, y) > 0.34:
            return False
        # AR2-BLK-01: Keep PT-19 puddle/snow-sparkle basin clear of looming cliff edges
        if -7500.0 <= x <= 4500.0 and -39000.0 <= y <= -25500.0:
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
        if sampler.in_waterway(x, y, bank_margin_cm=480.0):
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
        ("SM_Rock_Cliff_01", 340, -185.0, (1.05, 1.56), 20.0),
        ("SM_Rock_Cliff_02", 340, -160.0, (1.02, 1.52), 14.0),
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
            inner_fraction=0.84,
            tilt_max_deg=3.5,
            snow_bias_range=(-0.14, 0.06),
        )
        # Dramatic clustered limestone cliff walls along PT-06 rim, Upper Mountain Bench escarpment & valley walls
        for cliff_box, cn in (
            ((66000.0, 118000.0, -112000.0, -34000.0), 48),   # PT-06-rim escarpment & rim walls
            ((16000.0, 74000.0, -64000.0, -8000.0), 36),      # PT-03-bench flanking limestone walls (outside flat bench!)
            ((-98000.0, -28000.0, 26000.0, 92000.0), 36),     # Dramatic left/SW valley cliff walls in PT-01 / PT-03-overview
            ((-98000.0, -28000.0, -62000.0, 18000.0), 32),    # Balancing right/NW valley cliff walls in PT-01 / PT-03-overview
        ):
            xf_c, cpd_c = _collect_clustered(
                cn,
                cn * 40,
                _is_cliff,
                (1.08, 1.58),
                embed_cm,
                0.0,
                cluster_min=3,
                cluster_max=6,
                cluster_radius_cm=1550.0,
                tilt_max_deg=3.5,
                snow_bias_range=(-0.14, 0.06),
                xy_box=cliff_box,
            )
            xf = xf + xf_c
            cpd = cpd + cpd_c
        # AR2-BLK-01: Re-seat every scattered cliff using 8-point downhill rim sampling + deep (-4.8m/-3.6m) skirt grounding!
        xf = [
            unreal.Transform(
                location=unreal.Vector(
                    t.translation.x,
                    t.translation.y,
                    _cliff_grounded_z(
                        t.translation.x,
                        t.translation.y,
                        variant,
                        float(t.scale3d.x),
                        float(t.scale3d.z),
                        extra_embed_cm=abs(embed_cm),
                    ),
                ),
                rotation=t.rotation.rotator(),
                scale=t.scale3d,
            )
            for t in xf
        ]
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
            cast_contact_shadow=True,
        )

    for variant, bank_n, slope_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Boulder_01", 210, 160, -40.0, (0.90, 1.45), 3.2),
        ("SM_Rock_Boulder_02", 210, 160, -32.0, (0.90, 1.45), 1.9),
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
            affect_distance_field=True,  # Enables M_MurimWater MDF directional boulder foam collars!
            cast_contact_shadow=True,
        )

    for variant, target_n, embed_cm, srange, exp_h in [
        ("SM_Rock_Scree_01", 380, -68.0, (1.18, 1.72), 3.5),
        ("SM_Rock_Scree_02", 440, -54.0, (1.15, 1.68), 2.2),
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
            inner_fraction=0.84,
            tilt_max_deg=7.5,
            snow_bias_range=(-0.10, 0.08),
        )
        for scree_box, sn in (
            ((66000.0, 118000.0, -112000.0, -34000.0), 55),
            ((16000.0, 74000.0, -64000.0, -8000.0), 45),
        ):
            xf_s, cpd_s = _collect_clustered(
                sn,
                sn * 36,
                _is_scree_talus,
                (1.18, 1.74),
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
        if variant in gorge_specs:
            xf_gs, cpd_gs = gorge_specs[variant]
            xf = xf + xf_gs
            cpd = cpd + cpd_gs
        counts[variant] = _spawn_hismc_actor(
            eas,
            f"HISMC_{variant}",
            f"/Game/Environment/Assets/Rocks/{variant}",
            "/Game/Environment/Assets/Rocks/MI_Rock_Mountain",
            exp_h,
            xf,
            cpd,
            85000,
            110000,
            COLLISION_PROFILE_TERRAIN,
            False,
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
        if sampler.in_waterway(x, y, bank_margin_cm=380.0):
            return False
        if sampler.in_open_clearing(x, y) or sampler.in_bench_flat_interior(x, y):
            return False
        if sampler.clearing_weight(x, y) >= 0.15:
            return False
        if sampler.mask_weight("Woodland", x, y) <= 0.45:
            return False
        if sampler.slope_deg(x, y) >= max_slope:
            return False
        z = sampler.height_cm(x, y)
        _, _, wz_s = sampler.stream_query(x, y)
        if z < wz_s + 45.0:
            return False
        return z <= 10500.0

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
            5000,
            lambda x, y: _is_shaded_woodland(x, y, 33.0),
            (1.00, 1.46),
            0.65,
            -5.0,
            5,
            9,
            360.0,
            24,
            "NoCollision",
            False,
            False,
        ),
        (
            "SM_Debris_FallenLog_01",
            "/Game/Environment/Assets/Debris/MI_Debris_Solid",
            920,
            lambda x, y: _is_shaded_woodland(x, y, 33.0),
            (1.18, 1.56),
            0.75,
            -22.0,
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
            3100,
            lambda x, y: _is_shaded_woodland(x, y, 33.0),
            (1.12, 1.58),
            0.55,
            -6.0,
            3,
            6,
            420.0,
            26,
            "NoCollision",
            False,
            False,
        ),
        (
            "SM_Debris_CobbleScatter_01",
            "/Game/Environment/Assets/Debris/MI_Debris_Solid",
            3400,
            _is_shoreline_cobble,
            (1.00, 1.48),
            0.28,
            -9.0,
            4,
            8,
            340.0,
            95,
            "NoCollision",
            False,
            False,
        ),
    ]

    # Curated grounded hero woodland-debris vignettes around PT-03-woodland (-4000, 22000, yaw=35, arm=2800)
    # and PT-20-debris-rain (24500, 23500, yaw=141, arm=2600) — VR-P1-02 / VR-P1-04:
    # Placed ON TOP of the woodland loam (z_off = -4 cm, relying on mesh's built-in 20 cm root skirt) at readable
    # management scale (1.42..1.65) in unobstructed dappled clearings so logs & mossy stones read unmistakably!
    hero_debris_logs = [
        # Around PT-03-woodland (-4000, 22000, yaw=35 looking NE from SW — placed in dappled sunlit openings!)
        (-3850.0, 21900.0, 1.72, 122.0),
        (-3350.0, 21700.0, 1.76, 62.0),
        (-3650.0, 21350.0, 1.66, 148.0),
        (-3450.0, 22350.0, 1.62, 42.0),
        (-4400.0, 22250.0, 1.58, 158.0),
        (-3100.0, 21950.0, 1.64, 84.0),
        # Around PT-20-debris-rain (24500, 23500, yaw=141 looking NW along wooded slope + dry shoreline y>=22950)
        (24750.0, 23100.0, 1.74, 34.0),
        (24250.0, 23250.0, 1.72, 126.0),
        (23850.0, 23450.0, 1.66, 68.0),
        (24450.0, 23650.0, 1.62, 148.0),
        (24920.0, 23380.0, 1.58, 18.0),
        (24020.0, 23880.0, 1.56, 108.0),
    ]
    hero_debris_stones = [
        # PT-03-woodland mossy limestone ground stones
        (-4050.0, 21800.0, 1.55), (-3650.0, 22200.0, 1.42), (-4350.0, 22100.0, 1.58),
        (-3350.0, 22550.0, 1.46), (-4150.0, 22650.0, 1.38), (-3100.0, 21950.0, 1.48),
        (-4650.0, 21750.0, 1.42), (-3650.0, 21450.0, 1.50),
        # PT-20-debris-rain mossy limestone ground stones (strictly dry bank y>=22900)
        (24600.0, 23480.0, 1.58), (24220.0, 23680.0, 1.46), (24820.0, 23050.0, 1.52),
        (23750.0, 23520.0, 1.44), (24320.0, 23180.0, 1.60), (25080.0, 23620.0, 1.42),
        (24020.0, 24150.0, 1.48), (24650.0, 23980.0, 1.44),
        # PT-19 outer-rim grounded stones framing open mirror puddle & sunlit Winter snow sparkle
        (-2150.0, -33480.0, 1.52), (-2440.0, -33120.0, 1.44), (-1880.0, -33240.0, 1.36),
        (-1540.0, -30740.0, 1.48), (-1840.0, -30420.0, 1.40), (-1280.0, -30480.0, 1.34),
        (780.0, -33920.0, 1.46), (1080.0, -34220.0, 1.38), (560.0, -34340.0, 1.32),
        (-2960.0, -32480.0, 1.50), (-2720.0, -32260.0, 1.40), (-420.0, -34420.0, 1.42),
    ]

    for variant, mi_path, target_n, pred, srange, exp_h, z_off, cmin, cmax, crad, att_mul, col_prof, c_shad, a_ind in debris_specs:
        xf, cpd = _collect_variant_cluster(
            (target_n, att_mul, pred, srange, z_off, cmin, cmax, crad),
            inner_fraction=0.95,
            tilt_max_deg=5.0,
        )
        if variant == "SM_Debris_FallenLog_01":
            # Re-align scattered fallen logs gently to local terrain slope so zero ends float on 20-32 deg slopes
            xf = [
                unreal.Transform(
                    location=t.translation,
                    rotation=_slope_aligned_rot(t.translation.x, t.translation.y, t.rotation.rotator().yaw),
                    scale=t.scale3d,
                )
                for t in xf
            ]
            for lx, ly, lsc, lyaw in hero_debris_logs:
                lz = sampler.height_cm(lx, ly) - 2.0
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
                sz_h = sampler.height_cm(sx_h, sy_h) - 5.0
                xf.append(
                    unreal.Transform(
                        location=unreal.Vector(sx_h, sy_h, sz_h),
                        rotation=unreal.Rotator(pitch=rng.uniform(-5.0, 5.0), yaw=rng.uniform(0.0, 360.0), roll=rng.uniform(-5.0, 5.0)),
                        scale=unreal.Vector(ssc, ssc, ssc * rng.uniform(0.92, 1.08)),
                    )
                )
                cpd.append((rng.random(), 0.0, rng.uniform(-0.08, 0.08), 0.0))
        elif variant == "SM_Debris_Fern_01":
            for fbox, fn in (
                ((-6000.0, -1800.0, 20400.0, 24200.0), 65),
                ((22600.0, 26400.0, 22000.0, 25600.0), 65),
            ):
                xf_f, cpd_f = _collect_clustered(
                    fn,
                    fn * 24,
                    pred,
                    (1.08, 1.50),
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
                ((24800.0, 26800.0, 22100.0, 22800.0), 32),
                ((-30500.0, -24000.0, 16500.0, 22000.0), 75),
                # AR2-BLK-03(d): Smooth shoreline cobble transitions around all 4 pool-throat bank cusps
                ((-28100.0, -25200.0, 20300.0, 22900.0), 56),
                ((-30400.0, -28100.0, 15200.0, 16600.0), 40),
                ((-42200.0, -40000.0, 25300.0, 26500.0), 28),
                ((-42800.0, -40800.0, 19300.0, 20700.0), 28),
            ):
                xf_c, cpd_c = _collect_clustered(
                    cn,
                    cn * 40,
                    pred,
                    (1.05, 1.52),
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
        is_fern = variant == "SM_Debris_Fern_01"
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
            use_ism=True,
            affect_indirect=a_ind,
            cast_contact_shadow=(not is_fern),
            wpo_disable_distance_cm=(8500 if is_fern else 0),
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
        if not (0.70 <= pr <= 0.985):
            return False
        depth_cm = sampler.pool_water_depth_cm(x, y)
        if not (16.0 <= depth_cm <= 88.0):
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
        affect_distance_field=False,
        cast_contact_shadow=False,
        wpo_disable_distance_cm=8500,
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
        affect_distance_field=False,
        cast_contact_shadow=False,
        wpo_disable_distance_cm=8500,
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
        f"[ARCH-004] Scattered v0.1.2 biomes: deciduous={total_decid}, pines={total_pine}, bamboo={total_bamboo}, "
        f"willows={total_willow}, pcg_gc={total_gc} (wf={counts.get('SM_Groundcover_Wildflower_01', 0)}, "
        f"reed={counts.get('SM_Groundcover_Reed_01', 0)}, shrub={counts.get('SM_Groundcover_Shrub_01', 0)}; "
        f"0 duplicate grass), rocks={total_rocks} (incl. scree={counts.get('SM_Rock_Scree_01', 0) + counts.get('SM_Rock_Scree_02', 0)}), "
        f"debris={total_debris}, aquatic={total_aquatic}, total={total_all}."
    )
    return counts


# ---------------------------------------------------------------------------
# 6. Sky, Clouds, Canopy Shafts, Fog, EV100 Exposure & 8 Native Niagara Systems
# ---------------------------------------------------------------------------

def build_lighting_assets() -> Tuple[unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstant]:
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

    stale_cap_mat = f"{LIGHTING_DIR}/M_MurimNightSkyCapture"
    if EAL.does_asset_exist(stale_cap_mat):
        EAL.delete_asset(stale_cap_mat)

    m_night_sky = build_night_sky_dome_material()
    mi_night_vis = _load_or_create(
        LIGHTING_DIR,
        "MI_NightSkyDome_Visible",
        unreal.MaterialInstanceConstant,
        unreal.MaterialInstanceConstantFactoryNew(),
    )
    MEL.set_material_instance_parent(mi_night_vis, m_night_sky)
    MEL.set_material_instance_scalar_parameter_value(mi_night_vis, "NightIntensity", 0.65)
    MEL.update_material_instance(mi_night_vis)
    _save_asset(mi_night_vis, f"{LIGHTING_DIR}/MI_NightSkyDome_Visible")

    mi_night_cap = _load_or_create(
        LIGHTING_DIR,
        "MI_NightSkyDome_SkyCapture",
        unreal.MaterialInstanceConstant,
        unreal.MaterialInstanceConstantFactoryNew(),
    )
    MEL.set_material_instance_parent(mi_night_cap, m_night_sky)
    MEL.set_material_instance_scalar_parameter_value(mi_night_cap, "NightIntensity", 7.2)
    MEL.update_material_instance(mi_night_cap)
    _save_asset(mi_night_cap, f"{LIGHTING_DIR}/MI_NightSkyDome_SkyCapture")

    curve = _load_or_create(
        LIGHTING_DIR,
        "CL_HomeValley_SunTint",
        unreal.CurveLinearColor,
        unreal.CurveLinearColorFactory(),
    )
    _save_asset(curve, f"{LIGHTING_DIR}/CL_HomeValley_SunTint")
    unreal.log(f"[ARCH-004] Saved lighting assets under {LIGHTING_DIR}.")
    return mi_cloud, mi_night_vis, mi_night_cap


def _spawn_canopy_light_shafts(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
) -> int:
    """Spawn tagged MurimCanopyShafts actor (single ISM = 1 draw call) in sunlit woodland groves (ART-008 / AR2-BLK-04(b)).

    Uses 3D volumetric /Engine/BasicShapes/Cylinder shafts paired with M_MurimLightShaft Fresnel falloff so
    sunlit golden canopy shafts read as broad, soft, diffused volumes from EVERY camera angle (ZERO laser lines!).
    """
    shaft_sm = EAL.load_asset("/Engine/BasicShapes/Cylinder") or EAL.load_asset("/Engine/BasicShapes/Plane")
    if shaft_sm is None:
        raise RuntimeError("Missing engine cylinder mesh /Engine/BasicShapes/Cylinder for MurimCanopyShafts!")
    mi_shaft = _load_required("/Game/VFX/MI_CanopyLightShaft")

    # 1. Tagged MurimCanopyShafts orientation/toggle anchor (driven by UMurimTimeWeatherSubsystem)
    actor = eas.spawn_actor_from_class(
        unreal.Actor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    actor.set_actor_label("MurimCanopyShafts_HomeValley")
    actor.set_folder_path("DL_LightingVFX")
    actor.tags = [TAG_CANOPY_SHAFTS]
    _set_always_loaded(actor)
    if actor.root_component is not None:
        actor.root_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)

    # 2. Dedicated ISM actor with root_component=ism (100% OFPA-serialized, 1 draw call, gated strictly by
    #    MPC.SunbeamIntensity inside M_MurimLightShaft so Night/Overcast/Rain/Snow render 0.0!)
    ism_actor = eas.spawn_actor_from_class(
        unreal.Actor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    ism_actor.set_actor_label("ISM_CanopyLightShafts")
    ism_actor.set_folder_path("DL_LightingVFX")
    _set_always_loaded(ism_actor)

    ism = unreal.new_object(
        unreal.InstancedStaticMeshComponent,
        outer=ism_actor,
        name="ISM_CanopyLightShafts",
    )
    ism.set_static_mesh(shaft_sm)
    ism.set_material(0, mi_shaft)
    ism.set_cull_distances(18000, 26000)
    ism.set_collision_profile_name("NoCollision")
    ism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    ism.set_editor_property("cast_shadow", False)
    for prop, val in (
        ("affect_distance_field_lighting", False),
        ("affect_dynamic_indirect_lighting", False),
    ):
        try:
            ism.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    ism_actor.set_editor_property("root_component", ism)
    if hasattr(ism_actor, "add_instance_component"):
        ism_actor.add_instance_component(ism)

    # Curated sunlit hillside/poolside grove focal spots framed by PT-08-day (-9600, 12600) and
    # PT-17-sunlit-motes (-9600, 12800), plus PT-03-woodland & organic wooded hillside groves.
    s_rng = random.Random(20260808)
    shaft_centers: List[Tuple[float, float]] = [
        (-9750.0, 12650.0),
        (-9100.0, 13200.0),
        (-8500.0, 13700.0),
        (-10200.0, 13400.0),
        (-8850.0, 12300.0),
        (-8200.0, 12850.0),
        (-7700.0, 14100.0),
        (-7300.0, 13500.0),
        (-9450.0, 13900.0),
        (-10800.0, 11850.0),
        (-3800.0, 22250.0),
        (-3200.0, 22550.0),
        (8200.0, 18200.0),
        (11400.0, 19500.0),
    ]
    for _ in range(1800):
        if len(shaft_centers) >= 32:
            break
        sx = s_rng.uniform(-48000.0, 42000.0)
        sy = s_rng.uniform(-32000.0, 38000.0)
        if sampler.in_waterway(sx, sy, 2200.0) or sampler.in_open_clearing(sx, sy) or sampler.clearing_weight(sx, sy) > 0.15:
            continue
        if sampler.mask_weight("Woodland", sx, sy) > 0.50 and sampler.slope_deg(sx, sy) < 24.0:
            if all(math.hypot(sx - px, sy - py) > 1500.0 for px, py in shaft_centers):
                shaft_centers.append((sx, sy))

    transforms: List[unreal.Transform] = []
    # /Engine/BasicShapes/Cylinder is 100 cm tall along local Z (diameter 100 cm in XY).
    # Tilt local Z axis along midday sun ray (-38 deg pitch) with broad 3.4-4.8 m diameter so soft
    # Fresnel-faded golden shafts stream organically through canopy gaps without ever reading as laser lines!
    for cx, cy in shaft_centers:
        gz = sampler.height_cm(cx, cy)
        r_sc = s_rng.uniform(3.4, 4.8)
        h_sc = s_rng.uniform(16.0, 20.0)
        rot = unreal.Rotator(
            pitch=-38.0 + s_rng.uniform(-2.0, 2.0),
            yaw=128.0 + s_rng.uniform(-4.0, 4.0),
            roll=0.0,
        )
        transforms.append(
            unreal.Transform(
                location=unreal.Vector(cx, cy, gz + h_sc * 24.0),
                rotation=rot,
                scale=unreal.Vector(r_sc, r_sc, h_sc),
            )
        )
    ism.add_instances(transforms, False, True)
    return len(transforms)


def configure_lighting_and_vfx(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    mi_cloud: unreal.MaterialInstanceConstant,
    mi_night_vis: unreal.MaterialInstanceConstant,
    mi_night_cap: unreal.MaterialInstanceConstant,
) -> None:
    # 1. Sun DirectionalLight (tagged MurimSun — VSM dynamic shadows + ContactShadowLength=0.045)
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
    _set_required_editor_property(sun_c, "contact_shadow_length", 0.045, "DirectionalLight_MurimSun")
    for prop, val in (
        ("cast_volumetric_shadow", True),
        ("volumetric_scattering_intensity", 2.05),
        ("dynamic_shadow_cascades", 3),
        ("dynamic_shadow_distance_movable_light", 45000.0),
        ("far_shadow_cascade_count", 0),
        ("far_shadow_distance", 0.0),
        ("enable_light_shaft_occlusion", True),
        ("enable_light_shaft_bloom", True),
        ("bloom_scale", 0.42),
        ("bloom_max_brightness", 2.40),
        ("bloom_threshold", 0.36),
        ("occlusion_mask_darkness", 0.42),
    ):
        try:
            sun_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 2. Sunlit Canopy Light Shafts (tagged MurimCanopyShafts, toggled at runtime by SunbeamIntensity in Clear Day)
    shaft_count = _spawn_canopy_light_shafts(eas, sampler)

    # 3. Moon DirectionalLight (tagged MurimMoon — pale-silver, LightSourceAngle=1.8 deg per PA-01/ARCH-004)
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
    _set_required_editor_property(moon_c, "light_source_angle", 1.8, "DirectionalLight_MurimMoon")
    for prop, val in (
        ("specular_scale", 3.00),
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

    # 5. SkyLight (PA-05 / ARCH-004: time-sliced real_time_capture=True, LowerHemisphereIsSolidColor=True)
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
    _set_required_editor_property(sl_c, "real_time_capture", True, "SkyLight_HomeValley")
    sl_c.set_intensity(1.28)
    sl_c.set_light_color(unreal.LinearColor(0.78, 0.86, 0.98, 1.0))
    _set_required_editor_property(sl_c, "lower_hemisphere_is_black", True, "SkyLight_HomeValley")
    sl_c.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.17, 0.21, 0.26, 1.0))
    try:
        sl_c.set_editor_property("sky_distance_threshold", 40000.0)
    except Exception:  # noqa: BLE001
        pass
    if hasattr(sl_c, "recapture_sky"):
        sl_c.recapture_sky()

    # 5b. Night Sky Dome (masked IsSky spheres: 100% masked out in Day/Dawn/Dusk; cool silver-slate fill at Night
    #     so real-time SkyLight capture illuminates shadowed Night slopes/banks cleanly for PT-08 & PT-17)
    sky_sphere_sm = EAL.load_asset("/Engine/EngineSky/SM_SkySphere") or EAL.load_asset("/Engine/BasicShapes/Sphere")
    if sky_sphere_sm is not None:
        sphere_rad_cm = max(1.0, float(sky_sphere_sm.get_bounds().box_extent.x))
        vis_scale = 4500000.0 / sphere_rad_cm
        cap_scale = 4300000.0 / sphere_rad_cm
        for dome_label, dome_mat, in_main_pass, in_sky_cap, s_val in (
            ("NightSkyDome_Visible", mi_night_vis, True, False, vis_scale),
            ("NightSkyDome_SkyCaptureFill", mi_night_cap, False, True, cap_scale),
        ):
            dome = eas.spawn_actor_from_class(
                unreal.StaticMeshActor,
                unreal.Vector(0.0, 0.0, 0.0),
                unreal.Rotator(0.0, 0.0, 0.0),
            )
            dome.set_actor_label(dome_label)
            dome.set_folder_path("DL_LightingVFX")
            dome.set_actor_scale3d(unreal.Vector(s_val, s_val, s_val))
            _set_always_loaded(dome)
            dc = dome.static_mesh_component
            _configure_non_shadow_static_mesh(dc, sky_sphere_sm, dome_mat)
            _set_required_editor_property(dc, "render_in_main_pass", in_main_pass, dome_label)
            _set_required_editor_property(dc, "visible_in_real_time_sky_captures", in_sky_cap, dome_label)

    # 6. VolumetricCloud (bound to /Game/Core/M_MurimSkyCloud via MI_SkyCloud_HomeValley)
    #    Keep full volume-shadowed clouds in main pass while skipping redundant per-frame cloud
    #    raymarching inside SkyLight real-time cubemap capture (saves GPU & prevents black Overcast Night occlusion).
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
        vc_c.set_editor_property("tracing_max_distance", 65.0)
        for prop, val in (
            ("view_sample_count_scale", 0.65),
            ("reflection_sample_count_scale", 0.35),
            ("shadow_view_sample_count_scale", 0.40),
            ("shadow_reflection_sample_count_scale", 0.35),
            ("visible_in_real_time_sky_captures", False),
        ):
            try:
                vc_c.set_editor_property(prop, val)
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
        ("volumetric_fog_scattering_distribution", 0.78),
        ("volumetric_fog_extinction_scale", 0.85),
        ("volumetric_fog_distance", 75000.0),
    ):
        try:
            fog_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    # 7b. All 4 contracted tagged LocalFogVolume mist pockets (NaturalPool, UpperGorge, SouthSaddle, SectFlank)
    # VR-P1-03: Broad overlapping multi-tier horizontal shan-shui valley & mountain-flank mist strata framing
    # PT-09-mist (-20000, 14000, yaw=160) smoothly across the mid-far basin and ridges (zero isolated oval blotch!).
    if not hasattr(unreal, "LocalFogVolume"):
        raise RuntimeError("unreal.LocalFogVolume unavailable! Required by DEC-056 / ARCH-004.")
    local_fog_pockets = [
        ("LocalFog_NaturalPool", unreal.Vector(-46000.0, 24000.0, 1400.0), unreal.Vector(780.0, 640.0, 105.0), 0.0, 0.0),
        ("LocalFog_UpperGorge", unreal.Vector(-28000.0, 46000.0, 3400.0), unreal.Vector(760.0, 580.0, 120.0), 0.0, 0.0),
        ("LocalFog_SouthSaddle", unreal.Vector(-82000.0, 34000.0, 3200.0), unreal.Vector(960.0, 780.0, 150.0), 0.0, 0.0),
        ("LocalFog_SectFlank", unreal.Vector(-40000.0, -14000.0, 3200.0), unreal.Vector(760.0, 580.0, 120.0), 0.0, 0.0),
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
                ("height_fog_falloff", 0.65),
                ("fog_albedo", unreal.LinearColor(0.76, 0.84, 0.92, 1.0)),
                ("fog_phase_g", 0.45),
            ):
                try:
                    lfc.set_editor_property(prop, val)
                except Exception:  # noqa: BLE001
                    pass

    # 8. Unbound PostProcessVolume: native floating-point HDR ACES color-grading wheels
    #    (PA-03 / ARCH-004: ColorGradingIntensity=0.0 retiring 8-bit LUT banding; EV100 [+0.35, +2.80])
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
            ("film_slope", 0.88),
            ("override_film_toe", True),
            ("film_toe", 0.53),
            ("override_film_shoulder", True),
            ("film_shoulder", 0.25),
            ("override_color_contrast", True),
            ("color_contrast", unreal.Vector4(1.05, 1.05, 1.05, 1.0)),
            ("override_color_saturation", True),
            ("color_saturation", unreal.Vector4(1.02, 1.02, 1.02, 1.0)),
            ("override_color_saturation_shadows", True),
            ("color_saturation_shadows", unreal.Vector4(0.92, 0.99, 1.05, 1.0)),
            ("override_color_gain_shadows", True),
            ("color_gain_shadows", unreal.Vector4(0.96, 1.00, 1.04, 1.0)),
            ("override_color_gamma_shadows", True),
            ("color_gamma_shadows", unreal.Vector4(0.98, 1.00, 1.03, 1.0)),
            ("override_color_correction_shadows_max", True),
            ("color_correction_shadows_max", 0.12),
            ("override_color_contrast_midtones", True),
            ("color_contrast_midtones", unreal.Vector4(1.02, 1.02, 1.02, 1.0)),
            ("override_color_gain_highlights", True),
            ("color_gain_highlights", unreal.Vector4(1.04, 1.01, 0.96, 1.0)),
            ("override_color_gamma_highlights", True),
            ("color_gamma_highlights", unreal.Vector4(1.01, 1.00, 0.98, 1.0)),
            ("override_color_correction_highlights_min", True),
            ("color_correction_highlights_min", 0.50),
            ("override_bloom_intensity", True),
            ("bloom_intensity", 0.30),
            ("override_bloom_threshold", True),
            ("bloom_threshold", 1.45),
            ("override_ambient_occlusion_intensity", True),
            ("ambient_occlusion_intensity", 0.26),
            ("override_ambient_occlusion_radius", True),
            ("ambient_occlusion_radius", 90.0),
            ("override_vignette_intensity", True),
            ("vignette_intensity", 0.18),
        ]
        for prop, val in pp_props:
            try:
                settings.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass
        _set_required_editor_property(settings, "override_color_grading_intensity", True, "PostProcessVolume_HomeValley")
        _set_required_editor_property(settings, "color_grading_intensity", 0.0, "PostProcessVolume_HomeValley")
        _set_required_editor_property(settings, "override_color_grading_lut", True, "PostProcessVolume_HomeValley")
        _set_required_editor_property(settings, "color_grading_lut", None, "PostProcessVolume_HomeValley")
        ppv.set_editor_property("settings", settings)

    # 9. All 8 Contracted Tagged Native Niagara VFX Actors (ART-009 + ART-019; ZERO legacy 45a5062 actors!)
    # REM1-TA Remediation (VR-P0-01 / VR-P1-03 / VR-P1-05):
    #   - NS_ValleyMist anchored across mid-far basin/flanks (-520 m, +280 m) with wide 180x160 m soft ribbons!
    #   - NS_SpringBlossomPetals anchored directly at sunlit flowering peach-blossom grove (-76 m, +145 m).
    #   - NS_SunlitMotes anchored strictly inside the sunlit woodland/bamboo grove (-96 m, +128 m, terrain + 3.4 m)
    #     with zero frustum relocation (REM1-IMP), keeping bare outer-rim cliffs in PT-06-rim-checks 100% mote-free!
    #   - NS_Fireflies anchored along NW Natural Pool shoreline reed/willow corridor (-374 m, +242 m) paired with
    #     REM1-IMP's wide 78x78 m BoxSize + (9, -9 m) offset so warm amber fireflies glow cleanly in Dusk & Mist Night!
    #   - Rain, Snow, AutumnLeaves, and WindGustStreaks track camera frustum via UMurimTimeWeatherSubsystem.
    mist_z = sampler.height_cm(-52000.0, 28000.0) + 1450.0
    blossom_z = sampler.height_cm(-7600.0, 14500.0) + 640.0
    mote_z = sampler.height_cm(-9600.0, 12800.0) + 340.0
    firefly_z = sampler.pool_water_z + 165.0

    # Weather/night-gated Niagara actors use auto_activate=False so UE 5.8 never hits the Frame-0 PSO precache
    # Skipping CreateSceneProxy() deadlock before DeactivateImmediate(); Activate(false) then calls InitializeSystem()
    # + MarkRenderStateDirty() cleanly on first activation once M_MurimVfxSprite PSOs are ready (VR-P0-01 / VR-P1-03)!
    vfx_defs = [
        ("NS_ValleyMist", "/Game/VFX/NS_ValleyMist", TAG_VALLEY_MIST_VFX, unreal.Vector(-52000.0, 28000.0, mist_z), False),
        ("NS_RainPrecipitation", "/Game/VFX/NS_RainPrecipitation", TAG_RAIN_VFX, unreal.Vector(-15000.0, 0.0, 2400.0), False),
        ("NS_SnowPrecipitation", "/Game/VFX/NS_SnowPrecipitation", TAG_SNOW_VFX, unreal.Vector(-15000.0, 0.0, 2400.0), False),
        ("NS_AutumnLeaves", "/Game/VFX/NS_AutumnLeaves", TAG_AUTUMN_LEAVES_VFX, unreal.Vector(-15000.0, 0.0, 1800.0), False),
        ("NS_SpringBlossomPetals", "/Game/VFX/NS_SpringBlossomPetals", TAG_BLOSSOM_PETALS_VFX, unreal.Vector(-7600.0, 14500.0, blossom_z), True),
        ("NS_SunlitMotes", "/Game/VFX/NS_SunlitMotes", TAG_SUNLIT_MOTES_VFX, unreal.Vector(-9600.0, 12800.0, mote_z), True),
        ("NS_Fireflies", "/Game/VFX/NS_Fireflies", TAG_FIREFLIES_VFX, unreal.Vector(-35800.0, 22800.0, firefly_z), False),
        ("NS_WindGustStreaks", "/Game/VFX/NS_WindGustStreaks", TAG_WIND_GUST_VFX, unreal.Vector(-15000.0, 0.0, 1200.0), True),
    ]
    for label, asset_path, tag, loc, auto_act in vfx_defs:
        ns_asset = _load_required(asset_path)
        n_actor = eas.spawn_actor_from_class(unreal.NiagaraActor, loc, unreal.Rotator(0.0, 0.0, 0.0))
        n_actor.set_actor_label(label)
        n_actor.set_folder_path("DL_LightingVFX")
        n_actor.tags = [tag]
        _set_always_loaded(n_actor)
        nc = n_actor.niagara_component
        nc.set_asset(ns_asset)
        nc.set_editor_property("auto_activate", auto_act)
        try:
            nc.set_editor_property("bounds_scale", 8.0)
        except Exception:  # noqa: BLE001
            pass

    unreal.log(
        f"[ARCH-004] Configured v0.1.2 lighting & VFX: MurimSun (ContactShadowLength=0.045, VSM + 3 CSM + dynamic shafts), "
        f"MurimCanopyShafts ({shaft_count} cards), MurimMoon (LightSourceAngle=1.8 deg, SpecScale=3.0), SkyAtmosphere, "
        f"SkyLight (real_time_capture=True, LowerHemisphereIsSolidColor=True), VolumetricCloud, Volumetric MurimHeightFog + "
        f"4 MurimLocalFog volumes, PostProcessVolume (EV100 [+0.35, +2.80], HDR ACES wheels, ColorGradingIntensity=0.0), "
        f"and all 8 contracted tagged Niagara VFX actors."
    )


def _audit_v012_level_contracts(all_actors: List[unreal.Actor]) -> None:
    """Verify all v0.1.2 ARCH-004 lighting, post-process, shadow, and WPO-cull contracts on saved actors."""
    tree_wpo_labels = {
        "HISMC_SM_Tree_Deciduous_01", "HISMC_SM_Tree_Deciduous_02", "HISMC_SM_Tree_Deciduous_03",
        "HISMC_SM_Tree_Pine_01", "HISMC_SM_Tree_Pine_02",
        "HISMC_SM_Bamboo_Grove_01", "HISMC_SM_Bamboo_Grove_02",
        "HISMC_SM_Tree_Willow_01", "HISMC_SM_Tree_Willow_02",
    }
    flora_wpo_labels = {
        "HISMC_SM_Groundcover_Wildflower_01", "HISMC_SM_Groundcover_Reed_01", "HISMC_SM_Groundcover_Shrub_01",
        "HISMC_SM_Debris_Fern_01", "ISM_SM_Aquatic_WaterLily_01", "ISM_SM_Aquatic_SubmergedRush_01",
    }
    contact_shadow_labels = tree_wpo_labels | {
        "HISMC_SM_Groundcover_Shrub_01",
        "HISMC_SM_Rock_Cliff_01", "HISMC_SM_Rock_Cliff_02",
        "HISMC_SM_Rock_Boulder_01", "HISMC_SM_Rock_Boulder_02",
        "HISMC_SM_Rock_Scree_01", "HISMC_SM_Rock_Scree_02",
        "HISMC_SM_Debris_FallenLog_01", "HISMC_SM_Debris_GroundStone_01", "HISMC_SM_Debris_CobbleScatter_01",
    }

    verified = {"sun": False, "moon": False, "skylight": False, "ppv": False, "landscape_dyn_shadow": 0, "wpo_11k": 0, "wpo_8500": 0, "contact_shadow": 0}
    for actor in all_actors:
        lbl = actor.get_actor_label()
        cls_name = actor.get_class().get_name()
        if cls_name in ("Landscape", "LandscapeStreamingProxy"):
            if not bool(actor.get_editor_property("cast_dynamic_shadow")):
                raise RuntimeError(f"ARCH-004 contract failure: {lbl} cast_dynamic_shadow != True")
            verified["landscape_dyn_shadow"] += 1
        elif lbl == "DirectionalLight_MurimSun":
            csl = float(actor.light_component.get_editor_property("contact_shadow_length"))
            if abs(csl - 0.045) > 1e-4:
                raise RuntimeError(f"ARCH-004 contract failure: MurimSun contact_shadow_length={csl} != 0.045")
            verified["sun"] = True
        elif lbl == "DirectionalLight_MurimMoon":
            lsa = float(actor.light_component.get_editor_property("light_source_angle"))
            if abs(lsa - 1.8) > 1e-3:
                raise RuntimeError(f"ARCH-004 contract failure: MurimMoon light_source_angle={lsa} != 1.8")
            verified["moon"] = True
        elif lbl == "SkyLight_HomeValley":
            slc = actor.light_component
            if not bool(slc.get_editor_property("real_time_capture")):
                raise RuntimeError("ARCH-004 contract failure: SkyLight real_time_capture != True")
            if not bool(slc.get_editor_property("lower_hemisphere_is_black")):
                raise RuntimeError("ARCH-004 contract failure: SkyLight lower_hemisphere_is_black != True")
            verified["skylight"] = True
        elif lbl == "PostProcessVolume_HomeValley":
            st = actor.get_editor_property("settings")
            cgi = float(st.get_editor_property("color_grading_intensity"))
            if abs(cgi) > 1e-5:
                raise RuntimeError(f"ARCH-004 contract failure: PostProcessVolume color_grading_intensity={cgi} != 0.0")
            verified["ppv"] = True
        elif lbl in tree_wpo_labels or lbl in flora_wpo_labels or lbl in contact_shadow_labels:
            comp = actor.get_component_by_class(unreal.InstancedStaticMeshComponent)
            if comp is None:
                raise RuntimeError(f"ARCH-004 contract failure: missing ISM/HISMC on {lbl}")
            if lbl in tree_wpo_labels:
                wpo = int(comp.get_editor_property("world_position_offset_disable_distance"))
                if wpo != 11000:
                    raise RuntimeError(f"ARCH-004 contract failure: {lbl} WPO disable={wpo} != 11000")
                verified["wpo_11k"] += 1
            if lbl in flora_wpo_labels:
                wpo = int(comp.get_editor_property("world_position_offset_disable_distance"))
                if wpo != 8500:
                    raise RuntimeError(f"ARCH-004 contract failure: {lbl} WPO disable={wpo} != 8500")
                verified["wpo_8500"] += 1
            if lbl in contact_shadow_labels:
                if not bool(comp.get_editor_property("cast_contact_shadow")):
                    raise RuntimeError(f"ARCH-004 contract failure: {lbl} cast_contact_shadow != True")
                verified["contact_shadow"] += 1

    if not (verified["sun"] and verified["moon"] and verified["skylight"] and verified["ppv"]):
        raise RuntimeError(f"ARCH-004 contract audit incomplete: {verified}")
    if verified["wpo_11k"] != len(tree_wpo_labels) or verified["wpo_8500"] != len(flora_wpo_labels):
        raise RuntimeError(f"ARCH-004 WPO audit mismatch: {verified}")
    if verified["contact_shadow"] != len(contact_shadow_labels):
        raise RuntimeError(f"ARCH-004 contact-shadow audit mismatch: {verified}")
    unreal.log(f"[ARCH-004] Contract audit PASSED: {verified}")


# ---------------------------------------------------------------------------
# Main Entry
# ---------------------------------------------------------------------------

def main() -> int:
    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))

    unreal.log("[ARCH-004] Starting v0.1.2 / DEC-058 Native 2521x2521 WorldPartition Home Valley assembly...")
    purge_legacy_workarounds()

    sampler = TerrainFieldSampler(bounds_cfg, vars_cfg)
    build_data_layer_assets()
    build_pcg_graphs()
    mi_cloud, mi_night_vis, mi_night_cap = build_lighting_assets()

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

    if not les.new_level(MAP_PATH, is_partitioned_world=True):
        raise RuntimeError(f"Failed to create WorldPartition level {MAP_PATH}")

    world = ues.get_editor_world()
    if world is None:
        raise RuntimeError("Failed to obtain editor UWorld after creating WorldPartition level!")

    # v0.1.2 / ARCH-004 / PA-02: keep ALandscape cast_dynamic_shadow=True (VSM stabilized via 4096 pages + WPO disable)
    build_native_landscape_and_horizon(world, eas, sampler, landscape_cast_dynamic_shadow=True)
    mount_water_meshes(eas, vars_cfg, sampler)
    scatter_valley_biomes(eas, sampler, vars_cfg)
    configure_lighting_and_vfx(eas, sampler, mi_cloud, mi_night_vis, mi_night_cap)

    if not les.save_current_level():
        raise RuntimeError(f"Failed to save level {MAP_PATH}")
    les.save_all_dirty_levels()

    # Verify zero legacy assets/actors remain and all required actors exist
    for legacy in LEGACY_WORKAROUND_ASSETS:
        if EAL.does_asset_exist(legacy):
            raise RuntimeError(f"Legacy workaround asset still exists after assembly: {legacy}")

    all_actors = eas.get_all_level_actors()
    _audit_v012_level_contracts(all_actors)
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
        f"[ARCH-004] SUCCESS: Assembled & saved WorldPartition {MAP_PATH} "
        f"(actors={len(all_actors)}, landscapes={len(landscapes)}, proxies={len(proxies)}, "
        f"rvt_vols={len(rvt_vols)}, local_fogs={len(local_fogs)}, niagara={len(niagara_actors)})."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[ARCH-004] FATAL: {exc}")
        raise
