#!/usr/bin/env python3
"""Headless UE 5.8 Home Valley World Assembly Script (v0.1.6 / ARCH-005 / PE-02..PE-04 / DEC-079..DEC-080).

Idempotently builds and saves (100% inside ARCH-005 Owns boundaries):
  - WorldPartition OFPA Level /Game/Maps/L_HomeValley
    (Content/Maps/L_HomeValley.umap, Content/__ExternalActors__/Maps/L_HomeValley/,
     Content/__ExternalObjects__/Maps/L_HomeValley/)
  - Native 2521x2521 (1.0 m XY, ZScale=100.0, 20x20 components, 5x5 proxies)
    WorldPartition ALandscape (cast_dynamic_shadow=True) imported via
    unreal.MurimLandscapeImportLibrary.import_home_valley_landscape(...) from
    v0.1.5 meandering Staging/Terrain/T_HomeValley_H16.png and all 5 biome weightmasks
    (Meadow, Bench, Rock, Woodland, Streambed) plus all 5 auxiliary masks (ClearingTurf,
    Puddle, Flow, Cavity, Talus) sampled by /Game/Core/M_MurimLandscape and PCG guides.
  - 2 aligned RuntimeVirtualTextureVolume actors (RVT_HomeValley_Surface,
    RVT_HomeValley_Height) covering the 2520 m valley.
  - Single 3-tier overlapping distant mountain peak ring SM_HorizonRidgeRing (760 m)
    plus drifting distant perimeter ridge cloud-banks SM_RidgeCloudBank_01.
  - DataLayerAsset definitions under /Game/Maps/L_HomeValley/DataLayers/:
    DL_TerrainWater, DL_FoliageRocks, DL_LightingVFX.
  - Full-span uncropped 1:1 world-aligned water meshes (DEC-073, DEC-074):
    SM_StreamRibbon_01 (Height 140.0 m, world X <= -124000 cm to >= +58000 cm, 0 interior pokes)
    & C1 poly_smin flared SM_NaturalPool_01 at (-340, +210, 2.00) m, plus uncropped
    18-waypoint TAG_STREAM_SPLINE (length >= 210000 cm, SI >= 1.18).
  - Overhanging NE Karst Springhead Grotto & Stepped Cascade at (+58500, +47500, Z=14100 cm):
    Nanite SM_Rock_Cliff_01/02 arch + stepped cascade SM_Rock_Boulder_01/02 shelves +
    sentinel pines + UNTAGGED localized LFV_SpringheadMist (Radius <= 28 m, preserving
    len(MurimLocalFog) == 4 for EC-21 & T-ENG-14).
  - Southern Gorge Curved Canyon Screen (X = -850 -> -1260 m): overlapping Nanite
    SM_Rock_Cliff_01/02 + SM_Rock_Scree_01/02 spurs + SM_Tree_Pine_01/02 occluding the
    southern map edge from all playable +-700 m vantages.
  - All 8 LIVE executed UE 5.8 PCGGraph assets under /Game/Environment/PCG/ paired
    with 8 deterministic APCGVolume actors (Seed=20260101):
      1. PCG_ValleyDeciduous   (<= 6,200, 2.8 m Poisson, 2-slot Bark+Foliage, outer fringe saplings)
      2. PCG_MountainPines     (<= 3,800, 2.4 m Poisson, 2-slot Bark+Foliage, > 22 deg crags & gorge)
      3. PCG_BambooGroves      (<= 4,000, 1.8 m Poisson, 2-slot Bark+Foliage, uncropped meanders)
      4. PCG_WeepingWillows    (180..650, 2.8 m Poisson, 2-slot Bark+Foliage, uncropped meanders & pool)
      5. PCG_ValleyGroundcover (<= 15,000, 14-24 m feathered ClearingTurf fringe shrubs & wildflowers,
                                drip-line shrubs, inner point-bar riparian reeds — ZERO grass per DEC-056!)
      6. PCG_RocksOutcrops     (all 6 Nanite cliff/boulder/scree variants, > 28 deg scree + Talus > 0.35
                                aprons, >= 35 deg cliffs, natural riffle boulders w/ MDF foam; <= 1,800 total)
      7. PCG_WoodlandDebris    (<= 20,000, shaded ferns, fallen logs w/ MurimTerrain collision,
                                fringe boundary stones, 0.82..1.28 d_norm inner point-bar cobbles)
      8. PCG_AquaticFlora      (<= 450, calm poly_smin Natural Pool cove water-lilies & submerged rushes)
    All 8 PCG graphs wire live v0.2.0-ready MurimClearingExclude PCGDifference subtraction
    (T-ENG-19), keep ClearingTurf >= 0.75 buildable pads 100% tree/boulder/tall-shrub-free
    (EC-20, T-ENG-20), and lock bActivated=False & GenerationTrigger=GenerateOnDemand post-bake.
  - Daytime PD-04 atmosphere & PPV tuning:
    MurimSun (9.4 lux, ContactShadowLength=0.045, CloudShadows=True/0.42), sun-tracked
    MurimCanopyShafts, MurimMoon (1.8 deg), SkyAtmosphere, real-time SkyLight (0.92 Day),
    VolumetricCloud (cloud-shadow dapple), shan-shui HeightFog (10500 cm Day) + 4 tagged
    MurimLocalFog volumes (+ 1 untagged LFV_SpringheadMist), HDR ACES PostProcessVolume
    (AOIntensity=0.48, AORadius=210.0, ColorSaturation=0.96, FilmToe=0.58, ColorGradingIntensity=0.0),
    and all 8 contracted tagged native Niagara VFX actors.

Execution (GPU RHI without -nullrhi). Run 1, 2a, screen_parents, 2a, 2b,
screen_children, 2b, 3, preview in order. For screen_parents, screen_children and
preview use step 3 with MURIM_ASSEMBLE_STAGE changed accordingly. Screening
compiles exact per-point rejection fields into the native graphs; rerun the
sequence after any landscape, seed, guide or candidate distribution changes.
After finalize and preview respectively, use project Python (not Unreal) with
--fringe-report and --stitch-transect to inspect the gitignored results.
  Step 1 (Build level, Landscape, water, grotto, south gorge, guides, 8 PCGGraphs, 8 APCGVolumes, lighting & VFX):
    "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
      -ExecutePythonScript="tools/ue_import/assemble_home_valley.py" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput

  Step 2a (Execute Pass-1 parent & independent PCG graphs via PCGWorldPartitionBuilder):
    "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject /Game/Maps/L_HomeValley \
      -run=WorldPartitionBuilderCommandlet -Builder=PCGWorldPartitionBuilder \
      -AllowCommandletRendering -GenerateComponentEditingModeNormal=true \
      -OneComponentAtATime=true \
      -IncludeGraphNames="PCG_ValleyDeciduous;PCG_MountainPines;PCG_BambooGroves;PCG_RocksOutcrops;PCG_AquaticFlora" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput

  Step 2b (Execute Pass-2 child PCG graphs consuming MurimMotherTrees):
    "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject /Game/Maps/L_HomeValley \
      -run=WorldPartitionBuilderCommandlet -Builder=PCGWorldPartitionBuilder \
      -AllowCommandletRendering -GenerateComponentEditingModeNormal=true \
      -OneComponentAtATime=true \
      -IncludeGraphNames="PCG_WeepingWillows;PCG_ValleyGroundcover;PCG_WoodlandDebris" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput

  Step 3 (Audit baked HISMC/ISM budgets, T-ENG-20 bounds/grotto/gorge/clearings, lock bActivated=False & save):
    MURIM_ASSEMBLE_STAGE=finalize "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
      -ExecutePythonScript="tools/ue_import/assemble_home_valley.py" \
      -unattended -nop4 -nosplash -nosound -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
import os
import random
import shutil
import struct
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

_SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = _SCRIPT_DIR.parents[1]
for _p in (_SCRIPT_DIR, _SCRIPT_DIR.parent, REPO_ROOT / "quality-gates"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from gates.art_quality_gate import read_grayscale_png as _read_png_grayscale  # noqa: E402
from terrain_spline import (  # noqa: E402
    BANK_SAMPLES_PER_SEG,
    classify_bank_curvature_frames,
    DEFAULT_CURVATURE_REF_RADIUS_M,
    DEFAULT_KS_MIN_M,
    catmull_rom_samples as _catmull_rom_samples,
    compute_sinuosity_index as _compute_sinuosity_index,
    evaluate_perturbed_channel as _evaluate_perturbed_channel,
    evaluate_pool_confluence_sdf as _evaluate_pool_confluence_sdf,
    pool_norm_radius as _pool_norm_radius,
    smoothstep as _smoothstep,
)
if not {'--fringe-report', '--stitch-transect'}.intersection(sys.argv):
    import unreal
    from ue_common import load_or_create_asset as _load_or_create, save_asset as _save_asset

    EAL = unreal.EditorAssetLibrary
    ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
    MEL = unreal.MaterialEditingLibrary

PREVIEWS = REPO_ROOT / 'Saved/Previews/Materials'
FRINGE_CELL_M = 12
FRINGE_JITTER_CM = 195.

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
TAG_WATERWAY_BANK_EXCLUDE = "MurimWaterwayBankExclude"
TAG_POOL_INTERIOR_EXCLUDE = "MurimPoolInteriorExclude"
TAG_NATURAL_CLEARING = "MurimNaturalClearing"
TAG_CLEARING_TREE_EXCLUDE = "MurimClearingTreeExclude"
TAG_FRINGE_SEARCH_ZONE = "MurimFringeSearchZone"
TAG_POINTBAR_COBBLE_ZONE = "MurimPointBarCobbleZone"
TAG_TALUS_APRON_ZONE = "MurimTalusApronZone"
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
    "/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01": 0.40,
}


def compute_stream_pivot(vars_cfg: dict) -> Tuple[float, float, float]:
    """Shared uncropped full-span [-1260, +585] m pivot matching tools/dcc/build_water_meshes.py 1:1."""
    pool_cfg = vars_cfg["naturalPoolMeters"]
    ref_dense = _catmull_rom_samples(
        vars_cfg["streamWaypointsMeters"],
        samples_per_seg=18,
        pool_cfg=pool_cfg,
        monotone_z=True,
    )
    cx = 0.5 * (min(p[0] for p in ref_dense) + max(p[0] for p in ref_dense))
    cy = 0.5 * (min(p[1] for p in ref_dense) + max(p[1] for p in ref_dense))
    z_min = min(p[2] for p in ref_dense)
    return cx, cy, z_min


class TerrainFieldSampler:
    """Exact 1:1 sampler for native 2521x2521 T_HomeValley_H16.png, all 10 masks, meandering stream & poly_smin pool."""

    def __init__(self, bounds_cfg: dict, vars_cfg: dict) -> None:
        terrain_dir = REPO_ROOT / "Staging" / "Terrain"
        self.vars_cfg = vars_cfg
        self.pads = vars_cfg['clearingPads']
        if self.pads != bounds_cfg['clearingPads'] or len(self.pads) != 4:
            raise RuntimeError('DEC-079: missing or divergent clearingPads manifests')
        self.routes = [(self.pads[a], self.pads[b]) for a, b in ((0, 1), (0, 2), (2, 3))]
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
        trough_cfg = vars_cfg.get("streamTroughMeters", {})
        self.pool_cfg = pool_cfg
        self.k_smin = float(pool_cfg.get("confluenceSminRadiusM", DEFAULT_KS_MIN_M))
        self.pool_cx = float(pool_cfg["centerX"]) * 100.0
        self.pool_cy = float(pool_cfg["centerY"]) * 100.0
        self.pool_rx = float(pool_cfg["radiusX"]) * 100.0
        self.pool_ry = float(pool_cfg["radiusY"]) * 100.0
        self.pool_water_z = float(pool_cfg["waterSurfaceZ"]) * 100.0
        pang = math.radians(float(pool_cfg["rotationDeg"]))
        self._pool_cos = math.cos(pang)
        self._pool_sin = math.sin(pang)

        seed = int(vars_cfg.get("seed", PCG_FIXED_SEED))
        r_ref_m = float(trough_cfg.get("curvatureRefRadiusM", DEFAULT_CURVATURE_REF_RADIUS_M))
        self.channel_m = _evaluate_perturbed_channel(
            vars_cfg["streamWaypointsMeters"],
            samples_per_seg=BANK_SAMPLES_PER_SEG,
            pool_cfg=pool_cfg,
            seed=seed,
            r_ref_m=r_ref_m,
        )
        self.channel_m = classify_bank_curvature_frames(self.channel_m)
        dense = _catmull_rom_samples(
            vars_cfg["streamWaypointsMeters"],
            samples_per_seg=12,
            pool_cfg=pool_cfg,
            monotone_z=True,
        )
        self.stream_dense_m = dense
        self.stream_segs: List[Tuple[float, float, float, float, float, float, float, float, float]] = []
        for i in range(len(dense) - 1):
            ax, ay, az, aw = (v * 100.0 for v in dense[i])
            bx, by, bz, bw = (v * 100.0 for v in dense[i + 1])
            vx, vy = bx - ax, by - ay
            l2 = vx * vx + vy * vy + 1e-6
            self.stream_segs.append((ax, ay, az, aw, vx, vy, bz - az, bw - aw, l2))

        self._local_pool_ch = [
            s for s in self.channel_m
            if math.hypot(s["x"] - float(pool_cfg["centerX"]), s["y"] - float(pool_cfg["centerY"])) <= 220.0
        ] or list(self.channel_m)
        self._flared_pool_r, self._flared_open_throats = self._compute_flared_pool_profile(n_ang=64)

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

    def _compute_flared_pool_profile(
        self,
        n_ang: int = 64,
        max_vis_r_m: float = 89.0,
    ) -> Tuple[List[float], List[bool]]:
        """Trace exact C1 poly_smin Natural Pool flared shoreline radius around pool center."""
        px0 = float(self.pool_cfg["centerX"])
        py0 = float(self.pool_cfg["centerY"])
        raw_r: List[float] = []
        open_throat: List[bool] = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / float(n_ang)
            ca, sa = math.cos(ang), math.sin(ang)
            r_prev = 36.0
            dw_prev = _evaluate_pool_confluence_sdf(
                px0 + r_prev * ca, py0 + r_prev * sa,
                self._local_pool_ch, self.pool_cfg, k_smin=self.k_smin, springhead_pocket=False,
            )["d_water"]
            crossed = False
            r_hit = max_vis_r_m
            r_cur = r_prev
            while r_cur < max_vis_r_m:
                r_next = min(max_vis_r_m, r_cur + 1.5)
                dw_next = _evaluate_pool_confluence_sdf(
                    px0 + r_next * ca, py0 + r_next * sa,
                    self._local_pool_ch, self.pool_cfg, k_smin=self.k_smin, springhead_pocket=False,
                )["d_water"]
                if dw_prev <= 0.0 and dw_next > 0.0:
                    lo, hi = r_cur, r_next
                    for _ in range(8):
                        mid = 0.5 * (lo + hi)
                        dw_m = _evaluate_pool_confluence_sdf(
                            px0 + mid * ca, py0 + mid * sa,
                            self._local_pool_ch, self.pool_cfg, k_smin=self.k_smin, springhead_pocket=False,
                        )["d_water"]
                        if dw_m <= 0.0:
                            lo = mid
                        else:
                            hi = mid
                    r_hit = 0.5 * (lo + hi)
                    crossed = True
                    break
                r_cur = r_next
                dw_prev = dw_next
            raw_r.append(r_hit)
            open_throat.append(not crossed)
        return raw_r, open_throat

    def flared_pool_boundary_point(self, ang_rad: float, extra_m: float = 0.0) -> Tuple[float, float, bool]:
        """Return (x_cm, y_cm, is_open_throat) along the exact C1 poly_smin flared Natural Pool shoreline."""
        n = len(self._flared_pool_r)
        wrapped = ang_rad % (2.0 * math.pi)
        f_idx = wrapped / (2.0 * math.pi) * float(n)
        i0 = int(f_idx) % n
        i1 = (i0 + 1) % n
        t = f_idx - math.floor(f_idx)
        rad_m = self._flared_pool_r[i0] * (1.0 - t) + self._flared_pool_r[i1] * t + extra_m
        is_open = bool(self._flared_open_throats[i0] or self._flared_open_throats[i1])
        return self.pool_cx + math.cos(ang_rad) * rad_m * 100.0, self.pool_cy + math.sin(ang_rad) * rad_m * 100.0, is_open

    def confluence_sdf_m(self, x_m: float, y_m: float) -> Dict[str, float]:
        return _evaluate_pool_confluence_sdf(
            x_m, y_m, self.channel_m, self.pool_cfg, k_smin=self.k_smin, springhead_pocket=True
        )

    def decompose_mask_rects_cm(
        self,
        mask_buf: bytes,
        min_thresh: float,
        max_thresh: float = 1.01,
        *,
        cell_m: int = 8,
        dilate_cells: int = 0,
        exclude_mask: bytes | None = None,
        exclude_thresh: float = 0.12,
        domain_limit_m: float = 1260.0,
    ) -> List[Tuple[float, float, float, float]]:
        """Pure-stdlib greedy maximal rectangle decomposition of an 8-bit 2521x2521 mask into (cx, cy, hx, hy) cm."""
        res = self.res
        lo_b = int(math.ceil(min_thresh * 255.0 - 1e-6))
        hi_b = int(math.floor(max_thresh * 255.0 + 1e-6))
        ex_b = int(math.ceil(exclude_thresh * 255.0 - 1e-6))
        gh = (res + cell_m - 1) // cell_m
        gw = (res + cell_m - 1) // cell_m
        grid = [bytearray(gw) for _ in range(gh)]
        c_min = max(0, int((1260.0 - domain_limit_m) // cell_m))
        c_max = min(gw, int((1260.0 + domain_limit_m) // cell_m) + 1)

        for gr in range(c_min, c_max):
            r0 = gr * cell_m
            r1 = min(res, r0 + cell_m)
            for gc in range(c_min, c_max):
                c0 = gc * cell_m
                c1 = min(res, c0 + cell_m)
                hit = False
                for r in range(r0, r1):
                    row_off = r * res
                    for c in range(c0, c1):
                        v = mask_buf[row_off + c]
                        if lo_b <= v <= hi_b:
                            if exclude_mask is None or exclude_mask[row_off + c] < ex_b:
                                hit = True
                                break
                    if hit:
                        break
                if hit:
                    grid[gr][gc] = 1

        if dilate_cells > 0:
            dilated = [bytearray(row) for row in grid]
            for gr in range(gh):
                for gc in range(gw):
                    if grid[gr][gc]:
                        r_lo = max(0, gr - dilate_cells)
                        r_hi = min(gh, gr + dilate_cells + 1)
                        c_lo = max(0, gc - dilate_cells)
                        c_hi = min(gw, gc + dilate_cells + 1)
                        for rr in range(r_lo, r_hi):
                            for cc in range(c_lo, c_hi):
                                dilated[rr][cc] = 1
            grid = dilated

        used = [bytearray(gw) for _ in range(gh)]
        rects: List[Tuple[float, float, float, float]] = []
        for gr in range(gh):
            gc = 0
            row_g = grid[gr]
            row_u = used[gr]
            while gc < gw:
                if row_g[gc] and not row_u[gc]:
                    c_end = gc
                    while c_end < gw and row_g[c_end] and not row_u[c_end]:
                        c_end += 1
                    r_end = gr + 1
                    while r_end < gh:
                        rg2 = grid[r_end]
                        ru2 = used[r_end]
                        ok = True
                        for cc in range(gc, c_end):
                            if not rg2[cc] or ru2[cc]:
                                ok = False
                                break
                        if not ok:
                            break
                        r_end += 1
                    for rr in range(gr, r_end):
                        ru_m = used[rr]
                        for cc in range(gc, c_end):
                            ru_m[cc] = 1
                    x0_cm = (-1260.0 + gc * cell_m) * 100.0
                    x1_cm = (-1260.0 + min(res, c_end * cell_m)) * 100.0
                    y0_cm = (-1260.0 + gr * cell_m) * 100.0
                    y1_cm = (-1260.0 + min(res, r_end * cell_m)) * 100.0
                    rects.append((0.5 * (x0_cm + x1_cm), 0.5 * (y0_cm + y1_cm), 0.5 * (x1_cm - x0_cm), 0.5 * (y1_cm - y0_cm)))
                    gc = c_end
                else:
                    gc += 1
        return rects

    def in_waterway(self, x_cm: float, y_cm: float, bank_margin_cm: float = 300.0) -> bool:
        if self.mask_weight("Streambed", x_cm, y_cm) >= 0.14:
            return True
        if self.pool_norm_radius(x_cm, y_cm) <= 1.0 + (bank_margin_cm / max(1.0, self.pool_ry)):
            return True
        dist_cm, hw_cm, _ = self.stream_query(x_cm, y_cm)
        return dist_cm <= (hw_cm + bank_margin_cm)

    def in_open_clearing(self, x_cm: float, y_cm: float) -> bool:
        if self.aux_weight("ClearingTurf", x_cm, y_cm) >= 0.72:
            return True
        if math.hypot(x_cm - (-15000.0), y_cm) < 4200.0:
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
    bounds = sm.get_bounding_box()
    # Below-pivot roots/skirts: same max-Z or full span convention as ARCH-004.
    heights = (bounds.max.z / 100, (bounds.max.z - bounds.min.z) / 100)
    if min(abs(h - expected_height_m) for h in heights) > 0.10 * expected_height_m:
        raise RuntimeError(f'{sm.get_name()} heights {heights} outside {expected_height_m}m ±10%')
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
    min_wx = 1e12
    max_wx = -1e12

    for v in verts:
        wp = xf.transform_location(v)
        min_wx = min(min_wx, float(wp.x))
        max_wx = max(max_wx, float(wp.x))
        if is_pool:
            if wp.z >= sampler.pool_water_z - 5.0 and sampler.pool_norm_radius(wp.x, wp.y) <= 0.88:
                tz = sampler.height_cm(wp.x, wp.y)
                clear = wp.z - tz
                interior_checked += 1
                min_clearance_cm = min(min_clearance_cm, clear)
                if clear <= 0.0:
                    interior_pokes += 1
        else:
            if -125500.0 <= wp.x <= 58500.0 and sampler.pool_norm_radius(wp.x, wp.y) >= 1.15:
                dist_cm, hw_cm, _wz = sampler.stream_query(wp.x, wp.y)
                if dist_cm <= 0.65 * hw_cm:
                    tz = sampler.height_cm(wp.x, wp.y)
                    clear = wp.z - tz
                    interior_checked += 1
                    min_clearance_cm = min(min_clearance_cm, clear)
                    if clear <= 0.0:
                        interior_pokes += 1

    unreal.log(
        f"[ARCH-005] Water alignment audit ({label}): world_X=[{min_wx:.1f}, {max_wx:.1f}] cm, "
        f"checked={interior_checked}, interior_pokes={interior_pokes}, min_clearance={min_clearance_cm:.1f} cm."
    )
    if not is_pool:
        if min_wx > -124000.0 or max_wx < 58000.0:
            raise RuntimeError(
                f"ARCH-005 full-span water contract failure ({label}): world_X=[{min_wx:.1f}, {max_wx:.1f}] cm "
                f"must span <= -124000.0 cm to >= +58000.0 cm!"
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
    # v0.1.5 PD-01/PD-02/DEC-073: Uncropped full-span [-1260, +585] m pivot shared 1:1 with build_water_meshes.py
    cx_m, cy_m, z_min_m = compute_stream_pivot(vars_cfg)
    stream_cx_cm = cx_m * 100.0
    stream_cy_cm = cy_m * 100.0
    stream_z_cm = z_min_m * 100.0

    sm_stream = _load_required("/Game/Environment/Assets/Water/SM_StreamRibbon_01")
    mi_stream = _load_required("/Game/Environment/Assets/Water/MI_Water_Stream")
    s_scale = _mesh_unit_scale(sm_stream, 140.0)
    s_ext = sm_stream.get_bounds().box_extent
    stream_swapped_xy = float(s_ext.y) > float(s_ext.x) * 1.10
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
    # Note: Blender FBX export (axis_forward='X', axis_up='Z') maps local (X,Y) -> (-Y,-X) on BOTH water meshes;
    # using > 1.10x ratio (instead of v0.1.4's 2.0x) aligns SM_NaturalPool_01's flared poly_smin throats 1:1!
    pool_swapped_xy = float(p_ext.y) > float(p_ext.x) * 1.10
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
        f"[ARCH-005] Mounted full-span SM_StreamRibbon_01@({stream_cx_cm:.1f},{stream_cy_cm:.1f},{stream_z_cm:.1f}) "
        f"(swapped_xy={stream_swapped_xy}) & flared SM_NaturalPool_01@({pool_loc.x:.1f},{pool_loc.y:.1f},{pool_loc.z:.1f}) "
        f"(swapped_xy={pool_swapped_xy})."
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


def _pcg_point(location, xf=None):
    pt = unreal.PCGPoint()
    pt.set_editor_property('transform', xf or unreal.Transform(location=location))
    return pt


class _PCGBuilder:
    """Ergonomic, deterministic node & edge builder for UE 5.8 UPCGGraph assets."""

    def __init__(self, graph: unreal.PCGGraph, seed_base: int) -> None:
        self.g = graph
        self._seed = seed_base
        self.rejections = None
        self.live_exclude = None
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
        # Live footprints must be subtracted AFTER jitter/pruning so moving
        # one cannot promote a previously pruned neighbour into the bake.
        diff_nodes = [n for n in diff_nodes if n != self.live_exclude]
        if not diff_nodes:
            return src_node
        node, st = self.add(unreal.PCGDifferenceSettings, x, y)
        st.set_editor_property("mode", unreal.PCGDifferenceMode.DISCRETE)
        st.set_editor_property("density_function", unreal.PCGDifferenceDensityFunction.BINARY)
        st.set_editor_property("keep_zero_density_points", False)
        self.edge(src_node, src_pin, node, "Source")
        for dn in diff_nodes:
            self.edge(dn, "Out", node, "Differences")
        return node

    def build_waterway_exclude_column(self, bank_margin_cm: float = 500.0, x: int = -600, y: int = 600):
        """Exact 2521x2521 Streambed-mask box exclusion covering full [-1260, +585] m meanders & poly_smin pool."""
        tag = TAG_WATERWAY_BANK_EXCLUDE if bank_margin_cm >= 350.0 else TAG_WATERWAY_EXCLUDE
        return self.get_actors_by_tag(
            tag,
            mode=unreal.PCGGetDataFromActorMode.PARSE_ACTOR_COMPONENTS,
            use_spline_node=False,
            x=x,
            y=y,
        )

    def build_pool_interior_exclude_column(self, x: int = -600, y: int = 760):
        """Exact open Natural Pool interior exclusion (prevents stray submerged boulders/reeds in calm pool water!)."""
        return self.get_actors_by_tag(
            TAG_POOL_INTERIOR_EXCLUDE,
            mode=unreal.PCGGetDataFromActorMode.PARSE_ACTOR_COMPONENTS,
            use_spline_node=False,
            x=x,
            y=y,
        )

    def build_clearing_exclude_column(self, x: int = -600, y: int = 960, *, tree_pad: bool = False):
        """Exact 2521x2521 ClearingTurf >= 0.72/0.75 box exclusion preserving 100% buildable cores (EC-20)."""
        tag = TAG_CLEARING_TREE_EXCLUDE if tree_pad else TAG_NATURAL_CLEARING
        return self.get_actors_by_tag(
            tag,
            mode=unreal.PCGGetDataFromActorMode.PARSE_ACTOR_COMPONENTS,
            use_spline_node=False,
            x=x,
            y=y,
        )

    def build_v020_clearing_exclude_node(self, x: int = 200, y: int = 960):
        """v0.2.0-ready MurimClearingExclude actor volume subtraction (verified by T-ENG-19!)."""
        self.live_exclude = self.get_actors_by_tag(
            TAG_CLEARING_EXCLUDE, mode=unreal.PCGGetDataFromActorMode.PARSE_ACTOR_COMPONENTS,
            x=x, y=y,
        )
        self.rejections, rejection_settings = self.add(unreal.PCGCreatePointsSettings, x, y + 170)
        # Distance returns default zero on empty data. Anchor outside the world.
        rejection_settings.set_editor_property('points_to_create', [_pcg_point(unreal.Vector(200000, 0, 0))])
        self.rejections.set_editor_property('node_title', 'ProjectedRejects')
        return self.live_exclude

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
        # The first execution materializes candidates at final transforms. The
        # second executes exactly the same samplers with the sparse exclusion
        # field compiled by screen_candidates. No baked ISM is hand-edited.
        near = self.distance_to_target(src_node, self.rejections, 'ToRejectedCm', 10.,
                                       src_pin=src_pin, x=x, y=y)
        valid = self.filter_attr(near, 'ToRejectedCm', unreal.PCGAttributeFilterOperator.GREATER,
                                 0.5, x=x+180, y=y)
        pin = 'InsideFilter'
        if self.g.get_name() == 'PCG_ValleyGroundcover' and y in (-220, 200):
            # Both paths have merged all input branches by this point.
            spacing = 68 if y == -220 else 220
            valid = self.self_prune(valid, spacing, src_pin=pin, x=x+320, y=y)
            valid.set_editor_property('node_title', f'FringePrune{spacing}')
            valid.get_settings().set_editor_property('enabled', False)
            pin = 'Out'
        diff, settings = self.add(unreal.PCGDifferenceSettings, x+690, y)
        settings.set_editor_property('mode', unreal.PCGDifferenceMode.DISCRETE)
        settings.set_editor_property('density_function', unreal.PCGDifferenceDensityFunction.BINARY)
        settings.set_editor_property('keep_zero_density_points', False)
        self.edge(valid, pin, diff, 'Source')
        self.edge(self.live_exclude, 'Out', diff, 'Differences')
        src_node, src_pin = diff, 'Out'
        node, st = self.add(unreal.PCGStaticMeshSpawnerSettings, x+600, y)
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
    # 1. PCG_ValleyDeciduous (<= 6,200, 2.8 m Poisson, 2-slot Bark+Foliage, CPD1=1.0 on _03,
    #    plus 0.65-0.80x outer meadow-fringe edge saplings restricted to 0.12 <= ClearingTurf < 0.32!)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_ValleyDeciduous")
    b = _PCGBuilder(g, 1001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(580.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050, tree_pad=True)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    # Main Woodland hillside deciduous canopy (Z in 480..10800 cm, slope <= 33 deg)
    pts = b.surface_sampler(ls, 0.0040, looseness=1.15, point_extents=140.0, x=-1300, y=0)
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

    # Branch C (v0.1.5 PD-03): Feathered outer meadow-fringe young edge saplings (0.65-0.80x SM_Tree_Deciduous_02/03
    # strictly restricted to 0.12 <= ClearingTurf < 0.32 so ClearingTurf >= 0.75 cores stay 100% open!)
    sap_zone = b.get_actors_by_tag(TAG_FRINGE_SEARCH_ZONE, use_spline_node=True, x=-1200, y=680)
    sap_pts = b.spline_sampler_interior(sap_zone, 900.0, unbounded=True, x=-980, y=680)
    sap_pts = b.transform_points(sap_pts, offset_min=(-260.0, -260.0, 0.0), offset_max=(260.0, 260.0, 0.0), scale_min=1.0, scale_max=1.0, x=-780, y=680)
    sap_pts = b.project_onto_landscape(sap_pts, ls, project_rotations=False, x=-580, y=680)
    sap_pts = b.filter_range(sap_pts, "$Position.Z", 460.0, 9600.0, x=-420, y=680)
    sap_pts = b.slope_filter(sap_pts, 0.0, 26.0, src_pin="InsideFilter", x=-260, y=680)
    sap_pts = b.subtract_regions(sap_pts, [water_ex, v020_ex], x=-60, y=680)
    sap_split, sap_st = b.add(unreal.PCGAttributeNoiseSettings, 520, 680)
    sap_st.set_editor_property("input_source", _sel_in("$Density"))
    sap_st.set_editor_property("output_target", _sel_out("SapRoll"))
    sap_st.set_editor_property("mode", unreal.PCGAttributeNoiseMode.SET)
    sap_st.set_editor_property("noise_min", 0.0)
    sap_st.set_editor_property("noise_max", 1.0)
    b.edge(sap_pts, "Out", sap_split, "In")
    sap_filt = b.filter_attr(sap_split, "SapRoll", OP.LESSER, 0.62, x=680, y=680)

    sap2_xf = b.transform_points(
        sap_filt, src_pin="InsideFilter",
        offset_min=(0.0, 0.0, -30.0), offset_max=(0.0, 0.0, -25.0),
        rot_min=(-3.0, 0.0, -3.0), rot_max=(3.0, 360.0, 3.0),
        scale_min=0.65, scale_max=0.80, x=860, y=580,
    )
    sap2_cpd = b.attach_cpd_quad(sap2_xf, blossom_flag=0.0, x=1020, y=580)
    sp_sap2 = b.spawn_meshes(sap2_cpd, [(d_dec2, 100)], x=1560, y=580)

    sap3_xf = b.transform_points(
        sap_filt, src_pin="OutsideFilter",
        offset_min=(0.0, 0.0, -30.0), offset_max=(0.0, 0.0, -25.0),
        rot_min=(-3.0, 0.0, -3.0), rot_max=(3.0, 360.0, 3.0),
        scale_min=0.65, scale_max=0.80, x=860, y=780,
    )
    sap3_cpd = b.attach_cpd_quad(sap3_xf, blossom_flag=1.0, x=1020, y=780)
    sp_sap3 = b.spawn_meshes(sap3_cpd, [(d_dec3, 100)], x=1560, y=780)

    # Export ALL mother tree points on graph Output pin so child graphs (Groundcover/Debris) read them!
    out_merge = b.merge([sp_green, sp_blos, sp_sap2, sp_sap3], x=1780, y=140)
    b.edge(out_merge, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_ValleyDeciduous")
    graphs["PCG_ValleyDeciduous"] = g

    # ------------------------------------------------------------------
    # 2. PCG_MountainPines (<= 3,800, 2.4 m Poisson, 2-slot Bark+Foliage, > 22 deg crags & gorge)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_MountainPines")
    b = _PCGBuilder(g, 2001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(600.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050, tree_pad=True)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    p_main = b.surface_sampler(ls, 0.00140, looseness=1.15, point_extents=140.0, x=-1300, y=0)
    p_main = b.filter_range(p_main, "$Position.Z", 2600.0, 22000.0, x=-1100, y=0)
    p_main = b.filter_attr(p_main, "Meadow", OP.LESSER, 0.35, src_pin="InsideFilter", x=-920, y=0)
    p_main = b.slope_filter(p_main, 6.0, 42.0, src_pin="InsideFilter", x=-740, y=0)

    # Bench-rim, NE springhead crest & Southern Gorge canyon-wall sentinel pines
    rim_zone = b.get_actors_by_tag(TAG_BENCH_RIM_PINE_ZONE, use_spline_node=True, x=-1300, y=340)
    rim_pts = b.spline_sampler_interior(rim_zone, 1700.0, unbounded=True, x=-1100, y=340)
    rim_pts = b.project_onto_landscape(rim_pts, ls, project_rotations=True, x=-920, y=340)
    rim_pts = b.slope_filter(rim_pts, 4.0, 42.0, x=-740, y=340)
    rim_pts = b.bounds_set(rim_pts, 30.0, 30.0, x=-560, y=340)

    p_all = b.merge([p_main, rim_pts], x=-400, y=140)
    p_all = b.subtract_regions(p_all, [water_ex, clear_ex, v020_ex], x=-200, y=140)
    p_all = b.self_prune(p_all, 310.0, x=20, y=140)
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
    # 3. PCG_BambooGroves (<= 4,000, 1.8 m Poisson, 2-slot Bark+Foliage, uncropped meanders & hollows)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_BambooGroves")
    b = _PCGBuilder(g, 3001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(420.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050, tree_pad=True)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    # Branch A: Lower woodland hollows (Z 480..6200 cm, Woodland > 0.42, slope < 29 deg)
    b_slope = b.surface_sampler(ls, 0.0034, looseness=1.15, point_extents=95.0, x=-1300, y=0)
    b_slope = b.filter_attr(b_slope, "Woodland", OP.GREATER, 0.42, x=-1100, y=0)
    b_slope = b.filter_range(b_slope, "$Position.Z", 480.0, 6200.0, src_pin="InsideFilter", x=-920, y=0)
    b_slope = b.slope_filter(b_slope, 0.0, 29.0, src_pin="InsideFilter", x=-740, y=0)

    # Branch B: Uncropped meandering stream-bend & cascade-approach bamboo ecocline via PCGSplineSampler
    st_sp = b.get_actors_by_tag(TAG_STREAM_SPLINE, use_spline_node=True, x=-1400, y=340)
    st_pts = b.spline_sampler_on_spline(st_sp, 380.0, unbounded=True, x=-1200, y=340)
    st_off = b.transform_points(
        st_pts,
        offset_min=(-3200.0, -3200.0, 0.0),
        offset_max=(3200.0, 3200.0, 0.0),
        scale_min=1.0,
        scale_max=1.0,
        x=-1000,
        y=340,
    )
    st_proj = b.project_onto_landscape(st_off, ls, project_rotations=True, x=-820, y=340)
    st_proj = b.filter_range(st_proj, "$Position.Z", 460.0, 9600.0, x=-640, y=340)
    st_proj = b.slope_filter(st_proj, 0.0, 30.0, src_pin="InsideFilter", x=-460, y=340)
    st_proj = b.bounds_set(st_proj, 30.0, 30.0, x=-340, y=340)

    # Branch C: Curated prominent 2-slot bamboo groves matching valley-composition-outline-v2.jpg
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
    # 4. PCG_WeepingWillows (180..650 strict, 2.8 m Poisson, uncropped meander groves & flared pool)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_WeepingWillows")
    b = _PCGBuilder(g, 4001)
    ls = b.get_landscape(-1600, 0)
    water_ex = b.build_waterway_exclude_column(200.0, -1000, 700)
    clear_ex = b.build_clearing_exclude_column(-1000, 1050, tree_pad=True)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1050)

    # Organic alternating left/right riverside & poolside grove pockets following the uncropped meandering spline
    wg_sp = b.get_actors_by_tag(TAG_WILLOW_GROVE_ZONE, use_spline_node=True, x=-1500, y=-60)
    wg_pts = b.spline_sampler_interior(wg_sp, 330.0, unbounded=True, x=-1300, y=-60)
    wg_pts = b.transform_points(wg_pts, offset_min=(-320.0, -320.0, 0.0), offset_max=(320.0, 320.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1100, y=-60)

    # Sparse organic pool bank accents hugging the exact flared poly_smin Natural Pool shoreline
    wp_sp = b.get_actors_by_tag(TAG_POOL_WILLOW_SPLINE, use_spline_node=True, x=-1500, y=240)
    wp_pts = b.spline_sampler_on_spline(wp_sp, 520.0, unbounded=True, x=-1300, y=240)
    wp_pts = b.transform_points(wp_pts, offset_min=(-700.0, -700.0, 0.0), offset_max=(700.0, 700.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1100, y=240)
    wp_pts = b.density_thin(wp_pts, 0.78, x=-940, y=240)

    w_all = b.merge([wg_pts, wp_pts], x=-780, y=60)
    w_all = b.bounds_set(w_all, 30.0, 30.0, x=-660, y=60)
    w_proj = b.project_onto_landscape(w_all, ls, project_rotations=True, x=-520, y=60)
    w_proj = b.filter_range(w_proj, "$Position.Z", 240.0, 6800.0, x=-380, y=60)
    w_proj = b.slope_filter(w_proj, 0.0, 26.0, src_pin="InsideFilter", x=-220, y=60)
    w_proj = b.subtract_regions(w_proj, [water_ex, clear_ex, v020_ex], x=20, y=60)
    w_proj = b.self_prune(w_proj, 280.0, x=220, y=60)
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
    # 5. PCG_ValleyGroundcover (<= 15,000; Wildflowers, Reeds, Drip-Line & 14-24 m Feathered
    #    Clearing-Fringe Dwarf Shrubs ONLY — ZERO grass per DEC-056, ZERO plants in ClearingTurf >= 0.75!)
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
    water_ex = b.build_waterway_exclude_column(400.0, -1100, 900)
    water_ex_tight = b.build_waterway_exclude_column(100.0, -1100, 1550)
    pool_int_ex = b.build_pool_interior_exclude_column(-1100, 1700)
    clear_ex = b.build_clearing_exclude_column(-1100, 1250, tree_pad=False)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1250)

    # Broad union only. Do not subtract max-pooled clearing boxes here: they
    # erase the narrow inner part of the stand before exact point sampling.
    zn = b.get_actors_by_tag(TAG_FRINGE_SEARCH_ZONE, use_spline_node=True, x=-1650, y=-120)

    def sample_fringe(spacing_cm: float, y_pos: int):
        zp = b.spline_sampler_interior(zn, spacing_cm, unbounded=True, x=-1460, y=y_pos)
        j = FRINGE_JITTER_CM
        zp = b.transform_points(zp, offset_min=(-j, -j, 0.0), offset_max=(j, j, 0.0), scale_min=1.0, scale_max=1.0, x=-1260, y=y_pos)
        zp = b.project_onto_landscape(zp, ls, project_rotations=True, x=-1060, y=y_pos)
        zp = b.filter_range(zp, "$Position.Z", 420.0, 9600.0, x=-880, y=y_pos)
        zp = b.slope_filter(zp, 0.0, 26.0, src_pin="InsideFilter", x=-700, y=y_pos)
        zp = b.bounds_set(zp, 20.0, 20.0, x=-520, y=y_pos)
        return b.subtract_regions(zp, [water_ex_tight, v020_ex], x=-320, y=y_pos)

    # Seasonal wildflowers: combine grove edges, pockets and fringe before pruning.
    wf_edge = b.surface_sampler(ls, 0.0085, looseness=1.35, point_extents=60.0, x=-1400, y=-540)
    wf_edge = b.filter_attr(wf_edge, "Meadow", OP.GREATER, 0.35, x=-1200, y=-540)
    wf_edge = b.filter_range(wf_edge, "$Position.Z", 435.0, 8200.0, src_pin="InsideFilter", x=-1020, y=-540)
    wf_edge = b.slope_filter(wf_edge, 0.0, 24.0, src_pin="InsideFilter", x=-840, y=-540)
    wf_edge = b.distance_to_target(wf_edge, mothers, "DistToMotherTree", 2600.0, x=-560, y=-540)
    wf_edge = b.filter_range(wf_edge, "DistToMotherTree", 350.0, 2400.0, x=-380, y=-540)
    wf_edge = b.subtract_regions(wf_edge, [water_ex, clear_ex, v020_ex], src_pin="InsideFilter", x=-160, y=-540)
    wf_edge = b.density_thin(wf_edge, 0.45, x=-40, y=-540)

    wf_zone = b.get_actors_by_tag(TAG_WILDFLOWER_DRIFT_ZONE, use_spline_node=True, x=-1600, y=-340)
    wf_pk = b.spline_sampler_interior(wf_zone, 175.0, unbounded=True, x=-1400, y=-340)
    wf_pk = b.transform_points(wf_pk, offset_min=(-115.0, -115.0, 0.0), offset_max=(115.0, 115.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=-340)
    wf_pk = b.project_onto_landscape(wf_pk, ls, project_rotations=True, x=-1020, y=-340)
    wf_pk = b.filter_range(wf_pk, "$Position.Z", 435.0, 8200.0, x=-840, y=-340)
    wf_pk = b.slope_filter(wf_pk, 0.0, 25.0, src_pin="InsideFilter", x=-660, y=-340)
    wf_pk = b.bounds_set(wf_pk, 20.0, 20.0, x=-480, y=-340)
    wf_pk = b.subtract_regions(wf_pk, [water_ex_tight, clear_ex, v020_ex], x=-260, y=-340)
    wf_pk = b.density_thin(wf_pk, 0.44, x=-80, y=-340)

    wf = b.merge([wf_edge, wf_pk, sample_fringe(245.0, -120)], x=60, y=-220)
    wf = b.transform_points(
        wf,
        offset_min=(0, 0, -2), offset_max=(0, 0, 0), abs_offset=True,
        rot_min=(-5.0, 0.0, -5.0), rot_max=(5.0, 360.0, 5.0),
        abs_rot=True,
        scale_min=0.90, scale_max=1.32,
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

    # Branch B1: Parent-Child Drip-Line Understory Shrubs (250..950 cm around MurimMotherTrees!)
    sh = b.surface_sampler(ls, 0.0022, looseness=1.15, point_extents=90.0, x=-1400, y=100)
    sh = b.filter_attr(sh, "Woodland", OP.GREATER, 0.30, x=-1200, y=100)
    sh = b.filter_range(sh, "$Position.Z", 460.0, 10500.0, src_pin="InsideFilter", x=-1020, y=100)
    sh = b.slope_filter(sh, 0.0, 33.0, src_pin="InsideFilter", x=-840, y=100)
    sh = b.distance_to_target(sh, mothers, "DistToMotherTree", 2000.0, x=-560, y=100)
    sh = b.filter_range(sh, 'DistToMotherTree', 180., 750., x=-380, y=100)
    sh = b.subtract_regions(sh, [water_ex, clear_ex, v020_ex], src_pin="InsideFilter", x=-160, y=100)
    sh = b.self_prune(sh, 210.0, x=40, y=100)
    sh = b.transform_points(
        sh,
        offset_min=(0.0, 0.0, -10.0), offset_max=(0.0, 0.0, -10.0),
        rot_min=(-4.0, 0.0, -4.0), rot_max=(4.0, 360.0, 4.0),
        scale_min=0.88, scale_max=1.34,
        x=320, y=100,
    )

    dwarf = b.transform_points(
        sample_fringe(360.0, 280), offset_min=(0, 0, -10), offset_max=(0, 0, -8),
        abs_offset=True, abs_rot=True, scale_min=0.55, scale_max=0.85, x=320, y=280,
    )
    sh_all = b.merge([sh, dwarf], x=460, y=200)
    sh_cpd = b.attach_cpd_quad(sh_all, blossom_flag=0.0, x=600, y=200)
    d_sh = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01",
        use_hism=True, cull_start_cm=17500, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=8500, visible_in_reflections=False,
    )
    sp_sh = b.spawn_meshes(sh_cpd, [(d_sh, 100)], x=1140, y=200)

    # Branch C: Riparian Reeds hugging inner meander point-bars & flared poly_smin Natural Pool banks
    # AR1-P1-02: Stronger XY jitter + thin breaks up any spline grid; pool_int_ex + Z>=418 cm keeps Winter pool 100% clear!
    r_pk = b.get_actors_by_tag(TAG_REED_POCKET_ZONE, use_spline_node=True, x=-1600, y=560)
    r_pk_p = b.spline_sampler_interior(r_pk, 185.0, unbounded=True, x=-1400, y=560)
    r_pk_p = b.transform_points(r_pk_p, offset_min=(-195.0, -195.0, 0.0), offset_max=(195.0, 195.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=560)
    r_pk_p = b.density_thin(r_pk_p, 0.62, x=-1120, y=560)
    r_pk_p = b.project_onto_landscape(r_pk_p, ls, project_rotations=True, x=-1040, y=560)
    r_pk_p = b.filter_range(r_pk_p, "$Position.Z", 120.0, 4800.0, x=-920, y=560)

    r_pl = b.get_actors_by_tag(TAG_POOL_REED_SPLINE, use_spline_node=True, x=-1600, y=720)
    r_pl_p = b.spline_sampler_on_spline(r_pl, 120.0, unbounded=True, x=-1400, y=720)
    r_pl_p = b.transform_points(r_pl_p, offset_min=(-125.0, -125.0, 0.0), offset_max=(125.0, 125.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=720)
    r_pl_p = b.density_thin(r_pl_p, 0.56, x=-1080, y=720)
    r_pl_p = b.project_onto_landscape(r_pl_p, ls, project_rotations=True, x=-960, y=720)
    r_pl_p = b.filter_range(r_pl_p, "$Position.Z", 418.0, 565.0, x=-840, y=720)

    rd = b.merge([(r_pk_p, "InsideFilter"), (r_pl_p, "InsideFilter")], x=-700, y=620)
    rd = b.bounds_set(rd, 20.0, 20.0, x=-560, y=620)
    rd = b.slope_filter(rd, 0.0, 34.0, x=-400, y=620)
    rd = b.subtract_regions(rd, [pool_int_ex, clear_ex, v020_ex], x=-160, y=620)
    rd = b.self_prune(rd, 125.0, x=40, y=620)
    rd = b.transform_points(
        rd,
        offset_min=(0.0, 0.0, -12.0), offset_max=(0.0, 0.0, -10.0),
        rot_min=(-4.0, 0.0, -4.0), rot_max=(4.0, 360.0, 4.0),
        abs_rot=True,
        scale_min=0.72, scale_max=1.18,
        x=320, y=620,
    )
    rd_cpd = b.attach_cpd_quad(rd, blossom_flag=0.0, x=480, y=620)
    d_rd = _make_mesh_descriptor(
        "/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01",
        use_hism=True, cull_start_cm=17500, cull_end_cm=22000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=8500, visible_in_reflections=False,
    )
    sp_rd = b.spawn_meshes(rd_cpd, [(d_rd, 100)], x=1060, y=620)

    gc_out = b.merge([sp_wf, sp_sh, sp_rd], x=1380, y=180)
    b.edge(gc_out, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_ValleyGroundcover")
    graphs["PCG_ValleyGroundcover"] = g

    # ------------------------------------------------------------------
    # 6. PCG_RocksOutcrops (All 6 Nanite variants; lowered > 28 deg cliff/scree slope threshold +
    #    Talus > 0.35 aprons; >= 35 deg karst cliffs; natural riffle boulders w/ MDF wakes;
    #    MurimTerrain collision on all 6; <= 1,800 total valley Nanite rock instances!)
    # ------------------------------------------------------------------
    g = _new_clean_pcg_graph("PCG_RocksOutcrops")
    b = _PCGBuilder(g, 6001)
    ls = b.get_landscape(-1700, 0)
    water_ex_cliff = b.build_waterway_exclude_column(600.0, -1100, 1050)
    pool_int_ex = b.build_pool_interior_exclude_column(-1100, 1220)
    clear_ex = b.build_clearing_exclude_column(-1100, 1400, tree_pad=True)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1400)

    # Branch A: >= 35 deg karst cliff faces + upper gorge & escarpment cliff corridors
    # AR1-P1-01 / VR1-P0-04: Sink steep-slope cliff bases deeper (-820..-580 cm) so ZERO perched undercut gaps on PT-06!
    cl_steep = b.surface_sampler(ls, 0.00038, looseness=1.12, point_extents=400.0, x=-1400, y=-320)
    cl_steep = b.filter_attr(cl_steep, "Rock", OP.GREATER, 0.28, x=-1260, y=-320)
    cl_steep = b.filter_range(cl_steep, "$Position.Z", 3400.0, 21500.0, src_pin="InsideFilter", x=-1120, y=-320)
    cl_steep = b.slope_filter(cl_steep, 33.0, 68.0, src_pin="InsideFilter", x=-960, y=-320)

    gorge_cl_zone = b.get_actors_by_tag(TAG_GORGE_CLIFF_ZONE, use_spline_node=True, x=-1400, y=-40)
    gorge_cl_pts = b.spline_sampler_interior(gorge_cl_zone, 2150.0, unbounded=True, x=-1200, y=-40)
    gorge_cl_pts = b.transform_points(gorge_cl_pts, offset_min=(-550.0, -550.0, 0.0), offset_max=(550.0, 550.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1120, y=-40)
    gorge_cl_pts = b.project_onto_landscape(gorge_cl_pts, ls, x=-1040, y=-40)
    gorge_cl_pts = b.filter_attr(gorge_cl_pts, "Rock", OP.GREATER, 0.22, x=-940, y=-40)
    gorge_cl_pts = b.filter_range(gorge_cl_pts, "$Position.Z", 2400.0, 20500.0, src_pin="InsideFilter", x=-840, y=-40)
    gorge_cl_pts = b.slope_filter(gorge_cl_pts, 26.0, 66.0, src_pin="InsideFilter", x=-720, y=-40)

    cl_all = b.merge([cl_steep, gorge_cl_pts], x=-580, y=-160)
    cl_all = b.subtract_regions(cl_all, [water_ex_cliff, clear_ex, v020_ex], x=-360, y=-160)
    cl_all = b.self_prune(cl_all, 1680.0, x=-140, y=-160)
    cl_xf = b.transform_points(
        cl_all,
        offset_min=(0.0, 0.0, -920.0), offset_max=(0.0, 0.0, -680.0),
        abs_offset=True,
        rot_min=(-6.0, 0.0, -6.0), rot_max=(6.0, 360.0, 6.0),
        abs_rot=True,
        scale_min=(1.18, 1.18, 0.84), scale_max=(1.58, 1.58, 1.14),
        uniform_scale=False,
        x=220, y=-160,
    )
    joins, _ = b.add(unreal.PCGCreatePointsSettings, 100, -510)
    joins.set_editor_property('node_title', 'BeddingJoins')
    cl_xf = b.merge([cl_xf, joins], x=310, y=-160)
    cl_cpd = b.attach_cpd_quad(cl_xf, blossom_flag=0.0, snow_lo=-0.14, snow_hi=0.06, x=400, y=-160)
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
    sp_cl = b.spawn_meshes(cl_cpd, [(d_cl1, 50), (d_cl2, 50)], x=1060, y=-160)

    # Branch B: Natural Riffle Constriction & Cut-Bank Boulders (replacing retired v0.1.4 pool-corner band-aids;
    # cast_shadow=True + affect_distance_field=True drives M_MurimWater's flow-advected bow & V-wake ribbons!)
    b_zone = b.get_actors_by_tag(TAG_STREAM_BOULDERS_ZONE, use_spline_node=True, x=-1400, y=320)
    b_zpts = b.spline_sampler_interior(b_zone, 740.0, unbounded=True, x=-1200, y=320)
    b_zpts = b.transform_points(b_zpts, offset_min=(-220.0, -220.0, 0.0), offset_max=(220.0, 220.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1060, y=320)
    b_zpts = b.project_onto_landscape(b_zpts, ls, x=-920, y=320)

    b_all = b_zpts  # Only riffles contribute distance fields, never dry slopes.
    # AR1-P1-02 / VR1-P1-01: Subtract open Natural Pool interior so ZERO submerged boulders spawn stray white foam blobs!
    b_all = b.subtract_regions(b_all, [pool_int_ex, clear_ex, v020_ex], x=-320, y=400)
    b_all = b.self_prune(b_all, 220.0, x=-100, y=400)
    b_xf = b.transform_points(
        b_all,
        offset_min=(0.0, 0.0, -22.0), offset_max=(0.0, 0.0, -12.0),
        abs_offset=True,
        rot_min=(-7.0, 0.0, -7.0), rot_max=(7.0, 360.0, 7.0),
        abs_rot=True,
        scale_min=1.48, scale_max=1.62,
        x=220, y=400,
    )
    b_cpd = b.attach_cpd_quad(b_xf, blossom_flag=0.0, snow_lo=-0.12, snow_hi=0.08, x=400, y=400)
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
    sp_b = b.spawn_meshes(b_cpd, [(d_b1, 50), (d_b2, 50)], x=1060, y=400)

    # Branch C (v0.1.5 PD-03): Lowered > 28 deg slope cladding (28-36 deg SM_Rock_Scree_01/02) +
    # basal Talus > 0.35 aprons (18-36 deg) keeping total Nanite rock instances strictly <= 1,800!
    sc_steep = b.surface_sampler(ls, 0.0013, looseness=1.15, point_extents=160.0, x=-1400, y=720)
    sc_steep = b.filter_attr(sc_steep, "Rock", OP.GREATER, 0.22, x=-1200, y=720)
    sc_steep = b.slope_filter(sc_steep, 28.0, 36.0, src_pin="InsideFilter", x=-960, y=720)

    sc_tal = b.get_actors_by_tag(TAG_TALUS_APRON_ZONE, use_spline_node=True, x=-1400, y=900)
    sc_tal_p = b.spline_sampler_interior(sc_tal, 2200.0, unbounded=True, x=-1200, y=900)
    sc_tal_p = b.transform_points(sc_tal_p, offset_min=(-420.0, -420.0, 0.0), offset_max=(420.0, 420.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1020, y=900)
    sc_tal_p = b.project_onto_landscape(sc_tal_p, ls, project_rotations=True, x=-860, y=900)
    sc_tal_p = b.slope_filter(sc_tal_p, 18.0, 36.0, x=-700, y=900)
    sc_tal_p = b.density_thin(sc_tal_p, 0.36, x=-560, y=900)

    sc = b.merge([sc_steep, sc_tal_p], x=-460, y=800)
    sc = b.subtract_regions(sc, [water_ex_cliff, clear_ex, v020_ex], x=-300, y=800)
    sc = b.self_prune(sc, 680.0, x=-120, y=800)
    sc_xf = b.transform_points(
        sc,
        offset_min=(0.0, 0.0, -90.0), offset_max=(0.0, 0.0, -65.0),
        abs_offset=True,
        rot_min=(-7.0, 0.0, -7.0), rot_max=(7.0, 360.0, 7.0),
        abs_rot=True,
        scale_min=1.05, scale_max=1.48,
        x=220, y=800,
    )
    sc_cpd = b.attach_cpd_quad(sc_xf, blossom_flag=0.0, snow_lo=-0.10, snow_hi=0.08, x=400, y=800)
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
    sp_sc = b.spawn_meshes(sc_cpd, [(d_sc1, 46), (d_sc2, 54)], x=1060, y=800)

    rk_out = b.merge([sp_cl, sp_b, sp_sc], x=1320, y=320)
    b.edge(rk_out, "Out", g.get_output_node(), "Out")
    _save_asset(g, f"{PCG_DIR}/PCG_RocksOutcrops")
    graphs["PCG_RocksOutcrops"] = g

    # ------------------------------------------------------------------
    # 7. PCG_WoodlandDebris (<= 20,000; shaded Ferns, slope-aligned FallenLogs w/ MurimTerrain,
    #    mossy GroundStones under MurimMotherTrees & clearing-fringe boundary stones,
    #    inner convex meander point-bar cobbles across 0.82 <= d_norm <= 1.28!)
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
    clear_ex = b.build_clearing_exclude_column(-1100, 1400, tree_pad=False)
    v020_ex = b.build_v020_clearing_exclude_node(200, 1400)

    # Branch A: Shaded Woodland Ferns (DistToMotherTree <= 950 cm + focal pockets)
    fn = b.surface_sampler(ls, 0.0080, looseness=1.20, point_extents=70.0, x=-1400, y=-260)
    fn = b.filter_attr(fn, "Woodland", OP.GREATER, 0.44, x=-1200, y=-260)
    fn = b.filter_range(fn, "$Position.Z", 460.0, 10200.0, src_pin="InsideFilter", x=-1020, y=-260)
    fn = b.slope_filter(fn, 0.0, 33.0, src_pin="InsideFilter", x=-840, y=-260)
    fn = b.distance_to_target(fn, mothers, "DistToMotherTree", 2000.0, x=-560, y=-260)
    fn = b.filter_range(fn, 'DistToMotherTree', 180., 750., x=-380, y=-260)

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
    lg = b.filter_range(lg, 'DistToMotherTree', 180., 750., x=-380, y=140)

    lg_foc = b.spline_sampler_interior(focal_zone, 290.0, unbounded=True, x=-1200, y=320)
    lg_all = b.merge([(lg, "InsideFilter"), (lg_foc, "Out")], x=-240, y=200)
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

    # Branch C: Mossy Woodland Ground Stones + Clearing-Fringe Boundary Stones (0.25..0.65) + Inner Point-Bar Stones
    gs = b.surface_sampler(ls, 0.0040, looseness=1.20, point_extents=90.0, x=-1400, y=460)
    gs = b.filter_attr(gs, "Woodland", OP.GREATER, 0.44, x=-1200, y=460)
    gs = b.filter_range(gs, "$Position.Z", 460.0, 10200.0, src_pin="InsideFilter", x=-1020, y=460)
    gs = b.slope_filter(gs, 0.0, 33.0, src_pin="InsideFilter", x=-840, y=460)
    gs = b.distance_to_target(gs, mothers, "DistToMotherTree", 2000.0, x=-560, y=460)
    gs = b.filter_range(gs, 'DistToMotherTree', 180., 750., x=-380, y=460)

    gs_foc = b.spline_sampler_interior(focal_zone, 175.0, unbounded=True, x=-1200, y=580)
    gs_foc = b.project_onto_landscape(gs_foc, ls, x=-960, y=580)

    # Feathered clearing-fringe weathered boundary stones (0.25 <= ClearingTurf < 0.65; randomized XY prevents any grid!)
    gs_fr_mid = b.get_actors_by_tag(TAG_FRINGE_SEARCH_ZONE, use_spline_node=True, x=-1400, y=680)
    gs_fr_mid = b.spline_sampler_interior(gs_fr_mid, 580.0, unbounded=True, x=-1200, y=680)
    gs_fr_mid = b.transform_points(gs_fr_mid, offset_min=(-240.0, -240.0, 0.0), offset_max=(240.0, 240.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1080, y=680)
    gs_fr_mid = b.project_onto_landscape(gs_fr_mid, ls, x=-960, y=680)
    gs_fr_mid = b.density_thin(gs_fr_mid, 0.24, x=-760, y=680)

    # Inner convex point-bar weathered stones (0.82 <= d_norm <= 1.28)
    pb_zone = b.get_actors_by_tag(TAG_POINTBAR_COBBLE_ZONE, use_spline_node=True, x=-1600, y=800)
    gs_pb = b.spline_sampler_interior(pb_zone, 440.0, unbounded=True, x=-1360, y=780)
    gs_pb = b.transform_points(gs_pb, offset_min=(-160.0, -160.0, 0.0), offset_max=(160.0, 160.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1160, y=780)
    gs_pb = b.project_onto_landscape(gs_pb, ls, project_rotations=True, x=-960, y=780)
    gs_pb = b.density_thin(gs_pb, 0.36, x=-760, y=780)

    gs_all = b.merge([(gs, "InsideFilter"), (gs_foc, "Out"), (gs_fr_mid, "Out"), (gs_pb, "Out")], x=-240, y=580)
    gs_all = b.subtract_regions(gs_all, [clear_ex, v020_ex], x=-20, y=580)
    gs_all = b.self_prune(gs_all, 240.0, x=140, y=580)
    gs_xf = b.transform_points(
        gs_all,
        offset_min=(0.0, 0.0, -7.0), offset_max=(0.0, 0.0, -5.0),
        rot_min=(-5.0, 0.0, -5.0), rot_max=(5.0, 360.0, 5.0),
        abs_rot=True,
        scale_min=1.02, scale_max=1.52,
        x=400, y=580,
    )
    gs_cpd = b.attach_cpd_quad(gs_xf, blossom_flag=0.0, x=560, y=580)
    d_gs = _make_mesh_descriptor(
        "/Game/Environment/Assets/Debris/SM_Debris_GroundStone_01",
        use_hism=False, cull_start_cm=14000, cull_end_cm=18000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=True,
        wpo_disable_distance_cm=0, visible_in_reflections=False,
    )
    sp_gs = b.spawn_meshes(gs_cpd, [(d_gs, 100)], x=1120, y=580)

    # Branch D (v0.1.5 PD-02): Inner Convex Meander Cobble Point-Bars (0.82 <= d_norm <= 1.28) +
    # organic irregular shoreline cobbles along uncropped TAG_STREAM_SPLINE & flared TAG_POOL_SPLINE!
    cb_pb = b.spline_sampler_interior(pb_zone, 230.0, unbounded=True, x=-1360, y=940)
    cb_pb = b.transform_points(cb_pb, offset_min=(-160.0, -160.0, 0.0), offset_max=(160.0, 160.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1160, y=940)

    cb_st = b.get_actors_by_tag(TAG_STREAM_SPLINE, use_spline_node=True, x=-1600, y=1080)
    cb_st_l = b.spline_sampler_on_spline(cb_st, 220.0, unbounded=True, x=-1400, y=1040)
    cb_st_l = b.transform_points(cb_st_l, offset_min=(-750.0, 1200.0, 0.0), offset_max=(750.0, 2900.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=1040)
    cb_st_r = b.spline_sampler_on_spline(cb_st, 260.0, unbounded=True, x=-1400, y=1160)
    cb_st_r = b.transform_points(cb_st_r, offset_min=(-850.0, -2950.0, 0.0), offset_max=(850.0, -1100.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=1160)
    cb_pl = b.get_actors_by_tag(TAG_POOL_SPLINE, use_spline_node=True, x=-1600, y=1260)
    cb_pl_p = b.spline_sampler_on_spline(cb_pl, 120.0, unbounded=True, x=-1400, y=1260)
    cb_pl_p = b.transform_points(cb_pl_p, offset_min=(-650.0, -650.0, 0.0), offset_max=(650.0, 650.0, 0.0), scale_min=1.0, scale_max=1.0, x=-1200, y=1260)

    cb = b.merge([cb_pb, cb_st_l, cb_st_r, cb_pl_p], x=-980, y=1060)
    cb = b.bounds_set(cb, 20.0, 20.0, x=-890, y=1060)
    cb = b.project_onto_landscape(cb, ls, project_rotations=True, x=-790, y=1060)
    cb = b.filter_range(cb, "$Position.Z", 80.0, 13800.0, x=-640, y=1060)
    cb = b.slope_filter(cb, 0.0, 34.0, src_pin="InsideFilter", x=-460, y=1060)
    cb = b.subtract_regions(cb, [clear_ex, v020_ex], x=-160, y=1060)
    cb = b.density_thin(cb, 0.62, x=-40, y=1060)
    cb = b.self_prune(cb, 165.0, x=80, y=1060)
    cb_xf = b.transform_points(
        cb,
        offset_min=(0, 0, -11), offset_max=(0, 0, -6), abs_offset=True,
        rot_min=(-8.0, 0.0, -8.0), rot_max=(8.0, 360.0, 8.0),
        abs_rot=True,
        scale_min=0.58, scale_max=1.72,
        x=320, y=1060,
    )
    cb_cpd = b.attach_cpd_quad(cb_xf, blossom_flag=0.0, x=480, y=1060)
    d_cb = _make_mesh_descriptor(
        "/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01",
        use_hism=False, cull_start_cm=14000, cull_end_cm=18000,
        collision_profile="NoCollision", cast_shadow=False, cast_contact_shadow=False,
        wpo_disable_distance_cm=0, visible_in_reflections=False, affect_distance_field=False,
    )
    sp_cb = b.spawn_meshes(cb_cpd, [(d_cb, 100)], x=1060, y=1060)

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


def _spawn_box_mask_actor(
    eas: unreal.EditorActorSubsystem,
    label: str,
    tag: str,
    rects_cm: Sequence[Tuple[float, float, float, float]],
    *,
    center_z_cm: float = 10000.0,
    half_z_cm: float = 25000.0,
) -> List[unreal.Actor]:
    """Spawn lightweight single-root UBoxComponent actors for deterministic OFPA serialization & PCGDifference.

    NOTE: UE 5.8 Python does not expose AActor.add_instance_component, so child components created via
    unreal.new_object are NOT serialized to OFPA unless assigned as an actor's root_component!
    Spawning one single-root BoxComponent actor per greedy-merged rectangle guarantees 100% persistence.
    """
    actors: List[unreal.Actor] = []
    for idx, (cx, cy, hx, hy) in enumerate(rects_cm):
        actor = eas.spawn_actor_from_class(
            unreal.Actor,
            unreal.Vector(float(cx), float(cy), float(center_z_cm)),
            unreal.Rotator(0.0, 0.0, 0.0),
        )
        actor.set_actor_label(f"{label}_{idx:03d}")
        actor.set_folder_path(f"DL_FoliageRocks/PCG_Guides/{label}")
        actor.tags = [tag]
        actor.set_actor_hidden_in_game(True)
        _set_always_loaded(actor)

        bc = unreal.new_object(unreal.BoxComponent, outer=actor, name=f"Box_{label}_{idx:03d}")
        bc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        bc.set_collision_profile_name("NoCollision")
        bc.set_editor_property("box_extent", unreal.Vector(float(hx), float(hy), float(half_z_cm)))
        bc.set_editor_property("relative_location", unreal.Vector(float(cx), float(cy), float(center_z_cm)))
        actor.set_editor_property("root_component", bc)
        actors.append(actor)
    return actors


def _spawn_multi_spline_actor(
    eas: unreal.EditorActorSubsystem,
    label: str,
    tag: str,
    loops_world_pts: Sequence[Sequence[Tuple[float, float, float]]],
    *,
    closed: bool = True,
) -> List[unreal.Actor]:
    """Spawn lightweight single-root USplineComponent actors for deterministic OFPA serialization & PCGSplineSampler."""
    actors: List[unreal.Actor] = []
    for idx, world_points in enumerate(loops_world_pts):
        actor = _spawn_spline_actor(eas, f"{label}_{idx:03d}", tag, world_points, closed=closed)
        actor.set_folder_path(f"DL_FoliageRocks/PCG_Guides/{label}")
        actors.append(actor)
    return actors


def _spawn_static_prop(
    eas: unreal.EditorActorSubsystem,
    label: str,
    folder: str,
    mesh_path: str,
    loc_cm: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
    scale_xyz: Tuple[float, float, float],
    *,
    is_rock: bool = True,
    affect_df: bool = False,
    wpo_disable_cm: int = 0,
) -> unreal.StaticMeshActor:
    """Spawn a grounded StaticMeshActor (Nanite cliff/boulder/scree or sentinel pine) with strict contracts."""
    sm = _load_required(mesh_path)
    exp_h = MESH_EXPECTED_HEIGHT_M.get(mesh_path, 0.0)
    if exp_h > 0.0:
        _mesh_unit_scale(sm, exp_h)
    act = eas.spawn_actor_from_class(
        unreal.StaticMeshActor,
        unreal.Vector(*loc_cm),
        unreal.Rotator(pitch=rot_deg[0], yaw=rot_deg[1], roll=rot_deg[2]),
    )
    act.set_actor_label(label)
    act.set_folder_path(folder)
    act.set_actor_scale3d(unreal.Vector(*scale_xyz))
    _set_always_loaded(act)
    smc = act.static_mesh_component
    smc.set_static_mesh(sm)
    smc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    smc.set_collision_profile_name(COLLISION_PROFILE_TERRAIN if is_rock else "NoCollision")
    smc.set_editor_property("cast_shadow", True)
    smc.set_editor_property("affect_distance_field_lighting", bool(affect_df))
    if wpo_disable_cm > 0:
        try:
            smc.set_editor_property("world_position_offset_disable_distance", int(wpo_disable_cm))
        except Exception:  # noqa: BLE001
            pass
    else:
        _set_static_vsm_cache(smc)
    return act


def assemble_springhead_grotto(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
) -> Tuple[int, int]:
    """Assemble overhanging NE Karst Springhead Grotto & Stepped Cascade at (+58500, +47500, Z=14100 cm) (PD-01).

    Returns (rock_actor_count, pine_actor_count).
    Includes >= 3 Nanite SM_Rock_Cliff_01/02 arch actors enclosing the +585 m river origin,
    stepped cascade SM_Rock_Boulder_01/02 shelves with MDF wake support, sentinel pines, and
    an UNTAGGED localized ALocalFogVolume LFV_SpringheadMist (Radius <= 28 m, preserving
    len(MurimLocalFog) == 4 for EC-21 & T-ENG-14!).
    """
    folder = "DL_FoliageRocks/NE_SpringheadGrotto"
    rock_count = 0
    pine_count = 0

    # 1. AR1-P0-02 / VR1-P0-02: Dramatic overhanging cleaved Nanite karst grotto arch directly spanning
    #    (+58500, +47500, Z=14100 cm) with tight inward-leaning side buttresses and a cantilevered stone roof brow
    #    casting a deep shadowed cave mouth directly over the water emergence, plus stepped flanking ravine cliffs!
    grotto_cliffs = [
        # (label, mesh_path, wx_cm, wy_cm, z_offset_cm, (pitch, yaw, roll), (sx, sy, sz))
        ("SM_SpringheadGrotto_BackWall", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 59750.0, 48600.0, -520.0, (-6.0, 224.0, 4.0), (1.82, 1.62, 1.82)),
        ("SM_SpringheadGrotto_NorthArch", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 57850.0, 48250.0, -560.0, (4.0, 146.0, -16.0), (1.58, 1.42, 1.62)),
        ("SM_SpringheadGrotto_SouthArch", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 59250.0, 46750.0, -540.0, (-4.0, 314.0, 16.0), (1.60, 1.44, 1.64)),
        # Horizontal bridging stone lintel slabs closing the top of the karst grotto arch cleanly over the water mouth!
        ("SM_SpringheadGrotto_OverhangBrow", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 58450.0, 47480.0, 920.0, (76.0, 134.0, 10.0), (1.42, 1.72, 1.55)),
        ("SM_SpringheadGrotto_OverhangBrow2", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 58950.0, 47920.0, 1060.0, (82.0, 138.0, -8.0), (1.52, 1.78, 1.60)),
        ("SM_SpringheadGrotto_OverhangBrow3", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 58620.0, 47650.0, 1280.0, (12.0, 224.0, -6.0), (1.68, 1.52, 0.72)),
        ("SM_SpringheadGrotto_NorthShoulder", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 56450.0, 47100.0, -620.0, (3.0, 128.0, -5.0), (1.42, 1.24, 1.32)),
        ("SM_SpringheadGrotto_SouthShoulder", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 57850.0, 45100.0, -600.0, (-3.0, 304.0, 6.0), (1.40, 1.22, 1.28)),
        ("SM_SpringheadRavine_Cliff_N2", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 55250.0, 45550.0, -640.0, (2.0, 134.0, -4.0), (1.36, 1.18, 1.22)),
        ("SM_SpringheadRavine_Cliff_S2", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 56600.0, 43550.0, -620.0, (-4.0, 312.0, 5.0), (1.34, 1.16, 1.20)),
        ("SM_SpringheadRavine_Cliff_N3", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 53850.0, 43850.0, -640.0, (3.0, 142.0, -3.0), (1.28, 1.12, 1.14)),
        ("SM_SpringheadRavine_Cliff_S3", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 55350.0, 41750.0, -620.0, (-2.0, 302.0, 4.0), (1.26, 1.10, 1.12)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in grotto_cliffs:
        tz = sampler.height_cm(wx, wy)
        # Anchor the cantilevered brow slabs relative to springhead water Z=14100 cm so the shadowed cave mouth is crisp
        z_final = (14100.0 + z_off) if "OverhangBrow" in lbl else (tz + z_off)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, z_final), rot_d, scl, is_rock=True, affect_df=False)
        rock_count += 1

    # 2. Stepped cascade boulders (affect_distance_field_lighting=True on mid-channel cascade drops -> lively wakes!)
    #    PLUS dense interlocking mossy karst bank boulders & scree lining BOTH banks of the upper 95 m brook
    #    (X = +585 -> +490 m) so the grassy hillside trench dissolves completely into a rocky mountain ravine!
    cascade_boulders = [
        ("SM_SpringheadCascade_Boulder_01", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", 58100.0, 47350.0, -45.0, (4.0, 32.0, -5.0), (1.26, 1.12, 0.96)),
        ("SM_SpringheadCascade_Boulder_02", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", 58550.0, 46800.0, -38.0, (-3.0, 118.0, 6.0), (1.20, 1.06, 0.90)),
        ("SM_SpringheadCascade_Boulder_03", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", 57350.0, 46300.0, -52.0, (2.0, 214.0, -4.0), (1.22, 1.04, 0.88)),
        ("SM_SpringheadCascade_Boulder_04", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", 57050.0, 45650.0, -32.0, (-5.0, 64.0, 3.0), (1.14, 1.00, 0.85)),
        ("SM_SpringheadCascade_Boulder_05", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", 56150.0, 44950.0, -48.0, (3.0, 162.0, -6.0), (1.24, 1.08, 0.88)),
        ("SM_SpringheadCascade_Boulder_06", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", 55700.0, 43950.0, -34.0, (-2.0, 286.0, 4.0), (1.14, 1.02, 0.86)),
        ("SM_SpringheadCascade_Boulder_07", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", 54850.0, 43050.0, -46.0, (4.0, 88.0, -3.0), (1.20, 1.06, 0.88)),
        ("SM_SpringheadCascade_Boulder_08", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", 54100.0, 41850.0, -35.0, (-4.0, 196.0, 5.0), (1.16, 0.98, 0.84)),
        ("SM_SpringheadCascade_Boulder_09", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", 53300.0, 40500.0, -38.0, (3.0, 320.0, -4.0), (1.12, 0.98, 0.84)),
        ("SM_SpringheadCascade_MouthLip", "/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", 58820.0, 47680.0, -52.0, (2.0, 224.0, -3.0), (1.38, 1.24, 0.98)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in cascade_boulders:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=True, affect_df=False)
        rock_count += 1

    # 3. Talus scree aprons anchoring grotto cliff bases & upper ravine slopes cleanly into hillsides
    grotto_scree = [
        ("SM_SpringheadGrotto_Scree_N", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", 57650.0, 48750.0, -85.0, (0.0, 140.0, 0.0), (1.36, 1.22, 0.98)),
        ("SM_SpringheadGrotto_Scree_S", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", 59050.0, 45600.0, -80.0, (0.0, 310.0, 0.0), (1.38, 1.24, 0.96)),
        ("SM_SpringheadGrotto_Scree_W", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", 56150.0, 46350.0, -76.0, (0.0, 52.0, 0.0), (1.32, 1.16, 0.92)),
        ("SM_SpringheadRavine_Scree_N2", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", 54750.0, 44450.0, -78.0, (0.0, 128.0, 0.0), (1.28, 1.15, 0.90)),
        ("SM_SpringheadRavine_Scree_S2", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", 56050.0, 42650.0, -74.0, (0.0, 294.0, 0.0), (1.26, 1.14, 0.88)),
        ("SM_SpringheadRavine_Scree_N3", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", 53150.0, 42250.0, -72.0, (0.0, 84.0, 0.0), (1.22, 1.10, 0.86)),
        ("SM_SpringheadRavine_Scree_S3", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", 54450.0, 40550.0, -70.0, (0.0, 242.0, 0.0), (1.20, 1.08, 0.84)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in grotto_scree:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=True, affect_df=False)
        rock_count += 1

    # 4. Huangshan sentinel mountain pines crowning the karst grotto arch & flanking upper ravine crags
    grotto_pines = [
        ("SM_SpringheadGrotto_Pine_01", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", 59550.0, 49050.0, -60.0, (-3.0, 42.0, 4.0), (1.14, 1.14, 1.18)),
        ("SM_SpringheadGrotto_Pine_02", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", 60250.0, 47150.0, -58.0, (4.0, 168.0, -3.0), (1.08, 1.08, 1.12)),
        ("SM_SpringheadGrotto_Pine_03", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", 57150.0, 48350.0, -60.0, (-2.0, 264.0, 3.0), (1.06, 1.06, 1.12)),
        ("SM_SpringheadGrotto_Pine_04", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", 58550.0, 45050.0, -58.0, (3.0, 315.0, -4.0), (1.04, 1.04, 1.08)),
        ("SM_SpringheadGrotto_Pine_05", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", 55750.0, 46650.0, -58.0, (-2.0, 118.0, 2.0), (1.02, 1.02, 1.06)),
        ("SM_SpringheadGrotto_Pine_06", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", 54450.0, 45050.0, -58.0, (2.0, 206.0, -3.0), (0.98, 0.98, 1.04)),
        ("SM_SpringheadGrotto_Pine_07", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", 56450.0, 42650.0, -58.0, (-3.0, 74.0, 3.0), (1.00, 1.00, 1.05)),
        ("SM_SpringheadGrotto_Pine_08", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", 53250.0, 43450.0, -58.0, (3.0, 338.0, -2.0), (0.96, 0.96, 1.02)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in grotto_pines:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=False, affect_df=False, wpo_disable_cm=11000)
        pine_count += 1

    # 5. UNTAGGED localized cascade-spray microclimate ALocalFogVolume LFV_SpringheadMist (Radius <= 28 m)
    #    CRITICAL (DEC-075, DEC-076, EC-21, T-ENG-14): Do NOT tag with MurimLocalFog so len(local_fogs) == 4!
    #    AR1-P0-02 / VR1-P0-02: Translucent sunlit spray mist tucked inside the shadowed grotto mouth (0 emissive so
    #    it NEVER glows as a white dot in PT-08-dawn or distant PT-21 vistas, yet reads delicately at close range!)
    lfv = eas.spawn_actor_from_class(
        unreal.LocalFogVolume,
        unreal.Vector(58250.0, 47250.0, 14180.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    lfv.set_actor_label("LFV_SpringheadMist")
    lfv.set_folder_path("DL_LightingVFX")
    lfv.tags = []  # STRICTLY UNTAGGED!
    # UE5 LocalFogVolume unit sphere radius is ~500 cm (5 m), so scale (3.4, 3.4, 2.2) => ~17 m horiz / 11 m vert (<= 28 m)!
    lfv.set_actor_scale3d(unreal.Vector(3.4, 3.4, 2.2))
    _set_always_loaded(lfv)
    lfc = lfv.get_component_by_class(unreal.LocalFogVolumeComponent) if hasattr(unreal, "LocalFogVolumeComponent") else None
    if lfc is not None:
        for prop, val in (
            ("radial_fog_extinction", 0.38),
            ("height_fog_extinction", 0.26),
            ("height_fog_falloff", 1.15),
            ("fog_albedo", unreal.LinearColor(0.90, 0.94, 0.98, 1.0)),
            ("fog_emissive", unreal.LinearColor(0.0, 0.0, 0.0, 1.0)),
            ("fog_phase_g", 0.55),
        ):
            try:
                lfc.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass
    _org, lfv_ext = lfv.get_actor_bounds(False)
    lfv_max_r = max(float(lfv_ext.x), float(lfv_ext.y), float(lfv_ext.z))
    if lfv_max_r > 2800.0:
        # Auto-rescale proportionally if UE5 unit sphere radius differs from 100 cm
        corr = 2200.0 / max(lfv_max_r, 1.0)
        cur_s = lfv.get_actor_scale3d()
        lfv.set_actor_scale3d(unreal.Vector(cur_s.x * corr, cur_s.y * corr, cur_s.z * corr))
        _org, lfv_ext = lfv.get_actor_bounds(False)
        lfv_max_r = max(float(lfv_ext.x), float(lfv_ext.y), float(lfv_ext.z))

    unreal.log(
        f"[ARCH-005] Assembled NE Karst Springhead Grotto: {rock_count} Nanite rocks/cliffs/boulders, "
        f"{pine_count} sentinel pines, & untagged LFV_SpringheadMist (max_radius={lfv_max_r:.1f} cm <= 2800 cm)."
    )
    return rock_count, pine_count


BANK_MESHES = ('Boulder_01', 'Boulder_02', 'Scree_01', 'Scree_02')


def assemble_cut_banks(eas, sampler):
    """One rooted ISM per dry rock mesh; right normal is (-ty,tx)."""
    rng = random.Random(PCG_FIXED_SEED)
    batches = defaultdict(list)
    next_s = 0.
    clusters = Counter()
    for frame in sampler.channel_m:
        side = frame['cut_side']
        if (not side or frame['s'] < next_s or frame['s'] < 15 or
                _pool_norm_radius(frame['x'], frame['y'], sampler.pool_cfg) < 1.32):
            continue
        width = frame['w_right' if side > 0 else 'w_left']
        next_s = frame['s'] + rng.uniform(14, 21)
        clusters[side] += 1
        # Spread toes across the slope, not in a chain parallel to the water.
        count = rng.randint(2, 5)
        for i in range(count + 1):
            scree = i == count
            mesh = rng.choice(BANK_MESHES[2:] if scree else BANK_MESHES[:2])
            along = rng.uniform(-4.5, 4.5)
            across = side * (width + (rng.uniform(2, 4) if scree else rng.uniform(0.1, 2.8)))
            x, y = (100 * (frame[k] + along * frame['t'+k] + across * frame['r'+k]) for k in 'xy')
            if max(abs(x), abs(y)) >= sampler.half_extent_cm:
                continue
            z = sampler.height_cm(x, y) - rng.uniform(48, 72)
            size = rng.uniform(0.58, 0.92) if scree else rng.uniform(0.72, 1.32)
            angle = unreal.Rotator(pitch=rng.uniform(-8, 8), yaw=rng.uniform(0, 360), roll=rng.uniform(-7, 7))
            batches[mesh].append(unreal.Transform(location=[x, y, z], rotation=angle,
                                                   scale=[size, size * rng.uniform(.75, 1), size]))
    for mesh in BANK_MESHES:
        label = 'ISM_StreamBankRocks_' + mesh.replace('_', '')
        actor = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector())
        actor.set_actor_label(label)
        actor.set_folder_path('DL_FoliageRocks/CutBanks')
        actor.tags = [label]
        _set_always_loaded(actor)
        comp = unreal.new_object(unreal.InstancedStaticMeshComponent, outer=actor, name=label)
        actor.set_editor_property('root_component', comp)
        comp.set_editor_property('mobility', unreal.ComponentMobility.STATIC)
        comp.set_static_mesh(_load_required('/Game/Environment/Assets/Rocks/SM_Rock_' + mesh))
        comp.set_collision_profile_name(COLLISION_PROFILE_TERRAIN)
        comp.set_editor_property('affect_distance_field_lighting', False)
        _set_static_vsm_cache(comp)
        comp.add_instances(batches[mesh], False, False, False)
    unreal.log(f'[PE] Cut banks {clusters}, {sum(map(len, batches.values()))} rocks in four ISMs')


def assemble_southern_gorge_screen(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
) -> Tuple[int, int]:
    """Assemble Southern Gorge Curved Canyon Screen (X = -850 -> -1260 m) completely occluding southern edge (PD-01).

    Returns (rock_actor_count, pine_actor_count).
    Overlapping Nanite SM_Rock_Cliff_01/02 + SM_Rock_Scree_01/02 canyon spurs + sentinel SM_Tree_Pine_01/02
    framing the dogleg S-bend (-856,276) -> (-1046,436) -> (-1260,535) so playable +-700 m vantages
    (including PT-21-south-gorge-outflow) see the river curve behind karst gorge walls with zero visible end-cut!
    """
    folder = "DL_FoliageRocks/SouthernGorgeScreen"
    rock_count = 0
    pine_count = 0

    gorge_cliffs = [
        # West concave wall spurs (low-Y right canyon wall in PT-21-south-gorge-outflow — deeply sunk -680..-780 cm!)
        ("SM_SouthGorge_Cliff_W0a", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", -75500.0, 19600.0, -720.0, (3.0, 38.0, -4.0), (1.58, 1.44, 1.56)),
        ("SM_SouthGorge_Cliff_W0b", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -81800.0, 21200.0, -740.0, (-2.0, 56.0, 3.0), (1.64, 1.48, 1.62)),
        ("SM_SouthGorge_Cliff_W0c", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", -85200.0, 17800.0, -760.0, (4.0, 44.0, -3.0), (1.72, 1.54, 1.68)),
        ("SM_SouthGorge_Cliff_W1", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -88500.0, 22600.0, -720.0, (2.0, 48.0, -3.0), (1.65, 1.50, 1.62)),
        ("SM_SouthGorge_Cliff_W1b", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", -92800.0, 20500.0, -760.0, (-3.0, 62.0, 4.0), (1.76, 1.58, 1.72)),
        ("SM_SouthGorge_Cliff_W2", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", -97500.0, 31500.0, -700.0, (-3.0, 74.0, 4.0), (1.70, 1.54, 1.68)),
        ("SM_SouthGorge_Cliff_W2b", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -101200.0, 24800.0, -760.0, (2.0, 52.0, -4.0), (1.80, 1.60, 1.74)),
        ("SM_SouthGorge_Cliff_W3", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -107500.0, 38500.0, -740.0, (3.0, 62.0, -4.0), (1.82, 1.62, 1.78)),
        ("SM_SouthGorge_Cliff_W4", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -117500.0, 44200.0, -740.0, (-2.0, 88.0, 3.0), (1.88, 1.68, 1.84)),
        # East convex/inner canyon spurs stepping forward to interlock across the sightline from X >= -700 m!
        ("SM_SouthGorge_Cliff_E0", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -81500.0, 34200.0, -700.0, (2.0, 212.0, -3.0), (1.56, 1.42, 1.50)),
        ("SM_SouthGorge_Cliff_E1", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", -89200.0, 34800.0, -680.0, (-3.0, 218.0, 4.0), (1.60, 1.44, 1.56)),
        ("SM_SouthGorge_Cliff_E2", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -98200.0, 44200.0, -700.0, (2.0, 236.0, -3.0), (1.72, 1.56, 1.68)),
        ("SM_SouthGorge_Cliff_E3", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -109500.0, 51500.0, -720.0, (-3.0, 248.0, 3.0), (1.80, 1.62, 1.75)),
        ("SM_SouthGorge_Cliff_E4", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", -120500.0, 56200.0, -700.0, (2.0, 262.0, -4.0), (1.86, 1.66, 1.78)),
        # Deep bend interlocking headland cliffs visually sealing the -1260 m outflow behind forested karst walls
        ("SM_SouthGorge_Headland_NW", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -113200.0, 43000.0, -700.0, (3.0, 122.0, -2.0), (1.82, 1.62, 1.78)),
        ("SM_SouthGorge_Headland_End", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", -124500.0, 49500.0, -680.0, (-2.0, 148.0, 3.0), (1.94, 1.74, 1.90)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in gorge_cliffs:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=True, affect_df=False)
        rock_count += 1

    gorge_scree = [
        ("SM_SouthGorge_Scree_W0a", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", -78500.0, 22400.0, -90.0, (0.0, 42.0, 0.0), (1.52, 1.38, 1.18)),
        ("SM_SouthGorge_Scree_W0b", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", -85800.0, 24200.0, -90.0, (0.0, 54.0, 0.0), (1.56, 1.42, 1.22)),
        ("SM_SouthGorge_Scree_W1", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", -91500.0, 25500.0, -90.0, (0.0, 58.0, 0.0), (1.55, 1.40, 1.20)),
        ("SM_SouthGorge_Scree_E1", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", -92500.0, 36800.0, -84.0, (0.0, 224.0, 0.0), (1.48, 1.34, 1.15)),
        ("SM_SouthGorge_Scree_W2", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", -104200.0, 36200.0, -92.0, (0.0, 82.0, 0.0), (1.58, 1.44, 1.22)),
        ("SM_SouthGorge_Scree_E2", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", -105800.0, 49500.0, -86.0, (0.0, 252.0, 0.0), (1.52, 1.38, 1.16)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in gorge_scree:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=True, affect_df=False)
        rock_count += 1

    # VR2-P1-03 / AR2-P2-03: Clustered basal SM_Rock_Scree_01/02 aprons + grounded overlapping SM_Rock_Cliff_01/02
    # karst formations across the shadowed outer-rim hills framed by PT-06-rim-checks.png (X=730..1090 m, Y=-560..-920 m)
    # so embedded outer-rim outcrops integrate harmoniously with dark shadowed karst slopes (lap_var >= 45.0, rocks <= 1800)!
    pt06_folder = "DL_FoliageRocks/PT06_RimKarstClusters"
    pt06_rocks = [
        # (label, mesh, wx_cm, wy_cm, z_off_cm, (p, y, r), (sx, sy, sz))
        ("SM_PT06Rim_Scree_01", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",  74500.0, -72200.0, -96.0, (4.0, 28.0, -3.0), (1.58, 1.44, 1.18)),
        ("SM_PT06Rim_Scree_02", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",  76800.0, -75600.0, -98.0, (-3.0, 94.0, 4.0), (1.62, 1.48, 1.20)),
        ("SM_PT06Rim_Scree_03", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",  79400.0, -61800.0, -94.0, (3.0, 162.0, -2.0), (1.54, 1.40, 1.14)),
        ("SM_PT06Rim_Scree_04", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",  81600.0, -56800.0, -98.0, (-4.0, 218.0, 3.0), (1.60, 1.46, 1.18)),
        ("SM_PT06Rim_Scree_05", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",  78200.0, -80400.0, -96.0, (2.0, 312.0, -4.0), (1.66, 1.50, 1.22)),
        ("SM_PT06Rim_Scree_06", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",  83500.0, -82400.0, -98.0, (-3.0, 46.0, 2.0), (1.64, 1.48, 1.20)),
        ("SM_PT06Rim_Scree_07", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",  86200.0, -77200.0, -96.0, (4.0, 118.0, -3.0), (1.58, 1.44, 1.16)),
        ("SM_PT06Rim_Scree_08", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",  89800.0, -66400.0, -94.0, (-2.0, 192.0, 4.0), (1.62, 1.46, 1.18)),
        ("SM_PT06Rim_Scree_09", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",  87400.0, -58600.0, -96.0, (3.0, 264.0, -2.0), (1.56, 1.42, 1.16)),
        ("SM_PT06Rim_Scree_10", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02",  93400.0, -73800.0, -98.0, (-4.0, 336.0, 3.0), (1.68, 1.52, 1.22)),
        ("SM_PT06Rim_Scree_11", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01",  96800.0, -81200.0, -98.0, (2.0, 72.0, -3.0), (1.70, 1.54, 1.24)),
        ("SM_PT06Rim_Scree_12", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", 101500.0, -76400.0, -96.0, (-3.0, 148.0, 2.0), (1.72, 1.56, 1.24)),
        ("SM_PT06Rim_Scree_13", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", 105800.0, -89400.0, -100.0, (4.0, 224.0, -4.0), (1.76, 1.60, 1.26)),
        ("SM_PT06Rim_Scree_14", "/Game/Environment/Assets/Rocks/SM_Rock_Scree_02", 109600.0, -80200.0, -100.0, (-2.0, 298.0, 3.0), (1.78, 1.62, 1.26)),
        ("SM_PT06Rim_Cliff_01", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01",  77400.0, -74800.0, -820.0, (3.0, 52.0, -4.0), (1.54, 1.40, 1.26)),
        ("SM_PT06Rim_Cliff_02", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02",  82600.0, -58200.0, -840.0, (-3.0, 134.0, 3.0), (1.58, 1.44, 1.28)),
        ("SM_PT06Rim_Cliff_03", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01",  85200.0, -79800.0, -840.0, (4.0, 212.0, -3.0), (1.62, 1.46, 1.30)),
        ("SM_PT06Rim_Cliff_04", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02",  94800.0, -75600.0, -860.0, (-2.0, 286.0, 4.0), (1.66, 1.50, 1.34)),
        ("SM_PT06Rim_Cliff_05", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01", 104200.0, -83400.0, -860.0, (3.0, 16.0, -2.0), (1.72, 1.54, 1.38)),
        ("SM_PT06Rim_Cliff_06", "/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", 111200.0, -75800.0, -880.0, (-4.0, 108.0, 3.0), (1.74, 1.58, 1.40)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in pt06_rocks:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, pt06_folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=True, affect_df=False)
        rock_count += 1

    gorge_pines = [
        ("SM_SouthGorge_Pine_W1", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", -89800.0, 23200.0, -55.0, (-2.0, 34.0, 3.0), (1.18, 1.18, 1.24)),
        ("SM_SouthGorge_Pine_W2", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", -95600.0, 29400.0, -52.0, (3.0, 128.0, -2.0), (1.22, 1.22, 1.26)),
        ("SM_SouthGorge_Pine_W3", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", -104800.0, 36800.0, -55.0, (-3.0, 214.0, 2.0), (1.26, 1.26, 1.30)),
        ("SM_SouthGorge_Pine_W4", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", -114600.0, 42200.0, -58.0, (2.0, 292.0, -3.0), (1.30, 1.30, 1.34)),
        ("SM_SouthGorge_Pine_W5", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", -121200.0, 46200.0, -55.0, (-2.0, 76.0, 3.0), (1.32, 1.32, 1.36)),
        ("SM_SouthGorge_Pine_E1", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", -88600.0, 35400.0, -52.0, (3.0, 152.0, -3.0), (1.16, 1.16, 1.22)),
        ("SM_SouthGorge_Pine_E2", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", -94800.0, 41200.0, -50.0, (-2.0, 246.0, 2.0), (1.20, 1.20, 1.24)),
        ("SM_SouthGorge_Pine_E3", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", -102800.0, 47600.0, -54.0, (2.0, 318.0, -2.0), (1.24, 1.24, 1.28)),
        ("SM_SouthGorge_Pine_E4", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_02", -111800.0, 52800.0, -52.0, (-3.0, 88.0, 3.0), (1.28, 1.28, 1.32)),
        ("SM_SouthGorge_Pine_E5", "/Game/Environment/Assets/Foliage/SM_Tree_Pine_01", -119800.0, 56800.0, -55.0, (2.0, 194.0, -2.0), (1.30, 1.30, 1.35)),
    ]
    for lbl, mpath, wx, wy, z_off, rot_d, scl in gorge_pines:
        tz = sampler.height_cm(wx, wy)
        _spawn_static_prop(eas, lbl, folder, mpath, (wx, wy, tz + z_off), rot_d, scl, is_rock=False, affect_df=False, wpo_disable_cm=11000)
        pine_count += 1

    unreal.log(
        f"[ARCH-005] Assembled Southern Gorge Curved Canyon Screen: {rock_count} Nanite cliff/scree spurs, "
        f"{pine_count} sentinel pines occluding X = -850..-1260 m."
    )
    return rock_count, pine_count


def spawn_pcg_guides_and_volumes(
    eas: unreal.EditorActorSubsystem,
    sampler: TerrainFieldSampler,
    vars_cfg: dict,
    graphs: Dict[str, unreal.PCGGraph],
) -> None:
    """Spawn uncropped fluvial spline, exact 2521x2521 mask exclusion/fringe/point-bar guides, and all 8 APCGVolumes."""
    # 1. UNCROPPED 18-waypoint meandering TAG_STREAM_SPLINE (spline length >= 210,000 cm, SI >= 1.18!)
    full_stream_pts = [
        (p[0] * 100.0, p[1] * 100.0, p[2] * 100.0)
        for p in sampler.stream_dense_m[::2]
    ]
    if sampler.stream_dense_m:
        last_p = sampler.stream_dense_m[-1]
        last_cm = (last_p[0] * 100.0, last_p[1] * 100.0, last_p[2] * 100.0)
        if full_stream_pts[-1] != last_cm:
            full_stream_pts.append(last_cm)
    stream_sp_actor = _spawn_spline_actor(eas, "PCGSpline_StreamChannel", TAG_STREAM_SPLINE, full_stream_pts, closed=False)
    stream_sp_comp = stream_sp_actor.get_component_by_class(unreal.SplineComponent)
    spline_len_cm = float(stream_sp_comp.get_spline_length()) if stream_sp_comp is not None else 0.0
    si_full = _compute_sinuosity_index(sampler.stream_dense_m)
    if spline_len_cm < 210000.0 or si_full < 1.18:
        raise RuntimeError(
            f"ARCH-005 TAG_STREAM_SPLINE contract failure: length={spline_len_cm:.1f} cm (< 210000 cm) "
            f"or SI={si_full:.3f} (< 1.18)!"
        )
    unreal.log(f"[ARCH-005] Spawned uncropped TAG_STREAM_SPLINE: {len(full_stream_pts)} pts, length={spline_len_cm:.1f} cm, SI={si_full:.3f}.")

    lower_stream_pts = [
        (p[0] * 100.0, p[1] * 100.0, p[2] * 100.0)
        for p in sampler.stream_dense_m[::2]
        if -960.0 <= p[0] <= 340.0
    ]
    _spawn_spline_actor(eas, "PCGSpline_StreamLower", TAG_STREAM_LOWER_SPLINE, lower_stream_pts, closed=False)

    # 2. Exact C1 poly_smin Flared Natural Pool Shoreline Splines (cobbles, willows, reeds)
    pool_ring_pts = []
    pool_willow_pts = []
    pool_reed_pts = []
    for k in range(48):
        ang = (2.0 * math.pi * k) / 48.0
        px, py, is_open = sampler.flared_pool_boundary_point(ang, extra_m=1.2)
        pool_ring_pts.append((px, py, sampler.pool_water_z))
        wx, wy, _ = sampler.flared_pool_boundary_point(ang, extra_m=11.0)
        pool_willow_pts.append((wx, wy, sampler.pool_water_z + 100.0))
        rx, ry, _ = sampler.flared_pool_boundary_point(ang, extra_m=2.2)
        pool_reed_pts.append((rx, ry, sampler.pool_water_z + 20.0))
    _spawn_spline_actor(eas, "PCGSpline_NaturalPool", TAG_POOL_SPLINE, pool_ring_pts, closed=True)
    _spawn_spline_actor(eas, "PCGSpline_PoolWillowBank", TAG_POOL_WILLOW_SPLINE, pool_willow_pts, closed=True)
    _spawn_spline_actor(eas, "PCGSpline_PoolReedBank", TAG_POOL_REED_SPLINE, pool_reed_pts, closed=True)

    # 3. Exact 2521x2521 Mask Box Exclusion Volumes (100% pixel-accurate to T_HomeValley_Mask_{Streambed,ClearingTurf})
    sb_buf = sampler.masks["Streambed"]
    ct_buf = sampler.aux_masks["ClearingTurf"]
    tl_buf = sampler.aux_masks["Talus"]

    water_wet_rects = sampler.decompose_mask_rects_cm(sb_buf, 0.30, 1.01, cell_m=20, dilate_cells=0)
    water_bank_rects = sampler.decompose_mask_rects_cm(sb_buf, 0.16, 1.01, cell_m=20, dilate_cells=0)
    _spawn_box_mask_actor(eas, "PCGMask_WaterwayWet", TAG_WATERWAY_EXCLUDE, water_wet_rects)
    _spawn_box_mask_actor(eas, "PCGMask_WaterwayBank", TAG_WATERWAY_BANK_EXCLUDE, water_bank_rects)

    # AR1-P1-02 / VR1-P1-01: Open Natural Pool interior exclusion (strictly prevents stray submerged boulders & reeds
    # inside the calm pool basin so Winter/Rain calm pool water stays crystal clear per EC-19!)
    pool_int_rects = [
        (cx, cy, hx, hy)
        for (cx, cy, hx, hy) in water_wet_rects
        if _pool_norm_radius(cx / 100.0, cy / 100.0, sampler.pool_cfg) <= 1.24
    ]
    # Add central core safety box covering flared Natural Pool open water (-42500..-24000, 15200..25600)
    pool_int_rects.append((-33250.0, 20400.0, 9250.0, 5200.0))
    _spawn_box_mask_actor(eas, "PCGMask_PoolInterior", TAG_POOL_INTERIOR_EXCLUDE, pool_int_rects)

    # ClearingTurf >= 0.74 exact core (zero shrubs/wildflowers/trees/boulders inside ClearingTurf >= 0.75!)
    # Plus sightline corridors (HomeSightline, WoodlandSightline, PT19PuddleBasin)
    clearing_core_rects = sampler.decompose_mask_rects_cm(ct_buf, 0.74, 1.01, cell_m=14, dilate_cells=0)
    sightline_rects = [
        (-15000.0, 0.0, 4200.0, 4200.0),       # HomeSightline
        (-2800.0, 22900.0, 1400.0, 1400.0),    # WoodlandSightline
        (-500.0, -32000.0, 4800.0, 4600.0),    # PT19PuddleBasin
    ]
    _spawn_box_mask_actor(eas, "PCGMask_ClearingCore", TAG_NATURAL_CLEARING, clearing_core_rects + sightline_rects)

    # Slightly expanded clearing core for trees & boulders (ClearingTurf >= 0.66, cell_m=14 conservative max-pool
    # guaranteeing 0 tree trunks or boulders can ever cross into ClearingTurf >= 0.75 per EC-20 & T-ENG-20!)
    clearing_tree_rects = sampler.decompose_mask_rects_cm(ct_buf, 0.66, 1.01, cell_m=14, dilate_cells=0)
    _spawn_box_mask_actor(eas, "PCGMask_ClearingTreeCore", TAG_CLEARING_TREE_EXCLUDE, clearing_tree_rects + sightline_rects)

    # 4. Feathered 14-24 m Outer Meadow-Fringe Ecocline Band Splines (0.12 <= ClearingTurf < 0.72)
    def _rects_to_loops(rects: Sequence[Tuple[float, float, float, float]]) -> List[List[Tuple[float, float, float]]]:
        return [_rect_pts(cx - hx, cx + hx, cy - hy, cy + hy, z=0.0) for (cx, cy, hx, hy) in rects]

    search = sampler.decompose_mask_rects_cm(ct_buf, 0.10, 0.75, cell_m=FRINGE_CELL_M, exclude_mask=sb_buf, exclude_thresh=0.10)
    _spawn_multi_spline_actor(eas, 'PCGZone_FringeSearch', TAG_FRINGE_SEARCH_ZONE, _rects_to_loops(search))

    # 5. Basal Talus > 0.35 Scree Apron Zones (fed into PCG_RocksOutcrops alongside > 28 deg slope cladding)
    talus_rects = sampler.decompose_mask_rects_cm(tl_buf, 0.35, 1.01, cell_m=56, exclude_mask=ct_buf, exclude_thresh=0.15, domain_limit_m=1140.0)
    _spawn_multi_spline_actor(eas, "PCGZone_TalusAprons", TAG_TALUS_APRON_ZONE, _rects_to_loops(talus_rects), closed=True)

    unreal.log(
        f"[ARCH-005] Exact mask guides built: water_wet={len(water_wet_rects)}, water_bank={len(water_bank_rects)}, "
        f"clear_core={len(clearing_core_rects)}, clear_tree={len(clearing_tree_rects)}, "
        f"fringe search={len(search)}, talus={len(talus_rects)}."
    )

    # 6. Inner Convex Meander Cobble Point-Bars (0.82 <= d_norm <= 1.28) & Point-Bar Riparian Reed Pockets
    pointbar_loops: List[List[Tuple[float, float, float]]] = []
    reed_pointbar_loops: List[List[Tuple[float, float, float]]] = []
    ch = sampler.channel_m
    idx_pb = 0
    while idx_pb < len(ch) - 3:
        s0 = ch[idx_pb]
        if (
            _pool_norm_radius(s0['x'], s0['y'], sampler.pool_cfg) < 1.32
            or not s0['point_bar_side']
        ):
            idx_pb += 1
            continue
        sign = s0['point_bar_side']
        # Collect contiguous run on the same convex bend side
        run = [s0]
        j = idx_pb + 1
        while j < len(ch):
            sj = ch[j]
            if (
                _pool_norm_radius(sj['x'], sj['y'], sampler.pool_cfg) < 1.32
                or sj['point_bar_side'] != sign
            ):
                break
            run.append(sj)
            j += 1
        if len(run) >= 2:
            # Build closed quad ribbon spanning 0.82 <= d_norm <= 1.28 along the inner convex bend
            inner_edge = []
            outer_edge = []
            reed_in = []
            reed_out = []
            for sp in run:
                w_in = sp["w_right"] if sign > 0.0 else sp["w_left"]
                rx, ry = sp["rx"] * sign, sp["ry"] * sign
                inner_edge.append(((sp["x"] + rx * 0.82 * w_in) * 100.0, (sp["y"] + ry * 0.82 * w_in) * 100.0, 0.0))
                outer_edge.append(((sp["x"] + rx * 1.28 * w_in) * 100.0, (sp["y"] + ry * 1.28 * w_in) * 100.0, 0.0))
                reed_in.append(((sp["x"] + rx * 0.98 * w_in) * 100.0, (sp["y"] + ry * 0.98 * w_in) * 100.0, 0.0))
                reed_out.append(((sp["x"] + rx * 1.30 * w_in) * 100.0, (sp["y"] + ry * 1.30 * w_in) * 100.0, 0.0))
            pointbar_loops.append(inner_edge + list(reversed(outer_edge)))
            reed_pointbar_loops.append(reed_in + list(reversed(reed_out)))
        idx_pb = j

    _spawn_multi_spline_actor(eas, "PCGZone_InnerMeanderPointBars", TAG_POINTBAR_COBBLE_ZONE, pointbar_loops, closed=True)
    # Pair point-bar reeds with flared pool bank reed pockets (shifted onto dry shoreline outside pool interior!)
    pool_reed_pockets = [
        _ellipse_pts(-37800.0, 26900.0, 2100.0, 520.0),
        _ellipse_pts(-31600.0, 14100.0, 2100.0, 520.0),
    ]
    _spawn_multi_spline_actor(eas, "PCGZone_PointBarReeds", TAG_REED_POCKET_ZONE, reed_pointbar_loops + pool_reed_pockets, closed=True)

    # 7. Calm Natural Pool aquatic flora cove splines (verified strictly inside flared poly_smin wet basin!)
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

    # 8. Curated Ecological Seed Zones aligned to the v0.1.5 meandering valley (100% live PCG-sampled)
    # 8a. Sunlit Peach-Blossom Grove (moved onto dry northern meander bank beside (-64,+138) so 0 trees drown!)
    _spawn_spline_actor(
        eas, "PCGZone_PeachBlossomGrove", TAG_BLOSSOM_GROVE_ZONE,
        _ellipse_pts(-6800.0, 17800.0, 3400.0, 2100.0),
        closed=True,
    )

    # 8b. Upper Mountain Bench rim, NE springhead crest & Southern Gorge canyon-wall sentinel pines
    pine_zones = [
        ("PCGZone_BenchRimPines_NW", _rect_pts(14000.0, 66000.0, -64000.0, -10000.0)),
        ("PCGZone_SpringheadCrestPines_NE", _ellipse_pts(59500.0, 48500.0, 7500.0, 6500.0)),
        ("PCGZone_SouthGorgePines_W", _rect_pts(-122000.0, -82000.0, 18000.0, 46000.0)),
        ("PCGZone_SouthGorgePines_E", _rect_pts(-124000.0, -84000.0, 34000.0, 64000.0)),
    ]
    for z_name, z_pts in pine_zones:
        _spawn_spline_actor(eas, z_name, TAG_BENCH_RIM_PINE_ZONE, z_pts, closed=True)

    # 8c. Dramatic karst cliff wall corridors (Southern Gorge + NE approach + PT-06 rim escarpment + West rim karst)
    gorge_cliff_zones = [
        ("PCGZone_GorgeExitCliffs_SW", _rect_pts(-118000.0, -72000.0, 11000.0, 58000.0)),
        ("PCGZone_SpringheadApproachCliffs_NE", _ellipse_pts(53000.0, 42000.0, 5500.0, 4500.0)),
        ("PCGZone_RimEscarpment_PT06", _rect_pts(68000.0, 114000.0, -108000.0, -36000.0)),
        ("PCGZone_ValleyCliffWall_SW", _rect_pts(-94000.0, -32000.0, 36000.0, 88000.0)),
        ("PCGZone_WestRimKarst_PT01", _rect_pts(-72000.0, -18000.0, -96000.0, -36000.0)),
    ]
    for z_name, z_pts in gorge_cliff_zones:
        _spawn_spline_actor(eas, z_name, TAG_GORGE_CLIFF_ZONE, z_pts, closed=True)

    # 8d. Prominent 2-slot ART-005 Bamboo Groves verified dry beside the v0.1.5 meandering river
    bamboo_groves = [
        ("PCGZone_BambooGrove_WoodlandPT03_W", _ellipse_pts(-5200.0, 21100.0, 1500.0, 1200.0)),
        ("PCGZone_BambooGrove_WoodlandPT03_E", _ellipse_pts(-2050.0, 20300.0, 1450.0, 1150.0)),
        ("PCGZone_BambooGrove_PoolNorth", _ellipse_pts(-35800.0, 27400.0, 2400.0, 1100.0)),
        ("PCGZone_BambooGrove_PoolEast", _ellipse_pts(-29200.0, 27600.0, 2200.0, 1200.0)),
        ("PCGZone_BambooGrove_StreamBend", _ellipse_pts(-22600.0, 22800.0, 2400.0, 1400.0)),
        ("PCGZone_BambooGrove_CentralEast1", _ellipse_pts(5500.0, 19800.0, 4200.0, 2600.0)),
        ("PCGZone_BambooGrove_CentralEast2", _ellipse_pts(15200.0, 19200.0, 4600.0, 2800.0)),
        ("PCGZone_BambooGrove_SouthWoodland", _ellipse_pts(-14000.0, 18500.0, 3200.0, 2000.0)),
    ]
    for z_name, z_pts in bamboo_groves:
        _spawn_spline_actor(eas, z_name, TAG_BAMBOO_GROVE_ZONE, z_pts, closed=True)

    # 8e. Organic alternating left/right riverside willow groves computed directly along the NEW meandering spline!
    willow_loops: List[List[Tuple[float, float, float]]] = [
        _ellipse_pts(-32500.0, 29800.0, 5600.0, 2200.0),
        _ellipse_pts(-36200.0, 12400.0, 4800.0, 2000.0),
    ]
    last_ws = -999.0
    w_toggle = 1.0
    for sp in ch:
        if sp["x"] > 260.0 or sp["x"] < -820.0:
            continue
        if _pool_norm_radius(sp["x"], sp["y"], sampler.pool_cfg) < 1.38:
            continue
        if (sp["s"] - last_ws) >= 125.0:
            w_side = sp["w_right"] if w_toggle > 0.0 else sp["w_left"]
            wx_cm = (sp["x"] + sp["rx"] * w_toggle * (w_side + 12.0)) * 100.0
            wy_cm = (sp["y"] + sp["ry"] * w_toggle * (w_side + 12.0)) * 100.0
            if sampler.aux_weight("ClearingTurf", wx_cm, wy_cm) < 0.35:
                willow_loops.append(_ellipse_pts(wx_cm, wy_cm, 4600.0, 2400.0))
                last_ws = sp["s"]
                w_toggle = -w_toggle
    _spawn_multi_spline_actor(eas, "PCGZone_MeanderWillows", TAG_WILLOW_GROVE_ZONE, willow_loops, closed=True)

    # 8f. Constricted mid-channel riffles only, never pool margins/dry shoulders.
    boulder_loops = []
    last_bs = -999.0
    for sp in ch:
        if sp["x"] > 500.0 or sp["x"] < -860.0:
            continue
        if _pool_norm_radius(sp["x"], sp["y"], sampler.pool_cfg) < 1.30:
            continue
        dw_avg = 0.5 * (sp["delta_w_left"] + sp["delta_w_right"])
        if dw_avg < -0.04 and sp['s'] - last_bs >= 55.0 and sp['base_half_w'] >= 10:
            boulder_loops.append(_ellipse_pts(sp['x']*100, sp['y']*100, 1100., 900.))
            last_bs = sp["s"]
    _spawn_multi_spline_actor(eas, "PCGZone_MeanderRiffleBoulders", TAG_STREAM_BOULDERS_ZONE, boulder_loops, closed=True)

    # 8g. Focal shaded woodland debris vignettes (PT-03-woodland & PT-20-debris-rain)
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

    # 8h. Organic Multi-Flower Wildflower Drift Pockets (strictly outside ClearingTurf >= 0.75 via clear_ex!)
    wildflower_drifts = [
        ("PCGZone_WildflowerDrift_ClearingEdge_W", _ellipse_pts(-15350.0, 3450.0, 820.0, 520.0)),
        ("PCGZone_WildflowerDrift_ClearingEdge_E", _ellipse_pts(-14050.0, 2850.0, 860.0, 540.0)),
        ("PCGZone_WildflowerDrift_ClearingEdge_N", _ellipse_pts(-14750.0, 4650.0, 740.0, 480.0)),
        ("PCGZone_WildflowerDrift_PoolNW_Bank1", _ellipse_pts(-38850.0, 26650.0, 1100.0, 640.0)),
        ("PCGZone_WildflowerDrift_PoolNW_Bank2", _ellipse_pts(-37250.0, 27150.0, 1150.0, 650.0)),
        ("PCGZone_WildflowerDrift_PT10_ForeL", _ellipse_pts(5200.0, 11800.0, 1800.0, 1150.0)),
        ("PCGZone_WildflowerDrift_PT10_MidL", _ellipse_pts(8600.0, 16800.0, 1950.0, 1250.0)),
        ("PCGZone_WildflowerDrift_PT10_MidR", _ellipse_pts(13200.0, 15800.0, 1950.0, 1250.0)),
    ]
    for z_name, z_pts in wildflower_drifts:
        _spawn_spline_actor(eas, z_name, TAG_WILDFLOWER_DRIFT_ZONE, z_pts, closed=True)

    # 9. Spawn all 8 deterministic APCGVolume actors covering Home Valley (-1240..+1240 m XY, -160..+360 m Z)
    #    Expanded slightly to +-1240 m so Southern Gorge (-850..-1240 m) & NE Springhead (+585 m) stay inside PCG bounds!
    volume_specs = [
        ("PCGVolume_ValleyDeciduous", "PCG_ValleyDeciduous", [TAG_MOTHER_TREES], (0.0, 0.0, 10000.0), (1220.0, 1220.0, 260.0)),
        ("PCGVolume_MountainPines", "PCG_MountainPines", [], (0.0, 0.0, 10000.0), (1240.0, 1240.0, 260.0)),
        ("PCGVolume_BambooGroves", "PCG_BambooGroves", [], (0.0, 0.0, 10000.0), (1220.0, 1220.0, 260.0)),
        ("PCGVolume_WeepingWillows", "PCG_WeepingWillows", [], (0.0, 0.0, 10000.0), (1220.0, 1220.0, 260.0)),
        ("PCGVolume_ValleyGroundcover", "PCG_ValleyGroundcover", [], (0.0, 0.0, 10000.0), (1220.0, 1220.0, 260.0)),
        ("PCGVolume_RocksOutcrops", "PCG_RocksOutcrops", [], (0.0, 0.0, 10000.0), (1240.0, 1240.0, 260.0)),
        ("PCGVolume_WoodlandDebris", "PCG_WoodlandDebris", [], (0.0, 0.0, 10000.0), (1220.0, 1220.0, 260.0)),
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

    unreal.log(
        f"[ARCH-005] Spawned uncropped PCG guides ({len(pointbar_loops)} point-bars, {len(willow_loops)} willow groves, "
        f"{len(boulder_loops)} riffle boulder clusters; 9 v0.1.4 pool-corner band-aids RETIRED) & all {len(volume_specs)} APCGVolumes."
    )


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
        (-10800.0, 16800.0), (-9800.0, 17400.0), (-8600.0, 17900.0), (-7400.0, 18200.0),
        (-6200.0, 18600.0), (-5200.0, 21200.0), (-4500.0, 22400.0), (-2600.0, 21700.0),
        (8200.0, 18200.0), (11400.0, 19500.0), (14600.0, 18800.0), (-13800.0, 17400.0),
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
    sun_c.set_intensity(9.4)
    sun_c.set_light_color(unreal.LinearColor(1.00, 0.96, 0.89, 1.0))
    sun_c.set_editor_property("atmosphere_sun_light", True)
    sun_c.set_editor_property("atmosphere_sun_light_index", 0)
    sun_c.set_editor_property("cast_shadows", True)
    _set_required_editor_property(sun_c, "contact_shadow_length", 0.045, "DirectionalLight_MurimSun")
    for prop, val in (
        ("cast_volumetric_shadow", True),
        ("volumetric_scattering_intensity", 1.55),
        ("cast_cloud_shadows", True),
        ("cloud_shadow_strength", 0.34),
        ("cloud_shadow_extent", 32.0),
        ("dynamic_shadow_cascades", 3),
        ("dynamic_shadow_distance_movable_light", 45000.0),
        ("far_shadow_cascade_count", 0),
        ("far_shadow_distance", 0.0),
        ("enable_light_shaft_occlusion", True),
        ("enable_light_shaft_bloom", True),
        ("bloom_scale", 0.28),
        ("bloom_max_brightness", 1.85),
        ("bloom_threshold", 0.42),
        ("occlusion_mask_darkness", 0.56),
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
    sl_c.set_intensity(0.92)
    sl_c.set_light_color(unreal.LinearColor(0.72, 0.82, 0.96, 1.0))
    _set_required_editor_property(sl_c, "lower_hemisphere_is_black", True, "SkyLight_HomeValley")
    sl_c.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.17, 0.21, 0.26, 1.0))
    try:
        sl_c.set_editor_property("sky_distance_threshold", 40000.0)
    except Exception:  # noqa: BLE001
        pass
    if hasattr(sl_c, "recapture_sky"):
        sl_c.recapture_sky()

    sky_sphere_sm = (
        EAL.load_asset("/Engine/EngineSky/SM_SkySphere")
        if EAL.does_asset_exist("/Engine/EngineSky/SM_SkySphere")
        else EAL.load_asset("/Engine/BasicShapes/Sphere")
    )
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
        # VR2-P0-01 FIX: High-altitude shallow alpine cumulus deck (4.60..6.20 km, layer_height=1.60 km) so horizon views
        # see natural flat-bottomed distant horizontal cumulus decks — NEVER low vertical barcode walls!
        # Tuned sample scales (0.70 / 0.48) keep PT-15 1080p60 p95FrameMs comfortably below 16.6 ms!
        vc_c.set_editor_property("layer_bottom_altitude", 4.60)
        vc_c.set_editor_property("layer_height", 1.60)
        vc_c.set_editor_property("tracing_max_distance", 70.0)
        for prop, val in (
            ("tracing_start_max_distance", 350.0),
            ("view_sample_count_scale", 0.70),
            ("reflection_sample_count_scale", 0.30),
            ("shadow_tracing_distance", 10.0),
            ("shadow_view_sample_count_scale", 0.48),
            ("shadow_reflection_sample_count_scale", 0.30),
            ("sky_light_cloud_bottom_occlusion", 0.20),
            ("ground_albedo", unreal.Color(72, 82, 68, 255)),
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
    fog_c.set_editor_property("fog_density", 0.0044)
    fog_c.set_editor_property("fog_height_falloff", 0.055)
    fog_c.set_editor_property("start_distance", 10500.0)
    fog_c.set_editor_property("fog_max_opacity", 0.54)
    fog_c.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.69, 0.79, 0.89, 1.0))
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
            ("film_toe", 0.50),
            ("override_film_shoulder", True),
            ("film_shoulder", 0.25),
            ("override_color_contrast", True),
            ("color_contrast", unreal.Vector4(1.03, 1.03, 1.03, 1.0)),
            ("override_color_saturation", True),
            ("color_saturation", unreal.Vector4(0.96, 0.96, 0.96, 1.0)),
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
            ("ambient_occlusion_intensity", 0.45),
            ("override_ambient_occlusion_radius", True),
            ("ambient_occlusion_radius", 210.0),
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
    blossom_z = sampler.height_cm(-6800.0, 17800.0) + 460.0
    mote_z = sampler.height_cm(-10800.0, 16800.0) + 340.0
    firefly_z = sampler.pool_water_z + 185.0

    vfx_defs = [
        ("NS_ValleyMist", "/Game/VFX/NS_ValleyMist", TAG_VALLEY_MIST_VFX, unreal.Vector(-52000.0, 28000.0, mist_z), False, (1.45, 1.45, 1.15)),
        ("NS_RainPrecipitation", "/Game/VFX/NS_RainPrecipitation", TAG_RAIN_VFX, unreal.Vector(-15000.0, 0.0, 2400.0), False, (1.0, 1.0, 1.0)),
        ("NS_SnowPrecipitation", "/Game/VFX/NS_SnowPrecipitation", TAG_SNOW_VFX, unreal.Vector(-15000.0, 0.0, 2400.0), False, (1.0, 1.0, 1.0)),
        ("NS_AutumnLeaves", "/Game/VFX/NS_AutumnLeaves", TAG_AUTUMN_LEAVES_VFX, unreal.Vector(-15000.0, 0.0, 1800.0), False, (1.0, 1.0, 1.0)),
        ("NS_SpringBlossomPetals", "/Game/VFX/NS_SpringBlossomPetals", TAG_BLOSSOM_PETALS_VFX, unreal.Vector(-6800.0, 17800.0, blossom_z), True, (1.15, 1.15, 1.0)),
        ("NS_SunlitMotes", "/Game/VFX/NS_SunlitMotes", TAG_SUNLIT_MOTES_VFX, unreal.Vector(-10800.0, 16800.0, mote_z), True, (1.0, 1.0, 1.0)),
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

COMPASS = [(math.cos(i*math.pi/4), math.sin(i*math.pi/4)) for i in range(8)]
FLOWER = 'SM_Groundcover_Wildflower_01'
SHRUB = 'SM_Groundcover_Shrub_01'
REED = 'SM_Groundcover_Reed_01'
STONE = 'SM_Debris_GroundStone_01'
COBBLE = 'SM_Debris_CobbleScatter_01'


def _instances(actor):
    for comp in actor.get_components_by_class(unreal.InstancedStaticMeshComponent):
        mesh = comp.get_editor_property('static_mesh')
        if mesh:
            for i in range(comp.get_instance_count()):
                yield mesh, comp.get_instance_transform(i, world_space=True)


@lru_cache(None)
def _local_radius(mesh):
    if mesh.get_name().startswith(('SM_Tree_', 'SM_Bamboo_')):
        from import_all_assets import _body_bounds
        agg = mesh.get_editor_property('body_setup').get_editor_property('agg_geom')
        radii = [c.get_editor_property('radius') + math.hypot(*c.get_editor_property('center').to_tuple()[:2])
                 for c in agg.get_editor_property('sphyl_elems')]
        for hull in agg.get_editor_property('convex_elems'):
            radii.append(math.hypot(*(max(map(abs, axis)) for axis in _body_bounds('UCX', hull)[:2])))
        return max(radii)
    box = mesh.get_bounding_box()
    return math.hypot(max(abs(box.min.x), abs(box.max.x)), max(abs(box.min.y), abs(box.max.y)))


def footprint_cm(mesh, xf):
    trunk = mesh.get_name().startswith(('SM_Tree_', 'SM_Bamboo_'))
    return max(65. if trunk else 0., _local_radius(mesh) * max(xf.scale3d.x, xf.scale3d.y))


def overlaps_core(field, x, y, r, ct):
    return ct >= .75 or any(field.aux_weight('ClearingTurf', x+r*dx, y+r*dy) >= .75 for dx, dy in COMPASS)


def blocks_route(field, x, y, radius):
    for a, b in field.routes:
        dx, dy = x - 100*a['centerXM'], y - 100*a['centerYM']
        vx, vy = b['centerXM'] - a['centerXM'], b['centerYM'] - a['centerYM']
        u = max(0., min(100., (vx*dx + vy*dy) / (vx*vx + vy*vy)))
        if math.hypot(dx-u*vx, dy-u*vy) < 600 + radius:
            return True
    return False


def ecocline(ct):
    u = max(0., min(1., (ct - .12) / .60))
    return (1. - u*u*(3. - 2.*u))**2


def wildflower_drift(x, y):
    # Two oblique, incommensurate 29 / 41 m waves, in world centimetres.
    w = .5 + .26*math.sin(math.tau*(.8*x + .6*y)/2900) + .24*math.cos(math.tau*(.6*x - .8*y)/4100)
    return w if w >= .38 else 0.


def _roll(name, x, y):
    key = f'{PCG_FIXED_SEED}:{name}:{round(x*10)}:{round(y*10)}'.encode()
    return int.from_bytes(hashlib.blake2s(key, digest_size=8).digest(), 'big') / 2**64


class Neighbours:
    """XY spatial hash for cross-branch self pruning and actual tree drip lines."""
    def __init__(self, size):
        self.size = size
        self.cells = defaultdict(list)

    def add(self, x, y, value=None):
        self.cells[x//self.size, y//self.size].append((x, y, value))

    def near(self, x, y):
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                yield from self.cells.get((x//self.size+i, y//self.size+j), ())

    def distance(self, x, y):
        return min((math.hypot(x-a, y-b) for a, b, _ in self.near(x, y)), default=math.inf)


def _crest(field, x, y):
    # A saddle is a local maximum across its strike, not along it. Probe
    # both sides on four axes to avoid anchoring trees on broad uniform slopes.
    h = field.height_cm(x, y)
    return any(h > max(field.height_cm(x+1800*dx, y+1800*dy), field.height_cm(x-1800*dx, y-1800*dy))
               for dx, dy in COMPASS[:4])


def _bank_site(field, x, y):
    frame = min(field.channel_m, key=lambda f: (x-100*f['x'])**2 + (y-100*f['y'])**2)
    signed = (x/100-frame['x'])*frame['rx'] + (y/100-frame['y'])*frame['ry']
    width = frame['w_right' if signed > 0 else 'w_left']
    depth = 100*frame['z'] - field.height_cm(x, y)
    return frame, signed/width, depth


def _spacing(name, xf):
    if name.startswith('SM_Tree_') and xf.scale3d.x < .81:
        return 420
    return {FLOWER: 68, SHRUB: 220}.get(name)


def _screen_reason(field, mesh, xf, mothers, spacing, stats):
    name = mesh.get_name()
    x, y, z = xf.translation.to_tuple()
    r = footprint_cm(mesh, xf)
    ct = field.aux_weight('ClearingTurf', x, y)
    if overlaps_core(field, x, y, r, ct):
        return 'footprint'
    if blocks_route(field, x, y, r):
        return 'route'
    gap = _spacing(name, xf)
    if gap == 420 and not .12 <= ct < .32:
        return 'sapling'
    # Keep the jittered outer tail: cutting off shrubs at ct=.10 creates
    # a second hard edge where the retention curve reaches one.
    if (name in (FLOWER, SHRUB) or (name == STONE and ct >= .10)) and field.mask_weight('Streambed', x, y) >= .10:
        return 'envelope'
    p = ecocline(ct) * (wildflower_drift(x, y) if name == FLOWER else 1.)
    if _roll(name, x, y) >= p:
        return 'drift' if p == 0 and name == FLOWER else 'ecocline'
    if name.startswith('SM_Tree_Pine') and not _crest(field, x, y):
        return 'off-crest'
    if name.startswith('SM_Rock_Boulder'):
        f, d, depth = _bank_site(field, x, y)
        top = z + mesh.get_bounding_box().max.z * xf.scale3d.z
        if (f['delta_w_left'] + f['delta_w_right'] >= -.08 or abs(d) > .58 or depth <= 0 or
                top <= 100*f['z'] or spacing['riffle'].distance(x, y) < 1000):
            return 'non-riffle'
        spacing['riffle'].add(x, y)
    if name == REED:
        f, d, depth = _bank_site(field, x, y)
        if field.pool_norm_radius(x, y) < 1.35:
            depth = field.pool_water_z - field.height_cm(x, y)
        if depth >= 0 or (field.aux_weight('Flow', x, y) < .25 and not (d*f['cut_side'] > 0 and .9 < abs(d) < 1.35)):
            return 'exposed-reed'
    if name in (STONE, COBBLE) and field.mask_weight('Streambed', x, y) >= .1:
        f, d, depth = _bank_site(field, x, y)
        if field.pool_norm_radius(x, y) < 1.32:
            depth = field.pool_water_z - field.height_cm(x, y)
        elif f['cut_side'] == 0:
            if name != COBBLE or not .9 <= abs(d) <= 1.1 or _roll('open', x, y) > .10:
                return 'open-reach'
            return None
        elif not .82 <= d*f['point_bar_side'] <= 1.28:
            return 'off-bar'
        if not 18 <= depth <= 55:
            return 'off-shelf'
        stats['shelf'] += 1
    elif name == COBBLE:
        return 'dry-cobble'
    elif name.startswith('SM_Debris_') and not (name == STONE and .25 <= ct < .65):
        if not 180 <= mothers.distance(x, y) <= 750:
            return 'off-drip'
        # Reserve coherent bare patches across species, not isolated random holes.
        stats['drip'] += 1
        if _roll('earth', x//500, y//500) < .27:
            return 'bare'
    if gap:
        if spacing[gap].distance(x, y) < gap:
            return 'spacing'
        spacing[gap].add(x, y)
    return None


def _world_box(mesh, xf):
    box = mesh.get_bounding_box()
    corners = [xf.transform_location(unreal.Vector(x, y, z)).to_tuple()
               for x in (box.min.x, box.max.x) for y in (box.min.y, box.max.y)
               for z in (box.min.z, box.max.z)]
    return tuple((min(axis), max(axis)) for axis in zip(*corners))


def _rock_visible(field, mesh, xf, neighbours, reasons):
    x, y, _ = xf.translation.to_tuple()
    box = _world_box(mesh, xf)
    nearby = [b for _, _, b in neighbours.near(x, y)
              if all(lo < hi2 and lo2 < hi for (lo, hi), (lo2, hi2) in zip(box, b))]
    if nearby and max(abs(x), abs(y)) > 70000:
        # Outward downhill slope hidden behind an overlapping perimeter face.
        if field.height_cm(x*.995, y*.995) > field.height_cm(x*1.005, y*1.005):
            reasons['rear'] += 1
            return False
    # Sample equal-volume voxels in the rotated mesh, not its oversized AABB.
    bounds = mesh.get_bounding_box()
    axes = [[a + (b-a)*(i+.5)/4 for i in range(4)]
            for a, b in zip(bounds.min.to_tuple(), bounds.max.to_tuple())]
    buried = 0
    for u in axes[0]:
        for v in axes[1]:
            for w in axes[2]:
                p = xf.transform_location(unreal.Vector(u, v, w)).to_tuple()
                if p[2] <= field.height_cm(*p[:2]) or any(
                        all(lo <= t <= hi for (lo, hi), t in zip(b, p)) for b in nearby):
                    buried += 1
    if buried >= 48:
        reasons['buried'] += 1
        return False
    neighbours.add(x, y, box)
    return True


def _join_rim(field, cliffs, neighbours, rejected, reasons):
    # Move, never duplicate, isolated slabs. Bias the strike toward the local
    # contour so that joined faces stay seated in the same talus band.
    isolated = []
    for mesh, xf in cliffs:
        pos = xf.translation
        if all(other is xf or math.hypot(pos.x-other.translation.x, pos.y-other.translation.y) > 3600
               for _, other in cliffs):
            isolated.append((mesh, xf))
    limit = len(isolated)//10
    joins = []
    for _, anchor in cliffs:
        if len(joins) >= limit:
            break
        x, y, _ = anchor.translation.to_tuple()
        if max(abs(x), abs(y)) < 70000 or any(a is anchor for _, a in isolated):
            continue
        mesh, donor = isolated[len(joins)]
        angle = math.radians(32)
        for sign in (1, -1):
            a, b = x + sign*1750*math.cos(angle), y + sign*1750*math.sin(angle)
            if max(abs(a), abs(b)) > 124000 or field.mask_weight('Rock', a, b) < .28:
                continue
            z = field.height_cm(a, b)
            if abs(z-field.height_cm(x, y)) > 650 or field.slope_deg(a, b) < 28:
                continue
            xf = unreal.Transform(location=[a, b, z-765], rotation=unreal.Rotator(yaw=32), scale=donor.scale3d)
            if (not overlaps_core(field, a, b, footprint_cm(mesh, xf), field.aux_weight('ClearingTurf', a, b))
                    and _rock_visible(field, mesh, xf, neighbours, reasons)):
                rejected.append(_pcg_point(donor.translation))
                joins.append(_pcg_point(xf.translation, xf))
                break
    unreal.log(f'[PE] {len(joins)}/{len(isolated)} isolated cliffs reallocated')
    return joins


def screen_candidates(field, children, groundcover_only=False):
    """Compile sparse 3D point vetoes, not replacements for the PCG samplers.

    The fixed-seed builder executes the identical graph twice. Read final world
    transforms from pass one, then feed its rejected centers to PCGDistance on
    pass two. The spawners, source samplers, mother-tree links and live
    PCGDifference remain executable even without Python at runtime.
    """
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(MAP_PATH):
        raise RuntimeError('Could not load Home Valley candidates')
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    mothers = Neighbours(750)
    rocks = Neighbours(6000)
    for actor in actors:
        if actor.get_actor_label().startswith('ISM_StreamBankRocks_'):
            unreal.log(f'[PE] {actor.get_actor_label()} instances={sum(1 for _ in _instances(actor))}')
        if TAG_MOTHER_TREES in actor.tags and children:
            for _, xf in _instances(actor):
                mothers.add(xf.translation.x, xf.translation.y)
        if isinstance(actor, unreal.StaticMeshActor):
            mesh = actor.static_mesh_component.get_editor_property('static_mesh')
            if mesh and mesh.get_name().startswith('SM_Rock_'):
                xf = actor.get_actor_transform()
                rocks.add(xf.translation.x, xf.translation.y, _world_box(mesh, xf))
    spacing = {gap: Neighbours(gap) for gap in (68, 220, 420)}
    spacing['riffle'] = Neighbours(1000)
    processed = 0
    for vol in actors:
        if not isinstance(vol, unreal.PCGVolume):
            continue
        graph_name = vol.get_actor_label().replace('PCGVolume_', 'PCG_')
        if groundcover_only and graph_name != 'PCG_ValleyGroundcover':
            continue
        if (graph_name in ('PCG_ValleyGroundcover', 'PCG_WoodlandDebris', 'PCG_WeepingWillows')) != children:
            continue
        g = _load_required(f'{PCG_DIR}/{graph_name}')
        nodes = {str(n.get_editor_property('node_title')): n.get_settings() for n in g.get_editor_property('nodes')}
        settings = nodes['ProjectedRejects']
        if len(settings.get_editor_property('points_to_create')) != 1:
            raise RuntimeError(f'{graph_name}: screen requires unscreened first-pass data')
        rejected = [_pcg_point(unreal.Vector(200000, 0, 0))]
        reasons, stats = Counter(), Counter()
        cliffs = []
        samples = sorted(_instances(vol), key=lambda item: (item[0].get_name(), item[1].translation.to_tuple()))
        if not samples:
            raise RuntimeError(f'{graph_name}: missing candidate generation')
        unreal.log(f'[PE] Input {graph_name}: {Counter(m.get_name() for m, _ in samples)}')
        for mesh, xf in samples:
            name = mesh.get_name()
            reason = _screen_reason(field, mesh, xf, mothers, spacing, stats)
            if reason:
                reasons[reason] += 1
            elif name.startswith(('SM_Rock_Cliff', 'SM_Rock_Scree')) and not _rock_visible(field, mesh, xf, rocks, reasons):
                reason = 'hidden'
            if reason:
                rejected.append(_pcg_point(xf.translation))
            elif name.startswith('SM_Rock_Cliff'):
                cliffs.append((mesh, xf))
        if cliffs:
            nodes['BeddingJoins'].set_editor_property('points_to_create', _join_rim(field, cliffs, rocks, rejected, reasons))
        if graph_name == 'PCG_ValleyGroundcover':
            for gap in (68, 220):
                nodes[f'FringePrune{gap}'].set_editor_property('enabled', True)
        settings.set_editor_property('points_to_create', rejected)
        _save_asset(g, f'{PCG_DIR}/{graph_name}')
        unreal.log(f'[PE] {graph_name}: candidates={len(samples)} rejected={len(rejected)-1} {reasons} {stats}')
        processed += 1
    if processed != (1 if groundcover_only else 3 if children else 5):
        raise RuntimeError(f'Missing PCG graphs: processed {processed}')
    return 0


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

        # Dirty the OFPA package explicitly; a component edit alone may not persist.
        vol.modify()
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
        f"[ARCH-005] Live PCG baked counts ({ism_comp_count} ISM/HISMC components): "
        f"decid={total_decid} (<=6200), pine={total_pine} (<=3800), bamboo={total_bamboo} (<=4000), "
        f"willow={total_willow} (180..650), pcg_gc={total_gc} (<=15000), pcg_rocks={total_rocks}, "
        f"debris={total_debris} (<=20000), aquatic={total_aquatic} (<=450), flora={total_flora} (<=65000), total={total_all}."
    )
    for k in sorted(counts):
        unreal.log(f"[ARCH-005]   {k}: {counts[k]}")

    # Count manually composed NE Springhead Grotto & Southern Gorge Nanite rock/pine actors + T-ENG-20 spatial audit
    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))
    sampler = TerrainFieldSampler(bounds_cfg, vars_cfg)

    placed_rocks = 0
    grotto_rock_actors = 0
    south_gorge_occluders = 0
    stream_bounds_ok = False
    spline_len_ok = False
    springhead_mist_ok = False
    retired_bandaids = 0

    rock_mesh_names = {
        "SM_Rock_Cliff_01", "SM_Rock_Cliff_02",
        "SM_Rock_Boulder_01", "SM_Rock_Boulder_02",
        "SM_Rock_Scree_01", "SM_Rock_Scree_02",
    }
    pine_mesh_names = {"SM_Tree_Pine_01", "SM_Tree_Pine_02"}

    for actor in all_actors:
        lbl = actor.get_actor_label()
        if lbl.startswith("SM_PoolCorner_"):
            retired_bandaids += 1
        if lbl == "SM_StreamRibbon_01":
            org, ext = actor.get_actor_bounds(False)
            min_x = float(org.x) - float(ext.x)
            max_x = float(org.x) + float(ext.x)
            unreal.log(f"[ARCH-005] T-ENG-20 SM_StreamRibbon_01 world X bounds=[{min_x:.1f}, {max_x:.1f}] cm")
            if min_x <= -124000.0 and max_x >= 58000.0:
                stream_bounds_ok = True
        elif TAG_STREAM_SPLINE in actor.tags:
            sc = actor.get_component_by_class(unreal.SplineComponent)
            slen = float(sc.get_spline_length()) if sc is not None else 0.0
            unreal.log(f"[ARCH-005] T-ENG-20 TAG_STREAM_SPLINE length={slen:.1f} cm (>= 210000 cm)")
            if slen >= 210000.0:
                spline_len_ok = True
        elif lbl == "LFV_SpringheadMist":
            if TAG_LOCAL_FOG in actor.tags:
                raise RuntimeError("ARCH-005 violation: LFV_SpringheadMist MUST be untagged (no MurimLocalFog tag)!")
            _o, ext = actor.get_actor_bounds(False)
            max_r = max(float(ext.x), float(ext.y), float(ext.z))
            if max_r > 2800.0:
                raise RuntimeError(f"ARCH-005 violation: LFV_SpringheadMist radius={max_r:.1f} cm > 2800 cm!")
            springhead_mist_ok = True
        elif actor.get_class().get_name() == "StaticMeshActor":
            sm = actor.static_mesh_component.get_editor_property("static_mesh")
            if sm is not None:
                sm_n = sm.get_name()
                loc = actor.get_actor_location()
                if sm_n in rock_mesh_names:
                    placed_rocks += 1
                    if math.hypot(float(loc.x) - 58500.0, float(loc.y) - 47500.0) <= 6500.0:
                        grotto_rock_actors += 1
                    if float(loc.x) < -88000.0:
                        south_gorge_occluders += 1
                elif sm_n in pine_mesh_names and float(loc.x) < -88000.0:
                    south_gorge_occluders += 1

    banks = {a.get_actor_label(): sum(1 for _ in _instances(a)) for a in all_actors
             if a.get_actor_label().startswith('ISM_StreamBankRocks_')}
    legacy = sum(a.get_actor_label().startswith('SM_PT08CutBank_') for a in all_actors)
    unreal.log(f'[PE] legacy banks={legacy}, consolidated={banks}')
    if legacy or len(banks) != 4 or not all(banks.values()):
        raise RuntimeError('DEC-080: invalid stream bank consolidation')
    total_rocks_all = total_rocks + placed_rocks + sum(banks.values())
    unreal.log(
        f"[ARCH-005] T-ENG-20 audit: total_rocks={total_rocks_all} (pcg={total_rocks}, placed={placed_rocks}, banks={sum(banks.values())}, <=1800), "
        f"grotto_rocks={grotto_rock_actors} (>=3), south_gorge_occluders={south_gorge_occluders} (>=6), "
        f"stream_bounds_ok={stream_bounds_ok}, spline_len_ok={spline_len_ok}, springhead_mist_ok={springhead_mist_ok}, "
        f"retired_bandaids={retired_bandaids} (==0)."
    )

    if retired_bandaids > 0:
        raise RuntimeError(f"ARCH-005 violation: {retired_bandaids} v0.1.4 SM_PoolCorner_* band-aid props still present!")
    if not (stream_bounds_ok and spline_len_ok and springhead_mist_ok and grotto_rock_actors >= 3 and south_gorge_occluders >= 6):
        raise RuntimeError(
            f"ARCH-005 T-ENG-20 contract failed: stream_bounds_ok={stream_bounds_ok}, spline_len_ok={spline_len_ok}, "
            f"springhead_mist_ok={springhead_mist_ok}, grotto_rocks={grotto_rock_actors}, south_gorge={south_gorge_occluders}"
        )

    # Include authored rocks and bank batches as well as all eight serialized PCG volumes.
    from build_materials_vfx import _audit_clearing_turf
    _audit_clearing_turf(_load_required('/Game/Environment/Assets/Foliage/LGT_ClearingTurf'))
    violations, fringe = Counter(), Counter()
    records = []
    for actor in all_actors:
        if isinstance(actor, unreal.StaticMeshActor):
            mesh = actor.static_mesh_component.get_editor_property('static_mesh')
            instances = [(mesh, actor.get_actor_transform())] if mesh else []
        else:
            instances = _instances(actor)
        for mesh, xf in instances:
            name = mesh.get_name()
            if not name.startswith(('SM_Tree_', 'SM_Bamboo_', 'SM_Groundcover_', 'SM_Rock_', 'SM_Debris_', 'SM_Aquatic_')):
                continue
            x, y, z = xf.translation.to_tuple()
            ct = sampler.aux_weight('ClearingTurf', x, y)
            r = footprint_cm(mesh, xf)
            if name == 'SM_Groundcover_ClearingTurf_01':
                if _world_box(mesh, xf)[2][1] - z > 24.0:
                    violations['oversize turf'] += 1
                continue
            if overlaps_core(sampler, x, y, r, ct):
                violations[name] += 1
            if _spacing(name, xf) == 420 and ct >= .32:
                violations['sapling'] += 1
            if .12 <= ct < .72:
                fringe[name] += 1
            records.append((name, x, y, z, xf.scale3d.x, ct, r))
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    (PREVIEWS / 'PE-instances.json').write_text(json.dumps(records), encoding='utf-8')
    unreal.log(f'[PE] {len(records)} footprints: violations={violations}, fringe={fringe}')
    if violations or not fringe[SHRUB] or not fringe[FLOWER]:
        raise RuntimeError(f'EC-20: invalid protected ground or empty fringe: {violations}, {fringe}')

    if (
        total_decid > 6200
        or total_pine > 3800
        or total_bamboo > 4000
        or not (180 <= total_willow <= 650)
        or total_gc > 15000
        or total_rocks_all > 1800
        or total_debris > 20000
        or total_aquatic > 450
        or total_flora > 65000
    ):
        raise RuntimeError(
            f"v0.1.5 PCG instance budget violation: decid={total_decid}, pine={total_pine}, "
            f"bamboo={total_bamboo}, willow={total_willow}, pcg_gc={total_gc}, rocks={total_rocks_all}, "
            f"debris={total_debris}, aquatic={total_aquatic}, flora={total_flora}"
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

    verified = {"sun": False, "moon": False, "skylight": False, "fog": False, "ppv": False}
    for actor in all_actors:
        lbl = actor.get_actor_label()
        if lbl == "DirectionalLight_MurimSun":
            if abs(float(actor.light_component.get_editor_property("contact_shadow_length")) - 0.045) > 1e-4:
                raise RuntimeError("MurimSun contact_shadow_length != 0.045")
            sun = actor.light_component.get_editor_property
            if not sun('cast_cloud_shadows') or abs(sun('cloud_shadow_strength') - .34) > 1e-4 or sun('cloud_shadow_extent') != 32:
                raise RuntimeError('DEC-078: cloud shadows changed')
            verified["sun"] = True
        elif lbl == 'ExponentialHeightFog_HomeValley':
            fog = actor.component.get_editor_property
            verified['fog'] = (fog('enable_volumetric_fog') and abs(fog('fog_density') - .0044) < 1e-6
                               and fog('start_distance') == 10500 and fog('volumetric_fog_distance') == 75000)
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
            ao_i = float(st.get_editor_property("ambient_occlusion_intensity"))
            ao_r = float(st.get_editor_property("ambient_occlusion_radius"))
            if ao_i < 0.44 or abs(ao_r - 210.0) > 1.0:
                raise RuntimeError(f"PostProcessVolume PD-04 GTAO mismatch: intensity={ao_i:.2f}, radius={ao_r:.1f}")
            verified["ppv"] = True
    if not all(verified.values()):
        raise RuntimeError(f"Lighting/PPV contract audit incomplete: {verified}")

    # Live exclusion regeneration uses landscape projection even with on-demand volumes.
    world_actor, = [a for a in all_actors if isinstance(a, unreal.PCGWorldActor)]
    cache = world_actor.get_editor_property('landscape_cache_object')
    world_actor.modify()
    cache.set_editor_property('serialization_mode', unreal.PCGLandscapeCacheSerializationMode.SERIALIZE_ONLY_AT_COOK)
    unreal.log(f'[PE] Lighting audit: {verified}; PCG cache: {cache.get_editor_property("serialization_mode")}')
    if not les.save_current_level():
        raise RuntimeError(f"Failed to save finalized {MAP_PATH}!")
    les.save_all_dirty_levels()
    unreal.log(f"[ARCH-006] FINALIZE PASSED: All 8 PCG volumes audited & locked (bActivated=False, GenerateOnDemand). Saved {MAP_PATH}.")
    return 0


def fringe_report():
    """Area-normalized PCG density over the dry search envelope, not the whole valley."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage as nd
    from scipy.spatial import cKDTree
    from terrain.generate_home_valley import pad_radius

    def grid(name):
        return np.asarray(Image.open(REPO_ROOT / f'Staging/Terrain/T_HomeValley_{name}.png'), dtype=float)

    cfg = json.loads((REPO_ROOT / 'ArtSource/Terrain/HomeValley.vars.json').read_text())
    ct = grid('Mask_ClearingTurf') / 255.
    dry = grid('Mask_Streambed') / 255. < .10
    core = ct >= .75
    # Rasterize the same union cells used by the spline guide. Include the
    # protected side in the wide diagnostic so its zero density is measured.
    step = FRINGE_CELL_M
    starts = np.arange(0, len(ct), step)
    hit = np.logical_or.reduceat((ct >= .10) & ~core & dry, starts, axis=0)
    hit = np.logical_or.reduceat(hit, starts, axis=1)
    search = hit.repeat(step, 0).repeat(step, 1)[:len(ct), :len(ct)]
    y, x = np.nonzero((search | core) & dry)
    z = (grid('H16')[y, x] - cfg['u16ZeroElevation']) / cfg['u16UnitsPerMeter']
    pads = cfg['clearingPads']
    origin = len(ct) // 2
    labels = np.argmin([pad_radius(x-origin, y-origin, p)**2 + ((z-p['targetElevationM'])/14.)**2
                        for p in pads], axis=0)
    counts = np.zeros_like(ct)
    sites = {FLOWER: [], SHRUB: [], 'sapling': []}
    failures = []
    for name, wx, wy, _, scale, _, _ in json.loads((PREVIEWS / 'PE-instances.json').read_text()):
        kind = 'sapling' if name.startswith('SM_Tree_') and scale < .81 else name
        if kind in sites:
            sites[kind].append((wx, wy))
            counts[round(wy/100)+origin, round(wx/100)+origin] += 1
    for kind, limit in ((FLOWER, 68), (SHRUB, 220), ('sapling', 420)):
        points = sites[kind]
        if len(points) < 2:
            raise ValueError(f'Too few instances to audit {kind}')
        minimum = cKDTree(points).query(points, k=2)[0][:, 1].min()
        print(f'{kind}: {len(points)}, minimum spacing {minimum:.3f} cm')
        if minimum < limit:
            failures.append(f'{kind} spacing')

    # Trace outward normals from each main pad's exterior contour. Estimate
    # direction at half-cell scale to avoid following single-pixel slope holes.
    # Report the PCG placement span and raw mask falloff separately: a narrow
    # source ramp is not evidence that the full jittered fringe is narrow.
    components, _ = nd.label(core)
    gy, gx = np.gradient(nd.gaussian_filter(ct, step/2))
    envelope = nd.maximum_filter(search, size=2*round(FRINGE_JITTER_CM/100)+1) & dry
    for i, pad in enumerate(pads):
        rows, cols = y[labels == i], x[labels == i]
        values = ct[rows, cols]
        placed = counts[rows, cols]
        expected = np.array([ecocline(c) for c in values])
        print(pad['id'], 'core instances:', int(placed[values >= .75].sum()))
        for bins in ([.12, .22, .32, .42, .52, .62, .72], [0., .08, .20, .35, .55, .75, 1.]):
            area = np.histogram(values, bins)[0]
            density = 100*np.histogram(values, bins, weights=placed)[0]/area
            means = np.histogram(values, bins, weights=expected)[0]/area
            r = np.corrcoef(density, means)[0, 1]
            print(' ', bins, 'area', area, 'density', density.round(3), 'r=%.5f' % r)
            if not r >= .85:
                failures.append((pad['id'], bins, 'correlation'))
            # §2.1 monotonicity applies to the six equal-width fringe bins.
            if bins[0] == .12 and (np.any(np.diff(density) > 0) or not density[0] > density[2] > density[4]):
                failures.append((pad['id'], 'nonmonotone fringe'))
        largest = np.bincount(components[rows, cols])[1:].argmax()+1
        pad_core = nd.binary_fill_holes(components == largest)
        edge = pad_core & ~nd.binary_erosion(pad_core)
        ey, ex = np.nonzero(edge)
        norm = np.hypot(gy[edge], gx[edge])
        ray = np.arange(0., 300., .5) / norm[:, None]
        coords = [ey[:, None]-gy[edge][:, None]*ray, ex[:, None]-gx[edge][:, None]*ray]
        weights = nd.map_coordinates(ct, coords, order=1)
        # Only the first connected fringe belongs to this edge: stop on
        # re-entry into protected turf, not across another clearing or lobe.
        start = (weights < .75).argmax(axis=1)
        reentry = (weights >= .75) & (np.arange(weights.shape[1]) > start[:, None])
        excluded = ~nd.map_coordinates(envelope, coords, order=0)
        for outside, title in [(excluded, 'PCG fringe'), (weights < .08, 'raw ct=.75 to .08')]:
            stop = outside | reentry
            if not stop.any(axis=1).all():
                raise ValueError('Unresolved edge-normal ray')
            width = .5*np.maximum(stop.argmax(axis=1)-start, 0)
            print(' ', title, 'mean %.2f m' % width.mean())
            if title == 'PCG fringe' and not 14 <= width.mean() <= 24:
                failures.append((pad['id'], 'PCG fringe width'))
    if failures:
        raise ValueError(f'Fringe audit failed: {failures}')
    return 0


