#!/usr/bin/env python3
"""Headless UE 5.8 Master Materials, MPC, Material Instances & Native Niagara VFX builder (ARCH-014 / DEC-045).

Idempotently builds and saves:
  - /Game/Core/MPC_MurimWorldState (16 scalar + 4 vector parameters matching MurimConstants.h,
      calibrated Spring linear grading SeasonalFoliageTint = [1.06, 1.10, 0.86])
  - /Game/Core/MF_MurimWeatherSurface (ART-010: rain wetness 0.52-0.60x diffuse / 0.16-0.24 rough
      with puddle breakup, crisp bright cool-white Winter snow (0.84, 0.88, 0.94), ZERO self-emissive,
      preserved snow micro-drift normal relief from T_Weather_SnowBreakup.B, crisp ice-grain
      roughness 0.40-0.52, and sharp slope cutoff VertexNormalWS.z < 0.62 + CPD[2])
  - /Game/Core/M_MurimLandscape (ART-001: ALL 5 per-biome _D, _N, _ORM textures via
      LandscapeLayerBlend + SAMPLERSOURCE_SharedWrap, <= 12 samplers, <= 220 base-pass instr.,
      macro anti-tiling variation, + MF_MurimWeatherSurface)
  - /Game/Core/M_MurimWater (ART-002: UE5 MSM_SingleLayerWater BLEND_OPAQUE <= 200 instr.,
      reflective jade-blue mountain water in Day, animated multi-phase circular rain ripples
      from T_VFX_WaterRipple_N + T_Water_RippleDetail_N, crisp white-ice T_Water_BankFrost
      along VertexColor.R < 0.35 while keeping center channel dark open water in Winter)
  - /Game/Core/M_MurimFoliage (ART-003..006: luminance-preserving linear grading via
      MPC.SeasonalFoliageTint modulated by CPD[0], bEvergreen=1.0 Lerp(1, Tint, 0.12),
      UV0 BR quadrant blossom card isolation IsBlossomCard bypassing green tint & masking
      cleanly to 0 outside Spring, SubsurfaceColor = OutBaseColor * 0.22, groundcover base AO
      Lerp(0.48, 1.0, WindWeights.A), WindWeights.B leaf/bark split, DeciduousBareness,
      1.6x Bamboo sway)
  - /Game/Core/M_MurimRock (ART-007: world-space triplanar projection pow(abs(VertexNormalWS), 6.0)
      with SAMPLERSOURCE_SharedWrap <= 220 instr., upward-facing crevice moss VertexNormalWS.z > 0.65
      masked off under snow, + MF_MurimWeatherSurface with CPD[2])
  - /Game/Core/M_MurimSkyCloud (ART-008: altitude-shaped mountain cumulus VolumetricCloud)
  - /Game/VFX/M_VFX_ParticleSprite + /Game/VFX/M_VFX_RainSplashRipple + MI_VFX_*
  - Native Niagara Systems via unreal.MurimVfxBuilderLibrary.build_weather_niagara_system:
      NS_ValleyMist (<= 600), NS_RainPrecipitation (<= 5,000 incl. splash ripples),
      NS_SnowPrecipitation (<= 4,000), NS_AutumnLeaves (<= 1,200, 2x2 SubUV)

Execution (from repo root via .env.local):
  "${UE_EDITOR_CMD}" TheWindsOfMurim.uproject \
    -ExecutePythonScript="tools/ue_import/build_materials_vfx.py" \
    -unattended -nop4 -nosplash -nosound -nullrhi -stdout -FullStdOutLogOutput
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import unreal

_UE_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_UE_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_UE_SCRIPT_DIR))

from ue_common import ensure_dir as _ensure_dir, load_or_create_asset as _load_or_create, save_asset as _save_asset  # noqa: E402


MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()

MPC_PATH = "/Game/Core/MPC_MurimWorldState"
MF_WEATHER_PATH = "/Game/Core/MF_MurimWeatherSurface"

# Exact Part 2 Contract (Source/MurimGame/Public/Core/MurimConstants.h + DEC-045 WeatherConfig.json)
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
]

MPC_VECTORS: List[Tuple[str, Tuple[float, float, float, float]]] = [
    ("WindDirection", (0.8660254, 0.5, 0.0, 0.0)),
    ("SunDirection", (0.45, -0.55, 0.70, 0.0)),
    ("MoonDirection", (-0.45, 0.55, -0.70, 0.0)),
    ("SeasonalFoliageTint", (1.12, 1.18, 0.68, 1.0)),
]


def _load_tex(path: str) -> unreal.Texture2D:
    tex = EAL.load_asset(path)
    if not tex or not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"Required Texture2D missing: {path} (run import_all_assets.py first)")
    return tex


def _load_tex_optional(path: str) -> Optional[unreal.Texture2D]:
    if not EAL.does_asset_exist(path):
        return None
    tex = EAL.load_asset(path)
    return tex if isinstance(tex, unreal.Texture2D) else None


def build_rvt_assets() -> Tuple[Optional[unreal.RuntimeVirtualTexture], Optional[unreal.RuntimeVirtualTexture]]:
    """Create Runtime Virtual Texture assets for landscape-to-rock/foliage seamless blending."""
    if not hasattr(unreal, "RuntimeVirtualTexture") or not hasattr(unreal, "RuntimeVirtualTextureFactory"):
        unreal.log_warning("[WWM] RuntimeVirtualTexture API unavailable; skipping RVT setup.")
        return None, None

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

    for rvt, tile_cnt in ((rvt_surface, 8), (rvt_height, 6)):
        for prop, val in (("tile_count", tile_cnt), ("tile_size", 2), ("tile_border_size", 2)):
            try:
                rvt.set_editor_property(prop, val)
            except Exception:  # noqa: BLE001
                pass

    _save_asset(rvt_surface, "/Game/Core/RVT_HomeValley_Surface")
    _save_asset(rvt_height, "/Game/Core/RVT_HomeValley_Height")
    unreal.log("[WWM] Built RVT_HomeValley_Surface & RVT_HomeValley_Height.")
    return rvt_surface, rvt_height


def _make_grass_variety(
    mesh_path: str,
    density: float,
    cull_start: int,
    cull_end: int,
    scale_range: Tuple[float, float],
):
    sm = EAL.load_asset(mesh_path)
    if not sm or not isinstance(sm, unreal.StaticMesh):
        return None
    v = unreal.GrassVariety()
    v.set_editor_property("grass_mesh", sm)
    for prop, val in (
        ("grass_density", unreal.PerPlatformFloat(default=density) if hasattr(unreal, "PerPlatformFloat") else density),
        ("start_cull_distance", unreal.PerPlatformInt(default=cull_start) if hasattr(unreal, "PerPlatformInt") else cull_start),
        ("end_cull_distance", unreal.PerPlatformInt(default=cull_end) if hasattr(unreal, "PerPlatformInt") else cull_end),
        ("scale_x", unreal.FloatInterval(min=scale_range[0], max=scale_range[1]) if hasattr(unreal, "FloatInterval") else scale_range[0]),
        ("scale_y", unreal.FloatInterval(min=scale_range[0], max=scale_range[1]) if hasattr(unreal, "FloatInterval") else scale_range[0]),
        ("scale_z", unreal.FloatInterval(min=scale_range[0] * 0.9, max=scale_range[1] * 1.1) if hasattr(unreal, "FloatInterval") else scale_range[1]),
        ("random_rotation", True),
        ("align_to_surface", True),
        ("use_landscape_lightmap", False),
        ("cast_dynamic_shadow", False),
        ("receives_decals", False),
    ):
        try:
            v.set_editor_property(prop, val)
        except Exception:  # noqa: BLE001
            pass
    return v


def build_landscape_grass_types() -> Dict[str, object]:
    """Create ULandscapeGrassType assets for dense wind-rippled meadows & woodland understory."""
    if not hasattr(unreal, "LandscapeGrassType") or not hasattr(unreal, "GrassVariety"):
        unreal.log_warning("[WWM] LandscapeGrassType API unavailable; skipping grass types.")
        return {}

    factory_cls = getattr(unreal, "LandscapeGrassTypeFactory", None)
    if factory_cls is None:
        return {}

    grass_types: Dict[str, object] = {}
    specs = {
        "LGT_MeadowGrass": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", 36.0, 14000, 26000, (0.78, 1.42)),
        ],
        "LGT_WoodlandUnderstory": [
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01", 14.0, 11000, 20000, (0.75, 1.25)),
            ("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01", 2.4, 12000, 22000, (0.78, 1.22)),
        ],
    }
    for name, entries in specs.items():
        lgt = _load_or_create("/Game/Environment/Assets/Foliage", name, unreal.LandscapeGrassType, factory_cls())
        varieties = [v for e in entries if (v := _make_grass_variety(*e)) is not None]
        if varieties:
            try:
                lgt.set_editor_property("grass_varieties", varieties)
            except Exception:  # noqa: BLE001
                pass
        _save_asset(lgt, f"/Game/Environment/Assets/Foliage/{name}")
        grass_types[name] = lgt
    unreal.log(f"[WWM] Built LandscapeGrassType assets: {list(grass_types.keys())}.")
    return grass_types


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


def _pow(owner, base, base_out: str, exp_node, exp_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionPower, x, y, is_func)
    MEL.connect_material_expressions(base, base_out, n, "Base")
    MEL.connect_material_expressions(exp_node, exp_out, n, "Exp")
    return n


def _vi(owner, src, src_out: str = "", x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionVertexInterpolator, x, y, is_func)
    MEL.connect_material_expressions(src, src_out, n, "")
    return n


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


def _log_material_stats(mat: unreal.Material, label: str, max_ps: Optional[int] = None, max_samplers: Optional[int] = None) -> Dict[str, int]:
    stats = MEL.get_statistics(mat)
    ps = int(stats.num_pixel_shader_instructions)
    vs = int(stats.num_vertex_shader_instructions)
    samplers = int(stats.num_samplers)
    ptex = int(stats.num_pixel_texture_samples)
    unreal.log(
        f"[ARCH-014] STATS {label}: PS_BasePass={ps}, VS={vs}, Samplers={samplers}, PixelTexSamples={ptex}"
    )
    if max_ps is not None and ps > max_ps:
        unreal.log_warning(f"[ARCH-014] BUDGET WARNING {label}: PS_BasePass={ps} exceeds ceiling {max_ps}!")
    if max_samplers is not None and samplers > max_samplers:
        unreal.log_warning(f"[ARCH-014] BUDGET WARNING {label}: Samplers={samplers} exceeds ceiling {max_samplers}!")
    return {"ps": ps, "vs": vs, "samplers": samplers, "ptex": ptex}


# ---------------------------------------------------------------------------
# 1. MPC_MurimWorldState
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
    unreal.log(f"[ARCH-014] Built {MPC_PATH} ({len(scalar_params)} scalars, {len(vector_params)} vectors).")
    return mpc


# ---------------------------------------------------------------------------
# 2. MF_MurimWeatherSurface (ART-010)
# ---------------------------------------------------------------------------

def _vec4f(x: float, y: float, z: float, w: float) -> unreal.Vector4f:
    v = unreal.Vector4f()
    v.import_text(f"(X={x},Y={y},Z={z},W={w})")
    return v


def build_mf_weather_surface(mpc: unreal.MaterialParameterCollection) -> unreal.MaterialFunction:
    """Shared weather surface function (Rain wetness + crisp relief-rich Winter snow).

    Zero VertexInterpolator nodes inside this function so it evaluates cleanly on BOTH
    ALandscape (FLandscapeVertexFactory, where heightmap normals are evaluated in PS)
    and StaticMesh/ISM hosts (M_MurimRock, M_MurimFoliage).
    """
    mf = _load_or_create(
        "/Game/Core",
        "MF_MurimWeatherSurface",
        unreal.MaterialFunction,
        unreal.MaterialFunctionFactoryNew(),
    )
    _clear_function_expressions(mf)

    # Function Inputs
    in_base = _node(mf, unreal.MaterialExpressionFunctionInput, -1200, -320, is_func=True)
    in_base.set_editor_property("input_name", "InBaseColor")
    in_base.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_base.set_editor_property("use_preview_value_as_default", True)
    in_base.set_editor_property("preview_value", _vec4f(0.45, 0.45, 0.45, 1.0))

    in_rough = _node(mf, unreal.MaterialExpressionFunctionInput, -1200, -100, is_func=True)
    in_rough.set_editor_property("input_name", "InRoughness")
    in_rough.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_rough.set_editor_property("use_preview_value_as_default", True)
    in_rough.set_editor_property("preview_value", _vec4f(0.75, 0.0, 0.0, 0.0))

    in_norm = _node(mf, unreal.MaterialExpressionFunctionInput, -1200, 120, is_func=True)
    in_norm.set_editor_property("input_name", "InNormal")
    in_norm.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_norm.set_editor_property("use_preview_value_as_default", True)
    in_norm.set_editor_property("preview_value", _vec4f(0.0, 0.0, 1.0, 0.0))

    in_bias = _node(mf, unreal.MaterialExpressionFunctionInput, -1200, 340, is_func=True)
    in_bias.set_editor_property("input_name", "InSnowBias")
    in_bias.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_bias.set_editor_property("use_preview_value_as_default", True)
    in_bias.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    in_snow_scale = _node(mf, unreal.MaterialExpressionFunctionInput, -1200, 440, is_func=True)
    in_snow_scale.set_editor_property("input_name", "InSnowCoverScale")
    in_snow_scale.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_snow_scale.set_editor_property("use_preview_value_as_default", True)
    in_snow_scale.set_editor_property("preview_value", _vec4f(1.0, 0.0, 0.0, 0.0))

    in_wet_rmin = _node(mf, unreal.MaterialExpressionFunctionInput, -1200, -210, is_func=True)
    in_wet_rmin.set_editor_property("input_name", "InWetRoughMin")
    in_wet_rmin.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_wet_rmin.set_editor_property("use_preview_value_as_default", True)
    in_wet_rmin.set_editor_property("preview_value", _vec4f(0.16, 0.0, 0.0, 0.0))

    # Optional pre-scaled 32-bit world UV (~20.8m tile = WorldPosition.XY * 0.00048).
    # Landscape supplies LandscapeLayerCoords * 0.384 (0 LWC, 0 VertexInterpolator);
    # StaticMesh/ISM hosts supply VS-interpolated WorldPosition.XY * 0.00048;
    # unconnected callers cleanly fall back to PS WorldPosition.XY * 0.00048.
    wpos_fallback = _node(mf, unreal.MaterialExpressionWorldPosition, -1580, 560, is_func=True)
    wpos_xy_fallback = _mask(mf, wpos_fallback, "", r=True, g=True, x=-1400, y=560, is_func=True)
    macro_uv_fallback = _mul(mf, wpos_xy_fallback, "", _const(mf, 0.00048, -1400, 640, is_func=True), "", -1260, 560, is_func=True)
    in_macro_uv = _node(mf, unreal.MaterialExpressionFunctionInput, -1040, 560, is_func=True)
    in_macro_uv.set_editor_property("input_name", "InMacroUV")
    in_macro_uv.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR2)
    in_macro_uv.set_editor_property("use_preview_value_as_default", True)
    MEL.connect_material_expressions(macro_uv_fallback, "", in_macro_uv, "Preview")

    # MPC reads (evaluated cleanly in Pixel Shader — ZERO VertexInterpolator on Landscape!)
    mpc_wet = _mpc_param(mf, mpc, "Wetness", -960, -440, is_func=True)
    mpc_rain = _mpc_param(mf, mpc, "RainIntensity", -960, -340, is_func=True)
    mpc_snow = _mpc_param(mf, mpc, "SnowCover", -960, 260, is_func=True)
    mpc_frost = _mpc_param(mf, mpc, "FrostLevel", -960, 360, is_func=True)

    rain_wet = _mul(mf, mpc_rain, "", _const(mf, 0.90, -800, -320, is_func=True), "", -680, -340, is_func=True)
    eff_wet_raw = _node(mf, unreal.MaterialExpressionMax, -560, -400, is_func=True)
    MEL.connect_material_expressions(mpc_wet, "", eff_wet_raw, "A")
    MEL.connect_material_expressions(rain_wet, "", eff_wet_raw, "B")
    eff_wet = _sat(mf, eff_wet_raw, "", -440, -400, is_func=True)

    # World-space T_Weather_SnowBreakup (R=macro snow breakup, G=wet puddle variation, B=micro-drift height)
    macro_uv = in_macro_uv
    snow_tex = _load_tex("/Game/Environment/Assets/Weather/T_Weather_SnowBreakup")
    s_macro = _tex_sample(mf, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-600, y=540, is_func=True)
    MEL.connect_material_expressions(macro_uv, "", s_macro, "UVs")

    # Rain wetness with T_Weather_SnowBreakup.G puddle breakup: diffuse 0.52-0.60x, roughness 0.16-0.24
    # Algebraic form: wet_darken = 1 - eff_wet * (0.40 + 0.08 * G), wet_rough_target = 0.24 - 0.08 * G
    g_puddle_8 = _mul(mf, s_macro, "G", _const(mf, 0.08, -320, -240, is_func=True), "", -180, -240, is_func=True)
    wet_darken = _sub(
        mf,
        _const(mf, 1.0, -40, -460, is_func=True),
        "",
        _mul(mf, eff_wet, "", _add(mf, _const(mf, 0.40, -180, -380, is_func=True), "", g_puddle_8, "", -40, -360, is_func=True), "", 100, -400, is_func=True),
        "",
        220,
        -420,
        is_func=True,
    )
    wet_base = _mul(mf, in_base, "", wet_darken, "", 340, -360, is_func=True)

    wet_rough_raw = _sub(mf, _const(mf, 0.24, -180, -120, is_func=True), "", g_puddle_8, "", 40, -120, is_func=True)
    wet_rough_target = _node(mf, unreal.MaterialExpressionMax, 170, -120, is_func=True)
    MEL.connect_material_expressions(wet_rough_raw, "", wet_rough_target, "A")
    MEL.connect_material_expressions(in_wet_rmin, "", wet_rough_target, "B")
    wet_rough = _lerp(mf, in_rough, "", wet_rough_target, "", eff_wet, "", 320, -120, is_func=True)

    # Sharp slope cutoff: VertexNormalWS.z < 0.62 + CPD[2] exposes steep dark stratified sandstone cliffs cleanly.
    # Evaluated directly in PS (valid on FLandscapeVertexFactory heightmap normals AND StaticMesh/ISM, zero cyclic MP_NORMAL dependency).
    vnorm = _node(mf, unreal.MaterialExpressionVertexNormalWS, -960, 760, is_func=True)
    vnorm_z = _mask(mf, vnorm, "", b=True, x=-780, y=760, is_func=True)
    slope_bias = _add(mf, vnorm_z, "", in_bias, "", -600, 740, is_func=True)
    breakup_offset = _mul(
        mf,
        _sub(mf, s_macro, "R", _const(mf, 0.50, -460, 660, is_func=True), "", -340, 660, is_func=True),
        "",
        _const(mf, 0.16, -340, 720, is_func=True),
        "",
        -220,
        680,
        is_func=True,
    )
    slope_metric = _add(mf, slope_bias, "", breakup_offset, "", -80, 720, is_func=True)
    up_mask = _sat(
        mf,
        _mul(
            mf,
            _sub(mf, slope_metric, "", _const(mf, 0.62, -60, 800, is_func=True), "", 80, 740, is_func=True),
            "",
            _const(mf, 8.5, 80, 820, is_func=True),
            "",
            220,
            740,
            is_func=True,
        ),
        "",
        340,
        740,
        is_func=True,
    )

    snow_drive = _sat(
        mf,
        _mul(
            mf,
            _add(mf, mpc_snow, "", _mul(mf, mpc_frost, "", _const(mf, 0.18, -760, 380, is_func=True), "", -600, 360, is_func=True), "", -440, 300, is_func=True),
            "",
            _const(mf, 1.12, -440, 380, is_func=True),
            "",
            -280,
            320,
            is_func=True,
        ),
        "",
        -120,
        320,
        is_func=True,
    )
    snow_mask = _sat(
        mf,
        _mul(mf, _mul(mf, up_mask, "", snow_drive, "", 480, 480, is_func=True), "", in_snow_scale, "", 560, 500, is_func=True),
        "",
        660,
        480,
        is_func=True,
    )

    # Crisp bright cool-white snow albedo centered on (0.86, 0.91, 0.98) (VR-P2-01), ZERO self-emissive
    snow_col_lo = _const3(mf, 0.82, 0.88, 0.96, 420, -380, is_func=True)
    snow_col_hi = _const3(mf, 0.90, 0.94, 1.00, 420, -280, is_func=True)
    snow_col = _lerp(mf, snow_col_lo, "", snow_col_hi, "", s_macro, "R", 600, -320, is_func=True)
    out_base_expr = _lerp(mf, wet_base, "", snow_col, "", snow_mask, "", 820, -320, is_func=True)

    # Crisp ice-grain snow roughness (0.40-0.52)
    snow_rough = _lerp(mf, _const(mf, 0.40, 420, -140, is_func=True), "", _const(mf, 0.52, 420, -60, is_func=True), "", s_macro, "G", 600, -100, is_func=True)
    out_rough_expr = _lerp(mf, wet_rough, "", snow_rough, "", snow_mask, "", 820, -100, is_func=True)

    # Preserved smooth snow micro-drift normal relief derived from T_Weather_SnowBreakup.B via wide-baseline
    # finite differences (du=0.018 >> 4px BC1 block size so zero blocky DDX/DDY compression artifacts; 0 extra samplers)
    drift_uv_x = _add(mf, macro_uv, "", _const2(mf, 0.018, 0.0, -560, 960, is_func=True), "", -420, 940, is_func=True)
    drift_uv_y = _add(mf, macro_uv, "", _const2(mf, 0.0, 0.018, -560, 1080, is_func=True), "", -420, 1060, is_func=True)

    sdx = _tex_sample(mf, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-260, y=940, is_func=True)
    MEL.connect_material_expressions(drift_uv_x, "", sdx, "UVs")
    sdy = _tex_sample(mf, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-260, y=1060, is_func=True)
    MEL.connect_material_expressions(drift_uv_y, "", sdy, "UVs")

    drift_h0_2 = _append(mf, s_macro, "B", s_macro, "B", -120, 940, is_func=True)
    drift_hxy = _append(mf, sdx, "B", sdy, "B", -120, 1060, is_func=True)
    drift_xy = _mul(mf, _sub(mf, drift_h0_2, "", drift_hxy, "", 40, 1000, is_func=True), "", _const(mf, 0.85, 40, 1080, is_func=True), "", 180, 1000, is_func=True)

    # Blend 48% of underlying terrain/rock normal XY with wind-sculpted snow micro-drift XY (UE5 BasePass normalizes MP_NORMAL)
    in_n_xy = _mask(mf, in_norm, "", r=True, g=True, x=-420, y=120, is_func=True)
    base_n_xy_att = _mul(mf, in_n_xy, "", _const(mf, 0.48, -240, 160, is_func=True), "", -100, 140, is_func=True)
    snow_n_xy = _add(mf, base_n_xy_att, "", drift_xy, "", 380, 160, is_func=True)
    snow_norm = _append(mf, snow_n_xy, "", _const(mf, 1.0, 420, 260, is_func=True), "", 580, 200, is_func=True)
    out_norm_expr = _lerp(mf, in_norm, "", snow_norm, "", snow_mask, "", 860, 160, is_func=True)

    # Contracted Function Outputs
    out_base = _node(mf, unreal.MaterialExpressionFunctionOutput, 1100, -320, is_func=True)
    out_base.set_editor_property("output_name", "OutBaseColor")
    MEL.connect_material_expressions(out_base_expr, "", out_base, "")

    out_rough = _node(mf, unreal.MaterialExpressionFunctionOutput, 1100, -100, is_func=True)
    out_rough.set_editor_property("output_name", "OutRoughness")
    MEL.connect_material_expressions(out_rough_expr, "", out_rough, "")

    out_norm = _node(mf, unreal.MaterialExpressionFunctionOutput, 1100, 160, is_func=True)
    out_norm.set_editor_property("output_name", "OutNormal")
    MEL.connect_material_expressions(out_norm_expr, "", out_norm, "")

    MEL.update_material_function(mf)
    _save_asset(mf, MF_WEATHER_PATH)
    unreal.log(f"[ARCH-014] Built {MF_WEATHER_PATH}.")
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
    return fn


# ---------------------------------------------------------------------------
# 3. M_MurimLandscape (ART-001 — ALL 5 per-biome _D, _N, _ORM + SharedWrap)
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

    # Natural 9.0 m base detail tile + 37-deg rotated ~29 m macro tile on native 1.0 m/quad ALandscape
    # (ZERO VertexInterpolator & ZERO LWC on FLandscapeVertexFactory; eliminates meadow/bench plaid grid tiling!)
    mapping_scale = 9.0
    coords = _node(mat, unreal.MaterialExpressionLandscapeLayerCoords, -1480, 0)
    coords.set_editor_property("mapping_scale", mapping_scale)

    # Rotated non-harmonic macro UV: rot(37 deg) * 0.31 -> cos=0.8*0.31=0.248, sin=0.6*0.31=0.186 (~29.0 m tile)
    cx = _mask(mat, coords, "", r=True, x=-1340, y=-420)
    cy = _mask(mat, coords, "", g=True, x=-1340, y=-340)
    rot_u = _sub(
        mat,
        _mul(mat, cx, "", _const(mat, 0.248, -1240, -460), "", -1160, -440),
        "",
        _mul(mat, cy, "", _const(mat, 0.186, -1240, -380), "", -1160, -380),
        "",
        -1040,
        -420,
    )
    rot_v = _add(
        mat,
        _mul(mat, cx, "", _const(mat, 0.186, -1240, -300), "", -1160, -300),
        "",
        _mul(mat, cy, "", _const(mat, 0.248, -1240, -240), "", -1160, -240),
        "",
        -1040,
        -280,
    )
    coords_macro = _append(mat, rot_u, "", rot_v, "", -920, -360)

    # World-space macro breakup noise sampled via LandscapeLayerCoords (0 extra sampler states via SharedWrap)
    # coords * (mapping_scale * 0.011) = ~91 m macro breakup tile
    macro_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.011, -1180, -820), "", -1040, -820)
    snow_tex = _load_tex("/Game/Environment/Assets/Weather/T_Weather_SnowBreakup")
    s_macro = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-860, y=-820)
    MEL.connect_material_expressions(macro_uv, "", s_macro, "UVs")
    tile_blend = _sat(
        mat,
        _add(mat, _const(mat, 0.24, -700, -880), "", _mul(mat, s_macro, "R", _const(mat, 0.56, -700, -800), "", -580, -820), "", -440, -840),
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

    # Subtle linear seasonal tint on Meadow & Woodland (luminance-preserving)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1100, -680)
    tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-920, y=-680)
    subtle_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -920, -600), "", tint_rgb, "", _const(mat, 0.24, -920, -520), "", -720, -620)

    # Bind ALL 5 per-biome _D, _N, and _ORM textures via SAMPLERSOURCE_SharedWrap (<= 12 samplers)
    # Meadow & Bench add dual-scale rotated macro albedo blending to eliminate flat-clearing grid periodicity (VR-P0-03).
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

        if z in ("Meadow", "Bench"):
            sd_macro = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-840, y=y0 - 40)
            MEL.connect_material_expressions(coords_macro, "", sd_macro, "UVs")
            albedo_src = _lerp(mat, sd, "RGB", sd_macro, "RGB", tile_blend, "", -700, y0)
            albedo_out = ""
        else:
            albedo_src = sd
            albedo_out = "RGB"

        if z in ("Meadow", "Woodland"):
            tinted = _mul(mat, albedo_src, albedo_out, subtle_tint, "", -540, y0)
            MEL.connect_material_expressions(tinted, "", blend_base, f"Layer {z}")
        else:
            MEL.connect_material_expressions(albedo_src, albedo_out, blend_base, f"Layer {z}")

        MEL.connect_material_expressions(so, "G", blend_rough, f"Layer {z}")
        MEL.connect_material_expressions(sn, "RGB", blend_norm, f"Layer {z}")
        MEL.connect_material_expressions(so, "R", blend_ao, f"Layer {z}")

    # Organic world-noise albedo hue/value & roughness breakup across broad valley clearings (VR-P0-03)
    macro_tint = _lerp(
        mat,
        _const3(mat, 0.84, 0.90, 0.78, -60, -840),
        "",
        _const3(mat, 1.14, 1.12, 0.92, -60, -740),
        "",
        s_macro,
        "G",
        100,
        -780,
    )
    base_macro = _mul(mat, blend_base, "", macro_tint, "", 180, -340)

    rough_delta = _mul(mat, _sub(mat, s_macro, "B", _const(mat, 0.50, -60, -640), "", 40, -640), "", _const(mat, 0.14, 40, -560), "", 140, -600)
    rough_macro = _sat(mat, _add(mat, blend_rough, "", rough_delta, "", 160, -60), "", 280, -60)

    # Wet shoreline cobble/mud margin along Streambed -> bank transition (keeps banks naturally damp even in Clear)
    ls_stream = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 60, -480)
    ls_stream.set_editor_property("parameter_name", "Streambed")
    wet_bank_band = _sat(mat, _mul(mat, ls_stream, "", _const(mat, 2.2, 140, -440), "", 220, -480), "", 300, -480)
    damp_base = _lerp(mat, base_macro, "", _mul(mat, base_macro, "", _const(mat, 0.62, 160, -400), "", 240, -380), "", wet_bank_band, "", 360, -340)
    damp_rough = _lerp(mat, rough_macro, "", _const(mat, 0.24, 240, -140), "", wet_bank_band, "", 340, -100)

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
        x=480,
        y=-80,
    )

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(blend_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(_const(mat, 0.0, 480, 260), "", unreal.MaterialProperty.MP_METALLIC)

    # Runtime Virtual Texture Output (enables seamless terrain-to-rock/cliff blending in M_MurimRock)
    if hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureOutput"):
        try:
            rvt_out = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureOutput, 760, -120)
            wpos_land = _node(mat, unreal.MaterialExpressionWorldPosition, 540, 340)
            wpos_land_z = _mask(mat, wpos_land, "", b=True, x=660, y=340)
            MEL.connect_material_expressions(wf, "OutBaseColor", rvt_out, "BaseColor")
            MEL.connect_material_expressions(wf, "OutRoughness", rvt_out, "Roughness")
            MEL.connect_material_expressions(wf, "OutNormal", rvt_out, "Normal")
            MEL.connect_material_expressions(wpos_land_z, "", rvt_out, "WorldHeight")
        except Exception as exc:  # noqa: BLE001
            unreal.log_warning(f"[WWM] RVT output hookup skipped on M_MurimLandscape: {exc}")

    # Dense Wind-Rippled Meadow Grass & Woodland Understory via LandscapeGrassOutput
    if grass_types and hasattr(unreal, "MaterialExpressionLandscapeGrassOutput") and hasattr(unreal, "GrassInput"):
        try:
            grass_out = _node(mat, unreal.MaterialExpressionLandscapeGrassOutput, 760, 260)
            grass_inputs = []
            for pin_name, lgt_key in (("MeadowGrass", "LGT_MeadowGrass"), ("WoodlandUnderstory", "LGT_WoodlandUnderstory")):
                lgt_asset = grass_types.get(lgt_key)
                if lgt_asset is not None:
                    gi = unreal.GrassInput()
                    gi.set_editor_property("name", pin_name)
                    gi.set_editor_property("grass_type", lgt_asset)
                    grass_inputs.append(gi)
            if grass_inputs:
                grass_out.set_editor_property("grass_types", grass_inputs)
                ls_meadow = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 480, 420)
                ls_meadow.set_editor_property("parameter_name", "Meadow")
                ls_wood = _node(mat, unreal.MaterialExpressionLandscapeLayerSample, 480, 500)
                ls_wood.set_editor_property("parameter_name", "Woodland")
                # Suppress grass cleanly inside wet streambed
                dry_mask = _one_minus(mat, wet_bank_band, "", 540, 360)
                MEL.connect_material_expressions(_mul(mat, ls_meadow, "", dry_mask, "", 640, 420), "", grass_out, "MeadowGrass")
                MEL.connect_material_expressions(_mul(mat, ls_wood, "", dry_mask, "", 640, 500), "", grass_out, "WoodlandUnderstory")
        except Exception as exc:  # noqa: BLE001
            unreal.log_warning(f"[WWM] LandscapeGrassOutput hookup skipped on M_MurimLandscape: {exc}")

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimLandscape")
    _log_material_stats(mat, "/Game/Core/M_MurimLandscape", max_ps=240, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 4. M_MurimWater (ART-002 — UE5 MSM_SingleLayerWater BLEND_OPAQUE <= 200 instr.)
# ---------------------------------------------------------------------------

def build_m_murim_water(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimWater", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    # World-space normals eliminate UV0 tangent-frame discrepancies across the Z=4.00 m
    # SM_StreamRibbon_01 <-> SM_NaturalPool_01 confluence while following sloped upper stream faces!
    mat.set_editor_property("tangent_space_normal", False)

    world_flow_scale = _scalar_param(mat, "WorldFlowScale", 0.0014, -1300, -360)
    world_ripple_scale = _scalar_param(mat, "WorldRippleScale", 0.0028, -1300, -280)
    world_flow_speed = _scalar_param(mat, "WorldFlowSpeed", 0.14, -1300, -200)
    foam_strength = _scalar_param(mat, "ShoreFoamStrength", 0.68, -1300, 120)
    water_scatter = _vector_param(mat, "WaterScattering", (0.032, 0.135, 0.145, 1.0), -800, 740)
    water_absorb = _vector_param(mat, "WaterAbsorption", (1.12, 0.46, 0.38, 1.0), -800, 880)

    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1300, -100)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -1300, 20)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1300, 220)

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1300, 420)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1120, y=420)

    # World-aligned spline FlowMap (falls back cleanly to prevailing valley flow vector if not yet imported)
    scroll_dist = _mul(mat, mpc_wind_time, "", world_flow_speed, "", -1080, -180)
    flowmap_tex = _load_tex_optional("/Game/Environment/Assets/Water/T_Water_FlowMap")
    if flowmap_tex is not None:
        fm_uv = _vi(
            mat,
            _mul(mat, _add(mat, wpos_xy, "", _const2(mat, 126000.0, 126000.0, -1180, -460), "", -1060, -460), "", _const(mat, 1.0 / 252000.0, -1060, -400), "", -940, -440),
            "",
            -840,
            -440,
        )
        s_fm = _tex_sample(mat, flowmap_tex, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, clamp=True, x=-720, y=-480)
        MEL.connect_material_expressions(fm_uv, "", s_fm, "UVs")
        fm_rg = _sub(mat, _mul(mat, _mask(mat, s_fm, "RGB", r=True, g=True, x=-560, y=-500), "", _const(mat, 2.0, -560, -440), "", -460, -480), "", _const2(mat, 1.0, 1.0, -460, -420), "", -360, -480)
        fm_spd = _add(mat, _const(mat, 0.35, -560, -380), "", _mul(mat, s_fm, "B", _const(mat, 0.85, -560, -320), "", -460, -360), "", -360, -380)
        flow_dir_vec = _mul(mat, fm_rg, "", fm_spd, "", -240, -440)
        flow_scroll = _mul(mat, flow_dir_vec, "", _mul(mat, scroll_dist, "", _const(mat, -1.0, -960, -260), "", -840, -260), "", -680, -300)
    else:
        flow_scroll = _mul(mat, _const2(mat, 0.92, -0.39, -1080, -260), "", scroll_dist, "", -920, -220)
    flow_uv = _add(mat, _vi(mat, _mul(mat, wpos_xy, "", world_flow_scale, "", -920, -360), "", -760, -360), "", flow_scroll, "", -620, -320)

    # Secondary cross-ripple (~3.6 m repeat) uses 90-deg rotated world XY (Y, -X) + counter-drift
    # so fine ripples cross primary flow organically with zero parallel streak lock
    wpos_x = _mask(mat, wpos_xy, "", r=True, x=-1120, y=-40)
    wpos_y = _mask(mat, wpos_xy, "", g=True, x=-1120, y=10)
    wpos_rot90 = _append(mat, wpos_y, "", _mul(mat, wpos_x, "", _const(mat, -1.0, -1020, -40), "", -940, -40), "", -840, -20)
    rip_scroll = _mul(mat, _const2(mat, -0.11, 0.09, -920, -120), "", mpc_wind_time, "", -780, -120)
    detail_uv = _vi(
        mat,
        _add(mat, _mul(mat, wpos_rot90, "", world_ripple_scale, "", -740, -20), "", rip_scroll, "", -620, -100),
        "",
        -540,
        -100,
    )

    tex_flow_n = _load_tex("/Game/Environment/Assets/Water/T_Water_Flow_N")
    tex_ripple_n = _load_tex("/Game/Environment/Assets/Water/T_Water_RippleDetail_N")
    tex_vfx_rip_n = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")
    tex_frost_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_D")
    tex_frost_orm = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM")

    s_flow_n = _tex_param(mat, "WaterFlowNormal", tex_flow_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-420, y=-320)
    MEL.connect_material_expressions(flow_uv, "", s_flow_n, "UVs")

    s_detail_n = _tex_param(mat, "WaterRippleNormal", tex_ripple_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-420, y=-120)
    MEL.connect_material_expressions(detail_uv, "", s_detail_n, "UVs")

    # Combine world-space XY wave slopes (un-rotating 90-deg secondary sample (-ny, nx) back into world XY)
    flow_n_xy = _mul(mat, _mask(mat, s_flow_n, "RGB", r=True, g=True, x=-240, y=-320), "", _const(mat, 0.42, -240, -250), "", -100, -320)
    det_nx = _mask(mat, s_detail_n, "RGB", r=True, x=-240, y=-140)
    det_ny = _mask(mat, s_detail_n, "RGB", g=True, x=-240, y=-80)
    det_rot_xy = _append(mat, _mul(mat, det_ny, "", _const(mat, -1.0, -140, -80), "", -40, -80), "", det_nx, "", 40, -120)
    detail_n_xy = _mul(mat, det_rot_xy, "", _const(mat, 0.34, 40, -40), "", 140, -120)
    base_water_xy = _add(mat, flow_n_xy, "", detail_n_xy, "", 220, -220)

    # Stochastic world-space noise (SharedWrap T_Weather_SnowBreakup, 0 extra samplers) breaks up rain ripple grid
    # so circular raindrop rings appear organically across the stream & pool with zero regular polka-dot pattern!
    tex_rain_noise = _load_tex("/Game/Environment/Assets/Weather/T_Weather_SnowBreakup")
    rain_noise_uv = _vi(mat, _mul(mat, wpos_xy, "", _const(mat, 0.00075, -1080, 480), "", -940, 480), "", -820, 480)
    s_rain_noise = _tex_sample(mat, tex_rain_noise, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-680, y=480)
    MEL.connect_material_expressions(rain_noise_uv, "", s_rain_noise, "UVs")
    rain_warp_rg = _mul(mat, _sub(mat, _mask(mat, s_rain_noise, "RGB", r=True, g=True, x=-520, y=440), "", _const2(mat, 0.5, 0.5, -520, 500), "", -380, 460), "", _const(mat, 0.42, -380, 520), "", -260, 460)
    rain_mask_a = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "R", _const(mat, 0.40, -520, 560), "", -380, 560), "", _const(mat, 3.0, -380, 620), "", -260, 560), "", -140, 560)
    rain_mask_b = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "G", _const(mat, 0.40, -520, 660), "", -380, 660), "", _const(mat, 3.0, -380, 720), "", -260, 660), "", -140, 660)

    # Animated multi-phase circular rain ripples using T_VFX_WaterRipple_N driven by MPC.WindTime & RainIntensity
    # Domain-warped & stochastically masked so raindrop rings distribute organically with zero grid alignment!
    def _rain_ripple_layer(scale_uv: float, phase_offset: float, uv_offset: Tuple[float, float], y_base: int, stoch_mask, rotate_37: bool = False):
        t_raw = _add(
            mat,
            _mul(mat, mpc_wind_time, "", _const(mat, 1.25, -1080, y_base), "", -940, y_base),
            "",
            _const(mat, phase_offset, -940, y_base + 50),
            "",
            -800,
            y_base,
        )
        phase = _frac(mat, t_raw, "", -680, y_base)
        # UE5 Sine has Period=1.0, so sin(phase * 0.5) arches smoothly 0 -> 1 -> 0 across life
        env_vs = _node(mat, unreal.MaterialExpressionSine, -520, y_base)
        MEL.connect_material_expressions(_mul(mat, phase, "", _const(mat, 0.5, -620, y_base + 50), "", -580, y_base), "", env_vs, "")
        env = _vi(mat, _sat(mat, env_vs, "", -380, y_base), "", -260, y_base)

        if rotate_37:
            wx_c = _mask(mat, wpos_xy, "", r=True, x=-1040, y=y_base + 90)
            wy_c = _mask(mat, wpos_xy, "", g=True, x=-1040, y=y_base + 140)
            rx = _sub(mat, _mul(mat, wx_c, "", _const(mat, 0.8, -960, y_base + 80), "", -880, y_base + 80), "", _mul(mat, wy_c, "", _const(mat, 0.6, -960, y_base + 120), "", -880, y_base + 120), "", -780, y_base + 95)
            ry = _add(mat, _mul(mat, wx_c, "", _const(mat, 0.6, -960, y_base + 160), "", -880, y_base + 160), "", _mul(mat, wy_c, "", _const(mat, 0.8, -960, y_base + 200), "", -880, y_base + 200), "", -780, y_base + 175)
            base_xy = _append(mat, rx, "", ry, "", -700, y_base + 130)
        else:
            base_xy = wpos_xy

        # Repeating world-space ripple cells routed through VertexInterpolator + organic noise domain warp
        grid_uv = _vi(
            mat,
            _add(
                mat,
                _mul(mat, base_xy, "", _const(mat, scale_uv, -940, y_base + 110), "", -800, y_base + 110),
                "",
                _const2(mat, uv_offset[0], uv_offset[1], -800, y_base + 160),
                "",
                -660,
                y_base + 120,
            ),
            "",
            -560,
            y_base + 120,
        )
        warped_uv = _add(mat, grid_uv, "", rain_warp_rg, "", -490, y_base + 120)
        cell_uv = _frac(mat, warped_uv, "", -400, y_base + 120)
        centered = _sub(mat, cell_uv, "", _const2(mat, 0.5, 0.5, -400, y_base + 180), "", -280, y_base + 130)
        # Expanding ripple scale without division: 1.55 -> 0.85 as phase 0 -> 1
        inv_scale = _vi(mat, _sub(mat, _const(mat, 1.55, -360, y_base + 220), "", _mul(mat, phase, "", _const(mat, 0.70, -360, y_base + 280), "", -220, y_base + 260), "", -100, y_base + 220), "", 0, y_base + 220)
        rip_uv = _add(mat, _mul(mat, centered, "", inv_scale, "", 80, y_base + 140), "", _const2(mat, 0.5, 0.5, 80, y_base + 210), "", 160, y_base + 140)
        s_rip = _tex_sample(mat, tex_vfx_rip_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=260, y=y_base + 120)
        MEL.connect_material_expressions(rip_uv, "", s_rip, "UVs")
        rip_xy = _mask(mat, s_rip, "RGB", r=True, g=True, x=400, y=y_base + 120)
        return _mul(mat, rip_xy, "", _mul(mat, env, "", stoch_mask, "", 480, y_base + 60), "", 580, y_base + 100)

    # Organic non-grid circular rain splash rings (~2.27 m & ~1.64 m rotated 37 deg, stochastically masked, VR-P0-02)
    rip_xy_a = _rain_ripple_layer(0.0044, 0.0, (0.0, 0.0), 40, rain_mask_a, rotate_37=False)
    rip_xy_b = _rain_ripple_layer(0.0061, 0.5, (0.43, 0.29), 360, rain_mask_b, rotate_37=True)
    rain_sat = _sat(mat, mpc_rain, "", 540, 260)
    rain_rip_xy = _mul(
        mat,
        _add(mat, rip_xy_a, "", rip_xy_b, "", 680, 180),
        "",
        _mul(mat, rain_sat, "", _const(mat, 2.05, 540, 320), "", 680, 280),
        "",
        800,
        200,
    )

    # Soften flow wave noise slightly during rain so circular rain-drop ripples read unmistakably
    base_wn_damp = _lerp(mat, _const(mat, 1.0, 260, -300), "", _const(mat, 0.62, 260, -240), "", rain_sat, "", 360, -280)
    base_wn_xy = _mul(mat, base_water_xy, "", base_wn_damp, "", 460, -200)
    combined_wave_xy = _add(mat, base_wn_xy, "", rain_rip_xy, "", 880, -140)

    # Subtle capillary ring crest glint catching overcast rain sky light (natural non-grid readability in PT-09-rain)
    rain_rip_len = _node(mat, unreal.MaterialExpressionLength, 880, 260)
    MEL.connect_material_expressions(rain_rip_xy, "", rain_rip_len, "")
    rip_crest = _sat(mat, _mul(mat, rain_rip_len, "", _const(mat, 0.42, 880, 340), "", 1000, 280), "", 1120, 280)

    # Combined shoreline metric = min(WaterMask.R, true geometric water depth SceneDepthWithoutWater - PixelDepth / 135 cm)
    # Guarantees soft shallow Day banks AND unmistakable crisp Winter bank frost right along the water/terrain contact!
    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1100, 620)
    scene_d = _node(mat, unreal.MaterialExpressionSceneDepthWithoutWater, -1100, 740)
    pixel_d = _node(mat, unreal.MaterialExpressionPixelDepth, -1100, 820)
    water_depth_cm = _sub(mat, scene_d, "", pixel_d, "", -940, 780)
    depth_norm = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 135.0, -940, 860), "", -820, 800), "", -700, 800)
    shore_metric = _node(mat, unreal.MaterialExpressionMin, -580, 700)
    MEL.connect_material_expressions(vcol, "R", shore_metric, "A")
    MEL.connect_material_expressions(depth_norm, "", shore_metric, "B")
    shore_t = _sat(mat, _mul(mat, shore_metric, "", _const(mat, 3.2, -460, 760), "", -340, 720), "", -220, 720)

    # Winter Bank Frost along shoreline (shore_metric < 0.35..0.46; deep open center channel & pool confluence stay dark open water, VR-P0-04)
    frost_uv = _vi(mat, _mul(mat, wpos_xy, "", _const(mat, 0.0028, -940, 560), "", -760, 560), "", -660, 560)
    s_frost_d = _tex_param(mat, "BankFrostAlbedo", tex_frost_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-560, y=540)
    MEL.connect_material_expressions(frost_uv, "", s_frost_d, "UVs")
    s_frost_orm = _tex_param(mat, "BankFrostORM", tex_frost_orm, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-560, y=900)
    MEL.connect_material_expressions(frost_uv, "", s_frost_orm, "UVs")

    frost_edge_noise = _mul(mat, _sub(mat, s_frost_d, "A", _const(mat, 0.35, -340, 640), "", -220, 640), "", _const(mat, 0.28, -220, 700), "", -100, 640)
    bank_zone_raw = _add(mat, _sub(mat, _const(mat, 0.46, -340, 560), "", shore_metric, "", -200, 560), "", frost_edge_noise, "", 40, 600)
    bank_zone = _sat(mat, _mul(mat, bank_zone_raw, "", _const(mat, 6.5, 60, 660), "", 180, 600), "", 300, 600)
    frost_sat = _sat(mat, mpc_frost, "", 160, 760)
    frost_mask = _sat(mat, _mul(mat, bank_zone, "", _sat(mat, _mul(mat, mpc_frost, "", _const(mat, 1.45, 180, 700), "", 300, 680), "", 400, 680), "", 500, 620), "", 620, 620)

    # Clear reflective jade-blue mountain water in Day + subtle organic silver rain ripple crests
    # + Mesh Distance Field shoreline/boulder contact foam (suppressed under Winter ice frost)
    day_water_base = _const3(mat, 0.016, 0.064, 0.070, 420, -480)
    winter_open_base = _const3(mat, 0.004, 0.014, 0.024, 420, -400)
    open_water_base_raw = _lerp(mat, day_water_base, "", winter_open_base, "", frost_sat, "", 600, -440)
    open_water_base_rain = _add(
        mat,
        open_water_base_raw,
        "",
        _mul(mat, _const3(mat, 0.07, 0.10, 0.13, 600, -340), "", _mul(mat, rip_crest, "", _one_minus(mat, frost_mask, "", 740, 340), "", 840, 300), "", 740, -320),
        "",
        780,
        -420,
    )

    # Shoreline & rock-contact foam collar using Mesh Distance Fields (when enabled) + shallow depth rim
    foam_mask = None
    if hasattr(unreal, "MaterialExpressionDistanceToNearestSurface"):
        try:
            df_node = _node(mat, unreal.MaterialExpressionDistanceToNearestSurface, -560, 1080)
            df_band = _one_minus(mat, _sat(mat, _mul(mat, df_node, "", _const(mat, 1.0 / 68.0, -400, 1120), "", -280, 1080), "", -160, 1080), "", -40, 1080)
            shallow_rim = _one_minus(mat, _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 38.0, -400, 1200), "", -260, 1180), "", -120, 1180), "", -20, 1180)
            foam_prox = _node(mat, unreal.MaterialExpressionMax, 120, 1120)
            MEL.connect_material_expressions(df_band, "", foam_prox, "A")
            MEL.connect_material_expressions(_mul(mat, shallow_rim, "", _const(mat, 0.55, 0, 1220), "", 40, 1200), "", foam_prox, "B")
            foam_noise = _sat(mat, _mul(mat, _sub(mat, s_rain_noise, "B", _const(mat, 0.34, 140, 1220), "", 240, 1180), "", _const(mat, 2.8, 240, 1240), "", 340, 1180), "", 440, 1180)
            foam_mask = _sat(
                mat,
                _mul(
                    mat,
                    _mul(mat, foam_prox, "", foam_noise, "", 540, 1120),
                    "",
                    _mul(mat, foam_strength, "", _one_minus(mat, frost_mask, "", 540, 1200), "", 640, 1160),
                    "",
                    740,
                    1120,
                ),
                "",
                840,
                1120,
            )
        except Exception as exc:  # noqa: BLE001
            unreal.log_warning(f"[WWM] Distance-field foam hookup skipped on M_MurimWater: {exc}")

    open_water_base = (
        _lerp(mat, open_water_base_rain, "", _const3(mat, 0.78, 0.84, 0.86, 780, -520), "", foam_mask, "", 860, -440)
        if foam_mask is not None
        else open_water_base_rain
    )
    frost_ice_tint = _lerp(mat, _const3(mat, 0.86, 0.91, 0.98, 420, -240), "", _const3(mat, 0.94, 0.97, 1.00, 420, -170), "", s_frost_d, "A", 560, -220)
    frost_tex_mod = _lerp(mat, _const3(mat, 0.88, 0.91, 0.96, 420, -90), "", s_frost_d, "RGB", _const(mat, 0.35, 420, -20), "", 560, -80)
    frost_bright = _mul(mat, frost_ice_tint, "", frost_tex_mod, "", 700, -180)

    final_base = _lerp(mat, open_water_base, "", frost_bright, "", frost_mask, "", 920, -380)
    water_rough_raw = _lerp(mat, _const(mat, 0.032, 560, 440), "", _const(mat, 0.11, 560, 490), "", _one_minus(mat, shore_t, "", 420, 480), "", 680, 460)
    water_rough = _lerp(mat, water_rough_raw, "", _const(mat, 0.42, 680, 520), "", foam_mask, "", 780, 460) if foam_mask is not None else water_rough_raw
    final_rough = _lerp(mat, water_rough, "", s_frost_orm, "G", frost_mask, "", 880, 460)
    # Soften shoreline reflection & wave amplitude along shallow Day edges and Winter bank frost;
    # perturb flat World-Up (0,0,1) directly in World Space for 100% seamless Stream <-> Pool confluence
    # (eliminates even subtle 1px specular creases from tucked outer skirt ring vertex normals!)
    shore_spec = _lerp(mat, _const(mat, 0.16, 560, 540), "", _const(mat, 0.56, 560, 590), "", shore_t, "", 700, 560)
    final_spec = _lerp(mat, shore_spec, "", _const(mat, 0.42, 700, 620), "", frost_mask, "", 880, 560)
    shore_wave_amp = _lerp(mat, _const(mat, 0.20, 960, -40), "", _const(mat, 1.0, 960, 20), "", shore_t, "", 1060, -20)
    frost_wave_damp = _one_minus(mat, _mul(mat, frost_mask, "", _const(mat, 0.80, 960, 100), "", 1060, 100), "", 1160, 80)
    wave_amp = _mul(mat, shore_wave_amp, "", frost_wave_damp, "", 1240, 20)
    wave_pert_xy = _mul(mat, combined_wave_xy, "", wave_amp, "", 1180, -120)
    final_norm = _norm(mat, _append(mat, wave_pert_xy, "", _const(mat, 1.0, 1180, -40), "", 1280, -100), "", 1440, -120)

    # SingleLayerWater Material Output:
    # - Shallow Day edge (depth < 95 cm): low absorption reveals warm submerged river cobbles (ART-001 Option C)
    # - Deep channel/pool: rich mountain emerald-jade translucency
    # - Winter: deep dark open water + 100% opaque crisp icy-white frosted shoreline banks
    slw_out = _node(mat, unreal.MaterialExpressionSingleLayerWaterMaterialOutput, 1240, 740)
    shallow_depth_t = _sat(mat, _mul(mat, water_depth_cm, "", _const(mat, 1.0 / 95.0, 340, 860), "", 460, 860), "", 560, 860)
    shallow_absorb = _const3(mat, 0.34, 0.20, 0.16, 460, 960)
    day_absorb_soft = _lerp(mat, shallow_absorb, "", water_absorb, "RGB", shallow_depth_t, "", 720, 860)
    day_scatter_soft = _mul(mat, water_scatter, "RGB", _lerp(mat, _const(mat, 0.18, 460, 740), "", _const(mat, 1.0, 460, 800), "", shallow_depth_t, "", 600, 740), "", 720, 740)
    winter_absorb = _lerp(mat, day_absorb_soft, "", _const3(mat, 2.8, 2.2, 2.0, 720, 960), "", frost_sat, "", 880, 880)
    winter_scatter = _lerp(mat, day_scatter_soft, "", _const3(mat, 0.008, 0.025, 0.036, 720, 800), "", frost_sat, "", 880, 740)

    # Subtle warm wet-cobble edge darkening along shallow shoreline rim
    wet_pebble_behind = _lerp(mat, _const3(mat, 0.62, 0.56, 0.48, 720, 1180), "", _const3(mat, 1.0, 1.0, 1.0, 720, 1260), "", shore_t, "", 900, 1200)
    behind_scale_s = _mul(
        mat,
        _one_minus(mat, frost_mask, "", 760, 640),
        "",
        _lerp(mat, _const(mat, 1.0, 760, 1080), "", _const(mat, 0.24, 760, 1140), "", frost_sat, "", 900, 1080),
        "",
        1020,
        980,
    )
    behind_scale = _mul(mat, wet_pebble_behind, "", behind_scale_s, "", 1120, 1040)

    MEL.connect_material_expressions(winter_scatter, "", slw_out, "ScatteringCoefficients")
    MEL.connect_material_expressions(winter_absorb, "", slw_out, "AbsorptionCoefficients")
    MEL.connect_material_expressions(_const(mat, 0.25, 1000, 860), "", slw_out, "PhaseG")
    MEL.connect_material_expressions(behind_scale, "", slw_out, "ColorScaleBehindWater")

    MEL.connect_material_property(final_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(final_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(final_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1100, 320), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimWater")
    _log_material_stats(mat, "/Game/Core/M_MurimWater", max_ps=200, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 5. M_MurimFoliage (ART-003..006 — Luminance-Preserving Linear Grading + Blossom Isolation)
# ---------------------------------------------------------------------------

def build_m_murim_foliage(mpc: unreal.MaterialParameterCollection, mf_weather: unreal.MaterialFunction) -> unreal.Material:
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

    # Part 2 Contract Parameters (+ VR-P0-05 shading, warm blossom, groundcover & winter snow dusting controls)
    p_evergreen = _scalar_param(mat, "bEvergreen", 0.0, -1350, -760)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.0, -1350, 700)
    p_bark_tile = _scalar_param(mat, "BarkUVTile", 3.0, -1350, -560)
    p_bare_scale = _scalar_param(mat, "BarenessResponse", 1.0, -1350, 340)
    p_base_ao_min = _scalar_param(mat, "GroundcoverBaseAOMin", 0.72, -1350, -440)
    p_force_blossom = _scalar_param(mat, "bForceBlossomPreview", 0.0, -1350, -320)
    p_foliage_spec = _scalar_param(mat, "FoliageSpecular", 0.10, 1140, 100)
    p_rough_min = _scalar_param(mat, "RoughnessMin", 0.72, 340, 260)
    p_rough_max = _scalar_param(mat, "RoughnessMax", 0.86, 340, 340)
    p_sss_str = _scalar_param(mat, "SubsurfaceStrength", 0.12, 1180, 220)
    p_snow_scale = _scalar_param(mat, "SnowCoverScale", 0.55, 1020, 440)
    p_snow_bias = _scalar_param(mat, "SnowSlopeBias", -0.04, -1350, 560)
    p_blossom_tint = _vector_param(mat, "BlossomTint", (1.26, 0.80, 0.74, 1.0), 120, -480)
    p_albedo_tint = _vector_param(mat, "FoliageAlbedoTint", (1.0, 1.0, 1.0, 1.0), 120, -640)

    # Custom Primitive Data (CPD[0..2])
    cpd_phase = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1350, -660)
    cpd_phase.set_editor_property("data_index", 0)
    MEL.connect_material_expressions(_const(mat, 0.5, -1500, -660), "", cpd_phase, "DefaultValue")

    cpd_blossom = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1350, -220)
    cpd_blossom.set_editor_property("data_index", 1)
    MEL.connect_material_expressions(_const(mat, 0.0, -1500, -220), "", cpd_blossom, "DefaultValue")

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1350, 480)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, -1500, 480), "", cpd_snow_bias, "DefaultValue")

    # Vertex Color WindWeights (R=sway, G=branch phase, B=0 bark/culm / 1 leaf, A=vertical AO)
    # Route per-vertex / per-instance scalars & colors through VertexInterpolator to keep PS <= 220 instructions!
    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1350, 0)
    is_leaf_vs = _sat(
        mat,
        _mul(mat, _sub(mat, vcol, "B", _const(mat, 0.45, -1160, 80), "", -1020, 40), "", _const(mat, 10.0, -1020, 120), "", -880, 40),
        "",
        -740,
        40,
    )
    is_leaf = _vi(mat, is_leaf_vs, "", -620, 40)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1350, -120)
    bark_uv = _vi(mat, _mul(mat, uv0, "", p_bark_tile, "", -1080, -520), "", -960, -520)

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

    # MPC reads
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -960, -960)
    mpc_blossom = _mpc_param(mat, mpc, "SpringBlossomWeight", -960, -240)
    mpc_bare = _mpc_param(mat, mpc, "DeciduousBareness", -960, 740)
    mpc_wind_str = _mpc_param(mat, mpc, "WindStrength", -1140, 900)
    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1140, 1000)
    mpc_wind_dir = _mpc_param(mat, mpc, "WindDirection", -1140, 1120)

    # 1. Luminance-preserving linear grading via MPC.SeasonalFoliageTint modulated by CPD[0] [0.85..1.15]
    #    ZERO lum * 4.2 + 0.24 washout, ZERO albedo overwrite!
    not_evergreen = _one_minus(mat, p_evergreen, "", -1120, -760)
    mpc_tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-760, y=-960)
    mpc_tint_r = _mask(mat, mpc_tint, "", r=True, x=-760, y=-1060)

    inst_var = _lerp(mat, _const(mat, 0.85, -960, -720), "", _const(mat, 1.15, -960, -640), "", cpd_phase, "", -760, -680)
    tint_varied = _mul(mat, mpc_tint_rgb, "", inst_var, "", -560, -860)

    # Organic Autumn vermilion-to-gold variation across neighboring deciduous trees via CPD[0]
    autumn_amt = _mul(
        mat,
        _sat(mat, _mul(mat, _sub(mat, mpc_tint_r, "", _const(mat, 1.20, -620, -1080), "", -500, -1080), "", _const(mat, 2.5, -500, -1020), "", -380, -1060), "", -260, -1060),
        "",
        not_evergreen,
        "",
        -120,
        -1040,
    )
    autumn_r = _lerp(mat, _const(mat, 1.32, -620, -1240), "", _const(mat, 1.12, -620, -1180), "", cpd_phase, "", -440, -1210)
    autumn_g = _lerp(mat, _const(mat, 0.42, -620, -1130), "", _const(mat, 1.48, -620, -1070), "", cpd_phase, "", -440, -1100)
    autumn_rg = _append(mat, autumn_r, "", autumn_g, "", -280, -1160)
    autumn_mult = _append(mat, autumn_rg, "", _const(mat, 0.60, -280, -1090), "", -140, -1140)
    autumn_graded_tint = _mul(mat, mpc_tint_rgb, "", autumn_mult, "", 0, -1100)

    decid_tint = _lerp(mat, tint_varied, "", autumn_graded_tint, "", autumn_amt, "", 160, -920)
    # Evergreen preservation: bEvergreen=1.0 -> Lerp(1.0, SeasonalFoliageTint, 0.12)
    evergreen_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -320, -780), "", mpc_tint_rgb, "", _const(mat, 0.12, -320, -700), "", -120, -760)
    effective_tint_raw_vs = _lerp(mat, decid_tint, "", evergreen_tint, "", p_evergreen, "", 280, -820)
    effective_tint_vs = _mul(mat, effective_tint_raw_vs, "", p_albedo_tint, "RGB", 380, -740)

    # 2. Blossom Card Isolation (SM_Tree_Deciduous_03, CPD[1] = 1.0):
    #    IsBlossomCard = step(0.50, UV0.x) * step(0.50, UV0.y) * saturate(CPD[1])
    #    Every leaf/blossom card maps strictly to one atlas quadrant -> exact in Vertex Shader!
    uv_x = _mask(mat, uv0, "", r=True, x=-1060, y=-180)
    uv_y = _mask(mat, uv0, "", g=True, x=-1060, y=-80)
    step_u = _sat(mat, _mul(mat, _sub(mat, uv_x, "", _const(mat, 0.50, -900, -160), "", -820, -200), "", _const(mat, 1000.0, -820, -130), "", -700, -200), "", -600, -200)
    step_v = _sat(mat, _mul(mat, _sub(mat, uv_y, "", _const(mat, 0.50, -900, -20), "", -820, -40), "", _const(mat, 1000.0, -820, 30), "", -700, -40), "", -600, -40)
    br_quad = _mul(mat, step_u, "", step_v, "", -500, -140)
    blossom_inst_vs = _sat(mat, _add(mat, cpd_blossom, "", p_force_blossom, "", -1040, -280), "", -880, -280)
    is_blossom_card_vs = _mul(mat, br_quad, "", blossom_inst_vs, "", -340, -220)

    # 3. Single-slot Bark vs Leaf selection + Groundcover Base AO (0.42..1.0 on groundcover)
    #    Blossom cards use warm rosy peach-pink BlossomTint (1.26, 0.80, 0.74) eliminating lavender-purple shift!
    #    Algebraically fold (1-is_leaf)*ao and final_leaf_tint*is_leaf*ao in VS so PS stays <= 220 instr.
    final_leaf_tint_vs = _lerp(mat, effective_tint_vs, "", p_blossom_tint, "RGB", is_blossom_card_vs, "", 480, -560)
    ao_factor_vs = _lerp(mat, p_base_ao_min, "", _const(mat, 1.0, 680, -240), "", vcol, "A", 820, -260)
    bark_mult_vi = _vi(mat, _mul(mat, _one_minus(mat, is_leaf_vs, "", 560, -420), "", ao_factor_vs, "", 700, -420), "", 820, -420)
    leaf_mult_vi = _vi(mat, _mul(mat, final_leaf_tint_vs, "", _mul(mat, is_leaf_vs, "", ao_factor_vs, "", 620, -520), "", 740, -560), "", 860, -560)
    base_ao = _add(
        mat,
        _mul(mat, sb_d, "RGB", bark_mult_vi, "", 960, -440),
        "",
        _mul(mat, sl_d, "RGB", leaf_mult_vi, "", 960, -560),
        "",
        1060,
        -480,
    )

    norm_sel = _lerp(mat, sb_n, "RGB", sl_n, "RGB", is_leaf, "", 560, 40)
    # Fold [RoughnessMin, RoughnessMax] remapping into VertexInterpolators so PS stays strictly <= 220 instr.!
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

    # 4. Shared Weather Surface (Rain wetness clamped >= 0.56 rough on foliage + Winter SnowCoverScale cap)
    #    StaticMesh/ISM host safely interpolates WorldPosition.XY * 0.00048 and CPD[2] + SnowSlopeBias via VS.
    fol_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, 760, 340)
    fol_wpos_xy = _mask(mat, fol_wpos, "", r=True, g=True, x=900, y=340)
    fol_weather_uv = _vi(mat, _mul(mat, fol_wpos_xy, "", _const(mat, 0.00048, 900, 420), "", 1020, 340), "", 1100, 340)
    cpd_snow_bias_vi = _vi(mat, _add(mat, cpd_snow_bias, "", p_snow_bias, "", -1220, 500), "", -1080, 500)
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
        x=1220,
        y=-120,
    )

    # 5. OpacityMask: Blossom cards mask cleanly via SpringBlossomWeight outside Spring; DeciduousBareness masks leaves in Winter
    #    Exact fold: lerp(1.0, sl_d.A * blossom_opac_mult - bare_drop, is_leaf)
    #              = sl_d.A * (is_leaf * blossom_opac_mult) + (1.0 - is_leaf * (1.0 + bare_drop))
    blossom_opac_mult_vs = _lerp(mat, _const(mat, 1.0, -120, 620), "", _sat(mat, mpc_blossom, "", -260, 680), "", is_blossom_card_vs, "", 60, 640)
    bare_drop_vs = _mul(mat, _mul(mat, _mul(mat, mpc_bare, "", not_evergreen, "", -420, 760), "", p_bare_scale, "", -240, 760), "", _const(mat, 1.05, -80, 820), "", 80, 760)
    opac_scale_vi = _vi(mat, _mul(mat, is_leaf_vs, "", blossom_opac_mult_vs, "", 200, 640), "", 340, 640)
    opac_bias_vi = _vi(
        mat,
        _sub(mat, _const(mat, 1.0, 120, 720), "", _mul(mat, is_leaf_vs, "", _add(mat, _const(mat, 1.0, 80, 800), "", bare_drop_vs, "", 200, 760), "", 300, 760), "", 420, 740),
        "",
        520,
        740,
    )
    opacity_mask = _add(mat, _mul(mat, sl_d, "A", opac_scale_vi, "", 520, 640), "", opac_bias_vi, "", 660, 660)

    # 6. Wind WorldPositionOffset (frozen on Pause via MPC.WindTime; 1.6x on Bamboo)
    #    Combines per-branch sway with a world-space traveling wind-gust wave sweeping across meadows & groves!
    wind_dir_xy = _mask(mat, mpc_wind_dir, "", r=True, g=True, x=-760, y=1120)
    gust_dot = _node(mat, unreal.MaterialExpressionDotProduct, -580, 1220)
    MEL.connect_material_expressions(fol_wpos_xy, "", gust_dot, "A")
    MEL.connect_material_expressions(wind_dir_xy, "", gust_dot, "B")
    gust_phase = _sub(
        mat,
        _mul(mat, gust_dot, "", _const(mat, 0.00035, -460, 1240), "", -360, 1220),
        "",
        _mul(mat, mpc_wind_time, "", _const(mat, 0.28, -460, 1300), "", -360, 1290),
        "",
        -240,
        1240,
    )
    gust_sine = _node(mat, unreal.MaterialExpressionSine, -120, 1240)
    MEL.connect_material_expressions(gust_phase, "", gust_sine, "")
    gust_envelope = _add(mat, _const(mat, 0.82, 0, 1200), "", _mul(mat, gust_sine, "", _const(mat, 0.42, 0, 1270), "", 100, 1240), "", 200, 1220)

    phase_sum = _add(
        mat,
        _mul(mat, mpc_wind_time, "", _const(mat, 2.2, -920, 1020), "", -760, 980),
        "",
        _add(
            mat,
            _mul(mat, vcol, "G", _const(mat, 6.283, -920, 860), "", -760, 860),
            "",
            _mul(mat, cpd_phase, "", _const(mat, 6.283, -920, 780), "", -760, 780),
            "",
            -600,
            820,
        ),
        "",
        -440,
        920,
    )
    sine_wave = _node(mat, unreal.MaterialExpressionSine, -280, 920)
    MEL.connect_material_expressions(phase_sum, "", sine_wave, "")
    sway_raw = _mul(
        mat,
        _mul(mat, _mul(mat, sine_wave, "", mpc_wind_str, "", -100, 920), "", vcol, "R", 60, 920),
        "",
        _mul(mat, p_wind_amp, "", _const(mat, 24.0, 60, 1020), "", 200, 1000),
        "",
        340,
        940,
    )
    sway_scalar = _mul(mat, sway_raw, "", gust_envelope, "", 440, 980)
    wind_dir_xyz = _append(mat, wind_dir_xy, "", _const(mat, 0.08, -760, 1200), "", -540, 1140)
    wpo = _mul(mat, wind_dir_xyz, "", sway_scalar, "", 540, 1020)

    # 7. Restrained SubsurfaceColor (<= OutBaseColor * 0.14) & clamped Specular (<= 0.14) eliminating white canopy washout
    sss_scale = _vi(mat, _mul(mat, is_leaf_vs, "", p_sss_str, "", 1340, 160), "", 1420, 160)
    sss = _mul(mat, wf, "OutBaseColor", sss_scale, "", 1540, 60)

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(p_foliage_spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(_const(mat, 0.0, 1380, -40), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(opacity_mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimFoliage")
    _log_material_stats(mat, "/Game/Core/M_MurimFoliage", max_ps=220, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 6. M_MurimRock (ART-007 — World-Space Triplanar + Upward Crevice Moss + Weather)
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

    tri_scale = _scalar_param(mat, "TriplanarScale", 0.0020, -1450, -320)
    moss_amt = _scalar_param(mat, "MossAmount", 0.40, -1450, 740)
    tint = _vector_param(mat, "RockTint", (1.0, 1.0, 1.0, 1.0), -400, -560)

    # World-space triplanar coordinates & blend weights: pow(abs(VertexNormalWS), 6.0)
    # Evaluate LWC WorldPosition * TriplanarScale and triplanar weights in Vertex Shader via VertexInterpolator
    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1450, -160)
    wpos_s = _vi(mat, _mul(mat, wpos, "", tri_scale, "", -1280, -160), "", -1160, -160)
    uv_xy = _mask(mat, wpos_s, "", r=True, g=True, x=-1020, y=-260)
    uv_xz = _mask(mat, wpos_s, "", r=True, b=True, x=-1020, y=-140)
    uv_yz = _mask(mat, wpos_s, "", g=True, b=True, x=-1020, y=-20)

    vnorm = _node(mat, unreal.MaterialExpressionVertexNormalWS, -1450, 260)
    n_abs = _abs(mat, vnorm, "", -1260, 260)
    # Exact pow(abs(VertexNormalWS), 6.0) without transcendental pow(), interpolated from Vertex Shader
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

    def _sample_obj(tex_obj, uv_node, sampler_type, x: int, y: int):
        s = _tex_sample(mat, None, sampler_type, clamp=False, x=x, y=y)
        MEL.connect_material_expressions(tex_obj, "", s, "Tex")
        MEL.connect_material_expressions(uv_node, "", s, "UVs")
        return s

    # Triplanar Albedo (YZ for X-facing, XZ for Y-facing, XY for Z-facing)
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

    # Triplanar World-Space Normal -> Transform World-to-Tangent for MF_MurimWeatherSurface
    sn_x = _sample_obj(to_n, uv_yz, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 440)
    sn_y = _sample_obj(to_n, uv_xz, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 580)
    sn_z = _sample_obj(to_n, uv_xy, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -740, 720)

    # Whiteout-style triplanar world normal: base signed triplanar axis sw_ws + weighted XY perturbations
    # (avoids 3 redundant BC5 Z-channel sqrt reconstructions in PS while preserving crisp stratified rock relief, <= 220 instr.)
    sgn_raw = _node(mat, unreal.MaterialExpressionSign, -860, 560)
    MEL.connect_material_expressions(vnorm, "", sgn_raw, "")
    sw_ws = _vi(mat, _mul(mat, w_norm_vs, "", sgn_raw, "", -780, 560), "", -680, 560)

    sn_x_xy = _mul(mat, _mask(mat, sn_x, "RGB", r=True, g=True, x=-460, y=440), "", wx, "", -320, 440)
    sn_y_xy = _mul(mat, _mask(mat, sn_y, "RGB", r=True, g=True, x=-460, y=580), "", wy, "", -320, 580)
    sn_z_xy = _mul(mat, _mask(mat, sn_z, "RGB", r=True, g=True, x=-460, y=720), "", wz, "", -320, 720)

    pert_x = _add(mat, _mask(mat, sn_y_xy, "", r=True, x=-180, y=540), "", _mask(mat, sn_z_xy, "", r=True, x=-180, y=680), "", -40, 520)
    pert_y = _add(mat, _mask(mat, sn_x_xy, "", r=True, x=-180, y=420), "", _mask(mat, sn_z_xy, "", g=True, x=-180, y=760), "", -40, 600)
    pert_z = _add(mat, _mask(mat, sn_x_xy, "", g=True, x=-180, y=480), "", _mask(mat, sn_y_xy, "", g=True, x=-180, y=620), "", -40, 680)

    n_ws_pert = _append(mat, _append(mat, pert_x, "", pert_y, "", 100, 560), "", pert_z, "", 220, 600)
    n_ws_blend = _add(mat, sw_ws, "", n_ws_pert, "", 360, 560)
    n_ts = _node(mat, unreal.MaterialExpressionTransform, 520, 560)
    n_ts.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    n_ts.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    MEL.connect_material_expressions(n_ws_blend, "", n_ts, "")

    # Lean single-tap sandstone ORM on dominant XZ strata plane (top ledges get moss/snow roughness cleanly)
    so_side = _sample_obj(to_o, uv_xz, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -740, 1020)
    rock_ao = _mask(mat, so_side, "RGB", r=True, x=60, y=980)
    rock_rough = _mask(mat, so_side, "RGB", g=True, x=60, y=1060)

    # Organic noise/crevice-modulated muted earthy olive-moss (#3B4D2D -> linear 0.052, 0.088, 0.030; max <= 0.42, VR-P0-06)
    # Lean PS graph keeps M_MurimRock strictly <= 220 BasePass instructions & <= 12 samplers!
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -400, 840)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -400, -760)
    vn_z = _mask(mat, vnorm, "", b=True, x=-940, y=740)
    moss_slope_vs = _sat(mat, _mul(mat, _sub(mat, vn_z, "", _const(mat, 0.62, -220, 740), "", -100, 740), "", _const(mat, 3.8, -100, 800), "", 40, 740), "", 160, 740)
    snow_clear_vs = _one_minus(mat, _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 1.6, -220, 840), "", -80, 840), "", 40, 840), "", 160, 840)
    moss_cap_vi = _vi(mat, _mul(mat, _mul(mat, moss_slope_vs, "", moss_amt, "", 320, 740), "", snow_clear_vs, "", 460, 760), "", 560, 760)

    # Macro noise patch breakup (~4.5 m scale via SharedWrap T_Weather_SnowBreakup.R — 0 extra sampler states!)
    rock_wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1260, y=40)
    rock_moss_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.0022, -1260, 180), "", -1120, 160), "", -1000, 160)
    snow_break_tex = _load_tex("/Game/Environment/Assets/Weather/T_Weather_SnowBreakup")
    s_moss_noise = _tex_sample(mat, snow_break_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-740, y=1180)
    MEL.connect_material_expressions(rock_moss_uv, "", s_moss_noise, "UVs")

    moss_patch = _sat(
        mat,
        _mul(mat, _sub(mat, s_moss_noise, "R", _const(mat, 0.36, -140, 1240), "", -20, 1180), "", _const(mat, 2.6, -20, 1260), "", 100, 1180),
        "",
        220,
        1180,
    )
    moss_blend = _mul(mat, moss_cap_vi, "", moss_patch, "", 580, 1140)

    moss_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -180, -780), "", _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-220, y=-700), "", _const(mat, 0.22, -180, -640), "", 20, -740)
    # Muted earthy olive-moss (#3B4D2D family) shaded by sandstone crevice AO
    moss_col_vi = _vi(mat, _mul(mat, _const3(mat, 0.052, 0.088, 0.030, 40, -660), "", moss_tint, "", 220, -680), "", 340, -680)
    moss_shaded = _mul(mat, moss_col_vi, "", rock_ao, "", 560, -660)

    rock_tinted = _mul(mat, albedo_tri, "", tint, "RGB", 340, -500)
    base_moss = _lerp(mat, rock_tinted, "", moss_shaded, "", moss_blend, "", 740, -520)
    rough_moss = _lerp(mat, rock_rough, "", _const(mat, 0.88, 520, 1040), "", moss_blend, "", 700, 1000)

    # Seamless RVT terrain-contact blending (0..65 cm skirt above Landscape melts rock bases into meadow/soil)
    rvt_blend_amt = _scalar_param(mat, "RVTBlendAmount", 0.85, 520, -320)
    if (
        rvt_surface is not None
        and rvt_height is not None
        and hasattr(unreal, "MaterialExpressionRuntimeVirtualTextureSample")
    ):
        try:
            s_rvt_surf = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 480, -240)
            s_rvt_surf.set_editor_property("virtual_texture", rvt_surface)
            s_rvt_h = _node(mat, unreal.MaterialExpressionRuntimeVirtualTextureSample, 480, -40)
            s_rvt_h.set_editor_property("virtual_texture", rvt_height)
            wpos_z_rock = _mask(mat, wpos, "", b=True, x=480, y=120)
            h_above = _sub(mat, wpos_z_rock, "", s_rvt_h, "WorldHeight", 620, 40)
            skirt_raw = _one_minus(mat, _sat(mat, _mul(mat, h_above, "", _const(mat, 1.0 / 68.0, 620, 120), "", 720, 60), "", 800, 60), "", 880, 60)
            skirt_w = _sat(mat, _mul(mat, _mul(mat, skirt_raw, "", rvt_blend_amt, "", 780, -140), "", _add(mat, _const(mat, 0.55, 680, -180), "", _mul(mat, s_moss_noise, "R", _const(mat, 0.45, 680, -120), "", 740, -140), "", 820, -160), "", 900, -140), "", 960, -140)
            base_moss = _lerp(mat, base_moss, "", s_rvt_surf, "BaseColor", skirt_w, "", 820, -480)
            rough_moss = _lerp(mat, rough_moss, "", s_rvt_surf, "Roughness", skirt_w, "", 800, 980)
        except Exception as exc:  # noqa: BLE001
            unreal.log_warning(f"[WWM] RVT terrain-contact blend skipped on M_MurimRock: {exc}")

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, 540, 420)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, 400, 420), "", cpd_snow_bias, "DefaultValue")
    cpd_snow_bias_vi = _vi(mat, cpd_snow_bias, "", 700, 420)

    # StaticMesh/ISM host safely interpolates world-space snow UV (20.83m scale) and CPD[2] in VS
    rock_weather_uv = _vi(mat, _mul(mat, rock_wpos_xy, "", _const(mat, 0.00048, -1260, 120), "", -1120, 60), "", -1000, 60)

    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_moss,
        "",
        rough_moss,
        "",
        n_ts,
        "",
        bias_node=cpd_snow_bias_vi,
        macro_uv_node=rock_weather_uv,
        x=880,
        y=40,
    )
    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(rock_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(_const(mat, 0.0, 880, 320), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimRock")
    _log_material_stats(mat, "/Game/Core/M_MurimRock", max_ps=245, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 7. M_MurimSkyCloud (ART-008 — Crisp Sculpted Mountain Cumulus Silhouettes)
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

    # WorldPosition is in UE5 cm: 0.00000065 -> ~15.4 km macro tile (~2.8-3.8 km horizontal cumulus banks)
    # paired with 3D Z-sheared detail erosion + altitude dome taper inside the 2.8 km cloud slab,
    # producing genuine ~3:1 horizontal sculptural mountain cumulus puffs with ZERO vertical curtains!
    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1000, -340)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-820, y=-340)
    wpos_z = _mask(mat, wpos, "", b=True, x=-820, y=-420)
    cloud_uv_base = _mul(mat, wpos_xy, "", _const(mat, 0.00000065, -820, -260), "", -640, -300)

    # Gentle 3D altitude shear breaks vertical column extrusion completely across Z (0 extra samplers!)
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

    # Vertical cumulus altitude profile via exact NormAltitudeInLayer output pin (0=bottom, 1=top):
    # - Rounded dome taper: erodes cloud radius smoothly with altitude (+0.22 * NormAlt) so puffs narrow
    #   into natural horizontal cumulus domes/turrets instead of straight-walled vertical columns!
    # - Clear-day (0.15) caps gently at ~0.58 layer height (~1.4 km tall x ~3.2 km wide), Overcast (1.0) fills to 0.92.
    alt_node = _node(mat, unreal.MaterialExpressionCloudSampleAttribute, 220, 260)
    bottom_ramp = _sat(mat, _mul(mat, alt_node, "NormAltitudeInLayer", _const(mat, 7.0, 420, 300), "", 540, 240), "", 660, 240)
    top_cap = _add(mat, _const(mat, 0.54, 240, 400), "", _mul(mat, mpc_cov, "", _const(mat, 0.38, 240, 460), "", 380, 440), "", 500, 420)
    top_ramp = _sat(mat, _mul(mat, _sub(mat, top_cap, "", alt_node, "NormAltitudeInLayer", 620, 380), "", _const(mat, 4.0, 620, 460), "", 740, 380), "", 840, 380)
    vert_profile = _mul(mat, bottom_ramp, "", top_ramp, "", 940, 300)

    # Crisp cumulus erosion + altitude dome taper calibrated against T_Sky_CloudNoise histogram:
    # - Clear (CloudCoverage=0.15): base threshold=0.585 (+ alt dome taper) -> sculpted sunlit white cumulus puffs
    #   with crisp blue sky corridors between them!
    # - Overcast/Rain/Snow (CloudCoverage=1.00): base threshold=0.125 -> rich dense overcast deck!
    eroded_raw = _sub(mat, s_macro, "R", _mul(mat, _one_minus(mat, s_detail, "G", 240, 40), "", _const(mat, 0.28, 240, 110), "", 360, 40), "", 460, -140)
    dome_taper = _mul(mat, alt_node, "NormAltitudeInLayer", _const(mat, 0.22, 360, 180), "", 480, 140)
    eroded = _sub(mat, eroded_raw, "", dome_taper, "", 560, -100)
    threshold = _sub(mat, _const(mat, 0.665, -100, 180), "", _mul(mat, mpc_cov, "", _const(mat, 0.54, -100, 240), "", 60, 200), "", 240, 180)
    raw_density = _sat(mat, _mul(mat, _sub(mat, eroded, "", threshold, "", 660, -80), "", _const(mat, 5.2, 660, 20), "", 780, -60), "", 880, -60)

    density = _mul(mat, raw_density, "", vert_profile, "", 1040, 40)
    extinction = _mul(mat, density, "", _const(mat, 0.048, 1040, 140), "", 1180, 60)

    # Crisp high-altitude sunlit cloud albedo (bright warm-white sunlit tops, soft cool-blue shadow base)
    albedo = _lerp(mat, _const3(mat, 0.90, 0.93, 0.98, 880, -320), "", _const3(mat, 1.00, 0.99, 0.97, 880, -220), "", alt_node, "NormAltitudeInLayer", 1080, -260)
    MEL.connect_material_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(extinction, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    # Lightweight 1-octave multi-scattering for crisp bright sunlit mountain cumulus volume with minimal GPU cost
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


# ---------------------------------------------------------------------------
# 8. Native Niagara Particle Sprite & Rain Splash-Ripple Materials (ART-009)
# ---------------------------------------------------------------------------

MI_VFX_MIST_CONFIG: Dict[str, object] = {
    "tex": "/Game/VFX/T_VFX_MistWisp_D",
    "tint": (0.87, 0.92, 0.98, 1.0),
    "opac": 0.11,
    "alpha_boost": 1.15,
    "boost": 1.02,
    "dfade": 900.0,
    "gate": "UseMistMPC",
    "rand_2x2": 0.0,
    "size_scale": 3.80,
    "size_var": 0.90,
    "vspread": 420.0,
    "hspread": 9600.0,
}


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
    for gname in ("UseMistMPC", "UseRainMPC", "UseSnowMPC", "UseAutumnMPC", "UsePetalMPC", "UseWindMPC", "UseFireflyMPC"):
        MEL.set_material_instance_scalar_parameter_value(mi, gname, 1.0 if gname == cfg["gate"] else 0.0)


def build_vfx_materials(mpc: unreal.MaterialParameterCollection) -> Dict[str, unreal.MaterialInstanceConstant]:
    # 8a. Clean native Niagara sprite master material (ZERO WPO scatter hack!)
    mat = _load_or_create("/Game/VFX", "M_VFX_ParticleSprite", unreal.Material, unreal.MaterialFactoryNew())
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
    p_size_scale = _scalar_param(mat, "SpriteSizeScale", 1.0, -1100, 1280)
    p_size_var = _scalar_param(mat, "SpriteSizeVar", 0.0, -1100, 1360)
    p_vspread = _scalar_param(mat, "VerticalSpreadCm", 0.0, -1100, 1460)
    p_hspread = _scalar_param(mat, "HorizontalSpreadCm", 0.0, -1100, 1540)

    # Optional per-particle random 2x2 SubUV quadrant selection (used for NS_AutumnLeaves T_VFX_AutumnLeaf_D)
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -480)
    prand = _node(mat, unreal.MaterialExpressionParticleRandom, -1100, -380)
    uv_half = _mul(mat, uv0, "", _const(mat, 0.5, -940, -480), "", -820, -480)
    q_u = _mul(mat, _step_ge(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 13.7, -940, -380), "", -820, -380), "", -700, -380), "", 0.5, x=-560, y=-380), "", _const(mat, 0.5, -420, -340), "", -320, -380)
    q_v = _mul(mat, _step_ge(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 29.3, -940, -260), "", -820, -260), "", -700, -260), "", 0.5, x=-560, y=-260), "", _const(mat, 0.5, -420, -220), "", -320, -260)
    sub_uv_2x2 = _add(mat, uv_half, "", _append(mat, q_u, "", q_v, "", -180, -320), "", -60, -420)
    # Note: when Niagara SpriteRenderer SubImageSize=(2,2) is active, UV0 is already inside [0..0.5, 0..0.5]
    # for frame 0; adding random (0|0.5, 0|0.5) offset directly selects all 4 leaves cleanly!
    sub_uv_offset = _add(mat, uv0, "", _append(mat, q_u, "", q_v, "", -180, -220), "", -60, -260)
    final_uv = _lerp(mat, uv0, "", _frac(mat, sub_uv_offset, "", 60, -260), "", p_rand_2x2, "", 200, -340)

    s_tex = _tex_param(mat, "SpriteTexture", t_mist, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=-420, y=-220)
    MEL.connect_material_expressions(final_uv, "", s_tex, "UVs")

    pcol = _node(mat, unreal.MaterialExpressionParticleColor, -640, 260)

    # Smooth lifetime fade-in / fade-out envelope via ParticleRelativeTime
    rel_t = _node(mat, unreal.MaterialExpressionParticleRelativeTime, -640, 380)
    fade_in = _sat(mat, _mul(mat, rel_t, "", _const(mat, 5.0, -480, 360), "", -360, 360), "", -240, 360)
    fade_out = _sat(mat, _mul(mat, _one_minus(mat, rel_t, "", -480, 440), "", _const(mat, 4.0, -480, 500), "", -360, 460), "", -240, 460)
    life_fade = _mul(mat, fade_in, "", fade_out, "", -100, 400)

    # Weather / Season / Ambient Life MPC visibility gates
    p_use_mist = _scalar_param(mat, "UseMistMPC", 0.0, -900, 560)
    p_use_rain = _scalar_param(mat, "UseRainMPC", 0.0, -900, 640)
    p_use_snow = _scalar_param(mat, "UseSnowMPC", 0.0, -900, 720)
    p_use_autumn = _scalar_param(mat, "UseAutumnMPC", 0.0, -900, 800)
    p_use_petal = _scalar_param(mat, "UsePetalMPC", 0.0, -900, 1220)
    p_use_wind = _scalar_param(mat, "UseWindMPC", 0.0, -900, 1300)
    p_use_firefly = _scalar_param(mat, "UseFireflyMPC", 0.0, -900, 1380)

    mpc_mist = _mpc_param(mat, mpc, "MistDensity", -900, 900)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -900, 980)
    mpc_snow = _mpc_param(mat, mpc, "SnowIntensity", -900, 1060)
    mpc_autumn = _mpc_param(mat, mpc, "AutumnLeafFallActive", -900, 1140)
    mpc_blossom = _mpc_param(mat, mpc, "SpringBlossomWeight", -720, 1220)
    mpc_wind_str = _mpc_param(mat, mpc, "WindStrength", -720, 1300)
    mpc_tod = _mpc_param(mat, mpc, "TimeOfDay01", -720, 1380)
    mpc_snow_cov = _mpc_param(mat, mpc, "SnowCover", -720, 1460)

    precip_sum = _add(mat, mpc_rain, "", mpc_snow, "", -720, 860)
    precip_suppress = _one_minus(mat, _sat(mat, _mul(mat, precip_sum, "", _const(mat, 4.0, -600, 880), "", -480, 860), "", -360, 860), "", -240, 860)
    mist_raw = _sat(mat, _mul(mat, _sub(mat, mpc_mist, "", _const(mat, 0.15, -720, 920), "", -600, 900), "", _const(mat, 2.5, -600, 960), "", -460, 900), "", -340, 900)
    mist_vis = _mul(mat, mist_raw, "", precip_suppress, "", -160, 880)
    rain_vis = _sat(mat, _mul(mat, mpc_rain, "", _const(mat, 2.0, -720, 1000), "", -540, 980), "", -340, 980)
    snow_vis = _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 2.0, -720, 1080), "", -540, 1060), "", -340, 1060)
    autumn_vis = _sat(mat, _mul(mat, mpc_autumn, "", _const(mat, 2.0, -720, 1160), "", -540, 1140), "", -340, 1140)
    petal_vis = _mul(mat, _sat(mat, _mul(mat, _sub(mat, mpc_blossom, "", _const(mat, 0.20, -560, 1220), "", -440, 1220), "", _const(mat, 2.0, -440, 1260), "", -320, 1220), "", -200, 1220), "", precip_suppress, "", -80, 1220)
    wind_vis = _mul(mat, _sat(mat, _mul(mat, _sub(mat, mpc_wind_str, "", _const(mat, 0.18, -560, 1300), "", -440, 1300), "", _const(mat, 1.8, -440, 1340), "", -320, 1300), "", -200, 1300), "", precip_suppress, "", -80, 1300)
    # Fireflies appear during Dusk/Night (abs(TimeOfDay01 - 0.5) > 0.24) in snow-free, dry weather
    tod_dist = _abs(mat, _sub(mat, mpc_tod, "", _const(mat, 0.50, -560, 1380), "", -440, 1380), "", -340, 1380)
    night_vis = _sat(mat, _mul(mat, _sub(mat, tod_dist, "", _const(mat, 0.23, -240, 1380), "", -140, 1380), "", _const(mat, 10.0, -140, 1430), "", -40, 1380), "", 40, 1380)
    warm_season = _one_minus(mat, _sat(mat, _mul(mat, mpc_snow_cov, "", _const(mat, 5.0, -540, 1460), "", -420, 1460), "", -300, 1460), "", -180, 1460)
    firefly_vis = _mul(mat, _mul(mat, night_vis, "", warm_season, "", 120, 1380), "", precip_suppress, "", 220, 1380)

    gate_mr = _add(mat, _mul(mat, p_use_mist, "", mist_vis, "", -60, 620), "", _mul(mat, p_use_rain, "", rain_vis, "", -60, 720), "", 80, 660)
    gate_sa = _add(mat, _mul(mat, p_use_snow, "", snow_vis, "", -60, 820), "", _mul(mat, p_use_autumn, "", autumn_vis, "", -60, 920), "", 80, 860)
    gate_pw = _add(mat, _mul(mat, p_use_petal, "", petal_vis, "", 100, 1180), "", _mul(mat, p_use_wind, "", wind_vis, "", 100, 1280), "", 240, 1220)
    gate_amb = _add(mat, gate_pw, "", _mul(mat, p_use_firefly, "", firefly_vis, "", 320, 1360), "", 420, 1280)
    mpc_gate = _sat(mat, _add(mat, _add(mat, gate_mr, "", gate_sa, "", 200, 760), "", gate_amb, "", 320, 920), "", 420, 760)

    color_mul = _mul(mat, _mul(mat, s_tex, "RGB", p_tint, "RGB", -100, -140), "", pcol, "RGB", 60, -140)
    emissive = _mul(mat, color_mul, "", p_boost, "", 240, -140)

    tex_alpha = _sat(mat, _mul(mat, s_tex, "A", p_alpha_boost, "", -100, 140), "", 10, 140)
    opac_base = _mul(mat, tex_alpha, "", _mul(mat, p_opac, "", life_fade, "", -100, 240), "", 140, 180)
    opac_gated = _mul(mat, opac_base, "", mpc_gate, "", 280, 200)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 440, 200)
    MEL.connect_material_expressions(opac_gated, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    # Per-particle crisp size scaling (around ParticlePositionWS in sprite plane) + static frustum volume fill
    # Uses ONLY constant ParticleRandom per particle -> 100% frozen when SimulationPaused / SimSpeed == 0 (AC-010)!
    v_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -920, 1240)
    v_ppos = _node(mat, unreal.MaterialExpressionParticlePositionWS, -920, 1340)
    v_corner = _sub(mat, v_wpos, "", v_ppos, "", -720, 1280)
    sz_lo = _sub(mat, p_size_scale, "", p_size_var, "", -840, 1420)
    sz_hi = _add(mat, p_size_scale, "", p_size_var, "", -840, 1500)
    sz_rand = _lerp(mat, sz_lo, "", sz_hi, "", prand, "", -660, 1440)
    wpo_size = _mul(mat, v_corner, "", _sub(mat, sz_rand, "", _const(mat, 1.0, -520, 1500), "", -420, 1440), "", -260, 1340)

    rx_n = _sub(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 37.7, -860, 1600), "", -740, 1600), "", -620, 1600), "", _const(mat, 0.50, -620, 1660), "", -480, 1600)
    ry_n = _sub(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 53.3, -860, 1700), "", -740, 1700), "", -620, 1700), "", _const(mat, 0.50, -620, 1760), "", -480, 1700)
    rz_n = _sub(mat, _frac(mat, _mul(mat, prand, "", _const(mat, 73.1, -860, 1800), "", -740, 1800), "", -620, 1800), "", _const(mat, 0.62, -620, 1860), "", -480, 1800)
    spread_xy = _append(mat, _mul(mat, rx_n, "", p_hspread, "", -300, 1600), "", _mul(mat, ry_n, "", p_hspread, "", -300, 1700), "", -140, 1640)
    spread_xyz = _append(mat, spread_xy, "", _mul(mat, rz_n, "", p_vspread, "", -300, 1800), "", 40, 1700)
    sprite_wpo = _add(mat, wpo_size, "", spread_xyz, "", 240, 1480)

    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(sprite_wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/VFX/M_VFX_ParticleSprite")
    _log_material_stats(mat, "/Game/VFX/M_VFX_ParticleSprite")

    # 8b. Dedicated horizontal rain splash-ripple ring material using T_VFX_WaterRipple_N
    mat_rip = _load_or_create("/Game/VFX", "M_VFX_RainSplashRipple", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat_rip)
    mat_rip.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat_rip.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat_rip.set_editor_property("two_sided", True)
    _set_usage(mat_rip, "MATUSAGE_NIAGARA_SPRITES")

    tex_rip_n = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")
    s_rip_n = _tex_param(mat_rip, "RippleNormal", tex_rip_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=-640, y=-120)
    r_tint = _vector_param(mat_rip, "RippleTint", (0.90, 0.95, 1.00, 1.0), -640, -300)
    r_opac = _scalar_param(mat_rip, "OpacityScale", 0.72, -640, 140)
    r_boost = _scalar_param(mat_rip, "EmissiveBoost", 1.15, -640, -420)
    r_size_scale = _scalar_param(mat_rip, "SpriteSizeScale", 1.70, -640, 760)

    r_pcol = _node(mat_rip, unreal.MaterialExpressionParticleColor, -640, 260)
    r_rel_t = _node(mat_rip, unreal.MaterialExpressionParticleRelativeTime, -640, 380)
    r_mpc_rain = _mpc_param(mat_rip, mpc, "RainIntensity", -640, 500)

    # Extract crisp concentric ring crest intensity from T_VFX_WaterRipple_N.RG slope magnitude (VR-P0-02)
    rip_xy = _mask(mat_rip, s_rip_n, "RGB", r=True, g=True, x=-400, y=-120)
    rip_len = _node(mat_rip, unreal.MaterialExpressionLength, -240, -120)
    MEL.connect_material_expressions(rip_xy, "", rip_len, "")
    ring_mask = _sat(mat_rip, _mul(mat_rip, rip_len, "", _const(mat_rip, 3.8, -120, -40), "", -20, -100), "", 120, -100)

    # Soft radial boundary fade so sprite quad edges never show
    r_uv = _node(mat_rip, unreal.MaterialExpressionTextureCoordinate, -640, 620)
    r_rad_v = _sub(mat_rip, r_uv, "", _const2(mat_rip, 0.5, 0.5, -500, 680), "", -360, 620)
    r_rad = _node(mat_rip, unreal.MaterialExpressionLength, -200, 620)
    MEL.connect_material_expressions(r_rad_v, "", r_rad, "")
    radial_fade = _sat(mat_rip, _mul(mat_rip, _sub(mat_rip, _const(mat_rip, 0.48, -60, 560), "", r_rad, "", 60, 600), "", _const(mat_rip, 6.0, 60, 680), "", 200, 600), "", 320, 600)

    # Smooth fade-out as ripple expands over lifetime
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

    r_emissive = _mul(mat_rip, _mul(mat_rip, r_tint, "RGB", r_pcol, "RGB", -180, -300), "", r_boost, "", 80, -300)
    r_alpha = _mul(
        mat_rip,
        _mul(mat_rip, _mul(mat_rip, ring_mask, "", radial_fade, "", 320, -60), "", r_opac, "", 480, 60),
        "",
        _mul(mat_rip, r_life, "", r_rain_gate, "", 240, 440),
        "",
        640,
        140,
    )
    # Expand horizontal ripple rings cleanly in their horizontal plane for management-zoom readability
    r_wpos = _node(mat_rip, unreal.MaterialExpressionWorldPosition, -460, 820)
    r_ppos = _node(mat_rip, unreal.MaterialExpressionParticlePositionWS, -460, 920)
    r_corner = _sub(mat_rip, r_wpos, "", r_ppos, "", -260, 860)
    r_wpo = _mul(mat_rip, r_corner, "", _sub(mat_rip, r_size_scale, "", _const(mat_rip, 1.0, -260, 760), "", -120, 760), "", 80, 840)

    MEL.connect_material_property(r_emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(r_alpha, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(r_wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(mat_rip)
    _save_asset(mat_rip, "/Game/VFX/M_VFX_RainSplashRipple")
    _log_material_stats(mat_rip, "/Game/VFX/M_VFX_RainSplashRipple")

    configs = {
        # Authoritative contracted opacity directly via OpacityScale (VR2-P1-02, ART-009):
        #   Mist: Soft cool pale silver-blue low-lying valley mist ribbons hugging the stream hollow
        #         and lower wooded flanks (OpacityScale = 0.24, DepthFade = 500 cm, EC-11 readable).
        "MI_VFX_Mist": MI_VFX_MIST_CONFIG,
        #   Rain: Crisp fine streaks OpacityScale = 0.42, EmissiveBoost = 1.02
        "MI_VFX_Rain": {
            "tex": "/Game/VFX/T_VFX_RainStreak_D",
            "tint": (0.86, 0.92, 0.98, 1.0),
            "opac": 0.42,
            "alpha_boost": 1.25,
            "boost": 1.02,
            "dfade": 30.0,
            "gate": "UseRainMPC",
            "rand_2x2": 0.0,
            "size_scale": 1.10,
            "size_var": 0.10,
            "vspread": 600.0,
            "hspread": 400.0,
        },
        #   Snow: Delicate crystalline flakes 24-36 cm (1.20..1.80x 20 cm base), OpacityScale = 0.82,
        #         wide frustum volume fill aligned with REM2-IMP camera frustum tracking (VR-P0-02)
        "MI_VFX_Snow": {
            "tex": "/Game/VFX/T_VFX_Snowflake_D",
            "tint": (0.95, 0.98, 1.00, 1.0),
            "opac": 0.82,
            "alpha_boost": 1.65,
            "boost": 1.05,
            "dfade": 24.0,
            "gate": "UseSnowMPC",
            "rand_2x2": 0.0,
            "size_scale": 1.50,
            "size_var": 0.30,
            "vspread": 1350.0,
            "hspread": 2400.0,
        },
        #   AutumnLeaf: Vivid vermilion/amber/gold 2x2 SubUV drifting leaves 34-52 cm (1.28..1.62x 32 cm base -> 41-52 cm),
        #               OpacityScale = 0.95, wide frustum volume fill for overview/management dry Autumn views (VR-P0-02)
        "MI_VFX_AutumnLeaf": {
            "tex": "/Game/VFX/T_VFX_AutumnLeaf_D",
            "tint": (1.38, 1.26, 1.12, 1.0),
            "opac": 0.95,
            "alpha_boost": 1.35,
            "boost": 1.25,
            "dfade": 16.0,
            "gate": "UseAutumnMPC",
            "rand_2x2": 1.0,
            "size_scale": 1.45,
            "size_var": 0.17,
            "vspread": 1500.0,
            "hspread": 3600.0,
        },
        # Living ambient VFX: Spring drifting peach blossom petals, gossamer wind ribbons, dusk/night fireflies
        "MI_VFX_SpringPetal": {
            "tex": "/Game/VFX/T_VFX_AutumnLeaf_D",
            "tint": (1.65, 0.96, 1.02, 1.0),
            "opac": 0.88,
            "alpha_boost": 1.35,
            "boost": 1.20,
            "dfade": 18.0,
            "gate": "UsePetalMPC",
            "rand_2x2": 1.0,
            "size_scale": 0.72,
            "size_var": 0.18,
            "vspread": 1100.0,
            "hspread": 4200.0,
        },
        "MI_VFX_WindGust": {
            "tex": "/Game/VFX/T_VFX_WindRibbon_D" if _load_tex_optional("/Game/VFX/T_VFX_WindRibbon_D") else "/Game/VFX/T_VFX_MistWisp_D",
            "tint": (0.96, 0.97, 0.92, 1.0),
            "opac": 0.16,
            "alpha_boost": 1.10,
            "boost": 1.05,
            "dfade": 220.0,
            "gate": "UseWindMPC",
            "rand_2x2": 0.0,
            "size_scale": 1.35,
            "size_var": 0.30,
            "vspread": 650.0,
            "hspread": 5800.0,
        },
        "MI_VFX_Firefly": {
            "tex": "/Game/VFX/T_VFX_FireflyGlow_D" if _load_tex_optional("/Game/VFX/T_VFX_FireflyGlow_D") else "/Game/VFX/T_VFX_Snowflake_D",
            "tint": (1.00, 0.82, 0.34, 1.0),
            "opac": 0.92,
            "alpha_boost": 1.40,
            "boost": 6.50,
            "dfade": 24.0,
            "gate": "UseFireflyMPC",
            "rand_2x2": 0.0,
            "size_scale": 0.95,
            "size_var": 0.25,
            "vspread": 320.0,
            "hspread": 4800.0,
        },
    }
    instances: Dict[str, unreal.MaterialInstanceConstant] = {}
    for mi_name, cfg in configs.items():
        mi = _create_mi("/Game/VFX", mi_name, mat)
        _apply_vfx_sprite_mi_config(mi, cfg)
        MEL.update_material_instance(mi)
        _save_asset(mi, f"/Game/VFX/{mi_name}")
        instances[mi_name] = mi

    mi_ripple = _create_mi("/Game/VFX", "MI_VFX_RainRipple", mat_rip)
    MEL.set_material_instance_texture_parameter_value(mi_ripple, "RippleNormal", _load_tex("/Game/VFX/T_VFX_WaterRipple_N"))
    MEL.set_material_instance_vector_parameter_value(mi_ripple, "RippleTint", unreal.LinearColor(0.90, 0.95, 1.00, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "OpacityScale", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "EmissiveBoost", 1.15)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "SpriteSizeScale", 1.70)
    MEL.update_material_instance(mi_ripple)
    _save_asset(mi_ripple, "/Game/VFX/MI_VFX_RainRipple")
    instances["MI_VFX_RainRipple"] = mi_ripple

    return instances


# ---------------------------------------------------------------------------
# 9. Material Instances & StaticMesh Assignment
# ---------------------------------------------------------------------------

def _create_mi(pkg_dir: str, mi_name: str, parent: unreal.Material) -> unreal.MaterialInstanceConstant:
    mi = _load_or_create(pkg_dir, mi_name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    return mi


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
) -> None:
    # Horizon Ridge (large-scale world triplanar, subtle olive moss)
    mi_horizon = _create_mi("/Game/Environment/Assets/Ground", "MI_HorizonRidge", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "TriplanarScale", 0.00018)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "MossAmount", 0.14)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "RVTBlendAmount", 0.0)
    MEL.set_material_instance_vector_parameter_value(mi_horizon, "RockTint", unreal.LinearColor(0.76, 0.78, 0.82, 1.0))
    MEL.update_material_instance(mi_horizon)
    _save_asset(mi_horizon, "/Game/Environment/Assets/Ground/MI_HorizonRidge")
    _assign_material_to_mesh("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing", mi_horizon)

    # Outer Shanshui Atmospheric Horizon Tier (cool ink-wash celadon-indigo depth plane)
    mi_horizon_far = _create_mi("/Game/Environment/Assets/Ground", "MI_HorizonRidge_Far", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_horizon_far, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon_far, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon_far, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_horizon_far, "TriplanarScale", 0.00010)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon_far, "MossAmount", 0.04)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon_far, "RVTBlendAmount", 0.0)
    MEL.set_material_instance_vector_parameter_value(mi_horizon_far, "RockTint", unreal.LinearColor(0.56, 0.65, 0.78, 1.0))
    MEL.update_material_instance(mi_horizon_far)
    _save_asset(mi_horizon_far, "/Game/Environment/Assets/Ground/MI_HorizonRidge_Far")

    # Water Stream & Natural Pool (identical world-space parameters inherited from M_MurimWater for zero confluence seam)
    mi_stream = _create_mi("/Game/Environment/Assets/Water", "MI_Water_Stream", m_water)
    MEL.update_material_instance(mi_stream)
    _save_asset(mi_stream, "/Game/Environment/Assets/Water/MI_Water_Stream")
    _assign_material_to_mesh("/Game/Environment/Assets/Water/SM_StreamRibbon_01", mi_stream)

    mi_pool = _create_mi("/Game/Environment/Assets/Water", "MI_Water_Pool", m_water)
    MEL.update_material_instance(mi_pool)
    _save_asset(mi_pool, "/Game/Environment/Assets/Water/MI_Water_Pool")
    _assign_material_to_mesh("/Game/Environment/Assets/Water/SM_NaturalPool_01", mi_pool)

    # Foliage: Deciduous (low specular, matte roughness 0.72-0.86, warm rosy peach-pink Spring blossoms)
    mi_decid = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Deciduous", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "bEvergreen", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "WindSwayAmplitudeMultiplier", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "BarenessResponse", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "GroundcoverBaseAOMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "BarkUVTile", 3.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "FoliageSpecular", 0.10)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "RoughnessMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "RoughnessMax", 0.86)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "SubsurfaceStrength", 0.12)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "SnowCoverScale", 0.50)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "SnowSlopeBias", -0.04)
    MEL.set_material_instance_vector_parameter_value(mi_decid, "BlossomTint", unreal.LinearColor(1.36, 0.84, 0.66, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_decid, "FoliageAlbedoTint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.set_material_instance_texture_parameter_value(mi_decid, "BarkAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_D"))
    MEL.set_material_instance_texture_parameter_value(mi_decid, "BarkNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_N"))
    MEL.set_material_instance_texture_parameter_value(mi_decid, "BarkORM", _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_ORM"))
    MEL.set_material_instance_texture_parameter_value(mi_decid, "LeafAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D"))
    MEL.set_material_instance_texture_parameter_value(mi_decid, "LeafNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N"))
    MEL.set_material_instance_texture_parameter_value(mi_decid, "LeafORM", _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM"))
    MEL.update_material_instance(mi_decid)
    _save_asset(mi_decid, "/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous")
    for idx in ("01", "02", "03"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_{idx}", mi_decid)

    # Foliage: Pine (bEvergreen = 1.0, SnowCoverScale = 0.42 <= 0.45 preserving rich dark evergreen contrast)
    mi_pine = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Pine", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "bEvergreen", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "WindSwayAmplitudeMultiplier", 0.85)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "BarenessResponse", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "GroundcoverBaseAOMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "BarkUVTile", 3.0)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "FoliageSpecular", 0.10)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "RoughnessMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "RoughnessMax", 0.86)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "SubsurfaceStrength", 0.10)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "SnowCoverScale", 0.42)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "SnowSlopeBias", -0.16)
    MEL.set_material_instance_vector_parameter_value(mi_pine, "FoliageAlbedoTint", unreal.LinearColor(0.94, 1.00, 0.90, 1.0))
    MEL.set_material_instance_texture_parameter_value(mi_pine, "BarkAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Pine_D"))
    MEL.set_material_instance_texture_parameter_value(mi_pine, "BarkNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Pine_N"))
    MEL.set_material_instance_texture_parameter_value(mi_pine, "BarkORM", _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Pine_ORM"))
    MEL.set_material_instance_texture_parameter_value(mi_pine, "LeafAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Pine_D"))
    MEL.set_material_instance_texture_parameter_value(mi_pine, "LeafNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Pine_N"))
    MEL.set_material_instance_texture_parameter_value(mi_pine, "LeafORM", _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Pine_ORM"))
    MEL.update_material_instance(mi_pine)
    _save_asset(mi_pine, "/Game/Environment/Assets/Foliage/MI_Foliage_Pine")
    for idx in ("01", "02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Tree_Pine_{idx}", mi_pine)

    # Foliage: Bamboo (bEvergreen = 1.0, WindSwayAmplitudeMultiplier = 1.6, SnowCoverScale = 0.32 <= 0.35)
    mi_bamboo = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Bamboo", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "bEvergreen", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "WindSwayAmplitudeMultiplier", 1.6)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "BarkUVTile", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "BarenessResponse", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "GroundcoverBaseAOMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "FoliageSpecular", 0.12)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "RoughnessMin", 0.70)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "RoughnessMax", 0.84)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "SubsurfaceStrength", 0.12)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "SnowCoverScale", 0.34)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "SnowSlopeBias", -0.22)
    MEL.set_material_instance_vector_parameter_value(mi_bamboo, "FoliageAlbedoTint", unreal.LinearColor(0.98, 1.02, 0.92, 1.0))
    MEL.set_material_instance_texture_parameter_value(mi_bamboo, "BarkAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D"))
    MEL.set_material_instance_texture_parameter_value(mi_bamboo, "BarkNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N"))
    MEL.set_material_instance_texture_parameter_value(mi_bamboo, "BarkORM", _load_tex("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM"))
    MEL.set_material_instance_texture_parameter_value(mi_bamboo, "LeafAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D"))
    MEL.set_material_instance_texture_parameter_value(mi_bamboo, "LeafNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N"))
    MEL.set_material_instance_texture_parameter_value(mi_bamboo, "LeafORM", _load_tex("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM"))
    MEL.update_material_instance(mi_bamboo)
    _save_asset(mi_bamboo, "/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo")
    for idx in ("01", "02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_{idx}", mi_bamboo)

    # Foliage: Groundcover (rich sunlit meadow green, grounded WindWeights.A root AO = 0.42, zero icy-white glare)
    mi_gc = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Groundcover", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "bEvergreen", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "WindSwayAmplitudeMultiplier", 1.10)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "BarenessResponse", 0.25)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "GroundcoverBaseAOMin", 0.42)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "BarkUVTile", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "FoliageSpecular", 0.08)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "RoughnessMin", 0.74)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "RoughnessMax", 0.86)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "SubsurfaceStrength", 0.10)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "SnowCoverScale", 0.85)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "SnowSlopeBias", 0.0)
    MEL.set_material_instance_vector_parameter_value(mi_gc, "FoliageAlbedoTint", unreal.LinearColor(0.92, 1.05, 0.66, 1.0))
    MEL.set_material_instance_texture_parameter_value(mi_gc, "BarkAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D"))
    MEL.set_material_instance_texture_parameter_value(mi_gc, "BarkNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N"))
    MEL.set_material_instance_texture_parameter_value(mi_gc, "BarkORM", _load_tex("/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM"))
    MEL.set_material_instance_texture_parameter_value(mi_gc, "LeafAlbedo", _load_tex("/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_D"))
    MEL.set_material_instance_texture_parameter_value(mi_gc, "LeafNormal", _load_tex("/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_N"))
    MEL.set_material_instance_texture_parameter_value(mi_gc, "LeafORM", _load_tex("/Game/Environment/Assets/Foliage/T_Groundcover_Atlas_ORM"))
    MEL.update_material_instance(mi_gc)
    _save_asset(mi_gc, "/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover")
    for gname in ("SM_Groundcover_Grass_01", "SM_Groundcover_Reed_01", "SM_Groundcover_Shrub_01"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Foliage/{gname}", mi_gc)

    # Rocks (world-space triplanar stratified sandstone + noise/crevice-modulated muted olive moss <= 0.42)
    mi_rock = _create_mi("/Game/Environment/Assets/Rocks", "MI_Rock_Mountain", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockAlbedo", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockNormal", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockORM", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "TriplanarScale", 0.0020)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "MossAmount", 0.42)
    MEL.update_material_instance(mi_rock)
    _save_asset(mi_rock, "/Game/Environment/Assets/Rocks/MI_Rock_Mountain")
    for rname in ("SM_Rock_Cliff_01", "SM_Rock_Cliff_02", "SM_Rock_Boulder_01", "SM_Rock_Boulder_02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Rocks/{rname}", mi_rock)

    unreal.log("[ARCH-014] Built and assigned all Material Instances to StaticMeshes.")


# ---------------------------------------------------------------------------
# 10. Native Niagara Systems via MurimEditor Bridge (ART-009 / DEC-045)
# ---------------------------------------------------------------------------

def build_niagara_systems(vfx_mis: Dict[str, unreal.MaterialInstanceConstant]) -> None:
    """Replace all 4 legacy FountainLightweight hacks via unreal.MurimVfxBuilderLibrary."""
    if not hasattr(unreal, "MurimVfxBuilderLibrary"):
        raise RuntimeError(
            "unreal.MurimVfxBuilderLibrary not available! Ensure TheWindsOfMurimEditor (ARCH-011) is compiled."
        )

    specs = [
        ("/Game/VFX/NS_ValleyMist", "Mist", vfx_mis["MI_VFX_Mist"], None, 600),
        ("/Game/VFX/NS_RainPrecipitation", "RainWithRipples", vfx_mis["MI_VFX_Rain"], vfx_mis["MI_VFX_RainRipple"], 5000),
        ("/Game/VFX/NS_SnowPrecipitation", "Snow", vfx_mis["MI_VFX_Snow"], None, 4000),
        ("/Game/VFX/NS_AutumnLeaves", "AutumnLeaves2x2SubUV", vfx_mis["MI_VFX_AutumnLeaf"], None, 1200),
        ("/Game/VFX/NS_SpringPetals", "SpringPetals", vfx_mis["MI_VFX_SpringPetal"], None, 360),
        ("/Game/VFX/NS_WindGusts", "WindGusts", vfx_mis["MI_VFX_WindGust"], None, 180),
        ("/Game/VFX/NS_DuskFireflies", "DuskFireflies", vfx_mis["MI_VFX_Firefly"], None, 240),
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

        # Ensure generous fixed bounds and warmup for clean continuous frustum coverage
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
        unreal.log(f"[ARCH-014] Built native NiagaraSystem {pkg_path} (kind={kind}, max_particles={max_particles}).")


def build_mist_vfx_only() -> None:
    """Surgical rebuild of ONLY /Game/VFX/MI_VFX_Mist and /Game/VFX/NS_ValleyMist (VR2-P1-02 / REM3-TA)."""
    parent = EAL.load_asset("/Game/VFX/M_VFX_ParticleSprite")
    if not parent or not isinstance(parent, unreal.Material):
        raise RuntimeError("Parent material missing: /Game/VFX/M_VFX_ParticleSprite")

    mi_mist = _create_mi("/Game/VFX", "MI_VFX_Mist", parent)
    _apply_vfx_sprite_mi_config(mi_mist, MI_VFX_MIST_CONFIG)
    MEL.update_material_instance(mi_mist)
    _save_asset(mi_mist, "/Game/VFX/MI_VFX_Mist")

    if not hasattr(unreal, "MurimVfxBuilderLibrary"):
        raise RuntimeError("unreal.MurimVfxBuilderLibrary not available!")

    ns = unreal.MurimVfxBuilderLibrary.build_weather_niagara_system(
        "/Game/VFX/NS_ValleyMist",
        "Mist",
        mi_mist,
        None,
        600,
    )
    if not ns or not isinstance(ns, unreal.NiagaraSystem):
        raise RuntimeError("MurimVfxBuilderLibrary failed to build /Game/VFX/NS_ValleyMist")
    try:
        ns.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-11000.0, -11000.0, -5000.0), unreal.Vector(11000.0, 11000.0, 5000.0)))
        ns.set_editor_property("warmup_time", 6.0)
        ns.set_editor_property("warmup_tick_count", 60)
    except Exception:  # noqa: BLE001
        pass
    _save_asset(ns, "/Game/VFX/NS_ValleyMist")
    unreal.log("[REM3-TA] Rebuilt ONLY /Game/VFX/MI_VFX_Mist and /Game/VFX/NS_ValleyMist (max_particles=600).")


def main() -> int:
    if "--only-mist" in sys.argv or os.environ.get("MURIM_ONLY_MIST") == "1":
        build_mist_vfx_only()
        return 0
    unreal.log("[ARCH-014] Starting DEC-045 Master Materials, MPC & Native Niagara VFX build...")
    mpc = build_mpc_world_state()
    mf_weather = build_mf_weather_surface(mpc)
    rvt_surface, rvt_height = build_rvt_assets()
    grass_types = build_landscape_grass_types()
    build_m_murim_landscape(mpc, mf_weather, grass_types=grass_types)
    m_water = build_m_murim_water(mpc)
    m_foliage = build_m_murim_foliage(mpc, mf_weather)
    m_rock = build_m_murim_rock(mpc, mf_weather, rvt_surface=rvt_surface, rvt_height=rvt_height)
    build_m_murim_sky_cloud(mpc)
    vfx_mis = build_vfx_materials(mpc)
    build_and_assign_material_instances(m_water, m_foliage, m_rock)
    build_niagara_systems(vfx_mis)
    unreal.log("[ARCH-014] SUCCESS: All Core materials, RVT, LandscapeGrass, MPC, MIs, and native Niagara systems built cleanly.")
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
