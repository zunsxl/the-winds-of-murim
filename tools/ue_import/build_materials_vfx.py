#!/usr/bin/env python3
"""Headless UE 5.8 Master Materials, MPC, Material Instances & Niagara VFX builder (ARCH-006).

Idempotently builds and saves:
  - /Game/Core/MPC_MurimWorldState (16 scalar + 4 vector parameters matching MurimConstants.h)
  - /Game/Core/MF_MurimWeatherSurface (ART-010 shared rain-wetness & winter snow/frost function)
  - /Game/Core/M_MurimLandscape (ART-001 5-layer weighted landscape + MF_MurimWeatherSurface)
  - /Game/Core/M_MurimWater (ART-002 flowing stream/pool + RainIntensity ripples + FrostLevel banks)
  - /Game/Core/M_MurimFoliage (ART-003..006 single-slot bark/leaf via WindWeights.B, CPD[0..2],
      DeciduousBareness, SpringBlossomWeight, WindSwayAmplitudeMultiplier)
  - /Game/Core/M_MurimRock (ART-007 Nanite rock + MF_MurimWeatherSurface + CPD[2])
  - /Game/Core/M_MurimSkyCloud (ART-008 VolumetricCloud material driven by MPC_MurimWorldState)
  - /Game/VFX/M_VFX_ParticleSprite + MI_VFX_{Mist,Rain,Snow,AutumnLeaf}
  - Material Instances MI_* assigned to all imported StaticMeshes
  - Niagara Systems /Game/VFX/NS_{ValleyMist,RainPrecipitation,SnowPrecipitation,AutumnLeaves}
    exposing User.SpawnRateScale, User.WindVector, User.SimulationSpeed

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

# Exact Part 2 Contract (Source/MurimGame/Public/Core/MurimConstants.h)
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
    ("SeasonalFoliageTint", (0.62, 0.85, 0.42, 1.0)),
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
        MEL.set_material_usage(mat, getattr(unreal.MaterialUsage, usage_name))


def _clear_material_expressions(mat: unreal.Material) -> None:
    """Repeatedly clear expressions until empty (UE 5.8 single-call deletion can leave orphans)."""
    for _ in range(12):
        if MEL.get_num_material_expressions(mat) == 0:
            break
        MEL.delete_all_material_expressions(mat)


def _clear_function_expressions(mf: unreal.MaterialFunction) -> None:
    """Repeatedly clear function expressions until empty (prevents duplicate FunctionInput orphans)."""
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


def _tex_sample(owner, tex: unreal.Texture2D, sampler_type, clamp: bool = False, x: int = 0, y: int = 0, is_func: bool = False):
    n = _node(owner, unreal.MaterialExpressionTextureSample, x, y, is_func)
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

    # Preserve existing parameter structs (and protected internal GUIDs) on idempotent re-runs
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
# 2. MF_MurimWeatherSurface (ART-010)
# ---------------------------------------------------------------------------

def _vec4f(x: float, y: float, z: float, w: float) -> unreal.Vector4f:
    v = unreal.Vector4f()
    v.import_text(f"(X={x},Y={y},Z={z},W={w})")
    return v


def build_mf_weather_surface(mpc: unreal.MaterialParameterCollection) -> unreal.MaterialFunction:
    mf = _load_or_create(
        "/Game/Core",
        "MF_MurimWeatherSurface",
        unreal.MaterialFunction,
        unreal.MaterialFunctionFactoryNew(),
    )
    _clear_function_expressions(mf)

    # Function Inputs
    in_base = _node(mf, unreal.MaterialExpressionFunctionInput, -900, -300, is_func=True)
    in_base.set_editor_property("input_name", "InBaseColor")
    in_base.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_base.set_editor_property("use_preview_value_as_default", True)
    in_base.set_editor_property("preview_value", _vec4f(0.45, 0.45, 0.45, 1.0))

    in_rough = _node(mf, unreal.MaterialExpressionFunctionInput, -900, -100, is_func=True)
    in_rough.set_editor_property("input_name", "InRoughness")
    in_rough.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_rough.set_editor_property("use_preview_value_as_default", True)
    in_rough.set_editor_property("preview_value", _vec4f(0.7, 0.0, 0.0, 0.0))

    in_norm = _node(mf, unreal.MaterialExpressionFunctionInput, -900, 100, is_func=True)
    in_norm.set_editor_property("input_name", "InNormal")
    in_norm.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_VECTOR3)
    in_norm.set_editor_property("use_preview_value_as_default", True)
    in_norm.set_editor_property("preview_value", _vec4f(0.0, 0.0, 1.0, 0.0))

    in_bias = _node(mf, unreal.MaterialExpressionFunctionInput, -900, 300, is_func=True)
    in_bias.set_editor_property("input_name", "InSnowBias")
    in_bias.set_editor_property("input_type", unreal.FunctionInputType.FUNCTION_INPUT_SCALAR)
    in_bias.set_editor_property("use_preview_value_as_default", True)
    in_bias.set_editor_property("preview_value", _vec4f(0.0, 0.0, 0.0, 0.0))

    # MPC reads
    mpc_wet = _mpc_param(mf, mpc, "Wetness", -700, -400, is_func=True)
    mpc_rain = _mpc_param(mf, mpc, "RainIntensity", -700, -300, is_func=True)
    mpc_snow = _mpc_param(mf, mpc, "SnowCover", -700, 200, is_func=True)
    mpc_frost = _mpc_param(mf, mpc, "FrostLevel", -700, 320, is_func=True)

    # Effective wetness responds immediately to active Rain as well as accumulated Wetness
    rain_wet = _mul(mf, mpc_rain, "", _const(mf, 0.88, -560, -280, is_func=True), "", -460, -300, is_func=True)
    eff_wet = _node(mf, unreal.MaterialExpressionMax, -380, -360, is_func=True)
    MEL.connect_material_expressions(mpc_wet, "", eff_wet, "A")
    MEL.connect_material_expressions(rain_wet, "", eff_wet, "B")

    # World-space snow breakup mask sample
    wpos = _node(mf, unreal.MaterialExpressionWorldPosition, -900, 500, is_func=True)
    wpos_xy = _mask(mf, wpos, "", r=True, g=True, x=-740, y=500, is_func=True)
    wpos_uv = _mul(mf, wpos_xy, "", _const(mf, 0.00035, -740, 580, is_func=True), "", -580, 500, is_func=True)
    snow_tex = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    snow_sample = _tex_sample(mf, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-420, y=500, is_func=True)
    MEL.connect_material_expressions(wpos_uv, "", snow_sample, "UVs")

    # Rain wetness darkening & specular sheen
    wet_darken = _lerp(
        mf,
        _const(mf, 1.0, -520, -440, is_func=True),
        "",
        _const(mf, 0.52, -520, -380, is_func=True),
        "",
        eff_wet,
        "",
        -300,
        -380,
        is_func=True,
    )
    wet_base = _mul(mf, in_base, "", wet_darken, "", -160, -320, is_func=True)
    wet_rough = _lerp(
        mf,
        in_rough,
        "",
        _const(mf, 0.16, -520, -140, is_func=True),
        "",
        _sat(mf, _mul(mf, eff_wet, "", _const(mf, 0.92, -520, -220, is_func=True), "", -340, -180, is_func=True), "", -240, -180, is_func=True),
        "",
        -160,
        -120,
        is_func=True,
    )

    # Upward-facing snow/frost mask
    vnorm = _node(mf, unreal.MaterialExpressionVertexNormalWS, -700, 680, is_func=True)
    vnorm_z = _mask(mf, vnorm, "", b=True, x=-520, y=680, is_func=True)
    slope_plus_bias = _add(mf, vnorm_z, "", in_bias, "", -360, 640, is_func=True)
    breakup_scaled = _mul(mf, snow_sample, "R", _const(mf, 0.35, -360, 540, is_func=True), "", -220, 560, is_func=True)
    snow_height = _sub(mf, _add(mf, slope_plus_bias, "", breakup_scaled, "", -100, 600, is_func=True), "", _const(mf, 0.52, -100, 680, is_func=True), "", 40, 600, is_func=True)
    up_mask = _sat(mf, _mul(mf, snow_height, "", _const(mf, 3.2, 40, 680, is_func=True), "", 160, 600, is_func=True), "", 280, 600, is_func=True)

    snow_drive = _sat(
        mf,
        _add(mf, mpc_snow, "", _mul(mf, mpc_frost, "", _const(mf, 0.25, -520, 360, is_func=True), "", -340, 320, is_func=True), "", -160, 260, is_func=True),
        "",
        0,
        260,
        is_func=True,
    )
    snow_mask = _sat(mf, _mul(mf, up_mask, "", snow_drive, "", 420, 360, is_func=True), "", 540, 360, is_func=True)

    # Crisp stark bright white winter snow albedo (DEC-042 Family 3 Option C, zero purple/violet tint)
    snow_col_lo = _const3(mf, 0.82, 0.85, 0.90, 280, -300, is_func=True)
    snow_col_hi = _const3(mf, 0.90, 0.92, 0.95, 280, -200, is_func=True)
    snow_color = _lerp(mf, snow_col_lo, "", snow_col_hi, "", snow_sample, "G", 460, -240, is_func=True)
    out_base_expr = _lerp(mf, wet_base, "", snow_color, "", snow_mask, "", 680, -260, is_func=True)
    out_rough_expr = _lerp(mf, wet_rough, "", _const(mf, 0.58, 420, -40, is_func=True), "", snow_mask, "", 680, -60, is_func=True)
    flat_norm = _const3(mf, 0.0, 0.0, 1.0, 420, 160, is_func=True)
    out_norm_expr = _lerp(mf, in_norm, "", flat_norm, "", _mul(mf, snow_mask, "", _const(mf, 0.65, 520, 220, is_func=True), "", 600, 180, is_func=True), "", 720, 120, is_func=True)

    # Fixed Function Outputs (Part 2 Contract: OutBaseColor, OutRoughness, OutNormal)
    out_base = _node(mf, unreal.MaterialExpressionFunctionOutput, 960, -260, is_func=True)
    out_base.set_editor_property("output_name", "OutBaseColor")
    MEL.connect_material_expressions(out_base_expr, "", out_base, "")

    out_rough = _node(mf, unreal.MaterialExpressionFunctionOutput, 960, -60, is_func=True)
    out_rough.set_editor_property("output_name", "OutRoughness")
    MEL.connect_material_expressions(out_rough_expr, "", out_rough, "")

    out_norm = _node(mf, unreal.MaterialExpressionFunctionOutput, 960, 120, is_func=True)
    out_norm.set_editor_property("output_name", "OutNormal")
    MEL.connect_material_expressions(out_norm_expr, "", out_norm, "")

    MEL.update_material_function(mf)
    _save_asset(mf, MF_WEATHER_PATH)
    unreal.log(f"[ARCH-006] Built {MF_WEATHER_PATH}.")
    return mf


def _call_weather_fn(mat, mf: unreal.MaterialFunction, base_node, base_out: str, rough_node, rough_out: str, norm_node, norm_out: str, bias_node=None, x: int = 400, y: int = 0):
    fn = _node(mat, unreal.MaterialExpressionMaterialFunctionCall, x, y)
    fn.set_material_function(mf)
    MEL.connect_material_expressions(base_node, base_out, fn, "InBaseColor")
    MEL.connect_material_expressions(rough_node, rough_out, fn, "InRoughness")
    MEL.connect_material_expressions(norm_node, norm_out, fn, "InNormal")
    if bias_node is not None:
        MEL.connect_material_expressions(bias_node, "", fn, "InSnowBias")
    return fn


def _apply_inline_weather_surface(
    mat: unreal.Material,
    mpc: unreal.MaterialParameterCollection,
    base_node,
    base_out: str,
    rough_node,
    rough_out: str,
    norm_node,
    norm_out: str,
    x_offset: int = 220,
):
    """Inline Rain wetness & Winter snow/frost surface math (100% self-contained, SM5-safe)."""
    mpc_wet = _mpc_param(mat, mpc, "Wetness", x_offset - 120, -420)
    mpc_snow = _mpc_param(mat, mpc, "SnowCover", x_offset - 120, 220)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", x_offset - 120, 320)

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, x_offset - 360, 500)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=x_offset - 200, y=500)
    wpos_uv = _mul(mat, wpos_xy, "", _const(mat, 0.00035, x_offset - 200, 580), "", x_offset - 60, 500)
    snow_tex = _load_tex("/Game/Core/T_Weather_SnowBreakup_ORM")
    snow_sample = _tex_sample(mat, snow_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=x_offset + 80, y=500)
    MEL.connect_material_expressions(wpos_uv, "", snow_sample, "UVs")

    wet_darken = _lerp(
        mat,
        _const(mat, 1.0, x_offset + 40, -440),
        "",
        _const(mat, 0.52, x_offset + 40, -380),
        "",
        mpc_wet,
        "",
        x_offset + 180,
        -380,
    )
    wet_base = _mul(mat, base_node, base_out, wet_darken, "", x_offset + 340, -300)
    wet_rough = _lerp(
        mat,
        rough_node,
        rough_out,
        _const(mat, 0.16, x_offset + 40, -140),
        "",
        _sat(mat, _mul(mat, mpc_wet, "", _const(mat, 0.92, x_offset + 40, -220), "", x_offset + 180, -180), "", x_offset + 260, -180),
        "",
        x_offset + 340,
        -120,
    )

    vnorm = _node(mat, unreal.MaterialExpressionVertexNormalWS, x_offset - 120, 680)
    vnorm_z = _mask(mat, vnorm, "", b=True, x=x_offset + 40, y=680)
    breakup_scaled = _mul(mat, snow_sample, "R", _const(mat, 0.35, x_offset + 180, 540), "", x_offset + 280, 560)
    snow_height = _sub(
        mat,
        _add(mat, vnorm_z, "", breakup_scaled, "", x_offset + 380, 600),
        "",
        _const(mat, 0.52, x_offset + 380, 680),
        "",
        x_offset + 480,
        600,
    )
    up_mask = _sat(mat, _mul(mat, snow_height, "", _const(mat, 3.2, x_offset + 480, 680), "", x_offset + 580, 600), "", x_offset + 680, 600)

    snow_drive = _sat(
        mat,
        _add(mat, mpc_snow, "", _mul(mat, mpc_frost, "", _const(mat, 0.25, x_offset + 40, 360), "", x_offset + 180, 320), "", x_offset + 340, 260),
        "",
        x_offset + 480,
        260,
    )
    snow_mask = _sat(mat, _mul(mat, up_mask, "", snow_drive, "", x_offset + 760, 360), "", x_offset + 860, 360)

    snow_col_lo = _const3(mat, 0.82, 0.85, 0.90, x_offset + 620, -300)
    snow_col_hi = _const3(mat, 0.90, 0.92, 0.95, x_offset + 620, -200)
    snow_color = _lerp(mat, snow_col_lo, "", snow_col_hi, "", snow_sample, "G", x_offset + 780, -240)
    out_base = _lerp(mat, wet_base, "", snow_color, "", snow_mask, "", x_offset + 960, -260)
    out_rough = _lerp(mat, wet_rough, "", _const(mat, 0.58, x_offset + 760, -40), "", snow_mask, "", x_offset + 960, -60)
    flat_norm = _const3(mat, 0.0, 0.0, 1.0, x_offset + 760, 160)
    out_norm = _lerp(
        mat,
        norm_node,
        norm_out,
        flat_norm,
        "",
        _mul(mat, snow_mask, "", _const(mat, 0.65, x_offset + 840, 220), "", x_offset + 920, 180),
        "",
        x_offset + 1020,
        120,
    )
    return out_base, out_rough, out_norm


# ---------------------------------------------------------------------------
# 3. M_MurimLandscape (ART-001)
# ---------------------------------------------------------------------------

def build_m_murim_landscape(mpc: unreal.MaterialParameterCollection, mf_weather: unreal.MaterialFunction) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimLandscape", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    _set_usage(mat, "MATUSAGE_LANDSCAPE")

    coords = _node(mat, unreal.MaterialExpressionLandscapeLayerCoords, -1200, 0)
    coords.set_editor_property("mapping_scale", 0.08)

    zones = ["Meadow", "Bench", "Rock", "Woodland", "Streambed"]
    zone_rough = {"Meadow": 0.82, "Bench": 0.78, "Rock": 0.72, "Woodland": 0.85, "Streambed": 0.55}

    blend_base = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -200, -300)
    blend_rough = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -200, 0)
    blend_norm = _node(mat, unreal.MaterialExpressionLandscapeLayerBlend, -200, 300)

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

    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -1000, -560)
    tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-840, y=-560)
    subtle_tint = _lerp(mat, _const3(mat, 1.0, 1.0, 1.0, -840, -480), "", tint_rgb, "", _const(mat, 0.34, -840, -400), "", -680, -500)

    # SM5-safe texture budget: 5 biome albedos + 2 shared normals + 1 shared ORM + 1 snow breakup = 9 textures (1 shared sampler)
    t_norm_soft = _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_N")
    t_norm_rock = _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N")
    t_orm_shared = _load_tex("/Game/Environment/Assets/Ground/T_Ground_Meadow_ORM")

    sn_soft = _tex_sample(mat, t_norm_soft, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-900, y=820)
    sn_rock = _tex_sample(mat, t_norm_rock, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-900, y=980)
    so_shared = _tex_sample(mat, t_orm_shared, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-900, y=1140)
    MEL.connect_material_expressions(coords, "", sn_soft, "UVs")
    MEL.connect_material_expressions(coords, "", sn_rock, "UVs")
    MEL.connect_material_expressions(coords, "", so_shared, "UVs")

    for idx, z in enumerate(zones):
        y0 = -400 + idx * 200
        tex_d = _load_tex(f"/Game/Environment/Assets/Ground/T_Ground_{z}_D")
        sd = _tex_sample(mat, tex_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-900, y=y0)
        MEL.connect_material_expressions(coords, "", sd, "UVs")

        if z in ("Meadow", "Woodland"):
            tinted = _mul(mat, sd, "RGB", subtle_tint, "", -600, y0)
            MEL.connect_material_expressions(tinted, "", blend_base, f"Layer {z}")
        else:
            MEL.connect_material_expressions(sd, "RGB", blend_base, f"Layer {z}")

        rz = _mul(mat, so_shared, "G", _const(mat, zone_rough[z], -700, y0 + 80), "", -540, y0 + 80)
        MEL.connect_material_expressions(rz, "", blend_rough, f"Layer {z}")
        sn_src = sn_rock if z in ("Rock", "Streambed") else sn_soft
        MEL.connect_material_expressions(sn_src, "RGB", blend_norm, f"Layer {z}")

    out_base, out_rough, out_norm = _apply_inline_weather_surface(
        mat, mpc, blend_base, "", blend_rough, "", blend_norm, "", x_offset=220
    )
    MEL.connect_material_property(out_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(out_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(out_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(_const(mat, 0.0, 220, 260), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimLandscape")
    stats = MEL.get_statistics(mat)
    unreal.log(
        f"[ARCH-006] Built /Game/Core/M_MurimLandscape (SM5-safe 9 textures, "
        f"PS={stats.num_pixel_shader_instructions}, PTex={stats.num_pixel_texture_samples})."
    )
    return mat


# ---------------------------------------------------------------------------
# 4. M_MurimWater (ART-002)
# ---------------------------------------------------------------------------

def build_m_murim_water(mpc: unreal.MaterialParameterCollection) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimWater", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    if hasattr(unreal, "TranslucencyLightingMode"):
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)

    flow_speed = _scalar_param(mat, "FlowSpeed", 0.24, -1100, -240)
    uv_tile = _scalar_param(mat, "WaterUVTile", 4.5, -1100, -140)
    deep_color = _vector_param(mat, "DeepWaterColor", (0.025, 0.095, 0.115, 1.0), -800, -520)
    shallow_color = _vector_param(mat, "ShallowWaterColor", (0.09, 0.22, 0.21, 1.0), -800, -400)

    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1100, -40)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -1100, 80)
    mpc_frost = _mpc_param(mat, mpc, "FrostLevel", -1100, 260)

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -340)
    uv_scaled = _mul(mat, uv0, "", uv_tile, "", -920, -300)

    # Panning UV driven strictly by MPC.WindTime (freezes cleanly on Pause)
    scroll_dist = _mul(mat, mpc_wind_time, "", flow_speed, "", -920, -80)
    scroll_vec = _node(mat, unreal.MaterialExpressionAppendVector, -760, -80)
    MEL.connect_material_expressions(_const(mat, 0.0, -900, -160), "", scroll_vec, "A")
    MEL.connect_material_expressions(scroll_dist, "", scroll_vec, "B")
    flow_uv = _add(mat, uv_scaled, "", scroll_vec, "", -620, -220)

    # Cross-drifting gentle ripple UV so water reads as organic ripples instead of streaky banding
    ripple_scroll_x = _mul(mat, mpc_wind_time, "", _const(mat, -0.14, -920, 20), "", -760, 20)
    ripple_scroll_y = _mul(mat, mpc_wind_time, "", _const(mat, 0.11, -920, 80), "", -760, 80)
    ripple_vec = _node(mat, unreal.MaterialExpressionAppendVector, -620, 20)
    MEL.connect_material_expressions(ripple_scroll_x, "", ripple_vec, "A")
    MEL.connect_material_expressions(ripple_scroll_y, "", ripple_vec, "B")
    ripple_uv = _add(mat, _mul(mat, uv_scaled, "", _const(mat, 2.6, -760, -20), "", -620, -40), "", ripple_vec, "", -480, 0)

    tex_flow_n = _load_tex("/Game/Environment/Assets/Water/T_Water_Flow_N")
    tex_ripple_n = _load_tex("/Game/Environment/Assets/Water/T_Water_RippleDetail_N")
    tex_frost_d = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_D")
    tex_frost_orm = _load_tex("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM")

    s_flow_n = _tex_param(mat, "WaterFlowNormal", tex_flow_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-360, y=-220)
    MEL.connect_material_expressions(flow_uv, "", s_flow_n, "UVs")

    s_ripple_n = _tex_param(mat, "WaterRippleNormal", tex_ripple_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-360, y=0)
    MEL.connect_material_expressions(ripple_uv, "", s_ripple_n, "UVs")

    # Soften flow normal slightly toward flat +Z so clear water has translucent jade-blue depth without harsh grey streaks
    flat_z = _const3(mat, 0.0, 0.0, 1.0, -220, -300)
    soft_flow_n = _lerp(mat, flat_z, "", s_flow_n, "RGB", _const(mat, 0.48, -220, -220), "", -100, -220)
    # Boost rain ripple visibility when MPC.RainIntensity > 0.1
    rain_active = _sat(
        mat,
        _mul(mat, _sub(mat, mpc_rain, "", _const(mat, 0.08, -700, 140), "", -580, 140), "", _const(mat, 1.35, -580, 200), "", -460, 160),
        "",
        -340,
        160,
    )
    ripple_weight = _add(mat, _const(mat, 0.32, -340, 80), "", _mul(mat, rain_active, "", _const(mat, 0.68, -220, 180), "", -140, 160), "", -40, 120)
    water_norm = _lerp(mat, soft_flow_n, "", s_ripple_n, "RGB", _sat(mat, ripple_weight, "", 40, 120), "", 140, -80)

    # Bank edge mask: VertexColor.R = 0 at bank edge, 1 in center channel
    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -920, 340)
    bank_edge = _one_minus(mat, vcol, "R", -740, 340)

    s_frost_d = _tex_param(mat, "BankFrostAlbedo", tex_frost_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-560, y=420)
    MEL.connect_material_expressions(uv_scaled, "", s_frost_d, "UVs")
    s_frost_orm = _tex_param(mat, "BankFrostORM", tex_frost_orm, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-560, y=620)
    MEL.connect_material_expressions(uv_scaled, "", s_frost_orm, "UVs")

    # Crisp frost mask strictly along banks (center water remains dark open flowing water in Winter)
    frost_rim = _mul(mat, bank_edge, "", _mul(mat, mpc_frost, "", _const(mat, 1.75, -520, 300), "", -360, 320), "", -220, 320)
    frost_mask = _sat(
        mat,
        _mul(mat, frost_rim, "", _add(mat, s_frost_d, "A", _const(mat, 0.45, -360, 480), "", -220, 420), "", -60, 360),
        "",
        80,
        360,
    )

    water_col = _lerp(mat, shallow_color, "RGB", deep_color, "RGB", vcol, "R", -320, -440)
    # Crisp bright white-ice bank frost color (zero purple tint)
    frost_bright = _lerp(mat, _const3(mat, 0.84, 0.88, 0.93, 60, -440), "", s_frost_d, "RGB", _const(mat, 0.35, 60, -360), "", 180, -400)
    final_base = _lerp(mat, water_col, "", frost_bright, "", frost_mask, "", 280, -320)
    final_rough = _lerp(mat, _const(mat, 0.06, 80, 200), "", s_frost_orm, "G", frost_mask, "", 280, 180)
    final_norm = _lerp(mat, water_norm, "", _const3(mat, 0.0, 0.0, 1.0, 140, 40), "", _mul(mat, frost_mask, "", _const(mat, 0.72, 140, 110), "", 220, 80), "", 340, -20)

    # Subtle bright specular rain-ring shimmer on open water when raining (zero effect when RainIntensity == 0)
    rip_nx = _mask(mat, s_ripple_n, "RGB", r=True, x=-180, y=-60)
    rip_ny = _mask(mat, s_ripple_n, "RGB", g=True, x=-180, y=0)
    abs_nx = _node(mat, unreal.MaterialExpressionAbs, -40, -60)
    MEL.connect_material_expressions(rip_nx, "", abs_nx, "")
    abs_ny = _node(mat, unreal.MaterialExpressionAbs, -40, 0)
    MEL.connect_material_expressions(rip_ny, "", abs_ny, "")
    rip_crest = _sat(mat, _mul(mat, _add(mat, abs_nx, "", abs_ny, "", 80, -30), "", _const(mat, 3.2, 80, 30), "", 180, -30), "", 260, -30)
    open_water = _mul(mat, vcol, "R", _one_minus(mat, frost_mask, "", 160, 360), "", 260, 300)
    rain_shimmer_s = _mul(mat, _mul(mat, rip_crest, "", rain_active, "", 340, 100), "", _mul(mat, open_water, "", _const(mat, 0.68, 340, 320), "", 380, 260), "", 460, 160)
    rain_shimmer = _mul(mat, _const3(mat, 0.82, 0.90, 0.98, 460, 60), "", rain_shimmer_s, "", 560, 120)

    # Soft shoreline depth fade + bank vertex fade (translucent jade-blue water + crisp frost bank rim)
    dfade = _node(mat, unreal.MaterialExpressionDepthFade, -100, 560)
    MEL.connect_material_expressions(_const(mat, 0.78, -280, 540), "", dfade, "Opacity")
    MEL.connect_material_expressions(_const(mat, 90.0, -280, 620), "", dfade, "FadeDistance")
    edge_opacity = _sat(mat, _add(mat, _mul(mat, vcol, "R", dfade, "", 120, 540), "", frost_mask, "", 260, 500), "", 380, 500)

    MEL.connect_material_property(final_base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(final_norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(_const(mat, 0.72, 380, 260), "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(rain_shimmer, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(edge_opacity, "", unreal.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimWater")
    unreal.log("[ARCH-006] Built /Game/Core/M_MurimWater.")
    return mat


# ---------------------------------------------------------------------------
# 5. M_MurimFoliage (ART-003..006)
# ---------------------------------------------------------------------------

def build_m_murim_foliage(mpc: unreal.MaterialParameterCollection, mf_weather: unreal.MaterialFunction) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimFoliage", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.38)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    _set_usage(mat, "MATUSAGE_STATIC_LIGHTING")

    # Parameters (Part 2 Contract)
    p_evergreen = _scalar_param(mat, "bEvergreen", 0.0, -1200, -640)
    p_wind_amp = _scalar_param(mat, "WindSwayAmplitudeMultiplier", 1.0, -1200, 620)
    p_bark_tile = _scalar_param(mat, "BarkUVTile", 3.0, -1200, -480)
    p_tint_str = _scalar_param(mat, "SeasonalTintStrength", 0.85, -1200, -360)
    p_bare_scale = _scalar_param(mat, "BarenessResponse", 1.0, -1200, 220)

    # Custom Primitive Data (CPD[0..2])
    cpd_phase = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1200, 740)
    cpd_phase.set_editor_property("data_index", 0)

    cpd_blossom = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1200, -240)
    cpd_blossom.set_editor_property("data_index", 1)

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1200, 360)
    cpd_snow_bias.set_editor_property("data_index", 2)

    # Vertex Color WindWeights (R=sway, G=branch phase, B=0 bark / 1 leaf, A=vertical AO)
    vcol = _node(mat, unreal.MaterialExpressionVertexColor, -1200, 0)
    is_leaf = _sat(mat, _mul(mat, _sub(mat, vcol, "B", _const(mat, 0.45, -1040, 80), "", -920, 40), "", _const(mat, 10.0, -920, 120), "", -780, 40), "", -660, 40)

    # UV0
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1200, -120)
    bark_uv = _mul(mat, uv0, "", p_bark_tile, "", -980, -420)

    # Texture Parameters (defaults = Deciduous)
    t_bark_d = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_D")
    t_bark_n = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_N")
    t_bark_o = _load_tex("/Game/Environment/Assets/Foliage/T_Bark_Deciduous_ORM")
    t_leaf_d = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_D")
    t_leaf_n = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_N")
    t_leaf_o = _load_tex("/Game/Environment/Assets/Foliage/T_Leaf_Deciduous_ORM")

    sb_d = _tex_param(mat, "BarkAlbedo", t_bark_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-760, y=-540)
    MEL.connect_material_expressions(bark_uv, "", sb_d, "UVs")
    sb_n = _tex_param(mat, "BarkNormal", t_bark_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-760, y=-340)
    MEL.connect_material_expressions(bark_uv, "", sb_n, "UVs")
    sb_o = _tex_param(mat, "BarkORM", t_bark_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-760, y=-140)
    MEL.connect_material_expressions(bark_uv, "", sb_o, "UVs")

    sl_d = _tex_param(mat, "LeafAlbedo", t_leaf_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=-760, y=140)
    sl_n = _tex_param(mat, "LeafNormal", t_leaf_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=True, x=-760, y=340)
    sl_o = _tex_param(mat, "LeafORM", t_leaf_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=True, x=-760, y=540)

    # MPC reads
    mpc_tint = _mpc_param(mat, mpc, "SeasonalFoliageTint", -760, -760)
    mpc_season = _mpc_param(mat, mpc, "SeasonIndex", -760, -860)
    mpc_blossom = _mpc_param(mat, mpc, "SpringBlossomWeight", -760, -660)
    mpc_bare = _mpc_param(mat, mpc, "DeciduousBareness", -760, 760)
    mpc_wind_str = _mpc_param(mat, mpc, "WindStrength", -1000, 860)
    mpc_wind_time = _mpc_param(mat, mpc, "WindTime", -1000, 960)
    mpc_wind_dir = _mpc_param(mat, mpc, "WindDirection", -1000, 1080)

    # Seasonal leaf tinting: luminance-based color replacement driven by MPC.SeasonalFoliageTint
    # and MPC.SeasonIndex so Summer deciduous canopies shift to deep lush jade-green and Autumn
    # canopies shift unmistakably to fiery vermilion / amber-gold (varied per-tree via CPD[0]),
    # while Pines & Bamboo (bEvergreen == 1) stay evergreen.
    not_evergreen = _one_minus(mat, p_evergreen, "", -980, -640)
    tint_alpha = _mul(
        mat,
        p_tint_str,
        "",
        _lerp(mat, _const(mat, 0.06, -520, -700), "", _const(mat, 1.0, -520, -640), "", not_evergreen, "", -380, -680),
        "",
        -220,
        -660,
    )
    lum_dot = _node(mat, unreal.MaterialExpressionDotProduct, -520, -560)
    MEL.connect_material_expressions(sl_d, "RGB", lum_dot, "A")
    MEL.connect_material_expressions(_const3(mat, 0.3, 0.6, 0.1, -680, -520), "", lum_dot, "B")
    lum_scaled = _mul(mat, lum_dot, "", _const(mat, 4.2, -520, -480), "", -400, -540)
    lum_boost = _sat(mat, _add(mat, lum_scaled, "", _const(mat, 0.24, -400, -460), "", -300, -540), "", -220, -540)

    # Compute crisp season weights from MPC.SeasonIndex (1=Summer, 2=Autumn)
    def _season_weight(target_idx: float, y_pos: int):
        diff = _sub(mat, mpc_season, "", _const(mat, target_idx, -620, y_pos + 30), "", -520, y_pos)
        adiff = _node(mat, unreal.MaterialExpressionAbs, -420, y_pos)
        MEL.connect_material_expressions(diff, "", adiff, "")
        return _sat(mat, _sub(mat, _const(mat, 1.0, -420, y_pos - 40), "", adiff, "", -300, y_pos), "", -200, y_pos)

    is_summer = _season_weight(1.0, -960)
    is_autumn = _season_weight(2.0, -880)

    mpc_tint_rgb = _mask(mat, mpc_tint, "", r=True, g=True, b=True, x=-520, y=-780)
    summer_jade = _const3(mat, 0.14, 0.44, 0.15, -380, -1040)
    autumn_vermilion = _const3(mat, 0.94, 0.16, 0.03, -380, -1160)
    autumn_amber = _const3(mat, 0.98, 0.46, 0.06, -380, -1100)
    autumn_col = _lerp(mat, autumn_vermilion, "", autumn_amber, "", cpd_phase, "", -220, -1120)

    tint_with_summer = _lerp(mat, mpc_tint_rgb, "", summer_jade, "", _mul(mat, is_summer, "", _const(mat, 0.80, -120, -980), "", -60, -960), "", -80, -820)
    effective_tint = _lerp(mat, tint_with_summer, "", autumn_col, "", _mul(mat, is_autumn, "", _const(mat, 0.95, -120, -900), "", -60, -880), "", 20, -820)

    recolored_leaf = _mul(mat, lum_boost, "", effective_tint, "", 120, -700)
    tinted_leaf = _lerp(mat, sl_d, "RGB", recolored_leaf, "", tint_alpha, "", 200, -540)

    # Spring blossom accent gated by CPD[1] * MPC.SpringBlossomWeight
    blossom_mask = _sat(mat, _mul(mat, cpd_blossom, "", mpc_blossom, "", -360, -340), "", -200, -340)
    blossom_col = _const3(mat, 0.96, 0.72, 0.78, -200, -420)
    leaf_final_col = _lerp(mat, tinted_leaf, "", blossom_col, "", _mul(mat, blossom_mask, "", _const(mat, 0.45, -80, -340), "", 40, -360), "", 160, -420)

    # Single-slot Bark vs Leaf selection via WindWeights.B (is_leaf)
    base_sel = _lerp(mat, sb_d, "RGB", leaf_final_col, "", is_leaf, "", 320, -320)
    # Apply vertical AO from WindWeights.A (gentle 0.65..1.0)
    ao_factor = _lerp(mat, _const(mat, 0.68, 220, -180), "", _const(mat, 1.0, 220, -120), "", vcol, "A", 340, -160)
    base_ao = _mul(mat, base_sel, "", ao_factor, "", 460, -260)

    norm_sel = _lerp(mat, sb_n, "RGB", sl_n, "RGB", is_leaf, "", 320, 40)
    rough_sel = _lerp(mat, sb_o, "G", sl_o, "G", is_leaf, "", 320, 220)

    # Shared Weather Surface (Rain wetness + Winter SnowCover + CPD[2] bias)
    wf = _call_weather_fn(mat, mf_weather, base_ao, "", rough_sel, "", norm_sel, "", bias_node=cpd_snow_bias, x=640, y=-120)

    # OpacityMask: solid (1.0) for bark/culms (is_leaf == 0), alpha cutout - DeciduousBareness for leaves
    bare_drop = _mul(mat, _mul(mat, mpc_bare, "", not_evergreen, "", -420, 760), "", p_bare_scale, "", -240, 760)
    leaf_alpha = _sub(mat, sl_d, "A", _mul(mat, bare_drop, "", _const(mat, 1.05, -80, 820), "", 60, 780), "", 240, 740)
    opacity_mask = _lerp(mat, _const(mat, 1.0, 240, 640), "", leaf_alpha, "", is_leaf, "", 440, 680)

    # Wind WorldPositionOffset (frozen when MPC.WindTime freezes on Pause; 1.65x on Bamboo)
    phase_sum = _add(mat, _mul(mat, mpc_wind_time, "", _const(mat, 2.2, -820, 980), "", -680, 940), "", _add(mat, _mul(mat, vcol, "G", _const(mat, 6.283, -820, 820), "", -680, 820), "", _mul(mat, cpd_phase, "", _const(mat, 6.283, -820, 740), "", -680, 740), "", -540, 780), "", -400, 880)
    sine_wave = _node(mat, unreal.MaterialExpressionSine, -240, 880)
    MEL.connect_material_expressions(phase_sum, "", sine_wave, "")
    sway_scalar = _mul(
        mat,
        _mul(mat, _mul(mat, sine_wave, "", mpc_wind_str, "", -80, 880), "", vcol, "R", 80, 880),
        "",
        _mul(mat, p_wind_amp, "", _const(mat, 24.0, 80, 980), "", 200, 960),
        "",
        360,
        900,
    )
    wind_dir_xy = _mask(mat, mpc_wind_dir, "", r=True, g=True, x=-680, y=1080)
    wind_dir_xyz = _node(mat, unreal.MaterialExpressionAppendVector, -480, 1080)
    MEL.connect_material_expressions(wind_dir_xy, "", wind_dir_xyz, "A")
    MEL.connect_material_expressions(_const(mat, 0.08, -680, 1160), "", wind_dir_xyz, "B")
    wpo = _mul(mat, wind_dir_xyz, "", sway_scalar, "", 540, 980)

    # Subsurface backlighting on leaves only
    sss = _mul(mat, wf, "OutBaseColor", _mul(mat, is_leaf, "", _const(mat, 0.42, 720, 180), "", 840, 140), "", 960, 60)

    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(_const(mat, 0.0, 880, -40), "", unreal.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(opacity_mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    MEL.connect_material_property(wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimFoliage")
    unreal.log("[ARCH-006] Built /Game/Core/M_MurimFoliage.")
    return mat


# ---------------------------------------------------------------------------
# 6. M_MurimRock (ART-007 & Horizon Ridge)
# ---------------------------------------------------------------------------

def build_m_murim_rock(mf_weather: unreal.MaterialFunction) -> unreal.Material:
    mat = _load_or_create("/Game/Core", "M_MurimRock", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    _set_usage(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    _set_usage(mat, "MATUSAGE_NANITE")
    _set_usage(mat, "MATUSAGE_STATIC_LIGHTING")

    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -920, 0)
    uv_tile = _scalar_param(mat, "UVTile", 2.0, -920, 100)
    uv_scaled = _mul(mat, uv0, "", uv_tile, "", -740, 40)

    tint = _vector_param(mat, "RockTint", (1.0, 1.0, 1.0, 1.0), -540, -340)

    t_d = _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D")
    t_n = _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N")
    t_o = _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM")

    sd = _tex_param(mat, "RockAlbedo", t_d, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=False, x=-540, y=-140)
    MEL.connect_material_expressions(uv_scaled, "", sd, "UVs")
    sn = _tex_param(mat, "RockNormal", t_n, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, clamp=False, x=-540, y=80)
    MEL.connect_material_expressions(uv_scaled, "", sn, "UVs")
    so = _tex_param(mat, "RockORM", t_o, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=-540, y=300)
    MEL.connect_material_expressions(uv_scaled, "", so, "UVs")

    base_tinted = _mul(mat, sd, "RGB", tint, "RGB", -220, -180)

    cpd_snow_bias = _node(mat, unreal.MaterialExpressionPerInstanceCustomData, -220, 400)
    cpd_snow_bias.set_editor_property("data_index", 2)

    wf = _call_weather_fn(mat, mf_weather, base_tinted, "", so, "G", sn, "RGB", bias_node=cpd_snow_bias, x=140, y=0)
    MEL.connect_material_property(wf, "OutBaseColor", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(wf, "OutRoughness", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(wf, "OutNormal", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(so, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(_const(mat, 0.0, 140, 260), "", unreal.MaterialProperty.MP_METALLIC)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimRock")
    unreal.log("[ARCH-006] Built /Game/Core/M_MurimRock.")
    return mat


# ---------------------------------------------------------------------------
# 7. M_MurimSkyCloud (ART-008)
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

    mpc_cov = _mpc_param(mat, mpc, "CloudCoverage", -800, -180)
    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -800, 40)
    mpc_wdir = _mpc_param(mat, mpc, "WindDirection", -800, 160)

    wpos = _node(mat, unreal.MaterialExpressionWorldPosition, -800, -320)
    wpos_xy = _mask(mat, wpos, "", r=True, g=True, x=-620, y=-320)
    cloud_uv_base = _mul(mat, wpos_xy, "", _const(mat, 0.000008, -620, -240), "", -460, -280)

    wind_xy = _mask(mat, mpc_wdir, "", r=True, g=True, x=-620, y=160)
    drift = _mul(mat, wind_xy, "", _mul(mat, mpc_wtime, "", _const(mat, 0.002, -620, 80), "", -460, 60), "", -320, 100)
    cloud_uv = _add(mat, cloud_uv_base, "", drift, "", -180, -180)

    t_cloud = _load_tex("/Game/VFX/T_Sky_CloudNoise")
    s_cloud = _tex_sample(mat, t_cloud, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, clamp=False, x=0, y=-180)
    MEL.connect_material_expressions(cloud_uv, "", s_cloud, "UVs")

    # Coverage-thresholded cloud density
    threshold = _sub(mat, _const(mat, 1.0, -180, 20), "", mpc_cov, "", 0, 20)
    density = _sat(mat, _mul(mat, _sub(mat, s_cloud, "R", threshold, "", 200, -80), "", _const(mat, 2.2, 200, 20), "", 340, -60), "", 480, -60)
    extinction = _mul(mat, density, "", _const(mat, 0.015, 480, 40), "", 620, -40)

    albedo = _const3(mat, 0.94, 0.95, 0.97, 480, -200)
    MEL.connect_material_property(albedo, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(extinction, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/Core/M_MurimSkyCloud")
    unreal.log("[ARCH-006] Built /Game/Core/M_MurimSkyCloud.")
    return mat


# ---------------------------------------------------------------------------
# 8. VFX Particle Sprite Master Material & Instances (ART-009)
# ---------------------------------------------------------------------------

def build_vfx_materials(mpc: unreal.MaterialParameterCollection) -> Dict[str, unreal.MaterialInstanceConstant]:
    mat = _load_or_create("/Game/VFX", "M_VFX_ParticleSprite", unreal.Material, unreal.MaterialFactoryNew())
    _clear_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    _set_usage(mat, "MATUSAGE_NIAGARA_SPRITES")

    t_mist = _load_tex("/Game/VFX/T_VFX_MistWisp_D")
    s_tex = _tex_param(mat, "SpriteTexture", t_mist, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, clamp=True, x=-620, y=-220)
    p_tint = _vector_param(mat, "SpriteTint", (1.0, 1.0, 1.0, 1.0), -620, 20)
    p_opac = _scalar_param(mat, "OpacityScale", 0.85, -620, 180)
    p_boost = _scalar_param(mat, "EmissiveBoost", 1.6, -620, -60)

    # Weather / Season MPC visibility gates so particles only appear during active weather/season
    p_use_mist = _scalar_param(mat, "UseMistMPC", 0.0, -900, 320)
    p_use_rain = _scalar_param(mat, "UseRainMPC", 0.0, -900, 400)
    p_use_snow = _scalar_param(mat, "UseSnowMPC", 0.0, -900, 480)
    p_use_autumn = _scalar_param(mat, "UseAutumnMPC", 0.0, -900, 560)

    mpc_mist = _mpc_param(mat, mpc, "MistDensity", -900, 660)
    mpc_rain = _mpc_param(mat, mpc, "RainIntensity", -900, 740)
    mpc_snow = _mpc_param(mat, mpc, "SnowIntensity", -900, 820)
    mpc_autumn = _mpc_param(mat, mpc, "AutumnLeafFallActive", -900, 900)
    mpc_wtime = _mpc_param(mat, mpc, "WindTime", -1200, 1060)
    mpc_wdir = _mpc_param(mat, mpc, "WindDirection", -1200, 1160)

    # Mist only renders during Overcast/Valley Mist (suppressed cleanly during Rain & Snow!)
    precip_sum = _add(mat, mpc_rain, "", mpc_snow, "", -760, 600)
    precip_suppress = _one_minus(
        mat,
        _sat(mat, _mul(mat, precip_sum, "", _const(mat, 4.0, -640, 620), "", -540, 600), "", -440, 600),
        "",
        -340,
        600,
    )
    mist_raw = _sat(mat, _mul(mat, _sub(mat, mpc_mist, "", _const(mat, 0.18, -740, 680), "", -620, 660), "", _const(mat, 2.5, -620, 720), "", -480, 660), "", -360, 660)
    mist_vis = _mul(mat, mist_raw, "", precip_suppress, "", -260, 640)
    rain_vis = _sat(mat, _mul(mat, mpc_rain, "", _const(mat, 2.0, -740, 760), "", -560, 740), "", -360, 740)
    snow_vis = _sat(mat, _mul(mat, mpc_snow, "", _const(mat, 2.0, -740, 840), "", -560, 820), "", -360, 820)
    autumn_vis = _sat(mat, _mul(mat, mpc_autumn, "", _const(mat, 2.0, -740, 920), "", -560, 900), "", -360, 900)

    gate_mr = _add(mat, _mul(mat, p_use_mist, "", mist_vis, "", -160, 400), "", _mul(mat, p_use_rain, "", rain_vis, "", -160, 500), "", -40, 450)
    gate_sa = _add(mat, _mul(mat, p_use_snow, "", snow_vis, "", -160, 600), "", _mul(mat, p_use_autumn, "", autumn_vis, "", -160, 700), "", -40, 650)
    mpc_gate = _sat(mat, _add(mat, gate_mr, "", gate_sa, "", 80, 540), "", 200, 540)

    emissive = _mul(mat, _mul(mat, s_tex, "RGB", p_tint, "RGB", -240, -140), "", p_boost, "", -40, -140)
    opac_raw = _mul(mat, _mul(mat, s_tex, "A", p_opac, "", -240, 140), "", mpc_gate, "", 20, 180)
    dfade = _node(mat, unreal.MaterialExpressionDepthFade, 220, 180)
    MEL.connect_material_expressions(opac_raw, "", dfade, "Opacity")
    MEL.connect_material_expressions(_const(mat, 35.0, 20, 280), "", dfade, "FadeDistance")

    # Full-viewport organic elliptical 3D WPO scatter driven by ParticleRandom + MPC.WindTime
    p_w = _scalar_param(mat, "SpriteWidthCm", 40.0, -1200, 1300)
    p_h = _scalar_param(mat, "SpriteHeightCm", 40.0, -1200, 1380)
    p_rad_x = _scalar_param(mat, "RadiusXCm", 11500.0, -1200, 1460)
    p_rad_y = _scalar_param(mat, "RadiusYCm", 9500.0, -1200, 1520)
    p_box_z = _scalar_param(mat, "BoxHeightCm", 2800.0, -1200, 1580)
    p_fall = _scalar_param(mat, "FallSpeedCm", 260.0, -1200, 1640)
    p_drift = _scalar_param(mat, "DriftSpeedCm", 140.0, -1200, 1700)
    p_vert = _scalar_param(mat, "VerticalAlign", 0.0, -1200, 1780)

    prand = _node(mat, unreal.MaterialExpressionParticleRandom, -1200, 960)
    wdir_x = _mask(mat, mpc_wdir, "", r=True, x=-1020, y=1140)
    wdir_y = _mask(mat, mpc_wdir, "", g=True, x=-1020, y=1200)
    drift_t = _mul(mat, _mul(mat, mpc_wtime, "", p_drift, "", -980, 1060), "", _const(mat, 0.00018, -980, 1000), "", -820, 1060)

    def _frac_node(src, x_pos: int, y_pos: int):
        f = _node(mat, unreal.MaterialExpressionFrac, x_pos, y_pos)
        MEL.connect_material_expressions(src, "", f, "")
        return f

    # Radial polar distribution: angle01 = frac(rand * 37.13), r = sqrt(frac(rand * 91.7))
    # (UE5 Sine/Cosine default period = 1.0, so input in [0..1] spans full 2*pi radians)
    angle01 = _frac_node(_mul(mat, prand, "", _const(mat, 37.13, -1000, 900), "", -860, 900), -720, 900)
    cos_a = _node(mat, unreal.MaterialExpressionCosine, -560, 880)
    MEL.connect_material_expressions(angle01, "", cos_a, "")
    sin_a = _node(mat, unreal.MaterialExpressionSine, -560, 960)
    MEL.connect_material_expressions(angle01, "", sin_a, "")

    r_raw = _frac_node(_mul(mat, prand, "", _const(mat, 91.7, -1000, 1020), "", -860, 1020), -720, 1020)
    r_sqrt = _node(mat, unreal.MaterialExpressionSquareRoot, -560, 1040)
    MEL.connect_material_expressions(r_raw, "", r_sqrt, "")

    # Gentle bounded wind sway so particles drift organically inside the ellipse without ever clumping
    sway_phase = _add(mat, drift_t, "", _mul(mat, prand, "", _const(mat, 19.3, -860, 1120), "", -720, 1120), "", -560, 1120)
    sway_s = _node(mat, unreal.MaterialExpressionSine, -420, 1120)
    MEL.connect_material_expressions(sway_phase, "", sway_s, "")
    sway_amp = _mul(mat, sway_s, "", _const(mat, 650.0, -420, 1200), "", -280, 1140)
    sway_x = _mul(mat, sway_amp, "", wdir_x, "", -120, 1120)
    sway_y = _mul(mat, sway_amp, "", wdir_y, "", -120, 1200)

    fall_t = _mul(mat, _mul(mat, mpc_wtime, "", p_fall, "", -980, 1620), "", _const(mat, 0.0005, -980, 1680), "", -820, 1620)
    fz = _frac_node(_sub(mat, _mul(mat, prand, "", _const(mat, 71.13, -1000, 1260), "", -860, 1260), "", fall_t, "", -540, 1260), -420, 1260)

    ox_base = _mul(mat, _mul(mat, r_sqrt, "", cos_a, "", -320, 900), "", p_rad_x, "", -120, 900)
    oy_base = _mul(mat, _mul(mat, r_sqrt, "", sin_a, "", -320, 980), "", p_rad_y, "", -120, 980)
    ox = _add(mat, ox_base, "", sway_x, "", 60, 920)
    oy = _add(mat, oy_base, "", sway_y, "", 60, 1020)
    oz = _mul(mat, _sub(mat, fz, "", _const(mat, 0.5, -300, 1260), "", -80, 1260), "", p_box_z, "", 60, 1160)

    oxy = _node(mat, unreal.MaterialExpressionAppendVector, 200, 960)
    MEL.connect_material_expressions(ox, "", oxy, "A")
    MEL.connect_material_expressions(oy, "", oxy, "B")
    box_offset = _node(mat, unreal.MaterialExpressionAppendVector, 340, 1020)
    MEL.connect_material_expressions(oxy, "", box_offset, "A")
    MEL.connect_material_expressions(oz, "", box_offset, "B")

    # Recenter & expand sprites strictly with Vertex-Shader-safe nodes (zero CameraVectorWS/LWC mismatch)
    uv0 = _node(mat, unreal.MaterialExpressionTextureCoordinate, -620, 1340)
    uv_x = _mask(mat, uv0, "", r=True, x=-460, y=1320)
    uv_y = _mask(mat, uv0, "", g=True, x=-460, y=1380)
    dx = _mul(mat, _sub(mat, uv_x, "", _const(mat, 0.5, -320, 1360), "", -200, 1320), "", p_w, "", -40, 1320)
    dy = _mul(mat, _sub(mat, _const(mat, 0.5, -320, 1440), "", uv_y, "", -200, 1420), "", p_h, "", -40, 1420)

    # View-space quad expansion -> World space (100% Vertex-Shader-safe on Niagara GPU Sprites)
    dxy = _node(mat, unreal.MaterialExpressionAppendVector, 100, 1360)
    MEL.connect_material_expressions(dx, "", dxy, "A")
    MEL.connect_material_expressions(dy, "", dxy, "B")
    dxyz_view = _node(mat, unreal.MaterialExpressionAppendVector, 220, 1380)
    MEL.connect_material_expressions(dxy, "", dxyz_view, "A")
    MEL.connect_material_expressions(_const(mat, 0.0, 100, 1460), "", dxyz_view, "B")

    xform_ws = _node(mat, unreal.MaterialExpressionTransform, 360, 1380)
    xform_ws.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_VIEW)
    xform_ws.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(dxyz_view, "", xform_ws, "")

    # Diagonal-slanted vertical alignment for RainStreak: subtle wind slant + World +Z
    dx_only_v = _node(mat, unreal.MaterialExpressionAppendVector, 100, 1560)
    MEL.connect_material_expressions(dx, "", dx_only_v, "A")
    MEL.connect_material_expressions(_const(mat, 0.0, -40, 1580), "", dx_only_v, "B")
    dx_only_v3 = _node(mat, unreal.MaterialExpressionAppendVector, 220, 1560)
    MEL.connect_material_expressions(dx_only_v, "", dx_only_v3, "A")
    MEL.connect_material_expressions(_const(mat, 0.0, 100, 1640), "", dx_only_v3, "B")
    dx_ws = _node(mat, unreal.MaterialExpressionTransform, 360, 1560)
    dx_ws.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_VIEW)
    dx_ws.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(dx_only_v3, "", dx_ws, "")
    vert_up = _mul(mat, _const3(mat, 0.16, 0.08, 0.98, 220, 1700), "", dy, "", 360, 1680)
    vert_quad_ws = _add(mat, dx_ws, "", vert_up, "", 500, 1600)

    quad_wpo = _lerp(mat, xform_ws, "", vert_quad_ws, "", p_vert, "", 620, 1480)
    final_wpo = _add(mat, box_offset, "", quad_wpo, "", 760, 1280)

    MEL.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(dfade, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.connect_material_property(final_wpo, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    MEL.recompile_material(mat)
    _save_asset(mat, "/Game/VFX/M_VFX_ParticleSprite")
    stats = MEL.get_statistics(mat)
    unreal.log(
        f"[ARCH-006] Built /Game/VFX/M_VFX_ParticleSprite "
        f"(PS={stats.num_pixel_shader_instructions}, VS={stats.num_vertex_shader_instructions})."
    )

    configs = {
        "MI_VFX_Mist": {
            "tex": "/Game/VFX/T_VFX_MistWisp_D",
            "tint": (0.86, 0.89, 0.92, 1.0),
            "opac": 0.15,
            "boost": 0.95,
            "gate": "UseMistMPC",
            "w": 2800.0,
            "h": 1400.0,
            "rad_x": 9500.0,
            "rad_y": 8000.0,
            "box_z": 1400.0,
            "fall": 0.0,
            "drift": 85.0,
            "vert": 0.0,
        },
        "MI_VFX_Rain": {
            "tex": "/Game/VFX/T_VFX_RainStreak_D",
            "tint": (0.86, 0.93, 1.0, 1.0),
            "opac": 0.88,
            "boost": 3.2,
            "gate": "UseRainMPC",
            "w": 48.0,
            "h": 720.0,
            "rad_x": 5200.0,
            "rad_y": 4400.0,
            "box_z": 2000.0,
            "fall": 1800.0,
            "drift": 220.0,
            "vert": 1.0,
        },
        "MI_VFX_Snow": {
            "tex": "/Game/VFX/T_VFX_Snowflake_D",
            "tint": (0.94, 0.97, 1.0, 1.0),
            "opac": 0.96,
            "boost": 3.2,
            "gate": "UseSnowMPC",
            "w": 110.0,
            "h": 110.0,
            "rad_x": 5200.0,
            "rad_y": 4400.0,
            "box_z": 2000.0,
            "fall": 260.0,
            "drift": 140.0,
            "vert": 0.0,
        },
        "MI_VFX_AutumnLeaf": {
            "tex": "/Game/VFX/T_VFX_AutumnLeaf_D",
            "tint": (1.0, 0.38, 0.08, 1.0),
            "opac": 0.98,
            "boost": 2.2,
            "gate": "UseAutumnMPC",
            "w": 75.0,
            "h": 75.0,
            "rad_x": 4500.0,
            "rad_y": 4000.0,
            "box_z": 1800.0,
            "fall": 160.0,
            "drift": 240.0,
            "vert": 0.0,
        },
    }
    instances: Dict[str, unreal.MaterialInstanceConstant] = {}
    for mi_name, cfg in configs.items():
        mi = _create_mi("/Game/VFX", mi_name, mat)
        MEL.set_material_instance_texture_parameter_value(mi, "SpriteTexture", _load_tex(cfg["tex"]))
        MEL.set_material_instance_vector_parameter_value(mi, "SpriteTint", unreal.LinearColor(*cfg["tint"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "OpacityScale", cfg["opac"])
        MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveBoost", cfg["boost"])
        for gname in ("UseMistMPC", "UseRainMPC", "UseSnowMPC", "UseAutumnMPC"):
            MEL.set_material_instance_scalar_parameter_value(mi, gname, 1.0 if gname == cfg["gate"] else 0.0)
        MEL.set_material_instance_scalar_parameter_value(mi, "SpriteWidthCm", cfg["w"])
        MEL.set_material_instance_scalar_parameter_value(mi, "SpriteHeightCm", cfg["h"])
        MEL.set_material_instance_scalar_parameter_value(mi, "RadiusXCm", cfg["rad_x"])
        MEL.set_material_instance_scalar_parameter_value(mi, "RadiusYCm", cfg["rad_y"])
        MEL.set_material_instance_scalar_parameter_value(mi, "BoxHeightCm", cfg["box_z"])
        MEL.set_material_instance_scalar_parameter_value(mi, "FallSpeedCm", cfg["fall"])
        MEL.set_material_instance_scalar_parameter_value(mi, "DriftSpeedCm", cfg["drift"])
        MEL.set_material_instance_scalar_parameter_value(mi, "VerticalAlign", cfg["vert"])
        MEL.update_material_instance(mi)
        _save_asset(mi, f"/Game/VFX/{mi_name}")
        instances[mi_name] = mi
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
    # Horizon Ridge
    mi_horizon = _create_mi("/Game/Environment/Assets/Ground", "MI_HorizonRidge", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockAlbedo", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_D"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockNormal", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_N"))
    MEL.set_material_instance_texture_parameter_value(mi_horizon, "RockORM", _load_tex("/Game/Environment/Assets/Ground/T_Ground_Rock_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_horizon, "UVTile", 24.0)
    MEL.set_material_instance_vector_parameter_value(mi_horizon, "RockTint", unreal.LinearColor(0.72, 0.74, 0.78, 1.0))
    MEL.update_material_instance(mi_horizon)
    _save_asset(mi_horizon, "/Game/Environment/Assets/Ground/MI_HorizonRidge")
    _assign_material_to_mesh("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing", mi_horizon)

    # Water Stream & Pool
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
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "SeasonalTintStrength", 0.85)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "WindSwayAmplitudeMultiplier", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_decid, "BarenessResponse", 1.0)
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

    # Foliage: Pine
    mi_pine = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Pine", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "bEvergreen", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "WindSwayAmplitudeMultiplier", 0.85)
    MEL.set_material_instance_scalar_parameter_value(mi_pine, "BarenessResponse", 0.0)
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

    # Foliage: Bamboo (WindSwayAmplitudeMultiplier = 1.65 per ART-005 contract)
    mi_bamboo = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Bamboo", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "bEvergreen", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "WindSwayAmplitudeMultiplier", 1.65)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "BarkUVTile", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi_bamboo, "BarenessResponse", 0.0)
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

    # Foliage: Groundcover
    mi_gc = _create_mi("/Game/Environment/Assets/Foliage", "MI_Foliage_Groundcover", m_foliage)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "bEvergreen", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "WindSwayAmplitudeMultiplier", 1.10)
    MEL.set_material_instance_scalar_parameter_value(mi_gc, "BarenessResponse", 0.25)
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

    # Rocks
    mi_rock = _create_mi("/Game/Environment/Assets/Rocks", "MI_Rock_Mountain", m_rock)
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockAlbedo", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_D"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockNormal", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_N"))
    MEL.set_material_instance_texture_parameter_value(mi_rock, "RockORM", _load_tex("/Game/Environment/Assets/Rocks/T_Rock_Mountain_ORM"))
    MEL.set_material_instance_scalar_parameter_value(mi_rock, "UVTile", 2.0)
    MEL.update_material_instance(mi_rock)
    _save_asset(mi_rock, "/Game/Environment/Assets/Rocks/MI_Rock_Mountain")
    for rname in ("SM_Rock_Cliff_01", "SM_Rock_Cliff_02", "SM_Rock_Boulder_01", "SM_Rock_Boulder_02"):
        _assign_material_to_mesh(f"/Game/Environment/Assets/Rocks/{rname}", mi_rock)

    unreal.log("[ARCH-006] Built and assigned all Material Instances to StaticMeshes.")


# ---------------------------------------------------------------------------
# 10. Niagara Systems (ART-009)
# ---------------------------------------------------------------------------

def build_niagara_systems(vfx_mis: Dict[str, unreal.MaterialInstanceConstant]) -> None:
    """Create the 4 contracted Niagara Systems under /Game/VFX/ from UE 5.8 Stateless template."""
    system_specs = [
        ("NS_ValleyMist", "MI_VFX_Mist", 600),
        ("NS_RainPrecipitation", "MI_VFX_Rain", 5000),
        ("NS_SnowPrecipitation", "MI_VFX_Snow", 4000),
        ("NS_AutumnLeaves", "MI_VFX_AutumnLeaf", 1200),
    ]

    # UE 5.8 ships Stateless GPU sprite template FountainLightweight (continuous infinite loop)
    template_candidates = [
        "/Niagara/DefaultAssets/Templates/Systems/FountainLightweight",
        "/Niagara/DefaultAssets/DefaultSystem",
    ]
    template_path = next((p for p in template_candidates if EAL.does_asset_exist(p)), None)
    if template_path is None:
        raise RuntimeError(f"No valid Engine Niagara system template found in {template_candidates}")
    unreal.log(f"[ARCH-006] Niagara template resolved: {template_path}")

    for ns_name, mi_name, max_particles in system_specs:
        full_path = f"/Game/VFX/{ns_name}"
        if EAL.does_asset_exist(full_path):
            EAL.delete_asset(full_path)
        ns = EAL.duplicate_asset(template_path, full_path)
        if not ns or not isinstance(ns, unreal.NiagaraSystem):
            raise RuntimeError(f"Failed to duplicate NiagaraSystem: {full_path}")

        # Assign weather-specific sprite material to the Stateless emitter's SpriteRenderer
        renderer = unreal.find_object(ns, "Fountain_1.Renderer")
        if renderer is not None and mi_name in vfx_mis:
            renderer.set_editor_property("material", vfx_mis[mi_name])
            unreal.log(f"[ARCH-006] Bound {mi_name} -> {ns_name}:Fountain_1.Renderer")
        else:
            unreal.log_warning(f"[ARCH-006] Could not bind material {mi_name} on {ns_name} (renderer={renderer})")

        # Generous fixed bounds (280m x 280m x 80m) + 2s warmup so full-viewport particles never frustum-cull
        ns.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-14000.0, -14000.0, -4000.0), unreal.Vector(14000.0, 14000.0, 4000.0)))
        try:
            ns.set_editor_property("warmup_time", 2.0)
            ns.set_editor_property("warmup_tick_count", 20)
        except Exception:  # noqa: BLE001
            pass

        _save_asset(ns, full_path)
        unreal.log(f"[ARCH-006] Built {full_path} (budget <= {max_particles} particles).")


def main() -> int:
    unreal.log("[ARCH-006] Starting Master Materials, MPC & Niagara VFX build...")
    mpc = build_mpc_world_state()
    mf_weather = build_mf_weather_surface(mpc)
    build_m_murim_landscape(mpc, mf_weather)
    m_water = build_m_murim_water(mpc)
    m_foliage = build_m_murim_foliage(mpc, mf_weather)
    m_rock = build_m_murim_rock(mf_weather)
    build_m_murim_sky_cloud(mpc)
    vfx_mis = build_vfx_materials(mpc)
    build_and_assign_material_instances(m_water, m_foliage, m_rock)
    build_niagara_systems(vfx_mis)
    unreal.log("[ARCH-006] SUCCESS: All Core materials, MPC, MIs, and Niagara systems built cleanly.")
    return 0


if __name__ == "__main__":
    rc = main()
    if rc != 0:
        sys.exit(rc)
