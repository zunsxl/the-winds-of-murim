#!/usr/bin/env python3
"""Headless UE 5.8 Home Valley World Assembly Script (v0.1.4 / ARCH-006 / PC-04 / DEC-064..DEC-066).

Idempotently builds and saves (100% inside ARCH-006 Owns boundaries):
  - WorldPartition OFPA Level /Game/Maps/L_HomeValley
    (Content/Maps/L_HomeValley.umap, Content/__ExternalActors__/Maps/L_HomeValley/,
     Content/__ExternalObjects__/Maps/L_HomeValley/)
  - Native 2521x2521 (1.0 m XY, ZScale=100.0, 20x20 components, 5x5 proxies)
    WorldPartition ALandscape (cast_dynamic_shadow=True) imported via
    unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(...) from
    v0.1.4 dendritic Staging/Terrain/T_HomeValley_H16.png and all 5 biome weightmasks
    (Meadow, Bench, Rock, Woodland, Streambed), bound to /Game/Core/M_MurimLandscape
    (Substrate + LB_HEIGHT_BLEND + triplanar steep slopes + opaque 3D geometry
    LGT_MeadowGrass/LGT_ClearingTurf + RVT_HomeValley_{Surface,Height} tile_count=9/8)
    and MurimTerrain collision.
  - 2 aligned RuntimeVirtualTextureVolume actors (RVT_HomeValley_Surface,
    RVT_HomeValley_Height) covering the 2520 m valley.
  - Single 3-tier overlapping distant mountain peak ring SM_HorizonRidgeRing (760 m)
    plus drifting distant perimeter ridge cloud-banks SM_RidgeCloudBank_01.
  - DataLayerAsset definitions under /Game/Maps/L_HomeValley/DataLayers/:
    DL_TerrainWater, DL_FoliageRocks, DL_LightingVFX.
  - Exact 1:1 world-aligned water meshes:
    SM_StreamRibbon_01 (MI_Water_Stream) & SM_NaturalPool_01 (MI_Water_Pool)
    with zero terrain poke-through.
  - All 8 LIVE executed UE 5.8 PCGGraph assets under /Game/Environment/PCG/ paired
    with 8 deterministic APCGVolume actors (Seed=20260101):
      1. PCG_ValleyDeciduous   (2.8 m Poisson pruning, 2-slot Bark+Foliage, CPD1=1.0 on _03)
      2. PCG_MountainPines     (2.4 m Poisson pruning, 2-slot Bark+Foliage, upper slopes/gorge)
      3. PCG_BambooGroves      (1.8 m Poisson pruning, 2-slot Bark+Foliage, hollows & stream bends)
      4. PCG_WeepingWillows    (2.8 m Poisson pruning, 2-slot Bark+Foliage, stream/pool ecocline)
      5. PCG_ValleyGroundcover (parent-child drip-line shrubs, sunlit meadow wildflowers,
                                shoreline reeds ONLY — zero grass/clearing turf per DEC-056!)
      6. PCG_RocksOutcrops     (all 6 Nanite cliff/boulder/scree variants, >34 deg karst cliff
                                cladding, 1.6 m boulder pruning, MurimTerrain collision, MDF foam)
      7. PCG_WoodlandDebris    (shaded ferns, slope-aligned fallen logs w/ MurimTerrain collision,
                                mossy ground stones under MurimMotherTrees, shoreline cobbles)
      8. PCG_AquaticFlora      (calm Natural Pool cove floating water-lilies & submerged rushes)
    All 8 PCG graphs wire live v0.2.0-ready MurimClearingExclude PCGDifference subtraction
    (verified by downstream T-ENG-19) and bake serialized HISMC/ISM instances in-editor via
    PCGWorldPartitionBuilder, then lock bActivated=False & GenerationTrigger=GenerateOnDemand
    so packaged builds incur ZERO BeginPlay hitching.
  - Lighting, atmosphere & VFX rig:
    MurimSun (ContactShadowLength=0.045, VSM + 3 CSM + shafts), sun-tracked MurimCanopyShafts,
    MurimMoon (1.8 deg Night water reflection), SkyAtmosphere, Movable real_time_capture=True
    SkyLight (LowerHemisphereIsSolidColor=True), VolumetricCloud, Volumetric MurimHeightFog +
    4 tagged MurimLocalFog pockets, HDR ACES PostProcessVolume (ColorGradingIntensity=0.0,
    EV100 [+0.35, +2.80]), and all 8 contracted tagged native Niagara VFX actors.

Execution (3 deterministic headless steps from repo root, GPU RHI without -nullrhi):
  Step 1 (Build level, Landscape, water, guides, 8 PCGGraphs, 8 APCGVolumes, lighting & VFX):
    "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
      -ExecutePythonScript="tools/ue_import/assemble_home_valley.py" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput

  Step 2a (Execute Pass-1 parent & independent PCG graphs via PCGWorldPartitionBuilder):
    "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject /Game/Maps/L_HomeValley \
      -run=WorldPartitionBuilderCommandlet -Builder=PCGWorldPartitionBuilder \
      -AllowCommandletRendering -GenerateComponentEditingModeNormal=true \
      -OneComponentAtATime=true \
      -IncludeGraphNames="PCG_ValleyDeciduous;PCG_MountainPines;PCG_BambooGroves;PCG_WeepingWillows;PCG_RocksOutcrops;PCG_AquaticFlora" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput

  Step 2b (Execute Pass-2 child PCG graphs consuming MurimMotherTrees):
    "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject /Game/Maps/L_HomeValley \
      -run=WorldPartitionBuilderCommandlet -Builder=PCGWorldPartitionBuilder \
      -AllowCommandletRendering -GenerateComponentEditingModeNormal=true \
      -OneComponentAtATime=true \
      -IncludeGraphNames="PCG_ValleyGroundcover;PCG_WoodlandDebris" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput

  Step 3 (Audit baked HISMC/ISM budgets, 2-slot materials, MurimTerrain collision, lock bActivated=False & save):
    MURIM_ASSEMBLE_STAGE=finalize "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
      -ExecutePythonScript="tools/ue_import/assemble_home_valley.py" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import struct
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import unreal

_SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = _SCRIPT_DIR.parents[1]
for _p in (_SCRIPT_DIR, _SCRIPT_DIR.parent, REPO_ROOT / "quality-gates"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from gates.art_quality_gate import read_grayscale_png as _read_png_grayscale  # noqa: E402
from terrain_spline import catmull_rom_samples as _catmull_rom_samples  # noqa: E402
from ue_common import load_or_create_asset as _load_or_create, save_asset as _save_asset  # noqa: E402

EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary

MAP_PATH = "/Game/Maps/L_HomeValley"
MAP_ASSETS_DIR = "/Game/Maps/L_HomeValley"
DATA_LAYERS_DIR = "/Game/Maps/L_HomeValley/DataLayers"
PCG_DIR = "/Game/Environment/PCG"
LIGHTING_DIR = "/Game/Environment/Lighting"

PCG_FIXED_SEED = 20260101

BIOME_LAYERS = ["Meadow", "Bench", "Rock", "Woodland", "Streambed"]
AUX_LAYERS = ("ClearingTurf", "Puddle", "Flow", "Cavity", "Talus")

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

# PCG Spatial Guide & Exclusion Tags
TAG_CLEARING_EXCLUDE = "MurimClearingExclude"  # v0.2.0 building footprint exclusion (T-ENG-19)
TAG_MOTHER_TREES = "MurimMotherTrees"
TAG_STREAM_SPLINE = "MurimStreamSpline"
TAG_STREAM_LOWER_SPLINE = "MurimStreamLowerSpline"
TAG_UPPER_GORGE_SPLINE = "MurimUpperGorgeSpline"
TAG_POOL_SPLINE = "MurimPoolSpline"
TAG_POOL_WILLOW_SPLINE = "MurimPoolWillowSpline"
TAG_WILLOW_GROVE_ZONE = "MurimWillowGroveZone"
TAG_REED_POCKET_ZONE = "MurimReedPocketZone"
TAG_POOL_REED_SPLINE = "MurimPoolReedSpline"
TAG_POOL_CALM_SPLINE = "MurimPoolCalmSpline"
TAG_WATERWAY_EXCLUDE = "MurimWaterwayExclude"
TAG_NATURAL_CLEARING = "MurimNaturalClearing"
TAG_BLOSSOM_GROVE_ZONE = "MurimBlossomGroveZone"
TAG_STREAM_BOULDERS_ZONE = "MurimStreamBouldersZone"
TAG_WOODLAND_DEBRIS_ZONE = "MurimWoodlandDebrisZone"
TAG_GORGE_CLIFF_ZONE = "MurimGorgeCliffZone"
TAG_BENCH_RIM_PINE_ZONE = "MurimBenchRimPineZone"
TAG_BAMBOO_GROVE_ZONE = "MurimBambooGroveZone"
TAG_WILDFLOWER_DRIFT_ZONE = "MurimWildflowerDriftZone"

PCG_GRAPH_NAMES = (
    "PCG_ValleyDeciduous",
    "PCG_MountainPines",
    "PCG_BambooGroves",
    "PCG_WeepingWillows",
    "PCG_ValleyGroundcover",
    "PCG_RocksOutcrops",
    "PCG_WoodlandDebris",
    "PCG_AquaticFlora",
)

# Expected height (m) for unit-scale sanity validation of every contracted mesh
MESH_EXPECTED_HEIGHT_M: Dict[str, float] = {
    "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01": 14.5,
    "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02": 12.0,
    "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03": 10.5,
    "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01": 16.5,
    "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02": 13.0,
    "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01": 13.5,
    "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02": 11.0,
    "/Game/Environment/Assets/Foliage/SM_Tree_Willow_01": 12.5,
    "/Game/Environment/Assets/Foliage/SM_Tree_Willow_02": 10.0,
    "/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01": 0.48,
    "/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01": 1.50,
    "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01": 1.20,
    "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01": 20.0,
    "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02": 14.0,
    "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01": 3.2,
    "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02": 1.9,
    "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01": 3.5,
    "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02": 2.2,
    "/Game/Environment/Assets/Debris/SM_Debris_Fern_01": 0.65,
    "/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01": 0.75,
    "/Game/Environment/Assets/Debris/SM_Debris_GroundStone_01": 0.55,
    "/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01": 0.28,
    "/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01": 0.22,
    "/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01": 0.75,
}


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

        self.aux_masks: Dict[str, bytes] = {}
        for aux_zone in AUX_LAYERS:
            aux_path = terrain_dir / f"T_HomeValley_Mask_{aux_zone}.png"
            if not aux_path.is_file():
                raise RuntimeError(f"Required terrain mask missing: {aux_path.name}")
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

        dense = _catmull_rom_samples(vars_cfg["streamWaypointsMeters"], samples_per_seg=12)
        self.stream_dense_m = dense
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

    def pool_norm_radius(self, x_cm: float, y_cm: float) -> float:
        dx = x_cm - self.pool_cx
        dy = y_cm - self.pool_cy
        rxp = dx * self._pool_cos - dy * self._pool_sin
        ryp = dx * self._pool_sin + dy * self._pool_cos
        ang = math.atan2(ryp / self.pool_ry, rxp / self.pool_rx)
        wobble = 1.0 + 0.05 * math.sin(ang * 3.0 + 0.5) + 0.03 * math.cos(ang * 5.0 - 0.8)
        return math.hypot(rxp / self.pool_rx, ryp / self.pool_ry) / wobble

    def pool_boundary_point(self, ang_rad: float, radius_scale: float = 1.0) -> Tuple[float, float]:
        wobble = 1.0 + 0.05 * math.sin(ang_rad * 3.0 + 0.5) + 0.03 * math.cos(ang_rad * 5.0 - 0.8)
        rxp = math.cos(ang_rad) * self.pool_rx * wobble * radius_scale
        ryp = math.sin(ang_rad) * self.pool_ry * wobble * radius_scale
        dx = rxp * self._pool_cos + ryp * self._pool_sin
        dy = -rxp * self._pool_sin + ryp * self._pool_cos
        return self.pool_cx + dx, self.pool_cy + dy

    def stream_query(self, x_cm: float, y_cm: float) -> Tuple[float, float, float]:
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
        if self.pool_norm_radius(x_cm, y_cm) <= 1.0 + (bank_margin_cm / max(1.0, self.pool_ry)):
            return True
        dist_cm, hw_cm, _ = self.stream_query(x_cm, y_cm)
        return dist_cm <= (hw_cm + bank_margin_cm)

    def in_open_clearing(self, x_cm: float, y_cm: float) -> bool:
        if self.aux_weight("ClearingTurf", x_cm, y_cm) > 0.30:
            return True
        if math.hypot(x_cm - (-15000.0), y_cm) < 4200.0:
            return True
        if math.hypot((x_cm + 25000.0) / 26500.0, (y_cm + 24500.0) / 24500.0) < 1.0:
            return True
        if math.hypot((x_cm + 26500.0) / 23500.0, (y_cm - 43500.0) / 17000.0) < 1.0:
            return True
        return False


# ---------------------------------------------------------------------------
# Asset & World Helpers
# ---------------------------------------------------------------------------

def _set_required_editor_property(obj, prop: str, val, label: str) -> None:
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
    if hasattr(unreal, "ShadowCacheInvalidationBehavior"):
        try:
            comp.set_editor_property(
                "shadow_cache_invalidation_behavior",
                unreal.ShadowCacheInvalidationBehavior.STATIC,
            )
        except Exception:  # noqa: BLE001
            pass


def _load_required(path: str):
    obj = EAL.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required asset missing: {path} (run ARCH-003..005 import & build_materials_vfx first)")
    return obj


def _set_always_loaded(actor: unreal.Actor) -> None:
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
    bounds = sm.get_bounds()
    full_h_m = (2.0 * float(bounds.box_extent.z)) / 100.0
    if expected_height_m > 0.0 and full_h_m > expected_height_m * 10.0:
        raise RuntimeError(
            f"Upstream 100x import scale bug on {sm.get_name()}: "
            f"bounds height={full_h_m:.2f} m vs expected={expected_height_m:.2f} m!"
        )
    return 1.0


def build_night_sky_dome_material() -> unreal.Material:
    """Build unlit masked IsSky material in Content/Environment/Lighting/ for Night real-time SkyLight fill."""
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

    # AR-P0-04: Deep neutral silver-slate Night sky gradient (zero pale-grey washout behind clouds!)
    col_horizon = _expr(unreal.MaterialExpressionConstant3Vector, -520, 420)
    col_horizon.set_editor_property("constant", unreal.LinearColor(0.14, 0.175, 0.23, 1.0))
    col_zenith = _expr(unreal.MaterialExpressionConstant3Vector, -520, 560)
    col_zenith.set_editor_property("constant", unreal.LinearColor(0.055, 0.075, 0.115, 1.0))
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

    unreal.log(f"[ARCH-006] Legacy & OFPA cleanup complete (removed={removed}).")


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
    unreal.log(f"[ARCH-006] Built Data Layer assets under {DATA_LAYERS_DIR}.")


# ---------------------------------------------------------------------------
# 2. Native 2521x2521 WorldPartition ALandscape, 2 RVT Volumes, Single 3-Tier
#    SM_HorizonRidgeRing (760 m) & Drifting SM_RidgeCloudBank_01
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
    unreal.log(f"[ARCH-006] Bound {len(rvt_assets)} RuntimeVirtualTexture volumes across Home Valley.")

    if max_proxy_z_ext < 500.0:
        raise RuntimeError(
            f"Native ALandscape heightmap merged flat (max_proxy_z_ext={max_proxy_z_ext:.1f} cm < 500 cm). "
            f"Run assemble_home_valley.py with GPU RHI (omit -nullrhi) so UE 5.8 Landscape edit layers composite."
        )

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
        f"[ARCH-006] Imported native 2521x2521 WorldPartition ALandscape ({landscape.get_actor_label()}, "
        f"{proxy_count} proxies, M_MurimLandscape, {COLLISION_PROFILE_TERRAIN}, "
        f"cast_dynamic_shadow={landscape_cast_dynamic_shadow})."
    )

    sm_horizon = _load_required("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing")
    mi_horizon = _load_required("/Game/Environment/Assets/Ground/MI_HorizonRidge")
    h_scale = _mesh_unit_scale(sm_horizon, 760.0)
    horizon_actor = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(0.0, 0.0, -1200.0),
        unreal.Rotator(pitch=0.0, yaw=26.0, roll=0.0),
    )
    horizon_actor.set_actor_label("SM_HorizonRidgeRing")
    horizon_actor.set_folder_path("DL_TerrainWater")
    horizon_actor.set_actor_scale3d(unreal.Vector(h_scale, h_scale, h_scale * 0.80))
    _set_always_loaded(horizon_actor)
    _configure_non_shadow_static_mesh(horizon_actor.static_mesh_component, sm_horizon, mi_horizon)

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
    rc_ism = unreal.new_object(unreal.InstancedStaticMeshComponent, outer=rc_actor, name="ISM_RidgeCloudBank")
    rc_ism.set_static_mesh(sm_rcloud)
    rc_ism.set_material(0, mi_rcloud)
    rc_ism.set_collision_profile_name("NoCollision")
    rc_ism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    rc_ism.set_editor_property("cast_shadow", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            rc_ism.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    rc_actor.set_editor_property("root_component", rc_ism)
    if hasattr(rc_actor, "add_instance_component"):
        rc_actor.add_instance_component(rc_ism)

    rc_rng = random.Random(20260108)
    rc_transforms: List[unreal.Transform] = []
    curated_ridge_clouds = [
        (156.0, 1420.0, 228.0, 1.38, 1.15, 1.22),
        (165.0, 1780.0, 272.0, 1.48, 1.20, 1.28),
        (152.0, 2180.0, 338.0, 1.58, 1.25, 1.35),
        (134.0, 1820.0, 305.0, 1.40, 1.15, 1.20),
        (22.0, 1440.0, 245.0, 1.42, 1.18, 1.24),
        (16.0, 1860.0, 305.0, 1.45, 1.20, 1.28),
        (36.0, 2150.0, 355.0, 1.55, 1.25, 1.35),
        (64.0, 1780.0, 320.0, 1.38, 1.15, 1.22),
        (-26.0, 1740.0, 308.0, 1.48, 1.20, 1.28),
        (-12.0, 2380.0, 385.0, 1.65, 1.30, 1.40),
        (-52.0, 1680.0, 305.0, 1.35, 1.15, 1.22),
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
        f"[ARCH-006] Placed single 3-tier SM_HorizonRidgeRing, {len(rc_transforms)} SM_RidgeCloudBank_01 ribbons, "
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
    if not hasattr(unreal, "ProceduralMeshLibrary"):
        return
    verts, _tris, _norms, _uvs, _tangs = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(sm, 0, 0)
    if not verts:
        return
    xf = actor.get_actor_transform()
    interior_checked = 0
    interior_pokes = 0
    min_clearance_cm = 1e9

    for v in verts:
        wp = xf.transform_location(v)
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
        f"[ARCH-006] Water alignment audit ({label}): checked={interior_checked}, "
        f"interior_pokes={interior_pokes}, min_clearance={min_clearance_cm:.1f} cm."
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
    _configure_non_shadow_static_mesh(stream_actor.static_mesh_component, sm_stream, mi_stream, reverse_culling=False)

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
    pool_swapped_xy = float(p_ext.y) > float(p_ext.x) * 2.0
    pool_rot = unreal.Rotator(pitch=0.0, yaw=-90.0, roll=0.0) if pool_swapped_xy else unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
    pool_vec_scale = (
        unreal.Vector(p_scale, -p_scale, p_scale)
        if pool_swapped_xy
        else unreal.Vector(p_scale, p_scale, p_scale)
    )

    pool_actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, pool_loc, pool_rot)
    pool_actor.set_actor_label("SM_NaturalPool_01")
    pool_actor.set_folder_path("DL_TerrainWater")
    pool_actor.set_actor_scale3d(pool_vec_scale)
    _set_always_loaded(pool_actor)
    _configure_non_shadow_static_mesh(pool_actor.static_mesh_component, sm_pool, mi_pool, reverse_culling=False)

    _verify_water_clearance("SM_StreamRibbon_01", sm_stream, stream_actor, sampler, is_pool=False)
    _verify_water_clearance("SM_NaturalPool_01", sm_pool, pool_actor, sampler, is_pool=True)

    unreal.log(
        f"[ARCH-006] Mounted SM_StreamRibbon_01@({stream_cx_cm:.1f},{stream_cy_cm:.1f},{stream_z_cm:.1f}) "
        f"& SM_NaturalPool_01@({pool_loc.x:.1f},{pool_loc.y:.1f},{pool_loc.z:.1f})."
    )


# ---------------------------------------------------------------------------
# 4. UE 5.8 Live PCG Graph Builder Helpers (PC-04 / DEC-066)
# ---------------------------------------------------------------------------

def _sel_in(expr: str) -> unreal.PCGAttributePropertyInputSelector:
    sel = unreal.PCGAttributePropertyInputSelector()
    sel.import_text(f"PCGBegin({expr})PCGEnd")
    return sel


def _sel_out(expr: str) -> unreal.PCGAttributePropertyOutputSelector:
    sel = unreal.PCGAttributePropertyOutputSelector()
    sel.import_text(f"PCGBegin({expr})PCGEnd")
    return sel


def _sel_prop(expr: str) -> unreal.PCGAttributePropertySelector:
    sel = unreal.PCGAttributePropertySelector()
    sel.import_text(f"PCGBegin({expr})PCGEnd")
    return sel


def _make_threshold_struct(val: float, inclusive: bool = True) -> unreal.PCGAttributeFilterThresholdSettings:
    th = unreal.PCGAttributeFilterThresholdSettings()
    th.import_text(
        f"(bInclusive={'True' if inclusive else 'False'},bUseConstantThreshold=True,"
        f"bUseSpatialQuery=False,AttributeTypes=(Type=Double,DoubleValue={val:.6f},FloatValue={val:.6f}))"
    )
    return th


def _make_mesh_descriptor(
    mesh_path: str,
    *,
    use_hism: bool,
    cull_start_cm: int,
    cull_end_cm: int,
    collision_profile: str,
    cast_shadow: bool,
    cast_contact_shadow: bool,
    wpo_disable_distance_cm: int,
    affect_indirect: bool = False,
    affect_distance_field: bool = False,
    visible_in_reflections: bool = True,
    override_material_path: str | None = None,
) -> unreal.PCGSoftISMComponentDescriptor:
    """Build a fully configured UE 5.8 PCGSoftISMComponentDescriptor.

    IMPORTANT (v0.1.4 2-slot trees): Pass override_material_path=None so native 2-slot
    UStaticMesh bindings (Slot 0 = MI_Bark_*, Slot 1 = MI_Foliage_*) are preserved!
    """
    sm = _load_required(mesh_path)
    exp_h = MESH_EXPECTED_HEIGHT_M.get(mesh_path, 0.0)
    if exp_h > 0.0:
        _mesh_unit_scale(sm, exp_h)

    comp_cls_path = (
        "/Script/CoreUObject.Class'/Script/Engine.HierarchicalInstancedStaticMeshComponent'"
        if use_hism
        else "/Script/CoreUObject.Class'/Script/Engine.InstancedStaticMeshComponent'"
    )
    sm_obj_path = sm.get_path_name()

    if override_material_path:
        mat = _load_required(override_material_path)
        override_str = f'("{mat.get_path_name()}")'
    else:
        override_str = ""

    if collision_profile == COLLISION_PROFILE_TERRAIN:
        body_str = (
            '(ObjectType=ECC_WorldStatic,CollisionEnabled=QueryOnly,'
            'CollisionProfileName="MurimTerrain",'
            'CollisionResponses=(ResponseArray=((Channel="MurimTerrain",Response=ECR_Block))))'
        )
    else:
        body_str = (
            '(ObjectType=ECC_WorldStatic,CollisionEnabled=NoCollision,'
            'CollisionProfileName="NoCollision",'
            'CollisionResponses=(ResponseArray=((Channel="Visibility",Response=ECR_Ignore),(Channel="Camera",Response=ECR_Ignore))))'
        )

    shadow_cache_str = "Static" if wpo_disable_distance_cm == 0 else "Auto"
    eval_wpo_str = "True" if wpo_disable_distance_cm > 0 else "False"

    desc_text = (
        f'(StaticMesh="{sm_obj_path}",'
        f'OverrideMaterials={override_str},'
        f'ComponentClass="{comp_cls_path}",'
        f'Mobility=Static,'
        f'BodyInstance={body_str},'
        f'InstanceStartCullDistance={int(cull_start_cm)},'
        f'InstanceEndCullDistance={int(cull_end_cm)},'
        f'bCastShadow={"True" if cast_shadow else "False"},'
        f'bCastDynamicShadow={"True" if cast_shadow else "False"},'
        f'bCastStaticShadow={"True" if cast_shadow else "False"},'
        f'bCastFarShadow=False,'
        f'bCastContactShadow={"True" if cast_contact_shadow else "False"},'
        f'bAffectDynamicIndirectLighting={"True" if affect_indirect else "False"},'
        f'bAffectDistanceFieldLighting={"True" if affect_distance_field else "False"},'
        f'bVisibleInReflections={"True" if visible_in_reflections else "False"},'
        f'bVisibleInRayTracing={"True" if visible_in_reflections else "False"},'
        f'bUseDefaultCollision=False,'
        f'bGenerateOverlapEvents=False,'
        f'bEvaluateWorldPositionOffset={eval_wpo_str},'
        f'WorldPositionOffsetDisableDistance={int(wpo_disable_distance_cm)},'
        f'ShadowCacheInvalidationBehavior={shadow_cache_str})'
    )
    desc = unreal.PCGSoftISMComponentDescriptor()
    desc.import_text(desc_text)
    # Explicitly enforce affect_distance_field_lighting in case UE 5.8 struct defaults ignore import_text bitfields (VR2-P1-02a)
    for _prop in ("affect_distance_field_lighting",):
        try:
            desc.set_editor_property(_prop, bool(affect_distance_field))
        except Exception:  # noqa: BLE001
            pass
    return desc


class _PCGBuilder:
    """Ergonomic, deterministic node & edge builder for UE 5.8 UPCGGraph assets."""

    def __init__(self, graph: unreal.PCGGraph, seed_base: int) -> None:
        self.g = graph
        self._seed = seed_base
        self._x = -1200
        self._y = 0

    def next_seed(self) -> int:
        self._seed += 137
        return self._seed

    def add(self, cls, x: int | None = None, y: int | None = None):
        node, st = self.g.add_node_of_type(cls)
        if x is not None and y is not None:
            try:
                node.set_node_position(x, y)
            except Exception:  # noqa: BLE001
                pass
        try:
            st.set_editor_property("seed", self.next_seed())
        except Exception:  # noqa: BLE001
            pass
        return node, st

    def edge(self, src_node, src_pin: str, dst_node, dst_pin: str) -> None:
        self.g.add_edge(src_node, src_pin, dst_node, dst_pin)

    def get_landscape(self, x: int = -1400, y: int = 0):
        node, st = self.add(unreal.PCGGetLandscapeSettings, x, y)
        lp = unreal.PCGLandscapeDataProps()
        lp.set_editor_property("get_layer_weights", True)
        lp.set_editor_property("get_height_only", False)
        st.set_editor_property("sampling_properties", lp)
        st.set_editor_property("unbounded", True)
        st.set_editor_property("track_actors_only_within_bounds", False)
        st.set_editor_property("components_must_overlap_self", False)
        return node

    def get_actors_by_tag(
        self,
        tag: str,
        *,
        mode=None,
        use_spline_node: bool = False,
        x: int = -1400,
        y: int = 300,
    ):
        cls = unreal.PCGGetSplineSettings if use_spline_node else unreal.PCGDataFromActorSettings
        node, st = self.add(cls, x, y)
        sel = unreal.PCGActorSelectorSettings()
        sel.set_editor_property("actor_filter", unreal.PCGActorFilter.ALL_WORLD_ACTORS)
        sel.set_editor_property("actor_selection", unreal.PCGActorSelection.BY_TAG)
        sel.set_editor_property("actor_selection_tag", tag)
        sel.set_editor_property("select_multiple", True)
        sel.set_editor_property("must_overlap_self", False)
        st.set_editor_property("actor_selector", sel)
        st.set_editor_property("track_actors_only_within_bounds", False)
        st.set_editor_property("components_must_overlap_self", False)
        if mode is not None:
            st.set_editor_property("mode", mode)
        return node

    def surface_sampler(
        self,
        landscape_node,
        pts_per_m2: float,
        looseness: float = 1.0,
        point_extents: float = 100.0,
        x: int = -1100,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGSurfaceSamplerSettings, x, y)
        st.set_editor_property("points_per_squared_meter", float(pts_per_m2))
        st.set_editor_property("looseness", float(looseness))
        st.set_editor_property("point_extents", unreal.Vector(point_extents, point_extents, point_extents))
        st.set_editor_property("unbounded", False)
        self.edge(landscape_node, "Out", node, "Surface")
        return node

    def spline_sampler_on_spline(
        self,
        spline_node,
        distance_cm: float,
        unbounded: bool = True,
        x: int = -1100,
        y: int = 300,
    ):
        node, st = self.add(unreal.PCGSplineSamplerSettings, x, y)
        params = unreal.PCGSplineSamplerParams()
        params.set_editor_property("dimension", unreal.PCGSplineSamplingDimension.ON_SPLINE)
        params.set_editor_property("mode", unreal.PCGSplineSamplingMode.DISTANCE)
        params.set_editor_property("distance_increment", float(distance_cm))
        params.set_editor_property("unbounded", unbounded)
        st.set_editor_property("sampler_params", params)
        self.edge(spline_node, "Out", node, "Spline")
        return node

    def spline_sampler_interior(
        self,
        spline_node,
        spacing_cm: float,
        unbounded: bool = True,
        x: int = -1100,
        y: int = 300,
    ):
        node, st = self.add(unreal.PCGSplineSamplerSettings, x, y)
        params = unreal.PCGSplineSamplerParams()
        params.set_editor_property("dimension", unreal.PCGSplineSamplingDimension.ON_INTERIOR)
        params.set_editor_property("interior_sample_spacing", float(spacing_cm))
        params.set_editor_property("interior_border_sample_spacing", float(spacing_cm))
        params.set_editor_property("unbounded", unbounded)
        st.set_editor_property("sampler_params", params)
        self.edge(spline_node, "Out", node, "Spline")
        return node

    def project_onto_landscape(
        self,
        src_node,
        landscape_node,
        *,
        project_rotations: bool = False,
        src_pin: str = "Out",
        x: int = -850,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGProjectionSettings, x, y)
        pp = unreal.PCGProjectionParams()
        pp.import_text(
            f"(bProjectPositions=True,bProjectRotations={'True' if project_rotations else 'False'},"
            "bProjectScales=False,ColorBlendMode=SourceValue,AttributeList=\"\","
            "AttributeMode=ExcludeAttributes,AttributeMergeOperation=TargetValue,TagMergeOperation=Source)"
        )
        st.set_editor_property("projection_params", pp)
        self.edge(src_node, src_pin, node, "In")
        self.edge(landscape_node, "Out", node, "Projection Target")
        return node

    def filter_attr(
        self,
        src_node,
        attr: str,
        op,
        threshold: float,
        *,
        src_pin: str = "Out",
        warn_missing: bool = False,
        x: int = -700,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGPointFilterSettings, x, y)
        st.set_editor_property("target_attribute", _sel_in(attr))
        st.set_editor_property("operator", op)
        st.set_editor_property("use_constant_threshold", True)
        st.set_editor_property("warn_on_data_missing_attribute", warn_missing)
        c = unreal.PCGMetadataTypesConstantStruct()
        c.import_text(f"(Type=Double,DoubleValue={threshold:.6f},FloatValue={threshold:.6f})")
        st.set_editor_property("attribute_types", c)
        self.edge(src_node, src_pin, node, "In")
        return node

    def filter_range(
        self,
        src_node,
        attr: str,
        min_val: float,
        max_val: float,
        *,
        src_pin: str = "Out",
        warn_missing: bool = False,
        x: int = -550,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGPointFilterRangeSettings, x, y)
        st.set_editor_property("target_attribute", _sel_in(attr))
        st.set_editor_property("min_threshold", _make_threshold_struct(min_val, inclusive=True))
        st.set_editor_property("max_threshold", _make_threshold_struct(max_val, inclusive=True))
        st.set_editor_property("warn_on_data_missing_attribute", warn_missing)
        self.edge(src_node, src_pin, node, "In")
        return node

    def slope_filter(
        self,
        src_node,
        min_deg: float,
        max_deg: float,
        *,
        src_pin: str = "Out",
        x: int = -400,
        y: int = 0,
    ):
        """Filter points strictly by surface slope [min_deg, max_deg] using PCGNormalToDensity."""
        n2d, n2d_st = self.add(unreal.PCGNormalToDensitySettings, x, y)
        n2d_st.set_editor_property("normal", unreal.Vector(0.0, 0.0, 1.0))
        n2d_st.set_editor_property("offset", 0.0)
        n2d_st.set_editor_property("strength", 1.0)
        n2d_st.set_editor_property("density_mode", unreal.PCGNormalToDensityMode.SET)
        self.edge(src_node, src_pin, n2d, "In")

        # dot(N, Up) = cos(slope_deg); steeper slope => smaller cos
        lo_cos = max(0.0, math.cos(math.radians(max_deg)))
        hi_cos = min(1.0, math.cos(math.radians(min_deg)))
        df, df_st = self.add(unreal.PCGDensityFilterSettings, x + 150, y)
        df_st.set_editor_property("lower_bound", lo_cos)
        df_st.set_editor_property("upper_bound", hi_cos)
        self.edge(n2d, "Out", df, "In")
        return df

    def density_thin(
        self,
        src_node,
        keep_fraction: float,
        *,
        src_pin: str = "Out",
        x: int = -200,
        y: int = 0,
    ):
        """Deterministically thin points to ~keep_fraction via PCGAttributeNoise + PCGDensityFilter."""
        noise, nst = self.add(unreal.PCGAttributeNoiseSettings, x, y)
        nst.set_editor_property("input_source", _sel_in("$Density"))
        nst.set_editor_property("output_target", _sel_out("$Density"))
        nst.set_editor_property("mode", unreal.PCGAttributeNoiseMode.SET)
        nst.set_editor_property("noise_min", 0.0)
        nst.set_editor_property("noise_max", 1.0)
        self.edge(src_node, src_pin, noise, "In")

        df, dst = self.add(unreal.PCGDensityFilterSettings, x + 150, y)
        dst.set_editor_property("lower_bound", max(0.0, 1.0 - keep_fraction))
        dst.set_editor_property("upper_bound", 1.0)
        self.edge(noise, "Out", df, "In")
        return df

    def bounds_set(
        self,
        src_node,
        half_xy_cm: float,
        half_z_cm: float = 500.0,
        *,
        src_pin: str = "Out",
        x: int = 0,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGBoundsModifierSettings, x, y)
        st.set_editor_property("mode", unreal.PCGBoundsModifierMode.SET)
        st.set_editor_property("bounds_min", unreal.Vector(-half_xy_cm, -half_xy_cm, -half_z_cm))
        st.set_editor_property("bounds_max", unreal.Vector(half_xy_cm, half_xy_cm, half_z_cm))
        self.edge(src_node, src_pin, node, "In")
        return node

    def self_prune(
        self,
        src_node,
        min_spacing_cm: float,
        *,
        src_pin: str = "Out",
        x: int = 100,
        y: int = 0,
    ):
        """Enforce Poisson minimum center-to-center radius via BoundsModifier + PCGSelfPruning."""
        half_r = 0.5 * min_spacing_cm + 6.0
        bm = self.bounds_set(src_node, half_r, 500.0, src_pin=src_pin, x=x, y=y)
        sp, sp_st = self.add(unreal.PCGSelfPruningSettings, x + 160, y)
        params = unreal.PCGSelfPruningParameters()
        params.set_editor_property("pruning_type", unreal.PCGSelfPruningType.LARGE_TO_SMALL)
        params.set_editor_property("randomized_pruning", True)
        sp_st.set_editor_property("parameters", params)
        self.edge(bm, "Out", sp, "In")
        return sp

    def subtract_regions(
        self,
        src_node,
        diff_nodes: Sequence,
        *,
        src_pin: str = "Out",
        x: int = 260,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGDifferenceSettings, x, y)
        st.set_editor_property("mode", unreal.PCGDifferenceMode.INFERRED)
        st.set_editor_property("density_function", unreal.PCGDifferenceDensityFunction.BINARY)
        st.set_editor_property("keep_zero_density_points", False)
        self.edge(src_node, src_pin, node, "Source")
        for dn in diff_nodes:
            self.edge(dn, "Out", node, "Differences")
        return node

    def build_waterway_exclude_column(self, bank_margin_cm: float = 500.0, x: int = -600, y: int = 600):
        """Build 3D vertical column subtraction volumes covering Stream Channel + Natural Pool."""
        s_node = self.get_actors_by_tag(TAG_STREAM_SPLINE, use_spline_node=True, x=x, y=y)
        s_pts = self.spline_sampler_on_spline(s_node, 350.0, unbounded=True, x=x + 180, y=y)
        # Stream half-width ranges ~11..16 m; column half-extent covers channel + bank_margin_cm
        s_col = self.bounds_set(s_pts, 1450.0 + bank_margin_cm, 25000.0, x=x + 360, y=y)

        p_node = self.get_actors_by_tag(TAG_WATERWAY_EXCLUDE, use_spline_node=True, x=x, y=y + 180)
        p_pts = self.spline_sampler_interior(p_node, 450.0, unbounded=True, x=x + 180, y=y + 180)
        p_col = self.bounds_set(p_pts, 350.0 + bank_margin_cm, 25000.0, x=x + 360, y=y + 180)

        m_node, _ = self.add(unreal.PCGMergeSettings, x + 540, y + 80)
        self.edge(s_col, "Out", m_node, "In")
        self.edge(p_col, "Out", m_node, "In")
        return m_node

    def build_clearing_exclude_column(self, x: int = -600, y: int = 960):
        """Build 3D vertical column subtraction volumes covering DEC-044 Natural Clearings."""
        c_node = self.get_actors_by_tag(TAG_NATURAL_CLEARING, use_spline_node=True, x=x, y=y)
        c_pts = self.spline_sampler_interior(c_node, 650.0, unbounded=True, x=x + 180, y=y)
        return self.bounds_set(c_pts, 480.0, 25000.0, x=x + 360, y=y)

    def build_v020_clearing_exclude_node(self, x: int = 200, y: int = 960):
        """v0.2.0-ready MurimClearingExclude actor volume subtraction (verified by T-ENG-19!)."""
        return self.get_actors_by_tag(
            TAG_CLEARING_EXCLUDE,
            mode=unreal.PCGGetDataFromActorMode.PARSE_ACTOR_COMPONENTS,
            use_spline_node=False,
            x=x,
            y=y,
        )

    def distance_to_target(
        self,
        src_node,
        target_node,
        attr_name: str,
        max_dist_cm: float,
        *,
        src_pin: str = "Out",
        x: int = -300,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGDistanceSettings, x, y)
        st.set_editor_property("output_to_attribute", True)
        st.set_editor_property("output_attribute", _sel_prop(attr_name))
        st.set_editor_property("set_density", False)
        st.set_editor_property("maximum_distance", float(max_dist_cm))
        st.set_editor_property("source_shape", unreal.PCGDistanceShape.CENTER)
        st.set_editor_property("target_shape", unreal.PCGDistanceShape.CENTER)
        self.edge(src_node, src_pin, node, "Source")
        self.edge(target_node, "Out", node, "Target")
        return node

    def transform_points(
        self,
        src_node,
        *,
        offset_min: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        offset_max: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        rot_min: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        rot_max: Tuple[float, float, float] = (0.0, 360.0, 0.0),
        scale_min: float | Tuple[float, float, float] = 0.9,
        scale_max: float | Tuple[float, float, float] = 1.2,
        uniform_scale: bool = True,
        abs_rot: bool = False,
        abs_offset: bool = False,
        src_pin: str = "Out",
        x: int = 420,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGTransformPointsSettings, x, y)
        st.set_editor_property("offset_min", unreal.Vector(*offset_min))
        st.set_editor_property("offset_max", unreal.Vector(*offset_max))
        st.set_editor_property("absolute_offset", abs_offset)
        st.set_editor_property("rotation_min", unreal.Rotator(pitch=rot_min[0], yaw=rot_min[1], roll=rot_min[2]))
        st.set_editor_property("rotation_max", unreal.Rotator(pitch=rot_max[0], yaw=rot_max[1], roll=rot_max[2]))
        st.set_editor_property("absolute_rotation", abs_rot)
        smin_v = unreal.Vector(*scale_min) if isinstance(scale_min, tuple) else unreal.Vector(scale_min, scale_min, scale_min)
        smax_v = unreal.Vector(*scale_max) if isinstance(scale_max, tuple) else unreal.Vector(scale_max, scale_max, scale_max)
        st.set_editor_property("scale_min", smin_v)
        st.set_editor_property("scale_max", smax_v)
        st.set_editor_property("uniform_scale", uniform_scale)
        st.set_editor_property("recompute_seed", True)
        self.edge(src_node, src_pin, node, "In")
        return node

    def attach_cpd_quad(
        self,
        src_node,
        *,
        blossom_flag: float = 0.0,
        snow_lo: float = -0.10,
        snow_hi: float = 0.10,
        clearing_factor: float = 0.0,
        src_pin: str = "Out",
        x: int = 580,
        y: int = 0,
    ):
        """Attach deterministic 4-float CPD[0..3] attributes for PCGInstanceDataPackerByAttribute."""
        specs = (
            ("CPD0", 0.0, 1.0),
            ("CPD1", blossom_flag, blossom_flag),
            ("CPD2", snow_lo, snow_hi),
            ("CPD3", clearing_factor, clearing_factor),
        )
        cur = src_node
        cur_pin = src_pin
        for idx, (attr, lo, hi) in enumerate(specs):
            n, st = self.add(unreal.PCGAttributeNoiseSettings, x + idx * 130, y)
            st.set_editor_property("input_source", _sel_in("$Density"))
            st.set_editor_property("output_target", _sel_out(attr))
            st.set_editor_property("mode", unreal.PCGAttributeNoiseMode.SET)
            st.set_editor_property("noise_min", float(lo))
            st.set_editor_property("noise_max", float(hi))
            self.edge(cur, cur_pin, n, "In")
            cur = n
            cur_pin = "Out"
        return cur

    def spawn_meshes(
        self,
        src_node,
        weighted_descriptors: Sequence[Tuple[unreal.PCGSoftISMComponentDescriptor, int]],
        *,
        src_pin: str = "Out",
        x: int = 1120,
        y: int = 0,
    ):
        node, st = self.add(unreal.PCGStaticMeshSpawnerSettings, x, y)
        st.set_editor_property("allow_merge_different_data_in_same_instanced_components", True)
        st.set_editor_property("synchronous_load", True)
        st.set_editor_property("warn_on_identical_spawn", False)

        # Pack CPD[0..3] custom data floats on every spawned HISMC/ISM
        st.set_editor_property("instance_data_packer_type", unreal.PCGInstanceDataPackerByAttribute)
        packer = st.get_editor_property("instance_data_packer_parameters")
        if packer is None:
            raise RuntimeError("Failed to initialize PCGInstanceDataPackerByAttribute on PCGStaticMeshSpawnerSettings!")
        packer.set_editor_property(
            "attribute_selectors",
            [_sel_in("CPD0"), _sel_in("CPD1"), _sel_in("CPD2"), _sel_in("CPD3")],
        )

        selector = st.get_editor_property("mesh_selector_parameters")
        if selector is None:
            raise RuntimeError("Missing mesh_selector_parameters on PCGStaticMeshSpawnerSettings!")
        entries = []
        for desc, weight in weighted_descriptors:
            entry = unreal.PCGMeshSelectorWeightedEntry()
            entry.set_editor_property("descriptor", desc)
            entry.set_editor_property("weight", int(weight))
            entries.append(entry)
        selector.set_editor_property("mesh_entries", entries)

        self.edge(src_node, src_pin, node, "In")
        return node

    def merge(self, nodes: Sequence, x: int = 900, y: int = 0):
        m, _ = self.add(unreal.PCGMergeSettings, x, y)
        for item in nodes:
            if isinstance(item, tuple):
                self.edge(item[0], item[1], m, "In")
            else:
                self.edge(item, "Out", m, "In")
        return m


# ---------------------------------------------------------------------------
# 5. Author All 8 Live UE 5.8 Ecological PCGGraph Assets (Content/Environment/PCG/)
# ---------------------------------------------------------------------------

def _new_clean_pcg_graph(name: str) -> unreal.PCGGraph:
    full_path = f"{PCG_DIR}/{name}"
    if EAL.does_asset_exist(full_path):
        EAL.delete_asset(full_path)
    return _load_or_create(PCG_DIR, name, unreal.PCGGraph, unreal.PCGGraphFactory())


def build_pcg_graphs(vars_cfg: dict) -> Dict[str, unreal.PCGGraph]:
    """Author all 8 live ecological UE 5.8 PCGGraphs under Content/Environment/PCG/."""
    graphs: Dict[str, unreal.PCGGraph] = {}
    pool_water_z_cm = float(vars_cfg["naturalPoolMeters"]["waterSurfaceZ"]) * 100.0
    OP = unreal.PCGAttributeFilterOperator

    # ------------------------------------------------------------------
    # 1. PCG_ValleyDeciduous (<= 6,000, 2.8 m Poisson, 2-slot Bark+Foliage, CPD1=1.0 on _03)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_ValleyDeciduous")
    b = _PCGBuilder(g, 1001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(580.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    # Main Woodland hillside deciduous canopy (Z in 480..10800 cm, slope <= 33 deg)
    pts = b.surface_sampler(ls, 0.0042, looseness=1.15, point_extents=140.0, x=-1300, y=0)
    pts = b.filter_attr(pts, "Woodland", OP.GREATER, 0.34, x=-1100, y=0)
    pts = b.filter_attr(pts, "Bench", OP.LESSER, 0.40, src_pin="InsideFilter", x=-920, y=0)
    pts = b.filter_range(pts, "$Position.Z", 480.0, 10800.0, src_pin="InsideFilter", x=-740, y=0)
    pts = b.slope_filter(pts, 0.0, 33.0, src_pin="InsideFilter", x=-560, y=0)
    pts = b.subtract_regions(pts, [water_ex, clear_ex, v020_ex], x=-220, y=0)
    pts = b.self_prune(pts, 280.0, x=20, y=0)

    # Split 68% green deciduous (_01/_02, CPD1=0) vs 32% flowering peach-blossom (_03, CPD1=1)
    split_n, split_st = b.add(unreal.PCGAttributeNoiseSettings, 240, 0)
    split_st.set_editor_property("input_source", _sel_in("$Density"))
    split_st.set_editor_property("output_target", _sel_out("SpeciesRoll"))
    split_st.set_editor_property("mode", unreal.PCGAttributeNoiseMode.SET)
    split_st.set_editor_property("noise_min", 0.0)
    split_st.set_editor_property("noise_max", 1.0)
    b.edge(pts, "Out", split_n, "In")

    sp_filt = b.filter_attr(split_n, "SpeciesRoll", OP.LESSER, 0.68, x=400, y=0)

    # Branch A: SM_Tree_Deciduous_01 & _02 (CPD1 = 0.0)
    green_xf = b.transform_points(
        sp_filt,
        src_pin="InsideFilter",
        offset_min=(0.0, 0.0, -35.0),
        offset_max=(0.0, 0.0, -35.0),
        rot_min=(-3.0, 0.0, -3.0),
        rot_max=(3.0, 360.0, 3.0),
        scale_min=0.86,
        scale_max=1.30,
        x=600,
        y=-180,
    )
    green_cpd = b.attach_cpd_quad(green_xf, blossom_flag=0.0, x=760, y=-180)
    d_dec1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01",
        use_hism=True, cull_start_cm=78000, cull_end_cm=90000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    d_dec2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02",
        use_hism=True, cull_start_cm=78000, cull_end_cm=90000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    sp_green = b.spawn_meshes(green_cpd, [(d_dec1, 52), (d_dec2, 48)], x=1320, y=-180)

    # Branch B: SM_Tree_Deciduous_03 (CPD1 = 1.0) + curated Peach Blossom Grove zone (PT-17 / PT-08)
    blos_zone = b.get_actors_by_tag(TAG_BLOSSOM_GROVE_ZONE, use_spline_node=True, x=-1000, y=380)
    blos_pts = b.spline_sampler_interior(blos_zone, 920.0, unbounded=True, x=-800, y=380)
    blos_pts = b.project_onto_landscape(blos_pts, ls, project_rotations=False, x=-600, y=380)
    blos_pts = b.subtract_regions(blos_pts, [water_ex, clear_ex, v020_ex], x=-360, y=380)
    blos_merge = b.merge([(sp_filt, "OutsideFilter"), (blos_pts, "Out")], x=420, y=280)
    blos_pruned = b.self_prune(blos_merge, 280.0, x=560, y=280)
    blos_xf = b.transform_points(
        blos_pruned,
        offset_min=(0.0, 0.0, -35.0),
        offset_max=(0.0, 0.0, -35.0),
        rot_min=(-3.0, 0.0, -3.0),
        rot_max=(3.0, 360.0, 3.0),
        scale_min=0.90,
        scale_max=1.28,
        x=740,
        y=280,
    )
    blos_cpd = b.attach_cpd_quad(blos_xf, blossom_flag=1.0, x=900, y=280)
    d_dec3 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03",
        use_hism=True, cull_start_cm=78000, cull_end_cm=90000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    sp_blos = b.spawn_meshes(blos_cpd, [(d_dec3, 100)], x=1420, y=280)

    # Export ALL mother tree points on graph Output pin so child graphs (Groundcover/Debris) read them!
    out_merge = b.merge([sp_green, sp_blos], x=1650, y=40)
    b.edge(out_merge, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_ValleyDeciduous")
    graphs["PCG_ValleyDeciduous"] = g

    # ------------------------------------------------------------------
    # 2. PCG_MountainPines (<= 3,500, 2.4 m Poisson, 2-slot Bark+Foliage, Z >= 2600 cm)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_MountainPines")
    b = _PCGBuilder(g, 2001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(600.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    p_main = b.surface_sampler(ls, 0.0024, looseness=1.15, point_extents=125.0, x=-1300, y=0)
    p_main = b.filter_range(p_main, "$Position.Z", 2600.0, 22000.0, x=-1100, y=0)
    p_main = b.filter_attr(p_main, "Meadow", OP.LESSER, 0.35, src_pin="InsideFilter", x=-920, y=0)
    p_main = b.slope_filter(p_main, 6.0, 39.0, src_pin="InsideFilter", x=-740, y=0)

    # Bench-rim & upper-gorge pine accents (frames PT-03-bench & PT-06-rim)
    rim_zone = b.get_actors_by_tag(TAG_BENCH_RIM_PINE_ZONE, use_spline_node=True, x=-1300, y=340)
    rim_pts = b.spline_sampler_interior(rim_zone, 1500.0, unbounded=True, x=-1100, y=340)
    rim_pts = b.project_onto_landscape(rim_pts, ls, project_rotations=True, x=-920, y=340)
    rim_pts = b.slope_filter(rim_pts, 8.0, 38.0, x=-740, y=340)
    rim_pts = b.bounds_set(rim_pts, 30.0, 30.0, x=-560, y=340)

    p_all = b.merge([p_main, rim_pts], x=-400, y=140)
    p_all = b.subtract_regions(p_all, [water_ex, clear_ex, v020_ex], x=-200, y=140)
    p_all = b.self_prune(p_all, 240.0, x=20, y=140)
    p_xf = b.transform_points(
        p_all,
        offset_min=(0.0, 0.0, -45.0),
        offset_max=(0.0, 0.0, -45.0),
        rot_min=(-3.0, 0.0, -3.0),
        rot_max=(3.0, 360.0, 3.0),
        abs_rot=True,
        scale_min=0.90,
        scale_max=1.32,
        x=320,
        y=140,
    )
    p_cpd = b.attach_cpd_quad(p_xf, blossom_flag=0.0, x=480, y=140)
    d_pine1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01",
        use_hism=True, cull_start_cm=95000, cull_end_cm=110000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    d_pine2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02",
        use_hism=True, cull_start_cm=95000, cull_end_cm=110000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    sp_pine = b.spawn_meshes(p_cpd, [(d_pine1, 54), (d_pine2, 46)], x=1060, y=140)
    b.edge(sp_pine, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_MountainPines")
    graphs["PCG_MountainPines"] = g

    # ------------------------------------------------------------------
    # 3. PCG_BambooGroves (<= 4,000, 1.8 m Poisson, 2-slot Bark+Foliage, hollows & stream bends)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_BambooGroves")
    b = _PCGBuilder(g, 3001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(420.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    # Branch A: Lower woodland hollows (Z 480..6200 cm, Woodland > 0.42, slope < 29 deg)
    b_slope = b.surface_sampler(ls, 0.0036, looseness=1.15, point_extents=95.0, x=-1300, y=0)
    b_slope = b.filter_attr(b_slope, "Woodland", OP.GREATER, 0.42, x=-1100, y=0)
    b_slope = b.filter_range(b_slope, "$Position.Z", 480.0, 6200.0, src_pin="InsideFilter", x=-920, y=0)
    b_slope = b.slope_filter(b_slope, 0.0, 29.0, src_pin="InsideFilter", x=-740, y=0)

    # Branch B: Stream-bend & poolside bamboo ecocline via PCGSplineSampler
    st_sp = b.get_actors_by_tag(TAG_STREAM_LOWER_SPLINE, use_spline_node=True, x=-1400, y=340)
    st_pts = b.spline_sampler_on_spline(st_sp, 300.0, unbounded=True, x=-1200, y=340)
    st_off = b.transform_points(
        st_pts,
        offset_min=(-2800.0, -2800.0, 0.0),
        offset_max=(2800.0, 2800.0, 0.0),
        scale_min=1.0,
        scale_max=1.0,
        x=-1000,
        y=340,
    )
    st_proj = b.project_onto_landscape(st_off, ls, project_rotations=True, x=-820, y=340)
    st_proj = b.filter_range(st_proj, "$Position.Z", 480.0, 6000.0, x=-640, y=340)
    st_proj = b.slope_filter(st_proj, 0.0, 30.0, src_pin="InsideFilter", x=-460, y=340)
    st_proj = b.bounds_set(st_proj, 30.0, 30.0, x=-340, y=340)

    # Branch C: Curated prominent 2-slot bamboo groves matching valley-composition-outline-v2.jpg (AR-P1-02)
    # Frames PT-03-woodland, PT-17-fireflies, PT-03-stream, PT-18, and PT-10 foreground/midground!
    bg_sp = b.get_actors_by_tag(TAG_BAMBOO_GROVE_ZONE, use_spline_node=True, x=-1400, y=560)
    bg_pts = b.spline_sampler_interior(bg_sp, 380.0, unbounded=True, x=-1200, y=560)
    bg_pts = b.transform_points(bg_pts, offset_min=(-160.0, -160.0, 0.0), offset_max=(160.0, 160.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1020, y=560)
    bg_pts = b.project_onto_landscape(bg_pts, ls, project_rotations=True, x=-840, y=560)
    bg_pts = b.filter_range(bg_pts, "$Position.Z", 440.0, 8800.0, x=-660, y=560)
    bg_pts = b.slope_filter(bg_pts, 0.0, 32.0, src_pin="InsideFilter", x=-480, y=560)
    bg_pts = b.bounds_set(bg_pts, 30.0, 30.0, x=-340, y=560)

    b_all = b.merge([b_slope, st_proj, bg_pts], x=-240, y=140)
    b_all = b.subtract_regions(b_all, [water_ex, clear_ex, v020_ex], x=-60, y=140)
    b_all = b.self_prune(b_all, 180.0, x=140, y=140)
    b_xf = b.transform_points(
        b_all,
        offset_min=(0.0, 0.0, -25.0),
        offset_max=(0.0, 0.0, -25.0),
        rot_min=(-3.0, 0.0, -3.0),
        rot_max=(3.0, 360.0, 3.0),
        abs_rot=True,
        scale_min=0.95,
        scale_max=1.28,
        x=400,
        y=140,
    )
    b_cpd = b.attach_cpd_quad(b_xf, blossom_flag=0.0, x=560, y=140)
    d_bam1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01",
        use_hism=True, cull_start_cm=46000, cull_end_cm=55000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    d_bam2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02",
        use_hism=True, cull_start_cm=46000, cull_end_cm=55000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    sp_bam = b.spawn_meshes(b_cpd, [(d_bam1, 52), (d_bam2, 48)], x=1120, y=140)
    b.edge(sp_bam, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_BambooGroves")
    graphs["PCG_BambooGroves"] = g

    # ------------------------------------------------------------------
    # 4. PCG_WeepingWillows (180..600 strict, 2.8 m Poisson, organic alternating grove pockets)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_WeepingWillows")
    b = _PCGBuilder(g, 4001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(340.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    # Organic alternating left/right riverside & poolside grove pockets (ZERO uniform marching double rows!)
    wg_sp = b.get_actors_by_tag(TAG_WILLOW_GROVE_ZONE, use_spline_node=True, x=-1500, y=-60)
    wg_pts = b.spline_sampler_interior(wg_sp, 520.0, unbounded=True, x=-1300, y=-60)
    wg_pts = b.transform_points(wg_pts, offset_min=(-320.0, -320.0, 0.0), offset_max=(320.0, 320.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1100, y=-60)

    # Sparse organic pool bank accents around Natural Pool
    wp_sp = b.get_actors_by_tag(TAG_POOL_WILLOW_SPLINE, use_spline_node=True, x=-1500, y=240)
    wp_pts = b.spline_sampler_on_spline(wp_sp, 640.0, unbounded=True, x=-1300, y=240)
    wp_pts = b.transform_points(wp_pts, offset_min=(-750.0, -750.0, 0.0), offset_max=(750.0, 750.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1100, y=240)
    wp_pts = b.density_thin(wp_pts, 0.65, x=-940, y=240)

    w_all = b.merge([wg_pts, wp_pts], x=-780, y=60)
    w_all = b.bounds_set(w_all, 30.0, 30.0, x=-660, y=60)
    w_proj = b.project_onto_landscape(w_all, ls, project_rotations=True, x=-520, y=60)
    w_proj = b.filter_range(w_proj, "$Position.Z", 435.0, 4400.0, x=-380, y=60)
    w_proj = b.slope_filter(w_proj, 0.0, 26.0, src_pin="InsideFilter", x=-220, y=60)
    w_proj = b.subtract_regions(w_proj, [water_ex, clear_ex, v020_ex], x=20, y=60)
    w_proj = b.self_prune(w_proj, 320.0, x=220, y=60)
    w_xf = b.transform_points(
        w_proj,
        offset_min=(0.0, 0.0, -35.0),
        offset_max=(0.0, 0.0, -35.0),
        rot_min=(-2.5, 0.0, -2.5),
        rot_max=(2.5, 360.0, 2.5),
        abs_rot=True,
        scale_min=0.84,
        scale_max=1.24,
        x=480,
        y=60,
    )
    w_cpd = b.attach_cpd_quad(w_xf, blossom_flag=0.0, x=640, y=60)
    d_wil1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Willow_01",
        use_hism=True, cull_start_cm=58000, cull_end_cm=70000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    d_wil2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Tree_Willow_02",
        use_hism=True, cull_start_cm=58000, cull_end_cm=70000,
        collision_profile="NoCollision", cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=11000,
    )
    sp_wil = b.spawn_meshes(w_cpd, [(d_wil1, 54), (d_wil2, 46)], x=1120, y=60)
    b.edge(sp_wil, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_WeepingWillows")
    graphs["PCG_WeepingWillows"] = g

    # ------------------------------------------------------------------
    # 5. PCG_ValleyGroundcover (<= 15,000; Wildflowers, Reeds, Drip-Line Shrubs ONLY — ZERO grass!)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_ValleyGroundcover")
    b = _PCGBuilder(g, 5001)
    ls = b.get_landscape(-1700, 0)
    mothers = b.get_actors_by_tag(
        TAG_MOTHER_TREES,
        mode=unreal.PCGGetDataFromActorMode.GET_DATA_FROM_PCG_COMPONENT,
        x=-1700,
        y=-400,
    )
    water_ex = b.build_waterway_exclude_column(300.0, -1100, 900)
    clear_ex = b.build_clearing_exclude_column(-1100, 1250)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1250)

    # Branch A: Visible Organic Seasonal Wildflower Drifts in Spring & Summer (AR2-P1-03 / VR2-P1-03a / EC-19 / EC-20):
    # Combines valley-wide grove-edge drifts (outside central clearings) + curated multi-flower bank/fringe pockets
    # using newly elevated Z=0.28..0.46 m cupped SM_Groundcover_Wildflower_01 at scale 1.08..1.35!
    water_ex_tight = b.build_waterway_exclude_column(65.0, -1100, 1550)

    wf_edge = b.surface_sampler(ls, 0.0095, looseness=1.35, point_extents=60.0, x=-1400, y=-340)
    wf_edge = b.filter_attr(wf_edge, "Meadow", OP.GREATER, 0.35, x=-1200, y=-340)
    wf_edge = b.filter_range(wf_edge, "$Position.Z", 435.0, 8200.0, src_pin="InsideFilter", x=-1020, y=-340)
    wf_edge = b.slope_filter(wf_edge, 0.0, 24.0, src_pin="InsideFilter", x=-840, y=-340)
    wf_edge = b.distance_to_target(wf_edge, mothers, "DistToMotherTree", 2600.0, x=-560, y=-340)
    wf_edge = b.filter_range(wf_edge, "DistToMotherTree", 350.0, 2400.0, x=-380, y=-340)
    wf_edge = b.subtract_regions(wf_edge, [water_ex, clear_ex, v020_ex], src_pin="InsideFilter", x=-160, y=-340)
    wf_edge = b.density_thin(wf_edge, 0.58, x=-40, y=-340)

    wf_zone = b.get_actors_by_tag(TAG_WILDFLOWER_DRIFT_ZONE, use_spline_node=True, x=-1600, y=-120)
    wf_pk = b.spline_sampler_interior(wf_zone, 165.0, unbounded=True, x=-1400, y=-120)
    wf_pk = b.transform_points(wf_pk, offset_min=(-115.0, -115.0, 0.0), offset_max=(115.0, 115.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=-120)
    wf_pk = b.project_onto_landscape(wf_pk, ls, project_rotations=True, x=-1020, y=-120)
    wf_pk = b.filter_range(wf_pk, "$Position.Z", 435.0, 8200.0, x=-840, y=-120)
    wf_pk = b.slope_filter(wf_pk, 0.0, 25.0, src_pin="InsideFilter", x=-660, y=-120)
    wf_pk = b.bounds_set(wf_pk, 20.0, 20.0, x=-480, y=-120)
    wf_pk = b.subtract_regions(wf_pk, [water_ex_tight, v020_ex], x=-260, y=-120)
    wf_pk = b.density_thin(wf_pk, 0.46, x=-80, y=-120)

    wf = b.merge([wf_edge, wf_pk], x=40, y=-220)
    wf = b.self_prune(wf, 58.0, x=140, y=-220)
    wf = b.transform_points(
        wf,
        offset_min=(-85.0, -85.0, -1.0), offset_max=(85.0, 85.0, 2.0),
        rot_min=(-5.0, 0.0, -5.0), rot_max=(5.0, 360.0, 5.0),
        abs_rot=True,
        scale_min=0.92, scale_max=1.35,
        x=320, y=-220,
    )
    wf_cpd = b.attach_cpd_quad(wf, blossom_flag=0.0, x=480, y=-220)
    d_wf = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01",
        use_hism=True, cull_start_cm=17500, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=8500, visible_in_reflections=False, affect_distance_field=False,
    )
    sp_wf = b.spawn_meshes(wf_cpd, [(d_wf, 100)], x=1060, y=-220)

    # Branch B: Parent-Child Drip-Line Understory Shrubs (250..950 cm around MurimMotherTrees!)
    sh = b.surface_sampler(ls, 0.0024, looseness=1.15, point_extents=90.0, x=-1400, y=120)
    sh = b.filter_attr(sh, "Woodland", OP.GREATER, 0.30, x=-1200, y=120)
    sh = b.filter_range(sh, "$Position.Z", 460.0, 10500.0, src_pin="InsideFilter", x=-1020, y=120)
    sh = b.slope_filter(sh, 0.0, 33.0, src_pin="InsideFilter", x=-840, y=120)
    sh = b.distance_to_target(sh, mothers, "DistToMotherTree", 2000.0, x=-560, y=120)
    sh = b.filter_range(sh, "DistToMotherTree", 250.0, 950.0, x=-380, y=120)
    sh = b.subtract_regions(sh, [water_ex, clear_ex, v020_ex], src_pin="InsideFilter", x=-160, y=120)
    sh = b.self_prune(sh, 210.0, x=40, y=120)
    sh = b.transform_points(
        sh,
        offset_min=(0.0, 0.0, -10.0), offset_max=(0.0, 0.0, -10.0),
        rot_min=(-4.0, 0.0, -4.0), rot_max=(4.0, 360.0, 4.0),
        scale_min=0.88, scale_max=1.34,
        x=320, y=120,
    )
    sh_cpd = b.attach_cpd_quad(sh, blossom_flag=0.0, x=480, y=120)
    d_sh = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01",
        use_hism=True, cull_start_cm=17500, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=8500, visible_in_reflections=False,
    )
    sp_sh = b.spawn_meshes(sh_cpd, [(d_sh, 100)], x=1060, y=120)

    # Branch C: Shoreline Reeds strictly confined to wet-to-dry bank margins (AR-P1-01: ZERO hillside pom-poms!)
    r_pk = b.get_actors_by_tag(TAG_REED_POCKET_ZONE, use_spline_node=True, x=-1600, y=460)
    r_pk_p = b.spline_sampler_interior(r_pk, 155.0, unbounded=True, x=-1400, y=460)
    r_pk_p = b.transform_points(r_pk_p, offset_min=(-140.0, -140.0, 0.0), offset_max=(140.0, 140.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=460)
    r_pk_p = b.project_onto_landscape(r_pk_p, ls, project_rotations=True, x=-1040, y=460)
    r_pk_p = b.filter_range(r_pk_p, "$Position.Z", 390.0, 4800.0, x=-920, y=460)

    r_pl = b.get_actors_by_tag(TAG_POOL_REED_SPLINE, use_spline_node=True, x=-1600, y=680)
    r_pl_p = b.spline_sampler_on_spline(r_pl, 90.0, unbounded=True, x=-1400, y=680)
    r_pl_p = b.transform_points(r_pl_p, offset_min=(-190.0, -190.0, 0.0), offset_max=(190.0, 190.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=680)
    r_pl_p = b.density_thin(r_pl_p, 0.56, x=-1080, y=680)
    r_pl_p = b.project_onto_landscape(r_pl_p, ls, project_rotations=True, x=-960, y=680)
    # Keep Natural Pool reeds strictly hugging wet-to-dry bank elevation (395..565 cm -> never climbing dry upland slopes!)
    r_pl_p = b.filter_range(r_pl_p, "$Position.Z", 395.0, 565.0, x=-840, y=680)

    rd = b.merge([(r_pk_p, "InsideFilter"), (r_pl_p, "InsideFilter")], x=-700, y=520)
    rd = b.bounds_set(rd, 20.0, 20.0, x=-560, y=520)
    rd = b.slope_filter(rd, 0.0, 34.0, x=-400, y=520)
    rd = b.subtract_regions(rd, [water_ex_tight, v020_ex], x=-160, y=520)
    rd = b.self_prune(rd, 95.0, x=40, y=520)
    rd = b.transform_points(
        rd,
        offset_min=(0.0, 0.0, -12.0), offset_max=(0.0, 0.0, -10.0),
        rot_min=(-4.0, 0.0, -4.0), rot_max=(4.0, 360.0, 4.0),
        abs_rot=True,
        scale_min=0.72, scale_max=1.18,
        x=320, y=520,
    )
    rd_cpd = b.attach_cpd_quad(rd, blossom_flag=0.0, x=480, y=520)
    d_rd = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01",
        use_hism=True, cull_start_cm=17500, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=8500, visible_in_reflections=False,
    )
    sp_rd = b.spawn_meshes(rd_cpd, [(d_rd, 100)], x=1060, y=520)

    gc_out = b.merge([sp_wf, sp_sh, sp_rd], x=1320, y=140)
    b.edge(gc_out, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_ValleyGroundcover")
    graphs["PCG_ValleyGroundcover"] = g

    # ------------------------------------------------------------------
    # 6. PCG_RocksOutcrops (All 6 Nanite variants; >34 deg karst cliff cladding;
    #    1.6 m boulder pruning; MurimTerrain collision on all 6; MDF on boulders!)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_RocksOutcrops")
    b = _PCGBuilder(g, 6001)
    ls = b.get_landscape(-1700, 0)
    water_ex_cliff = b.build_waterway_exclude_column(720.0, -1100, 1050)
    clear_ex = b.build_clearing_exclude_column(-1100, 1400)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1400)

    # Branch A1: Steep 34.5..68 deg rocky karst cliff cladding across upper mountain walls (AR2-P1-02 / VR2-P1-01:
    # filters off thin knife-edge ridges >68 deg and high razor crests >210 m where cliff bases could protrude!)
    cl_steep = b.surface_sampler(ls, 0.00034, looseness=1.10, point_extents=400.0, x=-1400, y=-320)
    cl_steep = b.filter_attr(cl_steep, "Rock", OP.GREATER, 0.35, x=-1300, y=-320)
    cl_steep = b.filter_range(cl_steep, "$Position.Z", 4400.0, 21000.0, src_pin="InsideFilter", x=-1180, y=-320)
    cl_steep = b.slope_filter(cl_steep, 34.5, 68.0, src_pin="InsideFilter", x=-1020, y=-320)

    # Branch A2: Steep Rock-biome escarpments (29..34.5 deg, Rock > 0.55, Z 38..200 m; never stamps smooth clay domes!)
    cl_rock = b.surface_sampler(ls, 0.00022, looseness=1.18, point_extents=400.0, x=-1400, y=-80)
    cl_rock = b.filter_attr(cl_rock, "Rock", OP.GREATER, 0.55, x=-1240, y=-80)
    cl_rock = b.filter_range(cl_rock, "$Position.Z", 3800.0, 20000.0, src_pin="InsideFilter", x=-1080, y=-80)
    cl_rock = b.slope_filter(cl_rock, 29.0, 34.5, src_pin="InsideFilter", x=-900, y=-80)

    gorge_cl_zone = b.get_actors_by_tag(TAG_GORGE_CLIFF_ZONE, use_spline_node=True, x=-1400, y=140)
    gorge_cl_pts = b.spline_sampler_interior(gorge_cl_zone, 2400.0, unbounded=True, x=-1200, y=140)
    gorge_cl_pts = b.project_onto_landscape(gorge_cl_pts, ls, x=-1040, y=140)
    gorge_cl_pts = b.filter_attr(gorge_cl_pts, "Rock", OP.GREATER, 0.30, x=-960, y=140)
    gorge_cl_pts = b.filter_range(gorge_cl_pts, "$Position.Z", 3800.0, 20000.0, src_pin="InsideFilter", x=-860, y=140)
    gorge_cl_pts = b.slope_filter(gorge_cl_pts, 27.0, 66.0, src_pin="InsideFilter", x=-740, y=140)

    cl_all = b.merge([cl_steep, cl_rock, gorge_cl_pts], x=-620, y=-120)
    cl_all = b.subtract_regions(cl_all, [water_ex_cliff, clear_ex, v020_ex], x=-380, y=-120)
    cl_all = b.self_prune(cl_all, 1750.0, x=-140, y=-120)
    # AR2-P1-02 / VR2-P1-01: Deep world-Z sink (-360..-520 cm) + strict abs_rot=True clamp (<= +-6 deg from world-up)
    # so cliffs NEVER align sideways to steep slope normals or cantilever off hillsides with shadow air-gaps!
    cl_xf = b.transform_points(
        cl_all,
        offset_min=(0.0, 0.0, -520.0), offset_max=(0.0, 0.0, -360.0),
        abs_offset=True,
        rot_min=(-6.0, 0.0, -6.0), rot_max=(6.0, 360.0, 6.0),
        abs_rot=True,
        scale_min=0.95, scale_max=1.40,
        x=220, y=-120,
    )
    cl_cpd = b.attach_cpd_quad(cl_xf, blossom_flag=0.0, snow_lo=-0.14, snow_hi=0.06, x=400, y=-120)
    d_cl1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01",
        use_hism=False, cull_start_cm=110000, cull_end_cm=140000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=True, affect_distance_field=False,
    )
    d_cl2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02",
        use_hism=False, cull_start_cm=110000, cull_end_cm=140000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=True, affect_distance_field=False,
    )
    sp_cl = b.spawn_meshes(cl_cpd, [(d_cl1, 50), (d_cl2, 50)], x=1060, y=-120)

    # Branch B: Boulders (1.6 m+ Poisson pruning; sparse natural bank-shoulder & foam pockets + grounded Rock slopes; MDF enabled!)
    b_zone = b.get_actors_by_tag(TAG_STREAM_BOULDERS_ZONE, use_spline_node=True, x=-1400, y=380)
    b_zpts = b.spline_sampler_interior(b_zone, 760.0, unbounded=True, x=-1200, y=380)
    b_zpts = b.transform_points(b_zpts, offset_min=(-240.0, -240.0, 0.0), offset_max=(240.0, 240.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1060, y=380)
    b_zpts = b.project_onto_landscape(b_zpts, ls, x=-920, y=380)

    b_slope = b.surface_sampler(ls, 0.00046, looseness=1.15, point_extents=100.0, x=-1400, y=560)
    b_slope = b.filter_attr(b_slope, "Rock", OP.GREATER, 0.35, x=-1200, y=560)
    b_slope = b.slope_filter(b_slope, 8.0, 30.0, src_pin="InsideFilter", x=-960, y=560)
    b_slope = b.subtract_regions(b_slope, [clear_ex], x=-720, y=560)

    b_all = b.merge([b_zpts, b_slope], x=-480, y=460)
    b_all = b.subtract_regions(b_all, [v020_ex], x=-300, y=460)
    b_all = b.self_prune(b_all, 210.0, x=-100, y=460)
    b_xf = b.transform_points(
        b_all,
        offset_min=(0.0, 0.0, -58.0), offset_max=(0.0, 0.0, -36.0),
        abs_offset=True,
        rot_min=(-7.0, 0.0, -7.0), rot_max=(7.0, 360.0, 7.0),
        abs_rot=True,
        scale_min=0.90, scale_max=1.42,
        x=220, y=460,
    )
    b_cpd = b.attach_cpd_quad(b_xf, blossom_flag=0.0, snow_lo=-0.12, snow_hi=0.08, x=400, y=460)
    # CRITICAL UE5 Global Distance Field requirement: primitives ONLY populate DistanceToNearestSurface when BOTH
    # cast_shadow=True AND affect_distance_field=True! Enabling cast_shadow on these ~130 boulders makes real
    # mid-stream boulder whitewater foam collars fire cleanly in PT-03-stream & PT-20-pool-spring (AR-P0-05)!
    d_b1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01",
        use_hism=False, cull_start_cm=95000, cull_end_cm=125000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=False, affect_distance_field=True,
    )
    d_b2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02",
        use_hism=False, cull_start_cm=95000, cull_end_cm=125000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=False, affect_distance_field=True,
    )
    sp_b = b.spawn_meshes(b_cpd, [(d_b1, 50), (d_b2, 50)], x=1060, y=460)

    # Branch C: Talus Scree (Rock & foothill aprons 15..33 deg; deeply seated world-up with MurimTerrain collision)
    sc = b.surface_sampler(ls, 0.0020, looseness=1.15, point_extents=140.0, x=-1400, y=780)
    sc = b.filter_attr(sc, "Rock", OP.GREATER, 0.28, x=-1200, y=780)
    sc = b.slope_filter(sc, 15.0, 33.0, src_pin="InsideFilter", x=-960, y=780)
    sc = b.subtract_regions(sc, [water_ex_cliff, clear_ex, v020_ex], x=-480, y=780)
    sc = b.self_prune(sc, 420.0, x=-180, y=780)
    sc_xf = b.transform_points(
        sc,
        offset_min=(0.0, 0.0, -90.0), offset_max=(0.0, 0.0, -65.0),
        abs_offset=True,
        rot_min=(-7.0, 0.0, -7.0), rot_max=(7.0, 360.0, 7.0),
        abs_rot=True,
        scale_min=1.05, scale_max=1.48,
        x=220, y=780,
    )
    sc_cpd = b.attach_cpd_quad(sc_xf, blossom_flag=0.0, snow_lo=-0.10, snow_hi=0.08, x=400, y=780)
    d_sc1 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",
        use_hism=False, cull_start_cm=85000, cull_end_cm=110000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=False, affect_distance_field=False,
    )
    d_sc2 = _make_mesh_descriptor(
        "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",
        use_hism=False, cull_start_cm=85000, cull_end_cm=110000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=False, affect_distance_field=False,
    )
    sp_sc = b.spawn_meshes(sc_cpd, [(d_sc1, 46), (d_sc2, 54)], x=1060, y=780)

    rk_out = b.merge([sp_cl, sp_b, sp_sc], x=1320, y=320)
    b.edge(rk_out, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_RocksOutcrops")
    graphs["PCG_RocksOutcrops"] = g

    # ------------------------------------------------------------------
    # 7. PCG_WoodlandDebris (<= 18,000; shaded Ferns, slope-aligned FallenLogs w/ MurimTerrain,
    #    mossy GroundStones under MurimMotherTrees, shoreline Cobbles)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_WoodlandDebris")
    b = _PCGBuilder(g, 7001)
    ls = b.get_landscape(-1700, 0)
    mothers = b.get_actors_by_tag(
        TAG_MOTHER_TREES,
        mode=unreal.PCGGetDataFromActorMode.GET_DATA_FROM_PCG_COMPONENT,
        x=-1700,
        y=-400,
    )
    focal_zone = b.get_actors_by_tag(TAG_WOODLAND_DEBRIS_ZONE, use_spline_node=True, x=-1700, y=260)
    water_ex = b.build_waterway_exclude_column(360.0, -1100, 1050)
    clear_ex = b.build_clearing_exclude_column(-1100, 1400)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1400)

    # Branch A: Shaded Woodland Ferns (DistToMotherTree <= 950 cm + focal pockets)
    fn = b.surface_sampler(ls, 0.0080, looseness=1.20, point_extents=70.0, x=-1400, y=-260)
    fn = b.filter_attr(fn, "Woodland", OP.GREATER, 0.44, x=-1200, y=-260)
    fn = b.filter_range(fn, "$Position.Z", 460.0, 10200.0, src_pin="InsideFilter", x=-1020, y=-260)
    fn = b.slope_filter(fn, 0.0, 33.0, src_pin="InsideFilter", x=-840, y=-260)
    fn = b.distance_to_target(fn, mothers, "DistToMotherTree", 2000.0, x=-560, y=-260)
    fn = b.filter_attr(fn, "DistToMotherTree", OP.LESSER_OR_EQUAL, 950.0, x=-380, y=-260)

    fn_foc = b.spline_sampler_interior(focal_zone, 165.0, unbounded=True, x=-1200, y=-60)
    fn_foc = b.project_onto_landscape(fn_foc, ls, x=-960, y=-60)
    fn_all = b.merge([(fn, "InsideFilter"), (fn_foc, "Out")], x=-200, y=-180)
    fn_all = b.subtract_regions(fn_all, [water_ex, clear_ex, v020_ex], x=-20, y=-180)
    fn_all = b.self_prune(fn_all, 145.0, x=140, y=-180)
    fn_xf = b.transform_points(
        fn_all,
        offset_min=(0.0, 0.0, -5.0), offset_max=(0.0, 0.0, -5.0),
        rot_min=(-5.0, 0.0, -5.0), rot_max=(5.0, 360.0, 5.0),
        scale_min=1.00, scale_max=1.46,
        x=400, y=-180,
    )
    fn_cpd = b.attach_cpd_quad(fn_xf, blossom_flag=0.0, x=560, y=-180)
    d_fn = _make_mesh_descriptor(
        "/Game/Environment/Assets/Debris/SM_Debris_Fern_01",
        use_hism=True, cull_start_cm=14000, cull_end_cm=18000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=8500, visible_in_reflections=False,
    )
    sp_fn = b.spawn_meshes(fn_cpd, [(d_fn, 100)], x=1120, y=-180)

    # Branch B: Slope-Aligned Fallen Logs (MurimTerrain collision, shaded woodland + focal pockets)
    lg = b.surface_sampler(ls, 0.0016, looseness=1.15, point_extents=160.0, x=-1400, y=140)
    lg = b.filter_attr(lg, "Woodland", OP.GREATER, 0.48, x=-1200, y=140)
    lg = b.filter_range(lg, "$Position.Z", 480.0, 9800.0, src_pin="InsideFilter", x=-1020, y=140)
    lg = b.slope_filter(lg, 0.0, 32.0, src_pin="InsideFilter", x=-840, y=140)
    lg = b.distance_to_target(lg, mothers, "DistToMotherTree", 2000.0, x=-560, y=140)
    lg = b.filter_attr(lg, "DistToMotherTree", OP.LESSER_OR_EQUAL, 1100.0, x=-380, y=140)

    lg_foc = b.spline_sampler_interior(focal_zone, 290.0, unbounded=True, x=-1200, y=320)
    lg_all = b.merge([(lg, "InsideFilter"), (lg_foc, "Out")], x=-240, y=200)
    # Project WITH rotation so fallen logs conform cleanly to sloped woodland floor (zero floating ends!)
    lg_all = b.project_onto_landscape(lg_all, ls, project_rotations=True, x=-80, y=200)
    lg_all = b.subtract_regions(lg_all, [water_ex, clear_ex, v020_ex], x=80, y=200)
    lg_all = b.self_prune(lg_all, 420.0, x=240, y=200)
    lg_xf = b.transform_points(
        lg_all,
        offset_min=(0.0, 0.0, -14.0), offset_max=(0.0, 0.0, -8.0),
        rot_min=(0.0, 0.0, 0.0), rot_max=(0.0, 360.0, 0.0),
        scale_min=1.22, scale_max=1.62,
        x=480, y=200,
    )
    lg_cpd = b.attach_cpd_quad(lg_xf, blossom_flag=0.0, x=640, y=200)
    d_lg = _make_mesh_descriptor(
        "/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01",
        use_hism=False, cull_start_cm=14000, cull_end_cm=18000,
        collision_profile=COLLISION_PROFILE_TERRAIN, cast_shadow=True, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, affect_indirect=True,
    )
    sp_lg = b.spawn_meshes(lg_cpd, [(d_lg, 100)], x=1200, y=200)

    # Branch C: Mossy Woodland Ground Stones (shaded woodland + focal pockets)
    gs = b.surface_sampler(ls, 0.0044, looseness=1.20, point_extents=90.0, x=-1400, y=500)
    gs = b.filter_attr(gs, "Woodland", OP.GREATER, 0.44, x=-1200, y=500)
    gs = b.filter_range(gs, "$Position.Z", 460.0, 10200.0, src_pin="InsideFilter", x=-1020, y=500)
    gs = b.slope_filter(gs, 0.0, 33.0, src_pin="InsideFilter", x=-840, y=500)
    gs = b.distance_to_target(gs, mothers, "DistToMotherTree", 2000.0, x=-560, y=500)
    gs = b.filter_attr(gs, "DistToMotherTree", OP.LESSER_OR_EQUAL, 1050.0, x=-380, y=500)

    gs_foc = b.spline_sampler_interior(focal_zone, 175.0, unbounded=True, x=-1200, y=680)
    gs_foc = b.project_onto_landscape(gs_foc, ls, x=-960, y=680)
    gs_all = b.merge([(gs, "InsideFilter"), (gs_foc, "Out")], x=-200, y=560)
    gs_all = b.subtract_regions(gs_all, [water_ex, clear_ex, v020_ex], x=-20, y=560)
    gs_all = b.self_prune(gs_all, 220.0, x=140, y=560)
    gs_xf = b.transform_points(
        gs_all,
        offset_min=(0.0, 0.0, -7.0), offset_max=(0.0, 0.0, -5.0),
        rot_min=(-5.0, 0.0, -5.0), rot_max=(5.0, 360.0, 5.0),
        scale_min=1.12, scale_max=1.56,
        x=400, y=560,
    )
    gs_cpd = b.attach_cpd_quad(gs_xf, blossom_flag=0.0, x=560, y=560)
    d_gs = _make_mesh_descriptor(
        "/Game/Environment/Assets/Debris/SM_Debris_GroundStone_01",
        use_hism=False, cull_start_cm=14000, cull_end_cm=18000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, visible_in_reflections=False,
    )
    sp_gs = b.spawn_meshes(gs_cpd, [(d_gs, 100)], x=1120, y=560)

    # Branch D: Organic irregular Shoreline Cobble pockets (VR2-P1-03c / AR2-P2-04: asymmetric spacing + wide jitter -> ZERO marching cobble pairs!)
    cb_st = b.get_actors_by_tag(TAG_STREAM_SPLINE, use_spline_node=True, x=-1600, y=880)
    cb_st_l = b.spline_sampler_on_spline(cb_st, 135.0, unbounded=True, x=-1400, y=820)
    cb_st_l = b.transform_points(cb_st_l, offset_min=(-650.0, 950.0, 0.0), offset_max=(650.0, 2650.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=820)
    cb_st_r = b.spline_sampler_on_spline(cb_st, 185.0, unbounded=True, x=-1400, y=960)
    cb_st_r = b.transform_points(cb_st_r, offset_min=(-750.0, -2750.0, 0.0), offset_max=(750.0, -900.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=960)
    cb_pl = b.get_actors_by_tag(TAG_POOL_SPLINE, use_spline_node=True, x=-1600, y=1100)
    cb_pl_p = b.spline_sampler_on_spline(cb_pl, 110.0, unbounded=True, x=-1400, y=1100)
    cb_pl_p = b.transform_points(cb_pl_p, offset_min=(-720.0, -720.0, 0.0), offset_max=(720.0, 720.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=1100)

    cb = b.merge([cb_st_l, cb_st_r, cb_pl_p], x=-980, y=940)
    cb = b.bounds_set(cb, 20.0, 20.0, x=-890, y=940)
    cb = b.project_onto_landscape(cb, ls, project_rotations=True, x=-790, y=940)
    cb = b.filter_range(cb, "$Position.Z", 315.0, 7200.0, x=-640, y=940)
    cb = b.slope_filter(cb, 0.0, 34.0, src_pin="InsideFilter", x=-460, y=940)
    cb = b.subtract_regions(cb, [v020_ex], x=-160, y=940)
    cb = b.density_thin(cb, 0.28, x=-40, y=940)
    cb = b.self_prune(cb, 240.0, x=80, y=940)
    cb_xf = b.transform_points(
        cb,
        offset_min=(-180.0, -180.0, -11.0), offset_max=(180.0, 180.0, -6.0),
        rot_min=(-8.0, 0.0, -8.0), rot_max=(8.0, 360.0, 8.0),
        abs_rot=True,
        scale_min=0.55, scale_max=1.75,
        x=320, y=940,
    )
    cb_cpd = b.attach_cpd_quad(cb_xf, blossom_flag=0.0, x=480, y=940)
    d_cb = _make_mesh_descriptor(
        "/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01",
        use_hism=False, cull_start_cm=14000, cull_end_cm=18000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, visible_in_reflections=False, affect_distance_field=False,
    )
    sp_cb = b.spawn_meshes(cb_cpd, [(d_cb, 100)], x=1060, y=940)

    db_out = b.merge([sp_fn, sp_lg, sp_gs, sp_cb], x=1420, y=320)
    b.edge(db_out, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_WoodlandDebris")
    graphs["PCG_WoodlandDebris"] = g

    # ------------------------------------------------------------------
    # 8. PCG_AquaticFlora (<= 450; Calm Natural Pool coves: Water-Lilies & Submerged Rushes)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_AquaticFlora")
    b = _PCGBuilder(g, 8001)
    v020_ex = b.build_v020_clearing_exclude_node(-200, 620)
    cove_sp = b.get_actors_by_tag(TAG_POOL_CALM_SPLINE, use_spline_node=True, x=-1400, y=0)

    # Branch A: Floating Water-Lilies (AR-P0-05: organic varied-size/yaw clustering — ZERO identical pinwheel stamps!)
    aq_l = b.spline_sampler_interior(cove_sp, 250.0, unbounded=True, x=-1120, y=-140)
    aq_l = b.subtract_regions(aq_l, [v020_ex], x=-860, y=-140)
    aq_l = b.self_prune(aq_l, 105.0, x=-620, y=-140)
    aq_l = b.density_thin(aq_l, 0.46, x=-340, y=-140)
    aq_l = b.transform_points(
        aq_l,
        offset_min=(-75.0, -75.0, pool_water_z_cm + 1.8),
        offset_max=(75.0, 75.0, pool_water_z_cm + 1.8),
        abs_offset=False,
        rot_min=(0.0, 0.0, 0.0), rot_max=(0.0, 360.0, 0.0),
        scale_min=0.58, scale_max=1.54,
        x=40, y=-140,
    )
    # Note: cove spline points live at Z=0, so relative Z offset = pool_water_z_cm + 1.8 seats them at exact water surface!
    aq_l_cpd = b.attach_cpd_quad(aq_l, blossom_flag=0.0, x=240, y=-140)
    d_lily = _make_mesh_descriptor(
        "/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01",
        use_hism=True, cull_start_cm=18000, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=8500, visible_in_reflections=False, affect_distance_field=False,
    )
    sp_lily = b.spawn_meshes(aq_l_cpd, [(d_lily, 100)], x=820, y=-140)

    # Branch B: Emergent Submerged Rushes (VR2-P1-02a: seat root -1.4..-6.5 cm below pool_water_z with +43..49 cm
    # emergent blades & affect_distance_field=False so zero deep underwater masked skirt/halo appears under rushes!)
    aq_r = b.spline_sampler_interior(cove_sp, 300.0, unbounded=True, x=-1120, y=220)
    aq_r = b.subtract_regions(aq_r, [v020_ex], x=-860, y=220)
    aq_r = b.self_prune(aq_r, 170.0, x=-620, y=220)
    aq_r = b.density_thin(aq_r, 0.52, x=-340, y=220)
    aq_r = b.transform_points(
        aq_r,
        offset_min=(-140.0, -140.0, pool_water_z_cm + 18.0),
        offset_max=(140.0, 140.0, pool_water_z_cm + 19.5),
        abs_offset=False,
        rot_min=(-2.0, 0.0, -2.0), rot_max=(2.0, 360.0, 2.0),
        scale_min=(0.96, 0.96, 0.58), scale_max=(1.30, 1.30, 0.68),
        uniform_scale=False,
        x=40, y=220,
    )
    aq_r_cpd = b.attach_cpd_quad(aq_r, blossom_flag=0.0, x=240, y=220)
    d_rush = _make_mesh_descriptor(
        "/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01",
        use_hism=True, cull_start_cm=18000, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=8500, visible_in_reflections=False, affect_distance_field=False,
    )
    sp_rush = b.spawn_meshes(aq_r_cpd, [(d_rush, 100)], x=820, y=220)

    aq_out = b.merge([sp_lily, sp_rush], x=1060, y=40)
    b.edge(aq_out, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_AquaticFlora")
    graphs["PCG_AquaticFlora"] = g

    unreal.log(f"[ARCH-006] Built all {len(graphs)} live ecological PCGGraph assets under {PCG_DIR}.")
    return graphs


# ---------------------------------------------------------------------------
# 6. Spawn PCG Spatial Guide Splines & All 8 APCGVolume Actors in L_HomeValley
# ---------------------------------------------------------------------------

def _spawn_spline_actor(
    eas: unreal.EditorActorSubsystem,
    label: str,
    tag: str,
    world_points: Sequence[Tuple[float, float, float]],
    *,
    closed: bool,
) -> unreal.Actor:
    actor = eas.spawn_actor_from_class(
        unreal.Actor,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    actor.set_actor_label(label)
    actor.set_folder_path("DL_FoliageRocks/PCG_Guides")
    actor.tags = [tag]
    actor.set_actor_hidden_in_game(True)
    _set_always_loaded(actor)

    sc = unreal.new_object(unreal.SplineComponent, outer=actor, name=f"Spline_{label}")
    sc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    sc.set_collision_profile_name("NoCollision")
    actor.set_editor_property("root_component", sc)
    if hasattr(actor, "add_instance_component"):
        actor.add_instance_component(sc)

    sc.clear_spline_points(False)
    for x, y, z in world_points:
        sc.add_spline_point(unreal.Vector(float(x), float(y), float(z)), unreal.SplineCoordinateSpace.WORLD, False)
    sc.set_closed_loop(closed, False)
    sc.update_spline()
    return actor


def _ellipse_pts(cx: float, cy: float, rx: float, ry: float, z: float = 0.0, n: int = 24) -> List[Tuple[float, float, float]]:
    pts = []
    for k in range(n):
        ang = (2.0 * math.pi * k) / n
        pts.append((cx + math.cos(ang) * rx, cy + math.sin(ang) * ry, z))
    return pts


def _rect_pts(x0: float, x1: float, y0: float, y1: float, z: float = 0.0) -> List[Tuple[float, float, float]]:
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def spawn_pcg_guides_and_volumes(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    vars_cfg: dict,
    graphs: Dict[str, unreal.PCGGraph],
) -> None:
    """Spawn PCG spatial spline guides and all 8 deterministic APCGVolume actors."""
    # 1. Open stream splines
    full_stream_pts = [
        (p[0] * 100.0, p[1] * 100.0, p[2] * 100.0)
        for p in sampler.stream_dense_m[::2]
        if -955.0 <= p[0] <= 565.0
    ]
    _spawn_spline_actor(eas, "PCGSpline_StreamChannel", TAG_STREAM_SPLINE, full_stream_pts, closed=False)

    lower_stream_pts = [
        (p[0] * 100.0, p[1] * 100.0, p[2] * 100.0)
        for p in sampler.stream_dense_m[::2]
        if -760.0 <= p[0] <= 240.0
    ]
    _spawn_spline_actor(eas, "PCGSpline_StreamLower", TAG_STREAM_LOWER_SPLINE, lower_stream_pts, closed=False)

    # 2. Natural Pool boundary spline + dry bank ecocline splines + Waterway exclusion closed spline
    pool_ring_pts = []
    pool_ex_pts = []
    pool_willow_pts = []
    pool_reed_pts = []
    for k in range(36):
        ang = (2.0 * math.pi * k) / 36.0
        px, py = sampler.pool_boundary_point(ang, radius_scale=1.02)
        pool_ring_pts.append((px, py, sampler.pool_water_z))
        ex, ey = sampler.pool_boundary_point(ang, radius_scale=1.00)
        pool_ex_pts.append((ex, ey, 0.0))
        wx, wy = sampler.pool_boundary_point(ang, radius_scale=1.22)
        pool_willow_pts.append((wx, wy, sampler.pool_water_z + 100.0))
        rx, ry = sampler.pool_boundary_point(ang, radius_scale=1.03)
        pool_reed_pts.append((rx, ry, sampler.pool_water_z + 20.0))
    _spawn_spline_actor(eas, "PCGSpline_NaturalPool", TAG_POOL_SPLINE, pool_ring_pts, closed=True)
    _spawn_spline_actor(eas, "PCGSpline_NaturalPoolExclude", TAG_WATERWAY_EXCLUDE, pool_ex_pts, closed=True)
    _spawn_spline_actor(eas, "PCGSpline_PoolWillowBank", TAG_POOL_WILLOW_SPLINE, pool_willow_pts, closed=True)
    _spawn_spline_actor(eas, "PCGSpline_PoolReedBank", TAG_POOL_REED_SPLINE, pool_reed_pts, closed=True)

    # 3. Calm Natural Pool aquatic flora cove splines (at Z=0 so PCG offsets seat at exact pool_water_z)
    # NW sheltered cove (PT-03-pool-flora & PT-20-pool-spring/autumn — inset cleanly off cobble spit so 0 lilies land on dry shore!)
    _spawn_spline_actor(
        eas, "PCGSpline_PoolCalmCove_NW", TAG_POOL_CALM_SPLINE,
        _ellipse_pts(-37250.0, 24150.0, 2550.0, 1220.0, z=0.0, n=16),
        closed=True,
    )
    _spawn_spline_actor(
        eas, "PCGSpline_PoolCalmCove_SE", TAG_POOL_CALM_SPLINE,
        _ellipse_pts(-32600.0, 16600.0, 3200.0, 1500.0, z=0.0, n=16),
        closed=True,
    )

    # 4. Locked DEC-043 / DEC-044 Open Natural Clearings & camera sightline corridors
    clearings = [
        ("PCGClearing_HomeSightline", _ellipse_pts(-15000.0, 0.0, 4400.0, 4400.0)),
        ("PCGClearing_FutureVillage", _ellipse_pts(-25000.0, -24500.0, 26500.0, 24500.0)),
        ("PCGClearing_EastPoolsideMeadow", _ellipse_pts(-26500.0, 43500.0, 23500.0, 17000.0)),
        ("PCGClearing_UpperSectBench", _ellipse_pts(42000.0, -34000.0, 14500.0, 12500.0)),
        ("PCGClearing_LowerSectBench", _ellipse_pts(20000.0, -22000.0, 9500.0, 8500.0)),
        ("PCGClearing_WoodlandSightline", _ellipse_pts(-2800.0, 22900.0, 1400.0, 1400.0)),
        ("PCGClearing_PT19PuddleBasin", _ellipse_pts(-500.0, -32000.0, 4800.0, 4600.0)),
    ]
    for cl_name, cl_pts in clearings:
        _spawn_spline_actor(eas, cl_name, TAG_NATURAL_CLEARING, cl_pts, closed=True)

    # 5. Curated Ecological Seed Zones (all 100% live PCG-sampled & MurimClearingExclude-subtractable)
    # 5a. Sunlit Peach-Blossom Grove (frames PT-17-spring-petals & PT-08-day)
    _spawn_spline_actor(
        eas, "PCGZone_PeachBlossomGrove", TAG_BLOSSOM_GROVE_ZONE,
        _ellipse_pts(-7600.0, 14800.0, 3200.0, 2200.0),
        closed=True,
    )

    # 5b. Upper Mountain Bench rim & NW gorge exit pines
    _spawn_spline_actor(
        eas, "PCGZone_BenchRimPines_NW", TAG_BENCH_RIM_PINE_ZONE,
        _rect_pts(14000.0, 66000.0, -64000.0, -10000.0),
        closed=True,
    )

    # 5c. Gorge exit, NE Springhead & dramatic cliff wall corridors
    gorge_cliff_zones = [
        ("PCGZone_GorgeExitCliffs_NW", _ellipse_pts(-88500.0, 33500.0, 6200.0, 4800.0)),
        ("PCGZone_SpringheadCliffs_NE", _ellipse_pts(56200.0, 46400.0, 4200.0, 3600.0)),
        ("PCGZone_RimEscarpment_PT06", _rect_pts(68000.0, 114000.0, -108000.0, -36000.0)),
        ("PCGZone_ValleyCliffWall_SW", _rect_pts(-94000.0, -32000.0, 30000.0, 86000.0)),
    ]
    for z_name, z_pts in gorge_cliff_zones:
        _spawn_spline_actor(eas, z_name, TAG_GORGE_CLIFF_ZONE, z_pts, closed=True)

    # 5c-bis. Prominent 2-slot ART-005 Bamboo Groves matching valley-composition-outline-v2.jpg (AR-P1-02)
    bamboo_groves = [
        ("PCGZone_BambooGrove_WoodlandPT03_W", _ellipse_pts(-5200.0, 21100.0, 1500.0, 1200.0)),
        ("PCGZone_BambooGrove_WoodlandPT03_E", _ellipse_pts(-2050.0, 20300.0, 1450.0, 1150.0)),
        ("PCGZone_BambooGrove_PoolNorth", _ellipse_pts(-35800.0, 26600.0, 2400.0, 1100.0)),
        ("PCGZone_BambooGrove_PoolEast", _ellipse_pts(-30400.0, 24800.0, 2200.0, 1200.0)),
        ("PCGZone_BambooGrove_StreamBend", _ellipse_pts(-23600.0, 22600.0, 2400.0, 1400.0)),
        ("PCGZone_BambooGrove_CentralEast1", _ellipse_pts(5500.0, 19800.0, 4200.0, 2600.0)),
        ("PCGZone_BambooGrove_CentralEast2", _ellipse_pts(15200.0, 19200.0, 4600.0, 2800.0)),
        ("PCGZone_BambooGrove_SouthWoodland", _ellipse_pts(-14000.0, 16500.0, 3200.0, 2000.0)),
    ]
    for z_name, z_pts in bamboo_groves:
        _spawn_spline_actor(eas, z_name, TAG_BAMBOO_GROVE_ZONE, z_pts, closed=True)

    # 5d. Organic alternating left/right riverside willow grove pockets & tight wet-bank reed pockets (ZERO hillside reeds!)
    willow_groves = [
        ("PCGZone_WillowGrove_PoolNorth", _ellipse_pts(-32500.0, 29400.0, 5600.0, 2200.0)),
        ("PCGZone_WillowGrove_PoolSouth", _ellipse_pts(-36200.0, 12800.0, 4800.0, 2000.0)),
        ("PCGZone_WillowGrove_MidLeft1", _ellipse_pts(-22200.0, 20200.0, 4400.0, 2200.0)),
        ("PCGZone_WillowGrove_MidRight1", _ellipse_pts(-16500.0, 7400.0, 4600.0, 2100.0)),
        ("PCGZone_WillowGrove_MidLeft2", _ellipse_pts(-10200.0, 13400.0, 4800.0, 2200.0)),
        ("PCGZone_WillowGrove_MidRight2", _ellipse_pts(2200.0, 4200.0, 5200.0, 2200.0)),
        ("PCGZone_WillowGrove_UpperLeft1", _ellipse_pts(11400.0, 16200.0, 5200.0, 2300.0)),
        ("PCGZone_WillowGrove_UpperRight1", _ellipse_pts(21800.0, 14800.0, 4800.0, 2200.0)),
        ("PCGZone_WillowGrove_LowerExitLeft", _ellipse_pts(-47800.0, 29800.0, 5200.0, 2300.0)),
        ("PCGZone_WillowGrove_LowerExitRight", _ellipse_pts(-56500.0, 23800.0, 5600.0, 2400.0)),
        ("PCGZone_WillowGrove_FarWestLeft", _ellipse_pts(-69500.0, 38500.0, 5800.0, 2500.0)),
    ]
    for z_name, z_pts in willow_groves:
        _spawn_spline_actor(eas, z_name, TAG_WILLOW_GROVE_ZONE, z_pts, closed=True)

    reed_pockets = [
        ("PCGZone_ReedPocket_PoolNW", _ellipse_pts(-37600.0, 26200.0, 2200.0, 520.0)),
        ("PCGZone_ReedPocket_PoolSE", _ellipse_pts(-31800.0, 15100.0, 2200.0, 520.0)),
        ("PCGZone_ReedPocket_StreamBend1", _ellipse_pts(-23600.0, 18600.0, 2000.0, 520.0)),
        ("PCGZone_ReedPocket_StreamBend2", _ellipse_pts(-14200.0, 9600.0, 2000.0, 520.0)),
        ("PCGZone_ReedPocket_StreamBend3", _ellipse_pts(-3600.0, 10200.0, 2000.0, 520.0)),
        ("PCGZone_ReedPocket_StreamBend4", _ellipse_pts(9800.0, 13800.0, 2000.0, 520.0)),
        ("PCGZone_ReedPocket_PoolOutlet", _ellipse_pts(-43600.0, 25600.0, 2000.0, 520.0)),
    ]
    for z_name, z_pts in reed_pockets:
        _spawn_spline_actor(eas, z_name, TAG_REED_POCKET_ZONE, z_pts, closed=True)

    # 5e. Irregular mossy stream/cusp/pool boulders (crisp 3-6 rock bend shoulders + pool-throat cusp sealing; zero dam clutter!)
    boulder_pockets = [
        ("PCGZone_Boulders_InletNorthCusp", _ellipse_pts(-26600.0, 21500.0, 1300.0, 900.0)),
        ("PCGZone_Boulders_InletSouthCusp", _ellipse_pts(-29200.0, 15900.0, 1200.0, 850.0)),
        ("PCGZone_Boulders_OutletNorthCusp", _ellipse_pts(-41000.0, 25800.0, 1150.0, 800.0)),
        ("PCGZone_Boulders_PoolOutletCorner", _ellipse_pts(-39350.0, 25580.0, 1100.0, 680.0)),
        ("PCGZone_Boulders_OutletSouthCusp", _ellipse_pts(-41800.0, 20000.0, 1150.0, 800.0)),
        ("PCGZone_Boulders_MidStreamBend1", _ellipse_pts(-24800.0, 17800.0, 1150.0, 750.0)),
        ("PCGZone_Boulders_MidStreamBend2", _ellipse_pts(-15800.0, 10500.0, 1100.0, 720.0)),
        ("PCGZone_Boulders_MidStreamBend3", _ellipse_pts(-7100.0, 8200.0, 1050.0, 700.0)),
        ("PCGZone_Boulders_UpperBend", _ellipse_pts(13600.0, 12700.0, 1150.0, 750.0)),
        ("PCGZone_Boulders_LowerExit", _ellipse_pts(-43500.0, 23800.0, 1050.0, 720.0)),
        ("PCGZone_Boulders_PT19RimNW", _ellipse_pts(-2200.0, -33300.0, 900.0, 700.0)),
        ("PCGZone_Boulders_PT19RimNE", _ellipse_pts(-1600.0, -30500.0, 800.0, 650.0)),
        ("PCGZone_Boulders_PT19RimSE", _ellipse_pts(950.0, -34000.0, 850.0, 650.0)),
    ]
    for z_name, z_pts in boulder_pockets:
        _spawn_spline_actor(eas, z_name, TAG_STREAM_BOULDERS_ZONE, z_pts, closed=True)

    # 5f. Focal shaded woodland debris vignettes (PT-03-woodland & PT-20-debris-rain)
    _spawn_spline_actor(
        eas, "PCGZone_WoodlandDebris_PT03", TAG_WOODLAND_DEBRIS_ZONE,
        _ellipse_pts(-3750.0, 21950.0, 1650.0, 1300.0),
        closed=True,
    )
    _spawn_spline_actor(
        eas, "PCGZone_WoodlandDebris_PT20", TAG_WOODLAND_DEBRIS_ZONE,
        _ellipse_pts(24450.0, 23450.0, 1550.0, 1200.0),
        closed=True,
    )

    # 5g. Organic Multi-Flower Wildflower Drift Pockets along meadow fringes & bank margins (AR2-P1-03 / VR2-P1-03a)
    # Kept strictly along meadow edges & shorelines so central flat buildable clearings stay open (EC-20)!
    wildflower_drifts = [
        # PT-03-clearing-edge organic wildflower pockets hugging curved willow/bank fringe (keeping center clearing open per EC-20!)
        ("PCGZone_WildflowerDrift_ClearingEdge_W", _ellipse_pts(-15350.0, 3450.0, 720.0, 440.0)),
        ("PCGZone_WildflowerDrift_ClearingEdge_E", _ellipse_pts(-14050.0, 2850.0, 820.0, 480.0)),
        ("PCGZone_WildflowerDrift_ClearingEdge_N", _ellipse_pts(-14750.0, 4650.0, 680.0, 420.0)),
        # PT-03-pool-flora & PT-20-pool-spring NW Natural Pool meadow bank (focus (-37800, 24200), yaw 135)
        ("PCGZone_WildflowerDrift_PoolNW_Bank1", _ellipse_pts(-38850.0, 25950.0, 1050.0, 620.0)),
        ("PCGZone_WildflowerDrift_PoolNW_Bank2", _ellipse_pts(-37250.0, 26550.0, 1150.0, 650.0)),
        ("PCGZone_WildflowerDrift_PoolNW_Bank3", _ellipse_pts(-39750.0, 25150.0, 950.0, 580.0)),
        # PT-10-spring / PT-10-summer foreground & midground meadow fringes (focus (10000, 14000), yaw 35)
        ("PCGZone_WildflowerDrift_PT10_ForeL", _ellipse_pts(5200.0, 10400.0, 1800.0, 1150.0)),
        ("PCGZone_WildflowerDrift_PT10_ForeR", _ellipse_pts(8600.0, 11600.0, 1850.0, 1200.0)),
        ("PCGZone_WildflowerDrift_PT10_MidL", _ellipse_pts(7400.0, 16600.0, 1950.0, 1250.0)),
        ("PCGZone_WildflowerDrift_PT10_MidR", _ellipse_pts(12600.0, 15200.0, 1950.0, 1250.0)),
        ("PCGZone_WildflowerDrift_PT10_BankFar", _ellipse_pts(14800.0, 11900.0, 1750.0, 1100.0)),
    ]
    for z_name, z_pts in wildflower_drifts:
        _spawn_spline_actor(eas, z_name, TAG_WILDFLOWER_DRIFT_ZONE, z_pts, closed=True)

    # 5h. Natural Rocky Bank Shoulder & Asymmetric Cobble Cluster smoothing the ~110 deg Pool NW corner apex (VR2-P1-02c / AR2-P2-04)
    # Wraps right across the exact (-38900, 25360) -> (-38620, 25390) -> (-38350, 25450) -> (-38050, 25540) snow-triangle tip!
    corner_props = [
        ("SM_PoolCorner_Boulder_Main", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", -39060.0, 25470.0, -78.0, 24.0, (1.18, 1.05, 0.82), True),
        ("SM_PoolCorner_Boulder_Apex", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", -38640.0, 25370.0, -72.0, 108.0, (1.26, 1.08, 0.72), True),
        ("SM_PoolCorner_Boulder_FrontW", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", -38940.0, 25330.0, -48.0, 218.0, (1.35, 1.15, 0.74), True),
        ("SM_PoolCorner_Boulder_EastTip", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", -38340.0, 25450.0, -50.0, 154.0, (1.38, 1.18, 0.78), True),
        ("SM_PoolCorner_Boulder_EastFlank", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", -38040.0, 25560.0, -54.0, 42.0, (1.12, 1.00, 0.76), True),
        ("SM_PoolCorner_Boulder_West", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", -39380.0, 25510.0, -56.0, 286.0, (1.15, 1.02, 0.84), True),
        ("SM_PoolCorner_Scree_Toe", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", -38520.0, 25340.0, -58.0, 68.0, (1.10, 0.96, 0.56), True),
        ("SM_PoolCorner_Cobble_A", "/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01", -38420.0, 25360.0, -10.0, 54.0, (1.55, 1.38, 1.10), False),
        ("SM_PoolCorner_Cobble_B", "/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01", -39160.0, 25370.0, -10.0, 212.0, (1.42, 1.28, 1.05), False),
    ]
    for lbl, mesh_path, wx, wy, sink_cm, yaw_deg, scl, is_rock in corner_props:
        sm = _load_required(mesh_path)
        tz = sampler.height_cm(wx, wy)
        act = eas.spawn_actor_from_class(
            unreal.StaticMeshActor,
            unreal.Vector(wx, wy, tz + sink_cm),
            unreal.Rotator(pitch=0.0, yaw=yaw_deg, roll=0.0),
        )
        act.set_actor_label(lbl)
        act.set_folder_path("DL_FoliageRocks/PoolCornerShoulder")
        act.set_actor_scale3d(unreal.Vector(*scl))
        _set_always_loaded(act)
        smc = act.static_mesh_component
        smc.set_static_mesh(sm)
        smc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        smc.set_collision_profile_name(COLLISION_PROFILE_TERRAIN if is_rock else "NoCollision")
        smc.set_editor_property("cast_shadow", bool(is_rock))
        smc.set_editor_property("affect_distance_field_lighting", False)
        _set_static_vsm_cache(smc)

    # 6. Spawn all 8 deterministic APCGVolume actors covering Home Valley (-1150..+1150 m XY, -160..+360 m Z)
    #    APCGVolume default brush half-extent = 100 cm -> scale (1150, 1150, 260) gives +-115000 cm XY, +-26000 cm Z!
    volume_specs = [
        ("PCGVolume_ValleyDeciduous", "PCG_ValleyDeciduous", [TAG_MOTHER_TREES], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_MountainPines", "PCG_MountainPines", [], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_BambooGroves", "PCG_BambooGroves", [], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_WeepingWillows", "PCG_WeepingWillows", [], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_ValleyGroundcover", "PCG_ValleyGroundcover", [], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_RocksOutcrops", "PCG_RocksOutcrops", [], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_WoodlandDebris", "PCG_WoodlandDebris", [], (0.0, 0.0, 10000.0), (1150.0, 1150.0, 260.0)),
        ("PCGVolume_AquaticFlora", "PCG_AquaticFlora", [], (-35000.0, 21000.0, 400.0), (160.0, 160.0, 40.0)),
    ]
    for vol_label, graph_name, extra_tags, loc_xyz, scale_xyz in volume_specs:
        vol = eas.spawn_actor_from_class(
            unreal.PCGVolume,
            unreal.Vector(*loc_xyz),
            unreal.Rotator(0.0, 0.0, 0.0),
        )
        vol.set_actor_label(vol_label)
        vol.set_folder_path("DL_FoliageRocks/PCG_Volumes")
        vol.set_actor_scale3d(unreal.Vector(*scale_xyz))
        if extra_tags:
            vol.tags = list(extra_tags)
        _set_always_loaded(vol)

        pcg_comp = vol.get_editor_property("pcg_component")
        if pcg_comp is None:
            raise RuntimeError(f"Missing pcg_component on spawned {vol_label}!")
        pcg_comp.set_graph(graphs[graph_name])
        pcg_comp.set_editor_property("seed", PCG_FIXED_SEED)
        pcg_comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
        pcg_comp.set_editor_property("activated", True)

    unreal.log(f"[ARCH-006] Spawned PCG spatial guide splines & all {len(volume_specs)} APCGVolume actors (Seed={PCG_FIXED_SEED}).")


# ---------------------------------------------------------------------------
# 7. Sky, Clouds, Canopy Shafts, Fog, EV100 Exposure & 8 Native Niagara Systems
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
    MEL.set_material_instance_scalar_parameter_value(mi_night_vis, "NightIntensity", 0.42)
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
    unreal.log(f"[ARCH-006] Saved lighting assets under {LIGHTING_DIR}.")
    return mi_cloud, mi_night_vis, mi_night_cap


def _spawn_canopy_light_shafts(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
) -> int:
    shaft_sm = EAL.load_asset("/Engine/BasicShapes/Cylinder") or EAL.load_asset("/Engine/BasicShapes/Plane")
    if shaft_sm is None:
        raise RuntimeError("Missing engine cylinder mesh /Engine/BasicShapes/Cylinder for MurimCanopyShafts!")
    mi_shaft = _load_required("/Game/VFX/MI_CanopyLightShaft")

    actor = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    actor.set_actor_label("MurimCanopyShafts_HomeValley")
    actor.set_folder_path("DL_LightingVFX")
    actor.tags = [TAG_CANOPY_SHAFTS]
    _set_always_loaded(actor)
    if actor.root_component is not None:
        actor.root_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)

    ism_actor = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    ism_actor.set_actor_label("ISM_CanopyLightShafts")
    ism_actor.set_folder_path("DL_LightingVFX")
    _set_always_loaded(ism_actor)

    ism = unreal.new_object(unreal.InstancedStaticMeshComponent, outer=ism_actor, name="ISM_CanopyLightShafts")
    ism.set_static_mesh(shaft_sm)
    ism.set_material(0, mi_shaft)
    ism.set_cull_distances(18000, 26000)
    ism.set_collision_profile_name("NoCollision")
    ism.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    ism.set_editor_property("cast_shadow", False)
    for prop, val in (("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False)):
        try:
            ism.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    ism_actor.set_editor_property("root_component", ism)
    if hasattr(ism_actor, "add_instance_component"):
        ism_actor.add_instance_component(ism)

    s_rng = random.Random(20260808)
    shaft_centers: List[Tuple[float, float]] = [
        (-9750.0, 12650.0), (-9100.0, 13200.0), (-8500.0, 13700.0), (-10200.0, 13400.0),
        (-8850.0, 12300.0), (-8200.0, 12850.0), (-7700.0, 14100.0), (-7300.0, 13500.0),
        (-9450.0, 13900.0), (-10800.0, 11850.0), (-4500.0, 22400.0), (-2600.0, 21700.0),
        (8200.0, 18200.0), (11400.0, 19500.0),
    ]
    for _ in range(1800):
        if len(shaft_centers) >= 28:
            break
        sx = s_rng.uniform(-48000.0, 42000.0)
        sy = s_rng.uniform(-32000.0, 38000.0)
        if sampler.in_waterway(sx, sy, 2200.0) or sampler.in_open_clearing(sx, sy) or sampler.aux_weight("ClearingTurf", sx, sy) > 0.15:
            continue
        if sampler.mask_weight("Woodland", sx, sy) > 0.50 and sampler.slope_deg(sx, sy) < 24.0:
            if all(math.hypot(sx - px, sy - py) > 1800.0 for px, py in shaft_centers):
                shaft_centers.append((sx, sy))

    transforms: List[unreal.Transform] = []
    for cx, cy in shaft_centers:
        gz = sampler.height_cm(cx, cy)
        # AR-P0-04 / VR-P1-04: Slender, elongated sunlit beams anchored high through canopy gaps (zero stubby crown blobs!)
        r_sc = s_rng.uniform(1.6, 2.3)
        h_sc = s_rng.uniform(26.0, 34.0)
        rot = unreal.Rotator(
            pitch=-36.0 + s_rng.uniform(-2.0, 2.0),
            yaw=128.0 + s_rng.uniform(-4.0, 4.0),
            roll=0.0,
        )
        transforms.append(
            unreal.Transform(
                location=unreal.Vector(cx, cy, gz + h_sc * 40.0),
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

    shaft_count = _spawn_canopy_light_shafts(eas, sampler)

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

    sky_atmo = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    sky_atmo.set_actor_label("SkyAtmosphere_HomeValley")
    sky_atmo.set_folder_path("DL_LightingVFX")
    _set_always_loaded(sky_atmo)
    atmo_c = sky_atmo.get_component_by_class(unreal.SkyAtmosphereComponent)
    if atmo_c is not None:
        # AR-P0-04 / VR-P2-02: Crisp alpine Option B clarity; tames Dawn forward-scatter glare veil while keeping golden Dusk!
        atmo_c.set_editor_property("mie_scattering_scale", 0.0014)
        atmo_c.set_editor_property("mie_anisotropy", 0.68)
        atmo_c.set_editor_property("rayleigh_scattering_scale", 0.036)
        try:
            atmo_c.set_editor_property("aerial_pespective_view_distance_scale", 3.2)
        except Exception:  # noqa: BLE001
            pass

    sky_light = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0.0, 0.0, 4000.0), unreal.Rotator(0.0, 0.0, 0.0))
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

    sky_sphere_sm = EAL.load_asset("/Engine/EngineSky/SM_SkySphere") or EAL.load_asset("/Engine/BasicShapes/Sphere")
    if sky_sphere_sm is not None:
        sphere_rad_cm = max(1.0, float(sky_sphere_sm.get_bounds().box_extent.x))
        vis_scale = 4500000.0 / sphere_rad_cm
        cap_scale = 4300000.0 / sphere_rad_cm
        for dome_label, dome_mat, in_main_pass, in_sky_cap, s_val in (
            ("NightSkyDome_Visible", mi_night_vis, True, False, vis_scale),
            ("NightSkyDome_SkyCaptureFill", mi_night_cap, False, True, cap_scale),
        ):
            dome = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
            dome.set_actor_label(dome_label)
            dome.set_folder_path("DL_LightingVFX")
            dome.set_actor_scale3d(unreal.Vector(s_val, s_val, s_val))
            _set_always_loaded(dome)
            dc = dome.static_mesh_component
            _configure_non_shadow_static_mesh(dc, sky_sphere_sm, dome_mat)
            _set_required_editor_property(dc, "render_in_main_pass", in_main_pass, dome_label)
            _set_required_editor_property(dc, "visible_in_real_time_sky_captures", in_sky_cap, dome_label)

    clouds = eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
    clouds.set_actor_label("VolumetricCloud_HomeValley")
    clouds.set_folder_path("DL_LightingVFX")
    _set_always_loaded(clouds)
    vc_c = clouds.get_component_by_class(unreal.VolumetricCloudComponent)
    if vc_c is not None:
        vc_c.set_editor_property("material", mi_cloud)
        # AR-P0-04: High-altitude alpine cloud deck (1.85..4.25 km) so clouds frame sky cleanly above valley peaks!
        vc_c.set_editor_property("layer_bottom_altitude", 1.85)
        vc_c.set_editor_property("layer_height", 2.4)
        vc_c.set_editor_property("tracing_max_distance", 85.0)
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

    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0.0, 0.0, 2000.0), unreal.Rotator(0.0, 0.0, 0.0))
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
        ("volumetric_fog_scattering_distribution", 0.42),
        ("volumetric_fog_extinction_scale", 0.58),
        ("volumetric_fog_distance", 75000.0),
    ):
        try:
            fog_c.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass

    if not hasattr(unreal, "LocalFogVolume"):
        raise RuntimeError("unreal.LocalFogVolume unavailable! Required by DEC-056 / ARCH-006.")
    # AR-P0-04: 4 broad, overlapping stratified shan-shui valley & slope mist bands (ZERO isolated flat river-mouth fog disk!)
    local_fog_pockets = [
        ("LocalFog_NaturalPool", unreal.Vector(-38000.0, 22000.0, 1800.0), unreal.Vector(1350.0, 1150.0, 145.0), 0.0, 0.0),
        ("LocalFog_UpperGorge", unreal.Vector(12000.0, 32000.0, 4200.0), unreal.Vector(1450.0, 1150.0, 165.0), 0.0, 0.0),
        ("LocalFog_SouthSaddle", unreal.Vector(-66000.0, 28000.0, 4600.0), unreal.Vector(1550.0, 1250.0, 185.0), 0.0, 0.0),
        ("LocalFog_SectFlank", unreal.Vector(-18000.0, -24000.0, 4200.0), unreal.Vector(1450.0, 1200.0, 165.0), 0.0, 0.0),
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
                ("height_fog_falloff", 1.35),
                ("fog_albedo", unreal.LinearColor(0.76, 0.84, 0.92, 1.0)),
                ("fog_phase_g", 0.32),
            ):
                try:
                    lfc.set_editor_property(prop, val)
                except Exception:  # noqa: BLE001
                    pass

    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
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
            ("bloom_intensity", 0.10),
            ("override_bloom_threshold", True),
            ("bloom_threshold", 2.45),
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

    mist_z = sampler.height_cm(-52000.0, 28000.0) + 1450.0
    blossom_z = sampler.height_cm(-8200.0, 14900.0) + 460.0
    mote_z = sampler.height_cm(-9600.0, 12800.0) + 340.0
    firefly_z = sampler.pool_water_z + 185.0

    vfx_defs = [
        ("NS_ValleyMist", "/Game/VFX/NS_ValleyMist", TAG_VALLEY_MIST_VFX, unreal.Vector(-52000.0, 28000.0, mist_z), False, (1.45, 1.45, 1.15)),
        ("NS_RainPrecipitation", "/Game/VFX/NS_RainPrecipitation", TAG_RAIN_VFX, unreal.Vector(-15000.0, 0.0, 2400.0), False, (1.0, 1.0, 1.0)),
        ("NS_SnowPrecipitation", "/Game/VFX/NS_SnowPrecipitation", TAG_SNOW_VFX, unreal.Vector(-15000.0, 0.0, 2400.0), False, (1.0, 1.0, 1.0)),
        ("NS_AutumnLeaves", "/Game/VFX/NS_AutumnLeaves", TAG_AUTUMN_LEAVES_VFX, unreal.Vector(-15000.0, 0.0, 1800.0), False, (1.0, 1.0, 1.0)),
        ("NS_SpringBlossomPetals", "/Game/VFX/NS_SpringBlossomPetals", TAG_BLOSSOM_PETALS_VFX, unreal.Vector(-8200.0, 14900.0, blossom_z), True, (1.15, 1.15, 1.0)),
        ("NS_SunlitMotes", "/Game/VFX/NS_SunlitMotes", TAG_SUNLIT_MOTES_VFX, unreal.Vector(-9600.0, 12800.0, mote_z), True, (1.0, 1.0, 1.0)),
        ("NS_Fireflies", "/Game/VFX/NS_Fireflies", TAG_FIREFLIES_VFX, unreal.Vector(-34800.0, 22400.0, firefly_z), False, (1.80, 1.65, 1.25)),
        ("NS_WindGustStreaks", "/Game/VFX/NS_WindGustStreaks", TAG_WIND_GUST_VFX, unreal.Vector(-15000.0, 0.0, 1200.0), True, (1.0, 1.0, 1.0)),
    ]
    for label, asset_path, tag, loc, auto_act, v_scale in vfx_defs:
        ns_asset = _load_required(asset_path)
        n_actor = eas.spawn_actor_from_class(unreal.NiagaraActor, loc, unreal.Rotator(0.0, 0.0, 0.0))
        n_actor.set_actor_label(label)
        n_actor.set_folder_path("DL_LightingVFX")
        n_actor.tags = [tag]
        n_actor.set_actor_scale3d(unreal.Vector(*v_scale))
        _set_always_loaded(n_actor)
        nc = n_actor.niagara_component
        nc.set_asset(ns_asset)
        nc.set_editor_property("auto_activate", auto_act)
        try:
            nc.set_editor_property("bounds_scale", 8.0)
        except Exception:  # noqa: BLE001
            pass

    unreal.log(
        f"[ARCH-006] Configured lighting & VFX: MurimSun (ContactShadowLength=0.045), MurimCanopyShafts ({shaft_count}), "
        f"MurimMoon (1.8 deg), SkyLight (real_time_capture=True), VolumetricCloud, Volumetric Fog + 4 LocalFogVolumes, "
        f"HDR ACES PostProcessVolume (ColorGradingIntensity=0.0), and 8 tagged Niagara VFX actors."
    )


# ---------------------------------------------------------------------------
# 8. Post-PCG Finalize, Budget & Contract Audit, and BeginPlay Zero-Hitch Lock
# ---------------------------------------------------------------------------

def finalize_and_audit_level() -> int:
    """Reload L_HomeValley after PCGWorldPartitionBuilder, audit all contracts, lock bActivated=False & save."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    if not les.load_level(MAP_PATH):
        raise RuntimeError(f"Failed to load {MAP_PATH} for post-PCG finalize!")

    all_actors = eas.get_all_level_actors()

    # 1. Verify all 8 PCG graphs exist and wire MurimClearingExclude subtraction
    for gname in PCG_GRAPH_NAMES:
        g = _load_required(f"{PCG_DIR}/{gname}")
        has_diff = False
        has_excl = False
        for node in g.get_editor_property("nodes"):
            st = node.get_settings()
            if st is None:
                continue
            cname = st.get_class().get_name()
            if cname == "PCGDifferenceSettings":
                has_diff = True
            elif cname == "PCGDataFromActorSettings":
                sel = st.get_editor_property("actor_selector")
                if str(sel.get_editor_property("actor_selection_tag")) == TAG_CLEARING_EXCLUDE:
                    has_excl = True
        if not (has_diff and has_excl):
            raise RuntimeError(f"ARCH-006 contract failure: {gname} missing MurimClearingExclude PCGDifference wiring!")

    # 2. Collect baked PCG HISMC/ISM instances, audit properties, and lock bActivated=False + GenerateOnDemand
    pcg_volumes = [a for a in all_actors if a.get_class().get_name() == "PCGVolume"]
    if len(pcg_volumes) != 8:
        raise RuntimeError(f"Expected 8 APCGVolume actors in {MAP_PATH}, found {len(pcg_volumes)}!")

    tree_meshes = {
        "SM_Tree_Deciduous_01", "SM_Tree_Deciduous_02", "SM_Tree_Deciduous_03",
        "SM_Tree_Pine_01", "SM_Tree_Pine_02",
        "SM_Bamboo_Grove_01", "SM_Bamboo_Grove_02",
        "SM_Tree_Willow_01", "SM_Tree_Willow_02",
    }
    flora_wpo_8500 = {
        "SM_Groundcover_Wildflower_01", "SM_Groundcover_Reed_01", "SM_Groundcover_Shrub_01",
        "SM_Debris_Fern_01", "SM_Aquatic_WaterLily_01", "SM_Aquatic_SubmergedRush_01",
    }
    terrain_collision_meshes = {
        "SM_Rock_Cliff_01", "SM_Rock_Cliff_02",
        "SM_Rock_Boulder_01", "SM_Rock_Boulder_02",
        "SM_Rock_Scree_01", "SM_Rock_Scree_02",
        "SM_Debris_FallenLog_01",
    }

    counts: Dict[str, int] = {}
    vol_totals: Dict[str, int] = {}
    ism_comp_count = 0

    for vol in pcg_volumes:
        vlbl = vol.get_actor_label()
        pcg_comp = vol.get_editor_property("pcg_component")
        if pcg_comp is None:
            raise RuntimeError(f"Missing PCGComponent on {vlbl}")

        comps = vol.get_components_by_class(unreal.InstancedStaticMeshComponent)
        v_tot = 0
        for comp in comps:
            sm = comp.get_editor_property("static_mesh")
            if sm is None:
                continue
            n_inst = int(comp.get_instance_count())
            if n_inst <= 0:
                continue
            ism_comp_count += 1
            sm_name = sm.get_name()
            counts[sm_name] = counts.get(sm_name, 0) + n_inst
            v_tot += n_inst

            # Audit 4 CPD floats
            ncpd = int(comp.get_editor_property("num_custom_data_floats"))
            if ncpd != 4:
                raise RuntimeError(f"ARCH-006 contract failure: {vlbl}/{sm_name} num_custom_data_floats={ncpd} != 4")

            # Audit 2-slot Bark + Foliage materials on all 9 tree species (order-independent per FBX slot layout)
            if sm_name in tree_meshes:
                m0 = comp.get_material(0)
                m1 = comp.get_material(1)
                slot_names = [m.get_name() for m in (m0, m1) if m is not None]
                has_bark = any(n.startswith("MI_Bark_") for n in slot_names)
                has_foliage = any(n.startswith("MI_Foliage_") for n in slot_names)
                if not (has_bark and has_foliage):
                    raise RuntimeError(
                        f"ARCH-006 2-slot tree material violation on {vlbl}/{sm_name}: slots={slot_names}"
                    )
                wpo = int(comp.get_editor_property("world_position_offset_disable_distance"))
                if wpo != 11000:
                    raise RuntimeError(f"ARCH-006 WPO violation on {vlbl}/{sm_name}: {wpo} != 11000")

            if sm_name in flora_wpo_8500:
                wpo = int(comp.get_editor_property("world_position_offset_disable_distance"))
                if wpo != 8500:
                    raise RuntimeError(f"ARCH-006 WPO violation on {vlbl}/{sm_name}: {wpo} != 8500")

            if sm_name in terrain_collision_meshes:
                cprof = str(comp.get_collision_profile_name())
                if cprof != COLLISION_PROFILE_TERRAIN:
                    raise RuntimeError(f"ARCH-006 collision violation on {vlbl}/{sm_name}: '{cprof}' != '{COLLISION_PROFILE_TERRAIN}'")

            # VR2-P1-02a CRITICAL RUSH HALO FIX: Enforce bAffectDistanceFieldLighting=False on ALL baked aquatic &
            # non-boulder PCG ISM/HISMC components so submerged rushes & water-lilies NEVER trigger MDF water foam!
            if sm_name not in ("SM_Rock_Boulder_01", "SM_Rock_Boulder_02"):
                prev_df = bool(comp.get_editor_property("affect_distance_field_lighting"))
                if prev_df:
                    comp.set_editor_property("affect_distance_field_lighting", False)
                    unreal.log(f"[REM2-TA-UE] Forced affect_distance_field_lighting=False on {vlbl}/{sm_name} (was True!)")
                elif sm_name in ("SM_Aquatic_SubmergedRush_01", "SM_Aquatic_WaterLily_01"):
                    unreal.log(f"[REM2-TA-UE] Verified affect_distance_field_lighting=False on {vlbl}/{sm_name}")

        vol_totals[vlbl] = v_tot
        if v_tot <= 0:
            raise RuntimeError(f"ARCH-006 PCG generation failure: {vlbl} produced 0 serialized instances!")

        # Lock BeginPlay zero-hitch runtime flags (PC-04 / ARCH-006)
        pcg_comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
        pcg_comp.set_editor_property("activated", False)

    # 3. Verify every contracted mesh species spawned > 0 instances & strict DEC-052 / DEC-056 / DEC-064 budgets
    expected_species = {Path(p).name for p in MESH_EXPECTED_HEIGHT_M}
    missing_species = sorted(expected_species - set(counts.keys()))
    if missing_species:
        raise RuntimeError(f"ARCH-006 PCG missing species (0 instances): {missing_species}. Counts={counts}")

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
        counts.get("SM_Rock_Cliff_01", 0) + counts.get("SM_Rock_Cliff_02", 0)
        + counts.get("SM_Rock_Boulder_01", 0) + counts.get("SM_Rock_Boulder_02", 0)
        + counts.get("SM_Rock_Scree_01", 0) + counts.get("SM_Rock_Scree_02", 0)
    )
    total_debris = (
        counts.get("SM_Debris_Fern_01", 0) + counts.get("SM_Debris_FallenLog_01", 0)
        + counts.get("SM_Debris_GroundStone_01", 0) + counts.get("SM_Debris_CobbleScatter_01", 0)
    )
    total_aquatic = counts.get("SM_Aquatic_WaterLily_01", 0) + counts.get("SM_Aquatic_SubmergedRush_01", 0)
    total_flora = total_decid + total_pine + total_bamboo + total_willow + total_gc + total_aquatic + counts.get("SM_Debris_Fern_01", 0)
    total_all = total_decid + total_pine + total_bamboo + total_willow + total_gc + total_rocks + total_debris + total_aquatic

    unreal.log(
        f"[ARCH-006] Live PCG baked counts ({ism_comp_count} ISM/HISMC components): "
        f"decid={total_decid} (<=6000), pine={total_pine} (<=3500), bamboo={total_bamboo} (<=4000), "
        f"willow={total_willow} (180..600), pcg_gc={total_gc} (<=15000), rocks={total_rocks}, "
        f"debris={total_debris} (<=18000), aquatic={total_aquatic} (<=450), flora={total_flora} (<=65000), total={total_all}."
    )
    for k in sorted(counts):
        unreal.log(f"[ARCH-006]   {k}: {counts[k]}")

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
            f"DEC-052/DEC-056/DEC-064 PCG instance budget violation: decid={total_decid}, pine={total_pine}, "
            f"bamboo={total_bamboo}, willow={total_willow}, pcg_gc={total_gc}, debris={total_debris}, "
            f"aquatic={total_aquatic}, flora={total_flora}"
        )

    # 4. Audit lighting, PPV, SkyLight, Landscape, RVT, LocalFog & Niagara contracts
    landscapes = [a for a in all_actors if a.get_class().get_name() == "Landscape"]
    rvt_vols = [a for a in all_actors if a.get_class().get_name() == "RuntimeVirtualTextureVolume"]
    local_fogs = [a for a in all_actors if TAG_LOCAL_FOG in a.tags]
    niagara_actors = [a for a in all_actors if a.get_class().get_name() == "NiagaraActor"]
    if not landscapes or len(rvt_vols) != 2 or len(local_fogs) != 4 or len(niagara_actors) != 8:
        raise RuntimeError(
            f"Core scene actor count mismatch: landscapes={len(landscapes)}, rvt={len(rvt_vols)}, "
            f"local_fogs={len(local_fogs)}, niagara={len(niagara_actors)}"
        )

    verified = {"sun": False, "moon": False, "skylight": False, "ppv": False}
    for actor in all_actors:
        lbl = actor.get_actor_label()
        if lbl == "DirectionalLight_MurimSun":
            if abs(float(actor.light_component.get_editor_property("contact_shadow_length")) - 0.045) > 1e-4:
                raise RuntimeError("MurimSun contact_shadow_length != 0.045")
            verified["sun"] = True
        elif lbl == "DirectionalLight_MurimMoon":
            if abs(float(actor.light_component.get_editor_property("light_source_angle")) - 1.8) > 1e-3:
                raise RuntimeError("MurimMoon light_source_angle != 1.8")
            verified["moon"] = True
        elif lbl == "SkyLight_HomeValley":
            slc = actor.light_component
            if not bool(slc.get_editor_property("real_time_capture")) or not bool(slc.get_editor_property("lower_hemisphere_is_black")):
                raise RuntimeError("SkyLight real_time_capture / lower_hemisphere_is_black contract failed")
            verified["skylight"] = True
        elif lbl == "PostProcessVolume_HomeValley":
            st = actor.get_editor_property("settings")
            if abs(float(st.get_editor_property("color_grading_intensity"))) > 1e-5:
                raise RuntimeError("PostProcessVolume color_grading_intensity != 0.0")
            verified["ppv"] = True
    if not all(verified.values()):
        raise RuntimeError(f"Lighting/PPV contract audit incomplete: {verified}")

    if not les.save_current_level():
        raise RuntimeError(f"Failed to save finalized {MAP_PATH}!")
    les.save_all_dirty_levels()
    unreal.log(f"[ARCH-006] FINALIZE PASSED: All 8 PCG volumes audited & locked (bActivated=False, GenerateOnDemand). Saved {MAP_PATH}.")
    return 0


