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

import sys
from typing import Dict, List, Optional, Tuple

import unreal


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
    ("SeasonalFoliageTint", (1.06, 1.10, 0.86, 1.0)),
]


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

    wet_rough_target = _sub(mf, _const(mf, 0.24, -180, -120, is_func=True), "", g_puddle_8, "", 40, -120, is_func=True)
    wet_rough = _lerp(mf, in_rough, "", wet_rough_target, "", eff_wet, "", 300, -120, is_func=True)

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
    snow_mask = _sat(mf, _mul(mf, up_mask, "", snow_drive, "", 480, 480, is_func=True), "", 600, 480, is_func=True)

    # Crisp bright cool-white snow albedo centered on (0.84, 0.88, 0.94), ZERO self-emissive
    snow_col_lo = _const3(mf, 0.80, 0.85, 0.92, 420, -380, is_func=True)
    snow_col_hi = _const3(mf, 0.88, 0.91, 0.96, 420, -280, is_func=True)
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
    return fn


# ---------------------------------------------------------------------------
# 3. M_MurimLandscape (ART-001 — ALL 5 per-biome _D, _N, _ORM + SharedWrap)
# ---------------------------------------------------------------------------

def build_m_murim_landscape(mpc: unreal.MaterialParameterCollection, mf_weather: unreal.MaterialFunction) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimLandscape", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    _set_usage(mat, "MATUSAGE_LANDSCAPE")

    # Natural 8.0 m landscape tile scale on 1.0 m/quad native 2521x2521 ALandscape (eliminates 12 cm micro-tile)
    mapping_scale = 8.0
    coords = _node(mat, unreal.MaterialExpressionLandscapeLayerCoords, -1400, 0)
    coords.set_editor_property("mapping_scale", mapping_scale)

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
    subtle_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -920, -600), "", tint_rgb, "", _const(mat, 0.28, -920, -520), "", -720, -620)

    # Bind ALL 5 per-biome _D, _N, and _ORM textures via SAMPLERSOURCE_SharedWrap (<= 12 samplers)
    for idx, z in enumerate(zones):
        y0 = -480 + idx * 320
        tex_d = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_D")
        tex_n = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_N")
        tex_o = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_ORM")

        sd = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-1040, y=y0)
        sn = _tex_sample(mat, tex_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-1040, y=y0 + 95)
        so = _tex_sample(mat, tex_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-1040, y=y0 + 190)
        MEL.connect_material_expressions(coords, "", sd, "UVs")
        MEL.connect_material_expressions(coords, "", sn, "UVs")
        MEL.connect_material_expressions(coords, "", so, "UVs")

        if z in ("Meadow", "Woodland"):
            tinted = _mul(mat, sd, "RGB", subtle_tint, "", -620, y0)
            MEL.connect_material_expressions(tinted, "", blend_base, f"Layer {z}")
        else:
            MEL.connect_material_expressions(sd, "RGB", blend_base, f"Layer {z}")

        MEL.connect_material_expressions(so, "G", blend_rough, f"Layer {z}")
        MEL.connect_material_expressions(sn, "RGB", blend_norm, f"Layer {z}")
        MEL.connect_material_expressions(so, "R", blend_ao, f"Layer {z}")

    # Macro anti-tiling variation using LandscapeLayerCoords (ZERO VertexInterpolator & ZERO LWC on FLandscapeVertexFactory!)
    # coords = WorldMeters / mapping_scale -> coords * (mapping_scale * 0.009) = ~111 m macro tile;
    # coords * (mapping_scale * 0.048) = ~20.83 m weather breakup tile (= WorldCm * 0.00048).
    macro_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.009, -460, -700), "", -320, -760)
    snow_tex = _load_tex("/Game/Environment/Assets/Weather/T_Weather_SnowBreakup")
    s_macro = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-120, y=-760)
    MEL.connect_material_expressions(macro_uv, "", s_macro, "UVs")
    macro_var = _lerp(mat, _const(mat, 0.85, -20, -820), "", _const(mat, 1.15, -20, -740), "", s_macro, "R", 120, -760)
    base_macro = _mul(mat, blend_base, "", macro_var, "", 160, -340)

    weather_uv = _mul(mat, coords, "", _const(mat, mapping_scale * 0.048, -460, -560), "", -260, -560)
    wf = _call_weather_fn(
        mat,
        mf_weather,
        base_macro,
        "",
        blend_rough,
        "",
        blend_norm,
        "",
        bias_node=None,
        macro_uv_node=weather_uv,
        x=420,
        y=-80,
    )

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(blend_ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(_const(mat, 0.0, 420, 260), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimLandscape")
    _log_material_stats(mat, "/Game/Core/M_MurimLandscape", max_ps=220, max_samplers=12)
    return mat


# ---------------------------------------------------------------------------
# 4. M_MurimWater (ART-002 — UE5 MSM_SingleLayerWater BLEND_OPAQUE <= 200 instr.)
# ---------------------------------------------------------------------------

def build_m_murim_water(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimWater", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)

    flow_speed = _scalar_param(mat, "FlowSpeed", 0.24, -1300, -360)
    uv_tile = _scalar_param(mat, "WaterUVTile", 4.5, -1300, -260)
    water_scatter = _vector_param(mat, "WaterScattering", (0.04, 0.15, 0.17, 1.0), -800, 740)
    water_absorb = _vector_param(mat, "WaterAbsorption", (1.35, 0.52, 0.44, 1.0), -800, 880)

    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1300, -120)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -1300, 20)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1300, 220)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1300, -460)
    uv_scaled = _mul(mat, uv0, "", uv_tile, "", -1100, -400)

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1300, 420)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1120, y=420)

    # Flowing dual-layer normals driven strictly by MPC.WindTime (freezes cleanly on Pause)
    scroll_dist = _mul(mat, mpc_wind_time, "", flow_speed, "", -1080, -180)
    scroll_vec = _append(mat, _const(mat, 0.0, -1080, -260), "", scroll_dist, "", -920, -220)
    flow_uv = _add(mat, uv_scaled, "", scroll_vec, "", -760, -320)

    rip_sx = _mul(mat, mpc_wind_time, "", _const(mat, -0.13, -1080, -80), "", -920, -80)
    rip_sy = _mul(mat, mpc_wind_time, "", _const(mat, 0.11, -1080, -20), "", -920, -20)
    rip_vec = _append(mat, rip_sx, "", rip_sy, "", -780, -60)
    detail_uv = _add(mat, _mul(mat, uv_scaled, "", _const(mat, 2.5, -920, -140), "", -780, -140), "", rip_vec, "", -620, -100)

    tex_flow_n = _load_tex("/Game/Environment/Assets/Water/T_Water_Flow_N")
    tex_ripple_n = _load_tex("/Game/Environment/Assets/Water/T_Water_RippleDetail_N")
    tex_vfx_rip_n = _load_tex("/Game/VFX/T_VFX_WaterRipple_N")
    tex_frost_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_D")
    tex_frost_orm = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM")

    s_flow_n = _tex_param(mat, "WaterFlowNormal", tex_flow_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-460, y=-320)
    MEL.connect_material_expressions(flow_uv, "", s_flow_n, "UVs")

    s_detail_n = _tex_param(mat, "WaterRippleNormal", tex_ripple_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-460, y=-120)
    MEL.connect_material_expressions(detail_uv, "", s_detail_n, "UVs")

    # Blend gentle flowing current + fine detail ripples
    flat_z = _const3(mat, 0.0, 0.0, 1.0, -260, -400)
    flow_soft = _lerp(mat, flat_z, "", s_flow_n, "RGB", _const(mat, 0.45, -260, -320), "", -100, -320)
    base_water_n = _lerp(mat, flow_soft, "", s_detail_n, "RGB", _const(mat, 0.36, -260, -120), "", 60, -220)

    # Animated multi-phase circular rain ripples using T_VFX_WaterRipple_N driven by MPC.WindTime & RainIntensity
    # Layer B is rotated 37 deg in world XY so raindrop rings distribute organically without square-grid alignment
    def _rain_ripple_layer(scale_uv: float, phase_offset: float, uv_offset: Tuple[float, float], y_base: int, rotate_37: bool = False):
        t_raw = _add(
            mat,
            _mul(mat, mpc_wind_time, "", _const(mat, 1.20, -1080, y_base), "", -940, y_base),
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

        # Repeating world-space ripple cells routed through VertexInterpolator (avoids LWC PS math)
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
        cell_uv = _frac(mat, grid_uv, "", -440, y_base + 120)
        centered = _sub(mat, cell_uv, "", _const2(mat, 0.5, 0.5, -440, y_base + 180), "", -320, y_base + 130)
        # Expanding ripple scale without division: 1.85 -> 0.85 as phase 0 -> 1
        inv_scale = _vi(mat, _sub(mat, _const(mat, 1.85, -360, y_base + 220), "", _mul(mat, phase, "", _const(mat, 1.00, -360, y_base + 280), "", -220, y_base + 260), "", -100, y_base + 220), "", 0, y_base + 220)
        rip_uv = _add(mat, _mul(mat, centered, "", inv_scale, "", 80, y_base + 140), "", _const2(mat, 0.5, 0.5, 80, y_base + 210), "", 160, y_base + 140)
        s_rip = _tex_sample(mat, tex_vfx_rip_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=260, y=y_base + 120)
        MEL.connect_material_expressions(rip_uv, "", s_rip, "UVs")
        rip_xy = _mask(mat, s_rip, "RGB", r=True, g=True, x=400, y=y_base + 120)
        return _mul(mat, rip_xy, "", env, "", 540, y_base + 100)

    rip_xy_a = _rain_ripple_layer(0.0068, 0.0, (0.0, 0.0), 40, rotate_37=False)
    rip_xy_b = _rain_ripple_layer(0.0092, 0.5, (0.43, 0.29), 360, rotate_37=True)
    rain_rip_xy = _mul(
        mat,
        _add(mat, rip_xy_a, "", rip_xy_b, "", 660, 180),
        "",
        _mul(mat, _sat(mat, mpc_rain, "", 540, 260), "", _const(mat, 0.95, 540, 320), "", 660, 280),
        "",
        780,
        200,
    )

    # Combine base water normal + animated rain ripples
    base_wn_xy = _mask(mat, base_water_n, "", r=True, g=True, x=240, y=-220)
    base_wn_z = _mask(mat, base_water_n, "", b=True, x=240, y=-140)
    water_n_rain = _norm(
        mat,
        _append(mat, _add(mat, base_wn_xy, "", rain_rip_xy, "", 880, -140), "", base_wn_z, "", 980, -120),
        "",
        1100,
        -120,
    )

    # Winter Bank Frost strictly along shoreline VertexColor.R < 0.35 (center channel stays dark open water)
    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1100, 620)
    frost_uv = _vi(mat, _mul(mat, wpos_xy, "", _const(mat, 0.0032, -940, 560), "", -760, 560), "", -660, 560)
    s_frost_d = _tex_param(mat, "BankFrostAlbedo", tex_frost_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-560, y=540)
    MEL.connect_material_expressions(frost_uv, "", s_frost_d, "UVs")
    s_frost_orm = _tex_param(mat, "BankFrostORM", tex_frost_orm, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-560, y=720)
    MEL.connect_material_expressions(frost_uv, "", s_frost_orm, "UVs")

    frost_edge_noise = _mul(mat, _sub(mat, s_frost_d, "A", _const(mat, 0.50, -340, 640), "", -220, 640), "", _const(mat, 0.14, -220, 700), "", -100, 640)
    bank_zone_raw = _add(mat, _sub(mat, _const(mat, 0.35, -340, 560), "", vcol, "R", -200, 560), "", frost_edge_noise, "", 40, 600)
    bank_zone = _sat(mat, _mul(mat, bank_zone_raw, "", _const(mat, 8.0, 60, 660), "", 180, 600), "", 300, 600)
    frost_mask = _sat(mat, _mul(mat, bank_zone, "", _sat(mat, _mul(mat, mpc_frost, "", _const(mat, 1.25, 180, 700), "", 300, 680), "", 400, 680), "", 500, 620), "", 620, 620)

    # Clear reflective jade-blue mountain water in Day; dark open water + sharp crisp white bank frost in Winter
    day_water_base = _const3(mat, 0.018, 0.072, 0.082, 420, -480)
    winter_open_base = _const3(mat, 0.006, 0.018, 0.028, 420, -400)
    open_water_base = _lerp(mat, day_water_base, "", winter_open_base, "", _sat(mat, mpc_frost, "", 420, -320), "", 600, -440)
    frost_bright = _lerp(mat, _const3(mat, 0.84, 0.89, 0.95, 420, -240), "", s_frost_d, "RGB", _const(mat, 0.40, 420, -180), "", 600, -220)

    final_base = _lerp(mat, open_water_base, "", frost_bright, "", frost_mask, "", 880, -380)
    final_rough = _lerp(mat, _const(mat, 0.035, 620, 460), "", s_frost_orm, "G", frost_mask, "", 880, 460)
    final_spec = _lerp(mat, _const(mat, 0.58, 620, 540), "", _const(mat, 0.45, 620, 600), "", frost_mask, "", 880, 560)
    final_norm = _lerp(mat, water_n_rain, "", _const3(mat, 0.0, 0.0, 1.0, 1000, 20), "", _mul(mat, frost_mask, "", _const(mat, 0.78, 1000, 100), "", 1100, 60), "", 1220, -60)

    # SingleLayerWater Material Output (absorbs red -> jade-blue depth; opaque behind frosted banks)
    slw_out = _node(mat, unreal.MaterialExpressionSingleLayerWaterMaterialOutput, 1180, 740)
    winter_absorb = _lerp(mat, water_absorb, "RGB", _const3(mat, 2.8, 2.2, 2.0, 620, 960), "", _sat(mat, mpc_frost, "", 620, 1020), "", 860, 880)
    winter_scatter = _lerp(mat, water_scatter, "RGB", _const3(mat, 0.01, 0.03, 0.04, 620, 820), "", _sat(mat, mpc_frost, "", 620, 760), "", 860, 740)
    behind_scale_s = _mul(
        mat,
        _one_minus(mat, frost_mask, "", 760, 640),
        "",
        _lerp(mat, _const(mat, 1.0, 760, 1080), "", _const(mat, 0.28, 760, 1140), "", _sat(mat, mpc_frost, "", 620, 1120), "", 900, 1080),
        "",
        1020,
        980,
    )
    behind_scale = _mul(mat, _const3(mat, 1.0, 1.0, 1.0, 900, 1180), "", behind_scale_s, "", 1080, 1040)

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

    # Part 2 Contract Parameters
    p_evergreen = _scalar_param(mat, "bEvergreen", 0.0, -1350, -760)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.0, -1350, 700)
    p_bark_tile = _scalar_param(mat, "BarkUVTile", 3.0, -1350, -560)
    p_bare_scale = _scalar_param(mat, "BarenessResponse", 1.0, -1350, 340)
    p_base_ao_min = _scalar_param(mat, "GroundcoverBaseAOMin", 0.72, -1350, -440)
    p_force_blossom = _scalar_param(mat, "bForceBlossomPreview", 0.0, -1350, -320)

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
    autumn_r = _lerp(mat, _const(mat, 1.32, -620, -1240), "", _const(mat, 0.96, -620, -1180), "", cpd_phase, "", -440, -1210)
    autumn_g = _lerp(mat, _const(mat, 0.44, -620, -1130), "", _const(mat, 1.05, -620, -1070), "", cpd_phase, "", -440, -1100)
    autumn_rg = _append(mat, autumn_r, "", autumn_g, "", -280, -1160)
    autumn_mult = _append(mat, autumn_rg, "", _const(mat, 0.60, -280, -1090), "", -140, -1140)
    autumn_graded_tint = _mul(mat, mpc_tint_rgb, "", autumn_mult, "", 0, -1100)

    decid_tint = _lerp(mat, tint_varied, "", autumn_graded_tint, "", autumn_amt, "", 160, -920)
    # Evergreen preservation: bEvergreen=1.0 -> Lerp(1.0, SeasonalFoliageTint, 0.12)
    evergreen_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -320, -780), "", mpc_tint_rgb, "", _const(mat, 0.12, -320, -700), "", -120, -760)
    effective_tint_vs = _lerp(mat, decid_tint, "", evergreen_tint, "", p_evergreen, "", 280, -820)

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

    # 3. Single-slot Bark vs Leaf selection + Groundcover Base AO (0.48..1.0 on groundcover)
    #    Algebraically fold (1-is_leaf)*ao and final_leaf_tint*is_leaf*ao in VS so PS stays <= 220 instr.
    final_leaf_tint_vs = _lerp(mat, effective_tint_vs, "", _const3(mat, 1.05, 0.96, 0.98, 280, -480), "", is_blossom_card_vs, "", 460, -560)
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
    rough_sel = _lerp(mat, sb_o, "G", sl_o, "G", is_leaf, "", 560, 220)

    # 4. Shared Weather Surface (Rain wetness + Winter SnowCover + CPD[2] bias)
    #    StaticMesh/ISM host safely interpolates WorldPosition.XY * 0.00048 and CPD[2] via VS
    #    (avoids 64-bit LWC and PS PerInstanceCustomData fetch overhead while MF stays 100% Landscape-safe).
    fol_wpos = _node(mat, unreal.MaterialExpressionWorldPosition, 760, 340)
    fol_wpos_xy = _mask(mat, fol_wpos, "", r=True, g=True, x=900, y=340)
    fol_weather_uv = _vi(mat, _mul(mat, fol_wpos_xy, "", _const(mat, 0.00048, 900, 420), "", 1020, 340), "", 1100, 340)
    cpd_snow_bias_vi = _vi(mat, cpd_snow_bias, "", -1160, 480)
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
    sway_scalar = _mul(
        mat,
        _mul(mat, _mul(mat, sine_wave, "", mpc_wind_str, "", -100, 920), "", vcol, "R", 60, 920),
        "",
        _mul(mat, p_wind_amp, "", _const(mat, 24.0, 60, 1020), "", 200, 1000),
        "",
        360,
        940,
    )
    wind_dir_xy = _mask(mat, mpc_wind_dir, "", r=True, g=True, x=-760, y=1120)
    wind_dir_xyz = _append(mat, wind_dir_xy, "", _const(mat, 0.08, -760, 1200), "", -540, 1140)
    wpo = _mul(mat, wind_dir_xyz, "", sway_scalar, "", 540, 1020)

    # 7. SubsurfaceColor = OutBaseColor * 0.22 (leaves only — eliminates chalky 0.42 pastel haze)
    sss_scale = _vi(mat, _mul(mat, is_leaf_vs, "", _const(mat, 0.22, 1260, 200), "", 1340, 160), "", 1420, 160)
    sss = _mul(mat, wf, "OutBaseColor", sss_scale, "", 1540, 60)

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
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

