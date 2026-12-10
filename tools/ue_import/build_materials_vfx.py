#!/usr/bin/env python3
"""Headless UE 5.8 Master Materials, MPC, RVT, LandscapeGrassTypes & 8-System Native Niagara VFX builder (ARCH-006 / DEC-055 / DEC-056).

Idempotently builds and saves (100% inside ARCH-006 Owns boundaries):
  - /Game/Core/MPC_MurimWorldState (25 scalar + 4 vector parameters matching MurimConstants.h)
  - /Game/Core/RVT_HomeValley_Surface & /Game/Core/RVT_HomeValley_Height
  - /Game/Environment/Assets/Foliage/{LGT_MeadowGrass,LGT_ClearingTurf,LGT_WoodlandUnderstory}
    (DEC-056 single-source grass split, <= 160 m end cull, cast_dynamic_shadow = False)
  - /Game/Core/MF_MurimWeatherSurface (ART-010: reflective rain puddles via PuddleFill +
    T_Weather_PuddleNoise_ORM + post-rain drying + Winter SnowCover replacement + RainIntensity-gated
    multi-scale ripples via MPC.WindTime, distance-faded wet-runoff sheen, crisp pure-white Winter
    snow + sunlit crystalline micro-sparkle via T_Weather_SnowSparkle_N)
  - /Game/Core/M_MurimLandscape (ART-001: 5 per-biome _D/_N/_ORM via SAMPLERSOURCE_SharedWrap,
    wet shoreline darkening, T_HomeValley_Mask_Puddle -> MF_MurimWeatherSurface, RVT output,
    LandscapeGrassOutput split across MeadowGrass / ClearingTurf / WoodlandUnderstory)
  - /Game/Core/M_MurimWater (ART-002: MSM_SingleLayerWater BLEND_OPAQUE <= 220 instr., crystal
    jade-teal shallow-to-deep depth tint revealing submerged cobbles, required T_Water_FlowMap
    scrolling via MPC.WindTime, MDF + VertexColor.B + T_Water_BoulderFoam_D foam collars,
    Night moonlight specular reflection, 3-layer multi-scale rain ripples, frosted Winter banks)
  - /Game/Core/M_MurimFoliage (ART-003..006, ART-016..018: backlit sunlit leaf translucency,
    sweeping wind waves via MPC.WindGustStrength & MPC.WindTime, WindSwayAmplitudeMultiplier
    1.00 / 1.45 / 1.75 on Deciduous / Willow / Bamboo, golden-yellow Autumn MI_Foliage_Willow,
    muted Winter-dormant MI_Foliage_Fern with snow droop, Winter-absent MI_Foliage_Wildflower &
    MI_Aquatic_* via WarmFloraActivity/WarmFloraYellowing, CPD[3] ClearingTurfFactor)
  - /Game/Core/M_MurimRock (ART-007 & ART-017: world-space triplanar + bUseUV0Mode StaticSwitch
    for MI_Debris_Solid, upward crevice moss, RVT terrain-contact skirt, MF_MurimWeatherSurface,
    <= 250 PS instructions & <= 12 samplers)
  - /Game/Core/M_MurimSkyCloud, /Game/Core/M_MurimRidgeCloud, /Game/Core/M_MurimLightShaft (ART-008)
  - /Game/VFX/M_MurimVfxSprite & /Game/VFX/M_VFX_RainSplashRipple + 9 MI_VFX_* instances
    reading MPC.{BlossomPetalWeight,SunlitMoteWeight,FireflyWeight,WindGustStrength,...} directly
  - All 8 contracted native Niagara Systems via unreal.MurimVfxBuilderLibrary:
      NS_ValleyMist (<= 500), NS_RainPrecipitation (<= 5,000), NS_SnowPrecipitation (<= 4,000),
      NS_AutumnLeaves (<= 1,200), NS_SpringBlossomPetals (<= 1,200), NS_SunlitMotes (<= 900),
      NS_Fireflies (<= 450), NS_WindGustStreaks (<= 220)
  - Zero unpausable MaterialExpressionTime nodes anywhere (100% frozen on Pause per EC-16 / PT-18).
  - Removes orphaned/interim v0.1.0 & 45a5062 assets inside owned directories.

Execution (from repo root via .env.local):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/build_materials_vfx.py" \
    -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import math
import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import unreal

_UE_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_UE_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_UE_SCRIPT_DIR))

from ue_common import ensure_dir as _ensure_dir, load_or_create_asset as _load_or_create, save_asset as _save_asset  # noqa: E402


REPO_ROOT = Path(__file__).resolve().parents[2]
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()

MPC_PATH = "/Game/Core/MPC_MurimWorldState"
MF_WEATHER_PATH = "/Game/Core/MF_MurimWeatherSurface"

# Exact Part 2 Contract (Source/MurimGame/Public/Core/MurimConstants.h — 25 scalars + 4 vectors)
MPC_SCALARS: List[Tuple[str, float]] = [
    ("TimeOfDay01", 0.3125),
    ("SeasonIndex", 0.0),
    ("SeasonProgress", 0.0520833),
    ("Wetness", 0.0),
    ("SnowCover", 0.0),
    ("FrostLevel", 0.0),
    ("MistDensity", 0.05),
    ("CloudCoverage", 0.15),
    ("WindStrength", 0.25),
    ("WindTime", 0.0),
    ("DeciduousBareness", 0.0),
    ("SpringBlossomWeight", 1.0),
    ("RainIntensity", 0.0),
    ("SnowIntensity", 0.0),
    ("AutumnLeafFallActive", 0.0),
    ("SimulationPaused", 0.0),
    ("PuddleFill", 0.0),
    ("MorningMistWeight", 0.0),
    ("SunbeamIntensity", 0.55),
    ("WarmFloraActivity", 1.0),
    ("WarmFloraYellowing", 0.0),
    ("BlossomPetalWeight", 1.0),
    ("SunlitMoteWeight", 1.0),
    ("FireflyWeight", 0.0),
    ("WindGustStrength", 0.25),
]

MPC_VECTORS: List[Tuple[str, Tuple[float, float, float, float]]] = [
    ("WindDirection", (0.8660254, 0.5, 0.0, 0.0)),
    ("SunDirection", (0.45, -0.55, 0.70, 0.0)),
    ("MoonDirection", (-0.45, 0.55, -0.70, 0.0)),
    ("SeasonalFoliageTint", (1.12, 1.18, 0.68, 1.0)),
]

# Orphaned / interim assets inside ARCH-006 owned directories to remove cleanly per DEC-056
ORPHANED_ASSETS_TO_DELETE: List[str] = [
    "/Game/Environment/Assets/Weather/T_Weather_SnowBreakup",
    "/Game/Environment/Assets/Ground/MI_HorizonRidge_Far",
    "/Game/VFX/NS_SpringPetals",
    "/Game/VFX/NS_WindGusts",
    "/Game/VFX/NS_DuskFireflies",
    "/Game/VFX/MI_VFX_SpringPetal",
    "/Game/VFX/MI_VFX_WindGust",
    "/Game/VFX/T_VFX_WindRibbon_D",
    "/Game/VFX/M_VFX_ParticleSprite",
]


def _load_tex(path: str) -> unreal.Texture2D:
    tex = EAL.load_asset(path)
    if not tex or not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"Required Texture2D missing: {path} (run import_all_assets.py first)")
    return tex


def _set_shared_sampler(node, clamp: bool = False) -> None:
    if not hasattr(unreal, "SamplerSourceMode"):
        return
    mode = (
        unreal.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS
        if clamp
        else unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
    )
    node.set_editor_property("sampler_source", mode)


def _set_usage(mat: unreal.Material, usage_name: str) -> None:
    if hasattr(unreal.MaterialUsage, usage_name):
        enum_val = getattr(unreal.MaterialUsage, usage_name)
        if hasattr(MEL, "set_base_material_usage"):
            MEL.set_base_material_usage(mat, enum_val)
        else:
            MEL.set_material_usage(mat, enum_val)


def _clear_material_expressions(mat: unreal.Material) -> None:
    for _ in range(12):
        if MEL.get_num_material_expressions(mat) == 0:
            break
        MEL.delete_all_material_expressions(mat)


def _clear_function_expressions(mf: unreal.MaterialFunction) -> None:
    for _ in range(12):
        if MEL.get_num_material_expressions_in_function(mf) == 0:
            break
        MEL.delete_all_material_expressions_in_function(mf)


def _node(owner, expr_cls, x: int = 0, y: int = 0, is_func: bool = False):
    if expr_cls is unreal.MaterialExpressionTime:
        raise RuntimeError("FORBIDDEN: Unpausable MaterialExpressionTime violates EC-16/PT-18; use MPC.WindTime!")
    if is_func:
        return MEL.create_material_expression_in_function(owner, expr_cls, x, y)
    return MEL.create_material_expression(owner, expr_cls, x, y)


def _const(owner, val: float, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionConstant, x, y, is_func)
    n.set_editor_property("r", float(val))
    return n


def _const2(owner, r: float, g: float, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionConstant2Vector, x, y, is_func)
    n.set_editor_property("r", float(r))
    n.set_editor_property("g", float(g))
    return n


def _const3(owner, r: float, g: float, b: float, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionConstant3Vector, x, y, is_func)
    n.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
    return n


def _scalar_param(mat, name: str, default: float, x: int = 0, y: int = 0):
    n = _node(mat, unreal.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", float(default))
    return n


def _vector_param(mat, name: str, rgba: Tuple[float, float, float, float], x: int = 0, y: int = 0):
    n = _node(mat, unreal.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", unreal.LinearColor(*rgba))
    return n


def _mpc_param(owner, mpc: unreal.MaterialParameterCollection, param_name: str, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionCollectionParameter, x, y, is_func)
    n.set_editor_property("collection", mpc)
    n.set_editor_property("parameter_name", param_name)
    return n


def _tex_param(mat, name: str, tex: unreal.Texture2D, sampler_type, clamp: bool = False, x: int = 0, y: int = 0):
    n = _node(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("texture", tex)
    n.set_editor_property("sampler_type", sampler_type)
    _set_shared_sampler(n, clamp=clamp)
    return n


def _tex_obj_param(mat, name: str, tex: unreal.Texture2D, sampler_type, x: int = 0, y: int = 0):
    n = _node(mat, unreal.MaterialExpressionTextureObjectParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("texture", tex)
    n.set_editor_property("sampler_type", sampler_type)
    return n


def _tex_sample(owner, tex: Optional[unreal.Texture2D], sampler_type, clamp: bool = False, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionTextureSample, x, y, is_func)
    if tex is not None:
        n.set_editor_property("texture", tex)
    n.set_editor_property("sampler_type", sampler_type)
    _set_shared_sampler(n, clamp=clamp)
    return n


def _mask(owner, src, src_out: str, r: bool = False, g: bool = False, b: bool = False, a: bool = False, x: int = 0, y: int = 0, is_func: bool = False):
    m = _node(owner, unreal.MaterialExpressionComponentMask, x, y, is_func)
    m.set_editor_property("r", r)
    m.set_editor_property("g", g)
    m.set_editor_property("b", b)
    m.set_editor_property("a", a)
    MEL.connect_material_expressions(src, src_out, m, "")
    return m


def _mul(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionMultiply, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _div(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionDivide, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _add(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionAdd, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _sub(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionSubtract, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _lerp(owner, a, a_out: str, b, b_out: str, alpha, alpha_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionLinearInterpolate, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    MEL.connect_material_expressions(alpha, alpha_out, n, "Alpha")
    return n


def _sat(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionSaturate, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _one_minus(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionOneMinus, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _append(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionAppendVector, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _norm(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionNormalize, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _frac(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionFrac, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _abs(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionAbs, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _dot(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionDotProduct, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _max_node(owner, a, a_out: str, b, b_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionMax, x, y, is_func)
    MEL.connect_material_expressions(a, a_out, n, "A")
    MEL.connect_material_expressions(b, b_out, n, "B")
    return n


def _vi(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionVertexInterpolator, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


def _smoothstep_alg(owner, t_node, t_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    """Exact algebraic cubic smoothstep t*t*(3 - 2*t) on t in [0,1]."""
    t = _sat(owner, t_node, t_out, x - 200, y, is_func)
    t2 = _mul(owner, t, "", t, "", x - 100, y - 40, is_func)
    three_minus_2t = _sub(
        owner,
        _const(owner, 3.0, x - 200, y + 60, is_func),
        "",
        _mul(owner, t, "", _const(owner, 2.0, x - 200, y + 120, is_func), "", x - 100, y + 80, is_func),
        "",
        x,
        y + 60,
        is_func,
    )
    return _mul(owner, t2, "", three_minus_2t, "", x + 120, y, is_func)


def _step_ge(owner, val, val_out: str, edge: float, x: int = 0, y: int = 0, is_func: bool = False):
    """Exact step(edge, val): 1.0 if val >= edge else 0.0."""
    n = _node(owner, unreal.MaterialExpressionIf, x, y, is_func)
    c_edge = _const(owner, edge, x - 140, y + 40, is_func)
    c_one = _const(owner, 1.0, x - 140, y + 100, is_func)
    c_zero = _const(owner, 0.0, x - 140, y + 160, is_func)
    MEL.connect_material_expressions(val, val_out, n, "A")
    MEL.connect_material_expressions(c_edge, "", n, "B")
    MEL.connect_material_expressions(c_one, "", n, "A > B")
    MEL.connect_material_expressions(c_one, "", n, "A == B")
    MEL.connect_material_expressions(c_zero, "", n, "A < B")
    return n


def _connect_rvt_input(from_expr, from_out: str, rvt_expr, keyword: str) -> None:
    pin_names = [str(p) for p in MEL.get_material_expression_input_names(rvt_expr)]
    kw = keyword.lower()
    for pin in pin_names:
        if kw in pin.lower():
            if MEL.connect_material_expressions(from_expr, from_out, rvt_expr, pin):
                return
    raise RuntimeError(f"Failed to connect RVT input matching '{keyword}'; available pins: {pin_names}")


def _log_material_stats(
    mat: unreal.Material,
    label: str,
    max_ps: Optional[int] = None,
    max_samplers: Optional[int] = None,
) -> Dict[str, int]:
    stats = MEL.get_statistics(mat)
    ps = int(stats.num_pixel_shader_instructions)
    vs = int(stats.num_vertex_shader_instructions)
    samplers = int(stats.num_samplers)
    ptex = int(stats.num_pixel_texture_samples)
    unreal.log(
        f"[ARCH-006] STATS {label}: PS_BasePass={ps} (graph_target<={max_ps}), VS={vs}, Samplers={samplers}, PixelTexSamples={ptex}"
    )
    if max_samplers is not None and samplers > max_samplers:
        unreal.log_error(f"[ARCH-006] BUDGET EXCEEDED {label}: Samplers={samplers} exceeds ceiling {max_samplers}!")
    return {"ps": ps, "vs": vs, "samplers": samplers, "ptex": ptex}


def _set_static_switch(mi: unreal.MaterialInstanceConstant, param_name: str, value: bool) -> None:
    if hasattr(MEL, "set_material_instance_static_switch_parameter_value"):
        MEL.set_material_instance_static_switch_parameter_value(mi, param_name, bool(value))
        return
    raise RuntimeError(f"MaterialEditingLibrary.set_material_instance_static_switch_parameter_value unavailable for {param_name}")


# ---------------------------------------------------------------------------
# 1. MPC_MurimWorldState (25 scalars + 4 vectors)
# ---------------------------------------------------------------------------

def build_mpc_world_state() -> unreal.MaterialParameterCollection:
    mpc = _load_or_create(
        "/Game/Core",
        "MPC_MurimWorldState",
        unreal.MaterialParameterCollection,
        unreal.MaterialParameterCollectionFactoryNew(),
    )

    existing_scalars = {
        str(p.get_editor_property("parameter_name")): p
        for p in mpc.get_editor_property("scalar_parameters")
    }
    existing_vectors = {
        str(p.get_editor_property("parameter_name")): p
        for p in mpc.get_editor_property("vector_parameters")
    }

    scalar_params = []
    for name, default_val in MPC_SCALARS:
        sp = existing_scalars.get(name)
        if sp is None:
            sp = unreal.CollectionScalarParameter()
            sp.set_editor_property("parameter_name", name)
        sp.set_editor_property("default_value", float(default_val))
        scalar_params.append(sp)

    vector_params = []
    for name, rgba in MPC_VECTORS:
        vp = existing_vectors.get(name)
        if vp is None:
            vp = unreal.CollectionVectorParameter()
            vp.set_editor_property("parameter_name", name)
        vp.set_editor_property("default_value", unreal.LinearColor(*rgba))
        vector_params.append(vp)

    mpc.set_editor_property("scalar_parameters", scalar_params)
    mpc.set_editor_property("vector_parameters", vector_params)
    _save_asset(mpc, MPC_PATH)
    unreal.log(f"[ARCH-006] Built {MPC_PATH} ({len(scalar_params)} scalars, {len(vector_params)} vectors).")
    return mpc


# ---------------------------------------------------------------------------
# 2. RVT & Split LandscapeGrassTypes (DEC-056)
# ---------------------------------------------------------------------------

def build_rvt_assets() -> Tuple[Optional[unreal.RuntimeVirtualTexture], Optional[unreal.RuntimeVirtualTexture]]:
    """Create Runtime Virtual Texture assets for landscape-to-rock seamless terrain-contact blending."""
    if not hasattr(unreal, "RuntimeVirtualTexture") or not hasattr(unreal, "RuntimeVirtualTextureFactory"):
        raise RuntimeError("RuntimeVirtualTexture API unavailable; required by DEC-056!")

    rvt_surface = _load_or_create(
        "/Game/Core",
        "RVT_HomeValley_Surface",
        unreal.RuntimeVirtualTexture,
        unreal.RuntimeVirtualTextureFactory(),
    )
    rvt_height = _load_or_create(
        "/Game/Core",
        "RVT_HomeValley_Height",
        unreal.RuntimeVirtualTexture,
        unreal.RuntimeVirtualTextureFactory(),
    )

    if hasattr(unreal, "RuntimeVirtualTextureMaterialType"):
        mt = unreal.RuntimeVirtualTextureMaterialType
        if hasattr(mt, "BASE_COLOR_NORMAL_ROUGHNESS"):
            rvt_surface.set_editor_property("material_type", mt.BASE_COLOR_NORMAL_ROUGHNESS)
        elif hasattr(mt, "BASE_COLOR_NORMAL_SPECULAR"):
            rvt_surface.set_editor_property("material_type", mt.BASE_COLOR_NORMAL_SPECULAR)
        if hasattr(mt, "WORLD_HEIGHT"):
            rvt_height.set_editor_property("material_type", mt.WORLD_HEIGHT)

    for rvt, tile_cnt in ((rvt_surface, 8), (rvt_height, 8)):
        for prop, val in (("tile_count", tile_cnt), ("tile_size", 2), ("tile_border_size", 2)):
            try:
                rvt.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass

    _save_asset(rvt_surface, "/Game/Core/RVT_HomeValley_Surface")
    _save_asset(rvt_height, "/Game/Core/RVT_HomeValley_Height")
    unreal.log("[ARCH-006] Built RVT_HomeValley_Surface & RVT_HomeValley_Height.")
    return rvt_surface, rvt_height


def _make_grass_variety(
    mesh_path: str,
    density: float,
    cull_start: int,
    cull_end: int,
    scale_range: Tuple[float, float],
    scale_z_range: Optional[Tuple[float, float]] = None,
):
    if cull_end > 16000:
        raise ValueError(f"DEC-056 violation: grass end_cull_distance {cull_end} > 16000 cm (160 m)")
    sm = EAL.load_asset(mesh_path)
    if not sm or not isinstance(sm, unreal.StaticMesh):
        raise RuntimeError(f"Missing StaticMesh for LandscapeGrassType: {mesh_path}")
    v = unreal.GrassVariety()
    v.set_editor_property("grass_mesh", sm)
    z_lo, z_hi = scale_z_range if scale_z_range is not None else (scale_range[0] * 0.85, scale_range[1] * 1.08)
    props = [
        ("grass_density", unreal.PerPlatformFloat(default=density) if hasattr(unreal, "PerPlatformFloat") else density),
        ("start_cull_distance", unreal.PerPlatformInt(default=cull_start) if hasattr(unreal, "PerPlatformInt") else cull_start),
        ("end_cull_distance", unreal.PerPlatformInt(default=cull_end) if hasattr(unreal, "PerPlatformInt") else cull_end),
        ("scale_x", unreal.FloatInterval(min=scale_range[0], max=scale_range[1]) if hasattr(unreal, "FloatInterval") else scale_range[0]),
        ("scale_y", unreal.FloatInterval(min=scale_range[0], max=scale_range[1]) if hasattr(unreal, "FloatInterval") else scale_range[0]),
        ("scale_z", unreal.FloatInterval(min=z_lo, max=z_hi) if hasattr(unreal, "FloatInterval") else z_hi),
        ("placement_jitter", 1.0),
        ("random_rotation", True),
        ("align_to_surface", True),
        ("use_landscape_lightmap", False),
        ("cast_dynamic_shadow", False),
        ("receives_decals", False),
    ]
    if hasattr(unreal, "GrassScaling") and hasattr(unreal.GrassScaling, "LOCK_XY"):
        props.append(("scaling", unreal.GrassScaling.LOCK_XY))
    for prop, val in props:
        try:
            v.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    return v


def build_landscape_grass_types() -> Dict[str, object]:
    """Create DEC-056 split LandscapeGrassTypes (<= 160 m end cull, cast_dynamic_shadow = False).

    Pass 1 Remediation (P0-01): Substantially boosts organic grass/turf carpet density & height/scale
    variation so widened REM1-TA-DCC tufts weave continuously without measles-dot spacing while staying
    strictly <= 160 m end cull and comfortably inside DEC-052 frustum/GPU budgets.
    """
    if not hasattr(unreal, "LandscapeGrassType") or not hasattr(unreal, "GrassVariety"):
        raise RuntimeError("LandscapeGrassType API unavailable; required by DEC-056!")
    factory_cls = getattr(unreal, "LandscapeGrassTypeFactory", None)
    if factory_cls is None:
        raise RuntimeError("LandscapeGrassTypeFactory unavailable; required by DEC-056!")

    grass_types: Dict[str, object] = {}
    specs = {
        # Tall wind-swept meadow grass outside flat buildable clearings (overlapping 1.28-1.78x patches -> continuous velvet carpet, optimal overdraw!)
        "LGT_MeadowGrass": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", 48.0, 10600, 15400, (1.28, 1.78), (0.86, 1.32)),
        ],
        # Calm lower-cropped clearing turf across Future Village Clearing, East Poolside Meadow & Upper Bench (EC-20)
        "LGT_ClearingTurf": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", 50.0, 10400, 15200, (1.30, 1.78), (0.88, 1.24)),
        ],
        # Organic woodland grass floor outside buildable clearings (PCG owns shrubs & ferns to prevent duplication)
        "LGT_WoodlandUnderstory": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", 18.0, 10200, 14600, (1.10, 1.52), (0.76, 1.16)),
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", 20.0, 9800, 14200, (1.14, 1.54), (0.80, 1.14)),
        ],
    }
    for name, entries in specs.items():
        lgt = _load_or_create("/Game/Environment/Assets/Foliage", name, unreal.LandscapeGrassType, factory_cls())
        varieties = [_make_grass_variety(*e) for e in entries]
        lgt.set_editor_property("grass_varieties", varieties)
        _save_asset(lgt, f"/Game/Environment/Assets/Foliage/{name}")
        grass_types[name] = lgt
    unreal.log(f"[ARCH-006] Built DEC-056 LandscapeGrassTypes: {list(grass_types.keys())} (<= 160 m cull, no shadows).")
    return grass_types


# ---------------------------------------------------------------------------
# 3. MF_MurimWeatherSurface (ART-010 — Puddles, Wetness, Snow & Sunlit Sparkle)
# ---------------------------------------------------------------------------

def _vec4f(x: float, y: float, z: float, w: float) -> unreal.Vector4f:
    v = unreal.Vector4f()
    v.import_text(f"(X={x},Y={y},Z={z},W={w})")
    return v


def build_mf_weather_surface(mpc: unreal.MaterialParameterCollection) -> unreal.MaterialFunction:
    """Shared weather surface function (Rain wetness + reflective drying puddles + Winter snow + sunlit sparkle).

    Uses ZERO VertexInterpolator nodes (safe on FLandscapeVertexFactory AND StaticMesh/ISM)
    and ZERO unpausable Time nodes (all ripple animation driven strictly by MPC.WindTime).
    StaticBool input InEnablePuddles compiles full puddle/ripple reflection on Landscape & look-dev
    swatches while cleanly dead-stripping puddles on vertical cliffs and tree leaves to protect budgets.
    """
    mf = _load_or_create(
        "/Game/Core",
        "MF_MurimWeatherSurface",
        unreal.MaterialFunction,
        unreal.MaterialFunctionFactoryNew(),
    )
    _clear_function_expressions(mf)

    # Function Inputs
    in_base = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, -360, is_func=True)
    in_base.set_editor_property("input_name", "InBaseColor")
    in_base.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_base.set_editor_property("use_preview_value_as_default", True)
    in_base.set_editor_property("preview_value", _vec4f(0.45, 0.45, 0.45, 1.0))

    in_rough = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, -140, is_func=True)
    in_rough.set_editor_property("input_name", "InRoughness")
    in_rough.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_rough.set_editor_property("use_preview_value_as_default", True)
    in_rough.set_editor_property("preview_value", _vec4f(0.75, 0.0, 0.0, 0.0))

    in_norm = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 80, is_func=True)
    in_norm.set_editor_property("input_name", "InNormal")
    in_norm.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_norm.set_editor_property("use_preview_value_as_default", True)
    in_norm.set_editor_property("preview_value", _vec4f(0.0, 0.0, 1.0, 0.0))

    in_bias = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 300, is_func=True)
    in_bias.set_editor_property("input_name", "InSnowBias")
    in_bias.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_bias.set_editor_property("use_preview_value_as_default", True)
    in_bias.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    in_snow_scale = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 420, is_func=True)
    in_snow_scale.set_editor_property("input_name", "InSnowCoverScale")
    in_snow_scale.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_snow_scale.set_editor_property("use_preview_value_as_default", True)
    in_snow_scale.set_editor_property("preview_value", _vec4f(1.0, 0.0, 0.0, 0.0))

    in_wet_rmin = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, -250, is_func=True)
    in_wet_rmin.set_editor_property("input_name", "InWetRoughMin")
    in_wet_rmin.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_wet_rmin.set_editor_property("use_preview_value_as_default", True)
    in_wet_rmin.set_editor_property("preview_value", _vec4f(0.34, 0.0, 0.0, 0.0))

    wpos_fallback = _node(mf, unreal.MaterialExpressionWorldPosition, -1840, 560, is_func=True)
    wpos_xy_fallback = _mask(mf, wpos_fallback, "", r=True, g=True, x=-1680, y=560, is_func=True)
    macro_uv_fallback = _mul(mf, wpos_xy_fallback, "", _const(mf, 0.00048, -1680, 640, is_func=True), "", -1560, 560, is_func=True)
    in_macro_uv = _node(mf, unreal.MaterialExpressionFunctionInput, -1380, 560, is_func=True)
    in_macro_uv.set_editor_property("input_name", "InMacroUV")
    in_macro_uv.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR2)
    in_macro_uv.set_editor_property("use_preview_value_as_default", True)
    MEL.connect_material_expressions(macro_uv_fallback, "", in_macro_uv, "Preview")

    in_puddle_mask = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 720, is_func=True)
    in_puddle_mask.set_editor_property("input_name", "InPuddleMask")
    in_puddle_mask.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_puddle_mask.set_editor_property("use_preview_value_as_default", True)
    in_puddle_mask.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    in_enable_puddles = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 840, is_func=True)
    in_enable_puddles.set_editor_property("input_name", "InEnablePuddles")
    in_enable_puddles.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_STATIC_BOOL)
    in_enable_puddles.set_editor_property("use_preview_value_as_default", True)
    sb_false = _node(mf, unreal.MaterialExpressionStaticBool, -1700, 840, is_func=True)
    sb_false.set_editor_property("value", False)
    MEL.connect_material_expressions(sb_false, "", in_enable_puddles, "Preview")

    in_enable_sparkle = _node(mf, unreal.MaterialExpressionFunctionInput, -1500, 960, is_func=True)
    in_enable_sparkle.set_editor_property("input_name", "InEnableSparkle")
    in_enable_sparkle.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_STATIC_BOOL)
    in_enable_sparkle.set_editor_property("use_preview_value_as_default", True)
    sb_true_sp = _node(mf, unreal.MaterialExpressionStaticBool, -1700, 960, is_func=True)
    sb_true_sp.set_editor_property("value", True)
    MEL.connect_material_expressions(sb_true_sp, "", in_enable_sparkle, "Preview")

    # MPC reads (100% frozen on Pause via MPC.WindTime / MPC curves)
    mpc_wet = _mpc_param(mf, mpc, "Wetness", -1160, -480, is_func=True)
    mpc_rain = _mpc_param(mf, mpc, "RainIntensity", -1160, -380, is_func=True)
    mpc_puddle = _mpc_param(mf, mpc, "PuddleFill", -1160, 760, is_func=True)
    mpc_snow = _mpc_param(mf, mpc, "SnowCover", -1160, 260, is_func=True)
    mpc_frost = _mpc_param(mf, mpc, "FrostLevel", -1160, 360, is_func=True)
    mpc_sun_dir = _mpc_param(mf, mpc, "SunDirection", -1160, 1280, is_func=True)
    mpc_sunbeam = _mpc_param(mf, mpc, "SunbeamIntensity", -1160, 1380, is_func=True)
    mpc_wtime = _mpc_param(mf, mpc, "WindTime", -1160, 960, is_func=True)
    cam_vec_wf = _node(mf, unreal.MaterialExpressionCameraVectorWS, -1160, 1480, is_func=True)

    # Core ART-010 textures under /Game/Core/ (all SharedWrap -> 0 extra sampler states!)
    snow_tex = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    puddle_tex = _load_tex("/Game/Core/T_Weather_PuddleNoise_ORM")
    sparkle_tex = _load_tex("/Game/Core/T_Weather_SnowSparkle_N")
    ripple_tex = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")

    s_macro = _tex_sample(mf, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-860, y=540, is_func=True)
    MEL.connect_material_expressions(in_macro_uv, "", s_macro, "UVs")

    # Shared World VertexNormal.Z for slope-aware wet clamp, strict puddle flat-ground gate & snow slope cutoff
    vnorm = _node(mf, unreal.MaterialExpressionVertexNormalWS, -1160, 660, is_func=True)
    vnorm_z = _mask(mf, vnorm, "", b=True, x=-980, y=660, is_func=True)

    # 1. Rain wetness + slope-aware wet-runoff sheen with 120-180 m grazing specular clamp (P0-05 / AC-034)
    rain_wet = _mul(mf, mpc_rain, "", _const(mf, 0.90, -960, -360, is_func=True), "", -840, -380, is_func=True)
    eff_wet = _sat(mf, _max_node(mf, mpc_wet, "", rain_wet, "", -700, -420, is_func=True), "", -560, -420, is_func=True)

    wet_darken = _sub(
        mf,
        _const(mf, 1.0, -220, -460, is_func=True),
        "",
        _mul(mf, eff_wet, "", _const(mf, 0.38, -220, -380, is_func=True), "", -80, -400, is_func=True),
        "",
        60,
        -420,
        is_func=True,
    )
    wet_base = _mul(mf, in_base, "", wet_darken, "", 180, -360, is_func=True)

    # Distance fade (120-180 m) lifts distant wet roughness back toward dry baseline so far hillsides NEVER glare!
    pix_depth = _node(mf, unreal.MaterialExpressionPixelDepth, -560, -140, is_func=True)
    dist_fade = _sat(
        mf,
        _mul(mf, _sub(mf, pix_depth, "", _const(mf, 12000.0, -420, -100, is_func=True), "", -300, -140, is_func=True), "", _const(mf, 1.0 / 6000.0, -300, -60, is_func=True), "", -180, -140, is_func=True),
        "",
        -60,
        -140,
        is_func=True,
    )
    # Steep-slope wet roughness lift prevents silver/chrome mirror sheets on sloped meadows & wet rocks
    steep_wet_lift = _mul(
        mf,
        _one_minus(mf, _sat(mf, _mul(mf, _sub(mf, vnorm_z, "", _const(mf, 0.86, -820, 560, is_func=True), "", -700, 560, is_func=True), "", _const(mf, 8.0, -700, 600, is_func=True), "", -580, 560, is_func=True), "", -460, 560, is_func=True), "", -340, 560, is_func=True),
        "",
        _const(mf, 0.14, -340, 610, is_func=True),
        "",
        -220,
        560,
        is_func=True,
    )
    wet_rough_near = _add(mf, in_wet_rmin, "", steep_wet_lift, "", -40, -220, is_func=True)
    wet_rough_target = _lerp(mf, wet_rough_near, "", in_rough, "", _mul(mf, dist_fade, "", _const(mf, 0.92, 20, -80, is_func=True), "", 100, -120, is_func=True), "", 180, -180, is_func=True)
    wet_rough = _lerp(mf, in_rough, "", wet_rough_target, "", eff_wet, "", 320, -160, is_func=True)

    # 2. Reflective Rain Puddles & Crisp Drying Receding Puddles (P0-05 / EC-18 / AC-034 / DEC-057 — gated by StaticSwitch InEnablePuddles)
    puddle_uv = _mul(mf, in_macro_uv, "", _const(mf, 1.18, -980, 820, is_func=True), "", -840, 820, is_func=True)
    s_puddle = _tex_sample(mf, puddle_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-680, y=820, is_func=True)
    MEL.connect_material_expressions(puddle_uv, "", s_puddle, "UVs")

    # Multi-octave smooth depression heightfield in [0.02, 0.98] (eliminates 8-bit quantization steps AND prevents
    # 100%-flooded uniform sheets so distinct irregular mirror puddles sit surrounded by dark damp earth & mud rims!)
    noise_oct = _sat(
        mf,
        _sub(
            mf,
            _add(
                mf,
                _mul(mf, s_puddle, "R", _const(mf, 0.72, -560, 740, is_func=True), "", -460, 740, is_func=True),
                "",
                _mul(mf, s_macro, "G", _const(mf, 0.38, -560, 800, is_func=True), "", -460, 800, is_func=True),
                "",
                -360,
                760,
                is_func=True,
            ),
            "",
            _const(mf, 0.05, -360, 820, is_func=True),
            "",
            -260,
            760,
            is_func=True,
        ),
        "",
        -180,
        760,
        is_func=True,
    )
    catchment_gain = _lerp(mf, _const(mf, 0.62, -320, 680, is_func=True), "", _const(mf, 1.08, -320, 720, is_func=True), "", in_puddle_mask, "", -180, 700, is_func=True)
    dep_mask = _mul(mf, noise_oct, "", catchment_gain, "", -60, 760, is_func=True)
    puddle_lo = _sub(mf, _const(mf, 0.95, -680, 680, is_func=True), "", _mul(mf, mpc_puddle, "", _const(mf, 0.62, -680, 730, is_func=True), "", -560, 710, is_func=True), "", -440, 680, is_func=True)
    puddle_ss = _sat(mf, _mul(mf, _sub(mf, dep_mask, "", puddle_lo, "", -200, 760, is_func=True), "", _const(mf, 1.0 / 0.11, -200, 820, is_func=True), "", -80, 760, is_func=True), "", 40, 760, is_func=True)
    rim_ss = _sat(mf, _mul(mf, _sub(mf, dep_mask, "", _sub(mf, puddle_lo, "", _const(mf, 0.13, -340, 620, is_func=True), "", -220, 640, is_func=True), "", -100, 640, is_func=True), "", _const(mf, 1.0 / 0.13, -100, 700, is_func=True), "", 20, 640, is_func=True), "", 120, 640, is_func=True)

    # Strict flat-depression gate (WorldNormal.z > 0.94), Winter snow replacement, and 120-180 m distance fade
    up_flat = _sat(mf, _mul(mf, _sub(mf, vnorm_z, "", _const(mf, 0.94, -820, 680, is_func=True), "", -700, 660, is_func=True), "", _const(mf, 35.0, -700, 720, is_func=True), "", -580, 660, is_func=True), "", -460, 660, is_func=True)
    no_snow_puddle = _one_minus(mf, _sat(mf, _mul(mf, _sub(mf, mpc_snow, "", _const(mf, 0.05, -860, 320, is_func=True), "", -740, 300, is_func=True), "", _const(mf, 4.0, -740, 360, is_func=True), "", -620, 300, is_func=True), "", -340, 300, is_func=True), "", -140, 300, is_func=True)
    puddle_active = _sat(mf, _mul(mf, mpc_puddle, "", _const(mf, 12.0, -520, 900, is_func=True), "", -380, 900, is_func=True), "", -260, 900, is_func=True)
    puddle_dist_keep = _one_minus(mf, dist_fade, "", 80, -40, is_func=True)
    puddle_gate = _mul(mf, _mul(mf, up_flat, "", puddle_dist_keep, "", 160, 700, is_func=True), "", _mul(mf, no_snow_puddle, "", puddle_active, "", 40, 860, is_func=True), "", 260, 820, is_func=True)
    puddle_mask = _mul(mf, puddle_ss, "", puddle_gate, "", 360, 780, is_func=True)
    puddle_rim_mask = _mul(mf, rim_ss, "", puddle_gate, "", 360, 640, is_func=True)

    # Crisp circular expanding raindrop ripples inside puddles (strictly gated by RainIntensity, animated by MPC.WindTime; zero amoeba UV warp!)
    t_ph = _frac(
        mf,
        _add(mf, _mul(mf, mpc_wtime, "", _const(mf, 1.35, -960, 960, is_func=True), "", -820, 960, is_func=True), "", _const(mf, 0.23, -820, 1010, is_func=True), "", -700, 960, is_func=True),
        "",
        -580,
        960,
        is_func=True,
    )
    env = _sat(mf, _mul(mf, _mul(mf, t_ph, "", _one_minus(mf, t_ph, "", -440, 1000, is_func=True), "", -340, 960, is_func=True), "", _const(mf, 4.0, -340, 1040, is_func=True), "", -240, 960, is_func=True), "", -140, 960, is_func=True)
    cell = _frac(
        mf,
        _mul(mf, in_macro_uv, "", _const(mf, 11.5, -680, 1080, is_func=True), "", -460, 1080, is_func=True),
        "",
        -260,
        1080,
        is_func=True,
    )
    inv_s = _sub(mf, _const(mf, 1.65, -240, 1160, is_func=True), "", _mul(mf, t_ph, "", _const(mf, 0.80, -240, 1210, is_func=True), "", -120, 1180, is_func=True), "", 0, 1160, is_func=True)
    ruv = _add(mf, _mul(mf, _sub(mf, cell, "", _const2(mf, 0.5, 0.5, -160, 1080, is_func=True), "", -40, 1080, is_func=True), "", inv_s, "", 100, 1080, is_func=True), "", _const2(mf, 0.5, 0.5, 100, 1140, is_func=True), "", 200, 1080, is_func=True)
    sr = _tex_sample(mf, ripple_tex, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=300, y=1080, is_func=True)
    MEL.connect_material_expressions(ruv, "", sr, "UVs")
    puddle_rain_gate = _sat(mf, _mul(mf, mpc_rain, "", _const(mf, 2.5, 440, 1080, is_func=True), "", 540, 1060, is_func=True), "", 640, 1060, is_func=True)
    puddle_rip_xy = _mul(mf, _mask(mf, sr, "RGB", r=True, g=True, x=440, y=1000, is_func=True), "", _mul(mf, env, "", _mul(mf, puddle_rain_gate, "", _const(mf, 0.45, 640, 1120, is_func=True), "", 740, 1080, is_func=True), "", 740, 980, is_func=True), "", 860, 1020, is_func=True)
    puddle_flat_norm = _append(mf, puddle_rip_xy, "", _const(mf, 1.0, 860, 1120, is_func=True), "", 960, 1040, is_func=True)

    # Dark damp soil rim + sky-reflecting mirror water core so rain & receding puddles pop unmistakably (DEC-057 / VR2-P0-02)!
    ndotv_pud = _sat(mf, _dot(mf, cam_vec_wf, "", vnorm, "", 200, -340, is_func=True), "", 280, -340, is_func=True)
    om_ndotv_pud = _one_minus(mf, ndotv_pud, "", 350, -340, is_func=True)
    pud_fresnel = _mul(mf, om_ndotv_pud, "", om_ndotv_pud, "", 420, -340, is_func=True)
    sun_z_pud = _mask(mf, mpc_sun_dir, "", b=True, x=200, y=-440, is_func=True)
    sun_day_sky = _lerp(
        mf,
        _const(mf, 0.14, 300, -480, is_func=True),
        "",
        _const(mf, 1.0, 300, -430, is_func=True),
        "",
        _sat(mf, _mul(mf, _add(mf, sun_z_pud, "", _const(mf, 0.14, 260, -390, is_func=True), "", 340, -410, is_func=True), "", _const(mf, 3.2, 340, -370, is_func=True), "", 410, -410, is_func=True), "", 470, -410, is_func=True),
        "",
        520,
        -450,
        is_func=True,
    )
    pud_sky_col = _mul(mf, _const3(mf, 0.48, 0.58, 0.72, 440, -520, is_func=True), "", sun_day_sky, "", 560, -480, is_func=True)
    pud_refl_w = _sat(mf, _add(mf, _const(mf, 0.30, 440, -300, is_func=True), "", _mul(mf, pud_fresnel, "", _const(mf, 0.66, 440, -260, is_func=True), "", 510, -280, is_func=True), "", 570, -300, is_func=True), "", 620, -300, is_func=True)
    pud_water_core = _lerp(mf, _mul(mf, wet_base, "", _const(mf, 0.22, 360, -380, is_func=True), "", 440, -380, is_func=True), "", pud_sky_col, "", pud_refl_w, "", 620, -380, is_func=True)
    puddle_rim_base = _lerp(mf, wet_base, "", _mul(mf, wet_base, "", _const(mf, 0.46, 260, -280, is_func=True), "", 340, -280, is_func=True), "", puddle_rim_mask, "", 420, -260, is_func=True)
    puddle_base_val = _lerp(mf, puddle_rim_base, "", pud_water_core, "", puddle_mask, "", 680, -340, is_func=True)
    puddle_rough_val = _lerp(mf, wet_rough, "", _const(mf, 0.012, 400, -80, is_func=True), "", puddle_mask, "", 520, -140, is_func=True)
    puddle_norm_val = _lerp(mf, in_norm, "", puddle_flat_norm, "", puddle_mask, "", 520, 80, is_func=True)

    sw_base = _node(mf, unreal.MaterialExpressionStaticSwitch, 660, -340, is_func=True)
    MEL.connect_material_expressions(puddle_base_val, "", sw_base, "True")
    MEL.connect_material_expressions(wet_base, "", sw_base, "False")
    MEL.connect_material_expressions(in_enable_puddles, "", sw_base, "Value")

    sw_rough = _node(mf, unreal.MaterialExpressionStaticSwitch, 660, -140, is_func=True)
    MEL.connect_material_expressions(puddle_rough_val, "", sw_rough, "True")
    MEL.connect_material_expressions(wet_rough, "", sw_rough, "False")
    MEL.connect_material_expressions(in_enable_puddles, "", sw_rough, "Value")

    sw_norm = _node(mf, unreal.MaterialExpressionStaticSwitch, 660, 80, is_func=True)
    MEL.connect_material_expressions(puddle_norm_val, "", sw_norm, "True")
    MEL.connect_material_expressions(in_norm, "", sw_norm, "False")
    MEL.connect_material_expressions(in_enable_puddles, "", sw_norm, "Value")

    # 3. Winter Snow Cover + Steep Cliff Exposure + Sunlit Crystalline Micro-Sparkle (DEC-055 Family 3 Option B)
    slope_bias = _add(mf, vnorm_z, "", in_bias, "", -760, 440, is_func=True)
    breakup_offset = _mul(
        mf,
        _sub(mf, s_macro, "R", _const(mf, 0.50, -660, 480, is_func=True), "", -540, 480, is_func=True),
        "",
        _const(mf, 0.16, -540, 540, is_func=True),
        "",
        -420,
        480,
        is_func=True,
    )
    up_mask = _sat(
        mf,
        _mul(
            mf,
            _sub(mf, _add(mf, slope_bias, "", breakup_offset, "", -260, 460, is_func=True), "", _const(mf, 0.58, -240, 540, is_func=True), "", -100, 480, is_func=True),
            "",
            _const(mf, 4.8, -100, 540, is_func=True),
            "",
            40,
            480,
            is_func=True,
        ),
        "",
        160,
        480,
        is_func=True,
    )
    snow_drive = _sat(
        mf,
        _mul(
            mf,
            _add(mf, mpc_snow, "", _mul(mf, mpc_frost, "", _const(mf, 0.20, -940, 380, is_func=True), "", -820, 360, is_func=True), "", -680, 320, is_func=True),
            "",
            _const(mf, 1.32, -680, 380, is_func=True),
            "",
            -520,
            340,
            is_func=True,
        ),
        "",
        -380,
        340,
        is_func=True,
    )
    snow_mask = _sat(
        mf,
        _mul(mf, _mul(mf, up_mask, "", snow_drive, "", 320, 420, is_func=True), "", in_snow_scale, "", 460, 440, is_func=True),
        "",
        600,
        440,
        is_func=True,
    )

    # Screen-resolved view-and-sun-dependent crystalline snow micro-sparkle (T_Weather_SnowSparkle_N, DEC-057 / VR2-P0-02)!
    # Dual non-harmonic frequencies (0.78x = ~2.6 cm Mip-0 facets at 22.5 m gameplay zoom + 2.15x = ~0.95 cm close facets)
    # resolve individual ice crystals cleanly in PT-19-winter-sparkle without trilinear mip cancellation,
    # gated strictly by Clear sun (SunbeamIntensity) and < 58 m range so distant hills never shimmer!
    sparkle_uv = _mul(mf, in_macro_uv, "", _const(mf, 0.78, -960, 1420, is_func=True), "", -820, 1420, is_func=True)
    sparkle_uv_b = _add(
        mf,
        _mul(mf, in_macro_uv, "", _const(mf, 2.15, -960, 1500, is_func=True), "", -820, 1500, is_func=True),
        "",
        _const2(mf, 0.37, 0.61, -820, 1560, is_func=True),
        "",
        -720,
        1500,
        is_func=True,
    )
    s_sparkle = _tex_sample(mf, sparkle_tex, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-660, y=1420, is_func=True)
    MEL.connect_material_expressions(sparkle_uv, "", s_sparkle, "UVs")
    s_sparkle_b = _tex_sample(mf, sparkle_tex, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-660, y=1520, is_func=True)
    MEL.connect_material_expressions(sparkle_uv_b, "", s_sparkle_b, "UVs")

    sun_up = _sat(mf, _mul(mf, _mask(mf, mpc_sun_dir, "", b=True, x=-920, y=1360, is_func=True), "", _const(mf, 3.0, -780, 1360, is_func=True), "", -660, 1360, is_func=True), "", -540, 1360, is_func=True)
    clear_sun_gate = _sat(mf, _mul(mf, mpc_sunbeam, "", _const(mf, 2.2, -780, 1300, is_func=True), "", -660, 1300, is_func=True), "", -540, 1300, is_func=True)
    near_sp_fade = _one_minus(
        mf,
        _sat(mf, _mul(mf, _sub(mf, pix_depth, "", _const(mf, 3400.0, -520, 1600, is_func=True), "", -400, 1600, is_func=True), "", _const(mf, 1.0 / 2400.0, -400, 1650, is_func=True), "", -280, 1600, is_func=True), "", -160, 1600, is_func=True),
        "",
        -60,
        1600,
        is_func=True,
    )
    sp_n_a = _mask(mf, s_sparkle, "RGB", r=True, g=True, x=-480, y=1400, is_func=True)
    sp_n_b = _mask(mf, s_sparkle_b, "RGB", r=True, g=True, x=-480, y=1500, is_func=True)
    sp_n_xy = _mul(mf, _add(mf, sp_n_a, "", sp_n_b, "", -360, 1450, is_func=True), "", _const(mf, 1.15, -360, 1520, is_func=True), "", -260, 1450, is_func=True)

    sun_xyz_sp = _mask(mf, mpc_sun_dir, "", r=True, g=True, b=True, x=-480, y=1260, is_func=True)
    half_sp = _norm(mf, _add(mf, sun_xyz_sp, "", cam_vec_wf, "", -320, 1280, is_func=True), "", -200, 1280, is_func=True)
    facet_ws = _norm(
        mf,
        _add(mf, vnorm, "", _append(mf, _mul(mf, sp_n_xy, "", _const(mf, 5.4, -200, 1480, is_func=True), "", -100, 1450, is_func=True), "", _const(mf, 0.0, -100, 1520, is_func=True), "", 0, 1450, is_func=True), "", 100, 1380, is_func=True),
        "",
        190,
        1380,
        is_func=True,
    )
    sp_ndh = _sat(mf, _dot(mf, facet_ws, "", half_sp, "", 280, 1340, is_func=True), "", 360, 1340, is_func=True)
    sp_p2 = _mul(mf, sp_ndh, "", sp_ndh, "", 420, 1340, is_func=True)
    sp_p4 = _mul(mf, sp_p2, "", sp_p2, "", 480, 1340, is_func=True)
    sp_p8 = _mul(mf, sp_p4, "", sp_p4, "", 540, 1340, is_func=True)
    sp_lobe = _sat(mf, _mul(mf, _sub(mf, sp_p8, "", _const(mf, 0.16, 540, 1420, is_func=True), "", 610, 1380, is_func=True), "", _const(mf, 5.2, 610, 1440, is_func=True), "", 680, 1380, is_func=True), "", 740, 1380, is_func=True)
    sp_gate = _mul(mf, _mul(mf, sun_up, "", clear_sun_gate, "", 320, 1500, is_func=True), "", near_sp_fade, "", 460, 1540, is_func=True)
    sparkle_glint_raw = _mul(mf, sp_lobe, "", sp_gate, "", 820, 1420, is_func=True)
    sw_sparkle = _node(mf, unreal.MaterialExpressionStaticSwitch, 900, 1420, is_func=True)
    MEL.connect_material_expressions(sparkle_glint_raw, "", sw_sparkle, "True")
    MEL.connect_material_expressions(_const(mf, 0.0, 760, 1520, is_func=True), "", sw_sparkle, "False")
    MEL.connect_material_expressions(in_enable_sparkle, "", sw_sparkle, "Value")

    # Stark bright pure alpine white Winter snow + wind-sculpted micro-crust grain + diamond-bright sunlit crystal glints (DEC-055 / DEC-057)
    crust_grain = _sat(
        mf,
        _add(
            mf,
            _mul(mf, s_macro, "R", _const(mf, 0.58, 520, -480, is_func=True), "", 600, -480, is_func=True),
            "",
            _mul(mf, _add(mf, _mask(mf, s_sparkle, "RGB", r=True, x=480, y=-420, is_func=True), "", _const(mf, 0.5, 480, -370, is_func=True), "", 560, -400, is_func=True), "", _const(mf, 0.42, 560, -350, is_func=True), "", 640, -400, is_func=True),
            "",
            700,
            -440,
            is_func=True,
        ),
        "",
        760,
        -440,
        is_func=True,
    )
    snow_col_base = _lerp(mf, _const3(mf, 0.80, 0.86, 0.96, 560, -560, is_func=True), "", _const3(mf, 0.99, 1.00, 1.00, 560, -320, is_func=True), "", crust_grain, "", 820, -440, is_func=True)
    snow_col = _lerp(mf, snow_col_base, "", _const3(mf, 4.35, 4.55, 4.95, 740, -520, is_func=True), "", sw_sparkle, "", 920, -440, is_func=True)
    out_base_expr = _lerp(mf, sw_base, "", snow_col, "", snow_mask, "", 1020, -340, is_func=True)

    # Crisp ice-grain snow roughness (0.34..0.52) dropping sharply to 0.012 on sunlit micro-sparkle facets!
    snow_rough_base = _lerp(mf, _const(mf, 0.34, 600, -240, is_func=True), "", _const(mf, 0.52, 600, -180, is_func=True), "", s_macro, "G", 760, -210, is_func=True)
    snow_rough = _lerp(mf, snow_rough_base, "", _const(mf, 0.012, 760, -130, is_func=True), "", sw_sparkle, "", 880, -180, is_func=True)
    out_rough_expr = _lerp(mf, sw_rough, "", snow_rough, "", snow_mask, "", 1020, -140, is_func=True)

    # Snow normal: blend 62% underlying relief + strong crystalline micro-facet normal (0.82x) so snow crust & sun glints resolve crisply!
    in_n_xy = _mask(mf, sw_norm, "", r=True, g=True, x=780, y=80, is_func=True)
    snow_n_xy_sp = _add(
        mf,
        _mul(mf, in_n_xy, "", _const(mf, 0.62, 860, 120, is_func=True), "", 940, 80, is_func=True),
        "",
        _mul(mf, sp_n_xy, "", _const(mf, 0.82, 860, 220, is_func=True), "", 940, 180, is_func=True),
        "",
        1040,
        120,
        is_func=True,
    )
    snow_n_xy_plain = _mul(mf, in_n_xy, "", _const(mf, 0.56, 860, 20, is_func=True), "", 940, 20, is_func=True)
    sw_snow_n_xy = _node(mf, unreal.MaterialExpressionStaticSwitch, 1100, 100, is_func=True)
    MEL.connect_material_expressions(snow_n_xy_sp, "", sw_snow_n_xy, "True")
    MEL.connect_material_expressions(snow_n_xy_plain, "", sw_snow_n_xy, "False")
    MEL.connect_material_expressions(in_enable_sparkle, "", sw_snow_n_xy, "Value")
    snow_norm = _append(mf, sw_snow_n_xy, "", _const(mf, 1.0, 1120, 220, is_func=True), "", 1200, 140, is_func=True)
    out_norm_expr = _lerp(mf, sw_norm, "", snow_norm, "", snow_mask, "", 1300, 100, is_func=True)

    # Contracted Function Outputs
    out_base = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, -340, is_func=True)
    out_base.set_editor_property("output_name", "OutBaseColor")
    MEL.connect_material_expressions(out_base_expr, "", out_base, "")

    out_rough = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, -140, is_func=True)
    out_rough.set_editor_property("output_name", "OutRoughness")
    MEL.connect_material_expressions(out_rough_expr, "", out_rough, "")

    out_norm = _node(mf, unreal.MaterialExpressionFunctionOutput, 1420, 100, is_func=True)
    out_norm.set_editor_property("output_name", "OutNormal")
    MEL.connect_material_expressions(out_norm_expr, "", out_norm, "")

    MEL.update_material_function(mf)
    _save_asset(mf, MF_WEATHER_PATH)
    unreal.log(f"[ARCH-006] Built {MF_WEATHER_PATH} (reflective puddles, drying, Winter snow replacement & sunlit sparkle).")
    return mf


def _call_weather_fn(
    mat,
    mf: unreal.MaterialFunction,
    base_node,
    base_out: str,
    rough_node,
    rough_out: str,
    norm_node,
    norm_out: str,
    bias_node=None,
    macro_uv_node=None,
    snow_scale_node=None,
    wet_rough_min_node=None,
    puddle_mask_node=None,
    enable_puddles: bool = False,
    enable_sparkle: bool = True,
    x: int = 400,
    y: int = 0,
):
    fn = _node(mat, unreal.MaterialExpressionMaterialFunctionCall, x, y)
    fn.set_material_function(mf)
    MEL.connect_material_expressions(base_node, base_out, fn, "InBaseColor")
    MEL.connect_material_expressions(rough_node, rough_out, fn, "InRoughness")
    MEL.connect_material_expressions(norm_node, norm_out, fn, "InNormal")
    if bias_node is not None:
        MEL.connect_material_expressions(bias_node, "", fn, "InSnowBias")
    if macro_uv_node is not None:
        MEL.connect_material_expressions(macro_uv_node, "", fn, "InMacroUV")
    if snow_scale_node is not None:
        MEL.connect_material_expressions(snow_scale_node, "", fn, "InSnowCoverScale")
    if wet_rough_min_node is not None:
        MEL.connect_material_expressions(wet_rough_min_node, "", fn, "InWetRoughMin")
    if puddle_mask_node is not None:
        MEL.connect_material_expressions(puddle_mask_node, "", fn, "InPuddleMask")
    if enable_puddles:
        sb_true = _node(mat, unreal.MaterialExpressionStaticBool, x - 180, y + 200)
        sb_true.set_editor_property("value", True)
        MEL.connect_material_expressions(sb_true, "", fn, "InEnablePuddles")
    if not enable_sparkle:
        sb_false_sp = _node(mat, unreal.MaterialExpressionStaticBool, x - 180, y + 280)
        sb_false_sp.set_editor_property("value", False)
        MEL.connect_material_expressions(sb_false_sp, "", fn, "InEnableSparkle")
    return fn


# ---------------------------------------------------------------------------
# 4. M_MurimLandscape (ART-001 — 5 Biomes, Puddles, RVT & Split LandscapeGrassOutput)
# ---------------------------------------------------------------------------

def build_m_murim_landscape(
    mpc: unreal.MaterialParameterCollection,
    mf_weather: unreal.MaterialFunction,
    grass_types: Optional[Dict[str, object]] = None,
) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimLandscape", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    _set_usage(mat, "MATUSAGE_LANDSCAPE")

    mapping_scale = 9.0
    coords = _node(mat, unreal.MaterialExpressionLandscapeLayerCoords, -1480, 0)
    coords.set_editor_property("mapping_scale", mapping_scale)

    # Full-valley [0, 1] UV over 2520 m native Landscape (PS-evaluated; VertexInterpolator zeroes on FLandscapeVertexFactory!)
    valley_uv = _mul(mat, coords, "", _const(mat, mapping_scale / 2520.0, -1280, 620), "", -1120, 620)

    # Non-harmonic macro UV (~29.0 m tile) for dual-scale anti-tiling across Meadow, Bench & Rock (PS-evaluated; zero VertexInterpolator!)
    coords_macro = _mul(mat, coords, "", _const(mat, 0.31, -1120, -360), "", -920, -360)

    # World-space macro breakup noise sampled via /Game/Core/T_Weather_SnowBreakup_ORM (SharedWrap; zero VertexInterpolator!)
    macro_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.0085, -1180, -820), "", -1040, -820)
    snow_tex = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    s_macro = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-860, y=-820)
    MEL.connect_material_expressions(macro_uv, "", s_macro, "UVs")

    # Noise-modulated dual-scale anti-tiling blend across Meadow, Bench & Rock (P0-02: ZERO slope/bench stripes, <= 240 PS!)
    tile_blend = _sat(
        mat,
        _add(mat, _const(mat, 0.28, -700, -880), "", _mul(mat, s_macro, "R", _const(mat, 0.56, -700, -800), "", -580, -820), "", -440, -840),
        "",
        -320,
        -840,
    )

    zones = ["Meadow", "Bench", "Rock", "Woodland", "Streambed"]

    blend_base = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, -340)
    blend_rough = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, -40)
    blend_norm = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, 260)
    blend_ao = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -220, 560)

    def _make_layers():
        items = []
        for idx, z in enumerate(zones):
            li = unreal.LayerBlendInput()
            li.set_editor_property("layer_name", z)
            li.set_editor_property("blend_type", unreal.LandscapeLayerBlendType.LB_WEIGHT_BLEND)
            li.set_editor_property("preview_weight", 1.0 if idx == 0 else 0.0)
            items.append(li)
        return items

    blend_base.set_editor_property("layers", _make_layers())
    blend_rough.set_editor_property("layers", _make_layers())
    blend_norm.set_editor_property("layers", _make_layers())
    blend_ao.set_editor_property("layers", _make_layers())

    # Subtle linear seasonal tint on Meadow & Woodland (PS-evaluated uniform MPC lerp; zero VertexInterpolator!)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1100, -680)
    tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-920, y=-680)
    subtle_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -920, -600), "", tint_rgb, "", _const(mat, 0.24, -920, -520), "", -720, -620)

    for idx, z in enumerate(zones):
        y0 = -480 + idx * 340
        tex_d = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_D")
        tex_n = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_N")
        tex_o = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_ORM")

        sd = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-1040, y=y0)
        sn = _tex_sample(mat, tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-1040, y=y0 + 100)
        so = _tex_sample(mat, tex_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-1040, y=y0 + 200)
        MEL.connect_material_expressions(coords, "", sd, "UVs")
        MEL.connect_material_expressions(coords, "", sn, "UVs")
        MEL.connect_material_expressions(coords, "", so, "UVs")

        # Dual-scale anti-tiling + distant grass/rock micro-normal & matte rim-rock roughness (DEC-057 / VR2-P0-04 / VR2-P1-02!)
        if z in ("Meadow", "Bench", "Rock"):
            sd_macro = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-840, y=y0 - 40)
            MEL.connect_material_expressions(coords_macro, "", sd_macro, "UVs")
            albedo_src = _lerp(mat, sd, "RGB", sd_macro, "RGB", tile_blend, "", -700, y0)
            albedo_out = ""
            sn_macro = _tex_sample(mat, tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-840, y=y0 + 100)
            MEL.connect_material_expressions(coords_macro, "", sn_macro, "UVs")
            norm_src = _lerp(mat, sn, "RGB", sn_macro, "RGB", tile_blend, "", -700, y0 + 100)
            norm_out = ""
        else:
            albedo_src = sd
            albedo_out = "RGB"
            norm_src = sn
            norm_out = "RGB"

        MEL.connect_material_expressions(albedo_src, albedo_out, blend_base, f"Layer {z}")

        if z == "Rock":
            # Prevent bare smooth glossy/plastic clay on outer rim slopes (VR2-P1-02): enforce matte fractured limestone roughness
            rock_r_floor = _add(mat, _const(mat, 0.78, -840, y0 + 240), "", _mul(mat, s_macro, "B", _const(mat, 0.14, -840, y0 + 290), "", -740, y0 + 260), "", -640, y0 + 240)
            rough_layer = _max_node(mat, so, "G", rock_r_floor, "", -520, y0 + 200)
            MEL.connect_material_expressions(rough_layer, "", blend_rough, f"Layer {z}")
        else:
            MEL.connect_material_expressions(so, "G", blend_rough, f"Layer {z}")
        MEL.connect_material_expressions(norm_src, norm_out, blend_norm, f"Layer {z}")
        MEL.connect_material_expressions(so, "R", blend_ao, f"Layer {z}")

    # World-space macro albedo variation + moderate wet Streambed shoreline darkening (combined scalar multiply -> <= 240 PS!)
    macro_lum = _add(mat, _const(mat, 0.85, 80, -820), "", _mul(mat, s_macro, "G", _const(mat, 0.30, 80, -740), "", 160, -780), "", 240, -780)
    ls_stream = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 60, -480)
    ls_stream.set_editor_property("parameter_name", "Streambed")
    wet_bank_band = _sat(mat, _mul(mat, ls_stream, "", _const(mat, 2.0, 140, -440), "", 220, -480), "", 300, -480)
    damp_scale = _lerp(mat, _const(mat, 1.0, 160, -420), "", _const(mat, 0.78, 160, -360), "", wet_bank_band, "", 320, -380)
    ls_meadow = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 340, 440)
    ls_meadow.set_editor_property("parameter_name", "Meadow")
    ls_wood = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 340, 560)
    ls_wood.set_editor_property("parameter_name", "Woodland")
    ls_tinted_w = _sat(mat, _add(mat, ls_meadow, "", ls_wood, "", 220, -640), "", 300, -640)
    land_season_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, 220, -700), "", subtle_tint, "", ls_tinted_w, "", 360, -660)

    # Stateless MPC-invariant RVT surface albedo (rvt_damp_base) vs live seasonal-tinted direct albedo (damp_base)
    rvt_damp_base = _mul(mat, blend_base, "", _mul(mat, macro_lum, "", damp_scale, "", 340, -560), "", 420, -340)
    damp_base = _mul(mat, rvt_damp_base, "", land_season_tint, "", 480, -400)
    damp_rough = _lerp(mat, blend_rough, "", _const(mat, 0.34, 240, -140), "", wet_bank_band, "", 340, -100)

    # Authoritative valley puddle catchment mask (T_HomeValley_Mask_Puddle — Linear Grayscale)
    tex_puddle_mask = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Puddle")
    s_valley_puddle = _tex_sample(mat, tex_puddle_mask, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=180, y=220)
    MEL.connect_material_expressions(valley_uv, "", s_valley_puddle, "UVs")
    puddle_mask_r = _mask(mat, s_valley_puddle, "RGB", r=True, x=340, y=220)

    # Weather macro UV (PS-evaluated; zero VertexInterpolator on FLandscapeVertexFactory!)
    weather_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.048, -460, -560), "", -260, -560)
    wf = _call_weather_fn(
        mat,
        mf_weather,
        damp_base,
        "",
        damp_rough,
        "",
        blend_norm,
        "",
        bias_node=None,
        macro_uv_node=weather_uv,
        wet_rough_min_node=_const(mat, 0.34, 340, -240),
        puddle_mask_node=puddle_mask_r,
        enable_puddles=True,
        x=480,
        y=-80,
    )

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(blend_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(_const(mat, 0.0, 480, 260), "", unreal.MaterialProperty.MP_METALLIC)

    # Runtime Virtual Texture Output: strictly stateless pre-weather terrain properties so cached RVT pages
    # NEVER retain stale Winter SnowCover, Wetness, PuddleFill, or seasonal tint across weather/clock transitions!
    if hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureOutput"):
        rvt_out = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureOutput, 780, -120)
        wpos_land = _node(mat, unreal.MaterialExpressionWorldPosition, 540, 340)
        wpos_land_z = _mask(mat, wpos_land, "", b=True, x=660, y=340)
        MEL.connect_material_expressions(rvt_damp_base, "", rvt_out, "BaseColor")
        MEL.connect_material_expressions(damp_rough, "", rvt_out, "Roughness")
        MEL.connect_material_expressions(blend_norm, "", rvt_out, "Normal")
        MEL.connect_material_expressions(wpos_land_z, "", rvt_out, "WorldHeight")

    # DEC-056 Split LandscapeGrassOutput (single source of truth for meadow, clearing turf & woodland grass)
    if grass_types and hasattr(unreal, "MaterialExpressionLandscapeGrassOutput") and hasattr(unreal, "GrassInput"):
        grass_out = _node(mat, unreal.MaterialExpressionLandscapeGrassOutput, 860, 420)
        grass_inputs = []
        for pin_name, lgt_key in (
            ("MeadowGrass", "LGT_MeadowGrass"),
            ("ClearingTurf", "LGT_ClearingTurf"),
            ("WoodlandUnderstory", "LGT_WoodlandUnderstory"),
        ):
            lgt_asset = grass_types.get(lgt_key)
            if lgt_asset is not None:
                gi = unreal.GrassInput()
                gi.set_editor_property("name", pin_name)
                gi.set_editor_property("grass_type", lgt_asset)
                grass_inputs.append(gi)
        if grass_inputs:
            grass_out.set_editor_property("grass_types", grass_inputs)
            ls_bench = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 340, 620)
            ls_bench.set_editor_property("parameter_name", "Bench")

            tex_clearing = _load_tex("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf")
            s_clearing = _tex_sample(mat, tex_clearing, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE, clamp=True, x=220, y=680)
            MEL.connect_material_expressions(valley_uv, "", s_clearing, "UVs")
            clearing_w = _mask(mat, s_clearing, "RGB", r=True, x=380, y=680)
            not_clearing = _one_minus(mat, clearing_w, "", 500, 680)

            # Set back grass cleanly from steep carved stream banks so blades never overhang water (VR2-P0-03 / PT-20-debris-rain!)
            vnorm_land = _node(mat, unreal.MaterialExpressionVertexNormalWS, 220, 340)
            bank_slope_ok = _sat(
                mat,
                _mul(mat, _sub(mat, _mask(mat, vnorm_land, "", b=True, x=340, y=340), "", _const(mat, 0.85, 340, 390), "", 420, 340), "", _const(mat, 12.0, 420, 390), "", 500, 340),
                "",
                560,
                340,
            )
            stream_setback = _one_minus(mat, _sat(mat, _mul(mat, ls_stream, "", _const(mat, 4.2, 360, 400), "", 440, 400), "", 500, 400), "", 560, 400)
            dry_mask = _mul(mat, stream_setback, "", bank_slope_ok, "", 620, 380)
            meadow_dry = _mul(mat, ls_meadow, "", dry_mask, "", 680, 440)
            wood_dry = _mul(mat, ls_wood, "", dry_mask, "", 680, 560)
            bench_turf = _mul(mat, _mul(mat, ls_bench, "", dry_mask, "", 680, 620), "", _const(mat, 0.62, 680, 670), "", 740, 620)
            clearing_total = _sat(mat, _add(mat, _mul(mat, meadow_dry, "", clearing_w, "", 740, 500), "", bench_turf, "", 800, 520), "", 840, 500)

            MEL.connect_material_expressions(_mul(mat, meadow_dry, "", not_clearing, "", 780, 420), "", grass_out, "MeadowGrass")
            MEL.connect_material_expressions(clearing_total, "", grass_out, "ClearingTurf")
            MEL.connect_material_expressions(_mul(mat, wood_dry, "", not_clearing, "", 780, 580), "", grass_out, "WoodlandUnderstory")

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimLandscape")
    _log_material_stats(mat, "/Game/Core/M_MurimLandscape", max_ps=240, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 5. M_MurimWater (ART-002 — MSM_SingleLayerWater <= 220 instr., FlowMap, Foam, Night Specular)
# ---------------------------------------------------------------------------

def build_m_murim_water(
    mpc: unreal.MaterialParameterCollection,
    rvt_height: Optional[unreal.RuntimeVirtualTexture] = None,
) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimWater", unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("tangent_space_normal", False)

    world_flow_scale = _scalar_param(mat, "WorldFlowScale", 0.00115, -1350, -380)
    world_ripple_scale = _scalar_param(mat, "WorldRippleScale", 0.00247, -1350, -300)
    world_flow_speed = _scalar_param(mat, "WorldFlowSpeed", 0.16, -1350, -220)
    foam_strength = _scalar_param(mat, "ShoreFoamStrength", 1.00, -1350, 120)
    # DEC-055 Family 1 Option A / DEC-057 (VR2-P0-03): Exact UE5 SingleLayerWater cm^-1 coefficients!
    # Low shallow absorption reveals < 1.0 m submerged cobbles with crystal clarity before deepening into luminous Jiangnan jade-teal!
    water_scatter = _vector_param(mat, "WaterScattering", (0.0028, 0.0155, 0.0138, 1.0), -800, 740)
    water_absorb = _vector_param(mat, "WaterAbsorption", (0.0046, 0.00072, 0.00102, 1.0), -800, 880)

    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1350, -100)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -1350, 20)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1350, 220)
    mpc_moon = _mpc_param(mat, mpc, "MoonDirection", -1350, 320)
    mpc_sun_w = _mpc_param(mat, mpc, "SunDirection", -1350, 380)

    # Pure pixel-shader WorldPosition.XY UVs across stream & pool (zero UV0/VertexInterpolator/VertexColor confluence seams!)
    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1350, 440)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1160, y=440)
    wpos_z = _mask(mat, wpos, "", b=True, x=-1160, y=500)

    # Required world-aligned Catmull-Rom spline T_Water_FlowMap (relocated from Staging/Terrain/T_Water_FlowMap.png)
    scroll_dist = _mul(mat, mpc_wind_time, "", world_flow_speed, "", -1080, -200)
    flowmap_tex = _load_tex("/Game/Environment/Assets/Water/T_Water_FlowMap")
    fm_uv = _mul(
        mat,
        _add(mat, wpos_xy, "", _const2(mat, 126000.0, 126000.0, -1180, -480), "", -1060, -480),
        "",
        _const(mat, 1.0 / 252000.0, -1060, -420),
        "",
        -940,
        -460,
    )
    s_fm = _tex_sample(mat, flowmap_tex, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, clamp=True, x=-720, y=-500)
    MEL.connect_material_expressions(fm_uv, "", s_fm, "UVs")
    fm_rg = _sub(
        mat,
        _mul(mat, _mask(mat, s_fm, "RGB", r=True, g=True, x=-560, y=-520), "", _const(mat, 2.0, -560, -460), "", -460, -500),
        "",
        _const2(mat, 1.0, 1.0, -460, -440),
        "",
        -360,
        -500,
    )
    fm_spd = _add(mat, _const(mat, 0.35, -560, -400), "", _mul(mat, s_fm, "B", _const(mat, 0.85, -560, -340), "", -460, -380), "", -360, -400)
    flow_dir_vec = _mul(mat, fm_rg, "", fm_spd, "", -240, -460)
    flow_scroll = _mul(mat, flow_dir_vec, "", _mul(mat, scroll_dist, "", _const(mat, -1.0, -960, -260), "", -840, -260), "", -680, -300)
    flow_uv = _add(mat, _mul(mat, wpos_xy, "", world_flow_scale, "", -920, -360), "", flow_scroll, "", -620, -320)

    # Secondary cross-ripple: non-harmonic scale + 36.87-deg rotated WorldPosition.XY (eliminates 90-deg grid beating!)
    wpos_x = _mask(mat, wpos_xy, "", r=True, x=-1120, y=-40)
    wpos_y = _mask(mat, wpos_xy, "", g=True, x=-1120, y=10)
    det_rx = _sub(
        mat,
        _mul(mat, wpos_x, "", _const(mat, 0.8, -1020, -80), "", -940, -80),
        "",
        _mul(mat, wpos_y, "", _const(mat, 0.6, -1020, -30), "", -940, -30),
        "",
        -840,
        -60,
    )
    det_ry = _add(
        mat,
        _mul(mat, wpos_x, "", _const(mat, 0.6, -1020, 20), "", -940, 20),
        "",
        _mul(mat, wpos_y, "", _const(mat, 0.8, -1020, 70), "", -940, 70),
        "",
        -840,
        40,
    )
    wpos_rot37 = _append(mat, det_rx, "", det_ry, "", -760, -20)
    rip_scroll = _mul(mat, _const2(mat, -0.11, 0.09, -920, -120), "", mpc_wind_time, "", -780, -120)
    detail_uv = _add(mat, _mul(mat, wpos_rot37, "", world_ripple_scale, "", -680, -20), "", rip_scroll, "", -580, -100)

    tex_flow_n = _load_tex("/Game/Environment/Assets/Water/T_Water_Flow_N")
    tex_ripple_n = _load_tex("/Game/Environment/Assets/Water/T_Water_RippleDetail_N")
    tex_vfx_rip_n = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")
    tex_frost_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_D")
    tex_frost_orm = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM")
    tex_foam_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BoulderFoam_D")

    s_flow_n = _tex_param(mat, "WaterFlowNormal", tex_flow_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-420, y=-320)
    MEL.connect_material_expressions(flow_uv, "", s_flow_n, "UVs")

    s_detail_n = _tex_param(mat, "WaterRippleNormal", tex_ripple_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-420, y=-120)
    MEL.connect_material_expressions(detail_uv, "", s_detail_n, "UVs")

    flow_n_xy = _mul(mat, _mask(mat, s_flow_n, "RGB", r=True, g=True, x=-240, y=-320), "", _const(mat, 0.40, -240, -250), "", -100, -320)
    det_nx = _mask(mat, s_detail_n, "RGB", r=True, x=-240, y=-140)
    det_ny = _mask(mat, s_detail_n, "RGB", g=True, x=-240, y=-80)
    det_rot_nx = _add(
        mat,
        _mul(mat, det_nx, "", _const(mat, 0.8, -160, -160), "", -80, -150),
        "",
        _mul(mat, det_ny, "", _const(mat, 0.6, -160, -110), "", -80, -100),
        "",
        -10,
        -135,
    )
    det_rot_ny = _sub(
        mat,
        _mul(mat, det_ny, "", _const(mat, 0.8, -160, -60), "", -80, -60),
        "",
        _mul(mat, det_nx, "", _const(mat, 0.6, -160, -10), "", -80, -10),
        "",
        -10,
        -45,
    )
    det_rot_xy = _append(mat, det_rot_nx, "", det_rot_ny, "", 60, -110)
    detail_n_xy = _mul(mat, det_rot_xy, "", _const(mat, 0.30, 60, -40), "", 140, -120)
    base_water_xy = _add(mat, flow_n_xy, "", detail_n_xy, "", 220, -220)

    # Stochastic world-space noise via /Game/Core/T_Weather_SnowBreakup_ORM (SharedWrap, 0 extra samplers)
    tex_rain_noise = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    rain_noise_uv = _mul(mat, wpos_xy, "", _const(mat, 0.00075, -1080, 480), "", -940, 480)
    s_rain_noise = _tex_sample(mat, tex_rain_noise, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-680, y=480)
    MEL.connect_material_expressions(rain_noise_uv, "", s_rain_noise, "UVs")
    rain_warp_rg = _mul(mat, _sub(mat, _mask(mat, s_rain_noise, "RGB", r=True, g=True, x=-520, y=440), "", _const2(mat, 0.5, 0.5, -520, 500), "", -380, 460), "", _const(mat, 0.65, -380, 520), "", -260, 460)
    rain_mask_a = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "R", _const(mat, 0.38, -520, 560), "", -380, 560), "", _const(mat, 3.0, -380, 620), "", -260, 560), "", -140, 560)
    rain_mask_b = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "G", _const(mat, 0.38, -520, 660), "", -380, 660), "", _const(mat, 3.0, -380, 720), "", -260, 660), "", -140, 660)
    rain_mask_c = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "B", _const(mat, 0.38, -520, 760), "", -380, 760), "", _const(mat, 3.0, -380, 820), "", -260, 760), "", -140, 760)

    # 3 prime-scaled staggered T_VFX_WaterRipple_N layers with per-cell stochastic phase jitter (ZERO tiled fingerprint lockstep!)
    def _rain_ripple_layer(scale_uv: float, speed_mul: float, phase_offset: float, uv_offset: Tuple[float, float], y_base: int, stoch_mask, noise_ch: str, rot_cs: Optional[Tuple[float, float]] = None):
        t_raw = _add(
            mat,
            _add(
                mat,
                _mul(mat, mpc_wind_time, "", _const(mat, speed_mul, -1080, y_base), "", -940, y_base),
                "",
                _const(mat, phase_offset, -940, y_base + 50),
                "",
                -800,
                y_base,
            ),
            "",
            _mul(mat, s_rain_noise, noise_ch, _const(mat, 1.7, -860, y_base + 70), "", -740, y_base + 50),
            "",
            -710,
            y_base,
        )
        phase = _frac(mat, t_raw, "", -620, y_base)
        env_vs = _node(mat, unreal.MaterialExpressionSine, -520, y_base)
        MEL.connect_material_expressions(_mul(mat, phase, "", _const(mat, 0.5, -620, y_base + 50), "", -580, y_base), "", env_vs, "")
        env = _sat(mat, env_vs, "", -380, y_base)

        if rot_cs is not None:
            c_val, s_val = rot_cs
            wx_c = _mask(mat, wpos_xy, "", r=True, x=-1040, y=y_base + 90)
            wy_c = _mask(mat, wpos_xy, "", g=True, x=-1040, y=y_base + 140)
            rx = _sub(mat, _mul(mat, wx_c, "", _const(mat, c_val, -960, y_base + 80), "", -880, y_base + 80), "", _mul(mat, wy_c, "", _const(mat, s_val, -960, y_base + 120), "", -880, y_base + 120), "", -780, y_base + 95)
            ry = _add(mat, _mul(mat, wx_c, "", _const(mat, s_val, -960, y_base + 160), "", -880, y_base + 160), "", _mul(mat, wy_c, "", _const(mat, c_val, -960, y_base + 200), "", -880, y_base + 200), "", -780, y_base + 175)
            base_xy = _append(mat, rx, "", ry, "", -700, y_base + 130)
        else:
            base_xy = wpos_xy

        grid_uv = _add(
            mat,
            _mul(mat, base_xy, "", _const(mat, scale_uv, -940, y_base + 110), "", -800, y_base + 110),
            "",
            _const2(mat, uv_offset[0], uv_offset[1], -800, y_base + 160),
            "",
            -660,
            y_base + 120,
        )
        warped_uv = _add(mat, grid_uv, "", rain_warp_rg, "", -490, y_base + 120)
        cell_uv = _frac(mat, warped_uv, "", -400, y_base + 120)
        centered = _sub(mat, cell_uv, "", _const2(mat, 0.5, 0.5, -400, y_base + 180), "", -280, y_base + 130)
        inv_scale = _sub(mat, _const(mat, 1.60, -360, y_base + 220), "", _mul(mat, phase, "", _const(mat, 0.78, -360, y_base + 280), "", -220, y_base + 260), "", -100, y_base + 220)
        rip_uv = _add(mat, _mul(mat, centered, "", inv_scale, "", 80, y_base + 140), "", _const2(mat, 0.5, 0.5, 80, y_base + 210), "", 160, y_base + 140)
        s_rip = _tex_sample(mat, tex_vfx_rip_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=260, y=y_base + 120)
        MEL.connect_material_expressions(rip_uv, "", s_rip, "UVs")
        rip_xy = _mask(mat, s_rip, "RGB", r=True, g=True, x=400, y=y_base + 120)
        return _mul(mat, rip_xy, "", _mul(mat, env, "", stoch_mask, "", 480, y_base + 60), "", 580, y_base + 100)

    rip_xy_a = _rain_ripple_layer(0.0039, 1.13, 0.00, (0.00, 0.00), 40, rain_mask_a, "R", rot_cs=None)
    rip_xy_b = _rain_ripple_layer(0.0067, 1.49, 0.41, (0.43, 0.29), 340, rain_mask_b, "G", rot_cs=(0.8, 0.6))
    rain_sat = _sat(mat, mpc_rain, "", 540, 260)
    rain_sum = _add(mat, rip_xy_a, "", rip_xy_b, "", 780, 220)
    rain_rip_xy = _mul(mat, rain_sum, "", _mul(mat, rain_sat, "", _const(mat, 1.05, 580, 320), "", 700, 300), "", 880, 200)

    base_wn_damp = _lerp(mat, _const(mat, 1.0, 260, -300), "", _const(mat, 0.62, 260, -240), "", rain_sat, "", 360, -280)
    combined_wave_xy = _add(mat, _mul(mat, base_water_xy, "", base_wn_damp, "", 460, -200), "", rain_rip_xy, "", 960, -140)

    rain_rip_len = _node(mat, unreal.MaterialExpressionLength, 960, 260)
    MEL.connect_material_expressions(rain_rip_xy, "", rain_rip_len, "")
    rip_crest = _sat(mat, _mul(mat, rain_rip_len, "", _const(mat, 0.22, 960, 340), "", 1080, 280), "", 1200, 280)

    # Pure world-space depth metric (SceneDepthWithoutWater - PixelDepth) + continuous VertexColor.R channel mask
    # (Both SM_StreamRibbon_01 and SM_NaturalPool_01 keep VertexColor.R == 1.0 across open mouths & 0.0 at dry banks!)
    scene_d = _node(mat, unreal.MaterialExpressionSceneDepthWithoutWater, -1100, 1080)
    pixel_d = _node(mat, unreal.MaterialExpressionPixelDepth, -1100, 1160)
    water_depth_cm = _sub(mat, scene_d, "", pixel_d, "", -940, 1120)
    depth_norm = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 135.0, -940, 1200), "", -820, 1140), "", -700, 1140)
    shore_metric = depth_norm
    shore_t = _sat(mat, _mul(mat, shore_metric, "", _const(mat, 3.2, -460, 1100), "", -340, 1060), "", -220, 1060)

    vcol_w = _node(mat, unreal.MaterialExpressionVertexColor, -1100, 1460)
    # Interior channel mask: strictly 0.0 along smooth banks (R <= 0.30), 1.0 across mid-stream channel & open pool mouths!
    interior_channel = _sat(mat, _mul(mat, _sub(mat, vcol_w, "R", _const(mat, 0.30, -940, 1500), "", -820, 1460), "", _const(mat, 4.5, -820, 1520), "", -700, 1460), "", -580, 1460)

    # Winter Bank Frost along shoreline (WorldPosition.XY UVs; center channel & open pool mouths stay crisp dark open water)
    frost_uv = _mul(mat, wpos_xy, "", _const(mat, 0.0028, -940, 900), "", -760, 900)
    s_frost_d = _tex_param(mat, "BankFrostAlbedo", tex_frost_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-560, y=880)
    MEL.connect_material_expressions(frost_uv, "", s_frost_d, "UVs")
    s_frost_orm = _tex_param(mat, "BankFrostORM", tex_frost_orm, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-560, y=1260)
    MEL.connect_material_expressions(frost_uv, "", s_frost_orm, "UVs")

    frost_edge_noise = _mul(mat, _sub(mat, s_frost_d, "A", _const(mat, 0.35, -340, 980), "", -220, 980), "", _const(mat, 0.28, -220, 1040), "", -100, 980)
    bank_zone_raw = _add(mat, _sub(mat, _const(mat, 0.46, -340, 900), "", shore_metric, "", -200, 900), "", frost_edge_noise, "", 40, 940)
    bank_zone = _sat(mat, _mul(mat, bank_zone_raw, "", _const(mat, 6.5, 60, 1000), "", 180, 940), "", 300, 940)
    frost_sat = _sat(mat, mpc_frost, "", 160, 1100)
    frost_mask = _sat(mat, _mul(mat, bank_zone, "", _sat(mat, _mul(mat, mpc_frost, "", _const(mat, 1.45, 180, 1040), "", 300, 1020), "", 400, 1020), "", 500, 960), "", 620, 960)

    # Ultra-clean dark surface BaseColor on open clear water so SingleLayerWater volume shows crystal submerged cobbles!
    day_water_base = _const3(mat, 0.002, 0.009, 0.009, 420, -480)
    winter_open_base = _const3(mat, 0.002, 0.006, 0.012, 420, -400)
    open_water_base_raw = _lerp(mat, day_water_base, "", winter_open_base, "", frost_sat, "", 600, -440)
    open_water_base_rain = _add(
        mat,
        open_water_base_raw,
        "",
        _mul(mat, _const3(mat, 0.05, 0.07, 0.09, 600, -340), "", _mul(mat, rip_crest, "", _one_minus(mat, frost_mask, "", 740, 340), "", 840, 300), "", 740, -320),
        "",
        780,
        -420,
    )

    # DEC-057 (VR2-P0-03): Dual-scale rotated flow-warped BoulderFoam + RVT_HomeValley_Height streambed comparison!
    # Eliminates 100% of straight riverbank GDF canal-wall strips & checkerboard tiling while wrapping mid-stream
    # boulders in guaranteed 360-deg sub-pixel + GDF frothy whitewater collars!
    foam_uv_a = _add(mat, _mul(mat, wpos_xy, "", _const(mat, 0.0044, -560, 1360), "", -440, 1360), "", _mul(mat, flow_scroll, "", _const(mat, 1.45, -340, 1420), "", -220, 1400), "", -100, 1380)
    foam_uv_b = _add(mat, _mul(mat, wpos_rot37, "", _const(mat, 0.0021, -560, 1440), "", -440, 1440), "", _mul(mat, flow_scroll, "", _const(mat, 0.85, -340, 1490), "", -220, 1470), "", -100, 1450)
    s_foam_d = _tex_param(mat, "BoulderFoamAlbedo", tex_foam_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=40, y=1380)
    MEL.connect_material_expressions(foam_uv_a, "", s_foam_d, "UVs")
    s_foam_b = _tex_sample(mat, tex_foam_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=40, y=1460)
    MEL.connect_material_expressions(foam_uv_b, "", s_foam_b, "UVs")

    cam_v_w = _node(mat, unreal.MaterialExpressionCameraVectorWS, -960, 1620)
    cam_pos_w = _node(mat, unreal.MaterialExpressionCameraPositionWS, -1160, 1680)
    ray_from_cam = _sub(mat, wpos, "", cam_pos_w, "", -1020, 1680)
    safe_pix_d = _max_node(mat, pixel_d, "", _const(mat, 1.0, -1020, 1740), "", -900, 1740)
    depth_ratio = _div(mat, water_depth_cm, "", safe_pix_d, "", -780, 1710)
    hit_wpos = _add(mat, wpos, "", _mul(mat, ray_from_cam, "", depth_ratio, "", -660, 1680), "", -540, 1680)
    hit_z = _mask(mat, hit_wpos, "", b=True, x=-420, y=1660)
    submerged_z_cm = _max_node(mat, _sub(mat, wpos_z, "", hit_z, "", -300, 1620), "", _const(mat, 0.0, -300, 1670), "", -180, 1620)

    if rvt_height is not None and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample"):
        s_rvt_hw = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, -420, 1760)
        s_rvt_hw.set_editor_property("virtual_texture", rvt_height)
        _connect_rvt_input(hit_wpos, "", s_rvt_hw, "world")
        if hasattr(unreal, "RuntimeVirtualTextureMipValueMode"):
            s_rvt_hw.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            _connect_rvt_input(_const(mat, 0.0, -540, 1800), "", s_rvt_hw, "mip")
        # Valid HomeValley terrain height is strictly >= +150 cm (unpopulated RVT decodes to -5000 cm or 0 cm!)
        rvt_h_valid = _sat(
            mat,
            _mul(mat, _sub(mat, s_rvt_hw, "WorldHeight", _const(mat, 80.0, -280, 1890), "", -180, 1840), "", _const(mat, 0.05, -180, 1890), "", -80, 1840),
            "",
            0,
            1840,
        )
        obs_h_cm = _mul(mat, _sub(mat, hit_z, "", s_rvt_hw, "WorldHeight", -260, 1720), "", rvt_h_valid, "", -140, 1720)
        bed_depth_cm = _max_node(mat, _sub(mat, wpos_z, "", s_rvt_hw, "WorldHeight", -260, 1780), "", _const(mat, 0.0, -260, 1820), "", -140, 1780)
    else:
        obs_h_cm = _const(mat, 0.0, -140, 1720)
        bed_depth_cm = _const(mat, 120.0, -140, 1780)

    # Exact ray-hit obstacle height above ALandscape streambed at HitPos.XY:
    #   0.0 cm on ALL riverbanks (any slope) & bare streambed, <= 43 cm on cobbles & aquatic rushes, 60..320 cm on mid-stream boulders!
    #   Fades cleanly over 165-215 m camera distance so steep 350-500 m upper-gorge cascades never show RVT texel step-bars!
    bed_min_ok = _sat(mat, _mul(mat, _sub(mat, bed_depth_cm, "", _const(mat, 38.0, -60, 1780), "", 40, 1780), "", _const(mat, 1.0 / 18.0, 40, 1830), "", 140, 1780), "", 200, 1780)
    bed_max_ok = _one_minus(mat, _sat(mat, _mul(mat, _sub(mat, bed_depth_cm, "", _const(mat, 285.0, -60, 1880), "", 40, 1880), "", _const(mat, 1.0 / 45.0, 40, 1920), "", 140, 1880), "", 200, 1880), "", 240, 1840)
    foam_dist_keep = _one_minus(
        mat,
        _sat(mat, _mul(mat, _sub(mat, pixel_d, "", _const(mat, 16500.0, -60, 1940), "", 40, 1940), "", _const(mat, 1.0 / 5000.0, 40, 1980), "", 140, 1940), "", 200, 1940),
        "",
        250,
        1910,
    )
    in_channel_bed = _mul(mat, _mul(mat, bed_min_ok, "", bed_max_ok, "", 260, 1790), "", foam_dist_keep, "", 300, 1830)
    obs_min_ok = _sat(mat, _mul(mat, _sub(mat, obs_h_cm, "", _const(mat, 58.0, -40, 1700), "", 40, 1700), "", _const(mat, 1.0 / 20.0, 40, 1740), "", 120, 1700), "", 180, 1700)
    obs_max_ok = _one_minus(mat, _sat(mat, _mul(mat, _sub(mat, obs_h_cm, "", _const(mat, 310.0, -40, 1650), "", 40, 1650), "", _const(mat, 1.0 / 50.0, 40, 1680), "", 120, 1650), "", 180, 1650), "", 230, 1670)
    is_boulder_flank = _mul(
        mat,
        _mul(mat, obs_min_ok, "", obs_max_ok, "", 240, 1690),
        "",
        in_channel_bed,
        "",
        320,
        1720,
    )
    flank_collar = _mul(
        mat,
        is_boulder_flank,
        "",
        _one_minus(mat, _sat(mat, _mul(mat, submerged_z_cm, "", _const(mat, 1.0 / 82.0, -60, 1600), "", 40, 1600), "", 120, 1600), "", 200, 1600),
        "",
        300,
        1640,
    )
    inner_foam_ring = _mul(
        mat,
        is_boulder_flank,
        "",
        _mul(mat, _one_minus(mat, _sat(mat, _mul(mat, submerged_z_cm, "", _const(mat, 1.0 / 22.0, 120, 1840), "", 200, 1840), "", 270, 1840), "", 340, 1840), "", _const(mat, 0.88, 340, 1890), "", 420, 1840),
        "",
        480,
        1780,
    )
    foam_breakup = _add(mat, _const(mat, 0.58, 120, 1540), "", _mul(mat, s_rain_noise, "R", _const(mat, 0.65, 120, 1590), "", 220, 1560), "", 300, 1540)
    boulder_collar = _mul(mat, _mul(mat, flank_collar, "", interior_channel, "", 360, 1580), "", foam_breakup, "", 440, 1580)

    foam_dual_a = _mul(mat, _add(mat, s_foam_d, "A", s_foam_b, "A", 180, 1420), "", _const(mat, 1.35, 180, 1470), "", 280, 1420)
    foam_tex_mask = _sat(mat, foam_dual_a, "", 380, 1420)
    foam_lacy = _max_node(mat, _mul(mat, boulder_collar, "", foam_tex_mask, "", 500, 1500), "", _mul(mat, inner_foam_ring, "", interior_channel, "", 500, 1740), "", 580, 1540)
    foam_mask = _sat(
        mat,
        _mul(
            mat,
            foam_lacy,
            "",
            _mul(mat, foam_strength, "", _one_minus(mat, frost_mask, "", 560, 1620), "", 660, 1580),
            "",
            760,
            1520,
        ),
        "",
        860,
        1520,
    )

    foam_col = _mul(mat, s_foam_d, "RGB", _const3(mat, 1.04, 1.07, 1.10, 740, -560), "", 840, -520)
    open_water_base = _lerp(mat, open_water_base_rain, "", foam_col, "", foam_mask, "", 920, -440)

    frost_ice_tint = _lerp(mat, _const3(mat, 0.90, 0.94, 0.99, 420, -240), "", _const3(mat, 0.97, 0.99, 1.00, 420, -170), "", s_frost_d, "A", 560, -220)
    frost_tex_mod = _lerp(mat, _const3(mat, 0.92, 0.95, 0.98, 420, -90), "", s_frost_d, "RGB", _const(mat, 0.35, 420, -20), "", 560, -80)
    frost_bright = _mul(mat, frost_ice_tint, "", frost_tex_mod, "", 700, -180)

    final_base = _lerp(mat, open_water_base, "", frost_bright, "", frost_mask, "", 1020, -380)

    # Cohesive Night moonlight reflection path (broadened 0.076 roughness + calmed Night wave normal -> ZERO salt-and-pepper stipple!)
    moon_up = _sat(mat, _mul(mat, _mask(mat, mpc_moon, "", b=True, x=-1120, y=320), "", _const(mat, 4.0, -980, 320), "", -860, 320), "", -740, 320)
    sun_up_w = _sat(mat, _mul(mat, _mask(mat, mpc_sun_w, "", b=True, x=-1120, y=380), "", _const(mat, 3.0, -980, 380), "", -860, 380), "", -740, 380)
    water_dist_fade = _sat(mat, _mul(mat, _sub(mat, pixel_d, "", _const(mat, 9000.0, 260, 420), "", 340, 420), "", _const(mat, 1.0 / 14000.0, 340, 470), "", 420, 420), "", 480, 420)
    day_rough_dist = _lerp(mat, _const(mat, 0.032, 360, 500), "", _const(mat, 0.095, 360, 550), "", water_dist_fade, "", 480, 520)
    base_rough_center = _lerp(mat, day_rough_dist, "", _const(mat, 0.076, 480, 580), "", moon_up, "", 600, 460)
    water_rough_raw = _lerp(mat, base_rough_center, "", _const(mat, 0.085, 580, 520), "", _one_minus(mat, shore_t, "", 420, 520), "", 700, 480)
    water_rough = _lerp(mat, water_rough_raw, "", _const(mat, 0.52, 700, 560), "", foam_mask, "", 820, 480)
    final_rough = _lerp(mat, water_rough, "", s_frost_orm, "G", frost_mask, "", 940, 480)

    day_spec_dist = _lerp(mat, _const(mat, 0.44, 360, 640), "", _const(mat, 0.22, 360, 700), "", water_dist_fade, "", 480, 660)
    day_night_spec = _lerp(mat, day_spec_dist, "", _const(mat, 0.94, 480, 720), "", moon_up, "", 600, 660)
    shore_spec = _lerp(mat, _const(mat, 0.36, 600, 580), "", day_night_spec, "", shore_t, "", 740, 620)
    final_spec = _lerp(mat, shore_spec, "", _const(mat, 0.40, 740, 700), "", frost_mask, "", 920, 620)

    shore_wave_amp = _lerp(mat, _const(mat, 0.20, 1020, -40), "", _const(mat, 1.0, 1020, 20), "", shore_t, "", 1120, -20)
    frost_wave_damp = _one_minus(mat, _mul(mat, frost_mask, "", _const(mat, 0.82, 1020, 100), "", 1120, 100), "", 1220, 80)
    night_wave_calm = _lerp(mat, _const(mat, 1.0, 1020, 160), "", _const(mat, 0.42, 1020, 210), "", moon_up, "", 1140, 170)
    wave_amp = _mul(mat, _mul(mat, shore_wave_amp, "", frost_wave_damp, "", 1260, 20), "", night_wave_calm, "", 1340, 60)
    wave_pert_xy = _mul(mat, combined_wave_xy, "", wave_amp, "", 1240, -120)
    final_norm = _norm(mat, _append(mat, wave_pert_xy, "", _const(mat, 1.0, 1240, -40), "", 1340, -100), "", 1480, -120)

    # Smooth silvery Night moonlight water-path sheen + subtle sunlit whitewater foam scatter
    moon_xyz = _mask(mat, mpc_moon, "", r=True, g=True, b=True, x=980, y=-300)
    moon_half = _norm(mat, _add(mat, cam_v_w, "", moon_xyz, "", 1100, -300), "", 1200, -300)
    m_ndh = _sat(mat, _dot(mat, final_norm, "", moon_half, "", 1300, -260), "", 1380, -260)
    m_p2 = _mul(mat, m_ndh, "", m_ndh, "", 1440, -260)
    m_p4 = _mul(mat, m_p2, "", m_p2, "", 1500, -260)
    m_p8 = _mul(mat, m_p4, "", m_p4, "", 1560, -260)
    m_p16 = _mul(mat, m_p8, "", m_p8, "", 1620, -260)
    m_path = _mul(mat, _mul(mat, m_p16, "", m_p8, "", 1680, -260), "", _mul(mat, moon_up, "", _mul(mat, shore_t, "", _one_minus(mat, frost_mask, "", 1500, -180), "", 1600, -200), "", 1680, -200), "", 1760, -240)
    moon_sheen_em = _mul(mat, _const3(mat, 0.24, 0.30, 0.42, 1640, -340), "", m_path, "", 1840, -280)
    foam_sun_em = _mul(mat, _const3(mat, 0.16, 0.18, 0.19, 1640, -420), "", _mul(mat, foam_mask, "", sun_up_w, "", 1740, -400), "", 1840, -400)
    water_emissive = _add(mat, moon_sheen_em, "", foam_sun_em, "", 1940, -340)

    # SingleLayerWater Material Output (exact cm^-1 physics): crystal-clear shallow shelf (< 1.0 m) reveals
    # submerged T_Ground_Streambed & ART-017 cobbles before deepening smoothly into rich jade-teal mountain water!
    slw_out = _node(mat, unreal.MaterialExpressionSingleLayerWaterMaterialOutput, 1280, 740)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    shallow_depth_t = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 215.0, 340, 860), "", 460, 860), "", 560, 860)
    shallow_absorb = _const3(mat, 0.00042, 0.00012, 0.00014, 460, 960)
    day_absorb_soft = _lerp(mat, shallow_absorb, "", water_absorb, "RGB", shallow_depth_t, "", 720, 860)
    day_scatter_soft = _mul(mat, water_scatter, "RGB", _lerp(mat, _const(mat, 0.24, 460, 740), "", _const(mat, 1.0, 460, 800), "", shallow_depth_t, "", 600, 740), "", 720, 740)
    winter_absorb = _lerp(mat, day_absorb_soft, "", _const3(mat, 0.018, 0.012, 0.011, 720, 960), "", frost_sat, "", 880, 880)
    winter_scatter = _lerp(mat, day_scatter_soft, "", _const3(mat, 0.0006, 0.0022, 0.0028, 720, 800), "", frost_sat, "", 880, 740)

    # Boost submerged cobble clarity across shallow shelves (smoothly ramped from 0 cm edge so zero shoreline seam!)
    edge_skin_t = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 18.0, 560, 1140), "", 640, 1140), "", 700, 1140)
    cobble_lift = _lerp(mat, _const3(mat, 1.02, 1.02, 1.00, 620, 1200), "", _const3(mat, 1.82, 1.74, 1.56, 620, 1260), "", edge_skin_t, "", 760, 1200)
    wet_pebble_behind = _lerp(mat, cobble_lift, "", _const3(mat, 1.0, 1.0, 1.0, 760, 1280), "", shallow_depth_t, "", 900, 1220)
    surf_cover = _sat(mat, _max_node(mat, frost_mask, "", _mul(mat, foam_mask, "", _const(mat, 0.90, 760, 1020), "", 840, 1020), "", 900, 980), "", 980, 980)
    behind_scale_s = _mul(
        mat,
        _one_minus(mat, surf_cover, "", 1020, 900),
        "",
        _lerp(mat, _const(mat, 1.0, 760, 1080), "", _const(mat, 0.34, 760, 1140), "", frost_sat, "", 900, 1080),
        "",
        1080,
        980,
    )
    behind_scale = _mul(mat, wet_pebble_behind, "", behind_scale_s, "", 1160, 1040)

    MEL.connect_material_expressions(winter_scatter, "", slw_out, "ScatteringCoefficients")
    MEL.connect_material_expressions(winter_absorb, "", slw_out, "AbsorptionCoefficients")
    MEL.connect_material_expressions(_const(mat, 0.24, 1000, 860), "", slw_out, "PhaseG")
    MEL.connect_material_expressions(behind_scale, "", slw_out, "ColorScaleBehindWater")

    MEL.connect_material_property(final_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(water_emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(final_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(final_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1100, 320), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimWater")
    _log_material_stats(mat, "/Game/Core/M_MurimWater", max_ps=220, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 6. M_MurimFoliage (ART-003..006, ART-016, ART-017 ferns, ART-018 aquatic)
# ---------------------------------------------------------------------------

def build_m_murim_foliage(
    mpc: unreal.MaterialParameterCollection,
    mf_weather: unreal.MaterialFunction,
    rvt_surface: Optional[unreal.RuntimeVirtualTexture] = None,
) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimFoliage", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.38)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    try:
        mat.set_editor_property("used_with_static_lighting", False)
    except Exception:  # noqa: BLE001
        pass

    # Part 2 Contract Parameters
    p_evergreen = _scalar_param(mat, "bEvergreen", 0.0, -1450, -780)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.0, -1450, 740)
    p_bark_tile = _scalar_param(mat, "BarkUVTile", 3.0, -1450, -560)
    p_bare_scale = _scalar_param(mat, "BarenessResponse", 1.0, -1450, 340)
    p_base_ao_min = _scalar_param(mat, "GroundcoverBaseAOMin", 0.72, -1450, -440)
    p_force_blossom = _scalar_param(mat, "bForceBlossomPreview", 0.0, -1450, -320)
    p_foliage_spec = _scalar_param(mat, "FoliageSpecular", 0.10, 1140, 100)
    p_rough_min = _scalar_param(mat, "RoughnessMin", 0.70, 340, 260)
    p_rough_max = _scalar_param(mat, "RoughnessMax", 0.85, 340, 340)
    p_sss_str = _scalar_param(mat, "SubsurfaceStrength", 1.0, 1140, 220)
    p_snow_scale = _scalar_param(mat, "SnowCoverScale", 0.55, 1020, 440)
    p_snow_bias = _scalar_param(mat, "SnowSlopeBias", -0.04, -1450, 560)
    p_blossom_tint = _vector_param(mat, "BlossomTint", (1.22, 0.86, 0.84, 1.0), 120, -480)
    p_albedo_tint = _vector_param(mat, "FoliageAlbedoTint", (1.0, 1.0, 1.0, 1.0), 120, -640)

    # v0.1.1 Botanical & Pass 1 Remediation Overrides (100% VS-evaluated -> 0 extra PS instructions!)
    p_use_custom_autumn = _scalar_param(mat, "bUseCustomAutumnTint", 0.0, -1450, -1180)
    p_custom_autumn = _vector_param(mat, "CustomAutumnTint", (1.95, 0.86, 0.16, 1.0), -1450, -1320)
    p_bark_tint = _vector_param(mat, "BarkTint", (2.15, 1.95, 1.72, 1.0), -1450, -1440)
    p_is_ground_grass = _scalar_param(mat, "bIsGroundGrass", 0.0, -1450, 1220)
    p_grass_sink_cm = _scalar_param(mat, "GrassFadeSinkCm", 65.0, -1450, 1300)
    p_is_bamboo = _scalar_param(mat, "bIsBamboo", 0.0, -1450, 1380)
    p_warm_dormancy = _scalar_param(mat, "bWarmFloraDormancy", 0.0, -1450, 620)
    p_fern_dormancy = _scalar_param(mat, "bWinterFernDormancy", 0.0, -1450, 860)
    p_aquatic_bob = _scalar_param(mat, "bAquaticBob", 0.0, -1450, 980)

    # Custom Primitive Data (CPD[0..3])
    cpd_phase = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1450, -660)
    cpd_phase.set_editor_property("data_index", 0)
    MEL.connect_material_expressions(_const(mat, 0.5, -1600, -660), "", cpd_phase, "DefaultValue")

    cpd_blossom = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1450, -220)
    cpd_blossom.set_editor_property("data_index", 1)
    MEL.connect_material_expressions(_const(mat, 0.0, -1600, -220), "", cpd_blossom, "DefaultValue")

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1450, 480)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, -1600, 480), "", cpd_snow_bias, "DefaultValue")

    cpd_clearing = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1450, 1100)
    cpd_clearing.set_editor_property("data_index", 3)
    MEL.connect_material_expressions(_const(mat, 0.0, -1600, 1100), "", cpd_clearing, "DefaultValue")

    # Vertex Color WindWeights (R=sway, G=branch phase, B=0 bark/culm / 1 leaf, A=vertical AO)
    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1450, 0)
    is_leaf_vs = _sat(
        mat,
        _mul(mat, _sub(mat, vcol, "B", _const(mat, 0.45, -1240, 80), "", -1100, 40), "", _const(mat, 10.0, -1100, 120), "", -960, 40),
        "",
        -820,
        40,
    )
    is_leaf = _vi(mat, is_leaf_vs, "", -680, 40)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1450, -120)
    bark_uv = _vi(mat, _mul(mat, uv0, "", p_bark_tile, "", -1160, -520), "", -1020, -520)

    t_bark_d = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_D")
    t_bark_n = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_N")
    t_bark_o = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_ORM")
    t_leaf_d = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D")
    t_leaf_n = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N")
    t_leaf_o = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM")

    sb_d = _tex_param(mat, "BarkAlbedo", t_bark_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-840, y=-560)
    MEL.connect_material_expressions(bark_uv, "", sb_d, "UVs")
    sb_n = _tex_param(mat, "BarkNormal", t_bark_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-840, y=-360)
    MEL.connect_material_expressions(bark_uv, "", sb_n, "UVs")
    sb_o = _tex_param(mat, "BarkORM", t_bark_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-840, y=-160)
    MEL.connect_material_expressions(bark_uv, "", sb_o, "UVs")

    sl_d = _tex_param(mat, "LeafAlbedo", t_leaf_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=-840, y=140)
    sl_n = _tex_param(mat, "LeafNormal", t_leaf_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=-840, y=340)
    sl_o = _tex_param(mat, "LeafORM", t_leaf_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=True, x=-840, y=540)

    # MPC reads (ZERO unpausable Time nodes!)
    mpc_season_idx = _mpc_param(mat, mpc, "SeasonIndex", -1040, -1200)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1040, -960)
    mpc_blossom = _mpc_param(mat, mpc, "SpringBlossomWeight", -1040, -240)
    mpc_bare = _mpc_param(mat, mpc, "DeciduousBareness", -1040, 740)
    mpc_wind_str = _mpc_param(mat, mpc, "WindStrength", -1200, 920)
    mpc_wind_gust = _mpc_param(mat, mpc, "WindGustStrength", -1200, 1020)
    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1200, 1120)
    mpc_wind_dir = _mpc_param(mat, mpc, "WindDirection", -1200, 1220)
    mpc_sun_dir = _mpc_param(mat, mpc, "SunDirection", 880, 120)
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -1200, 1340)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1200, 1440)
    mpc_warm_act = _mpc_param(mat, mpc, "WarmFloraActivity", -1040, 620)
    mpc_warm_yel = _mpc_param(mat, mpc, "WarmFloraYellowing", -1040, -1080)

    # 1. Luminance-preserving linear grading via MPC.SeasonalFoliageTint + rich Summer jade deepen +
    #    luminous warm honey-gold Willow Autumn + ground-grass meadow-matching moderation + Winter snow/frost!
    not_evergreen = _one_minus(mat, p_evergreen, "", -1200, -780)
    mpc_tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-840, y=-960)
    mpc_tint_r = _mask(mat, mpc_tint, "", r=True, x=-840, y=-1060)

    # Deepen Summer lush emerald-jade cleanly when SeasonIndex == 1.0 (VR-P1-01 / DEC-055 Family 2 Option A)
    is_summer_vs = _one_minus(mat, _sat(mat, _mul(mat, _abs(mat, _sub(mat, mpc_season_idx, "", _const(mat, 1.0, -900, -1200), "", -800, -1200), "", -720, -1200), "", _const(mat, 2.5, -720, -1140), "", -620, -1200), "", -520, -1200), "", -420, -1200)
    summer_deepen = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -420, -1340), "", _const3(mat, 0.84, 0.94, 0.82, -420, -1280), "", is_summer_vs, "", -280, -1300)

    # On ground grass, moderate SeasonalFoliageTint so grass matches M_MurimLandscape meadow albedo cleanly
    # (prevents bright chartreuse Spring dots and neon-orange Autumn measles on olive ground!)
    grass_season_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -740, -820), "", mpc_tint_rgb, "", _const(mat, 0.42, -740, -760), "", -640, -800)
    base_season_tint = _lerp(mat, mpc_tint_rgb, "", grass_season_tint, "", p_is_ground_grass, "", -540, -880)

    inst_var = _lerp(mat, _const(mat, 0.88, -1040, -720), "", _const(mat, 1.12, -1040, -640), "", cpd_phase, "", -840, -680)
    tint_varied = _mul(mat, _mul(mat, base_season_tint, "", summer_deepen, "", -480, -940), "", inst_var, "", -380, -860)

    # Autumn amber-russet deciduous variation vs dedicated luminous honey-gold Willow Autumn override (ART-016 / P0-04)
    autumn_amt = _mul(
        mat,
        _mul(
            mat,
            _sat(mat, _mul(mat, _sub(mat, mpc_tint_r, "", _const(mat, 1.20, -680, -1080), "", -560, -1080), "", _const(mat, 2.5, -560, -1020), "", -440, -1060), "", -320, -1060),
            "",
            not_evergreen,
            "",
            -220,
            -1040,
        ),
        "",
        _one_minus(mat, p_is_ground_grass, "", -260, -980),
        "",
        -120,
        -1020,
    )
    autumn_r = _lerp(mat, _const(mat, 1.18, -680, -1260), "", _const(mat, 1.05, -680, -1200), "", cpd_phase, "", -500, -1230)
    autumn_g = _lerp(mat, _const(mat, 0.68, -680, -1150), "", _const(mat, 1.48, -680, -1090), "", cpd_phase, "", -500, -1120)
    autumn_mult = _append(mat, _append(mat, autumn_r, "", autumn_g, "", -340, -1180), "", _const(mat, 0.58, -340, -1110), "", -200, -1160)
    autumn_decid_tint = _mul(mat, mpc_tint_rgb, "", autumn_mult, "", -40, -1120)
    autumn_willow_tint = _mul(mat, p_custom_autumn, "RGB", inst_var, "", -40, -1280)
    autumn_graded_tint = _lerp(mat, autumn_decid_tint, "", autumn_willow_tint, "", p_use_custom_autumn, "", 120, -1180)

    decid_tint = _lerp(mat, tint_varied, "", autumn_graded_tint, "", autumn_amt, "", 240, -960)
    evergreen_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -320, -780), "", mpc_tint_rgb, "", _const(mat, 0.12, -320, -700), "", -120, -760)
    effective_tint_raw = _lerp(mat, decid_tint, "", evergreen_tint, "", p_evergreen, "", 360, -860)

    # Warm-flora Autumn yellowing (wildflowers & calm-pool aquatic flora via WarmFloraYellowing)
    warm_yel_amt = _mul(mat, _sat(mat, mpc_warm_yel, "", -760, -1140), "", p_warm_dormancy, "", -580, -1140)
    tint_after_warm = _lerp(mat, effective_tint_raw, "", _const3(mat, 1.24, 0.98, 0.44, 240, -1080), "", warm_yel_amt, "", 460, -920)

    # Woodland fern muted Winter dormancy (0.52, 0.46, 0.36) + Bamboo Winter cool frost toning (P0-04 / EC-19)
    winter_amt = _sat(mat, _max_node(mat, mpc_snow, "", mpc_frost, "", -920, 1380), "", -780, 1380)
    fern_dorm_amt = _mul(mat, winter_amt, "", p_fern_dormancy, "", -620, 1380)
    tint_after_fern = _lerp(mat, tint_after_warm, "", _const3(mat, 0.52, 0.46, 0.36, 400, -1080), "", fern_dorm_amt, "", 560, -900)
    bamboo_winter_amt = _mul(mat, _mul(mat, winter_amt, "", p_is_bamboo, "", -620, 1460), "", _const(mat, 0.58, -500, 1500), "", -400, 1460)
    tint_after_bamboo = _lerp(mat, tint_after_fern, "", _const3(mat, 0.72, 0.80, 0.76, 480, -1080), "", bamboo_winter_amt, "", 620, -880)

    # CPD[3] ClearingTurfFactor: subtly calms/brightens turf transition into buildable clearings (EC-20)
    clearing_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, 440, -780), "", _const3(mat, 1.03, 1.02, 0.94, 440, -700), "", _sat(mat, cpd_clearing, "", 320, -720), "", 580, -760)
    effective_tint_vs = _mul(mat, _mul(mat, tint_after_bamboo, "", p_albedo_tint, "RGB", 680, -820), "", clearing_tint, "", 760, -780)

    # 2. Blossom Card Isolation (SM_Tree_Deciduous_03, CPD[1] = 1.0, BR quadrant UV0 > 0.5)
    uv_x = _mask(mat, uv0, "", r=True, x=-1060, y=-180)
    uv_y = _mask(mat, uv0, "", g=True, x=-1060, y=-80)
    step_u = _sat(mat, _mul(mat, _sub(mat, uv_x, "", _const(mat, 0.50, -900, -160), "", -820, -200), "", _const(mat, 1000.0, -820, -130), "", -700, -200), "", -600, -200)
    step_v = _sat(mat, _mul(mat, _sub(mat, uv_y, "", _const(mat, 0.50, -900, -20), "", -820, -40), "", _const(mat, 1000.0, -820, 30), "", -700, -40), "", -600, -40)
    br_quad = _mul(mat, step_u, "", step_v, "", -500, -140)
    blossom_inst_vs = _sat(mat, _add(mat, cpd_blossom, "", p_force_blossom, "", -1040, -280), "", -880, -280)
    is_blossom_card_vs = _mul(mat, br_quad, "", blossom_inst_vs, "", -340, -220)

    # 3. Single-slot Weathered Bark (lifted via BarkTint + Winter rime frost!) vs Leaf selection + Ground Grass Winter Snow Burial (P0-01/P0-04)
    final_leaf_tint_vs = _lerp(mat, effective_tint_vs, "", p_blossom_tint, "RGB", is_blossom_card_vs, "", 860, -640)
    eff_grass_winter = _max_node(mat, mpc_snow, "", _mul(mat, mpc_frost, "", _const(mat, 0.68, 420, -340), "", 480, -340), "", 540, -340)
    snow_bury_vs = _mul(mat, _sat(mat, _mul(mat, _sub(mat, eff_grass_winter, "", _const(mat, 0.12, 560, -340), "", 620, -340), "", _const(mat, 1.0 / 0.36, 620, -280), "", 700, -340), "", 760, -340), "", p_is_ground_grass, "", 840, -340)
    ao_factor_raw = _lerp(mat, p_base_ao_min, "", _const(mat, 1.0, 680, -240), "", vcol, "A", 820, -260)
    # Under Winter snow, lift grass root AO cleanly to 1.0 so ZERO dark charcoal-grey blobs appear in snowfields!
    ao_factor_vs = _lerp(mat, ao_factor_raw, "", _const(mat, 1.0, 820, -200), "", snow_bury_vs, "", 900, -260)

    # Lift crushed #000000 bark to warm weathered timber + add Winter frost dusting on upper bare branches & twigs!
    bark_frost_w = _mul(mat, _mul(mat, winter_amt, "", _one_minus(mat, p_is_ground_grass, "", 480, -460), "", 560, -460), "", _mul(mat, vcol, "A", _const(mat, 0.55, 560, -400), "", 640, -440), "", 700, -440)
    bark_graded_vs = _lerp(mat, p_bark_tint, "RGB", _const3(mat, 2.85, 3.05, 3.30, 560, -540), "", bark_frost_w, "", 740, -480)
    bark_mult_vi = _vi(mat, _mul(mat, bark_graded_vs, "", _mul(mat, _one_minus(mat, is_leaf_vs, "", 560, -380), "", ao_factor_vs, "", 700, -380), "", 820, -440), "", 920, -440)
    leaf_mult_vi = _vi(mat, _mul(mat, final_leaf_tint_vs, "", _mul(mat, is_leaf_vs, "", ao_factor_vs, "", 720, -520), "", 860, -560), "", 960, -560)
    base_ao = _add(
        mat,
        _mul(mat, sb_d, "RGB", bark_mult_vi, "", 1020, -440),
        "",
        _mul(mat, sl_d, "RGB", leaf_mult_vi, "", 1060, -560),
        "",
        1160,
        -480,
    )

    norm_sel = _lerp(mat, sb_n, "RGB", sl_n, "RGB", is_leaf, "", 560, 40)
    rough_span_vs = _sub(mat, p_rough_max, "", p_rough_min, "", 440, 280)
    bark_rscale_vi = _vi(mat, _mul(mat, _one_minus(mat, is_leaf_vs, "", 520, 200), "", rough_span_vs, "", 620, 200), "", 720, 200)
    leaf_rscale_vi = _vi(mat, _mul(mat, is_leaf_vs, "", rough_span_vs, "", 620, 280), "", 720, 280)
    rough_sel = _add(
        mat,
        p_rough_min,
        "",
        _add(mat, _mul(mat, sb_o, "G", bark_rscale_vi, "", 820, 200), "", _mul(mat, sl_o, "G", leaf_rscale_vi, "", 820, 280), "", 940, 240),
        "",
        1040,
        240,
    )

    # 4. Shared Weather Surface + DEC-057 RVT Ground-Grass Root/Distance Color Blend (VR2-P0-04: eliminates pale grass contrast & 160 m cutoff!)
    fol_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, 760, 340)
    fol_wpos_xy = _mask(mat, fol_wpos, "", r=True, g=True, x=900, y=340)
    fol_weather_uv = _vi(mat, _mul(mat, fol_wpos_xy, "", _const(mat, 0.00048, 900, 420), "", 1020, 340), "", 1100, 340)

    # Smooth 75-154 m camera-distance grass dissolve & sink (79 m seamless transition into RVT meadow!)
    cam_pos_vs = _node(mat, unreal.MaterialExpressionCameraPositionWS, -420, 1660)
    cam_delta_vs = _sub(mat, fol_wpos, "", cam_pos_vs, "", -260, 1660)
    cam_dist_len = _node(mat, unreal.MaterialExpressionLength, -120, 1660)
    MEL.connect_material_expressions(cam_delta_vs, "", cam_dist_len, "")
    grass_dist_fade = _mul(
        mat,
        _sat(mat, _mul(mat, _sub(mat, cam_dist_len, "", _const(mat, 7500.0, 0, 1720), "", 100, 1660), "", _const(mat, 1.0 / 7900.0, 100, 1720), "", 200, 1660), "", 300, 1660),
        "",
        p_is_ground_grass,
        "",
        400,
        1660,
    )

    if rvt_surface is not None and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample"):
        # VS-evaluated RVT blend weight (~0.86 at grass root -> ~0.42 at blade tip, converging to ~0.96 across 75-154 m!)
        tip_rvt_vs = _add(mat, _const(mat, 0.42, 620, -680), "", _mul(mat, grass_dist_fade, "", _const(mat, 0.54, 620, -630), "", 720, -650), "", 800, -660)
        prof_rvt_vs = _lerp(mat, _const(mat, 0.86, 740, -720), "", tip_rvt_vs, "", vcol, "A", 900, -680)
        rvt_grass_w_vs = _mul(mat, _mul(mat, p_is_ground_grass, "", _one_minus(mat, snow_bury_vs, "", 820, -600), "", 920, -620), "", prof_rvt_vs, "", 1020, -660)
        rvt_grass_w_vi = _vi(mat, rvt_grass_w_vs, "", 1100, -660)

        s_rvt_fol = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 1020, -780)
        s_rvt_fol.set_editor_property("virtual_texture", rvt_surface)
        if hasattr(unreal, "RuntimeVirtualTextureMipValueMode"):
            s_rvt_fol.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            _connect_rvt_input(_const(mat, 1.0, 900, -780), "", s_rvt_fol, "mip")
        # Guard against unpopulated RVT in Template_Default look-dev swatch world
        # Apply live VS-evaluated 24% seasonal ground tint to stateless RVT BaseColor so grass matches M_MurimLandscape 1:1 in every season!
        rvt_land_tint_vs = _mul(
            mat,
            _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, 880, -880), "", mpc_tint_rgb, "", _const(mat, 0.24, 880, -830), "", 980, -860),
            "",
            _const(mat, 1.05, 980, -910),
            "",
            1060,
            -880,
        )
        rvt_land_tint_vi = _vi(mat, rvt_land_tint_vs, "", 1140, -880)
        rvt_valid = _sat(mat, _mul(mat, _dot(mat, s_rvt_fol, "BaseColor", _const3(mat, 0.33, 0.34, 0.33, 1020, -860), "", 1140, -820), "", _const(mat, 25.0, 1140, -860), "", 1220, -820), "", 1280, -820)
        rvt_eff_w = _mul(mat, rvt_grass_w_vi, "", rvt_valid, "", 1260, -700)
        base_ao = _lerp(mat, base_ao, "", _mul(mat, s_rvt_fol, "BaseColor", rvt_land_tint_vi, "", 1240, -760), "", rvt_eff_w, "", 1340, -560)

    # Boost snow bias on bare Winter bark/twigs so drooping willow twigs & deciduous branches catch crisp alpine frost!
    bark_snow_boost = _mul(mat, _mul(mat, _one_minus(mat, is_leaf_vs, "", -1300, 460), "", p_bare_scale, "", -1200, 460), "", _const(mat, 0.34, -1200, 520), "", -1120, 480)
    cpd_snow_bias_vi = _vi(mat, _add(mat, _add(mat, cpd_snow_bias, "", p_snow_bias, "", -1220, 540), "", bark_snow_boost, "", -1100, 540), "", -1000, 520)
    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_ao,
        "",
        rough_sel,
        "",
        norm_sel,
        "",
        bias_node=cpd_snow_bias_vi,
        macro_uv_node=fol_weather_uv,
        snow_scale_node=p_snow_scale,
        wet_rough_min_node=_const(mat, 0.56, 1020, 520),
        enable_puddles=False,
        enable_sparkle=False,
        x=1240,
        y=-120,
    )

    # 5. OpacityMask: Blossom cards via SpringBlossomWeight, Deciduous/Willow Winter bareness,
    #    AND WarmFloraActivity == 0.0 -> OpacityMask == 0.0 for wildflowers & aquatic flora in Winter (EC-19)!
    blossom_opac_mult_vs = _lerp(mat, _const(mat, 1.0, -120, 620), "", _sat(mat, mpc_blossom, "", -260, 680), "", is_blossom_card_vs, "", 60, 640)
    warm_opac_mult_vs = _lerp(mat, _const(mat, 1.0, -480, 620), "", _sat(mat, mpc_warm_act, "", -620, 620), "", p_warm_dormancy, "", -320, 620)
    leaf_opac_mult_vs = _mul(mat, blossom_opac_mult_vs, "", warm_opac_mult_vs, "", 160, 640)
    bare_drop_vs = _mul(mat, _mul(mat, _mul(mat, mpc_bare, "", not_evergreen, "", -420, 760), "", p_bare_scale, "", -240, 760), "", _const(mat, 1.05, -80, 820), "", 80, 760)
    # When warm_opac_mult_vs == 0 (Winter wildflowers/aquatic), also zero out bark/stem bias so entire mesh vanishes cleanly
    opac_scale_vi = _vi(mat, _mul(mat, is_leaf_vs, "", leaf_opac_mult_vs, "", 280, 640), "", 400, 640)
    opac_bias_raw_vs = _sub(mat, _const(mat, 1.0, 120, 720), "", _mul(mat, is_leaf_vs, "", _add(mat, _const(mat, 1.0, 80, 800), "", bare_drop_vs, "", 200, 760), "", 300, 760), "", 420, 740)
    opac_bias_vi = _vi(mat, _mul(mat, opac_bias_raw_vs, "", warm_opac_mult_vs, "", 500, 740), "", 600, 740)
    opacity_mask = _add(mat, _mul(mat, sl_d, "A", opac_scale_vi, "", 540, 640), "", opac_bias_vi, "", 700, 660)

    # 6. Synchronized Sweeping Wind Waves (MPC.WindDirection, MPC.WindGustStrength, MPC.WindTime — 420 cm/s travel speed, ZERO Time nodes!)
    #    + Smooth 125-158 m Camera-Distance Grass Sink (P0-01: ZERO abrupt cull cliff!)
    #    + Winter Snow Grass Burial Compression (P0-01: compresses grass smoothly down into snowpack!)
    #    + Fern Winter snow-weight droop + gentle aquatic waterline bob!
    wind_dir_xy = _mask(mat, mpc_wind_dir, "", r=True, g=True, x=-840, y=1220)
    gust_dot = _dot(mat, fol_wpos_xy, "", wind_dir_xy, "", -620, 1220)
    # Spatial wave frequency 0.00045 (22.2 m wavelength) * 420 cm/s = 0.189 cycles/s (UE5 Sine Period=1.0)
    gust_phase = _sub(
        mat,
        _mul(mat, gust_dot, "", _const(mat, 0.00045, -480, 1220), "", -360, 1220),
        "",
        _mul(mat, mpc_wind_time, "", _const(mat, 0.189, -480, 1300), "", -360, 1290),
        "",
        -220,
        1240,
    )
    gust_sine = _node(mat, unreal.MaterialExpressionSine, -100, 1240)
    MEL.connect_material_expressions(gust_phase, "", gust_sine, "")
    # Traveling gust crest amplified by MPC.WindGustStrength (0.55..1.65 envelope)
    gust_strength_drive = _max_node(mat, mpc_wind_str, "", mpc_wind_gust, "", -840, 1000)
    gust_envelope = _add(
        mat,
        _const(mat, 0.65, 20, 1180),
        "",
        _mul(mat, _add(mat, _const(mat, 0.50, 20, 1240), "", _mul(mat, gust_sine, "", _const(mat, 0.50, 20, 1300), "", 120, 1260), "", 220, 1240), "", _mul(mat, mpc_wind_gust, "", _const(mat, 1.15, 120, 1340), "", 220, 1320), "", 340, 1260),
        "",
        460,
        1220,
    )

    phase_sum = _add(
        mat,
        _mul(mat, mpc_wind_time, "", _const(mat, 0.38, -920, 1060), "", -760, 1020),
        "",
        _add(mat, vcol, "G", cpd_phase, "", -760, 920),
        "",
        -560,
        980,
    )
    sine_wave = _node(mat, unreal.MaterialExpressionSine, -400, 980)
    MEL.connect_material_expressions(phase_sum, "", sine_wave, "")

    # CPD[3] ClearingTurfFactor calms grass sway gently inside buildable clearings; buried Winter grass stops swaying
    clearing_sway_scale = _lerp(mat, _const(mat, 1.0, -240, 1080), "", _const(mat, 0.65, -240, 1140), "", _sat(mat, cpd_clearing, "", -360, 1120), "", -100, 1100)
    sway_raw = _mul(
        mat,
        _mul(mat, _mul(mat, sine_wave, "", gust_strength_drive, "", -220, 960), "", vcol, "R", -60, 960),
        "",
        _mul(mat, _mul(mat, p_wind_amp, "", clearing_sway_scale, "", 40, 1060), "", _const(mat, 26.0, 40, 1120), "", 180, 1060),
        "",
        320,
        980,
    )
    sway_scalar = _mul(mat, _mul(mat, sway_raw, "", gust_envelope, "", 560, 1020), "", _one_minus(mat, snow_bury_vs, "", 500, 1100), "", 620, 1040)

    # Smooth 88-156 m camera-distance grass sink + Winter SnowCover compression (uses grass_dist_fade computed above!)
    grass_sink_amt = _max_node(mat, grass_dist_fade, "", snow_bury_vs, "", 520, 1620)
    # Compress blades smoothly at 125-158 m AND bury entire ground-grass tufts cleanly beneath deep Winter snowpack (P0-01!)
    winter_full_bury = _mul(
        mat,
        _sat(mat, _mul(mat, _sub(mat, eff_grass_winter, "", _const(mat, 0.20, 340, 1820), "", 440, 1820), "", _const(mat, 1.0 / 0.30, 440, 1870), "", 540, 1820), "", 640, 1820),
        "",
        p_is_ground_grass,
        "",
        740,
        1820,
    )
    grass_sink_dist = _mul(mat, _mul(mat, vcol, "R", p_grass_sink_cm, "", 520, 1720), "", _mul(mat, grass_sink_amt, "", _const(mat, -1.0, 640, 1640), "", 740, 1640), "", 840, 1680)
    grass_bury_drop = _mul(mat, winter_full_bury, "", _mul(mat, p_grass_sink_cm, "", _const(mat, -1.25, 760, 1880), "", 840, 1840), "", 920, 1820)
    grass_sink_z = _add(mat, grass_sink_dist, "", grass_bury_drop, "", 960, 1720)

    # Fern Winter snow-weight droop (-25 cm * SnowCover * WindWeights.R) + subtle aquatic waterline bob (WindTime)
    fern_droop_z = _mul(mat, _mul(mat, mpc_snow, "", p_fern_dormancy, "", 160, 1380), "", _mul(mat, vcol, "R", _const(mat, -25.0, 160, 1460), "", 300, 1440), "", 440, 1400)
    aquatic_bob_z = _mul(mat, _mul(mat, sine_wave, "", p_aquatic_bob, "", 160, 1540), "", _mul(mat, vcol, "R", _const(mat, 2.2, 160, 1600), "", 300, 1580), "", 440, 1540)
    wpo_xy = _mul(mat, wind_dir_xy, "", _mul(mat, sway_scalar, "", _one_minus(mat, p_aquatic_bob, "", 440, 1660), "", 580, 1100), "", 700, 1040)
    wpo_z_base = _add(mat, _mul(mat, sway_scalar, "", _const(mat, 0.08, 560, 1180), "", 700, 1160), "", _add(mat, fern_droop_z, "", aquatic_bob_z, "", 600, 1460), "", 820, 1280)
    wpo_z = _add(mat, wpo_z_base, "", grass_sink_z, "", 920, 1420)
    wpo = _append(mat, wpo_xy, "", wpo_z, "", 1040, 1120)

    # 7. VS-evaluated Backlit Leaf Translucency (saves ~18 PS instructions -> strictly <= 240 PS!) +
    #    TwoSidedSign Normal Fix (eliminates inverted downward black backfaces on grass, shrubs & leaf cards!)
    cam_vec_vs = _norm(mat, _sub(mat, cam_pos_vs, "", fol_wpos, "", 780, 40), "", 900, 40)
    neg_view_vs = _mul(mat, cam_vec_vs, "", _const(mat, -1.0, 960, 40), "", 1040, 40)
    sun_xyz_vs = _mask(mat, mpc_sun_dir, "", r=True, g=True, b=True, x=1020, y=120)
    backlit_dot_vs = _sat(mat, _dot(mat, neg_view_vs, "", sun_xyz_vs, "", 1120, 60), "", 1220, 60)
    backlit_sq_vs = _mul(mat, backlit_dot_vs, "", backlit_dot_vs, "", 1300, 60)
    backlit_term_vs = _add(mat, _const(mat, 0.36, 1280, 140), "", _mul(mat, backlit_sq_vs, "", _const(mat, 0.54, 1280, 200), "", 1380, 160), "", 1460, 120)
    sss_scale_vi = _vi(mat, _mul(mat, _mul(mat, is_leaf_vs, "", p_sss_str, "", 1380, 240), "", backlit_term_vs, "", 1560, 180), "", 1640, 180)
    sss_tinted = _mul(mat, wf, "OutBaseColor", _const3(mat, 1.06, 1.02, 0.86, 1520, -20), "", 1660, 40)
    sss = _mul(mat, sss_tinted, "", sss_scale_vi, "", 1780, 60)

    # Multiply tangent-space normal by TwoSidedSign so backfaces of upward-bent grass/leaf cards keep pointing UPWARD (zero black backfaces!)
    ts_sign = _node(mat, unreal.MaterialExpressionTwoSidedSign, 1360, -140)
    norm_two_sided = _mul(mat, wf, "OutNormal", ts_sign, "", 1520, -120)

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(norm_two_sided, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(p_foliage_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1480, -40), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(opacity_mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimFoliage")
    _log_material_stats(mat, "/Game/Core/M_MurimFoliage", max_ps=240, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 7. M_MurimRock (ART-007 & ART-017 — Triplanar + UV0 StaticSwitch + RVT Skirt <= 250 PS)
# ---------------------------------------------------------------------------

def build_m_murim_rock(
    mpc: unreal.MaterialParameterCollection,
    mf_weather: unreal.MaterialFunction,
    rvt_surface: Optional[unreal.RuntimeVirtualTexture] = None,
    rvt_height: Optional[unreal.RuntimeVirtualTexture] = None,
) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimRock", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    try:
        mat.set_editor_property("used_with_static_lighting", False)
    except Exception:  # noqa: BLE001
        pass

    tri_scale = _scalar_param(mat, "TriplanarScale", 0.0032, -1450, -320)
    moss_amt = _scalar_param(mat, "MossAmount", 0.40, -1450, 740)
    tint = _vector_param(mat, "RockTint", (1.0, 1.0, 1.0, 1.0), -400, -560)

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1450, -160)
    wpos_s = _vi(mat, _mul(mat, wpos, "", tri_scale, "", -1280, -160), "", -1160, -160)
    uv_xy = _mask(mat, wpos_s, "", r=True, g=True, x=-1020, y=-260)
    uv_xz = _mask(mat, wpos_s, "", r=True, b=True, x=-1020, y=-140)
    uv_yz = _mask(mat, wpos_s, "", g=True, b=True, x=-1020, y=-20)
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1020, -760)

    vnorm = _node(mat, unreal.MaterialExpressionVertexNormalWS, -1450, 260)
    n_abs = _abs(mat, vnorm, "", -1260, 260)
    n_sq = _mul(mat, n_abs, "", n_abs, "", -1160, 260)
    w_raw = _mul(mat, _mul(mat, n_sq, "", n_sq, "", -1060, 260), "", n_sq, "", -980, 260)
    wx_r = _mask(mat, w_raw, "", r=True, x=-860, y=180)
    wy_r = _mask(mat, w_raw, "", g=True, x=-860, y=260)
    wz_r = _mask(mat, w_raw, "", b=True, x=-860, y=340)
    w_sum = _add(mat, _add(mat, wx_r, "", wy_r, "", -720, 220), "", _add(mat, wz_r, "", _const(mat, 0.0001, -720, 380), "", -720, 340), "", -580, 260)
    w_norm_vs = _div(mat, w_raw, "", w_sum, "", -480, 240)
    w_norm = _vi(mat, w_norm_vs, "", -380, 240)
    wx = _mask(mat, w_norm, "", r=True, x=-260, y=180)
    wy = _mask(mat, w_norm, "", g=True, x=-260, y=260)
    wz = _mask(mat, w_norm, "", b=True, x=-260, y=340)

    t_d = _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D")
    t_n = _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N")
    t_o = _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM")

    to_d = _tex_obj_param(mat, "RockAlbedo", t_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, x=-1240, y=-540)
    to_n = _tex_obj_param(mat, "RockNormal", t_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, x=-1240, y=500)
    to_o = _tex_obj_param(mat, "RockORM", t_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, x=-1240, y=940)

    def _sample_obj(tex_obj, uv_node, sampler_type, x: int, y: int, clamp: bool = False):
        s = _tex_sample(mat, None, sampler_type, clamp=clamp, x=x, y=y)
        MEL.connect_material_expressions(tex_obj, "", s, "Tex")
        MEL.connect_material_expressions(uv_node, "", s, "UVs")
        return s

    # Triplanar branch (ART-007 cliffs, boulders, scree, horizon ridge)
    sd_x = _sample_obj(to_d, uv_yz, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -740, -620)
    sd_y = _sample_obj(to_d, uv_xz, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -740, -480)
    sd_z = _sample_obj(to_d, uv_xy, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -740, -340)
    albedo_tri = _add(
        mat,
        _add(mat, _mul(mat, sd_x, "RGB", wx, "", -440, -600), "", _mul(mat, sd_y, "RGB", wy, "", -440, -480), "", -260, -540),
        "",
        _mul(mat, sd_z, "RGB", wz, "", -440, -360),
        "",
        -100,
        -480,
    )

    sn_x = _sample_obj(to_n, uv_yz, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 440)
    sn_y = _sample_obj(to_n, uv_xz, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 580)
    sn_z = _sample_obj(to_n, uv_xy, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 720)
    sgn_raw = _node(mat, unreal.MaterialExpressionSign, -860, 560)
    MEL.connect_material_expressions(vnorm, "", sgn_raw, "")
    sw_ws = _vi(mat, _mul(mat, w_norm_vs, "", sgn_raw, "", -780, 560), "", -680, 560)

    sn_x_xy = _mul(mat, _mask(mat, sn_x, "RGB", r=True, g=True, x=-460, y=440), "", wx, "", -320, 440)
    sn_y_xy = _mul(mat, _mask(mat, sn_y, "RGB", r=True, g=True, x=-460, y=580), "", wy, "", -320, 580)
    sn_z_xy = _mul(mat, _mask(mat, sn_z, "RGB", r=True, g=True, x=-460, y=720), "", wz, "", -320, 720)

    pert_x = _add(mat, _mask(mat, sn_y_xy, "", r=True, x=-180, y=540), "", _mask(mat, sn_z_xy, "", r=True, x=-180, y=680), "", -40, 520)
    pert_y = _add(mat, _mask(mat, sn_x_xy, "", r=True, x=-180, y=420), "", _mask(mat, sn_z_xy, "", g=True, x=-180, y=760), "", -40, 600)
    pert_z = _add(mat, _mask(mat, sn_x_xy, "", g=True, x=-180, y=480), "", _mask(mat, sn_y_xy, "", g=True, x=-180, y=620), "", -40, 680)
    n_ws_blend = _add(mat, sw_ws, "", _append(mat, _append(mat, pert_x, "", pert_y, "", 100, 560), "", pert_z, "", 220, 600), "", 360, 560)
    n_ts_tri = _node(mat, unreal.MaterialExpressionTransform, 500, 560)
    n_ts_tri.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    n_ts_tri.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    MEL.connect_material_expressions(n_ws_blend, "", n_ts_tri, "")

    so_side = _sample_obj(to_o, uv_xz, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -740, 1020)

    # UV0 branch (ART-017 MI_Debris_Solid: fallen logs, ground stones, shoreline river cobbles — 2x2 atlas UV0)
    sd_uv0 = _sample_obj(to_d, uv0, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -740, -780, clamp=True)
    sn_uv0 = _sample_obj(to_n, uv0, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 860, clamp=True)
    so_uv0 = _sample_obj(to_o, uv0, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -740, 1140, clamp=True)

    sw_albedo = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 80, -520)
    sw_albedo.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_albedo.set_editor_property("default_value", False)
    MEL.connect_material_expressions(sd_uv0, "RGB", sw_albedo, "True")
    MEL.connect_material_expressions(albedo_tri, "", sw_albedo, "False")

    sw_normal = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 640, 560)
    sw_normal.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_normal.set_editor_property("default_value", False)
    MEL.connect_material_expressions(sn_uv0, "RGB", sw_normal, "True")
    MEL.connect_material_expressions(n_ts_tri, "", sw_normal, "False")

    sw_orm = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, -120, 1040)
    sw_orm.set_editor_property("parameter_name", "bUseUV0Mode")
    sw_orm.set_editor_property("default_value", False)
    MEL.connect_material_expressions(so_uv0, "RGB", sw_orm, "True")
    MEL.connect_material_expressions(so_side, "RGB", sw_orm, "False")

    rock_ao = _mask(mat, sw_orm, "", r=True, x=60, y=980)
    rock_rough = _mask(mat, sw_orm, "", g=True, x=60, y=1060)

    # Upward/crevice muted olive moss masked off under Winter snow (uses /Game/Core/T_Weather_SnowBreakup_ORM)
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -400, 840)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -400, -760)
    vn_z = _mask(mat, vnorm, "", b=True, x=-940, y=740)
    moss_slope_vs = _sat(mat, _mul(mat, _sub(mat, vn_z, "", _const(mat, 0.62, -220, 740), "", -100, 740), "", _const(mat, 3.8, -100, 800), "", 40, 740), "", 160, 740)
    snow_clear_vs = _one_minus(mat, _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 1.6, -220, 840), "", -80, 840), "", 40, 840), "", 160, 840)
    moss_cap_vi = _vi(mat, _mul(mat, _mul(mat, moss_slope_vs, "", moss_amt, "", 320, 740), "", snow_clear_vs, "", 460, 760), "", 560, 760)

    rock_wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1260, y=40)
    rock_moss_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.0022, -1260, 180), "", -1120, 160), "", -1000, 160)
    snow_break_tex = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    s_moss_noise = _tex_sample(mat, snow_break_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-740, y=1260)
    MEL.connect_material_expressions(rock_moss_uv, "", s_moss_noise, "UVs")

    moss_patch = _sat(mat, _mul(mat, _sub(mat, s_moss_noise, "R", _const(mat, 0.36, -140, 1300), "", -20, 1260), "", _const(mat, 2.6, -20, 1320), "", 100, 1260), "", 220, 1260)
    moss_blend = _mul(mat, moss_cap_vi, "", moss_patch, "", 580, 1180)

    moss_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -180, -780), "", _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-220, y=-700), "", _const(mat, 0.22, -180, -640), "", 20, -740)
    moss_col_vi = _vi(mat, _mul(mat, _const3(mat, 0.056, 0.094, 0.036, 40, -660), "", moss_tint, "", 220, -680), "", 340, -680)
    moss_shaded = _mul(mat, moss_col_vi, "", rock_ao, "", 560, -660)

    rock_tinted = _mul(mat, sw_albedo, "", tint, "RGB", 340, -500)
    base_moss = _lerp(mat, rock_tinted, "", moss_shaded, "", moss_blend, "", 740, -520)
    rough_moss = _lerp(mat, rock_rough, "", _const(mat, 0.88, 520, 1040), "", moss_blend, "", 700, 1000)

    # Seamless pre-weather RVT terrain-contact skirt (135 cm feathered transition -> live MF_MurimWeatherSurface wets/snows rock & skirt together!)
    rvt_blend_amt = _scalar_param(mat, "RVTBlendAmount", 0.88, 520, -320)
    if (
        rvt_surface is not None
        and rvt_height is not None
        and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample")
    ):
        s_rvt_surf = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 580, -300)
        s_rvt_surf.set_editor_property("virtual_texture", rvt_surface)
        s_rvt_h = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 580, -140)
        s_rvt_h.set_editor_property("virtual_texture", rvt_height)
        if hasattr(unreal, "RuntimeVirtualTextureMipValueMode"):
            rvt_mip_c = _const(mat, 1.0, 460, -220)
            s_rvt_surf.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            _connect_rvt_input(rvt_mip_c, "", s_rvt_surf, "mip")
            s_rvt_h.set_editor_property("mip_value_mode", unreal.RuntimeVirtualTextureMipValueMode.RVTMVM_MIP_LEVEL)
            _connect_rvt_input(rvt_mip_c, "", s_rvt_h, "mip")
        wpos_z_rock = _mask(mat, wpos, "", b=True, x=580, y=-20)
        h_above = _sub(mat, wpos_z_rock, "", s_rvt_h, "WorldHeight", 700, -80)
        skirt_raw = _one_minus(mat, _sat(mat, _mul(mat, h_above, "", _const(mat, 1.0 / 135.0, 700, -20), "", 780, -60), "", 840, -60), "", 900, -60)
        rvt_rock_valid = _sat(mat, _mul(mat, _dot(mat, s_rvt_surf, "BaseColor", _const3(mat, 0.33, 0.34, 0.33, 700, -380), "", 780, -340), "", _const(mat, 25.0, 780, -400), "", 840, -340), "", 900, -340)
        skirt_noise = _add(mat, _const(mat, 0.52, 720, -220), "", _mul(mat, s_moss_noise, "R", _const(mat, 0.48, 720, -170), "", 780, -190), "", 840, -200)
        skirt_w = _sat(mat, _mul(mat, _mul(mat, skirt_raw, "", rvt_blend_amt, "", 820, -120), "", _mul(mat, skirt_noise, "", rvt_rock_valid, "", 880, -240), "", 940, -160), "", 980, -160)
        rvt_rock_tint_vi = _vi(mat, _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, 640, -440), "", _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=640, y=-500), "", _const(mat, 0.16, 640, -390), "", 760, -440), "", 860, -440)
        base_moss = _lerp(mat, base_moss, "", _mul(mat, s_rvt_surf, "BaseColor", rvt_rock_tint_vi, "", 920, -340), "", skirt_w, "", 1020, -320)
        rough_moss = _lerp(mat, rough_moss, "", s_rvt_surf, "Roughness", skirt_w, "", 1020, -60)

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, 540, 420)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, 400, 420), "", cpd_snow_bias, "DefaultValue")
    cpd_snow_bias_vi = _vi(mat, cpd_snow_bias, "", 700, 420)
    rock_weather_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.00048, -1260, 120), "", -1120, 60), "", -1000, 60)

    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_moss,
        "",
        rough_moss,
        "",
        sw_normal,
        "",
        bias_node=cpd_snow_bias_vi,
        macro_uv_node=rock_weather_uv,
        wet_rough_min_node=_const(mat, 0.36, 780, 180),
        enable_puddles=False,
        x=1160,
        y=40,
    )
    rock_post_base = wf
    rock_post_base_out = "OutBaseColor"
    rock_post_rough = wf
    rock_post_rough_out = "OutRoughness"

    # P0-02: Dedicated Horizon Ridge Aerial Perspective permutation (StaticSwitch bHorizonAerialMode=True on MI_HorizonRidge)
    # Dead-stripped 100% on MI_Rock_Mountain/MI_Debris_Solid so cliff/rock PS instructions stay strictly <= 250!
    # Dual-scale rotated macro-blended weathered mountain limestone + 3-tier misty blue-grey shan-shui aerial perspective
    # (DEC-055 Family 1 Option A) -> ZERO repeating waffle/diamond grid tiling on distant mountain peaks!
    hor_wpos_x = _mask(mat, wpos, "", r=True, x=-1040, y=-1040)
    hor_wpos_y = _mask(mat, wpos, "", g=True, x=-1040, y=-980)
    hor_wpos_z = _mask(mat, wpos, "", b=True, x=-1040, y=-920)
    # Rotated secondary macro UV (~37 deg rotated, 0.37x scale) to completely break triplanar diamond periodicity
    h_rx = _sub(mat, _mul(mat, hor_wpos_x, "", _const(mat, 0.8, -940, -1080), "", -860, -1060), "", _mul(mat, hor_wpos_y, "", _const(mat, 0.6, -940, -1020), "", -860, -1000), "", -760, -1040)
    h_ry = _add(mat, _mul(mat, hor_wpos_x, "", _const(mat, 0.6, -940, -960), "", -860, -940), "", _mul(mat, hor_wpos_y, "", _const(mat, 0.8, -940, -900), "", -860, -880), "", -760, -920)
    h_macro_scale = _mul(mat, tri_scale, "", _const(mat, 0.37, -760, -840), "", -640, -860)
    h_uv_rot = _vi(mat, _mul(mat, _append(mat, h_rx, "", _add(mat, h_ry, "", hor_wpos_z, "", -660, -920), "", -560, -980), "", h_macro_scale, "", -440, -980), "", -340, -980)
    sd_hor_macro = _sample_obj(to_d, h_uv_rot, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -180, -980)

    # Broad world-space macro breakup noise (~600 m wavelength)
    h_noise_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.000018, -560, -1120), "", -440, -1120), "", -340, -1120)
    s_hor_noise = _tex_sample(mat, snow_break_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-180, y=-1120)
    MEL.connect_material_expressions(h_noise_uv, "", s_hor_noise, "UVs")

    hor_dual_albedo = _lerp(mat, albedo_tri, "", sd_hor_macro, "RGB", _sat(mat, _add(mat, _const(mat, 0.25, 0, -1080), "", _mul(mat, s_hor_noise, "R", _const(mat, 0.65, 0, -1020), "", 100, -1040), "", 200, -1040), "", 300, -1040), "", 420, -980)
    # Soften high-frequency contrast into smooth weathered limestone & blend subtle forested lower foothills (< 190 m)
    hor_soft_rock = _lerp(mat, _const3(mat, 0.25, 0.27, 0.29, 320, -1120), "", hor_dual_albedo, "", _const(mat, 0.42, 320, -1060), "", 540, -1020)
    hor_low_veg = _one_minus(mat, _sat(mat, _mul(mat, _sub(mat, hor_wpos_z, "", _const(mat, 8000.0, 140, -1240), "", 240, -1240), "", _const(mat, 1.0 / 16000.0, 240, -1180), "", 340, -1220), "", 440, -1220), "", 540, -1220)
    hor_rock_veg = _lerp(mat, hor_soft_rock, "", _const3(mat, 0.14, 0.19, 0.15, 540, -1140), "", _mul(mat, hor_low_veg, "", _const(mat, 0.42, 540, -1280), "", 640, -1200), "", 720, -1080)
    hor_tinted = _mul(mat, hor_rock_veg, "", tint, "RGB", 840, -1060)

    # Apply Winter peak snow cap gently on horizon summits
    hor_snow_z = _sat(mat, _mul(mat, _sub(mat, hor_wpos_z, "", _const(mat, 16000.0, 620, -1340), "", 720, -1340), "", _const(mat, 1.0 / 28000.0, 720, -1280), "", 820, -1320), "", 920, -1320)
    hor_snow_w = _sat(mat, _mul(mat, _mul(mat, mpc_snow, "", _add(mat, _const(mat, 0.45, 840, -1400), "", _mul(mat, hor_snow_z, "", _const(mat, 0.55, 840, -1350), "", 940, -1380), "", 1020, -1380), "", 1100, -1320), "", _add(mat, _const(mat, 0.65, 960, -1260), "", _mul(mat, s_hor_noise, "G", _const(mat, 0.50, 960, -1200), "", 1060, -1220), "", 1140, -1220), "", 1220, -1260), "", 1300, -1260)
    hor_with_snow = _lerp(mat, hor_tinted, "", _const3(mat, 0.88, 0.92, 0.98, 1060, -1120), "", hor_snow_w, "", 1340, -1080)

    # 3-Tier Blue-Grey Shan-Shui Aerial Perspective across radial distance 1240 m -> 5600 m (SunDirection.Z aware for Night!)
    hor_r_len = _node(mat, unreal.MaterialExpressionLength, 740, -900)
    MEL.connect_material_expressions(rock_wpos_xy, "", hor_r_len, "")
    hor_tier_t = _sat(mat, _mul(mat, _sub(mat, hor_r_len, "", _const(mat, 125000.0, 840, -900), "", 940, -900), "", _const(mat, 1.0 / 420000.0, 940, -840), "", 1040, -880), "", 1140, -880)
    hor_mpc_sun = _mpc_param(mat, mpc, "SunDirection", 840, -760)
    hor_sun_up = _sat(mat, _mul(mat, _add(mat, _mask(mat, hor_mpc_sun, "", b=True, x=980, y=-760), "", _const(mat, 0.08, 980, -700), "", 1080, -740), "", _const(mat, 3.5, 1080, -680), "", 1180, -720), "", 1260, -720)
    hor_mist_col = _lerp(mat, _const3(mat, 0.045, 0.056, 0.078, 1140, -640), "", _const3(mat, 0.34, 0.46, 0.62, 1140, -560), "", hor_sun_up, "", 1360, -660)
    hor_aerial_w = _add(mat, _const(mat, 0.28, 1180, -820), "", _mul(mat, hor_tier_t, "", _const(mat, 0.62, 1180, -760), "", 1280, -800), "", 1380, -820)
    hor_final_base = _lerp(mat, hor_with_snow, "", hor_mist_col, "", hor_aerial_w, "", 1500, -880)
    hor_final_norm = _append(mat, _mul(mat, _mask(mat, n_ts_tri, "", r=True, g=True, x=1120, y=560), "", _const(mat, 0.28, 1120, 620), "", 1240, 560), "", _const(mat, 1.0, 1240, 640), "", 1360, 560)

    sw_hor_base = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, -240)
    sw_hor_base.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_base.set_editor_property("default_value", False)
    MEL.connect_material_expressions(hor_final_base, "", sw_hor_base, "True")
    MEL.connect_material_expressions(rock_post_base, rock_post_base_out, sw_hor_base, "False")

    sw_hor_rough = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, -40)
    sw_hor_rough.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_rough.set_editor_property("default_value", False)
    MEL.connect_material_expressions(_const(mat, 0.92, 1480, -80), "", sw_hor_rough, "True")
    MEL.connect_material_expressions(rock_post_rough, rock_post_rough_out, sw_hor_rough, "False")

    sw_hor_norm = _node(mat, unreal.MaterialExpressionStaticSwitchParameter, 1620, 160)
    sw_hor_norm.set_editor_property("parameter_name", "bHorizonAerialMode")
    sw_hor_norm.set_editor_property("default_value", False)
    MEL.connect_material_expressions(hor_final_norm, "", sw_hor_norm, "True")
    MEL.connect_material_expressions(wf, "OutNormal", sw_hor_norm, "False")

    MEL.connect_material_property(sw_hor_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(sw_hor_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(sw_hor_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(rock_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(_const(mat, 0.0, 1480, 420), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimRock")
    _log_material_stats(mat, "/Game/Core/M_MurimRock", max_ps=250, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 8. ART-008 Sky Cloud, Ridge Cloud-Bank & Sunlit Canopy Light Shafts (ZERO Time nodes!)
# ---------------------------------------------------------------------------

def build_m_murim_sky_cloud(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimSkyCloud", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_VOLUME)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    _set_usage(mat, "MATUSAGE_VOLUMETRIC_CLOUD")
    try:
        mat.set_editor_property("used_with_volumetric_cloud", True)
    except Exception:  # noqa: BLE001
        pass
    if not bool(mat.get_editor_property("used_with_volumetric_cloud")):
        raise RuntimeError("M_MurimSkyCloud failed to set used_with_volumetric_cloud=True")

    mpc_cov = _mpc_param(mat, mpc, "CloudCoverage", -1000, -180)
    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -1000, 40)
    mpc_wdir = _mpc_param(mat, mpc, "WindDirection", -1000, 160)

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1000, -340)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-820, y=-340)
    wpos_z = _mask(mat, wpos, "", b=True, x=-820, y=-420)
    cloud_uv_base = _mul(mat, wpos_xy, "", _const(mat, 0.00000065, -820, -260), "", -640, -300)

    macro_z_shear = _mul(mat, _const2(mat, 0.0000008, -0.0000005, -820, -480), "", wpos_z, "", -640, -440)
    detail_z_shear = _mul(mat, _const2(mat, 0.0000038, 0.0000027, -640, -520), "", wpos_z, "", -440, -480)

    wind_xy = _mask(mat, mpc_wdir, "", r=True, g=True, x=-820, y=160)
    drift = _mul(mat, wind_xy, "", _mul(mat, mpc_wtime, "", _const(mat, 0.0004, -820, 80), "", -640, 60), "", -480, 100)
    cloud_uv = _add(mat, _add(mat, cloud_uv_base, "", macro_z_shear, "", -480, -340), "", drift, "", -320, -200)
    detail_uv = _add(
        mat,
        _add(mat, _mul(mat, cloud_uv, "", _const(mat, 3.0, -320, -40), "", -180, -40), "", detail_z_shear, "", -120, -140),
        "",
        _mul(mat, drift, "", _const(mat, 1.5, -320, 40), "", -180, 40),
        "",
        -20,
        -20,
    )

    t_cloud = _load_tex("/Game/VFX/T_Sky_CloudNoise")
    s_macro = _tex_sample(mat, t_cloud, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-100, y=-240)
    MEL.connect_material_expressions(cloud_uv, "", s_macro, "UVs")
    s_detail = _tex_sample(mat, t_cloud, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=100, y=-20)
    MEL.connect_material_expressions(detail_uv, "", s_detail, "UVs")

    alt_node = _node(mat, unreal.MaterialExpressionCloudSampleAttribute, 220, 260)
    bottom_ramp = _sat(mat, _mul(mat, alt_node, "NormAltitudeInLayer", _const(mat, 7.0, 420, 300), "", 540, 240), "", 660, 240)
    top_cap = _add(mat, _const(mat, 0.54, 240, 400), "", _mul(mat, mpc_cov, "", _const(mat, 0.38, 240, 460), "", 380, 440), "", 500, 420)
    top_ramp = _sat(mat, _mul(mat, _sub(mat, top_cap, "", alt_node, "NormAltitudeInLayer", 620, 380), "", _const(mat, 4.0, 620, 460), "", 740, 380), "", 840, 380)
    vert_profile = _mul(mat, bottom_ramp, "", top_ramp, "", 940, 300)

    eroded_raw = _sub(mat, s_macro, "R", _mul(mat, _one_minus(mat, s_detail, "G", 240, 40), "", _const(mat, 0.28, 240, 110), "", 360, 40), "", 460, -140)
    dome_taper = _mul(mat, alt_node, "NormAltitudeInLayer", _const(mat, 0.22, 360, 180), "", 480, 140)
    eroded = _sub(mat, eroded_raw, "", dome_taper, "", 560, -100)
    threshold = _sub(mat, _const(mat, 0.665, -100, 180), "", _mul(mat, mpc_cov, "", _const(mat, 0.54, -100, 240), "", 60, 200), "", 240, 180)
    raw_density = _sat(mat, _mul(mat, _sub(mat, eroded, "", threshold, "", 660, -80), "", _const(mat, 5.2, 660, 20), "", 780, -60), "", 880, -60)

    density = _mul(mat, raw_density, "", vert_profile, "", 1040, 40)
    extinction = _mul(mat, density, "", _const(mat, 0.048, 1040, 140), "", 1180, 60)

    albedo = _lerp(mat, _const3(mat, 0.90, 0.93, 0.98, 880, -320), "", _const3(mat, 1.00, 0.99, 0.97, 880, -220), "", alt_node, "NormAltitudeInLayer", 1080, -260)
    MEL.connect_material_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(extinction, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    if hasattr(unreal, "MaterialExpressionVolumetricAdvancedMaterialOutput"):
        v_adv = _node(mat, unreal.MaterialExpressionVolumetricAdvancedMaterialOutput, 1180, 280)
        for prop_name, val in (
            ("const_phase_g", 0.55),
            ("const_phase_g2", -0.35),
            ("const_phase_blend", 0.50),
            ("multi_scattering_approximation_octave_count", 1),
            ("const_multi_scattering_contribution", 0.78),
            ("const_multi_scattering_occlusion", 0.35),
            ("const_multi_scattering_eccentricity", 0.50),
            ("gray_scale_material", True),
            ("ray_march_volume_shadow", False),
        ):
            try:
                v_adv.set_editor_property(prop_name, val)
            except Exception:  # noqa: BLE001
                pass

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimSkyCloud")
    _log_material_stats(mat, "/Game/Core/M_MurimSkyCloud", max_samplers=12)
    return mat


def build_m_murim_ridge_cloud(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    """ART-008 Drifting Distant Ridge Cloud-Bank material (MPC.WindTime scrolling, ZERO Time nodes)."""
    mat = _load_or_create("/Game/Core", "M_MurimRidgeCloud", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")

    p_drift = _scalar_param(mat, "DriftSpeed", 0.0085, -1100, -180)
    p_opac = _scalar_param(mat, "BaseOpacity", 0.88, -1100, 120)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 2800.0, 200, 320)
    p_day_tint = _vector_param(mat, "DayCloudTint", (1.35, 1.40, 1.48, 1.0), -600, -340)
    p_night_tint = _vector_param(mat, "NightCloudTint", (0.14, 0.19, 0.28, 1.0), -600, -200)

    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -1100, -80)
    mpc_mist = _mpc_param(mat, mpc, "MistDensity", -1100, 240)
    mpc_morning = _mpc_param(mat, mpc, "MorningMistWeight", -1100, 340)
    mpc_sun_dir = _mpc_param(mat, mpc, "SunDirection", -1100, -320)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -40)
    u_scroll = _mul(mat, mpc_wtime, "", p_drift, "", -860, -120)
    uv_shifted = _add(mat, uv0, "", _append(mat, u_scroll, "", _const(mat, 0.0, -760, -20), "", -660, -80), "", -540, -60)

    # T_VFX_RidgeCloud_D uses X Wrap / Y Clamp on the imported asset -> use Texture Group / FromTextureAsset sampler!
    tex_rc = _load_tex("/Game/VFX/T_VFX_RidgeCloud_D")
    s_rc = _node(mat, unreal.MaterialExpressionTextureSampleParameter2D, -380, -60)
    s_rc.set_editor_property("parameter_name", "RidgeCloudTexture")
    s_rc.set_editor_property("texture", tex_rc)
    s_rc.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    MEL.connect_material_expressions(uv_shifted, "", s_rc, "UVs")

    # Smooth horizontal ends fade so ribbon ends never clip harshly
    uv_x = _mask(mat, uv0, "", r=True, x=-860, y=60)
    edge_l = _sat(mat, _mul(mat, uv_x, "", _const(mat, 6.0, -720, 60), "", -600, 60), "", -480, 60)
    edge_r = _sat(mat, _mul(mat, _one_minus(mat, uv_x, "", -720, 120), "", _const(mat, 6.0, -600, 140), "", -480, 120), "", -360, 120)
    edge_mask = _mul(mat, edge_l, "", edge_r, "", -220, 90)

    # Crisp clean alpine white in Day, muted cool silver-slate at Night (DEC-055 Family 3 Option B / P1-03)
    sun_up = _sat(mat, _mul(mat, _add(mat, _mask(mat, mpc_sun_dir, "", b=True, x=-900, y=-320), "", _const(mat, 0.08, -780, -280), "", -660, -320), "", _const(mat, 3.5, -560, -280), "", -460, -320), "", -340, -320)
    cloud_tint = _lerp(mat, p_night_tint, "RGB", p_day_tint, "RGB", sun_up, "", -140, -260)
    emissive = _mul(mat, s_rc, "RGB", cloud_tint, "", 120, -180)

    # Clearly legible alpine ridge cloud ribbons in Clear (0.72 floor), lifted cleanly in Dawn Morning Mist & Overcast Mist!
    mist_drive = _max_node(mat, _const(mat, 0.72, -820, 200), "", _max_node(mat, _mul(mat, mpc_mist, "", _const(mat, 1.00, -900, 260), "", -780, 260), "", _mul(mat, mpc_morning, "", _const(mat, 0.95, -900, 360), "", -780, 360), "", -640, 300), "", -480, 240)
    rc_alpha_boost = _sat(mat, _mul(mat, s_rc, "A", _const(mat, 2.85, -220, 10), "", -120, 40), "", -40, 40)
    raw_opac = _mul(mat, _mul(mat, rc_alpha_boost, "", edge_mask, "", 20, 80), "", _mul(mat, p_opac, "", mist_drive, "", -60, 200), "", 140, 120)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 340, 160)
    MEL.connect_material_expressions(raw_opac, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimRidgeCloud")
    _log_material_stats(mat, "/Game/Core/M_MurimRidgeCloud", max_samplers=12)
    return mat


def build_m_murim_light_shaft(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    """ART-008 Sunlit Canopy Light Shaft material (gated by MPC.SunbeamIntensity, shimmer via MPC.WindTime)."""
    mat = _load_or_create("/Game/Core", "M_MurimLightShaft", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")

    # DEC-055 Family 3 Option B / DEC-057 (VR2-P0-07): Unmistakable pale-gold Clear Day canopy shafts AND
    # bTwilightOnly=1.0 Dawn/Dusk golden-hour valley sunbeams (gated strictly by MPC.TimeOfDay01 * MPC.SunbeamIntensity)!
    p_tint = _vector_param(mat, "ShaftTint", (1.00, 0.93, 0.72, 1.0), -760, -280)
    p_intensity = _scalar_param(mat, "ShaftIntensity", 2.15, -760, -140)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 280.0, 260, 220)
    p_twilight_only = _scalar_param(mat, "bTwilightOnly", 0.0, -760, -60)

    mpc_sunbeam = _mpc_param(mat, mpc, "SunbeamIntensity", -960, 240)
    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -960, 360)
    mpc_tod = _mpc_param(mat, mpc, "TimeOfDay01", -960, 460)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -960, 0)
    u = _mask(mat, uv0, "", r=True, x=-780, y=-40)
    v = _mask(mat, uv0, "", g=True, x=-780, y=40)

    # Soft horizontal beam bell curve: sin(u * 0.5)^2 (UE5 Sine Period=1.0 -> 0 at edges, 1 at u=0.5)
    u_sin = _node(mat, unreal.MaterialExpressionSine, -560, -40)
    MEL.connect_material_expressions(_mul(mat, u, "", _const(mat, 0.5, -660, -20), "", -620, -40), "", u_sin, "")
    u_beam = _mul(mat, _sat(mat, u_sin, "", -440, -40), "", _sat(mat, u_sin, "", -440, -40), "", -300, -40)

    # Vertical shaft fade: smooth top entry + long graceful downward taper
    v_top = _sat(mat, _mul(mat, v, "", _const(mat, 5.0, -660, 40), "", -540, 40), "", -420, 40)
    v_bot = _sat(mat, _mul(mat, _one_minus(mat, v, "", -660, 110), "", _const(mat, 1.35, -540, 120), "", -420, 110), "", -300, 110)
    v_taper = _mul(mat, v_top, "", _mul(mat, v_bot, "", v_bot, "", -180, 110), "", -40, 80)

    # Crisp internal ray striations gently shimmering via MPC.WindTime (100% frozen on Pause!)
    ray_phase = _add(mat, _mul(mat, u, "", _const(mat, 3.0, -760, 300), "", -640, 300), "", _mul(mat, mpc_wtime, "", _const(mat, 0.045, -760, 380), "", -640, 380), "", -480, 340)
    ray_sin = _node(mat, unreal.MaterialExpressionSine, -340, 340)
    MEL.connect_material_expressions(ray_phase, "", ray_sin, "")
    ray_shimmer = _add(mat, _const(mat, 0.62, -200, 300), "", _mul(mat, ray_sin, "", _const(mat, 0.38, -200, 360), "", -80, 340), "", 40, 320)

    # Gentle grazing view-angle fade so cards stay crisp from angled top-down cameras while fading cleanly strictly edge-on
    cam_v = _node(mat, unreal.MaterialExpressionCameraVectorWS, -540, 480)
    pnorm = _node(mat, unreal.MaterialExpressionPixelNormalWS, -540, 560)
    ndotv = _abs(mat, _dot(mat, cam_v, "", pnorm, "", -360, 520), "", -220, 520)
    edge_view_fade = _sat(mat, _mul(mat, ndotv, "", _const(mat, 2.2, -160, 560), "", -80, 520), "", 20, 520)

    dawn_bell = _one_minus(mat, _sat(mat, _mul(mat, _abs(mat, _sub(mat, mpc_tod, "", _const(mat, 0.25, -800, 480), "", -700, 460), "", -600, 460), "", _const(mat, 1.0 / 0.062, -600, 520), "", -480, 460), "", -380, 460), "", -280, 460)
    dusk_bell = _one_minus(mat, _sat(mat, _mul(mat, _abs(mat, _sub(mat, mpc_tod, "", _const(mat, 0.79, -800, 560), "", -700, 560), "", -600, 560), "", _const(mat, 1.0 / 0.062, -600, 620), "", -480, 560), "", -380, 560), "", -280, 560)
    twilight_gate = _max_node(mat, dawn_bell, "", dusk_bell, "", -160, 500)
    phase_gate = _lerp(mat, _const(mat, 1.0, -160, 420), "", twilight_gate, "", p_twilight_only, "", 0, 460)

    beam_mask = _mul(mat, _mul(mat, u_beam, "", v_taper, "", 120, 20), "", _mul(mat, ray_shimmer, "", edge_view_fade, "", 160, 400), "", 280, 120)
    gated_mask = _mul(mat, _mul(mat, beam_mask, "", _sat(mat, mpc_sunbeam, "", 160, 240), "", 360, 160), "", phase_gate, "", 440, 180)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 540, 180)
    MEL.connect_material_expressions(gated_mask, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    emissive = _mul(mat, _mul(mat, p_tint, "RGB", p_intensity, "", 220, -200), "", dfade, "", 720, -60)
    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimLightShaft")
    _log_material_stats(mat, "/Game/Core/M_MurimLightShaft", max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 9. M_MurimVfxSprite & M_VFX_RainSplashRipple + 9 MI_VFX_* (ART-009, ART-019)
# ---------------------------------------------------------------------------

VFX_SPRITE_GATE_PARAMS: Tuple[str, ...] = (
    "UseMistMPC",
    "UseRainMPC",
    "UseSnowMPC",
    "UseAutumnMPC",
    "UseBlossomMPC",
    "UseSunlitMoteMPC",
    "UseFireflyMPC",
    "UseWindStreakMPC",
)

VFX_SPRITE_MI_CONFIGS: Dict[str, Dict[str, object]] = {
    # ART-009: Core 4 Weather Systems (Pass 1 Remediation P0-05 / P0-06 / VR-P1-02 / VR-P1-05)
    "MI_VFX_Mist": {
        "tex": "/Game/VFX/T_VFX_MistWisp_D",
        "tint": (0.89, 0.94, 1.00, 1.0),
        "opac": 0.088,
        "alpha_boost": 1.05,
        "boost": 1.24,
        "dfade": 2600.0,
        "gate": "UseMistMPC",
        "rand_2x2": 0.0,
        "size_scale": 4.50,
        "size_var": 0.95,
        "vspread": 680.0,
        "hspread": 16500.0,
        "near_start": 11000.0,
        "near_end": 21000.0,
    },
    "MI_VFX_Rain": {
        "tex": "/Game/VFX/T_VFX_RainStreak_D",
        "tint": (0.86, 0.92, 0.98, 1.0),
        "opac": 0.36,
        "alpha_boost": 1.15,
        "boost": 1.00,
        "dfade": 30.0,
        "gate": "UseRainMPC",
        "rand_2x2": 0.0,
        "size_scale": 1.05,
        "size_var": 0.14,
        "vspread": 600.0,
        "hspread": 400.0,
        "near_start": 450.0,
        "near_end": 800.0,
    },
    "MI_VFX_Snow": {
        "tex": "/Game/VFX/T_VFX_Snowflake_D",
        "tint": (0.96, 0.98, 1.00, 1.0),
        "opac": 0.62,
        "alpha_boost": 0.92,
        "boost": 1.05,
        "dfade": 28.0,
        "gate": "UseSnowMPC",
        "rand_2x2": 0.0,
        "size_scale": 0.88,
        "size_var": 0.28,
        "vspread": 1350.0,
        "hspread": 2400.0,
        "near_start": 520.0,
        "near_end": 920.0,
    },
    "MI_VFX_AutumnLeaf": {
        "tex": "/Game/VFX/T_VFX_AutumnLeaf_D",
        "tint": (1.30, 1.18, 1.04, 1.0),
        "opac": 0.92,
        "alpha_boost": 1.10,
        "boost": 1.24,
        "dfade": 18.0,
        "gate": "UseAutumnMPC",
        "rand_2x2": 1.0,
        "size_scale": 1.15,
        "size_var": 0.25,
        "vspread": 1400.0,
        "hspread": 3200.0,
        "near_start": 500.0,
        "near_end": 900.0,
    },
    # ART-019: 4 Contracted Ambient Living-World Layers (DEC-055 Family 4 Option A — Whisper-Subtle Wuxia)
    "MI_VFX_BlossomPetal": {
        "tex": "/Game/VFX/T_VFX_BlossomPetal_D",
        "tint": (1.20, 0.86, 0.92, 1.0),
        "opac": 0.95,
        "alpha_boost": 1.20,
        "boost": 1.58,
        "dfade": 18.0,
        "gate": "UseBlossomMPC",
        "rand_2x2": 1.0,
        "size_scale": 1.65,
        "size_var": 0.32,
        "vspread": 580.0,
        "hspread": 1750.0,
        "near_start": 420.0,
        "near_end": 760.0,
    },
    "MI_VFX_SunlitMote": {
        "tex": "/Game/VFX/T_VFX_SunlitMote_D",
        "tint": (1.00, 0.93, 0.72, 1.0),
        "opac": 0.72,
        "alpha_boost": 1.20,
        "boost": 1.85,
        "dfade": 32.0,
        "gate": "UseSunlitMoteMPC",
        "rand_2x2": 0.0,
        "size_scale": 1.42,
        "size_var": 0.35,
        "vspread": 520.0,
        "hspread": 1400.0,
        "near_start": 450.0,
        "near_end": 800.0,
    },
    "MI_VFX_Firefly": {
        "tex": "/Game/VFX/T_VFX_FireflyGlow_D",
        "tint": (1.00, 0.85, 0.38, 1.0),
        "opac": 0.92,
        "alpha_boost": 1.05,
        "boost": 5.60,
        "dfade": 24.0,
        "gate": "UseFireflyMPC",
        "rand_2x2": 0.0,
        "size_scale": 1.48,
        "size_var": 0.36,
        "vspread": 190.0,
        "hspread": 1850.0,
        "near_start": 420.0,
        "near_end": 760.0,
    },
    "MI_VFX_WindStreak": {
        "tex": "/Game/VFX/T_VFX_WindStreak_D",
        "tint": (0.96, 0.99, 1.00, 1.0),
        "opac": 0.085,
        "alpha_boost": 0.85,
        "boost": 1.35,
        "dfade": 240.0,
        "gate": "UseWindStreakMPC",
        "rand_2x2": 0.0,
        "size_scale": 1.45,
        "size_var": 0.25,
        "vspread": 420.0,
        "hspread": 5200.0,
        "near_start": 600.0,
        "near_end": 1100.0,
    },
}


def _create_mi(pkg_dir: str, mi_name: str, parent: unreal.Material) -> unreal.MaterialInstanceConstant:
    mi = _load_or_create(pkg_dir, mi_name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    return mi


def _apply_vfx_sprite_mi_config(
    mi: unreal.MaterialInstanceConstant,
    cfg: Dict[str, object],
) -> None:
    MEL.set_material_instance_texture_parameter_value(mi, "SpriteTexture", _load_tex(str(cfg["tex"])))
    MEL.set_material_instance_vector_parameter_value(mi, "SpriteTint", unreal.LinearColor(*cfg["tint"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "OpacityScale", float(cfg["opac"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "AlphaBoost", float(cfg["alpha_boost"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveBoost", float(cfg["boost"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "DepthFadeDistance", float(cfg["dfade"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "bRandom2x2SubUV", float(cfg["rand_2x2"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "SpriteSizeScale", float(cfg["size_scale"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "SpriteSizeVar", float(cfg["size_var"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "VerticalSpreadCm", float(cfg["vspread"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "HorizontalSpreadCm", float(cfg["hspread"]))
    MEL.set_material_instance_scalar_parameter_value(mi, "NearFadeStartCm", float(cfg.get("near_start", 450.0)))
    MEL.set_material_instance_scalar_parameter_value(mi, "NearFadeEndCm", float(cfg.get("near_end", 850.0)))
    for gname in VFX_SPRITE_GATE_PARAMS:
        MEL.set_material_instance_scalar_parameter_value(mi, gname, 1.0 if gname == cfg["gate"] else 0.0)


def build_vfx_materials(mpc: unreal.MaterialParameterCollection) -> Dict[str, unreal.MaterialInstanceConstant]:
    # 9a. Contracted M_MurimVfxSprite reading MPC.{BlossomPetalWeight,SunlitMoteWeight,FireflyWeight,WindGustStrength} directly
    #     Pass 1 Remediation (P0-06 / VR-P1-05):
    #       - Removes frac(uv0 + q) mipmap derivative jump & applies [0.025, 0.975] SubUV cell inset + border alpha zeroing
    #         so NS_AutumnLeaves & NS_SpringBlossomPetals have ZERO 1px square quad wireframe outlines!
    #       - Adds camera-near fade (NearFadeStartCm..NearFadeEndCm, default 450..850 cm) so giant snowflakes/leaves
    #         NEVER clip the camera lens!
    mat = _load_or_create("/Game/VFX", "M_MurimVfxSprite", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    _set_usage(mat, "MATUSAGE_NIAGARA_SPRITES")

    t_mist = _load_tex("/Game/VFX/T_VFX_MistWisp_D")
    p_tint = _vector_param(mat, "SpriteTint", (1.0, 1.0, 1.0, 1.0), -640, -60)
    p_opac = _scalar_param(mat, "OpacityScale", 0.90, -640, 140)
    p_alpha_boost = _scalar_param(mat, "AlphaBoost", 1.00, -640, 200)
    p_boost = _scalar_param(mat, "EmissiveBoost", 0.95, -640, -180)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 40.0, -200, 320)
    p_rand_2x2 = _scalar_param(mat, "bRandom2x2SubUV", 0.0, -1100, -280)
    p_size_scale = _scalar_param(mat, "SpriteSizeScale", 1.0, -1100, 1520)
    p_size_var = _scalar_param(mat, "SpriteSizeVar", 0.0, -1100, 1600)
    p_vspread = _scalar_param(mat, "VerticalSpreadCm", 0.0, -1100, 1700)
    p_hspread = _scalar_param(mat, "HorizontalSpreadCm", 0.0, -1100, 1780)
    p_near_start = _scalar_param(mat, "NearFadeStartCm", 450.0, -200, 420)
    p_near_end = _scalar_param(mat, "NearFadeEndCm", 850.0, -200, 500)

    # Derivative-safe SubUV cell inset (NO frac() wrap jump!) + continuous [0.025, 0.975] cell border mask!
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -480)
    prand = _node(mat, unreal.MaterialExpressionParticleRandom, -1100, -380)
    uv_x = _mask(mat, uv0, "", r=True, x=-940, y=-540)
    uv_y = _mask(mat, uv0, "", g=True, x=-940, y=-460)
    # Smooth C-infinity inward pull toward each 0.5x0.5 SubUV quadrant center (zero mip derivative spikes!)
    sin_u = _node(mat, unreal.MaterialExpressionSine, -780, -560)
    MEL.connect_material_expressions(_mul(mat, uv_x, "", _const(mat, 2.0, -860, -560), "", -840, -560), "", sin_u, "")
    sin_v = _node(mat, unreal.MaterialExpressionSine, -780, -480)
    MEL.connect_material_expressions(_mul(mat, uv_y, "", _const(mat, 2.0, -860, -480), "", -840, -480), "", sin_v, "")
    uv_inset = _add(mat, uv0, "", _mul(mat, _append(mat, sin_u, "", sin_v, "", -660, -520), "", _const(mat, 0.012, -660, -440), "", -540, -500), "", -420, -480)
    final_uv = _lerp(mat, uv0, "", uv_inset, "", p_rand_2x2, "", -280, -440)

    # Continuous distance to nearest 2x2 cell boundary: 0.0 at 0.0/0.5/1.0, 0.5 at cell centers 0.25/0.75
    cell_dx = _sub(mat, _const(mat, 0.5, -760, -340), "", _abs(mat, _sub(mat, _frac(mat, _mul(mat, uv_x, "", _const(mat, 2.0, -960, -320), "", -880, -320), "", -800, -320), "", _const(mat, 0.5, -800, -270), "", -720, -300), "", -640, -300), "", -560, -320)
    cell_dy = _sub(mat, _const(mat, 0.5, -760, -200), "", _abs(mat, _sub(mat, _frac(mat, _mul(mat, uv_y, "", _const(mat, 2.0, -960, -180), "", -880, -180), "", -800, -180), "", _const(mat, 0.5, -800, -130), "", -720, -160), "", -640, -160), "", -560, -180)
    bx_mask = _sat(mat, _mul(mat, _sub(mat, cell_dx, "", _const(mat, 0.025, -480, -360), "", -400, -320), "", _const(mat, 40.0, -400, -270), "", -300, -320), "", -200, -320)
    by_mask = _sat(mat, _mul(mat, _sub(mat, cell_dy, "", _const(mat, 0.025, -480, -220), "", -400, -180), "", _const(mat, 40.0, -400, -130), "", -300, -180), "", -200, -180)
    subuv_border_mask = _lerp(mat, _const(mat, 1.0, -140, -360), "", _mul(mat, bx_mask, "", by_mask, "", -80, -260), "", p_rand_2x2, "", 40, -280)

    s_tex = _tex_param(mat, "SpriteTexture", t_mist, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=-140, y=-180)
    MEL.connect_material_expressions(final_uv, "", s_tex, "UVs")

    pcol = _node(mat, unreal.MaterialExpressionParticleColor, -640, 260)

    rel_t = _node(mat, unreal.MaterialExpressionParticleRelativeTime, -640, 380)
    fade_in = _sat(mat, _mul(mat, rel_t, "", _const(mat, 5.0, -480, 360), "", -360, 360), "", -240, 360)
    fade_out = _sat(mat, _mul(mat, _one_minus(mat, rel_t, "", -480, 440), "", _const(mat, 4.0, -480, 500), "", -360, 460), "", -240, 460)
    life_fade = _mul(mat, fade_in, "", fade_out, "", -100, 400)

    # Exact DEC-056 MPC visibility gates (ZERO approximate shader-side formulas!)
    p_use_mist = _scalar_param(mat, "UseMistMPC", 0.0, -960, 560)
    p_use_rain = _scalar_param(mat, "UseRainMPC", 0.0, -960, 640)
    p_use_snow = _scalar_param(mat, "UseSnowMPC", 0.0, -960, 720)
    p_use_autumn = _scalar_param(mat, "UseAutumnMPC", 0.0, -960, 800)
    p_use_blossom = _scalar_param(mat, "UseBlossomMPC", 0.0, -960, 1080)
    p_use_mote = _scalar_param(mat, "UseSunlitMoteMPC", 0.0, -960, 1160)
    p_use_firefly = _scalar_param(mat, "UseFireflyMPC", 0.0, -960, 1240)
    p_use_wind = _scalar_param(mat, "UseWindStreakMPC", 0.0, -960, 1320)

    mpc_mist = _mpc_param(mat, mpc, "MistDensity", -780, 560)
    mpc_morning = _mpc_param(mat, mpc, "MorningMistWeight", -780, 620)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -780, 700)
    mpc_snow = _mpc_param(mat, mpc, "SnowIntensity", -780, 780)
    mpc_autumn = _mpc_param(mat, mpc, "AutumnLeafFallActive", -780, 860)
    mpc_blossom_w = _mpc_param(mat, mpc, "BlossomPetalWeight", -780, 1080)
    mpc_mote_w = _mpc_param(mat, mpc, "SunlitMoteWeight", -780, 1160)
    mpc_firefly_w = _mpc_param(mat, mpc, "FireflyWeight", -780, 1240)
    mpc_gust_w = _mpc_param(mat, mpc, "WindGustStrength", -780, 1320)

    # Mist mirrors ComputeCombinedValleyMistRate in MurimTimeWeatherSubsystem.cpp (0.0 in Winter Clear Dawn)
    precip_suppress = _one_minus(mat, _sat(mat, _mul(mat, _add(mat, mpc_rain, "", mpc_snow, "", -620, 740), "", _const(mat, 4.0, -500, 740), "", -380, 740), "", -260, 740), "", -140, 740)
    mist_only = _mul(mat, _sat(mat, _mul(mat, _sub(mat, mpc_mist, "", _const(mat, 0.10, -620, 560), "", -500, 560), "", _const(mat, 1.0 / 0.75, -500, 620), "", -380, 560), "", -260, 560), "", precip_suppress, "", -40, 580)
    mist_vis = _max_node(mat, mist_only, "", _mul(mat, _sat(mat, mpc_morning, "", -620, 640), "", _const(mat, 0.45, -500, 640), "", -380, 640), "", 80, 600)

    rain_vis = _sat(mat, _mul(mat, mpc_rain, "", _const(mat, 2.0, -620, 700), "", -460, 700), "", -300, 700)
    snow_vis = _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 2.0, -620, 780), "", -460, 780), "", -300, 780)
    autumn_vis = _sat(mat, _mul(mat, mpc_autumn, "", _const(mat, 2.0, -620, 860), "", -460, 860), "", -300, 860)

    blossom_vis = _sat(mat, _mul(mat, mpc_blossom_w, "", _const(mat, 2.0, -620, 1080), "", -460, 1080), "", -300, 1080)
    mote_vis = _sat(mat, _mul(mat, mpc_mote_w, "", _const(mat, 2.0, -620, 1160), "", -460, 1160), "", -300, 1160)
    firefly_vis = _sat(mat, _mul(mat, mpc_firefly_w, "", _const(mat, 2.0, -620, 1240), "", -460, 1240), "", -300, 1240)
    wind_vis = _sat(mat, _mul(mat, mpc_gust_w, "", _const(mat, 1.45, -620, 1320), "", -460, 1320), "", -300, 1320)

    gate_mr = _add(mat, _mul(mat, p_use_mist, "", mist_vis, "", 180, 600), "", _mul(mat, p_use_rain, "", rain_vis, "", 180, 700), "", 320, 640)
    gate_sa = _add(mat, _mul(mat, p_use_snow, "", snow_vis, "", 180, 780), "", _mul(mat, p_use_autumn, "", autumn_vis, "", 180, 860), "", 320, 820)
    gate_bm = _add(mat, _mul(mat, p_use_blossom, "", blossom_vis, "", 180, 1080), "", _mul(mat, p_use_mote, "", mote_vis, "", 180, 1160), "", 320, 1120)
    gate_fw = _add(mat, _mul(mat, p_use_firefly, "", firefly_vis, "", 180, 1240), "", _mul(mat, p_use_wind, "", wind_vis, "", 180, 1320), "", 320, 1280)
    mpc_gate = _sat(mat, _add(mat, _add(mat, gate_mr, "", gate_sa, "", 440, 720), "", _add(mat, gate_bm, "", gate_fw, "", 440, 1200), "", 560, 920), "", 680, 920)

    color_mul = _mul(mat, _mul(mat, s_tex, "RGB", p_tint, "RGB", -100, -140), "", pcol, "RGB", 60, -140)
    emissive = _mul(mat, color_mul, "", p_boost, "", 240, -140)

    # Crisp alpha floor on 2x2 cutout sprites + zero outer 2.5% SubUV border + smooth camera-near fade (< 6 m)!
    cutout_alpha = _sat(mat, _mul(mat, _sub(mat, s_tex, "A", _const(mat, 0.08, -160, 80), "", -80, 80), "", _const(mat, 1.0 / 0.92, -80, 120), "", 0, 80), "", 80, 80)
    clean_alpha = _lerp(mat, s_tex, "A", cutout_alpha, "", p_rand_2x2, "", 120, 120)
    tex_alpha = _mul(mat, _sat(mat, _mul(mat, clean_alpha, "", p_alpha_boost, "", 200, 140), "", 280, 140), "", subuv_border_mask, "", 340, 100)

    vfx_pdepth = _node(mat, unreal.MaterialExpressionPixelDepth, -200, 580)
    near_span = _max_node(mat, _sub(mat, p_near_end, "", p_near_start, "", -40, 480), "", _const(mat, 1.0, -40, 540), "", 60, 480)
    near_cam_fade = _sat(mat, _div(mat, _sub(mat, vfx_pdepth, "", p_near_start, "", 60, 560), "", near_span, "", 180, 520), "", 280, 520)

    opac_base = _mul(mat, tex_alpha, "", _mul(mat, p_opac, "", life_fade, "", 80, 240), "", 240, 180)
    opac_gated = _mul(mat, _mul(mat, opac_base, "", mpc_gate, "", 360, 200), "", near_cam_fade, "", 440, 220)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 560, 200)
    MEL.connect_material_expressions(opac_gated, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    # Per-particle crisp size scaling + static frustum volume fill (constant ParticleRandom -> 100% frozen on Pause)
    v_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -920, 1480)
    v_ppos = _node(mat, unreal.MaterialExpressionParticlePositionWS, -920, 1580)
    v_corner = _sub(mat, v_wpos, "", v_ppos, "", -720, 1520)
    sz_lo = _sub(mat, p_size_scale, "", p_size_var, "", -840, 1660)
    sz_hi = _add(mat, p_size_scale, "", p_size_var, "", -840, 1740)
    sz_rand = _lerp(mat, sz_lo, "", sz_hi, "", prand, "", -660, 1680)
    wpo_size = _mul(mat, v_corner, "", _sub(mat, sz_rand, "", _const(mat, 1.0, -520, 1740), "", -420, 1680), "", -260, 1580)

    rx_n = _sub(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 37.7, -860, 1840), "", -740, 1840), "", -620, 1840), "", _const(mat, 0.50, -620, 1900), "", -480, 1840)
    ry_n = _sub(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 53.3, -860, 1940), "", -740, 1940), "", -620, 1940), "", _const(mat, 0.50, -620, 2000), "", -480, 1940)
    rz_n = _sub(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 73.1, -860, 2040), "", -740, 2040), "", -620, 2040), "", _const(mat, 0.62, -620, 2100), "", -480, 2040)
    spread_xy = _append(mat, _mul(mat, rx_n, "", p_hspread, "", -300, 1840), "", _mul(mat, ry_n, "", p_hspread, "", -300, 1940), "", -140, 1880)
    spread_xyz = _append(mat, spread_xy, "", _mul(mat, rz_n, "", p_vspread, "", -300, 2040), "", 40, 1940)
    sprite_wpo = _add(mat, wpo_size, "", spread_xyz, "", 240, 1720)

    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(sprite_wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/VFX/M_MurimVfxSprite")
    _log_material_stats(mat, "/Game/VFX/M_MurimVfxSprite", max_samplers=12)

    # 9b. P0-05: Delicate additive water-glint rain splash rings (ZERO opaque white/grey "poker-chip" target discs on mud/rocks!)
    mat_rip = _load_or_create("/Game/VFX", "M_VFX_RainSplashRipple", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat_rip)
    mat_rip.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat_rip.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat_rip.set_editor_property("two_sided", True)
    _set_usage(mat_rip, "MATUSAGE_NIAGARA_SPRITES")

    tex_rip_n = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")
    s_rip_n = _tex_param(mat_rip, "RippleNormal", tex_rip_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=-640, y=-120)
    r_tint = _vector_param(mat_rip, "RippleTint", (0.78, 0.86, 0.94, 1.0), -640, -300)
    r_opac = _scalar_param(mat_rip, "OpacityScale", 0.14, -640, 140)
    r_boost = _scalar_param(mat_rip, "EmissiveBoost", 0.36, -640, -420)
    r_size_scale = _scalar_param(mat_rip, "SpriteSizeScale", 0.68, -640, 760)

    r_pcol = _node(mat_rip, unreal.MaterialExpressionParticleColor, -640, 260)
    r_rel_t = _node(mat_rip, unreal.MaterialExpressionParticleRelativeTime, -640, 380)
    r_prand = _node(mat_rip, unreal.MaterialExpressionParticleRandom, -640, 960)
    r_mpc_rain = _mpc_param(mat_rip, mpc, "RainIntensity", -640, 500)

    rip_xy = _mask(mat_rip, s_rip_n, "RGB", r=True, g=True, x=-400, y=-120)
    rip_len = _node(mat_rip, unreal.MaterialExpressionLength, -240, -120)
    MEL.connect_material_expressions(rip_xy, "", rip_len, "")
    ring_raw = _sat(mat_rip, _mul(mat_rip, rip_len, "", _const(mat_rip, 2.0, -120, -40), "", -20, -100), "", 80, -100)
    # Sharpened thin translucent ring crest (no filled grey disc!)
    ring_mask = _mul(mat_rip, _mul(mat_rip, ring_raw, "", ring_raw, "", 160, -100), "", ring_raw, "", 240, -100)

    r_uv = _node(mat_rip, unreal.MaterialExpressionTextureCoordinate, -640, 620)
    r_rad_v = _sub(mat_rip, r_uv, "", _const2(mat_rip, 0.5, 0.5, -500, 680), "", -360, 620)
    r_rad = _node(mat_rip, unreal.MaterialExpressionLength, -200, 620)
    MEL.connect_material_expressions(r_rad_v, "", r_rad, "")
    radial_fade = _sat(mat_rip, _mul(mat_rip, _sub(mat_rip, _const(mat_rip, 0.46, -60, 560), "", r_rad, "", 60, 600), "", _const(mat_rip, 6.0, 60, 680), "", 200, 600), "", 320, 600)

    r_life = _mul(
        mat_rip,
        _sat(mat_rip, _mul(mat_rip, r_rel_t, "", _const(mat_rip, 8.0, -460, 360), "", -320, 360), "", -180, 360),
        "",
        _one_minus(mat_rip, r_rel_t, "", -320, 440),
        "",
        -20,
        400,
    )
    r_rain_gate = _sat(mat_rip, _mul(mat_rip, r_mpc_rain, "", _const(mat_rip, 2.0, -460, 500), "", -300, 500), "", -140, 500)
    r_pdepth = _node(mat_rip, unreal.MaterialExpressionPixelDepth, -120, 700)
    r_near_fade = _sat(mat_rip, _mul(mat_rip, _sub(mat_rip, r_pdepth, "", _const(mat_rip, 450.0, 0, 720), "", 100, 700), "", _const(mat_rip, 1.0 / 350.0, 100, 760), "", 220, 700), "", 340, 700)

    r_alpha_raw = _mul(
        mat_rip,
        _mul(mat_rip, _mul(mat_rip, ring_mask, "", radial_fade, "", 340, -60), "", r_opac, "", 480, 60),
        "",
        _mul(mat_rip, _mul(mat_rip, r_life, "", r_rain_gate, "", 240, 440), "", r_near_fade, "", 420, 480),
        "",
        600,
        140,
    )
    r_dfade = _node(mat_rip, unreal.MaterialExpressionDepthFade, 720, 140)
    MEL.connect_material_expressions(r_alpha_raw, "", r_dfade, "Opacity")
    MEL.connect_material_expressions(_const(mat_rip, 35.0, 580, 240), "", r_dfade, "FadeDistance")

    # Additive blend uses Emissive * Opacity so delicate water-glint rings NEVER stamp grey/white opaque discs!
    r_emissive = _mul(mat_rip, _mul(mat_rip, _mul(mat_rip, r_tint, "RGB", r_pcol, "RGB", -180, -300), "", r_boost, "", 80, -300), "", r_dfade, "", 840, -140)

    # Multi-scale randomized 0.55..1.45x delicate splash jitter per particle (ART-009)
    r_jitter = _lerp(mat_rip, _const(mat_rip, 0.55, -480, 960), "", _const(mat_rip, 1.45, -480, 1020), "", r_prand, "", -320, 980)
    r_final_scale = _mul(mat_rip, r_size_scale, "", r_jitter, "", -160, 880)
    r_wpos = _node(mat_rip, unreal.MaterialExpressionWorldPosition, -460, 820)
    r_ppos = _node(mat_rip, unreal.MaterialExpressionParticlePositionWS, -460, 900)
    r_corner = _sub(mat_rip, r_wpos, "", r_ppos, "", -260, 820)
    r_wpo = _mul(mat_rip, r_corner, "", _sub(mat_rip, r_final_scale, "", _const(mat_rip, 1.0, -160, 760), "", 0, 840), "", 160, 840)

    MEL.connect_material_property(r_emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(r_dfade, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(r_wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(mat_rip)
    _save_asset(mat_rip, "/Game/VFX/M_VFX_RainSplashRipple")
    _log_material_stats(mat_rip, "/Game/VFX/M_VFX_RainSplashRipple", max_samplers=12)

    instances: Dict[str, unreal.MaterialInstanceConstant] = {}
    for mi_name, cfg in VFX_SPRITE_MI_CONFIGS.items():
        mi = _create_mi("/Game/VFX", mi_name, mat)
        _apply_vfx_sprite_mi_config(mi, cfg)
        MEL.update_material_instance(mi)
        _save_asset(mi, f"/Game/VFX/{mi_name}")
        instances[mi_name] = mi

    mi_ripple = _create_mi("/Game/VFX", "MI_VFX_RainRipple", mat_rip)
    MEL.set_material_instance_texture_parameter_value(mi_ripple, "RippleNormal", _load_tex("/Game/VFX/T_VFX_WaterRipple_N"))
    MEL.set_material_instance_vector_parameter_value(mi_ripple, "RippleTint", unreal.LinearColor(0.78, 0.86, 0.94, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "OpacityScale", 0.14)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "EmissiveBoost", 0.36)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "SpriteSizeScale", 0.68)
    MEL.update_material_instance(mi_ripple)
    _save_asset(mi_ripple, "/Game/VFX/MI_VFX_RainRipple")
    instances["MI_VFX_RainRipple"] = mi_ripple

    return instances


# ---------------------------------------------------------------------------
# 10. Material Instances & StaticMesh Assignment (all 30 meshes!)
# ---------------------------------------------------------------------------

def _assign_material_to_mesh(mesh_path: str, mat_interface) -> None:
    mesh = EAL.load_asset(mesh_path)
    if not mesh or not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError(f"Expected StaticMesh not found: {mesh_path}")
    mesh.set_material(0, mat_interface)
    _save_asset(mesh, mesh_path)


def build_and_assign_material_instances(
    m_water: unreal.Material,
    m_foliage: unreal.Material,
    m_rock: unreal.Material,
    m_ridge_cloud: unreal.Material,
    m_light_shaft: unreal.Material,
) -> None:
    # ART-001: Single 3-tier Horizon Ridge (P0-02: bHorizonAerialMode=True -> dual-scale rotated limestone + 3-tier blue-grey aerial perspective!)
    mi_horizon = _create_mi("/Game/Environment/Assets/Ground", "MI_HorizonRidge", m_rock)
    _set_static_switch(mi_horizon, "bUseUV0Mode", False)
    _set_static_switch(mi_horizon, "bHorizonAerialMode", True)
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "TriplanarScale", 0.000048)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "MossAmount", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "RVTBlendAmount", 0.0)
    MEL.set_material_instance_vector_parameter_value(mi_horizon, "RockTint", unreal.LinearColor(0.86, 0.90, 0.94, 1.0))
    MEL.update_material_instance(mi_horizon)
    _save_asset(mi_horizon, "/Game/Environment/Assets/Ground/MI_HorizonRidge")
    _assign_material_to_mesh("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing", mi_horizon)

    # ART-008: Drifting Ridge Cloud-Bank & Sunlit Canopy Light Shaft MIs (P1-03 & P0-06!)
    mi_rc = _create_mi("/Game/VFX", "MI_RidgeCloud", m_ridge_cloud)
    MEL.set_material_instance_texture_parameter_value(mi_rc, "RidgeCloudTexture", _load_tex("/Game/VFX/T_VFX_RidgeCloud_D"))
    MEL.set_material_instance_scalar_parameter_value(mi_rc, "DriftSpeed", 0.0085)
    MEL.set_material_instance_scalar_parameter_value(mi_rc, "BaseOpacity", 0.94)
    MEL.update_material_instance(mi_rc)
    _save_asset(mi_rc, "/Game/VFX/MI_RidgeCloud")
    _assign_material_to_mesh("/Game/VFX/SM_RidgeCloudBank_01", mi_rc)

    mi_shaft = _create_mi("/Game/VFX", "MI_CanopyLightShaft", m_light_shaft)
    MEL.set_material_instance_vector_parameter_value(mi_shaft, "ShaftTint", unreal.LinearColor(1.00, 0.93, 0.72, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi_shaft, "ShaftIntensity", 2.15)
    MEL.set_material_instance_scalar_parameter_value(mi_shaft, "bTwilightOnly", 0.0)
    MEL.update_material_instance(mi_shaft)
    _save_asset(mi_shaft, "/Game/VFX/MI_CanopyLightShaft")

    mi_gh_beam = _create_mi("/Game/VFX", "MI_GoldenHourSunbeam", m_light_shaft)
    MEL.set_material_instance_vector_parameter_value(mi_gh_beam, "ShaftTint", unreal.LinearColor(1.00, 0.80, 0.48, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi_gh_beam, "ShaftIntensity", 1.05)
    MEL.set_material_instance_scalar_parameter_value(mi_gh_beam, "DepthFadeDistance", 1600.0)
    MEL.set_material_instance_scalar_parameter_value(mi_gh_beam, "bTwilightOnly", 1.0)
    MEL.update_material_instance(mi_gh_beam)
    _save_asset(mi_gh_beam, "/Game/VFX/MI_GoldenHourSunbeam")

    # ART-002: Water Stream & Natural Pool (clear any stale legacy overrides so both inherit identical world-space M_MurimWater!)
    mi_stream = _create_mi("/Game/Environment/Assets/Water", "MI_Water_Stream", m_water)
    MEL.clear_all_material_instance_parameters(mi_stream)
    MEL.update_material_instance(mi_stream)
    _save_asset(mi_stream, "/Game/Environment/Assets/Water/MI_Water_Stream")
    _assign_material_to_mesh("/Game/Environment/Assets/Water/SM_StreamRibbon_01", mi_stream)

    mi_pool = _create_mi("/Game/Environment/Assets/Water", "MI_Water_Pool", m_water)
    MEL.clear_all_material_instance_parameters(mi_pool)
    MEL.update_material_instance(mi_pool)
    _save_asset(mi_pool, "/Game/Environment/Assets/Water/MI_Water_Pool")
    _assign_material_to_mesh("/Game/Environment/Assets/Water/SM_NaturalPool_01", mi_pool)

    # ART-003: Deciduous Trees (P0-04: warm weathered bark, rich Jiangnan jade-olive crowns, crisp Winter branch frost!)
    mi_decid = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Deciduous", m_foliage)
    for k, v in (
        ("bEvergreen", 0.0),
        ("WindSwayAmplitudeMultiplier", 1.00),
        ("BarenessResponse", 1.0),
        ("GroundcoverBaseAOMin", 0.42),
        ("BarkUVTile", 3.0),
        ("FoliageSpecular", 0.10),
        ("RoughnessMin", 0.68),
        ("RoughnessMax", 0.84),
        ("SubsurfaceStrength", 0.42),
        ("SnowCoverScale", 0.85),
        ("SnowSlopeBias", 0.14),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsGroundGrass", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_decid, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_decid, "BarkTint", unreal.LinearColor(2.15, 1.95, 1.72, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_decid, "BlossomTint", unreal.LinearColor(1.16, 0.84, 0.86, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_decid, "FoliageAlbedoTint", unreal.LinearColor(0.56, 0.68, 0.50, 1.0))
    for p, t in (
        ("BarkAlbedo", "/Game/Environment/Assets/Foliage/T_Bark_Deciduous_D"),
        ("BarkNormal", "/Game/Environment/Assets/Foliage/T_Bark_Deciduous_N"),
        ("BarkORM", "/Game/Environment/Assets/Foliage/T_Bark_Deciduous_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_decid, p, _load_tex(t))
    MEL.update_material_instance(mi_decid)
    _save_asset(mi_decid, "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous")
    for idx in ("01", "02", "03"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_{idx}", mi_decid)

    # ART-004: Mountain Pines (rich dark weathered pine needles & warm furrowed trunk bark + Winter bough snow)
    mi_pine = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Pine", m_foliage)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 0.85),
        ("BarenessResponse", 0.0),
        ("GroundcoverBaseAOMin", 0.40),
        ("BarkUVTile", 3.0),
        ("FoliageSpecular", 0.10),
        ("RoughnessMin", 0.70),
        ("RoughnessMax", 0.86),
        ("SubsurfaceStrength", 0.32),
        ("SnowCoverScale", 0.68),
        ("SnowSlopeBias", 0.04),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsGroundGrass", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_pine, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_pine, "BarkTint", unreal.LinearColor(1.70, 1.54, 1.38, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_pine, "FoliageAlbedoTint", unreal.LinearColor(0.72, 0.80, 0.68, 1.0))
    for p, t in (
        ("BarkAlbedo", "/Game/Environment/Assets/Foliage/T_Bark_Pine_D"),
        ("BarkNormal", "/Game/Environment/Assets/Foliage/T_Bark_Pine_N"),
        ("BarkORM", "/Game/Environment/Assets/Foliage/T_Bark_Pine_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Pine_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Pine_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Pine_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_pine, p, _load_tex(t))
    MEL.update_material_instance(mi_pine)
    _save_asset(mi_pine, "/Game/Environment/Assets/Foliage/MI_Foliage_Pine")
    for idx in ("01", "02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Tree_Pine_{idx}", mi_pine)

    # ART-005: Bamboo Groves (WindSwayAmplitudeMultiplier = 1.75 per PT-14, crisp Winter frost & snow dusting!)
    mi_bamboo = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Bamboo", m_foliage)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 1.75),
        ("BarkUVTile", 1.0),
        ("BarenessResponse", 0.0),
        ("GroundcoverBaseAOMin", 0.46),
        ("FoliageSpecular", 0.14),
        ("RoughnessMin", 0.56),
        ("RoughnessMax", 0.78),
        ("SubsurfaceStrength", 0.52),
        ("SnowCoverScale", 0.26),
        ("SnowSlopeBias", -0.10),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsGroundGrass", 0.0),
        ("bIsBamboo", 1.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_bamboo, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_bamboo, "BarkTint", unreal.LinearColor(0.86, 0.92, 0.78, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_bamboo, "FoliageAlbedoTint", unreal.LinearColor(0.74, 0.80, 0.68, 1.0))
    for p, t in (
        ("BarkAlbedo", "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D"),
        ("BarkNormal", "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N"),
        ("BarkORM", "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_bamboo, p, _load_tex(t))
    MEL.update_material_instance(mi_bamboo)
    _save_asset(mi_bamboo, "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo")
    for idx in ("01", "02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_{idx}", mi_bamboo)

    # ART-016: Riverside Weeping Willows (P0-04: warm weathered bark, rich jade-olive drapes, warm honey-gold Autumn, frosted Winter twigs!)
    mi_willow = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Willow", m_foliage)
    for k, v in (
        ("bEvergreen", 0.0),
        ("WindSwayAmplitudeMultiplier", 1.45),
        ("BarenessResponse", 1.0),
        ("GroundcoverBaseAOMin", 0.44),
        ("BarkUVTile", 3.0),
        ("FoliageSpecular", 0.10),
        ("RoughnessMin", 0.64),
        ("RoughnessMax", 0.82),
        ("SubsurfaceStrength", 0.46),
        ("SnowCoverScale", 0.88),
        ("SnowSlopeBias", 0.16),
        ("bUseCustomAutumnTint", 1.0),
        ("bIsGroundGrass", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_willow, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_willow, "BarkTint", unreal.LinearColor(2.20, 2.00, 1.78, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_willow, "CustomAutumnTint", unreal.LinearColor(1.95, 0.86, 0.16, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_willow, "FoliageAlbedoTint", unreal.LinearColor(0.62, 0.72, 0.54, 1.0))
    for p, t in (
        ("BarkAlbedo", "/Game/Environment/Assets/Foliage/T_Bark_Willow_D"),
        ("BarkNormal", "/Game/Environment/Assets/Foliage/T_Bark_Willow_N"),
        ("BarkORM", "/Game/Environment/Assets/Foliage/T_Bark_Willow_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Leaf_Willow_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Leaf_Willow_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Leaf_Willow_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_willow, p, _load_tex(t))
    MEL.update_material_instance(mi_willow)
    _save_asset(mi_willow, "/Game/Environment/Assets/Foliage/MI_Foliage_Willow")
    for idx in ("01", "02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Tree_Willow_{idx}", mi_willow)

    # ART-006: Tall Fringe Grass, Calm Clearing Turf, Reeds/Shrubs & Seasonal Wildflowers (P0-01: meadow-matched albedo + 125-158 m sink + Winter snow burial!)
    gc_tex_map = (
        ("BarkAlbedo", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D"),
        ("BarkNormal", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N"),
        ("BarkORM", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM"),
    )

    def _make_gc_mi(
        mi_name: str,
        wind_mul: float,
        albedo_tint: Tuple[float, float, float, float],
        sink_cm: float,
        bare_resp: float = 0.0,
        is_grass: float = 1.0,
        ao_min: float = 0.48,
        sss_str: float = 0.48,
    ):
        mi = _create_mi("/Game/Environment/Assets/Foliage", mi_name, m_foliage)
        for k, v in (
            ("bEvergreen", 0.0),
            ("WindSwayAmplitudeMultiplier", wind_mul),
            ("BarenessResponse", bare_resp),
            ("GroundcoverBaseAOMin", ao_min),
            ("BarkUVTile", 1.0),
            ("FoliageSpecular", 0.08),
            ("RoughnessMin", 0.72),
            ("RoughnessMax", 0.86),
            ("SubsurfaceStrength", sss_str),
            ("SnowCoverScale", 1.00),
            ("SnowSlopeBias", 0.45),
            ("bUseCustomAutumnTint", 0.0),
            ("bIsGroundGrass", is_grass),
            ("GrassFadeSinkCm", sink_cm),
            ("bIsBamboo", 0.0),
            ("bWarmFloraDormancy", 0.0),
            ("bWinterFernDormancy", 0.0),
            ("bAquaticBob", 0.0),
        ):
            MEL.set_material_instance_scalar_parameter_value(mi, k, v)
        MEL.set_material_instance_vector_parameter_value(mi, "BarkTint", unreal.LinearColor(*albedo_tint))
        MEL.set_material_instance_vector_parameter_value(mi, "FoliageAlbedoTint", unreal.LinearColor(*albedo_tint))
        for p, t in gc_tex_map:
            MEL.set_material_instance_texture_parameter_value(mi, p, _load_tex(t))
        MEL.update_material_instance(mi)
        _save_asset(mi, f"/Game/Environment/Assets/Foliage/{mi_name}")
        return mi

    mi_grass_tall = _make_gc_mi("MI_Foliage_GrassTall", 1.35, (0.64, 0.70, 0.50, 1.0), sink_cm=75.0, is_grass=1.0, ao_min=0.80, sss_str=0.76)
    mi_clearing_turf = _make_gc_mi("MI_Foliage_ClearingTurf", 0.85, (0.66, 0.72, 0.52, 1.0), sink_cm=34.0, is_grass=1.0, ao_min=0.82, sss_str=0.76)
    mi_gc = _make_gc_mi("MI_Foliage_Groundcover", 1.10, (0.66, 0.72, 0.54, 1.0), sink_cm=55.0, is_grass=0.0, ao_min=0.48, sss_str=0.48)

    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", mi_grass_tall)
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", mi_clearing_turf)
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01", mi_gc)
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01", mi_gc)

    # Seasonal Wildflower Cluster (bEvergreen=1 preserves crisp cream/lilac/gold blooms; WarmFloraActivity==0 in Winter per EC-19)
    mi_wf = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Wildflower", m_foliage)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 1.15),
        ("BarenessResponse", 0.0),
        ("GroundcoverBaseAOMin", 0.64),
        ("BarkUVTile", 1.0),
        ("FoliageSpecular", 0.08),
        ("RoughnessMin", 0.68),
        ("RoughnessMax", 0.84),
        ("SubsurfaceStrength", 0.42),
        ("SnowCoverScale", 0.65),
        ("SnowSlopeBias", 0.0),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsGroundGrass", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 1.0),
        ("bWinterFernDormancy", 0.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_wf, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_wf, "BarkTint", unreal.LinearColor(0.82, 0.84, 0.78, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_wf, "FoliageAlbedoTint", unreal.LinearColor(0.82, 0.84, 0.78, 1.0))
    for p, t in (
        ("BarkAlbedo", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_D"),
        ("BarkNormal", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_N"),
        ("BarkORM", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_D"),
        ("LeafNormal", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_N"),
        ("LeafORM", "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_wf, p, _load_tex(t))
    MEL.update_material_instance(mi_wf)
    _save_asset(mi_wf, "/Game/Environment/Assets/Foliage/MI_Foliage_Wildflower")
    _assign_material_to_mesh("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01", mi_wf)

    # ART-007: Rocks, Cliffs, Boulders & Scree (6 variants — Jiangnan weathered limestone per DEC-055 Option A)
    mi_rock = _create_mi("/Game/Environment/Assets/Rocks", "MI_Rock_Mountain", m_rock)
    _set_static_switch(mi_rock, "bUseUV0Mode", False)
    _set_static_switch(mi_rock, "bHorizonAerialMode", False)
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockAlbedo", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockNormal", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockORM", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "TriplanarScale", 0.0032)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "MossAmount", 0.42)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "RVTBlendAmount", 0.85)
    MEL.set_material_instance_vector_parameter_value(mi_rock, "RockTint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.update_material_instance(mi_rock)
    _save_asset(mi_rock, "/Game/Environment/Assets/Rocks/MI_Rock_Mountain")
    for rname in (
        "SM_Rock_Cliff_01",
        "SM_Rock_Cliff_02",
        "SM_Rock_Boulder_01",
        "SM_Rock_Boulder_02",
        "SM_Rock_Scree_01",
        "SM_Rock_Scree_02",
    ):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Rocks/{rname}", mi_rock)

    # ART-017: Woodland Floor Debris & Shoreline Cobbles (MI_Foliage_Fern + MI_Debris_Solid in UV0 mode)
    mi_fern = _create_mi("/Game/Environment/Assets/Debris", "MI_Foliage_Fern", m_foliage)
    for k, v in (
        ("bEvergreen", 1.0),
        ("WindSwayAmplitudeMultiplier", 0.65),
        ("BarenessResponse", 0.0),
        ("GroundcoverBaseAOMin", 0.40),
        ("BarkUVTile", 1.0),
        ("FoliageSpecular", 0.08),
        ("RoughnessMin", 0.68),
        ("RoughnessMax", 0.84),
        ("SubsurfaceStrength", 0.42),
        ("SnowCoverScale", 0.85),
        ("SnowSlopeBias", 0.16),
        ("bUseCustomAutumnTint", 0.0),
        ("bIsGroundGrass", 0.0),
        ("bIsBamboo", 0.0),
        ("bWarmFloraDormancy", 0.0),
        ("bWinterFernDormancy", 1.0),
        ("bAquaticBob", 0.0),
    ):
        MEL.set_material_instance_scalar_parameter_value(mi_fern, k, v)
    MEL.set_material_instance_vector_parameter_value(mi_fern, "BarkTint", unreal.LinearColor(0.84, 0.92, 0.78, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_fern, "FoliageAlbedoTint", unreal.LinearColor(0.84, 0.92, 0.78, 1.0))
    for p, t in (
        ("BarkAlbedo", "/Game/Environment/Assets/Debris/T_Woodland_Debris_D"),
        ("BarkNormal", "/Game/Environment/Assets/Debris/T_Woodland_Debris_N"),
        ("BarkORM", "/Game/Environment/Assets/Debris/T_Woodland_Debris_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Debris/T_Woodland_Debris_D"),
        ("LeafNormal", "/Game/Environment/Assets/Debris/T_Woodland_Debris_N"),
        ("LeafORM", "/Game/Environment/Assets/Debris/T_Woodland_Debris_ORM"),
    ):
        MEL.set_material_instance_texture_parameter_value(mi_fern, p, _load_tex(t))
    MEL.update_material_instance(mi_fern)
    _save_asset(mi_fern, "/Game/Environment/Assets/Debris/MI_Foliage_Fern")
    _assign_material_to_mesh("/Game/Environment/Assets/Debris/SM_Debris_Fern_01", mi_fern)

    mi_debris = _create_mi("/Game/Environment/Assets/Debris", "MI_Debris_Solid", m_rock)
    _set_static_switch(mi_debris, "bUseUV0Mode", True)
    _set_static_switch(mi_debris, "bHorizonAerialMode", False)
    MEL.set_material_instance_texture_parameter_value(mi_debris, "RockAlbedo", _load_tex("/Game/Environment/Assets/Debris/T_Woodland_Debris_D"))
    MEL.set_material_instance_texture_parameter_value(mi_debris, "RockNormal", _load_tex("/Game/Environment/Assets/Debris/T_Woodland_Debris_N"))
    MEL.set_material_instance_texture_parameter_value(mi_debris, "RockORM", _load_tex("/Game/Environment/Assets/Debris/T_Woodland_Debris_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_debris, "MossAmount", 0.14)
    MEL.set_material_instance_scalar_parameter_value(mi_debris, "RVTBlendAmount", 0.0)
    MEL.set_material_instance_vector_parameter_value(mi_debris, "RockTint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.update_material_instance(mi_debris)
    _save_asset(mi_debris, "/Game/Environment/Assets/Debris/MI_Debris_Solid")
    for dname in ("SM_Debris_FallenLog_01", "SM_Debris_GroundStone_01", "SM_Debris_CobbleScatter_01"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Debris/{dname}", mi_debris)

    # ART-018: Calm-Pool Aquatic Flora (P1-02: bEvergreen=1 preserves true olive-emerald pads & ivory-blush lotus blooms;
    #          bWarmFloraDormancy=1 still drives full Autumn yellowing + 100% Winter dormancy/absence per EC-19!)
    aq_tex_map = (
        ("BarkAlbedo", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_D"),
        ("BarkNormal", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_N"),
        ("BarkORM", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_ORM"),
        ("LeafAlbedo", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_D"),
        ("LeafNormal", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_N"),
        ("LeafORM", "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_ORM"),
    )
    for mi_name, mesh_name, wind_mul, aq_bob, aq_tint, aq_rmin, aq_rmax, aq_spec in (
        ("MI_Aquatic_WaterLily", "SM_Aquatic_WaterLily_01", 0.35, 1.0, (0.88, 0.94, 0.86, 1.0), 0.28, 0.52, 0.28),
        ("MI_Aquatic_SubmergedRush", "SM_Aquatic_SubmergedRush_01", 0.70, 0.0, (0.64, 0.78, 0.56, 1.0), 0.36, 0.60, 0.16),
    ):
        mi_aq = _create_mi("/Game/Environment/Assets/Aquatic", mi_name, m_foliage)
        for k, v in (
            ("bEvergreen", 1.0),
            ("WindSwayAmplitudeMultiplier", wind_mul),
            ("BarenessResponse", 0.0),
            ("GroundcoverBaseAOMin", 0.78),
            ("BarkUVTile", 1.0),
            ("FoliageSpecular", aq_spec),
            ("RoughnessMin", aq_rmin),
            ("RoughnessMax", aq_rmax),
            ("SubsurfaceStrength", 0.40),
            ("SnowCoverScale", 0.0),
            ("SnowSlopeBias", 0.0),
            ("bUseCustomAutumnTint", 0.0),
            ("bIsGroundGrass", 0.0),
            ("bIsBamboo", 0.0),
            ("bWarmFloraDormancy", 1.0),
            ("bWinterFernDormancy", 0.0),
            ("bAquaticBob", aq_bob),
        ):
            MEL.set_material_instance_scalar_parameter_value(mi_aq, k, v)
        MEL.set_material_instance_vector_parameter_value(mi_aq, "BarkTint", unreal.LinearColor(*aq_tint))
        MEL.set_material_instance_vector_parameter_value(mi_aq, "FoliageAlbedoTint", unreal.LinearColor(*aq_tint))
        for p, t in aq_tex_map:
            MEL.set_material_instance_texture_parameter_value(mi_aq, p, _load_tex(t))
        MEL.update_material_instance(mi_aq)
        _save_asset(mi_aq, f"/Game/Environment/Assets/Aquatic/{mi_name}")
        _assign_material_to_mesh(f"/Game/Environment/Assets/Aquatic/{mesh_name}", mi_aq)

    unreal.log("[ARCH-006] Built and assigned all v0.1.1 Material Instances to all 30 StaticMeshes.")


# ---------------------------------------------------------------------------
# 11. All 8 Contracted Native Niagara Systems via UMurimVfxBuilderLibrary (ART-009, ART-019)
# ---------------------------------------------------------------------------

def build_niagara_systems(vfx_mis: Dict[str, unreal.MaterialInstanceConstant]) -> None:
    """Build all 8 contracted v0.1.1 native Niagara systems (<= 16,000 combined active cap)."""
    if not hasattr(unreal, "MurimVfxBuilderLibrary"):
        raise RuntimeError(
            "unreal.MurimVfxBuilderLibrary not available! Ensure TheWindsOfMurimEditor (ARCH-003) is compiled."
        )

    specs = [
        ("/Game/VFX/NS_ValleyMist", "Mist", vfx_mis["MI_VFX_Mist"], None, 500),
        ("/Game/VFX/NS_RainPrecipitation", "RainWithRipples", vfx_mis["MI_VFX_Rain"], vfx_mis["MI_VFX_RainRipple"], 5000),
        ("/Game/VFX/NS_SnowPrecipitation", "Snow", vfx_mis["MI_VFX_Snow"], None, 4000),
        ("/Game/VFX/NS_AutumnLeaves", "AutumnLeaves2x2SubUV", vfx_mis["MI_VFX_AutumnLeaf"], None, 1200),
        ("/Game/VFX/NS_SpringBlossomPetals", "BlossomPetals2x2SubUV", vfx_mis["MI_VFX_BlossomPetal"], None, 1200),
        ("/Game/VFX/NS_SunlitMotes", "SunlitMotes", vfx_mis["MI_VFX_SunlitMote"], None, 900),
        ("/Game/VFX/NS_Fireflies", "Fireflies", vfx_mis["MI_VFX_Firefly"], None, 450),
        ("/Game/VFX/NS_WindGustStreaks", "WindGustStreaks", vfx_mis["MI_VFX_WindStreak"], None, 220),
    ]

    for pkg_path, kind, primary_mat, secondary_mat, max_particles in specs:
        ns = unreal.MurimVfxBuilderLibrary.build_weather_niagara_system(
            pkg_path,
            kind,
            primary_mat,
            secondary_mat,
            int(max_particles),
        )
        if not ns or not isinstance(ns, unreal.NiagaraSystem):
            raise RuntimeError(f"MurimVfxBuilderLibrary failed to build {pkg_path} (kind={kind})")

        try:
            bounds_xy = 11000.0 if kind == "Mist" else 7500.0
            warmup_sec = 6.0 if kind == "Mist" else 4.0
            warmup_ticks = 60 if kind == "Mist" else 40
            ns.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-bounds_xy, -bounds_xy, -5000.0), unreal.Vector(bounds_xy, bounds_xy, 5000.0)))
            ns.set_editor_property("warmup_time", warmup_sec)
            ns.set_editor_property("warmup_tick_count", warmup_ticks)
        except Exception:  # noqa: BLE001
            pass
        _save_asset(ns, pkg_path)
        unreal.log(f"[ARCH-006] Built native NiagaraSystem {pkg_path} (kind={kind}, max_particles={max_particles}).")


# ---------------------------------------------------------------------------
# 12. Orphaned / Interim Asset Cleanup (DEC-056)
# ---------------------------------------------------------------------------

def cleanup_orphaned_assets() -> None:
    """Delete retired v0.1.0 & 45a5062 assets strictly inside ARCH-006 owned Content directories."""
    deleted: List[str] = []
    for asset_path in ORPHANED_ASSETS_TO_DELETE:
        if EAL.does_asset_exist(asset_path):
            ok = EAL.delete_asset(asset_path)
            if ok:
                deleted.append(asset_path)
            else:
                unreal.log_warning(f"[ARCH-006] Could not delete via EAL (removing file directly): {asset_path}")
                rel = asset_path[len("/Game/"):]
                disk_file = REPO_ROOT / "Content" / f"{rel}.uasset"
                if disk_file.is_file():
                    disk_file.unlink()
                    deleted.append(asset_path)

    weather_dir = REPO_ROOT / "Content" / "Environment" / "Assets" / "Weather"
    if weather_dir.is_dir() and not any(weather_dir.iterdir()):
        shutil.rmtree(weather_dir, ignore_errors=True)
    unreal.log(f"[ARCH-006] Cleaned up {len(deleted)} orphaned/interim asset(s): {deleted}")


# ---------------------------------------------------------------------------
# 13. Non-Committed GPU Look-Dev Swatch Renderer (Saved/Previews/Materials/)
# ---------------------------------------------------------------------------

def _set_mpc_state(world: unreal.World, mpc: unreal.MaterialParameterCollection, scalars: Dict[str, float], vectors: Optional[Dict[str, Tuple[float, float, float, float]]] = None) -> None:
    mat_lib = getattr(unreal, "MaterialLibrary", getattr(unreal, "KismetMaterialLibrary", None))
    for k, v in MPC_SCALARS:
        mat_lib.set_scalar_parameter_value(world, mpc, k, float(scalars.get(k, v)))
    vdict = vectors or {}
    for k, rgba in MPC_VECTORS:
        col = vdict.get(k, rgba)
        mat_lib.set_vector_parameter_value(world, mpc, k, unreal.LinearColor(*col))


def render_lookdev_previews() -> None:
    """Render raw GPU look-dev swatch frames into gitignored Saved/Previews/Materials/_raw/.

    Also logs real GPU-compiled shader instruction & sampler budgets for all Master Materials.
    Uses a transient in-memory level + read-only L_HomeValley inspection (NEVER saves any .umap or modifies Content/Maps/).
    Must be executed WITHOUT -nullrhi so UE5 renders true PBR/SingleLayerWater/Niagara frames.
    """
    raw_dir = REPO_ROOT / "Saved" / "Previews" / "Materials" / "_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Audit real GPU-compiled shader instruction & sampler budgets (only non-zero without -nullrhi!)
    for m_path, max_ps, max_samp in (
        ("/Game/Core/M_MurimLandscape", 240, 12),
        ("/Game/Core/M_MurimWater", 220, 12),
        ("/Game/Core/M_MurimFoliage", 240, 12),
        ("/Game/Core/M_MurimRock", 250, 12),
        ("/Game/Core/M_MurimSkyCloud", None, 12),
        ("/Game/Core/M_MurimRidgeCloud", None, 12),
        ("/Game/Core/M_MurimLightShaft", None, 12),
        ("/Game/VFX/M_MurimVfxSprite", None, 12),
        ("/Game/VFX/M_VFX_RainSplashRipple", None, 12),
    ):
        mat_obj = EAL.load_asset(m_path)
        if mat_obj is not None:
            _log_material_stats(mat_obj, m_path, max_ps=max_ps, max_samplers=max_samp)

    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level_sub.load_level("/Engine/Maps/Templates/Template_Default")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for existing_a in list(eas.get_all_level_actors()):
        try:
            eas.destroy_actor(existing_a)
        except Exception:  # noqa: BLE001
            pass

    mpc = EAL.load_asset(MPC_PATH)
    cube_mesh = EAL.load_asset("/Engine/BasicShapes/Cube")
    plane_mesh = EAL.load_asset("/Engine/BasicShapes/Plane")
    sphere_mesh = EAL.load_asset("/Engine/BasicShapes/Sphere")
    if not mpc or not plane_mesh:
        raise RuntimeError("Preview prerequisites missing (MPC or /Engine/BasicShapes/Plane).")

    # Synchronously flush FTextureCompilingManager & disable streaming for every preview texture (in-memory only!)
    unreal.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
    warmup_textures = [
        "/Game/Environment/Assets/Foliage/T_Bark_Deciduous_D",
        "/Game/Environment/Assets/Foliage/T_Bark_Deciduous_N",
        "/Game/Environment/Assets/Foliage/T_Bark_Deciduous_ORM",
        "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D",
        "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N",
        "/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM",
        "/Game/Environment/Assets/Foliage/T_Bark_Willow_D",
        "/Game/Environment/Assets/Foliage/T_Bark_Willow_N",
        "/Game/Environment/Assets/Foliage/T_Bark_Willow_ORM",
        "/Game/Environment/Assets/Foliage/T_Leaf_Willow_D",
        "/Game/Environment/Assets/Foliage/T_Leaf_Willow_N",
        "/Game/Environment/Assets/Foliage/T_Leaf_Willow_ORM",
        "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D",
        "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N",
        "/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM",
        "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_D",
        "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_N",
        "/Game/Environment/Assets/Foliage/T_Wildflower_Atlas_ORM",
        "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D",
        "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N",
        "/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM",
        "/Game/Environment/Assets/Rocks/T_Rock_Mountain_D",
        "/Game/Environment/Assets/Rocks/T_Rock_Mountain_N",
        "/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM",
        "/Game/Environment/Assets/Ground/T_Ground_Meadow_D",
        "/Game/Environment/Assets/Ground/T_Ground_Meadow_N",
        "/Game/Environment/Assets/Ground/T_Ground_Meadow_ORM",
        "/Game/Environment/Assets/Ground/T_Ground_Rock_D",
        "/Game/Environment/Assets/Ground/T_Ground_Rock_N",
        "/Game/Environment/Assets/Ground/T_Ground_Rock_ORM",
        "/Game/Environment/Assets/Ground/T_Ground_Bench_D",
        "/Game/Environment/Assets/Ground/T_Ground_Bench_N",
        "/Game/Environment/Assets/Ground/T_Ground_Bench_ORM",
        "/Game/Environment/Assets/Ground/T_Ground_Streambed_D",
        "/Game/Environment/Assets/Ground/T_Ground_Streambed_N",
        "/Game/Environment/Assets/Ground/T_Ground_Streambed_ORM",
        "/Game/Environment/Assets/Debris/T_Woodland_Debris_D",
        "/Game/Environment/Assets/Debris/T_Woodland_Debris_N",
        "/Game/Environment/Assets/Debris/T_Woodland_Debris_ORM",
        "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_D",
        "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_N",
        "/Game/Environment/Assets/Aquatic/T_Aquatic_Flora_ORM",
        "/Game/Environment/Assets/Water/T_Water_BoulderFoam_D",
        "/Game/Environment/Assets/Water/T_Water_FlowMap",
        "/Game/Core/T_Weather_PuddleNoise_ORM",
        "/Game/Core/T_Weather_SnowSparkle_N",
        "/Game/VFX/T_VFX_RidgeCloud_D",
    ]
    m_warmup = unreal.new_object(unreal.Material, name="M_PreviewTexWarmup")
    _clear_material_expressions(m_warmup)
    acc = None
    for idx_t, tp in enumerate(warmup_textures):
        tx = EAL.load_asset(tp)
        if tx is not None:
            try:
                tx.set_editor_property("never_stream", True)
            except Exception:  # noqa: BLE001
                pass
            st = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if tp.endswith("_N") else (
                unreal.MaterialSamplerType.SAMPLERTYPE_MASKS if tp.endswith("_ORM") else (
                    unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if tp.endswith("FlowMap") else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
                )
            )
            sn = _tex_sample(m_warmup, tx, st, clamp=True, x=-400, y=idx_t * 80)
            acc = sn if acc is None else _add(m_warmup, acc, "RGB" if idx_t == 1 else "", sn, "RGB", 0, idx_t * 80)
    if acc is not None:
        MEL.connect_material_property(acc, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.recompile_material(m_warmup)
    for mi_w in (
        "/Game/Environment/Assets/Foliage/MI_Foliage_Willow",
        "/Game/Environment/Assets/Foliage/MI_Foliage_Wildflower",
        "/Game/Environment/Assets/Debris/MI_Foliage_Fern",
        "/Game/Environment/Assets/Debris/MI_Debris_Solid",
        "/Game/Environment/Assets/Aquatic/MI_Aquatic_WaterLily",
        "/Game/VFX/MI_RidgeCloud",
        "/Game/VFX/MI_CanopyLightShaft",
    ):
        mi_obj = EAL.load_asset(mi_w)
        if mi_obj is not None:
            MEL.update_material_instance(mi_obj)

    # Base lighting rig (ALWAYS use keyword args on unreal.Rotator(roll=..., pitch=..., yaw=...)!)
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(roll=0.0, pitch=-38.0, yaw=-35.0))
    sun_c = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sun_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun_c.set_intensity(6.0)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.84, 1.0))
    sun_c.set_editor_property("atmosphere_sun_light", True)

    sky_atmo = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    sky_l = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 400), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    sky_c = sky_l.get_component_by_class(unreal.SkyLightComponent)
    sky_c.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky_c.set_intensity(1.25)
    sky_c.set_editor_property("real_time_capture", True)

    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    pps.set_editor_property("override_auto_exposure_min_brightness", True)
    pps.set_editor_property("auto_exposure_min_brightness", 1.0)
    pps.set_editor_property("override_auto_exposure_max_brightness", True)
    pps.set_editor_property("auto_exposure_max_brightness", 1.0)
    ppv.set_editor_property("settings", pps)

    # Neutral dark slate ground backdrop (MDF off so it never triggers water foam!)
    backdrop = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -5), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    backdrop.static_mesh_component.set_static_mesh(plane_mesh)
    backdrop.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    backdrop.set_actor_scale3d(unreal.Vector(200.0, 200.0, 1.0))

    # RenderTarget + SceneCapture2D
    rt = unreal.RenderingLibrary.create_render_target2d(world, 960, 540, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(-900, 0, 480), unreal.Rotator(roll=0.0, pitch=-22.0, yaw=0.0))
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.capture_source = unreal.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.fov_angle = 45.0

    def _capture(filename: str, cam_loc: Tuple[float, float, float], look_at: Tuple[float, float, float], fov: float = 45.0) -> None:
        loc = unreal.Vector(*cam_loc)
        tgt = unreal.Vector(*look_at)
        rot = unreal.MathLibrary.find_look_at_rotation(loc, tgt)
        cap_actor.set_actor_location_and_rotation(loc, rot, False, False)
        cap.fov_angle = fov
        sky_c.recapture_sky()
        cap.capture_scene()
        cap.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(raw_dir), filename)
        unreal.log(f"[ARCH-006] Captured look-dev frame: Saved/Previews/Materials/_raw/{filename}")

    def _spawn_sm(mesh_path: str, loc: Tuple[float, float, float], scale: Tuple[float, float, float] = (1, 1, 1), rot: Tuple[float, float, float] = (0, 0, 0), mat_override=None):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        sm = EAL.load_asset(mesh_path)
        if sm is None:
            raise RuntimeError(f"Preview failed to load StaticMesh: {mesh_path}")
        # Touching LOD0 vertices synchronously finishes FStaticMeshCompilingManager before SceneCapture2D!
        _ = sm.get_num_vertices(0)
        a.static_mesh_component.set_static_mesh(sm)
        a.set_actor_scale3d(unreal.Vector(*scale))
        if mat_override is not None:
            a.static_mesh_component.set_material(0, mat_override)
        return a

    def _destroy_all(actors: List[unreal.Actor]) -> None:
        for a in actors:
            if a is not None:
                eas.destroy_actor(a)
        actors.clear()

    stage: List[unreal.Actor] = []

    # 1. M_MurimFoliage-translucency-willow: Spring (backlit), Autumn (honey-gold willow + amber maple), Winter (bare twigs + dormant fern + absent wildflower)
    w1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01", (0, -480, 0))
    d3 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03", (0, 480, 0))
    d3.static_mesh_component.set_custom_primitive_data_float(1, 1.0)
    b1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01", (420, 0, 0))
    wf1 = _spawn_sm("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01", (-620, -220, 0), (3.2, 3.2, 3.2))
    fn1 = _spawn_sm("/Game/Environment/Assets/Debris/SM_Debris_Fern_01", (-620, 220, 0), (3.0, 3.0, 3.0))
    stage.extend([w1, d3, b1, wf1, fn1])

    # Backlit 3/4 golden-hour Spring view (pitch=-26, yaw=112 illuminates translucent edges & pink blossoms cleanly!)
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-26.0, yaw=112.0), False)
    sun_c.set_intensity(8.0)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.82, 1.0))
    sky_c.set_intensity(1.75)
    _set_mpc_state(world, mpc, {"SpringBlossomWeight": 1.0, "WarmFloraActivity": 1.0, "WarmFloraYellowing": 0.0, "DeciduousBareness": 0.0, "SnowCover": 0.0}, {"SunDirection": (0.34, -0.83, 0.44, 0.0), "SeasonalFoliageTint": (1.12, 1.18, 0.68, 1.0)})
    _capture("foliage_spring_backlit.png", (-2400, 0, 720), (0, 0, 520), fov=46.0)

    # Autumn: honey-gold willow + warm amber-russet deciduous + yellowing wildflowers
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-32.0, yaw=-35.0), False)
    sun_c.set_intensity(6.5)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.86, 0.68, 1.0))
    _set_mpc_state(world, mpc, {"SeasonIndex": 2.0, "SeasonProgress": 2.4, "SpringBlossomWeight": 0.0, "WarmFloraActivity": 0.85, "WarmFloraYellowing": 0.90, "DeciduousBareness": 0.0, "SnowCover": 0.0}, {"SunDirection": (-0.69, 0.49, 0.53, 0.0), "SeasonalFoliageTint": (1.95, 0.42, 0.12, 1.0)})
    _capture("foliage_autumn_willow_gold.png", (-2400, 0, 720), (0, 0, 520), fov=46.0)

    # Winter: bare willow/deciduous trunks & branches, snow-dusted muted fern, wildflowers absent
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-35.0, yaw=-40.0), False)
    sun_c.set_intensity(5.8)
    sun_c.set_light_color(unreal.LinearColor(0.92, 0.96, 1.0, 1.0))
    _set_mpc_state(world, mpc, {"SeasonIndex": 3.0, "SeasonProgress": 3.5, "SpringBlossomWeight": 0.0, "WarmFloraActivity": 0.0, "WarmFloraYellowing": 1.0, "DeciduousBareness": 1.0, "SnowCover": 0.95, "FrostLevel": 0.90}, {"SunDirection": (-0.63, 0.53, 0.57, 0.0), "SeasonalFoliageTint": (0.78, 0.72, 0.64, 1.0)})
    _capture("foliage_winter_dormant.png", (-2400, 0, 720), (0, 0, 520), fov=46.0)
    _destroy_all(stage)

    # 2. M_MurimWater-cobbles-foam-night: Shallow cobbles + boulder foam (Day), Rain ripples, Night moonlight specular
    # Uses REAL SM_NaturalPool_01 (real WaterMask vertex colors!) over a shallow sloped cobble streambed basin + boulders + water-lily
    mi_cobble_bed = unreal.new_object(unreal.MaterialInstanceConstant, name="MI_PreviewStreambed")
    MEL.set_material_instance_parent(mi_cobble_bed, EAL.load_asset("/Game/Core/M_MurimRock"))
    _set_static_switch(mi_cobble_bed, "bUseUV0Mode", False)
    MEL.set_material_instance_texture_parameter_value(mi_cobble_bed, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Streambed_D"))
    MEL.set_material_instance_texture_parameter_value(mi_cobble_bed, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Streambed_N"))
    MEL.set_material_instance_texture_parameter_value(mi_cobble_bed, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Streambed_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_cobble_bed, "TriplanarScale", 0.0055)
    MEL.set_material_instance_scalar_parameter_value(mi_cobble_bed, "MossAmount", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_cobble_bed, "RVTBlendAmount", 0.0)
    MEL.update_material_instance(mi_cobble_bed)

    # Move backdrop below the water basin so sloped shallow cobble shelf (z = +5..+48 cm under z = +60 cm water) is 100% unobstructed!
    backdrop.set_actor_location(unreal.Vector(0, 0, -400), False, False)
    bed = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 15), unreal.Rotator(roll=0.0, pitch=10.0, yaw=0.0))
    bed.static_mesh_component.set_static_mesh(plane_mesh)
    bed.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    bed.set_actor_scale3d(unreal.Vector(22.0, 22.0, 1.0))
    bed.static_mesh_component.set_material(0, mi_cobble_bed)
    water_pl = _spawn_sm("/Game/Environment/Assets/Water/SM_NaturalPool_01", (0, 0, -140), (0.35, 0.35, 1.0), mat_override=EAL.load_asset("/Game/Environment/Assets/Water/MI_Water_Stream"))
    water_pl.static_mesh_component.set_editor_property("cast_shadow", False)
    water_pl.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    bldr1 = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", (-110, -150, -10), (0.65, 0.65, 0.65))
    bldr2 = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02", (140, 140, 0), (0.75, 0.75, 0.75))
    cob1 = _spawn_sm("/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01", (-280, 40, 38), (1.4, 1.4, 1.4))
    lily1 = _spawn_sm("/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01", (-160, 180, 62), (1.2, 1.2, 1.2))
    rush1 = _spawn_sm("/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01", (-240, -60, 26), (1.4, 1.4, 1.4))
    stage.extend([bed, water_pl, bldr1, bldr2, cob1, lily1, rush1])

    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-42.0, yaw=-30.0), False)
    sun_c.set_intensity(6.8)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.95, 0.88, 1.0))
    sky_c.set_intensity(1.25)
    _set_mpc_state(world, mpc, {"WindTime": 3.5, "RainIntensity": 0.0, "FrostLevel": 0.0, "WarmFloraActivity": 1.0}, {"MoonDirection": (0, 0, -0.7, 0)})
    _capture("water_day_cobbles_foam.png", (-660, 0, 480), (0, 0, 50), fov=45.0)

    # Rain ripples
    sun_c.set_intensity(2.6)
    sun_c.set_light_color(unreal.LinearColor(0.76, 0.84, 0.94, 1.0))
    _set_mpc_state(world, mpc, {"WindTime": 6.2, "RainIntensity": 1.0, "Wetness": 1.0, "FrostLevel": 0.0, "WarmFloraActivity": 1.0}, {"MoonDirection": (0, 0, -0.7, 0)})
    _capture("water_rain_ripples.png", (-660, 0, 480), (0, 0, 50), fov=45.0)

    # Night moonlight specular reflection (moon pitch=-28, yaw=172 shining back across water toward camera)
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-28.0, yaw=172.0), False)
    sun_c.set_intensity(1.80)
    sun_c.set_light_color(unreal.LinearColor(0.70, 0.82, 1.0, 1.0))
    sun_c.set_editor_property("specular_scale", 2.0)
    sky_c.set_intensity(0.32)
    _set_mpc_state(world, mpc, {"TimeOfDay01": 0.95, "WindTime": 9.1, "RainIntensity": 0.0, "FrostLevel": 0.0, "WarmFloraActivity": 1.0}, {"SunDirection": (0, 0, -0.5, 0), "MoonDirection": (0.87, -0.12, 0.47, 0)})
    _capture("water_night_moonlight.png", (-660, 0, 480), (0, 0, 50), fov=45.0)
    sun_c.set_editor_property("specular_scale", 1.0)
    backdrop.set_actor_location(unreal.Vector(0, 0, -5), False, False)
    _destroy_all(stage)

    # 3. MF_WeatherSurface-puddles-sparkle: Build transient preview material testing MF_MurimWeatherSurface with InEnablePuddles=True
    m_prev_wf = unreal.new_object(unreal.Material, name="M_PreviewWeatherSurface")
    _clear_material_expressions(m_prev_wf)
    uv_p = _mul(m_prev_wf, _node(m_prev_wf, unreal.MaterialExpressionTextureCoordinate, -800, 0), "", _const(m_prev_wf, 3.0, -800, 80), "", -640, 0)
    sd_p = _tex_sample(m_prev_wf, _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_D"), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, False, -460, -200)
    sn_p = _tex_sample(m_prev_wf, _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_N"), unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, False, -460, 0)
    so_p = _tex_sample(m_prev_wf, _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_ORM"), unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, False, -460, 200)
    MEL.connect_material_expressions(uv_p, "", sd_p, "UVs")
    MEL.connect_material_expressions(uv_p, "", sn_p, "UVs")
    MEL.connect_material_expressions(uv_p, "", so_p, "UVs")
    wf_test = _call_weather_fn(
        m_prev_wf,
        EAL.load_asset(MF_WEATHER_PATH),
        sd_p, "RGB",
        so_p, "G",
        sn_p, "RGB",
        puddle_mask_node=_const(m_prev_wf, 1.0, -240, 340),
        enable_puddles=True,
        enable_sparkle=True,
        x=0,
        y=0,
    )
    MEL.connect_material_property(wf_test, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf_test, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf_test, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(_const(m_prev_wf, 0.0, 200, 200), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(m_prev_wf)

    wf_plane = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 10), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    wf_plane.static_mesh_component.set_static_mesh(plane_mesh)
    wf_plane.set_actor_scale3d(unreal.Vector(22.0, 22.0, 1.0))
    wf_plane.static_mesh_component.set_material(0, m_prev_wf)
    wf_sph = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 130), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    wf_sph.static_mesh_component.set_static_mesh(sphere_mesh)
    wf_sph.set_actor_scale3d(unreal.Vector(2.2, 2.2, 2.2))
    wf_sph.static_mesh_component.set_material(0, m_prev_wf)
    stage.extend([wf_plane, wf_sph])

    # State A: Rain Puddles + Ripples (forward-grazing light reflects sky in puddles cleanly!)
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-32.0, yaw=165.0), False)
    sun_c.set_intensity(3.8)
    sun_c.set_light_color(unreal.LinearColor(0.84, 0.90, 0.98, 1.0))
    sky_c.set_intensity(1.4)
    _set_mpc_state(world, mpc, {"Wetness": 1.0, "PuddleFill": 0.85, "RainIntensity": 1.0, "SnowCover": 0.0, "FrostLevel": 0.0, "WindTime": 4.2}, {"SunDirection": (0.82, -0.22, 0.53, 0.0)})
    _capture("weather_rain_puddles.png", (-680, 0, 380), (0, 0, 40), fov=44.0)

    # State B: Post-Rain Drying (mirror-smooth shrinking puddles, RainIntensity=0 -> zero ripples)
    sun_c.set_intensity(6.5)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.84, 1.0))
    _set_mpc_state(world, mpc, {"Wetness": 0.65, "PuddleFill": 0.55, "RainIntensity": 0.0, "SnowCover": 0.0, "FrostLevel": 0.0, "WindTime": 4.2}, {"SunDirection": (0.82, -0.22, 0.53, 0.0)})
    _capture("weather_postrain_drying.png", (-680, 0, 380), (0, 0, 40), fov=44.0)

    # State C: Sunlit Winter Snow + Crystalline Micro-Sparkle (Puddles replaced by SnowCover)
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-30.0, yaw=165.0), False)
    sun_c.set_intensity(7.0)
    sun_c.set_light_color(unreal.LinearColor(0.95, 0.98, 1.0, 1.0))
    sky_c.set_intensity(1.3)
    _set_mpc_state(world, mpc, {"Wetness": 0.0, "PuddleFill": 0.85, "RainIntensity": 0.0, "SnowCover": 1.0, "FrostLevel": 0.95, "WindTime": 4.2}, {"SunDirection": (0.83, -0.22, 0.50, 0.0)})
    _capture("weather_winter_sparkle.png", (-680, 0, 380), (0, 0, 40), fov=44.0)
    _destroy_all(stage)

    # 4. M_MurimRock-triplanar-scree: Cliff + Scree + Boulder + Debris solid (UV0 log/stone) across Dry, Wet, Winter
    c1 = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02", (260, -260, 0), (0.45, 0.45, 0.45))
    sc1 = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Scree_01", (60, 260, 0), (0.85, 0.85, 0.85))
    b1r = _spawn_sm("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01", (-220, -140, 0), (0.80, 0.80, 0.80))
    lg1 = _spawn_sm("/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01", (-360, 160, 20), (1.4, 1.4, 1.4), (0, 0, 35))
    stage.extend([c1, sc1, b1r, lg1])

    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-38.0, yaw=-35.0), False)
    sun_c.set_intensity(6.4)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.95, 0.86, 1.0))
    sky_c.set_intensity(1.2)
    _set_mpc_state(world, mpc, {"Wetness": 0.0, "SnowCover": 0.0, "FrostLevel": 0.0})
    _capture("rock_dry_triplanar_scree.png", (-1280, 0, 560), (0, 0, 200), fov=45.0)

    _set_mpc_state(world, mpc, {"Wetness": 1.0, "RainIntensity": 1.0, "SnowCover": 0.0, "FrostLevel": 0.0})
    _capture("rock_wet_rain.png", (-1280, 0, 560), (0, 0, 200), fov=45.0)

    _set_mpc_state(world, mpc, {"Wetness": 0.0, "RainIntensity": 0.0, "SnowCover": 1.0, "FrostLevel": 0.9})
    _capture("rock_winter_snow.png", (-1280, 0, 560), (0, 0, 200), fov=45.0)
    _destroy_all(stage)

    # 5. VFX-8systems-sheet: Display all 8 VFX sprite materials + RidgeCloud + LightShaft facing camera (pitch=90.0!)
    vfx_cards = [
        ("vfx_01_mist.png", "/Game/VFX/MI_VFX_Mist", {"MistDensity": 0.85}, False),
        ("vfx_02_rain.png", "/Game/VFX/MI_VFX_Rain", {"RainIntensity": 1.0}, False),
        ("vfx_03_snow.png", "/Game/VFX/MI_VFX_Snow", {"SnowIntensity": 1.0}, False),
        ("vfx_04_leaves.png", "/Game/VFX/MI_VFX_AutumnLeaf", {"AutumnLeafFallActive": 1.0}, False),
        ("vfx_05_petals.png", "/Game/VFX/MI_VFX_BlossomPetal", {"BlossomPetalWeight": 1.0}, False),
        ("vfx_06_motes.png", "/Game/VFX/MI_VFX_SunlitMote", {"SunlitMoteWeight": 1.0}, False),
        ("vfx_07_fireflies.png", "/Game/VFX/MI_VFX_Firefly", {"FireflyWeight": 1.0}, True),
        ("vfx_08_wind.png", "/Game/VFX/MI_VFX_WindStreak", {"WindGustStrength": 0.90}, False),
    ]
    # Dark matte backdrop behind VFX cards so subtle white mist, snow, rain & wind streaks read crisply
    m_dark_bg = unreal.new_object(unreal.Material, name="M_PrevDarkBg")
    _clear_material_expressions(m_dark_bg)
    m_dark_bg.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m_dark_bg.set_editor_property("two_sided", True)
    MEL.connect_material_property(_const3(m_dark_bg, 0.025, 0.035, 0.055, 0, 0), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_dark_bg)
    vfx_bg = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(140, 0, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    vfx_bg.static_mesh_component.set_static_mesh(plane_mesh)
    vfx_bg.set_actor_scale3d(unreal.Vector(14.0, 14.0, 1.0))
    vfx_bg.static_mesh_component.set_material(0, m_dark_bg)

    for out_name, mi_path, mpc_ov, is_night in vfx_cards:
        sky_c.set_intensity(0.10 if is_night else 0.35)
        sun_c.set_intensity(0.20 if is_night else 1.2)
        _set_mpc_state(world, mpc, mpc_ov)
        m_card = unreal.new_object(unreal.Material, name=f"M_PrevCard_{Path(out_name).stem}")
        _clear_material_expressions(m_card)
        m_card.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m_card.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m_card.set_editor_property("two_sided", True)
        cfg_key = Path(mi_path).name
        cfg = VFX_SPRITE_MI_CONFIGS[cfg_key]
        s_c = _tex_sample(m_card, _load_tex(str(cfg["tex"])), unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, True, -300, 0)
        tint_c = _const3(m_card, cfg["tint"][0], cfg["tint"][1], cfg["tint"][2], -300, 200)
        boost_c = _const(m_card, min(float(cfg["boost"]), 2.5), -100, 200)
        MEL.connect_material_property(_mul(m_card, _mul(m_card, s_c, "RGB", tint_c, "", -80, 0), "", boost_c, "", 80, 0), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.connect_material_property(_sat(m_card, _mul(m_card, s_c, "A", _const(m_card, float(cfg["alpha_boost"]), -100, 320), "", 40, 240), "", 160, 240), "", unreal.MaterialProperty.MP_OPACITY)
        MEL.recompile_material(m_card)
        card = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
        card.static_mesh_component.set_static_mesh(plane_mesh)
        card.set_actor_scale3d(unreal.Vector(3.2, 3.2, 1.0))
        card.static_mesh_component.set_material(0, m_card)
        stage.append(card)
        _capture(out_name, (-460, 0, 180), (0, 0, 180), fov=45.0)
        _destroy_all(stage)

    # Also capture actual MI_RidgeCloud & MI_CanopyLightShaft shaders live (move backdrop 120 m back so DepthFade(80m) stays clear!)
    eas.destroy_actor(vfx_bg)
    vfx_far_bg = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(14000, 0, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    vfx_far_bg.static_mesh_component.set_static_mesh(plane_mesh)
    vfx_far_bg.set_actor_scale3d(unreal.Vector(600.0, 600.0, 1.0))
    vfx_far_bg.static_mesh_component.set_material(0, m_dark_bg)

    _set_mpc_state(world, mpc, {"WindTime": 2.0, "MistDensity": 0.90, "MorningMistWeight": 0.85, "SunbeamIntensity": 1.0, "TimeOfDay01": 0.35}, {"SunDirection": (0.5, 0.2, 0.84, 0.0)})
    rc_card = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    rc_card.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    rc_card.static_mesh_component.set_static_mesh(plane_mesh)
    rc_card.set_actor_scale3d(unreal.Vector(4.4, 2.4, 1.0))
    rc_card.static_mesh_component.set_material(0, EAL.load_asset("/Game/VFX/MI_RidgeCloud"))
    stage.append(rc_card)
    _capture("vfx_09_ridgecloud.png", (-460, 0, 180), (0, 0, 180), fov=45.0)
    _destroy_all(stage)

    ls_card = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    ls_card.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    ls_card.static_mesh_component.set_static_mesh(plane_mesh)
    ls_card.set_actor_scale3d(unreal.Vector(3.4, 3.8, 1.0))
    ls_card.static_mesh_component.set_material(0, EAL.load_asset("/Game/VFX/MI_CanopyLightShaft"))
    stage.append(ls_card)
    _capture("vfx_10_lightshaft.png", (-460, 0, 180), (0, 0, 180), fov=45.0)
    _destroy_all(stage)

    # Live shader tests for P0-05 (M_VFX_RainSplashRipple) & P0-06 (M_MurimVfxSprite SubUV inset + camera-near fade)
    # Place at 11 m (> 8.5 m NearFadeEndCm) so live shaders render at full opacity without near-fade clipping!
    _set_mpc_state(world, mpc, {"WindTime": 3.4, "RainIntensity": 1.0, "AutumnLeafFallActive": 1.0, "BlossomPetalWeight": 1.0})
    rr_card = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    rr_card.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    rr_card.static_mesh_component.set_static_mesh(plane_mesh)
    rr_card.set_actor_scale3d(unreal.Vector(5.0, 5.0, 1.0))
    rr_card.static_mesh_component.set_material(0, EAL.load_asset("/Game/VFX/MI_VFX_RainRipple"))
    stage.append(rr_card)
    _capture("vfx_11_rain_ripple_live.png", (-1100, 0, 180), (0, 0, 180), fov=38.0)
    _destroy_all(stage)

    lf_card = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, -180, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    lf_card.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    lf_card.static_mesh_component.set_static_mesh(plane_mesh)
    lf_card.set_actor_scale3d(unreal.Vector(3.4, 3.4, 1.0))
    lf_card.static_mesh_component.set_material(0, EAL.load_asset("/Game/VFX/MI_VFX_AutumnLeaf"))
    pt_card = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 180, 180), unreal.Rotator(roll=0.0, pitch=90.0, yaw=0.0))
    pt_card.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    pt_card.static_mesh_component.set_static_mesh(plane_mesh)
    pt_card.set_actor_scale3d(unreal.Vector(3.4, 3.4, 1.0))
    pt_card.static_mesh_component.set_material(0, EAL.load_asset("/Game/VFX/MI_VFX_BlossomPetal"))
    stage.extend([lf_card, pt_card])
    _capture("vfx_12_subuv_live.png", (-1100, 0, 180), (0, 0, 180), fov=40.0)
    _destroy_all(stage)
    eas.destroy_actor(vfx_far_bg)

    # 6. P0-01 Grass Spring Meadow Match & Winter Snow Burial (zero dark charcoal dots!)
    g_ground = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 10), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))
    g_ground.static_mesh_component.set_static_mesh(plane_mesh)
    g_ground.set_actor_scale3d(unreal.Vector(16.0, 16.0, 1.0))
    g_ground.static_mesh_component.set_material(0, m_prev_wf)
    stage.append(g_ground)
    for gx, gy, mesh_p, sc in (
        (-160, -180, "/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", (1.3, 1.3, 1.3)),
        (-60, -60, "/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", (1.5, 1.5, 1.4)),
        (80, -120, "/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", (1.2, 1.2, 1.2)),
        (-120, 120, "/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", (1.4, 1.4, 1.3)),
        (40, 140, "/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01", (1.3, 1.3, 1.2)),
        (160, 40, "/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01", (1.1, 1.1, 1.1)),
    ):
        ga = _spawn_sm(mesh_p, (gx, gy, 10), sc)
        if "Shrub" not in mesh_p:
            ga.static_mesh_component.set_editor_property("cast_shadow", False)
        stage.append(ga)
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-38.0, yaw=-35.0), False)
    sun_c.set_intensity(6.5)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.95, 0.86, 1.0))
    sky_c.set_intensity(1.35)
    _set_mpc_state(world, mpc, {"SeasonIndex": 0.0, "SnowCover": 0.0, "FrostLevel": 0.0}, {"SeasonalFoliageTint": (1.05, 1.12, 0.72, 1.0)})
    _capture("grass_spring_meadow.png", (-720, 0, 320), (0, 0, 40), fov=45.0)
    sun_c.set_light_color(unreal.LinearColor(0.95, 0.98, 1.0, 1.0))
    _set_mpc_state(world, mpc, {"SeasonIndex": 3.0, "SnowCover": 1.0, "FrostLevel": 0.95, "DeciduousBareness": 1.0}, {"SeasonalFoliageTint": (0.85, 0.85, 0.88, 1.0)})
    _capture("grass_winter_burial.png", (-720, 0, 320), (0, 0, 40), fov=45.0)
    _destroy_all(stage)

    # 7. P0-02 MI_HorizonRidge Distant Aerial Perspective & Zero Waffle Tiling
    hz = _spawn_sm("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing", (0, 0, -2500), (1.0, 1.0, 1.0))
    stage.append(hz)
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-32.0, yaw=-45.0), False)
    sun_c.set_intensity(6.5)
    sun_c.set_light_color(unreal.LinearColor(1.0, 0.94, 0.84, 1.0))
    sky_c.set_intensity(1.4)
    _set_mpc_state(world, mpc, {"SeasonIndex": 0.0, "SnowCover": 0.0}, {"SunDirection": (-0.60, 0.60, 0.53, 0.0)})
    _capture("horizon_ridge_day.png", (0, 0, 8000), (220000, 0, 16000), fov=48.0)
    _destroy_all(stage)

    # 8. Read-only L_HomeValley GPU Verification Pass (NEVER saves L_HomeValley.umap!)
    if EAL.does_asset_exist("/Game/Maps/L_HomeValley"):
        level_sub.load_level("/Game/Maps/L_HomeValley")
        if hasattr(unreal, "WorldPartitionBlueprintLibrary"):
            try:
                wp_descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
                if wp_descs:
                    unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in wp_descs])
            except Exception:  # noqa: BLE001
                pass
        v_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        v_eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        unreal.SystemLibrary.execute_console_command(v_world, "r.TextureStreaming 0")
        v_rt = unreal.RenderingLibrary.create_render_target2d(v_world, 1280, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        v_cap_a = v_eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(-15000, 0, 6000), unreal.Rotator(roll=0.0, pitch=-26.0, yaw=0.0))
        v_cap = v_cap_a.capture_component2d
        v_cap.texture_target = v_rt
        v_cap.capture_source = unreal.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR
        v_cap.set_editor_property("capture_every_frame", False)
        v_cap.set_editor_property("capture_on_movement", False)
        v_cap.fov_angle = 50.0

        def _vcap(fname: str, loc_t: Tuple[float, float, float], look_t: Tuple[float, float, float], fov: float = 50.0) -> None:
            lv = unreal.Vector(*loc_t)
            tv = unreal.Vector(*look_t)
            v_cap_a.set_actor_location_and_rotation(lv, unreal.MathLibrary.find_look_at_rotation(lv, tv), False, False)
            v_cap.fov_angle = fov
            v_cap.capture_scene()
            v_cap.capture_scene()
            unreal.RenderingLibrary.export_render_target(v_world, v_rt, str(raw_dir), fname)
            unreal.log(f"[ARCH-006] Captured L_HomeValley read-only preview: Saved/Previews/Materials/_raw/{fname}")

        # Spring Day Overview (Horizon + Meadow Grass + Upper Bench + Stream)
        _set_mpc_state(v_world, mpc, {"SeasonIndex": 0.0, "TimeOfDay01": 0.42, "SpringBlossomWeight": 0.85, "WarmFloraActivity": 1.0, "SunbeamIntensity": 0.90, "MistDensity": 0.25}, {"SunDirection": (-0.45, 0.55, 0.70, 0.0), "SeasonalFoliageTint": (1.02, 1.12, 0.72, 1.0)})
        _vcap("valley_01_spring_overview.png", (-22000, -14000, 6500), (2000, 2000, 1200), fov=52.0)

        # Stream Shallows, Cobbles, Boulders & Foam Collars (Zero Straight Bank Strip!)
        _vcap("valley_02_stream_cobbles_foam.png", (-6000, 2400, 1900), (0, -200, 600), fov=48.0)

        # Rain Puddles & Wet Slopes (Zero Chrome Blowout + Puddle Specular!)
        _set_mpc_state(v_world, mpc, {"SeasonIndex": 0.0, "TimeOfDay01": 0.45, "RainIntensity": 1.0, "Wetness": 1.0, "PuddleFill": 0.85, "WarmFloraActivity": 1.0}, {"SunDirection": (-0.45, 0.55, 0.70, 0.0), "SeasonalFoliageTint": (0.98, 1.08, 0.70, 1.0)})
        _vcap("valley_03_rain_puddles_slopes.png", (-16000, -4000, 4200), (2000, 2000, 1000), fov=52.0)

        # Post-Rain Drying Puddles (PuddleFill = 0.50, Wetness = 0.65, RainIntensity = 0.0)
        _set_mpc_state(v_world, mpc, {"SeasonIndex": 0.0, "TimeOfDay01": 0.45, "RainIntensity": 0.0, "Wetness": 0.65, "PuddleFill": 0.52, "WarmFloraActivity": 1.0}, {"SunDirection": (-0.45, 0.55, 0.70, 0.0), "SeasonalFoliageTint": (1.02, 1.12, 0.72, 1.0)})
        _vcap("valley_04_drying_puddles.png", (-12000, -2500, 3200), (-3500, 1000, 750), fov=48.0)

        # Winter Snow, Sparkle, Bare Weathered Bark + Frost & Grass Burial (Zero Charcoal Dots!)
        _set_mpc_state(v_world, mpc, {"SeasonIndex": 3.0, "TimeOfDay01": 0.45, "RainIntensity": 0.0, "Wetness": 0.0, "PuddleFill": 0.80, "SnowCover": 0.98, "FrostLevel": 0.92, "DeciduousBareness": 1.0, "WarmFloraActivity": 0.0, "WarmFloraYellowing": 1.0}, {"SunDirection": (-0.45, 0.55, 0.70, 0.0), "SeasonalFoliageTint": (0.80, 0.78, 0.75, 1.0)})
        _vcap("valley_05_winter_snow_grass_bark.png", (-18000, -9000, 4800), (0, 1000, 1000), fov=52.0)

        # Autumn Honey-Gold Willow & Amber Deciduous + Pool Aquatic Flora
        _set_mpc_state(v_world, mpc, {"SeasonIndex": 2.0, "TimeOfDay01": 0.36, "RainIntensity": 0.0, "Wetness": 0.0, "PuddleFill": 0.0, "SnowCover": 0.0, "FrostLevel": 0.0, "DeciduousBareness": 0.0, "WarmFloraActivity": 0.85, "WarmFloraYellowing": 0.85, "SunbeamIntensity": 1.0}, {"SunDirection": (-0.55, 0.50, 0.66, 0.0), "SeasonalFoliageTint": (1.90, 0.44, 0.14, 1.0)})
        _vcap("valley_06_autumn_willow_pool.png", (-13000, -14000, 3800), (-3000, -5000, 750), fov=50.0)

        # Destroy transient capture actor and reload Template_Default so L_HomeValley is never dirtied/saved
        v_eas.destroy_actor(v_cap_a)
        level_sub.load_level("/Engine/Maps/Templates/Template_Default")

    # Verify all 8 NS_* load cleanly and expose contracted User parameters
    for ns_name in (
        "NS_ValleyMist",
        "NS_RainPrecipitation",
        "NS_SnowPrecipitation",
        "NS_AutumnLeaves",
        "NS_SpringBlossomPetals",
        "NS_SunlitMotes",
        "NS_Fireflies",
        "NS_WindGustStreaks",
    ):
        ns_asset = EAL.load_asset(f"/Game/VFX/{ns_name}")
        if not ns_asset or not isinstance(ns_asset, unreal.NiagaraSystem):
            raise RuntimeError(f"Preview check failed: missing NiagaraSystem /Game/VFX/{ns_name}")

    unreal.log("[ARCH-006] Completed GPU look-dev preview raw captures under Saved/Previews/Materials/_raw/.")


def main() -> int:
    if "--render-previews" in sys.argv or os.environ.get("MURIM_RENDER_PREVIEWS", "").strip() == "1":
        render_lookdev_previews()
        return 0

    unreal.log("[ARCH-006] Starting v0.1.1 Master Materials, MPC, RVT, LandscapeGrassTypes & 8-System Native Niagara build...")
    mpc = build_mpc_world_state()
    mf_weather = build_mf_weather_surface(mpc)
    rvt_surface, rvt_height = build_rvt_assets()
    grass_types = build_landscape_grass_types()
    build_m_murim_landscape(mpc, mf_weather, grass_types=grass_types)
    m_water = build_m_murim_water(mpc, rvt_height=rvt_height)
    m_foliage = build_m_murim_foliage(mpc, mf_weather, rvt_surface=rvt_surface)
    m_rock = build_m_murim_rock(mpc, mf_weather, rvt_surface=rvt_surface, rvt_height=rvt_height)
    build_m_murim_sky_cloud(mpc)
    m_ridge_cloud = build_m_murim_ridge_cloud(mpc)
    m_light_shaft = build_m_murim_light_shaft(mpc)
    vfx_mis = build_vfx_materials(mpc)
    build_and_assign_material_instances(m_water, m_foliage, m_rock, m_ridge_cloud, m_light_shaft)
    build_niagara_systems(vfx_mis)
    cleanup_orphaned_assets()
    unreal.log("[ARCH-006] SUCCESS: All Core materials, RVT, LandscapeGrassTypes, MPC, MIs, 8 Niagara systems built & orphans cleaned.")
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