# ---------------------------------------------------------------------------
# Main Entry
# ---------------------------------------------------------------------------

def main() -> int:
    stage = os.environ.get("MURIM_ASSEMBLE_STAGE", "assemble").strip().lower()
    if "--post-pcg-finalize" in sys.argv or stage == "finalize":
        return finalize_and_audit_level()

    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))

    if stage == "rebuild_graphs":
        graphs = build_pcg_graphs(vars_cfg)
        les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        if not les.load_level(MAP_PATH):
            raise RuntimeError(f"Failed to load {MAP_PATH} for rebuild_graphs!")
        for actor in eas.get_all_level_actors():
            if actor.get_class().get_name() == "PCGVolume":
                pcg_comp = actor.get_editor_property("pcg_component")
                lbl = actor.get_actor_label()
                gname = lbl.replace("PCGVolume_", "PCG_")
                if pcg_comp is not None and gname in graphs:
                    pcg_comp.set_graph(graphs[gname])
                    pcg_comp.set_editor_property("seed", PCG_FIXED_SEED)
                    pcg_comp.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
                    pcg_comp.set_editor_property("activated", True)
        les.save_current_level()
        les.save_all_dirty_levels()
        unreal.log("[ARCH-006] REBUILD_GRAPHS COMPLETE: Updated all 8 PCGGraphs and re-armed APCGVolumes.")
        return 0

    unreal.log("[ARCH-006] Starting v0.1.4 / PC-04 Native 2521x2521 WorldPartition + Live PCG Home Valley assembly...")
    purge_legacy_workarounds()

    sampler = TerrainFieldSampler(bounds_cfg, vars_cfg)
    build_data_layer_assets()
    graphs = build_pcg_graphs(vars_cfg)
    mi_cloud, mi_night_vis, mi_night_cap = build_lighting_assets()

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

    if not les.new_level(MAP_PATH, is_partitioned_world=True):
        raise RuntimeError(f"Failed to create WorldPartition level {MAP_PATH}")

    world = ues.get_editor_world()
    if world is None:
        raise RuntimeError("Failed to obtain editor UWorld after creating WorldPartition level!")

    build_native_landscape_and_horizon(world, eas, sampler, landscape_cast_dynamic_shadow=True)
    mount_water_meshes(eas, vars_cfg, sampler)
    spawn_pcg_guides_and_volumes(eas, sampler, vars_cfg, graphs)
    configure_lighting_and_vfx(eas, sampler, mi_cloud, mi_night_vis, mi_night_cap)

    if not les.save_current_level():
        raise RuntimeError(f"Failed to save level {MAP_PATH}")
    les.save_all_dirty_levels()

    for legacy in LEGACY_WORKAROUND_ASSETS:
        if EAL.does_asset_exist(legacy):
            raise RuntimeError(f"Legacy workaround asset still exists after assembly: {legacy}")

    all_actors = eas.get_all_level_actors()
    unreal.log(
        f"[ARCH-006] STAGE 1 COMPLETE: Assembled & saved WorldPartition {MAP_PATH} "
        f"(actors={len(all_actors)}, 8 live PCGGraphs & 8 APCGVolumes ready for PCGWorldPartitionBuilder)."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[ARCH-006] FATAL: {exc}")
        raise