def build_m_murim_rock(mpc: unreal.MaterialParameterCollection, mf_weather: unreal.MaterialFunction) -> unreal.Material:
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
    moss_amt = _scalar_param(mat, "MossAmount", 0.72, -1450, 740)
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

    # Upward-facing crevice moss (VertexNormalWS.z > 0.65, masked off cleanly under Winter snow) — fold RockTint + moss in VS
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", -400, 840)
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -400, -760)
    vn_z = _mask(mat, vnorm, "", b=True, x=-940, y=740)
    moss_slope_vs = _sat(mat, _mul(mat, _sub(mat, vn_z, "", _const(mat, 0.65, -220, 740), "", -100, 740), "", _const(mat, 6.0, -100, 800), "", 40, 740), "", 160, 740)
    snow_clear_vs = _one_minus(mat, _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 1.6, -220, 840), "", -80, 840), "", 40, 840), "", 160, 840)
    moss_raw_vs = _mul(mat, _mul(mat, moss_slope_vs, "", moss_amt, "", 320, 740), "", snow_clear_vs, "", 460, 760)
    inv_moss_vs = _one_minus(mat, moss_raw_vs, "", 560, 760)
    moss_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -180, -780), "", _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-220, y=-700), "", _const(mat, 0.35, -180, -640), "", 20, -740)
    moss_col_vs = _mul(mat, _const3(mat, 0.14, 0.22, 0.07, 40, -660), "", moss_tint, "", 220, -680)

    rock_scale_vi = _vi(mat, _mul(mat, tint, "RGB", inv_moss_vs, "", 220, -560), "", 340, -560)
    moss_add_vi = _vi(mat, _mul(mat, moss_col_vs, "", moss_raw_vs, "", 340, -680), "", 460, -680)
    base_moss = _add(mat, _mul(mat, albedo_tri, "", rock_scale_vi, "", 480, -500), "", moss_add_vi, "", 620, -520)

    rough_scale_vi = _vi(mat, inv_moss_vs, "", 320, 980)
    rough_add_vi = _vi(mat, _mul(mat, _const(mat, 0.86, 200, 1080), "", moss_raw_vs, "", 340, 1080), "", 460, 1080)
    rough_moss = _add(mat, _mul(mat, rock_rough, "", rough_scale_vi, "", 460, 980), "", rough_add_vi, "", 600, 1020)

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, 540, 420)
    cpd_snow_bias.set_editor_property("data_index", 2)
    MEL.connect_material_expressions(_const(mat, 0.0, 400, 420), "", cpd_snow_bias, "DefaultValue")
    cpd_snow_bias_vi = _vi(mat, cpd_snow_bias, "", 700, 420)

    # StaticMesh/ISM host safely interpolates world-space snow UV (20.83m scale) and CPD[2] in VS
    rock_wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-1260, y=40)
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
    _log_material_stats(mat, "/Game/Core/M_MurimRock", max_ps=220, max_samplers=12)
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

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -1000, -340)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-820, y=-340)
    cloud_uv_base = _mul(mat, wpos_xy, "", _const(mat, 0.000009, -820, -260), "", -640, -300)

    wind_xy = _mask(mat, mpc_wdir, "", r=True, g=True, x=-820, y=160)
    drift = _mul(mat, wind_xy, "", _mul(mat, mpc_wtime, "", _const(mat, 0.0022, -820, 80), "", -640, 60), "", -480, 100)
    cloud_uv = _add(mat, cloud_uv_base, "", drift, "", -320, -200)
    detail_uv = _add(mat, _mul(mat, cloud_uv, "", _const(mat, 3.1, -320, -40), "", -180, -40), "", _mul(mat, drift, "", _const(mat, 1.6, -320, 40), "", -180, 40), "", -40, -20)

    t_cloud = _load_tex("/Game/VFX/T_Sky_CloudNoise")
    s_macro = _tex_sample(mat, t_cloud, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-100, y=-240)
    MEL.connect_material_expressions(cloud_uv, "", s_macro, "UVs")
    s_detail = _tex_sample(mat, t_cloud, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=100, y=-20)
    MEL.connect_material_expressions(detail_uv, "", s_detail, "UVs")

    # Crisp cumulus erosion: macro shape sculpted by higher-frequency wisp detail
    eroded = _sub(mat, s_macro, "R", _mul(mat, _one_minus(mat, s_detail, "G", 240, 40), "", _const(mat, 0.24, 240, 110), "", 360, 40), "", 460, -140)
    threshold = _sub(mat, _const(mat, 0.88, -100, 180), "", _mul(mat, mpc_cov, "", _const(mat, 0.72, -100, 240), "", 60, 200), "", 240, 180)
    raw_density = _sat(mat, _mul(mat, _sub(mat, eroded, "", threshold, "", 580, -80), "", _const(mat, 3.2, 580, 20), "", 720, -60), "", 840, -60)

    # Vertical cumulus altitude profile: flat base (0..0.15), full billow (0.20..0.70), sculpted rounded peak (0.70..1.0)
    alt_node = _node(mat, unreal.MaterialExpressionCloudSampleAttribute, 400, 260)
    if hasattr(alt_node, "set_editor_property"):
        try:
            alt_node.set_editor_property("attribute_type", unreal.CloudSampleAttributeType.NORM_ALTITUDE_IN_LAYER)
        except Exception:  # noqa: BLE001
            pass
    bottom_ramp = _sat(mat, _mul(mat, alt_node, "", _const(mat, 6.0, 560, 320), "", 680, 260), "", 800, 260)
    top_ramp = _sat(mat, _mul(mat, _one_minus(mat, alt_node, "", 560, 380), "", _const(mat, 3.2, 560, 440), "", 680, 380), "", 800, 380)
    vert_profile = _mul(mat, bottom_ramp, "", top_ramp, "", 920, 320)

    density = _mul(mat, raw_density, "", vert_profile, "", 1040, 40)
    extinction = _mul(mat, density, "", _const(mat, 0.022, 1040, 140), "", 1180, 60)

    # Crisp high-altitude sunlit cloud albedo (warmer white tops, soft cool shadow base)
    albedo = _lerp(mat, _const3(mat, 0.84, 0.88, 0.94, 880, -320), "", _const3(mat, 0.98, 0.97, 0.95, 880, -220), "", alt_node, "", 1080, -260)
    MEL.connect_material_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(extinction, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimSkyCloud")
    _log_material_stats(mat, "/Game/Core/M_MurimSkyCloud")
    return mat


# ---------------------------------------------------------------------------
# 8. Native Niagara Particle Sprite & Rain Splash-Ripple Materials (ART-009)
# ---------------------------------------------------------------------------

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
    p_boost = _scalar_param(mat, "EmissiveBoost", 0.95, -640, -180)
    p_dfade = _scalar_param(mat, "DepthFadeDistance", 40.0, -200, 320)
    p_rand_2x2 = _scalar_param(mat, "bRandom2x2SubUV", 0.0, -1100, -280)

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

    # Weather / Season MPC visibility gates
    p_use_mist = _scalar_param(mat, "UseMistMPC", 0.0, -900, 560)
    p_use_rain = _scalar_param(mat, "UseRainMPC", 0.0, -900, 640)
    p_use_snow = _scalar_param(mat, "UseSnowMPC", 0.0, -900, 720)
    p_use_autumn = _scalar_param(mat, "UseAutumnMPC", 0.0, -900, 800)

    mpc_mist = _mpc_param(mat, mpc, "MistDensity", -900, 900)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -900, 980)
    mpc_snow = _mpc_param(mat, mpc, "SnowIntensity", -900, 1060)
    mpc_autumn = _mpc_param(mat, mpc, "AutumnLeafFallActive", -900, 1140)

    precip_sum = _add(mat, mpc_rain, "", mpc_snow, "", -720, 860)
    precip_suppress = _one_minus(mat, _sat(mat, _mul(mat, precip_sum, "", _const(mat, 4.0, -600, 880), "", -480, 860), "", -360, 860), "", -240, 860)
    mist_raw = _sat(mat, _mul(mat, _sub(mat, mpc_mist, "", _const(mat, 0.15, -720, 920), "", -600, 900), "", _const(mat, 2.5, -600, 960), "", -460, 900), "", -340, 900)
    mist_vis = _mul(mat, mist_raw, "", precip_suppress, "", -160, 880)
    rain_vis = _sat(mat, _mul(mat, mpc_rain, "", _const(mat, 2.0, -720, 1000), "", -540, 980), "", -340, 980)
    snow_vis = _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 2.0, -720, 1080), "", -540, 1060), "", -340, 1060)
    autumn_vis = _sat(mat, _mul(mat, mpc_autumn, "", _const(mat, 2.0, -720, 1160), "", -540, 1140), "", -340, 1140)

    gate_mr = _add(mat, _mul(mat, p_use_mist, "", mist_vis, "", -60, 620), "", _mul(mat, p_use_rain, "", rain_vis, "", -60, 720), "", 80, 660)
    gate_sa = _add(mat, _mul(mat, p_use_snow, "", snow_vis, "", -60, 820), "", _mul(mat, p_use_autumn, "", autumn_vis, "", -60, 920), "", 80, 860)
    mpc_gate = _sat(mat, _add(mat, gate_mr, "", gate_sa, "", 200, 760), "", 320, 760)

    color_mul = _mul(mat, _mul(mat, s_tex, "RGB", p_tint, "RGB", -100, -140), "", pcol, "RGB", 60, -140)
    emissive = _mul(mat, color_mul, "", p_boost, "", 240, -140)

    opac_base = _mul(mat, s_tex, "A", _mul(mat, p_opac, "", life_fade, "", -100, 240), "", 100, 180)
    opac_gated = _mul(mat, opac_base, "", mpc_gate, "", 260, 200)

    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 440, 200)
    MEL.connect_material_expressions(opac_gated, "", dfade, "Opacity")
    MEL.connect_material_expressions(p_dfade, "", dfade, "FadeDistance")

    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)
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
    r_tint = _vector_param(mat_rip, "RippleTint", (0.86, 0.92, 0.98, 1.0), -640, -300)
    r_opac = _scalar_param(mat_rip, "OpacityScale", 0.85, -640, 140)
    r_boost = _scalar_param(mat_rip, "EmissiveBoost", 1.0, -640, -420)

    r_pcol = _node(mat_rip, unreal.MaterialExpressionParticleColor, -640, 260)
    r_rel_t = _node(mat_rip, unreal.MaterialExpressionParticleRelativeTime, -640, 380)
    r_mpc_rain = _mpc_param(mat_rip, mpc, "RainIntensity", -640, 500)

    # Extract crisp concentric ring crest intensity from T_VFX_WaterRipple_N.RG slope magnitude
    rip_xy = _mask(mat_rip, s_rip_n, "RGB", r=True, g=True, x=-400, y=-120)
    rip_len = _node(mat_rip, unreal.MaterialExpressionLength, -240, -120)
    MEL.connect_material_expressions(rip_xy, "", rip_len, "")
    ring_mask = _sat(mat_rip, _mul(mat_rip, rip_len, "", _const(mat_rip, 2.4, -120, -40), "", -20, -100), "", 120, -100)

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

    MEL.connect_material_property(r_emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(r_alpha, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat_rip)
    _save_asset(mat_rip, "/Game/VFX/M_VFX_RainSplashRipple")
    _log_material_stats(mat_rip, "/Game/VFX/M_VFX_RainSplashRipple")

    configs = {
        # Authoritative contracted opacity directly via OpacityScale (independent of InitializeParticle Color.A):
        #   Mist: 0.09 (contract 0.06-0.11), DepthFade = 650 cm (>= 600 cm)
        "MI_VFX_Mist": {
            "tex": "/Game/VFX/T_VFX_MistWisp_D",
            "tint": (0.86, 0.90, 0.95, 1.0),
            "opac": 0.09,
            "boost": 0.85,
            "dfade": 650.0,
            "gate": "UseMistMPC",
            "rand_2x2": 0.0,
        },
        #   Rain: 0.35 (contract 0.28-0.42), EmissiveBoost = 1.00 (<= 1.05)
        "MI_VFX_Rain": {
            "tex": "/Game/VFX/T_VFX_RainStreak_D",
            "tint": (0.84, 0.90, 0.96, 1.0),
            "opac": 0.35,
            "boost": 1.00,
            "dfade": 40.0,
            "gate": "UseRainMPC",
            "rand_2x2": 0.0,
        },
        #   Snow: 0.62 (contract 0.45-0.75), EmissiveBoost = 0.95 (<= 1.0)
        "MI_VFX_Snow": {
            "tex": "/Game/VFX/T_VFX_Snowflake_D",
            "tint": (0.94, 0.97, 1.00, 1.0),
            "opac": 0.62,
            "boost": 0.95,
            "dfade": 40.0,
            "gate": "UseSnowMPC",
            "rand_2x2": 0.0,
        },
        #   AutumnLeaf: 2x2 SubUV random quadrant selection from painted T_VFX_AutumnLeaf_D
        "MI_VFX_AutumnLeaf": {
            "tex": "/Game/VFX/T_VFX_AutumnLeaf_D",
            "tint": (1.00, 0.96, 0.90, 1.0),
            "opac": 0.95,
            "boost": 0.95,
            "dfade": 20.0,
            "gate": "UseAutumnMPC",
            "rand_2x2": 1.0,
        },
    }
    instances: Dict[str, unreal.MaterialInstanceConstant] = {}
    for mi_name, cfg in configs.items():
        mi = _create_mi("/Game/VFX", mi_name, mat)
        MEL.set_material_instance_texture_parameter_value(mi, "SpriteTexture", _load_tex(cfg["tex"]))
        MEL.set_material_instance_vector_parameter_value(mi, "SpriteTint", unreal.LinearColor(*cfg["tint"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "OpacityScale", cfg["opac"])
        MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveBoost", cfg["boost"])
        MEL.set_material_instance_scalar_parameter_value(mi, "DepthFadeDistance", cfg["dfade"])
        MEL.set_material_instance_scalar_parameter_value(mi, "bRandom2x2SubUV", cfg["rand_2x2"])
        for gname in ("UseMistMPC", "UseRainMPC", "UseSnowMPC", "UseAutumnMPC"):
            MEL.set_material_instance_scalar_parameter_value(mi, gname, 1.0 if gname == cfg["gate"] else 0.0)
        MEL.update_material_instance(mi)
        _save_asset(mi, f"/Game/VFX/{mi_name}")
        instances[mi_name] = mi

    mi_ripple = _create_mi("/Game/VFX", "MI_VFX_RainRipple", mat_rip)
    MEL.set_material_instance_texture_parameter_value(mi_ripple, "RippleNormal", _load_tex("/Game/VFX/T_VFX_WaterRipple_N"))
    MEL.set_material_instance_vector_parameter_value(mi_ripple, "RippleTint", unreal.LinearColor(0.86, 0.92, 0.98, 1.0))
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "OpacityScale", 0.45)
    MEL.set_material_instance_scalar_parameter_value(mi_ripple, "EmissiveBoost", 1.00)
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
    # Horizon Ridge (large-scale world triplanar, reduced moss)
    mi_horizon = _create_mi("/Game/Environment/Assets/Ground", "MI_HorizonRidge", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "TriplanarScale", 0.00018)
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "MossAmount", 0.18)
    MEL.set_material_instance_vector_parameter_value(mi_horizon, "RockTint", unreal.LinearColor(0.76, 0.78, 0.82, 1.0))
    MEL.update_material_instance(mi_horizon)
    _save_asset(mi_horizon, "/Game/Environment/Assets/Ground/MI_HorizonRidge")
    _assign_material_to_mesh("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing", mi_horizon)

    # Water Stream & Natural Pool
    mi_stream = _create_mi("/Game/Environment/Assets/Water", "MI_Water_Stream", m_water)
    MEL.set_material_instance_scalar_parameter_value(mi_stream, "FlowSpeed", 0.26)
    MEL.set_material_instance_scalar_parameter_value(mi_stream, "WaterUVTile", 4.5)
    MEL.update_material_instance(mi_stream)
    _save_asset(mi_stream, "/Game/Environment/Assets/Water/MI_Water_Stream")
    _assign_material_to_mesh("/Game/Environment/Assets/Water/SM_StreamRibbon_01", mi_stream)

    mi_pool = _create_mi("/Game/Environment/Assets/Water", "MI_Water_Pool", m_water)
    MEL.set_material_instance_scalar_parameter_value(mi_pool, "FlowSpeed", 0.06)
    MEL.set_material_instance_scalar_parameter_value(mi_pool, "WaterUVTile", 3.0)
    MEL.update_material_instance(mi_pool)
    _save_asset(mi_pool, "/Game/Environment/Assets/Water/MI_Water_Pool")
    _assign_material_to_mesh("/Game/Environment/Assets/Water/SM_NaturalPool_01", mi_pool)

    # Foliage: Deciduous
    mi_decid = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Deciduous", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "bEvergreen", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "WindSwayAmplitudeMultiplier", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "BarenessResponse", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "GroundcoverBaseAOMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "BarkUVTile", 3.0)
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

    # Foliage: Pine (bEvergreen = 1.0, rich dark mountain evergreen year-round)
    mi_pine = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Pine", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "bEvergreen", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "WindSwayAmplitudeMultiplier", 0.85)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "BarenessResponse", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "GroundcoverBaseAOMin", 0.72)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "BarkUVTile", 3.0)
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

    # Foliage: Bamboo (bEvergreen = 1.0, WindSwayAmplitudeMultiplier = 1.6 per ART-005 contract)
    mi_bamboo = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Bamboo", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "bEvergreen", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "WindSwayAmplitudeMultiplier", 1.6)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "BarkUVTile", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "BarenessResponse", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "GroundcoverBaseAOMin", 0.72)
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

    # Foliage: Groundcover (GroundcoverBaseAOMin = 0.48 anchoring grass bases into meadow turf)
    mi_gc = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Groundcover", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "bEvergreen", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "WindSwayAmplitudeMultiplier", 1.10)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "BarenessResponse", 0.25)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "GroundcoverBaseAOMin", 0.48)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "BarkUVTile", 1.0)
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

    # Rocks (world-space triplanar stratified sandstone + upward crevice moss)
    mi_rock = _create_mi("/Game/Environment/Assets/Rocks", "MI_Rock_Mountain", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockAlbedo", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockNormal", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockORM", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "TriplanarScale", 0.0020)
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "MossAmount", 0.72)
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

        # Ensure generous fixed bounds and warmup for clean continuous coverage
        try:
            ns.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-6000.0, -6000.0, -4000.0), unreal.Vector(6000.0, 6000.0, 4000.0)))
            ns.set_editor_property("warmup_time", 2.0)
            ns.set_editor_property("warmup_tick_count", 20)
        except Exception:  # noqa: BLE001
            pass
        _save_asset(ns, pkg_path)
        unreal.log(f"[ARCH-014] Built native NiagaraSystem {pkg_path} (kind={kind}, max_particles={max_particles}).")


def main() -> int:
    unreal.log("[ARCH-014] Starting DEC-045 Master Materials, MPC & Native Niagara VFX build...")
    mpc = build_mpc_world_state()
    mf_weather = build_mf_weather_surface(mpc)
    build_m_murim_landscape(mpc, mf_weather)
    m_water = build_m_murim_water(mpc)
    m_foliage = build_m_murim_foliage(mpc, mf_weather)
    m_rock = build_m_murim_rock(mpc, mf_weather)
    build_m_murim_sky_cloud(mpc)
    vfx_mis = build_vfx_materials(mpc)
    build_and_assign_material_instances(m_water, m_foliage, m_rock)
    build_niagara_systems(vfx_mis)
    unreal.log("[ARCH-014] SUCCESS: All Core materials, MPC, MIs, and native Niagara systems built cleanly.")
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