def stitch_transect():
    from PIL import Image
    sheet = Image.new('RGB', (3*768, 3*432))
    names = ('core', 'edge', 'bank', 'valley', 'bendA-up', 'bendA-down', 'rim', 'bendB-up', 'bendB-down')
    for i, name in enumerate(names):
        with Image.open(PREVIEWS / f'PE-view-{name}.png') as frame:
            tile = frame.convert('RGB').resize((768, 432), Image.Resampling.LANCZOS)
            sheet.paste(tile, (i%3*768, i//3*432))
    sheet.save(PREVIEWS / 'PE-valley-transect-preview.png')
    return 0


def _transect_frames():
    """Unsaved editor-only views. Never write playtest captures or baselines."""
    from build_materials_vfx import MPC_PATH, _configure_preview_capture, _set_mpc_state
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = editor.get_editor_world()
    if world.get_name() != 'L_HomeValley':
        raise RuntimeError('Preview requires L_HomeValley')
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    loaded = actors.get_all_level_actors()
    volumes = [a.get_editor_property('pcg_component') for a in loaded if isinstance(a, unreal.PCGVolume)]
    if len(volumes) != 8 or any(c.get_editor_property('activated') for c in volumes):
        raise RuntimeError('Preview requires eight finalized PCG volumes')
    unreal.log('[PE] Reloaded 8 inactive PCG volumes')
    sun, = [a for a in loaded if TAG_SUN_LIGHT in a.tags]
    direction = sun.get_actor_forward_vector() * -1.
    _set_mpc_state(world, _load_required(MPC_PATH),
                   dict(TimeOfDay01=.5, SeasonIndex=1, SeasonProgress=1.4167, WindTime=2.4,
                        SimulationPaused=1, SpringBlossomWeight=0, WarmFloraActivity=1),
                   {'SunDirection': (*direction.to_tuple(), 0), 'SeasonalFoliageTint': (.82, .94, .76, 1)})
    rt = unreal.RenderingLibrary.create_render_target2d(world, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    camera = actors.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 5600))
    capture = camera.capture_component2d
    _configure_preview_capture(capture, rt, 62.)
    # Focus in metres, boom length, pitch, yaw. Follow the Village clearing
    # across its northern margin to the river; reverse both independent bends.
    views = [('core', -170, 13, 10, 32, -46, 85), ('edge', -170, 39, 10, 32, -46, 85),
             ('bank', -166, 78, 6, 95, -49, 85), ('valley', -166, 56, 7, 260, -49, 85),
             ('bendA-up', 36, 48, 11, 82, -37, 0), ('bendA-down', 36, 48, 11, 82, -37, 180),
             ('bendB-up', -546, 196, 3, 95, -37, -10), ('bendB-down', -546, 196, 3, 95, -37, 170),
             ('rim', -150, 0, 9, 320, -15, 28)]
    try:
        for name, x, y, z, distance, pitch, yaw in views:
            rot = unreal.Rotator(pitch=pitch, yaw=yaw, roll=0)
            eye = unreal.Vector(100*x, 100*y, 100*z) - rot.get_forward_vector() * (100*distance)
            camera.set_actor_location_and_rotation(eye, rot, False, True)
            editor.set_level_viewport_camera_info(eye, rot)
            for _ in range(180 if name == 'core' else 90):
                yield
            for _ in range(10):
                capture.capture_scene()
                yield
            unreal.RenderingLibrary.export_render_target(world, rt, str(PREVIEWS), f'PE-view-{name}.png')
            unreal.log(f'[PE] captured {name}')
    finally:
        actors.destroy_actor(camera)


def preview_transect():
    frames = _transect_frames()

    def advance(_dt):
        if frames.gi_running:
            return
        try:
            next(frames)
            return
        except StopIteration:
            unreal.log('[PE] Transect complete')
        except Exception:
            import traceback
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.EditorPythonScripting.set_keep_python_script_alive(False)

    handle = unreal.register_slate_post_tick_callback(advance)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    return 0


# ---------------------------------------------------------------------------
# Main Entry
# ---------------------------------------------------------------------------

def main() -> int:
    stage = os.environ.get("MURIM_ASSEMBLE_STAGE", "assemble").strip().lower()
    if stage == 'preview':
        return preview_transect()
    if "--post-pcg-finalize" in sys.argv or stage == "finalize":
        return finalize_and_audit_level()

    bounds_cfg = json.loads((REPO_ROOT / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
    vars_cfg = json.loads((REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json").read_text(encoding="utf-8"))

    if stage == 'reset_groundcover':
        actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
        vol, = [a for a in actors if a.get_actor_label() == 'PCGVolume_ValleyGroundcover']
        graph = _load_required(f'{PCG_DIR}/PCG_ValleyGroundcover')
        for node in graph.get_editor_property('nodes'):
            st = node.get_settings()
            if isinstance(st, unreal.PCGSplineSamplerSettings):
                params = st.get_editor_property('sampler_params')
                if params.get_editor_property('interior_sample_spacing') == 385.:
                    for prop in ('interior_sample_spacing', 'interior_border_sample_spacing'):
                        params.set_editor_property(prop, 360.)
                    st.set_editor_property('sampler_params', params)
            title = str(node.get_editor_property('node_title'))
            if title == 'ProjectedRejects':
                st.set_editor_property('points_to_create', [_pcg_point(unreal.Vector(200000, 0, 0))])
            elif title.startswith('FringePrune'):
                st.set_editor_property('enabled', False)
        _save_asset(graph, 'PCG_ValleyGroundcover')
        vol.modify()
        vol.get_editor_property('pcg_component').set_editor_property('activated', True)
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
            raise RuntimeError('Could not re-arm groundcover')
        return 0
    if stage == 'screen_groundcover':
        return screen_candidates(TerrainFieldSampler(bounds_cfg, vars_cfg), True, True)
    if stage in ('screen_parents', 'screen_children'):
        return screen_candidates(TerrainFieldSampler(bounds_cfg, vars_cfg), stage == 'screen_children')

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

    if stage != 'assemble':
        raise ValueError(f'Unknown MURIM_ASSEMBLE_STAGE: {stage}')
    unreal.log("[ARCH-005] Starting v0.1.6 Phase E Native 2521x2521 WorldPartition + Live PCG Home Valley assembly...")
    purge_legacy_workarounds()

    sampler = TerrainFieldSampler(bounds_cfg, vars_cfg)
    build_data_layer_assets()
    graphs = build_pcg_graphs(vars_cfg)
    mi_cloud, mi_night_vis, mi_night_cap = (
        _load_required(f'{LIGHTING_DIR}/{name}') for name in
        ('MI_SkyCloud_HomeValley', 'MI_NightSkyDome_Visible', 'MI_NightSkyDome_SkyCapture')
    )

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
    assemble_springhead_grotto(eas, sampler)
    assemble_southern_gorge_screen(eas, sampler)
    assemble_cut_banks(eas, sampler)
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
        f"[ARCH-005] STAGE 1 COMPLETE: Assembled & saved WorldPartition {MAP_PATH} "
        f"(actors={len(all_actors)}, 8 live PCGGraphs & 8 APCGVolumes ready for PCGWorldPartitionBuilder)."
    )
    return 0


if __name__ == "__main__":
    if '--fringe-report' in sys.argv:
        sys.exit(fringe_report())
    if '--stitch-transect' in sys.argv:
        sys.exit(stitch_transect())
    try:
        rc = main()
        if rc:
            sys.exit(rc)
    except Exception as exc:
        unreal.log_error(f"[ARCH-005] FATAL: {exc}")
        raise
